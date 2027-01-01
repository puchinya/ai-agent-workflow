"""Pure Review Readiness aggregation. This module never starts User Review."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping

from .acceptance import AcceptanceResult
from .audits import AuditError, IndependentReview, IndependentReviewV2, IndependentReviewV3, SelfAudit
from .checkpoint import CheckpointError, InitialPRBaseProof, PRBinding
from .context import WorkContext, WorkContextError
from .current_base import CurrentBaseAdvanceEvidence
from .main_integration import MainIntegrationEvidence
from .evidence_store import EvidenceError, VerificationSubject
from .execution import (AdoptedExecutionEpoch, ExecutionBinding, execution_identity_base,
                        is_execution_epoch)
from .git import GitError, head_sha40, worktree_clean
from .github import GitHubError
from .path_safety import path_has_symlink
from .verification import VerificationResult, VERDICTS
from .verification_reads import verified_reads


class ReadinessError(ValueError):
    pass


SHA40 = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")


def _identity_adc_matches_subject(identity: Any, pr_binding: Any, subject: VerificationSubject) -> bool:
    """Require a typed generation bridge where an execution identity is epoch-scoped."""
    if isinstance(identity, AdoptedExecutionEpoch):
        return (
            isinstance(pr_binding, PRBinding)
            and pr_binding.adoption_id == identity.adoption_id
            and pr_binding.repository == subject.repository
            and pr_binding.issue_number == subject.issue_number
            and pr_binding.pr_number == subject.pr_number
            and pr_binding.adc_comment_id == subject.adc_comment_id
            and pr_binding.adc_sha256 == subject.adc_sha256
        )
    if is_execution_epoch(identity):
        return (
            isinstance(pr_binding, PRBinding)
            and pr_binding.execution_epoch_sha256 == identity.sha256
            and pr_binding.adoption_id is None
            and pr_binding.repository == subject.repository
            and pr_binding.issue_number == subject.issue_number
            and pr_binding.pr_number == subject.pr_number
            and pr_binding.adc_comment_id == subject.adc_comment_id
            and pr_binding.adc_sha256 == subject.adc_sha256
        )
    return (
        getattr(identity, "adc_comment_id", None) == subject.adc_comment_id
        and getattr(identity, "adc_sha256", None) == subject.adc_sha256
    )


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


@dataclass(frozen=True)
class PRReadback:
    repository: str
    issue_number: int
    pr_number: int
    state: str
    draft: bool
    base_ref: str
    base_sha40: str
    head_ref: str
    head_sha40: str
    head_repository: str
    closing_issue_number: int
    close_on_merge: bool = True

    def validate(self) -> "PRReadback":
        if not isinstance(self.repository, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", self.repository):
            raise ReadinessError("PR readback repository is invalid")
        if type(self.issue_number) is not int or self.issue_number < 1:
            raise ReadinessError("PR readback Issue number must be positive")
        if type(self.pr_number) is not int or self.pr_number < 1:
            raise ReadinessError("PR readback number must be positive")
        if not isinstance(self.state, str) or self.state not in {"open", "closed"}:
            raise ReadinessError("PR readback state is unknown")
        if type(self.draft) is not bool:
            raise ReadinessError("PR draft readback must be boolean")
        if not isinstance(self.base_ref, str) or not self.base_ref:
            raise ReadinessError("PR base ref readback is missing")
        if not isinstance(self.base_sha40, str) or not SHA40.fullmatch(self.base_sha40):
            raise ReadinessError("PR base SHA readback must be a full SHA-40")
        if not isinstance(self.head_ref, str) or not self.head_ref:
            raise ReadinessError("PR head ref readback is missing")
        if not isinstance(self.head_sha40, str) or not SHA40.fullmatch(self.head_sha40):
            raise ReadinessError("PR readback HEAD must be a full SHA-40")
        if not isinstance(self.head_repository, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", self.head_repository):
            raise ReadinessError("PR head repository readback is invalid")
        if type(self.closing_issue_number) is not int or self.closing_issue_number < 1:
            raise ReadinessError("PR closing Issue reference is missing")
        if type(self.close_on_merge) is not bool:
            raise ReadinessError("PR merge-close mode must be a boolean")
        return self


@dataclass(frozen=True)
class ReadinessResult:
    status: str
    subject: VerificationSubject
    reasons: tuple[str, ...]
    evidence_sha256s: tuple[str, ...]
    required_check_policy_sha256: str | None = None

    def validate(self) -> "ReadinessResult":
        if not isinstance(self.status, str) or self.status not in VERDICTS:
            raise ReadinessError("Readiness result status is invalid")
        self.subject.validate()
        if type(self.reasons) is not tuple or any(not isinstance(reason, str) or not reason for reason in self.reasons):
            raise ReadinessError("Readiness result reasons are invalid")
        if (self.status == "PASS" and self.reasons) or (self.status != "PASS" and not self.reasons):
            raise ReadinessError("Readiness status and explanation reasons are inconsistent")
        if (type(self.evidence_sha256s) is not tuple
                or any(not isinstance(value, str) or not SHA256.fullmatch(value) for value in self.evidence_sha256s)):
            raise ReadinessError("Readiness evidence digests are invalid")
        if self.evidence_sha256s != tuple(sorted(set(self.evidence_sha256s))):
            raise ReadinessError("Readiness evidence digests must be sorted and unique")
        if self.required_check_policy_sha256 is not None and (
                not isinstance(self.required_check_policy_sha256, str)
                or not SHA256.fullmatch(self.required_check_policy_sha256)):
            raise ReadinessError("Readiness Required Check policy digest is invalid")
        if self.status == "PASS" and self.required_check_policy_sha256 is None:
            raise ReadinessError("Readiness PASS requires an exact Required Check policy digest")
        return self

    @property
    def sha256(self) -> str:
        self.validate()
        payload = {
            "evidence_sha256s": list(self.evidence_sha256s),
            "policy_version": "PASES_REVIEW_READINESS_V1",
            "reasons": list(self.reasons),
            "required_check_policy_sha256": self.required_check_policy_sha256,
            "schema": "PASES_REVIEW_READINESS_V1",
            "status": self.status,
            "subject": self.subject.as_dict(),
        }
        return hashlib.sha256(_canonical(payload)).hexdigest()

    def payload(self) -> dict[str, Any]:
        self.validate()
        return {
            "evidence_sha256s": list(self.evidence_sha256s),
            "policy_version": "PASES_REVIEW_READINESS_V1",
            "reasons": list(self.reasons),
            "required_check_policy_sha256": self.required_check_policy_sha256,
            "schema": "PASES_REVIEW_READINESS_V1",
            "status": self.status,
            "subject": self.subject.as_dict(),
        }

    def to_bytes(self) -> bytes:
        value = self.payload()
        value["readiness_sha256"] = self.sha256
        return _canonical(value) + b"\n"

    @classmethod
    def from_bytes(cls, raw: bytes) -> "ReadinessResult":
        try:
            value = json.loads(raw.decode("utf-8", errors="strict"))
        except (ValueError, RecursionError) as exc:
            # ValueError covers bad UTF-8, bad JSON, and a number that is too long to convert.
            raise ReadinessError("Readiness result is not valid UTF-8 JSON") from exc
        expected = {
            "evidence_sha256s", "policy_version", "readiness_sha256", "reasons",
            "required_check_policy_sha256", "schema", "status", "subject",
        }
        if (not isinstance(value, dict) or set(value) != expected
                or value.get("schema") != "PASES_REVIEW_READINESS_V1"
                or value.get("policy_version") != "PASES_REVIEW_READINESS_V1"
                or not isinstance(value.get("evidence_sha256s"), list)
                or not isinstance(value.get("reasons"), list)):
            raise ReadinessError("Readiness result has unknown/missing fields or schema")
        try:
            subject = VerificationSubject.from_dict(value["subject"])
        except EvidenceError as exc:
            raise ReadinessError(f"Readiness result subject is invalid: {exc}") from exc
        result = cls(
            value["status"], subject, tuple(value["reasons"]), tuple(value["evidence_sha256s"]),
            value["required_check_policy_sha256"],
        ).validate()
        try:
            matches = value["readiness_sha256"] == result.sha256 and result.to_bytes() == raw
        except UnicodeError as exc:
            raise ReadinessError("Readiness result contains text that is not valid Unicode") from exc
        if not matches:
            raise ReadinessError("Readiness digest or canonical bytes do not match")
        return result

    @property
    def ready_for_user_review(self) -> bool:
        return self.status == "PASS"


@dataclass(frozen=True)
class FinalDeliveryResult:
    """Final gates after Review Readiness; this result never grants merge authority."""

    status: str
    subject: VerificationSubject
    user_review_sha256: str | None
    required_check_result_sha256: str | None
    branch_protection_sha256: str | None
    reasons: tuple[str, ...]
    current_base_advance_sha256: str | None = None
    review_mode: str | None = None
    current_base_sha40: str | None = None
    main_integration_sha256: str | None = None
    initial_base_proof_sha256: str | None = None

    def validate(self) -> "FinalDeliveryResult":
        self.subject.validate()
        if self.status not in {"READY_FOR_EXPLICIT_MERGE_AUTHORIZATION", "BLOCKED"}:
            raise ReadinessError("Final Delivery status is invalid")
        if type(self.reasons) is not tuple or any(not isinstance(x, str) or not x for x in self.reasons):
            raise ReadinessError("Final Delivery reasons are invalid")
        digests = (self.user_review_sha256, self.required_check_result_sha256,
                   self.branch_protection_sha256)
        if (self.current_base_advance_sha256 is not None
                and (not isinstance(self.current_base_advance_sha256, str)
                     or not SHA256.fullmatch(self.current_base_advance_sha256))):
            raise ReadinessError("Final Delivery current-base evidence digest is invalid")
        proofs = (self.main_integration_sha256, self.initial_base_proof_sha256)
        if (self.current_base_sha40 is None) != all(value is None for value in proofs):
            raise ReadinessError("Final Delivery current-base proof fields must be present together")
        if self.current_base_sha40 is not None:
            if not isinstance(self.current_base_sha40, str) or not SHA40.fullmatch(self.current_base_sha40):
                raise ReadinessError("Final Delivery current base SHA is invalid")
            if (sum(value is not None for value in proofs) != 1
                    or any(value is not None and (not isinstance(value, str) or not SHA256.fullmatch(value))
                           for value in proofs)
                    or self.current_base_advance_sha256 is not None):
                raise ReadinessError("Final Delivery current-base evidence digest is invalid")
        if self.review_mode not in {None, "solo_owner"}:
            raise ReadinessError("Final Delivery review mode is invalid")
        if self.review_mode == "solo_owner" and self.branch_protection_sha256 is not None:
            raise ReadinessError("solo_owner Final Delivery V3 cannot claim Ruleset policy evidence")
        if any(value is not None and (not isinstance(value, str) or not SHA256.fullmatch(value)) for value in digests):
            raise ReadinessError("Final Delivery evidence digest is invalid")
        required_digests = digests[:2] if self.review_mode == "solo_owner" else digests
        if ((self.status == "READY_FOR_EXPLICIT_MERGE_AUTHORIZATION") != (not self.reasons)
                or self.status == "READY_FOR_EXPLICIT_MERGE_AUTHORIZATION"
                and any(x is None for x in required_digests)):
            raise ReadinessError("Final Delivery status and evidence are inconsistent")
        return self

    @property
    def schema(self) -> str:
        if self.initial_base_proof_sha256 is not None:
            return "PASES_FINAL_DELIVERY_V5"
        if self.main_integration_sha256 is not None:
            return "PASES_FINAL_DELIVERY_V4"
        if self.review_mode == "solo_owner":
            return "PASES_FINAL_DELIVERY_V3"
        return "PASES_FINAL_DELIVERY_V2" if self.current_base_advance_sha256 else "PASES_FINAL_DELIVERY_V1"

    @property
    def sha256(self) -> str:
        self.validate()
        value = {"branch_protection_sha256": self.branch_protection_sha256,
                 "required_check_result_sha256": self.required_check_result_sha256,
                 "reasons": list(self.reasons),
                 "schema": self.schema,
                 "status": self.status, "subject": self.subject.as_dict(),
                 "user_review_sha256": self.user_review_sha256,
                 "merge_authorized": False}
        if self.current_base_advance_sha256 is not None:
            value["current_base_advance_sha256"] = self.current_base_advance_sha256
        if self.main_integration_sha256 is not None:
            value["current_base_sha40"] = self.current_base_sha40
            value["main_integration_sha256"] = self.main_integration_sha256
        if self.initial_base_proof_sha256 is not None:
            value["current_base_sha40"] = self.current_base_sha40
            value["initial_base_proof_sha256"] = self.initial_base_proof_sha256
        if self.review_mode == "solo_owner":
            value["review_mode"] = self.review_mode
        return hashlib.sha256(_canonical(value)).hexdigest()

    def as_dict(self) -> dict[str, Any]:
        self.validate()
        value = {"branch_protection_sha256": self.branch_protection_sha256,
                "final_delivery_sha256": self.sha256,
                "merge_authorized": False,
                "required_check_result_sha256": self.required_check_result_sha256,
                "reasons": list(self.reasons),
                "schema": self.schema,
                "status": self.status, "subject": self.subject.as_dict(),
                "user_review_sha256": self.user_review_sha256}
        if self.current_base_advance_sha256 is not None:
            value["current_base_advance_sha256"] = self.current_base_advance_sha256
        if self.main_integration_sha256 is not None:
            value["current_base_sha40"] = self.current_base_sha40
            value["main_integration_sha256"] = self.main_integration_sha256
        if self.initial_base_proof_sha256 is not None:
            value["current_base_sha40"] = self.current_base_sha40
            value["initial_base_proof_sha256"] = self.initial_base_proof_sha256
        if self.review_mode == "solo_owner":
            value["review_mode"] = self.review_mode
        return value


def evaluate_final_delivery(
    *,
    subject: VerificationSubject,
    user_review: Any,
    verification: VerificationResult | None,
    current_pr_head_sha40: str,
    current_pr_state: str,
    current_pr_draft: bool,
    github_review_decision: str | None,
    github_review_head_sha40: str | None,
    branch_protection: dict[str, Any] | None,
    required_check_names: Iterable[str],
    mergeable: bool | None,
    review_mode: str = "external_reviewer",
    current_base_advance: CurrentBaseAdvanceEvidence | None = None,
    main_integration: MainIntegrationEvidence | None = None,
    initial_pr_binding: PRBinding | None = None,
    current_pr_base_sha40: str | None = None,
    frozen_base_sha40: str | None = None,
) -> FinalDeliveryResult:
    """Require P-ASES review and check gates; GitHub applies its branch policy at merge time."""
    subject.validate()
    reasons: list[str] = []
    user_review_sha: str | None = None
    current_base_advance_sha: str | None = None
    main_integration_sha: str | None = None
    initial_base_sha: str | None = None
    if initial_pr_binding is not None and (current_base_advance is not None or main_integration is not None):
        reasons.append("Final Delivery cannot combine initial and continuation base proofs")
    if current_base_advance is not None and main_integration is not None:
        reasons.append("Final Delivery cannot combine Activation and main-integration base proofs")
    if current_pr_base_sha40 is not None or frozen_base_sha40 is not None:
        if (not isinstance(current_pr_base_sha40, str) or not SHA40.fullmatch(current_pr_base_sha40)
                or not isinstance(frozen_base_sha40, str) or not SHA40.fullmatch(frozen_base_sha40)):
            reasons.append("PR frozen/current base SHA readback is malformed")
        elif current_pr_base_sha40 != frozen_base_sha40:
            if main_integration is not None:
                try:
                    main_integration.validate()
                    if (main_integration.repository_full_name.casefold() != subject.repository.casefold()
                            or main_integration.issue_number != subject.issue_number
                            or main_integration.pr_number != subject.pr_number
                            or main_integration.frozen_base_sha40 != frozen_base_sha40
                            or main_integration.new_effective_base_sha40 != current_pr_base_sha40):
                        reasons.append("main-integration evidence differs from the exact Final Delivery subject")
                    else:
                        main_integration_sha = main_integration.sha256
                except ValueError:
                    reasons.append("main-integration evidence is malformed")
            elif initial_pr_binding is not None:
                try:
                    initial_pr_binding.validate()
                    proof = initial_pr_binding.initial_base_proof
                    if (proof is None or initial_pr_binding.repository != subject.repository
                            or initial_pr_binding.issue_number != subject.issue_number
                            or initial_pr_binding.pr_number != subject.pr_number
                            or initial_pr_binding.pr_head_sha40 != subject.pr_head_sha40
                            or initial_pr_binding.base_sha40 != frozen_base_sha40
                            or proof.current_base_sha40 != current_pr_base_sha40):
                        reasons.append("initial PR base proof differs from the exact Final Delivery subject")
                    else:
                        initial_base_sha = proof.sha256
                except ValueError:
                    reasons.append("initial PR base proof is malformed")
            elif current_base_advance is None:
                reasons.append("typed current-base evidence is missing from Final Delivery")
            else:
                try:
                    current_base_advance.validate()
                    if (current_base_advance.repository != subject.repository
                            or current_base_advance.issue_number != subject.issue_number
                            or current_base_advance.pr_number != subject.pr_number
                            or current_base_advance.frozen_base_sha40 != frozen_base_sha40
                            or current_base_advance.current_base_sha40 != current_pr_base_sha40):
                        reasons.append("Activation current-base evidence differs from the exact Final Delivery subject")
                    else:
                        current_base_advance_sha = current_base_advance.sha256
                except ValueError:
                    reasons.append("Activation current-base evidence is malformed")
        elif current_base_advance is not None or main_integration is not None or initial_pr_binding is not None:
            reasons.append("current-base evidence is stale for the frozen-base PR")
    elif current_base_advance is not None or main_integration is not None or initial_pr_binding is not None:
        reasons.append("PR base readback is missing for supplied current-base evidence")
    check_names = tuple(required_check_names)
    if review_mode not in {"external_reviewer", "solo_owner"}:
        reasons.append("final-delivery review mode is unknown")
    if user_review is None:
        reasons.append("exact-subject final User Review evidence is missing")
    else:
        try:
            user_review.validate()
            review_subject = user_review.subject.verification_subject
            exact_approved = user_review.status == "APPROVED" and review_subject == subject
            if not exact_approved:
                reasons.append("User Review is not APPROVED for the exact Verification subject")
            relay_evidence_ok = (
                review_mode != "solo_owner"
                or (isinstance(user_review.selected_approval_evidence, dict)
                    and user_review.selected_approval_evidence.get("evidence_type")
                    in {"PASES_USER_REVIEW_DECISION_V1", "PASES_USER_REVIEW_DECISION_V2",
                        "PASES_USER_REVIEW_DECISION_V3", "PASES_USER_REVIEW_DECISION_V4"}
                    and isinstance(user_review.selected_approval_event, str)
                    and user_review.selected_approval_event.startswith("user-review-relay:"))
            )
            if not relay_evidence_ok:
                reasons.append("solo_owner User Review lacks its typed dedicated relay carrier")
            if exact_approved and relay_evidence_ok:
                user_review_sha = user_review.sha256
        except (AttributeError, TypeError, ValueError):
            reasons.append("final User Review evidence is malformed")
    check_result_sha: str | None = None
    if not isinstance(verification, VerificationResult):
        reasons.append("current #29 Verification result is missing")
    else:
        try:
            verification.validate()
            if verification.status != "PASS" or verification.subject != subject:
                reasons.append("#29 Verification is not PASS for the exact final subject")
            elif verification.check_result_sha256 is None:
                reasons.append("#29 Required Check Run evidence is missing")
            else:
                check_result_sha = verification.check_result_sha256
            if (initial_base_sha is not None
                    and initial_base_sha not in verification.evidence_sha256s):
                reasons.append("Verification lacks the exact initial PR base proof")
        except ValueError:
            reasons.append("#29 Verification result is malformed")
    if current_pr_head_sha40 != subject.pr_head_sha40:
        reasons.append("PR HEAD changed after the final review subject")
    if current_pr_state != "open" or current_pr_draft is not False:
        reasons.append("PR is not open and non-draft")
    if (review_mode == "external_reviewer"
            and (github_review_decision != "APPROVED" or github_review_head_sha40 != subject.pr_head_sha40)):
        reasons.append("GitHub formal review decision is not APPROVED for the current HEAD")
    if review_mode == "external_reviewer" and not isinstance(branch_protection, dict):
        reasons.append("GitHub branch protection could not be read")
    elif review_mode == "external_reviewer":
        required = tuple(sorted(set(check_names)))
        status_checks = branch_protection.get("required_status_checks")
        contexts = status_checks.get("contexts") if isinstance(status_checks, dict) else None
        review_policy = branch_protection.get("required_pull_request_reviews")
        if not required or not isinstance(contexts, list) or set(contexts) != set(required):
            reasons.append("branch protection does not require the exact configured Check set")
        if (not isinstance(review_policy, dict)
                or type(review_policy.get("required_approving_review_count")) is not int
                or review_policy["required_approving_review_count"] < 1):
            reasons.append("branch protection does not require a formal pull-request review")
    protection_sha: str | None = None
    if review_mode == "external_reviewer" and isinstance(branch_protection, dict):
        protection_sha = hashlib.sha256(_canonical(branch_protection)).hexdigest()
    if mergeable is not True:
        reasons.append("GitHub has not confirmed the PR as mergeable")
    status = "BLOCKED" if reasons else "READY_FOR_EXPLICIT_MERGE_AUTHORIZATION"
    return FinalDeliveryResult(
        status, subject, user_review_sha, check_result_sha, protection_sha,
        tuple(dict.fromkeys(reasons)), current_base_advance_sha,
        "solo_owner" if review_mode == "solo_owner" else None,
        current_pr_base_sha40 if main_integration_sha is not None or initial_base_sha is not None else None,
        main_integration_sha, initial_base_sha,
    ).validate()


def _merge_check_matches(pr: PRReadback, details: Mapping[str, Any] | None) -> bool:
    return (isinstance(details, Mapping)
            and details.get("target_issue_number") == pr.issue_number
            and details.get("association_mode") == "auto_close"
            and details.get("closing_issue_numbers") == [pr.issue_number]
            and details.get("pr_base_ref") == pr.base_ref
            and details.get("pr_base_sha40") == pr.base_sha40)


def evaluate_readiness(
    *,
    subject: VerificationSubject,
    pr: PRReadback,
    pr_binding: PRBinding,
    work_context: WorkContext,
    verification: VerificationResult | None,
    acceptance: AcceptanceResult | None,
    self_audit: SelfAudit | None,
    required_item_ids: Iterable[str],
    independent_review: IndependentReview | IndependentReviewV2 | IndependentReviewV3 | None,
    required_checks_sha256: str | None,
    blocker_reasons: Iterable[str] = (),
    current_base_advance: CurrentBaseAdvanceEvidence | None = None,
    main_integration: MainIntegrationEvidence | None = None,
    initial_base_proof: InitialPRBaseProof | None = None,
    merge_details: Mapping[str, Any] | None = None,
) -> ReadinessResult:
    """Pass only when every exact-subject proof and the open PR read back agree.

    ``merge_details`` is the result of the check that a merge plan repeats. A PR
    that closes its Issue cannot pass without it, so no caller can forget it.
    """
    if not isinstance(subject, VerificationSubject):
        raise ReadinessError("Readiness requires an exact Verification subject")
    subject.validate()
    required_ids = tuple(sorted(required_item_ids))
    reasons: list[str] = []
    digest_refs: set[str] = set()
    required_check_policy_sha256: str | None = None
    for reason in blocker_reasons:
        if not isinstance(reason, str) or not reason.strip():
            raise ReadinessError("Readiness blocker reasons must be non-empty text")
        reasons.append(reason.strip())
    pr_readback_valid = False
    if not isinstance(pr, PRReadback):
        reasons.append("GitHub PR readback is missing")
    else:
        try:
            pr.validate()
            pr_readback_valid = True
            if (pr.repository != subject.repository or pr.issue_number != subject.issue_number
                    or pr.pr_number != subject.pr_number or pr.state != "open" or pr.draft
                    or pr.head_sha40 != subject.pr_head_sha40 or pr.head_repository != subject.repository
                    or pr.closing_issue_number != subject.issue_number):
                reasons.append("GitHub PR readback is not the same open, non-draft, non-fork exact subject")
            if pr.close_on_merge and not _merge_check_matches(pr, merge_details):
                reasons.append("a merge plan for this exact PR is not verified")
            digest_refs.add(hashlib.sha256(_canonical({
                "close_on_merge": pr.close_on_merge,
                "closing_issue_number": pr.closing_issue_number,
                "pr_number": pr.pr_number,
                "schema": "PASES_PR_ISSUE_ASSOCIATION_V1",
                "subject_sha256": subject.sha256,
            })).hexdigest())
        except ReadinessError as exc:
            reasons.append(f"PR readback is invalid: {exc}")

    base_advance_valid = False
    main_integration_valid = False
    if current_base_advance is not None and main_integration is not None:
        reasons.append("Readiness cannot combine Activation and main-integration base proofs")
    if current_base_advance is not None:
        try:
            current_base_advance.validate()
            base_advance_valid = (
                current_base_advance.repository == subject.repository
                and current_base_advance.issue_number == subject.issue_number
                and current_base_advance.pr_number == subject.pr_number
            )
            if not base_advance_valid:
                reasons.append("Activation current-base evidence belongs to a different repository, Issue, or PR")
        except ValueError as exc:
            reasons.append(f"Activation current-base evidence is invalid: {exc}")
    if main_integration is not None:
        try:
            main_integration.validate()
            main_integration_valid = (
                main_integration.repository_full_name.casefold() == subject.repository.casefold()
                and main_integration.issue_number == subject.issue_number
                and main_integration.pr_number == subject.pr_number
            )
            if not main_integration_valid:
                reasons.append("main-integration evidence belongs to a different repository, Issue, or PR")
        except ValueError as exc:
            reasons.append(f"main-integration evidence is invalid: {exc}")

    if initial_base_proof is not None and (current_base_advance is not None or main_integration is not None):
        reasons.append("Readiness cannot combine initial and continuation base proofs")
    base_proof_matches = False
    if not isinstance(pr_binding, PRBinding):
        reasons.append("PRBinding is missing")
    else:
        try:
            pr_binding.validate()
            base_proof_matches = False
            if (base_advance_valid and current_base_advance is not None
                    and pr_binding.current_base_sha40 == current_base_advance.current_base_sha40
                    and pr_binding.current_base_advance_sha256 == current_base_advance.sha256
                    and pr_binding.main_integration_sha256 is None
                    and current_base_advance.frozen_base_sha40 == pr_binding.base_sha40):
                base_proof_matches = True
            if (main_integration_valid and main_integration is not None
                    and pr_binding.current_base_sha40 == main_integration.new_effective_base_sha40
                    and pr_binding.main_integration_sha256 == main_integration.sha256
                    and pr_binding.current_base_advance_sha256 is None
                    and main_integration.frozen_base_sha40 == pr_binding.base_sha40
                    and pr_binding.execution_epoch_sha256 == main_integration.execution_epoch_sha256):
                base_proof_matches = True
            if (initial_base_proof is not None and pr_binding.initial_base_proof == initial_base_proof
                    and pr_binding.current_base_sha40 == initial_base_proof.current_base_sha40):
                initial_base_proof.validate()
                base_proof_matches = True
                digest_refs.add(initial_base_proof.sha256)
            proof_fields_present = (pr_binding.current_base_sha40 is not None
                                    or pr_binding.current_base_advance_sha256 is not None
                                    or pr_binding.main_integration_sha256 is not None)
            base_binding_matches = (
                pr_binding.base_sha40 == pr.base_sha40
                or (base_proof_matches and pr_binding.current_base_sha40 == pr.base_sha40)
            ) if pr_readback_valid else True
            current_proof_matches = (not proof_fields_present or base_proof_matches)
            if (pr_binding.repository != subject.repository or pr_binding.issue_number != subject.issue_number
                    or pr_binding.pr_number != subject.pr_number or pr_binding.adc_comment_id != subject.adc_comment_id
                    or pr_binding.adc_sha256 != subject.adc_sha256 or pr_binding.pr_head_sha40 != subject.pr_head_sha40
                    or (pr_readback_valid and (pr_binding.branch_ref != pr.head_ref
                        or not base_binding_matches
                        or not current_proof_matches))):
                reasons.append("PRBinding does not match the exact Verification subject")
            digest_refs.add(pr_binding.sha256)
            if base_advance_valid and current_base_advance is not None and base_proof_matches:
                digest_refs.add(current_base_advance.sha256)
            if main_integration_valid and main_integration is not None and base_proof_matches:
                digest_refs.add(main_integration.sha256)
        except CheckpointError as exc:
            reasons.append(f"PRBinding is invalid: {exc}")

    if not isinstance(work_context, WorkContext):
        reasons.append("work context is missing")
    else:
        try:
            work_context.validate()
            identity = work_context.execution_identity
            base_ref, base_sha = execution_identity_base(identity)
            identity_adc_matches = _identity_adc_matches_subject(identity, pr_binding, subject)
            if (identity.repository != subject.repository or identity.issue_number != subject.issue_number
                    or not identity_adc_matches
                    or work_context.current_head_sha40 != subject.pr_head_sha40
                    or not work_context.worktree_clean
                    or (isinstance(pr_binding, PRBinding)
                        and base_sha != pr_binding.base_sha40)
                    or (isinstance(identity, AdoptedExecutionEpoch)
                        and pr_binding.adoption_id != identity.adoption_id)
                    or (is_execution_epoch(identity)
                        and pr_binding.execution_epoch_sha256 != identity.sha256)
                    or (isinstance(identity, ExecutionBinding) and pr_binding.adoption_id is not None)
                    or (isinstance(identity, ExecutionBinding) and pr_binding.execution_epoch_sha256 is not None)
                    or (pr_readback_valid and ((base_sha != pr.base_sha40
                                               and not ((base_advance_valid and current_base_advance is not None
                                                         and current_base_advance.frozen_base_sha40 == base_sha
                                                         and current_base_advance.current_base_sha40 == pr.base_sha40)
                                                        or (main_integration_valid and main_integration is not None
                                                            and main_integration.frozen_base_sha40 == base_sha
                                                            and main_integration.new_effective_base_sha40 == pr.base_sha40)
                                                        or (initial_base_proof is not None and base_proof_matches
                                                            and initial_base_proof.current_base_sha40 == pr.base_sha40
                                                            and pr_binding.base_sha40 == base_sha)))
                                               or base_ref != pr.base_ref
                                               or work_context.branch_ref != pr.head_ref))):
                reasons.append("work context is stale, dirty, or bound to a different exact subject")
            digest_refs.add(work_context.execution_identity_sha256)
            if base_advance_valid and current_base_advance is not None:
                digest_refs.add(current_base_advance.sha256)
            if main_integration_valid and main_integration is not None:
                digest_refs.add(main_integration.sha256)
        except WorkContextError as exc:
            reasons.append(f"work context is invalid: {exc}")

    if not isinstance(verification, VerificationResult):
        reasons.append("#29 Verification result is missing")
    else:
        try:
            verification.validate()
        except ValueError as exc:
            reasons.append(f"#29 Verification result is invalid: {exc}")
        else:
            if verification.subject != subject:
                reasons.append("#29 Verification result is stale or belongs to a different exact subject")
            if verification.status != "PASS":
                reasons.append(f"Verification status is {verification.status}")
            if initial_base_proof is not None and initial_base_proof.sha256 not in verification.evidence_sha256s:
                reasons.append("Verification lacks the exact initial PR base proof")
            required_check_policy_sha256 = verification.required_check_policy_sha256
            if required_check_policy_sha256 is None or verification.check_result_sha256 is None:
                reasons.append("Verification has no trusted Required Check policy/result digest")
            digest_refs.add(verification.sha256)
            if verification.check_result_sha256 is not None:
                digest_refs.add(verification.check_result_sha256)
            if required_check_policy_sha256 is not None:
                digest_refs.add(required_check_policy_sha256)

    if not isinstance(required_checks_sha256, str) or not SHA256.fullmatch(required_checks_sha256):
        reasons.append("Required Checks result digest is missing or invalid")
    elif (verification is not None and verification.check_result_sha256 is not None
          and required_checks_sha256 != verification.check_result_sha256):
        reasons.append("Required Checks result differs from the #29 Verification readback")

    if not isinstance(acceptance, AcceptanceResult):
        reasons.append("Acceptance result is missing")
    else:
        try:
            acceptance.validate()
        except ValueError as exc:
            reasons.append(f"Acceptance result is invalid: {exc}")
        else:
            if acceptance.subject != subject:
                reasons.append("Acceptance result belongs to a different exact subject")
            if acceptance.status != "PASS":
                reasons.append(f"Acceptance status is {acceptance.status}")
            if (isinstance(verification, VerificationResult)
                    and acceptance.verification_result_sha256 != verification.sha256):
                reasons.append("Acceptance result was not evaluated from the current #29 Verification result")
            digest_refs.add(acceptance.sha256)

    if not isinstance(self_audit, SelfAudit):
        reasons.append("self-audit is missing")
    else:
        try:
                self_audit.validate(required_ids)
        except AuditError as exc:
            reasons.append(f"self-audit is incomplete or invalid: {exc}")
        else:
            if self_audit.subject != subject:
                reasons.append("self-audit belongs to a different exact subject")
            if self_audit.status != "PASS":
                reasons.append(f"self-audit status is {self_audit.status}")
            digest_refs.add(self_audit.sha256)

    if not isinstance(independent_review, (IndependentReview, IndependentReviewV2, IndependentReviewV3)):
        reasons.append("independent review artifact is missing")
    else:
        try:
            if isinstance(independent_review, IndependentReviewV3):
                independent_review.validate(required_ids)
            else:
                independent_review.validate()
        except AuditError as exc:
            reasons.append(f"independent review artifact is invalid: {exc}")
        else:
            if not isinstance(independent_review, IndependentReviewV3):
                reasons.append("independent review lacks child-authored complete review-unit coverage")
            if independent_review.subject != subject:
                reasons.append("independent review belongs to a different exact subject")
            if independent_review.verdict != "PASS":
                reasons.append(f"independent review verdict is {independent_review.verdict}")
            if independent_review.blocking_findings:
                reasons.append("independent review has unresolved blocking findings")
            digest_refs.add(independent_review.sha256)

    normalized_reasons = tuple(reasons)
    if any("status is FAIL" in reason or "verdict is FAIL" in reason for reason in reasons):
        status = "FAIL"
    elif any("CONCERNS" in reason for reason in reasons):
        status = "CONCERNS"
    elif reasons:
        status = "BLOCKED"
    else:
        status = "PASS"
    return ReadinessResult(status, subject, normalized_reasons, tuple(sorted(digest_refs)),
                           required_check_policy_sha256).validate()


def readiness_path(root: Path, result: ReadinessResult) -> Path:
    result.validate()
    return Path(root).absolute() / ".p_ases" / "readiness" / str(result.subject.issue_number) / result.subject.sha256 / f"{result.sha256}.json"


def read_readiness(path: Path) -> ReadinessResult:
    location = Path(path)
    if path_has_symlink(location):
        raise ReadinessError("Readiness path must not traverse a symbolic link")
    try:
        return ReadinessResult.from_bytes(location.read_bytes())
    except OSError as exc:
        raise ReadinessError("Readiness result is missing or unreadable") from exc


def write_readiness(path: Path, result: ReadinessResult) -> str:
    result.validate()
    destination = Path(path)
    if path_has_symlink(destination):
        raise ReadinessError("Readiness path must not traverse a symbolic link")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if path_has_symlink(destination):
        raise ReadinessError("Readiness path must not traverse a symbolic link")
    raw = result.to_bytes()
    descriptor, name = tempfile.mkstemp(prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent)
    temporary = Path(name)
    try:
        if hasattr(os, "fchmod"):
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, destination)
        except FileExistsError:
            if read_readiness(destination) != result:
                raise ReadinessError("Readiness identity exists with different bytes")
        finally:
            temporary.unlink(missing_ok=True)
    except OSError as exc:
        try:
            os.close(descriptor)
        except OSError:
            pass
        temporary.unlink(missing_ok=True)
        raise ReadinessError("could not atomically store Readiness result") from exc
    if read_readiness(destination) != result:
        raise ReadinessError("Readiness result readback changed")
    return result.sha256


@verified_reads
def exception_merge_policy(github: Any, plan: dict[str, Any]) -> dict[str, Any]:
    """Require current GitHub policy and exact-HEAD checks before an exception merge plan."""
    target, pr_number, head_sha = (
        plan["target_issue_number"], plan["pr_number"], plan["pr_head_sha40"],
    )
    details = plan["details"]
    pr = github.pull_request(pr_number)
    head = pr.get("head") if isinstance(pr, dict) else None
    base = pr.get("base") if isinstance(pr, dict) else None
    if (pr.get("number") != pr_number or pr.get("state") != "open"
            or pr.get("merged") is True or pr.get("draft") is not False
            or pr.get("mergeable") is not True or pr.get("mergeable_state") != "clean"
            or not isinstance(head, dict) or head.get("sha") != head_sha
            or not isinstance(base, dict) or base.get("ref") != details.get("pr_base_ref")
            or base.get("sha") != details.get("pr_base_sha40")):
        raise ReadinessError("GitHub has not confirmed a clean exact-HEAD exception merge subject")
    try:
        rules = github.effective_branch_rules(base["ref"])
        checks = github.check_runs_for_ref(head_sha)
    except GitHubError as exc:
        raise ReadinessError("effective branch rules or exact-HEAD Check Runs are unavailable") from exc
    try:
        protection = github.branch_protection(base["ref"])
    except GitHubError as exc:
        if exc.status_code != 404:
            raise ReadinessError("classic branch protection could not be read") from exc
        protection = None
    required: set[tuple[str, int | None]] = set()

    def add_required(context: Any, app_id: Any) -> None:
        if (not isinstance(context, str) or not context
                or app_id is not None and (type(app_id) is not int or app_id < -1 or app_id == 0)):
            raise ReadinessError("required status-check identity is invalid")
        required.add((context, None if app_id in (None, -1) else app_id))

    classic = protection.get("required_status_checks") if isinstance(protection, dict) else None
    classic_checks = classic.get("checks") if isinstance(classic, dict) else None
    if classic_checks is not None:
        if not isinstance(classic_checks, list):
            raise ReadinessError("classic branch-protection checks are malformed")
        for value in classic_checks:
            if not isinstance(value, dict):
                raise ReadinessError("classic branch-protection check identity is invalid")
            add_required(value.get("context"), value.get("app_id"))
    contexts = classic.get("contexts") if isinstance(classic, dict) else None
    if contexts is not None:
        if not isinstance(contexts, list) or any(not isinstance(name, str) or not name for name in contexts):
            raise ReadinessError("classic branch-protection required checks are malformed")
        for name in contexts:
            if not any(context == name for context, _app_id in required):
                add_required(name, None)
    for rule in rules:
        if rule.get("type") != "required_status_checks":
            continue
        params = rule.get("parameters")
        values = params.get("required_status_checks") if isinstance(params, dict) else None
        if not isinstance(values, list):
            raise ReadinessError("effective required-status-check rule is incomplete")
        for value in values:
            if not isinstance(value, dict):
                raise ReadinessError("effective required-status-check identity is invalid")
            add_required(value.get("context"), value.get("integration_id"))
    completed: set[tuple[str, int]] = set()
    check_rows: list[dict[str, Any]] = []
    for row in checks:
        if (row.get("status") != "completed"
                or row.get("conclusion") not in {"success", "neutral", "skipped"}):
            raise ReadinessError("an exact-HEAD Check Run is pending or unsuccessful")
        app = row.get("app")
        if (not isinstance(row.get("name"), str) or not isinstance(app, dict)
                or type(app.get("id")) is not int or app["id"] < 1 or row.get("head_sha") != head_sha):
            raise ReadinessError("an exact-HEAD Check Run identity is invalid")
        completed.add((row["name"], app["id"]))
        check_rows.append({"id": row["id"], "name": row["name"], "app": row["app"],
                           "status": row["status"], "conclusion": row["conclusion"],
                           "head_sha": row["head_sha"]})
    if any(not any(name == actual and (app_id is None or app_id == actual_app)
                   for actual, actual_app in completed) for name, app_id in required):
        raise ReadinessError("one or more required branch checks lack successful exact-HEAD Check Runs")
    return {
        "status": "GITHUB_MERGE_POLICY_PASS",
        "branch_ref": base["ref"], "branch_protection_sha256": hashlib.sha256(
            _canonical(protection if protection is not None else {"status": "absent"})
        ).hexdigest(),
        "effective_rules_sha256": hashlib.sha256(_canonical(rules)).hexdigest(),
        "check_runs_sha256": hashlib.sha256(
            _canonical(sorted(check_rows, key=lambda row: row["id"]))
        ).hexdigest(),
        "required_check_names": sorted({name for name, _app_id in required}),
        "required_check_identities": [list(pair) for pair in sorted((name, app_id or 0) for name, app_id in required)],
        "mergeable_state": pr["mergeable_state"],
        "merge_authorized": False,
        "issue": target,
    }


def _exception_issue_close_paths(root: Path, plan: dict[str, Any]) -> tuple[Path, Path]:
    directory = (Path(root) / ".p_ases" / "delivery" / "owner-exception-close"
                 / str(plan["target_issue_number"]))
    return (directory / f"{plan['plan_sha256']}.intent.json",
            directory / f"{plan['plan_sha256']}.applied.json")


def _read_exact_delivery_receipt(path: Path, *, root: Path, label: str) -> dict[str, Any]:
    destination, workspace = Path(os.path.abspath(path)), Path(os.path.abspath(root))
    try:
        destination.relative_to(workspace)
    except ValueError as exc:
        raise ReadinessError(f"{label} path escaped its workspace") from exc
    if path_has_symlink(destination, root=workspace) or destination.is_symlink():
        raise ReadinessError(f"{label} path traverses a symbolic link")
    if not destination.is_file():
        raise ReadinessError(f"{label} is not a regular file")
    try:
        raw = destination.read_bytes()
        value = json.loads(raw.decode("utf-8", errors="strict"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ReadinessError(f"{label} is unreadable or malformed") from exc
    if not isinstance(value, dict) or raw != _canonical(value) + b"\n":
        raise ReadinessError(f"{label} is not canonical JSON")
    return value


def _create_exact_delivery_receipt(path: Path, payload: dict[str, Any], *, root: Path, label: str) -> None:
    destination, workspace = Path(os.path.abspath(path)), Path(os.path.abspath(root))
    try:
        destination.relative_to(workspace)
    except ValueError as exc:
        raise ReadinessError(f"{label} path escaped its workspace") from exc
    if path_has_symlink(destination, root=workspace) or destination.is_symlink():
        raise ReadinessError(f"{label} path traverses a symbolic link")
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path_has_symlink(destination, root=workspace) or destination.is_symlink():
        raise ReadinessError(f"{label} path traverses a symbolic link")
    try:
        descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError as exc:
        raise ReadinessError(f"{label} already exists") from exc
    except OSError as exc:
        raise ReadinessError(f"could not create {label}") from exc
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(_canonical(payload) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
    except OSError as exc:
        raise ReadinessError(f"{label} write was interrupted") from exc
    if _read_exact_delivery_receipt(destination, root=workspace, label=label) != payload:
        raise ReadinessError(f"{label} failed exact readback")


def _exception_issue_state_triplet(github: Any, issue_number: int, repository: str) -> tuple[dict[str, Any], ...]:
    before = github.issue(issue_number)
    rows = github.issues_all()
    listed = [row for row in rows if isinstance(row, dict) and row.get("number") == issue_number]
    after = github.issue(issue_number)
    expected_repo = f"https://api.github.com/repos/{repository}"
    if len(listed) != 1:
        raise ReadinessError("Issue is missing or duplicated in the complete GitHub Issue list")

    def identity(row: dict[str, Any]) -> tuple[Any, ...]:
        if (row.get("number") != issue_number or row.get("pull_request") is not None
                or row.get("repository_url") != expected_repo
                or row.get("state") not in {"open", "closed"}
                or not isinstance(row.get("closed_at"), (str, type(None)))):
            raise ReadinessError("Issue direct/list/direct identity readback is incomplete or mismatched")
        return row.get("number"), row.get("state"), row.get("repository_url"), row.get("closed_at")

    fingerprints = (identity(before), identity(listed[0]), identity(after))
    if fingerprints[0] != fingerprints[1] or fingerprints[1] != fingerprints[2]:
        raise ReadinessError("Issue state or identity changed during direct/list/direct readback")
    return before, listed[0], after


def apply_authorized_exception_issue_close(
    root: Path, repository: str, github: Any, plan: dict[str, Any],
    approval_comment_id: int,
) -> dict[str, Any]:
    """Apply one separately approved close after a fresh exception merge readback."""
    from .owner_authorization import _validate_plan
    from .owner_consent import OwnerDecisionError, read_verified_owner_decision
    from .owner_recovery import OwnerRecoveryError, _operation_lock, exception_close_details

    plan = _validate_plan(plan)
    if (plan["operation"] != "ISSUE_CLOSE" or repository.casefold() != plan["repository"].casefold()
            or type(approval_comment_id) is not int or approval_comment_id < 1):
        raise ReadinessError("ISSUE_CLOSE apply requires the exact repository, plan and decision")
    workspace = Path(root)
    try:
        if not worktree_clean(workspace) or head_sha40(workspace) != plan["source_head_sha40"]:
            raise ReadinessError("ISSUE_CLOSE apply requires the exact clean approved source and plan")
    except GitError as exc:
        raise ReadinessError(str(exc)) from exc
    intent_path, applied_path = _exception_issue_close_paths(workspace, plan)
    issue_number, pr_number, head_sha = (
        plan["target_issue_number"], plan["pr_number"], plan["pr_head_sha40"],
    )
    intent = {
        "schema": "PASES_OWNER_EXCEPTION_ISSUE_CLOSE_INTENT_V1",
        "plan_sha256": plan["plan_sha256"],
        "approval_scope_sha256": plan["approval_scope_sha256"],
        "owner_decision_comment_id": approval_comment_id,
        "issue_number": issue_number, "pr_number": pr_number,
        "pr_head_sha40": head_sha,
        "merge_commit_sha40": plan["details"]["merge_commit_sha40"],
        "merge_subject_sha256": plan["details"]["merge_subject_sha256"],
        "exception_scope_sha256": plan["details"]["exception_scope_sha256"],
        "source_head_sha40": plan["source_head_sha40"],
    }
    try:
        with _operation_lock(workspace, issue_number, plan["plan_sha256"]):
            try:
                decision = read_verified_owner_decision(
                    github, issue_number=issue_number, owner_id=plan["owner_id"],
                    operation="ISSUE_CLOSE", subject_sha256=plan["subject_sha256"],
                    expected_pr_number=pr_number, expected_pr_head_sha40=head_sha,
                    expected_plan_sha256=plan["plan_sha256"], repository_id=plan["repository_id"],
                    expected_approval_scope_sha256=plan["approval_scope_sha256"],
                    expected_schema="PASES_OWNER_DECISION_V4",
                    allow_closed_issue_close_recovery=True,
                )
            except OwnerDecisionError as exc:
                raise ReadinessError("exact ISSUE_CLOSE V4 decision is unavailable") from exc
            if decision.comment_id != approval_comment_id:
                raise ReadinessError("ISSUE_CLOSE approval comment differs from the plan decision")
            has_intent = intent_path.exists() or intent_path.is_symlink()
            if has_intent:
                existing = _read_exact_delivery_receipt(
                    intent_path, root=workspace, label="exception Issue close Intent",
                )
                if existing != intent:
                    raise ReadinessError("ISSUE_CLOSE Intent differs from the exact approved plan")
            else:
                before, _listed, _after = _exception_issue_state_triplet(
                    github, issue_number, repository,
                )
                if before.get("state") != "open":
                    raise ReadinessError("Issue was closed without this exact durable ISSUE_CLOSE Intent")
                try:
                    details, subject = exception_close_details(
                        github, issue_number=issue_number, pr_number=pr_number,
                        pr_head_sha40=head_sha,
                    )
                except OwnerRecoveryError as exc:
                    raise ReadinessError(str(exc)) from exc
                if details != plan["details"] or subject != plan["subject_sha256"]:
                    raise ReadinessError("exception merge or completion drifted before Issue close")
                _create_exact_delivery_receipt(
                    intent_path, intent, root=workspace, label="exception Issue close Intent",
                )
                close_error: GitHubError | None = None
                try:
                    github.close_issue(issue_number)
                except GitHubError as exc:
                    close_error = exc
                before, listed, after = _exception_issue_state_triplet(github, issue_number, repository)
                if (before.get("state") != "closed" or listed.get("state") != "closed"
                        or after.get("state") != "closed" or not isinstance(after.get("closed_at"), str)):
                    raise ReadinessError(
                        "Issue close was not confirmed; durable Intent prevents another PATCH"
                        + (f" ({close_error})" if close_error else "")
                    )
            before, listed, after = _exception_issue_state_triplet(github, issue_number, repository)
            if (before.get("state") != "closed" or listed.get("state") != "closed"
                    or after.get("state") != "closed" or not isinstance(after.get("closed_at"), str)):
                raise ReadinessError("durable ISSUE_CLOSE Intent remains unresolved; no retry is permitted")
            applied = {
                "schema": "PASES_OWNER_EXCEPTION_ISSUE_CLOSE_APPLIED_V1",
                "intent_sha256": hashlib.sha256(_canonical(intent)).hexdigest(),
                "plan_sha256": plan["plan_sha256"], "issue_number": issue_number,
                "pr_number": pr_number, "pr_head_sha40": head_sha,
                "merge_commit_sha40": plan["details"]["merge_commit_sha40"],
                "closed_at": after["closed_at"], "quality_status": "NOT_RUN",
            }
            if applied_path.exists() or applied_path.is_symlink():
                if _read_exact_delivery_receipt(
                    applied_path, root=workspace, label="exception Issue close Applied",
                ) != applied:
                    raise ReadinessError("ISSUE_CLOSE Applied receipt conflicts with readback")
                status = "NOOP"
            else:
                _create_exact_delivery_receipt(
                    applied_path, applied, root=workspace, label="exception Issue close Applied",
                )
                status = "ISSUE_CLOSED"
            return {"status": status, "operation": "ISSUE_CLOSE", "issue": issue_number,
                    "pr": pr_number, "head_sha40": head_sha,
                    "merge_commit_sha40": plan["details"]["merge_commit_sha40"],
                    "owner_decision_comment_id": decision.comment_id,
                    "intent_path": str(intent_path), "applied_path": str(applied_path),
                    "quality_status": "NOT_RUN"}
    except OwnerRecoveryError as exc:
        raise ReadinessError(str(exc)) from exc
