"""Issue-neutral, owner-authorized recovery plans and phase-reentry records.

Recovery authority is intentionally separate from quality evidence.  A recovery
root can establish a new active execution start for an existing epoch, but it
never creates a normal Phase receipt or any Verification/Acceptance/Review PASS.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath
from typing import Any, Mapping

from .adc import ADCError, verify_adc
from .current_epoch import CurrentEpochError, _require_no_branch_pr, read_current_epoch
from .git import GitError, current_branch, head_sha40, verify_remote_repository, worktree_clean
from .github import GitHubError
from .issue_association import IssueAssociationError, parse_issue_association
from .owner_consent import (
    OWNER_ID, REPOSITORY_ID, SCHEMA_V4, OwnerDecisionError,
    is_production_owner_repository, owner_identity, read_verified_owner_decision, verified_exception_owner,
)
from .path_safety import path_has_symlink
from .phases import Phase, PhaseError, parse_attention_labels, parse_phase_labels
from .verification_reads import (
    shared_remote_branch_sha as remote_branch_sha, verification_read_pass, verified_reads,
)


PLAN_SCHEMA = "PASES_OWNER_AUTHORIZATION_PLAN_V2"
RECOVERY_SCOPE_SCHEMA = "PASES_OWNER_RECOVERY_SCOPE_V1"
INTENT_SCHEMA = "PASES_OWNER_RECOVERY_INTENT_V1"
APPLIED_SCHEMA = "PASES_OWNER_RECOVERY_ROOT_APPLIED_V1"
EXCEPTION_SCOPE_SCHEMA = "PASES_OWNER_EXCEPTION_SCOPE_V1"
EXCEPTION_INTENT_SCHEMA = "PASES_OWNER_EXCEPTION_INTENT_V1"
EXCEPTION_APPLIED_SCHEMA = "PASES_OWNER_EXCEPTION_APPLIED_V1"
EXCEPTION_MERGE_SCOPE_SCHEMA = "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1"
DIAGNOSTIC_SCHEMA = "PASES_RECOVERY_DIAGNOSTIC_V1"
DIAGNOSTIC_FILE_LIMIT = 64
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
SHA40 = re.compile(r"[0-9a-f]{40}\Z")
UTC = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")
PROHIBITED = (
    "PR_MERGE", "RULESET_PLAN_APPLY", "ADMIN_AUTH", "SETUP_PR_MERGE",
    "ACTIVATION_V2", "ISSUE_CLOSE", "RELEASE", "TAG_PUSH",
)
_STAGES = {"ready": 0, "intent-attempted": 1, "intent-readback": 2,
           "labels-attempted": 3, "labels-readback": 4, "applied-attempted": 5,
           "complete": 6}


class OwnerRecoveryError(ValueError):
    """Malformed recovery scope, unsafe drift or ambiguous recovery write."""


def _canonical(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")


def _payload(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _unique_pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in items:
        if key in result:
            raise OwnerRecoveryError("recovery JSON contains a duplicate key")
        result[key] = value
    return result


def _utc(value: Any, name: str) -> datetime:
    if not isinstance(value, str) or UTC.fullmatch(value) is None:
        raise OwnerRecoveryError(f"{name} must be a canonical UTC Z timestamp")
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError as exc:
        raise OwnerRecoveryError(f"{name} is invalid") from exc
    if parsed.strftime("%Y-%m-%dT%H:%M:%SZ") != value:
        raise OwnerRecoveryError(f"{name} is not canonical")
    return parsed


def _labels(issue: Any) -> tuple[str, ...]:
    rows = issue.get("labels") if isinstance(issue, dict) else None
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise OwnerRecoveryError("Issue labels are unavailable or malformed")
    names = [row.get("name") for row in rows]
    if (any(not isinstance(name, str) or not name for name in names)
            or len(names) != len(set(names))):
        raise OwnerRecoveryError("Issue labels are malformed or duplicated")
    return tuple(sorted(names))


def _phase_after(labels: tuple[str, ...], target: Phase) -> tuple[str, ...]:
    return tuple(sorted([name for name in labels if not name.startswith("phase:")]
                        + [f"phase:{target.value}"]))


def _safe_repository_relative_path(path: Any) -> bool:
    if not isinstance(path, str) or not path:
        return False
    windows_path = PureWindowsPath(path)
    return (
        not path.startswith("/")
        and "\\" not in path
        and not windows_path.drive
        and not windows_path.root
        and all(part not in {"", ".", ".."} for part in path.split("/"))
    )


def _validate_allowed_paths(paths: Any) -> list[str]:
    if not isinstance(paths, list):
        raise OwnerRecoveryError("recovery path allowlist must be a list of repository paths")
    if any(not _safe_repository_relative_path(path) for path in paths):
        raise OwnerRecoveryError("recovery path allowlist contains an unsafe repository path")
    if paths != sorted(set(paths)):
        raise OwnerRecoveryError("recovery path allowlist must be sorted and unique")
    return paths


def _issue_id(issue: Mapping[str, Any], issue_number: int, repository: str) -> int:
    if (issue.get("number") != issue_number or issue.get("state") != "open"
            or issue.get("pull_request") is not None
            or issue.get("repository_url") != f"https://api.github.com/repos/{repository}"
            or type(issue.get("id")) is not int or issue["id"] < 1):
        raise OwnerRecoveryError("target is not the exact open repository Issue")
    return issue["id"]


def _pr_facts(pr: Mapping[str, Any], issue_number: int, repository: str) -> dict[str, Any]:
    head, base = pr.get("head"), pr.get("base")
    head_repo = head.get("repo") if isinstance(head, dict) else None
    base_repo = base.get("repo") if isinstance(base, dict) else None
    head_sha = head.get("sha") if isinstance(head, dict) else None
    base_sha = base.get("sha") if isinstance(base, dict) else None
    body = pr.get("body")
    if (pr.get("state") != "open" or pr.get("draft") is not False
            or type(pr.get("id")) is not int or pr["id"] < 1
            or not isinstance(head, dict) or not isinstance(base, dict)
            or not isinstance(head_repo, dict) or head_repo.get("full_name") != repository
            or not isinstance(base_repo, dict) or base_repo.get("full_name") != repository
            or not isinstance(head_sha, str) or SHA40.fullmatch(head_sha) is None
            or not isinstance(base_sha, str) or SHA40.fullmatch(base_sha) is None
            or not isinstance(body, str)):
        raise OwnerRecoveryError("target is not the exact open non-draft same-repository PR")
    try:
        association = parse_issue_association(body, issue_number)
    except IssueAssociationError as exc:
        raise OwnerRecoveryError(f"PR association is invalid: {exc}") from exc
    return {
        "pr_database_id": pr["id"], "pr_number": pr.get("number"),
        "pr_state": pr["state"], "pr_draft": pr["draft"],
        "pr_head_sha40": head_sha, "pr_base_ref": base.get("ref"),
        "pr_base_sha40": base_sha, "pr_association": association,
    }


@verified_reads
def _snapshot(github: Any, root: Path, issue_number: int, pr_number: int | None, *,
              pre_pr_base_ref: str | None = None,
              allow_pending_recovery_operation_id: str | None = None,
              allow_pending_exception_operation_id: str | None = None) -> dict[str, Any]:
    """Read available facts without invoking quality or delivery evaluators."""
    try:
        metadata = github.repository_metadata()
        issue = github.issue(issue_number)
        pr = github.pull_request(pr_number) if pr_number is not None else None
        repository = github.repo
        if (metadata.get("full_name", "").casefold() != repository.casefold()
                or metadata.get("id") != owner_identity().repository_id
                or not isinstance(metadata.get("owner"), dict)
                or metadata["owner"].get("type") != "User"
                or metadata["owner"].get("id") != owner_identity().owner_id):
            raise OwnerRecoveryError("repository identity differs from the configured owner")
        issue_id = _issue_id(issue, issue_number, repository)
        labels = _labels(issue)
        kind_labels = [value for value in labels if value.startswith("kind:")]
        if len(kind_labels) != 1 or kind_labels[0] not in {"kind:single", "kind:child"}:
            raise OwnerRecoveryError("recovery requires one ordinary single or child Issue")
        phase = parse_phase_labels(labels).value
        if parse_attention_labels(labels):
            raise OwnerRecoveryError("attention labels block Recovery writes")
        verify_remote_repository(root, repository)
        branch = current_branch(root)
        head = head_sha40(root)
        pre_pr = None
        if pr_number is None:
            if (not isinstance(pre_pr_base_ref, str) or not pre_pr_base_ref.strip()
                    or pre_pr_base_ref == branch or not branch):
                raise OwnerRecoveryError("pre-PR exception requires distinct exact branch and base refs")
            try:
                _require_no_branch_pr(github, branch)
            except CurrentEpochError as exc:
                raise OwnerRecoveryError(str(exc)) from exc
            base_sha = remote_branch_sha(root, pre_pr_base_ref)
            if (not SHA40.fullmatch(base_sha)
                    or github.branch(pre_pr_base_ref).get("commit", {}).get("sha") != base_sha):
                raise OwnerRecoveryError("pre-PR base ref lacks exact remote readback")
            pre_pr = {"base_ref": pre_pr_base_ref, "base_sha40": base_sha,
                      "branch_ref": branch, "head_sha40": head}
            pr_data = None
        else:
            pr_data = _pr_facts(pr, issue_number, repository)
            if branch != pr.get("head", {}).get("ref") or head != pr_data["pr_head_sha40"]:
                raise OwnerRecoveryError("local branch or HEAD differs from the exact live PR subject")
        remote_head = remote_branch_sha(root, branch)
        if remote_head != head:
            raise OwnerRecoveryError("local HEAD differs from the tracked remote branch")
        adc_facts: dict[str, Any]
        try:
            adc = verify_adc(github, issue_number)
            adc_facts = {"status": adc.pointer.state, "comment_id": adc.pointer.comment_id,
                         "sha256": adc.pointer.sha256, "byte_length": adc.pointer.byte_length}
        except (ADCError, GitHubError, ValueError) as exc:
            adc_facts = {"status": "UNAVAILABLE", "reason": str(exc)}
        epoch_facts: dict[str, Any]
        try:
            epoch = read_current_epoch(
                github, root, issue_number,
                allow_pending_recovery_operation_id=allow_pending_recovery_operation_id,
                allow_pending_exception_operation_id=allow_pending_exception_operation_id,
            )
            epoch_facts = {"status": "ACTIVE_EPOCH", "id": epoch.epoch_id,
                           "sha256": epoch.sha256, "adc_comment_id": epoch.adc_comment_id,
                           "adc_sha256": epoch.adc_sha256,
                           "base_ref": epoch.base_ref, "base_sha40": epoch.base_sha40,
                           "historical_binding_provenance": epoch.historical_binding_provenance,
                           "active_phase_record_comment_id": epoch.applied_comment_id,
                           "active_phase_record_sha256": epoch.applied_body_sha256}
        except (CurrentEpochError, GitHubError, OSError, ValueError) as exc:
            epoch_facts = {"status": "UNAVAILABLE", "reason": str(exc)}
        return {
            "repository": repository, "repository_id": metadata["id"],
            "owner_id": owner_identity().owner_id, "issue_number": issue_number, "issue_id": issue_id,
            "issue_state": issue["state"], "issue_labels": list(labels),
            "phase": phase, "pr": pr_data, "branch_ref": branch,
            "local_head_sha40": head, "remote_head_sha40": remote_head,
            "epoch": epoch_facts, "adc": adc_facts,
            "frozen_base_sha40": epoch_facts.get("base_sha40"),
            **({"pre_pr": pre_pr} if pre_pr is not None else {}),
        }
    except (GitError, GitHubError, OSError, ValueError) as exc:
        if isinstance(exc, OwnerRecoveryError):
            raise
        raise OwnerRecoveryError(f"recovery plan live identity is incomplete: {exc}") from exc


@verified_exception_owner
def build_recovery_details(
    github: Any, root: Path, *, issue_number: int, pr_number: int,
    target_phase: str, allowed_paths: list[str] | tuple[str, ...],
    blockers: list[str] | tuple[str, ...], expires_at: str, max_uses: int = 1,
    now: datetime | None = None,
) -> tuple[dict[str, Any], str, str]:
    """Build a read-only exact plan payload plus its subject/scope digests."""
    snapshot = _snapshot(github, Path(root), issue_number, pr_number)
    try:
        target = Phase(target_phase)
        current = Phase(snapshot["phase"])
    except ValueError as exc:
        raise OwnerRecoveryError("recovery target or current Phase is unsupported") from exc
    if target is Phase.CLOSED or target == current:
        raise OwnerRecoveryError("recovery target must be a different active lifecycle Phase")
    paths = list(allowed_paths)
    if (any(not _safe_repository_relative_path(path) for path in paths)
            or paths != sorted(set(paths))):
        raise OwnerRecoveryError("recovery path allowlist must be sorted, unique repository paths")
    if (not isinstance(blockers, (list, tuple)) or not blockers
            or any(not isinstance(item, str) or not item.strip() for item in blockers)):
        raise OwnerRecoveryError("recovery plan must describe at least one observed blocker")
    if type(max_uses) is not int or max_uses != 1:
        raise OwnerRecoveryError("each recovery operation is limited to one use")
    expiry = _utc(expires_at, "recovery expiry")
    now_value = now or datetime.now(timezone.utc)
    if expiry <= now_value:
        raise OwnerRecoveryError("recovery plan is already expired")
    labels_before = snapshot["issue_labels"]
    labels_after = list(_phase_after(tuple(labels_before), target))
    facts = {
        "repository": snapshot["repository"], "repository_id": snapshot["repository_id"],
        "owner_id": snapshot["owner_id"], "issue_number": issue_number,
        "issue_id": snapshot["issue_id"], "issue_state": snapshot["issue_state"],
        "issue_labels": labels_before, "phase": snapshot["phase"],
        "pr": snapshot["pr"], "branch_ref": snapshot["branch_ref"],
        "local_head_sha40": snapshot["local_head_sha40"],
        "remote_head_sha40": snapshot["remote_head_sha40"],
        "epoch": snapshot["epoch"], "adc": snapshot["adc"],
    }
    body = {
        "schema": RECOVERY_SCOPE_SCHEMA, "operation": "phase-reentry",
        "facts": facts, "blockers": list(blockers), "allowed_paths": paths,
        "target_phase": target.value, "labels_before": labels_before,
        "labels_after": labels_after, "expires_at": expires_at,
        "max_uses": max_uses, "prohibited_operations": list(PROHIBITED),
        "quality_status": "NOT_RUN", "created_at": now_value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    scope = _sha(_payload(body))
    subject_payload = {"schema": "PASES_OWNER_RECOVERY_SUBJECT_V1",
                       "repository": facts["repository"], "issue_number": issue_number,
                       "pr_number": pr_number, "pr_head_sha40": facts["pr"]["pr_head_sha40"],
                       "scope_sha256": scope}
    subject = _sha(_payload(subject_payload))
    return body, subject, scope


def validate_recovery_plan(plan: Any) -> dict[str, Any]:
    """Validate the current canonical Owner Authorization plan's Recovery payload."""
    if (not isinstance(plan, dict) or plan.get("schema") != PLAN_SCHEMA
            or plan.get("operation") != "OWNER_RECOVERY"
            or not isinstance(plan.get("details"), dict)):
        raise OwnerRecoveryError("plan is not a canonical OWNER_RECOVERY authorization plan")
    details = plan["details"]
    expected = {"schema", "operation", "facts", "blockers", "allowed_paths", "target_phase",
                "labels_before", "labels_after", "expires_at", "max_uses",
                "prohibited_operations", "quality_status", "created_at", "scope_sha256"}
    if set(details) != expected or details.get("schema") != RECOVERY_SCOPE_SCHEMA:
        raise OwnerRecoveryError("Recovery plan details have unknown or missing fields")
    body = dict(details)
    scope = body.pop("scope_sha256")
    if not isinstance(scope, str) or SHA256.fullmatch(scope) is None or _sha(_payload(body)) != scope:
        raise OwnerRecoveryError("Recovery plan scope digest is invalid")
    facts = details.get("facts")
    if (not isinstance(facts, dict) or facts.get("repository") != plan.get("repository")
            or facts.get("issue_number") != plan.get("target_issue_number")
            or facts.get("issue_id", 0) < 1
            or facts.get("issue_state") != "open"
            or facts.get("phase") not in {phase.value for phase in Phase}
            or facts.get("repository_id") != owner_identity().repository_id
            or facts.get("owner_id") != owner_identity().owner_id
            or not isinstance(facts.get("pr"), dict)):
        raise OwnerRecoveryError("Recovery plan stable target identity is incomplete")
    pr = facts["pr"]
    if (pr.get("pr_number") != plan.get("pr_number")
            or pr.get("pr_head_sha40") != plan.get("pr_head_sha40")
            or not isinstance(facts.get("branch_ref"), str)
            or not SHA40.fullmatch(facts.get("local_head_sha40", ""))
            or facts.get("local_head_sha40") != plan.get("pr_head_sha40")
            or facts.get("remote_head_sha40") != facts.get("local_head_sha40")):
        raise OwnerRecoveryError("Recovery plan PR, branch, or exact HEAD identity is incomplete")
    try:
        target = Phase(details["target_phase"])
        current_phase = Phase(facts["phase"])
        before = tuple(details["labels_before"])
        after = tuple(details["labels_after"])
        if target is Phase.CLOSED or target is current_phase:
            raise OwnerRecoveryError("Recovery target must be a different active lifecycle Phase")
        if (tuple(sorted(set(before))) != before or tuple(sorted(set(after))) != after
                or parse_phase_labels(before).value != current_phase.value
                or parse_phase_labels(after) is not target
                or after != _phase_after(before, target)):
            raise OwnerRecoveryError("Recovery plan phase and complete label transition disagree")
    except (PhaseError, ValueError, TypeError) as exc:
        raise OwnerRecoveryError("Recovery plan labels are invalid") from exc
    if (details.get("operation") != "phase-reentry" or type(details.get("max_uses")) is not int
            or details.get("max_uses") != 1
            or details.get("quality_status") != "NOT_RUN"
            or details.get("prohibited_operations") != list(PROHIBITED)
            or not isinstance(details.get("blockers"), list) or not details["blockers"]
            or any(not isinstance(item, str) or not item.strip() for item in details["blockers"])):
        raise OwnerRecoveryError("Recovery operation, limits, blockers, or path scope is invalid")
    _validate_allowed_paths(details.get("allowed_paths"))
    _utc(details.get("expires_at"), "recovery expiry")
    _utc(details.get("created_at"), "recovery plan creation time")
    if plan.get("subject_sha256") != _sha(_payload({
            "schema": "PASES_OWNER_RECOVERY_SUBJECT_V1", "repository": plan["repository"],
            "issue_number": plan["target_issue_number"], "pr_number": plan["pr_number"],
            "pr_head_sha40": plan["pr_head_sha40"], "scope_sha256": scope})):
        raise OwnerRecoveryError("Recovery owner-decision subject digest is invalid")
    return plan


@verified_reads
def validate_recovery_details(github: Any, root: Path, details: Any) -> dict[str, Any]:
    """Revalidate a presented recovery scope against live subjects, without gate evaluation."""
    if not isinstance(details, dict):
        raise OwnerRecoveryError("Recovery authorization details are unavailable")
    expected = {"schema", "operation", "facts", "blockers", "allowed_paths", "target_phase",
                "labels_before", "labels_after", "expires_at", "max_uses",
                "prohibited_operations", "quality_status", "created_at", "scope_sha256"}
    if set(details) != expected:
        raise OwnerRecoveryError("Recovery authorization details have unknown or missing fields")
    body = dict(details)
    scope = body.pop("scope_sha256")
    if not isinstance(scope, str) or SHA256.fullmatch(scope) is None or _sha(_payload(body)) != scope:
        raise OwnerRecoveryError("Recovery authorization scope digest is invalid")
    facts = details.get("facts")
    if not isinstance(facts, dict):
        raise OwnerRecoveryError("Recovery plan lacks its exact fact snapshot")
    try:
        target = Phase(details.get("target_phase"))
        current_phase = Phase(facts.get("phase"))
    except (TypeError, ValueError) as exc:
        raise OwnerRecoveryError("Recovery target or current Phase is unsupported") from exc
    if target is Phase.CLOSED or target is current_phase:
        raise OwnerRecoveryError("Recovery target must be a different active lifecycle Phase")
    if (details.get("operation") != "phase-reentry" or type(details.get("max_uses")) is not int
            or details.get("max_uses") != 1
            or details.get("quality_status") != "NOT_RUN"
            or details.get("prohibited_operations") != list(PROHIBITED)
            or not isinstance(details.get("blockers"), list) or not details["blockers"]
            or any(not isinstance(item, str) or not item.strip() for item in details["blockers"])):
        raise OwnerRecoveryError("Recovery operation, limits, blockers, or path scope is invalid")
    _validate_allowed_paths(details.get("allowed_paths"))
    labels_before = details.get("labels_before")
    labels_after = details.get("labels_after")
    try:
        if (not isinstance(labels_before, list) or not isinstance(labels_after, list)
                or tuple(labels_before) != tuple(facts.get("issue_labels", ()))
                or parse_phase_labels(labels_before) is not current_phase
                or tuple(labels_after) != _phase_after(tuple(labels_before), target)):
            raise OwnerRecoveryError("Recovery label transition differs from its exact fact snapshot")
    except (TypeError, PhaseError, ValueError) as exc:
        raise OwnerRecoveryError("Recovery labels are invalid") from exc
    current = _snapshot(github, Path(root), facts.get("issue_number"),
                        facts.get("pr", {}).get("pr_number") if isinstance(facts.get("pr"), dict) else None)
    for key in ("repository", "repository_id", "owner_id", "issue_number", "issue_id", "issue_state",
                "issue_labels", "phase", "branch_ref", "local_head_sha40", "remote_head_sha40"):
        if current.get(key) != facts.get(key):
            raise OwnerRecoveryError(f"Recovery plan subject changed at {key}")
    if current["pr"] != facts.get("pr") or current["epoch"] != facts.get("epoch") or current["adc"] != facts.get("adc"):
        raise OwnerRecoveryError("Recovery plan PR, epoch, or current ADC facts changed")
    _utc(details.get("expires_at"), "recovery expiry")
    _utc(details.get("created_at"), "recovery plan creation time")
    return details


EXCEPTION_GATE_NAMES = frozenset({
    "adc", "binding", "pr_binding", "pr", "active_epoch", "verification",
    "acceptance", "independent_review", "readiness", "predecessor_phase_receipt",
})
EXCEPTION_GATE_STATUSES = frozenset({
    "missing", "invalid", "conflicting", "unavailable", "untrusted", "unmet",
})
EXCEPTION_OBSERVATION_STATUSES = EXCEPTION_GATE_STATUSES | {"verified"}


def _quality_gate_observation(root: Path, repository: str, issue_number: int, pr_number: int,
                              components: Mapping[str, Any], component: Mapping[str, Any]) -> dict[str, Any]:
    """Classify validated records against the live subject and their frozen plans."""
    from .verification_plan import read_plan, verify_plan_sources

    observation = dict(component)
    provenance = observation.get("provenance", {})
    records = observation.get("records", [])
    if not records:
        return observation
    adc, pr = components.get("adc", {}), components.get("pr", {})
    adc_id = adc.get("provenance", {}).get("comment_id")
    adc_sha, head = adc.get("sha256"), pr.get("head_sha40")
    if (adc.get("status") != "verified" or adc.get("state") != "approved"
            or pr.get("status") != "verified" or pr.get("pr_number") != pr_number
            or not isinstance(head, str) or not SHA40.fullmatch(head)):
        return {"status": "untrusted", "provenance": provenance, "records": records,
                "reason": "current approved ADC or PR subject is unavailable"}
    current = []
    for row in records:
        subject = row["subject"]
        if (subject["repository"].casefold() != repository.casefold()
                or subject["issue_number"] != issue_number or subject["pr_number"] != pr_number
                or subject["adc_comment_id"] != adc_id or subject["adc_sha256"] != adc_sha
                or subject["pr_head_sha40"] != head):
            continue
        digest = subject["plan_sha256"]
        plan_path = root / ".p_ases" / "plans" / str(issue_number) / f"{digest}.json"
        try:
            if path_has_symlink(plan_path, root=root) or not plan_path.is_file():
                raise OwnerRecoveryError("current frozen Verification Plan is unavailable")
            plan = read_plan(plan_path.read_bytes())
            if (plan.sha256 != digest or plan.repository.casefold() != subject["repository"].casefold()
                    or plan.issue_number != issue_number or plan.adc_comment_id != adc_id
                    or plan.adc_sha256 != adc_sha):
                raise OwnerRecoveryError("frozen Verification Plan differs from the current subject")
            verify_plan_sources(root.resolve(), plan)
        except (OSError, ValueError) as exc:
            return {"status": "untrusted", "provenance": provenance, "records": records,
                    "reason": str(exc)[:240]}
        current.append(row)
    if any(row["result"] == "PASS" for row in current):
        passing = next(row for row in current if row["result"] == "PASS")
        return {"status": "verified", "provenance": provenance, "records": records,
                "subject_sha256": passing["subject_sha256"],
                "record_sha256": passing["record_sha256"], "verdict": "PASS"}
    if observation.get("status") != "verified":
        return observation
    if not current:
        return {"status": "missing", "provenance": provenance, "records": records,
                "reason": "no quality record matches the current subject"}
    if len(current) != 1:
        return {"status": "conflicting", "provenance": provenance, "records": records,
                "reason": "multiple quality records match the current subject"}
    result = current[0]["result"]
    return {"status": "verified" if result == "PASS" else "unmet",
            "provenance": provenance, "records": records,
            "subject_sha256": current[0]["subject_sha256"],
            "record_sha256": current[0]["record_sha256"], "verdict": result}


def _exception_gate_observations(github: Any, root: Path, *, issue_number: int,
                                 pr_number: int | None, target_phase: str | None,
                                 gate_names: list[str],
                                 source_phase: str | None = None,
                                 pre_pr_base_ref: str | None = None,
                                 pending_operation_id: str | None = None) -> dict[str, dict[str, Any]]:
    """Read requested gate states independently; an exception cannot waive a PASS."""
    if gate_names != sorted(set(gate_names)):
        raise OwnerRecoveryError("exception gates must be a sorted unique list")
    if any(name not in EXCEPTION_GATE_NAMES for name in gate_names):
        raise OwnerRecoveryError("exception plan names an unsupported gate")
    if not gate_names:
        return {}
    diagnostic = diagnose_recovery(
        github, root, issue_number=issue_number, pr_number=pr_number,
        allow_pending_exception_operation_id=pending_operation_id,
    )
    observations: dict[str, dict[str, Any]] = {}
    for name in gate_names:
        if name == "predecessor_phase_receipt":
            if target_phase is None:
                raise OwnerRecoveryError("predecessor phase receipt requires an exact target Phase")
            snapshot = _snapshot(
                github, root, issue_number, pr_number,
                **({"pre_pr_base_ref": pre_pr_base_ref} if pr_number is None else {}),
                allow_pending_exception_operation_id=pending_operation_id,
            )
            adc = snapshot.get("adc", {})
            if adc.get("status") != "approved" or not isinstance(adc.get("comment_id"), int):
                observation = {"status": "unavailable", "provenance": "current approved ADC pointer",
                               "reason": "current approved ADC identity is unavailable"}
            else:
                try:
                    from .phase_evidence import PhaseEvidenceError, _find_receipt
                    _find_receipt(
                        github, issue_number, source=Phase(source_phase or snapshot["phase"]),
                        target=Phase(target_phase), adc_comment_id=adc["comment_id"],
                        adc_sha256=adc["sha256"],
                    )
                except (PhaseEvidenceError, GitHubError, ValueError) as exc:
                    reason = str(exc)
                    status = "missing" if " is missing " in reason else (
                        "conflicting" if "duplicated" in reason else "invalid"
                    )
                    observation = {"status": status, "provenance": "complete Issue phase-receipt history",
                                   "reason": reason[:240]}
                else:
                    observation = {"status": "verified", "provenance": "complete Issue phase-receipt history"}
        else:
            component = diagnostic["components"].get(name)
            if not isinstance(component, dict):
                observation = {"status": "unavailable", "provenance": "independent recovery diagnostic",
                               "reason": "diagnostic component is unavailable"}
            else:
                observation = {"status": component.get("status"),
                               "provenance": component.get("provenance", {})}
                if isinstance(component.get("reason"), str):
                    observation["reason"] = component["reason"][:240]
                if name in {"verification", "acceptance", "independent_review", "readiness"}:
                    observation = _quality_gate_observation(
                        Path(root), github.repo, issue_number, pr_number, diagnostic["components"], component,
                    )
        if observation["status"] not in EXCEPTION_OBSERVATION_STATUSES:
            raise OwnerRecoveryError(f"gate {name} has an unknown observation status")
        observations[name] = observation
    return observations


@verified_exception_owner
def build_exception_details(
    github: Any, root: Path, *, operation: str, issue_number: int, pr_number: int | None,
    gates: list[str], reason: str, residual_risks: list[str],
    allowed_paths: list[str], expires_at: str, pre_pr_base_ref: str | None = None,
    target_phase: str | None = None,
    pr_disposition: str | None = None, follow_up: str | None = None,
    now: datetime | None = None,
) -> tuple[dict[str, Any], str, str]:
    """Build a read-only exact-scope exception plan; this grants no authority."""
    if operation not in {"OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE"}:
        raise OwnerRecoveryError("unsupported owner exception operation")
    if pr_number is None and operation != "OWNER_EXCEPTION_CONTINUE":
        raise OwnerRecoveryError("exception completion requires an existing PR")
    snapshot = (_snapshot(github, Path(root), issue_number, pr_number, pre_pr_base_ref=pre_pr_base_ref)
                if pr_number is None else _snapshot(github, Path(root), issue_number, pr_number))
    if snapshot["epoch"].get("status") != "ACTIVE_EPOCH":
        raise OwnerRecoveryError(
            "exception is BLOCKED: no verified active execution epoch; ordinary re-entry cannot "
            "consume an exception on a V1 Binding. Restore the epoch or obtain a separately "
            "authorized epoch rebaseline/migration before planning: " +
            str(snapshot["epoch"].get("reason", "epoch unavailable"))
        )
    current_phase = Phase(snapshot["phase"])
    if operation == "OWNER_EXCEPTION_CONTINUE":
        try:
            target = Phase(target_phase)
        except (TypeError, ValueError) as exc:
            raise OwnerRecoveryError("exception continuation requires an active target Phase") from exc
        if target is Phase.CLOSED or tuple(Phase).index(target) < tuple(Phase).index(current_phase):
            raise OwnerRecoveryError("exception continuation target must be current or a later active Phase")
        labels_after = list(_phase_after(tuple(snapshot["issue_labels"]), target))
        disposition = None
        follow_up_value = None
    else:
        if target_phase is not None:
            raise OwnerRecoveryError("exception completion must not bind a target Phase")
        if (pr_disposition not in {"merge", "no_merge"}
                or not isinstance(follow_up, str) or not follow_up.strip()):
            raise OwnerRecoveryError("exception completion must select merge/no_merge and state its follow-up")
        target = None
        labels_after = list(snapshot["issue_labels"])
        disposition = pr_disposition.strip()
        follow_up_value = follow_up.strip()
    if (not isinstance(reason, str) or not reason.strip()
            or not isinstance(residual_risks, list) or not residual_risks
            or any(not isinstance(item, str) or not item.strip() for item in residual_risks)
            or residual_risks != sorted(set(residual_risks))):
        raise OwnerRecoveryError("exception plan requires a reason and sorted unique residual risks")
    paths = _validate_allowed_paths(allowed_paths)
    expiry = _utc(expires_at, "exception expiry")
    now_value = now or datetime.now(timezone.utc)
    if expiry <= now_value:
        raise OwnerRecoveryError("exception plan is already expired")
    observations = _exception_gate_observations(
        github, Path(root), issue_number=issue_number, pr_number=pr_number,
        target_phase=target_phase, gate_names=gates, pre_pr_base_ref=pre_pr_base_ref,
    )
    if any(not isinstance(value, dict) or value.get("status") not in EXCEPTION_OBSERVATION_STATUSES
           for value in observations.values()):
        raise OwnerRecoveryError("exception plan contains an invalid gate observation")
    facts = {
        "repository": snapshot["repository"], "repository_id": snapshot["repository_id"],
        "owner_id": snapshot["owner_id"], "issue_number": issue_number,
        "issue_id": snapshot["issue_id"], "issue_state": snapshot["issue_state"],
        "issue_labels": snapshot["issue_labels"], "phase": snapshot["phase"],
        "pr": snapshot["pr"], "branch_ref": snapshot["branch_ref"],
        "local_head_sha40": snapshot["local_head_sha40"],
        "remote_head_sha40": snapshot["remote_head_sha40"],
        "epoch": snapshot["epoch"], "adc": snapshot["adc"],
        **({"pre_pr": snapshot["pre_pr"]} if pr_number is None else {}),
    }
    details: dict[str, Any] = {
        "schema": EXCEPTION_SCOPE_SCHEMA, "operation": operation,
        "facts": facts, "gates": observations, "reason": reason.strip(),
        "residual_risks": residual_risks, "allowed_paths": paths,
        "target_phase": target.value if target is not None else None,
        "labels_before": list(snapshot["issue_labels"]), "labels_after": labels_after,
        "pr_disposition": disposition, "follow_up": follow_up_value,
        "expires_at": expires_at, "max_uses": 1,
        "prohibited_operations": list(PROHIBITED), "quality_status": "NOT_RUN",
        "exception_status": "EXCEPTION_CONTINUED" if operation == "OWNER_EXCEPTION_CONTINUE"
        else "EXCEPTION_COMPLETED",
        "created_at": now_value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    scope = _sha(_payload(details))
    details["scope_sha256"] = scope
    subject = _sha(_payload({
        "schema": "PASES_OWNER_EXCEPTION_SUBJECT_V1", "repository": facts["repository"],
        "issue_number": issue_number, "pr_number": pr_number,
        "pr_head_sha40": facts["pr"]["pr_head_sha40"] if facts["pr"] is not None else None,
        "operation": operation, "scope_sha256": scope,
    }))
    return details, subject, scope


def validate_exception_plan(plan: Any) -> dict[str, Any]:
    """Validate the canonical Owner Authorization envelope for an exception."""
    if (not isinstance(plan, dict) or plan.get("schema") != PLAN_SCHEMA
            or plan.get("operation") not in {"OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE"}
            or not isinstance(plan.get("details"), dict)):
        raise OwnerRecoveryError("plan is not a canonical owner exception authorization plan")
    details = plan["details"]
    expected = {
        "schema", "operation", "facts", "gates", "reason", "residual_risks", "allowed_paths",
        "target_phase", "labels_before", "labels_after", "pr_disposition", "follow_up",
        "expires_at", "max_uses", "prohibited_operations", "quality_status",
        "exception_status", "created_at", "scope_sha256",
    }
    if set(details) != expected or details.get("schema") != EXCEPTION_SCOPE_SCHEMA:
        raise OwnerRecoveryError("owner exception details have unknown or missing fields")
    body = dict(details)
    scope = body.pop("scope_sha256")
    if not isinstance(scope, str) or not SHA256.fullmatch(scope) or _sha(_payload(body)) != scope:
        raise OwnerRecoveryError("owner exception scope digest is invalid")
    facts = details.get("facts")
    if (details.get("operation") != plan.get("operation") or not isinstance(facts, dict)
            or facts.get("repository") != plan.get("repository")
            or facts.get("issue_number") != plan.get("target_issue_number")
            or facts.get("issue_state") != "open" or facts.get("repository_id") != owner_identity().repository_id
            or facts.get("owner_id") != owner_identity().owner_id or type(facts.get("issue_id")) is not int
            or facts["issue_id"] < 1):
        raise OwnerRecoveryError("owner exception Issue identity is incomplete")
    epoch = facts.get("epoch")
    if (not isinstance(epoch, dict) or epoch.get("status") != "ACTIVE_EPOCH"
            or not isinstance(epoch.get("id"), str) or not SHA256.fullmatch(epoch["id"])
            or not isinstance(epoch.get("sha256"), str) or not SHA256.fullmatch(epoch["sha256"])):
        raise OwnerRecoveryError("owner exception requires a verified active execution epoch for re-entry")
    if plan.get("pr_number") is None:
        pre = facts.get("pre_pr")
        if (plan["operation"] != "OWNER_EXCEPTION_CONTINUE" or facts.get("pr") is not None
                or plan.get("pr_head_sha40") is not None or not isinstance(pre, dict)
                or set(pre) != {"base_ref", "base_sha40", "branch_ref", "head_sha40"}
                or not isinstance(pre["base_ref"], str) or not pre["base_ref"]
                or not isinstance(pre["branch_ref"], str) or not pre["branch_ref"]
                or pre["base_ref"] == pre["branch_ref"] or pre["branch_ref"] != facts.get("branch_ref")
                or not isinstance(pre["base_sha40"], str) or not SHA40.fullmatch(pre["base_sha40"])
                or not isinstance(pre["head_sha40"], str) or not SHA40.fullmatch(pre["head_sha40"])
                or pre["head_sha40"] != facts.get("local_head_sha40")
                or pre["head_sha40"] != facts.get("remote_head_sha40")):
            raise OwnerRecoveryError("owner exception pre-PR subject is incomplete")
    elif (not isinstance(facts.get("pr"), dict)
          or facts["pr"].get("pr_number") != plan.get("pr_number")
          or facts["pr"].get("pr_head_sha40") != plan.get("pr_head_sha40")
          or facts.get("local_head_sha40") != plan.get("pr_head_sha40")
          or facts.get("remote_head_sha40") != plan.get("pr_head_sha40")
          or "pre_pr" in facts):
        raise OwnerRecoveryError("owner exception PR, branch, or HEAD identity is incomplete")
    if (not isinstance(details.get("gates"), dict)
            or set(details["gates"]) - EXCEPTION_GATE_NAMES
            or any(not isinstance(value, dict) or value.get("status") not in EXCEPTION_OBSERVATION_STATUSES
                   or not isinstance(value.get("provenance"), (str, dict))
                   for value in details["gates"].values())):
        raise OwnerRecoveryError("owner exception gate observations are malformed")
    if (not isinstance(details.get("reason"), str) or not details["reason"].strip()
            or not isinstance(details.get("residual_risks"), list) or not details["residual_risks"]
            or details["residual_risks"] != sorted(set(details["residual_risks"]))
            or any(not isinstance(value, str) or not value.strip() for value in details["residual_risks"])):
        raise OwnerRecoveryError("owner exception reason or residual risks are invalid")
    _validate_allowed_paths(details.get("allowed_paths"))
    try:
        current = Phase(facts["phase"])
        before = tuple(details["labels_before"])
        after = tuple(details["labels_after"])
        if (before != tuple(facts["issue_labels"]) or tuple(sorted(set(before))) != before
                or tuple(sorted(set(after))) != after or parse_phase_labels(before) is not current):
            raise OwnerRecoveryError("owner exception complete label snapshot is invalid")
        if plan["operation"] == "OWNER_EXCEPTION_CONTINUE":
            target = Phase(details["target_phase"])
            if (target is Phase.CLOSED or tuple(Phase).index(target) < tuple(Phase).index(current)
                    or after != _phase_after(before, target)
                    or details.get("pr_disposition") is not None or details.get("follow_up") is not None):
                raise OwnerRecoveryError("owner exception continuation target or labels are invalid")
        elif (details.get("target_phase") is not None or after != before
              or details.get("pr_disposition") not in {"merge", "no_merge"}
              or not isinstance(details.get("follow_up"), str) or not details["follow_up"].strip()):
            raise OwnerRecoveryError("owner exception completion disposition is invalid")
    except (PhaseError, TypeError, ValueError) as exc:
        if isinstance(exc, OwnerRecoveryError):
            raise
        raise OwnerRecoveryError("owner exception phase or labels are invalid") from exc
    if (type(details.get("max_uses")) is not int or details["max_uses"] != 1
            or details.get("prohibited_operations") != list(PROHIBITED)
            or details.get("quality_status") != "NOT_RUN"
            or details.get("exception_status") != ("EXCEPTION_CONTINUED"
                if plan["operation"] == "OWNER_EXCEPTION_CONTINUE" else "EXCEPTION_COMPLETED")):
        raise OwnerRecoveryError("owner exception limits or result status are invalid")
    _utc(details.get("expires_at"), "exception expiry")
    _utc(details.get("created_at"), "exception plan creation time")
    expected_subject = _sha(_payload({
        "schema": "PASES_OWNER_EXCEPTION_SUBJECT_V1", "repository": plan["repository"],
        "issue_number": plan["target_issue_number"], "pr_number": plan["pr_number"],
        "pr_head_sha40": plan["pr_head_sha40"], "operation": plan["operation"],
        "scope_sha256": scope,
    }))
    if plan.get("subject_sha256") != expected_subject:
        raise OwnerRecoveryError("owner exception decision subject digest is invalid")
    return plan


@verified_reads
def validate_exception_details(github: Any, root: Path, details: Any, *, operation: str,
                               allow_after_labels: bool = False,
                               pending_operation_id: str | None = None) -> dict[str, Any]:
    """Re-read all exact exception facts and waived gate states without writing."""
    if not isinstance(details, dict) or details.get("operation") != operation:
        raise OwnerRecoveryError("owner exception scope operation changed")
    if operation not in {"OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE"}:
        raise OwnerRecoveryError("unsupported owner exception scope")
    if not isinstance(details.get("facts"), dict):
        raise OwnerRecoveryError("owner exception facts are malformed")
    facts = details["facts"]
    issue_number = facts.get("issue_number")
    pr = facts.get("pr")
    if type(issue_number) is not int or issue_number < 1:
        raise OwnerRecoveryError("owner exception Issue is unavailable")
    if isinstance(pr, dict):
        pr_number = pr.get("pr_number")
        if type(pr_number) is not int or pr_number < 1:
            raise OwnerRecoveryError("owner exception PR is unavailable")
        current = _snapshot(github, Path(root), issue_number, pr_number,
                            allow_pending_exception_operation_id=pending_operation_id)
    else:
        pre = facts.get("pre_pr")
        if not isinstance(pre, dict) or operation != "OWNER_EXCEPTION_CONTINUE":
            raise OwnerRecoveryError("owner exception pre-PR subject is unavailable")
        pr_number = None
        current = _snapshot(github, Path(root), issue_number, None, pre_pr_base_ref=pre.get("base_ref"),
                            allow_pending_exception_operation_id=pending_operation_id)
        if current.get("pre_pr") != pre:
            raise OwnerRecoveryError("owner exception pre-PR refs changed")
    probe = dict(details)
    scope = probe.pop("scope_sha256", None)
    if not isinstance(scope, str) or _sha(_payload(probe)) != scope:
        raise OwnerRecoveryError("owner exception scope digest is invalid")
    for key in ("repository", "repository_id", "owner_id", "issue_number", "issue_id", "issue_state",
                "branch_ref", "local_head_sha40", "remote_head_sha40"):
        if current.get(key) != facts.get(key):
            raise OwnerRecoveryError(f"owner exception live subject changed at {key}")
    expected_labels = details.get("labels_after") if allow_after_labels else facts.get("issue_labels")
    expected_phase = details.get("target_phase") if allow_after_labels else facts.get("phase")
    if current.get("issue_labels") != expected_labels or current.get("phase") != expected_phase:
        raise OwnerRecoveryError("owner exception Issue labels or Phase changed")
    if current.get("pr") != facts.get("pr") or current.get("epoch") != facts.get("epoch") \
            or current.get("adc") != facts.get("adc"):
        raise OwnerRecoveryError("owner exception live PR, epoch, or ADC changed")
    if _exception_gate_observations(
            github, Path(root), issue_number=issue_number,
            pr_number=pr_number, target_phase=details.get("target_phase"),
            gate_names=sorted(details.get("gates", {})),
            source_phase=facts.get("phase"), pre_pr_base_ref=(facts.get("pre_pr") or {}).get("base_ref"),
            pending_operation_id=pending_operation_id) != details.get("gates"):
        raise OwnerRecoveryError("owner exception gate observations changed")
    return details


@verified_exception_owner
def plan_exception(
    github: Any, root: Path, *, operation: str, issue_number: int, pr_number: int | None,
    gates: list[str], reason: str, residual_risks: list[str], allowed_paths: list[str],
    expires_at: str, output: Path, pre_pr_base_ref: str | None = None, target_phase: str | None = None,
    pr_disposition: str | None = None, follow_up: str | None = None,
) -> dict[str, Any]:
    """Create one immutable, read-only Owner Exception plan."""
    from .owner_authorization import write_authorization_plan
    with verification_read_pass(github, check="owner_recovery.plan_exception", issue_number=issue_number):
        from .owner_authorization import create_authorization_plan
        details, subject, _scope = build_exception_details(
            github, root, operation=operation, issue_number=issue_number, pr_number=pr_number,
            gates=gates, reason=reason, residual_risks=residual_risks,
            allowed_paths=allowed_paths, expires_at=expires_at, target_phase=target_phase,
            pre_pr_base_ref=pre_pr_base_ref,
            pr_disposition=pr_disposition, follow_up=follow_up,
        )
        plan = create_authorization_plan(
            github, root, operation=operation, subject_sha256=subject,
            issue_number=issue_number, target_issue_number=issue_number,
            pr_number=pr_number, pr_head_sha40=(details["facts"]["pr"]["pr_head_sha40"]
                                               if details["facts"]["pr"] is not None else None),
            details=details,
        )
        validate_exception_plan(plan)
    write_authorization_plan(output, plan)
    return plan


def _record_body(schema: str, payload: Mapping[str, Any]) -> str:
    return f"<!-- {schema}\n" + _payload(dict(payload)).decode("utf-8") + "\n-->"


def _parse_record(body: Any, schema: str) -> dict[str, Any]:
    prefix = f"<!-- {schema}\n"
    if not isinstance(body, str) or not body.startswith(prefix) or not body.endswith("\n-->"):
        raise OwnerRecoveryError("Recovery comment has an unexpected schema")
    raw = body[len(prefix):-len("\n-->")].encode("utf-8")
    try:
        value = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_unique_pairs)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise OwnerRecoveryError("Recovery comment JSON is malformed") from exc
    if not isinstance(value, dict) or _payload(value) != raw:
        raise OwnerRecoveryError("Recovery comment is not canonical JSON")
    return value


def _state_path(root: Path, issue_number: int, operation_id: str) -> Path:
    return Path(root) / ".p_ases" / "state" / str(issue_number) / "owner-recovery" / f"{operation_id}.json"


def _state_path_within_root(path: Path, root: Path) -> tuple[Path, Path]:
    destination = Path(os.path.abspath(path))
    workspace = Path(os.path.abspath(root))
    try:
        destination.relative_to(workspace)
    except ValueError as exc:
        raise OwnerRecoveryError("Recovery operation state must remain within its workspace") from exc
    return destination, workspace


def _read_state(path: Path, operation_id: str, *, root: Path) -> dict[str, Any] | None:
    path, workspace = _state_path_within_root(path, root)
    if path_has_symlink(path, root=workspace) or path.is_symlink():
        raise OwnerRecoveryError("Recovery operation state path cannot contain a symlink")
    if not path.exists():
        return None
    if not path.is_file():
        raise OwnerRecoveryError("Recovery operation state is not a regular file")
    raw = path.read_bytes()
    try:
        value = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_unique_pairs)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise OwnerRecoveryError("Recovery operation state is malformed") from exc
    if not isinstance(value, dict) or _canonical(value) != raw or value.get("operation_id") != operation_id:
        raise OwnerRecoveryError("Recovery operation state does not match its exact operation")
    if value.get("stage") not in _STAGES:
        raise OwnerRecoveryError("Recovery operation state stage is invalid")
    return value


def _replace_state_file(temp_name: str, destination: Path) -> None:
    if os.name == "nt":
        # Windows cannot open a directory with os.open for POSIX-style fsync.
        # Flush the state file first, then make the replacement write-through.
        import ctypes

        move_file_ex = ctypes.WinDLL("kernel32", use_last_error=True).MoveFileExW
        move_file_ex.argtypes = (ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32)
        move_file_ex.restype = ctypes.c_int
        flags = 0x00000001 | 0x00000008  # MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH
        if not move_file_ex(temp_name, str(destination), flags):
            error = ctypes.get_last_error()
            raise OSError(error, ctypes.FormatError(error), str(destination))
        return

    os.replace(temp_name, destination)
    directory_fd = os.open(destination.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


def _set_private_file_mode(descriptor: int, path: Path) -> None:
    mode = stat.S_IRUSR | stat.S_IWUSR
    # Windows added os.fchmod in Python 3.13; use its path-based chmod API before that.
    fchmod = getattr(os, "fchmod", None)
    if callable(fchmod):
        fchmod(descriptor, mode)
    else:
        os.chmod(path, mode)


def _write_state(path: Path, value: dict[str, Any], *, root: Path) -> None:
    path, workspace = _state_path_within_root(path, root)
    if path_has_symlink(path, root=workspace) or path.is_symlink():
        raise OwnerRecoveryError("Recovery operation state path cannot contain a symlink")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path_has_symlink(path, root=workspace) or path.is_symlink():
        raise OwnerRecoveryError("Recovery operation state path cannot contain a symlink")
    raw = _canonical(value)
    fd, temp_name = tempfile.mkstemp(prefix=".recovery-", dir=path.parent)
    try:
        _set_private_file_mode(fd, Path(temp_name))
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        _replace_state_file(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise


def _set_stage(path: Path, state: dict[str, Any], stage: str, *, root: Path) -> dict[str, Any]:
    if _STAGES[stage] < _STAGES[state["stage"]]:
        raise OwnerRecoveryError("Recovery operation stage cannot move backwards")
    updated = dict(state)
    updated["stage"] = stage
    _write_state(path, updated, root=root)
    return updated


@contextmanager
def _operation_lock(root: Path, issue_number: int, operation_id: str):
    """Serialize one local Recovery operation across processes and threads."""
    lock_path, workspace = _state_path(root, issue_number, operation_id).with_suffix(".lock"), Path(root)
    lock_path, workspace = _state_path_within_root(lock_path, workspace)
    if path_has_symlink(lock_path, root=workspace) or lock_path.is_symlink():
        raise OwnerRecoveryError("Recovery operation lock path cannot contain a symlink")
    lock_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path_has_symlink(lock_path, root=workspace) or lock_path.is_symlink():
        raise OwnerRecoveryError("Recovery operation lock path cannot contain a symlink")
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(lock_path, flags, 0o600)
    except OSError as exc:
        raise OwnerRecoveryError("Recovery operation lock could not be opened safely") from exc
    locked = False
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            raise OwnerRecoveryError("Recovery operation lock is not a regular file")
        _set_private_file_mode(descriptor, lock_path)
        if os.name == "nt":
            import msvcrt
            if os.fstat(descriptor).st_size == 0:
                os.write(descriptor, b"\0")
                os.fsync(descriptor)
            os.lseek(descriptor, 0, os.SEEK_SET)
            try:
                msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise OwnerRecoveryError("this Recovery operation is already running") from exc
        else:
            import fcntl
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise OwnerRecoveryError("this Recovery operation is already running") from exc
        locked = True
        yield
    finally:
        if locked:
            if os.name == "nt":
                import msvcrt
                os.lseek(descriptor, 0, os.SEEK_SET)
                msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


def _operation_id(plan: Mapping[str, Any]) -> str:
    details = plan["details"]
    return _sha(_payload({"schema": "PASES_OWNER_RECOVERY_OPERATION_V1",
                          "plan_sha256": plan["plan_sha256"],
                          "scope_sha256": details["scope_sha256"],
                          "issue_number": plan["target_issue_number"],
                          "operation": details["operation"]}))


@verified_reads
def _read_operation_records(github: Any, issue_number: int, epoch: Any,
                            operation_id: str) -> tuple[list[tuple[int, str, dict[str, Any], dict[str, Any]]], int]:
    try:
        issue = github.issue(issue_number)
        count = issue.get("comments") if isinstance(issue, dict) else None
        if type(count) is not int or count < 1:
            raise OwnerRecoveryError("Issue comment count is unavailable")
        origin_id = int(epoch.origin["applied_comment_id"])
        rows: list[dict[str, Any]] = []
        found_origin = False
        for page in github.issue_comment_pages_newest(issue_number, count):
            if not isinstance(page, list):
                raise OwnerRecoveryError("Issue comment page is malformed")
            for row in reversed(page):
                if not isinstance(row, dict) or type(row.get("id")) is not int:
                    raise OwnerRecoveryError("Issue comment row is malformed")
                if row["id"] == origin_id:
                    found_origin = True
                    break
                body = row.get("body")
                if not isinstance(body, str):
                    raise OwnerRecoveryError("Issue comment body is malformed")
                for schema in (INTENT_SCHEMA, APPLIED_SCHEMA):
                    if body.startswith(f"<!-- {schema}\n"):
                        payload = _parse_record(body, schema)
                        if payload.get("operation_id") == operation_id:
                            rows.append({"id": row["id"], "body": body,
                                         "created_at": row.get("created_at"),
                                         "updated_at": row.get("updated_at"),
                                         "user": row.get("user"), "schema": schema,
                                         "payload": payload})
                        break
            if found_origin:
                break
        if not found_origin or github.issue(issue_number).get("comments") != count:
            raise OwnerRecoveryError("epoch origin or stable comment count is unavailable")
        rows.sort(key=lambda row: row["id"])
        fingerprints = []
        for row in rows:
            direct = github.issue_comment(issue_number, row["id"])
            if (not isinstance(direct, dict) or direct.get("id") != row["id"]
                    or direct.get("body") != row["body"]
                    or direct.get("created_at") != row["created_at"]
                    or direct.get("updated_at") != row["updated_at"]
                    or direct.get("created_at") != direct.get("updated_at")
                    or not isinstance(direct.get("user"), dict)
                    or direct["user"].get("id") != owner_identity().owner_id
                    or direct["user"].get("type") != "User"):
                raise OwnerRecoveryError("Recovery record direct/list/direct readback differs")
            fingerprints.append(_sha(_payload({"id": row["id"], "body": row["body"],
                                               "created_at": row["created_at"],
                                               "updated_at": row["updated_at"],
                                               "user_id": direct["user"]["id"]})))
        listed_again = github.issue_comments(issue_number)
        selected_again = [row for row in listed_again if isinstance(row, dict)
                          and isinstance(row.get("body"), str)
                          and row["body"].startswith((f"<!-- {INTENT_SCHEMA}\n", f"<!-- {APPLIED_SCHEMA}\n"))]
        selected_ids = []
        for row in selected_again:
            try:
                parsed = _parse_record(row.get("body"), INTENT_SCHEMA if row["body"].startswith(f"<!-- {INTENT_SCHEMA}\n") else APPLIED_SCHEMA)
            except OwnerRecoveryError:
                raise
            if parsed.get("operation_id") == operation_id:
                selected_ids.append(row.get("id"))
        if selected_ids != [row["id"] for row in rows] or github.issue(issue_number).get("comments") != count:
            raise OwnerRecoveryError("Recovery records changed during direct/list/direct readback")
        return [(row["id"], row["schema"], row["payload"], row) for row in rows], count
    except GitHubError as exc:
        raise OwnerRecoveryError(f"Recovery operation history readback failed: {exc}") from exc


def _post_once(github: Any, issue_number: int, schema: str, payload: dict[str, Any],
               epoch: Any, operation_id: str) -> tuple[int, str]:
    body = _record_body(schema, payload)
    records, _count = _read_operation_records(github, issue_number, epoch, operation_id)
    same = [row for row in records if row[1] == schema]
    if same:
        if len(same) != 1 or same[0][2] != payload or same[0][3]["body"] != body:
            raise OwnerRecoveryError("Recovery operation already has a conflicting or duplicate record")
        return same[0][0], _sha(body.encode("utf-8"))
    try:
        github.create_issue_comment(issue_number, body)
    except GitHubError as exc:
        try:
            records, _count = _read_operation_records(github, issue_number, epoch, operation_id)
        except (OwnerRecoveryError, GitHubError) as read_error:
            raise OwnerRecoveryError("Recovery POST is ambiguous; no retry was attempted") from read_error
        same = [row for row in records if row[1] == schema and row[3]["body"] == body]
        if len(same) != 1:
            raise OwnerRecoveryError("Recovery POST is ambiguous; no retry was attempted") from exc
        return same[0][0], _sha(body.encode("utf-8"))
    records, _count = _read_operation_records(github, issue_number, epoch, operation_id)
    same = [row for row in records if row[1] == schema and row[3]["body"] == body]
    if len(same) != 1:
        raise OwnerRecoveryError("Recovery POST has no unique direct/list/direct readback")
    return same[0][0], _sha(body.encode("utf-8"))


@verified_reads
def _current_snapshot_matches(github: Any, root: Path, plan: dict[str, Any], *,
                              allow_after_labels: bool = False,
                              allow_pending_recovery_operation_id: str | None = None) -> tuple[dict[str, Any], Any]:
    details = plan["details"]
    facts = details["facts"]
    current = _snapshot(
        github, root, plan["target_issue_number"], plan["pr_number"],
        allow_pending_recovery_operation_id=allow_pending_recovery_operation_id,
    )
    fields = ("repository", "repository_id", "owner_id", "issue_number", "issue_id", "issue_state",
              "branch_ref", "local_head_sha40", "remote_head_sha40")
    for key in fields:
        if current.get(key) != facts.get(key):
            raise OwnerRecoveryError(f"Recovery scope drifted at {key}")
    expected_labels = details["labels_after"] if allow_after_labels else facts["issue_labels"]
    expected_phase = details["target_phase"] if allow_after_labels else facts["phase"]
    if current.get("issue_labels") != expected_labels:
        raise OwnerRecoveryError("Recovery scope drifted at issue_labels")
    if current.get("phase") != expected_phase:
        raise OwnerRecoveryError("Recovery scope drifted at phase")
    if current["pr"] != facts["pr"] or current["epoch"] != facts["epoch"] or current["adc"] != facts["adc"]:
        raise OwnerRecoveryError("Recovery PR, epoch, or ADC facts drifted")
    try:
        epoch = read_current_epoch(
            github, root, plan["target_issue_number"],
            allow_pending_recovery_operation_id=allow_pending_recovery_operation_id,
        )
    except (CurrentEpochError, GitHubError, OSError, ValueError) as exc:
        raise OwnerRecoveryError(f"active execution epoch is unavailable: {exc}") from exc
    return current, epoch


def _apply_recovery_unlocked(github: Any, root: Path, plan: dict[str, Any], *,
                             approval_comment_id: int) -> dict[str, Any]:
    """Apply one exact owner-approved re-entry; never emit a normal PASS receipt."""
    from .owner_authorization import _validate_plan

    try:
        checked = _validate_plan(plan)
    except (TypeError, ValueError) as exc:
        raise OwnerRecoveryError(f"Owner Recovery authorization plan is invalid: {exc}") from exc
    checked = validate_recovery_plan(checked)
    details = checked["details"]
    facts = details["facts"]
    if type(approval_comment_id) is not int or approval_comment_id < 1:
        raise OwnerRecoveryError("a positive exact Owner Decision comment ID is required")
    if _utc(details["expires_at"], "recovery expiry") <= datetime.now(timezone.utc):
        raise OwnerRecoveryError("Owner Recovery authorization has expired")
    if not worktree_clean(Path(root)):
        raise OwnerRecoveryError("Recovery re-entry requires the exact clean reviewed HEAD")
    with verification_read_pass(github, check="owner_recovery.recovery_start",
                                issue_number=checked["target_issue_number"]):
        try:
            decision = read_verified_owner_decision(
                github, issue_number=checked["target_issue_number"], owner_id=owner_identity().owner_id,
                operation="OWNER_RECOVERY", subject_sha256=checked["subject_sha256"],
                expected_pr_number=checked["pr_number"], expected_pr_head_sha40=checked["pr_head_sha40"],
                expected_plan_sha256=checked["plan_sha256"], repository_id=owner_identity().repository_id,
                expected_approval_scope_sha256=checked["approval_scope_sha256"],
                expected_schema=SCHEMA_V4,
            )
        except OwnerDecisionError as exc:
            raise OwnerRecoveryError(f"exact OWNER_RECOVERY decision is unavailable: {exc}") from exc
        if decision.comment_id != approval_comment_id:
            raise OwnerRecoveryError("Owner Decision comment ID differs from the exact approved plan")
        operation_id = _operation_id(checked)
        try:
            epoch = read_current_epoch(
                github, Path(root), checked["target_issue_number"],
                allow_pending_recovery_operation_id=operation_id,
            )
        except (CurrentEpochError, GitHubError, OSError, ValueError) as exc:
            raise OwnerRecoveryError(f"active execution epoch is unavailable: {exc}") from exc
        if (epoch.epoch_id != facts.get("epoch", {}).get("id")
                or epoch.sha256 != facts.get("epoch", {}).get("sha256")):
            raise OwnerRecoveryError("recovery plan active epoch identity changed")
        state_path = _state_path(Path(root), checked["target_issue_number"], operation_id)
        state = _read_state(state_path, operation_id, root=Path(root))
        state_was_persisted = state is not None
        records, _count = _read_operation_records(github, checked["target_issue_number"], epoch, operation_id)
    intents = [row for row in records if row[1] == INTENT_SCHEMA]
    applied = [row for row in records if row[1] == APPLIED_SCHEMA]
    if len(intents) > 1 or len(applied) > 1:
        raise OwnerRecoveryError("Recovery operation has duplicate Intent or Applied evidence")
    if applied:
        if (not intents or intents[0][0] >= applied[0][0]
                or applied[0][2].get("intent_comment_id") != intents[0][0]
                or applied[0][2].get("intent_body_sha256") != _sha(intents[0][3]["body"].encode("utf-8"))
                or applied[0][2].get("operation_id") != operation_id):
            raise OwnerRecoveryError("completed Recovery evidence has a mismatched Intent")
        after = _snapshot(github, Path(root), checked["target_issue_number"], checked["pr_number"])
        after_facts = facts
        if (after["issue_labels"] != details["labels_after"]
                or after["phase"] != details["target_phase"]
                or after["repository"] != after_facts["repository"]
                or after["repository_id"] != after_facts["repository_id"]
                or after["issue_id"] != after_facts["issue_id"]
                or after["branch_ref"] != after_facts["branch_ref"]
                or after["local_head_sha40"] != after_facts["local_head_sha40"]
                or after["remote_head_sha40"] != after_facts["remote_head_sha40"]
                or after["pr"] != after_facts["pr"]
                or after["adc"] != after_facts["adc"]
                or after["epoch"].get("id") != after_facts["epoch"].get("id")
                or after["epoch"].get("sha256") != after_facts["epoch"].get("sha256")):
            raise OwnerRecoveryError("completed Recovery subject or labels changed after its Applied record")
        return {"status": "NOOP", "recovery_status": "RECOVERY_AUTHORIZED",
                "quality_status": "NOT_RUN", "operation_id": operation_id,
                "intent_comment_id": intents[0][0], "applied_comment_id": applied[0][0],
                "phase": details["target_phase"]}
    if state is None:
        if intents:
            # A unique exact Intent is durable proof that its at-most-once POST
            # completed. Reconstruct only the readback stage; never POST again.
            state = {"schema": "PASES_OWNER_RECOVERY_LOCAL_STATE_V1", "operation_id": operation_id,
                     "plan_sha256": checked["plan_sha256"], "stage": "intent-readback"}
        else:
            state = {"schema": "PASES_OWNER_RECOVERY_LOCAL_STATE_V1", "operation_id": operation_id,
                     "plan_sha256": checked["plan_sha256"], "stage": "ready"}
        _write_state(state_path, state, root=Path(root))
    elif state.get("plan_sha256") != checked["plan_sha256"]:
        raise OwnerRecoveryError("local Recovery attempt state belongs to a different plan")
    intent_payload = {
        "schema": INTENT_SCHEMA, "operation": details["operation"], "operation_id": operation_id,
        "plan_sha256": checked["plan_sha256"], "scope_sha256": details["scope_sha256"],
        "approval_scope_sha256": checked["approval_scope_sha256"],
        "repository": checked["repository"], "repository_id": checked["repository_id"],
        "issue_number": checked["target_issue_number"], "issue_id": facts["issue_id"],
        "pr_number": checked["pr_number"], "pr_database_id": facts["pr"]["pr_database_id"],
        "pr_base_ref": facts["pr"]["pr_base_ref"],
        "pr_base_sha40": facts["pr"]["pr_base_sha40"],
        "pr_association": facts["pr"]["pr_association"],
        "pr_head_sha40": checked["pr_head_sha40"], "branch_ref": facts["branch_ref"],
        "active_epoch_id": facts["epoch"].get("id"),
        "active_epoch_sha256": facts["epoch"].get("sha256"),
        "adc_comment_id": facts["adc"].get("comment_id"),
        "adc_sha256": facts["adc"].get("sha256"),
        "from_phase": facts["phase"], "to_phase": details["target_phase"],
        "labels_before": details["labels_before"], "labels_after": details["labels_after"],
        "allowed_paths": details["allowed_paths"], "blockers": details["blockers"],
        "prohibited_operations": details["prohibited_operations"],
        "owner_decision_comment_id": decision.comment_id,
        "quality_status": "NOT_RUN", "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if not intents:
        if state["stage"] != "ready":
            raise OwnerRecoveryError("Intent attempt was already made and has no unique readback")
        _current_snapshot_matches(github, Path(root), checked,
                                  allow_pending_recovery_operation_id=operation_id)
        state = _set_stage(state_path, state, "intent-attempted", root=Path(root))
        intent_id, intent_sha = _post_once(github, checked["target_issue_number"], INTENT_SCHEMA,
                                           intent_payload, epoch, operation_id)
        state = _set_stage(state_path, state, "intent-readback", root=Path(root))
    else:
        intent_id, _schema, existing_payload, existing_row = intents[0]
        intent_sha = _sha(existing_row["body"].encode("utf-8"))
        if any(existing_payload.get(key) != intent_payload.get(key)
               for key in ("operation_id", "plan_sha256", "scope_sha256", "approval_scope_sha256",
                           "repository", "repository_id",
                           "issue_number", "issue_id", "pr_number", "pr_database_id", "pr_base_ref",
                           "pr_base_sha40", "pr_association", "pr_head_sha40",
                           "branch_ref", "active_epoch_id", "active_epoch_sha256", "adc_comment_id",
                           "adc_sha256", "from_phase", "to_phase", "labels_before", "labels_after",
                           "allowed_paths", "blockers", "owner_decision_comment_id", "quality_status")):
            raise OwnerRecoveryError("existing Recovery Intent differs from this exact plan")
        intent_payload = existing_payload
        if _STAGES[state["stage"]] < _STAGES["intent-readback"]:
            state = _set_stage(state_path, state, "intent-readback", root=Path(root))
    current, epoch = _current_snapshot_matches(
        github, Path(root), checked,
        allow_after_labels=(state_was_persisted and bool(intents)
                            and _STAGES[state["stage"]] >= _STAGES["labels-attempted"]),
        allow_pending_recovery_operation_id=operation_id,
    )
    labels_now = current["issue_labels"]
    if labels_now == details["labels_before"]:
        if _STAGES[state["stage"]] >= _STAGES["labels-attempted"]:
            raise OwnerRecoveryError("label write was already attempted but its after-state is not observable; no retry")
        state = _set_stage(state_path, state, "labels-attempted", root=Path(root))
        try:
            github.replace_issue_labels(checked["target_issue_number"], list(details["labels_after"]))
        except GitHubError as exc:
            refreshed = github.issue(checked["target_issue_number"])
            if _labels(refreshed) != tuple(details["labels_after"]):
                raise OwnerRecoveryError("label PUT is ambiguous; no retry was attempted") from exc
        refreshed = github.issue(checked["target_issue_number"])
        if _labels(refreshed) != tuple(details["labels_after"]):
            raise OwnerRecoveryError("Recovery phase label readback differs from the authorized after-state")
        state = _set_stage(state_path, state, "labels-readback", root=Path(root))
    elif labels_now == details["labels_after"]:
        if _STAGES[state["stage"]] < _STAGES["labels-attempted"]:
            raise OwnerRecoveryError("after-labels exist without this operation's durable write attempt")
        state = _set_stage(state_path, state, "labels-readback", root=Path(root))
    else:
        raise OwnerRecoveryError("Issue labels are neither the exact before-state nor authorized after-state")
    with verification_read_pass(github, check="owner_recovery.recovery_readback",
                                issue_number=checked["target_issue_number"]):
        # Re-read the active epoch and the exact ADC/PR/HEAD after the one label write.
        try:
            post_epoch = read_current_epoch(
                github, Path(root), checked["target_issue_number"],
                allow_pending_recovery_operation_id=operation_id,
            )
        except (CurrentEpochError, GitHubError, OSError, ValueError) as exc:
            raise OwnerRecoveryError(f"active epoch changed or became unreadable after label write: {exc}") from exc
        if post_epoch.epoch_id != epoch.epoch_id or post_epoch.sha256 != epoch.sha256:
            raise OwnerRecoveryError("Recovery label write changed the active execution epoch")
        post_snapshot = _snapshot(
            github, Path(root), checked["target_issue_number"], checked["pr_number"],
            allow_pending_recovery_operation_id=operation_id,
        )
        if (post_snapshot["issue_labels"] != details["labels_after"]
                or post_snapshot["phase"] != details["target_phase"]
                or post_snapshot["repository"] != facts["repository"]
                or post_snapshot["repository_id"] != facts["repository_id"]
                or post_snapshot["issue_id"] != facts["issue_id"]
                or post_snapshot["branch_ref"] != facts["branch_ref"]
                or post_snapshot["local_head_sha40"] != facts["local_head_sha40"]
                or post_snapshot["remote_head_sha40"] != facts["remote_head_sha40"]
                or post_snapshot["pr"] != facts["pr"]
                or post_snapshot["adc"] != facts["adc"]):
            raise OwnerRecoveryError("Recovery subject drifted after the label write")
        records, _count = _read_operation_records(github, checked["target_issue_number"], post_epoch, operation_id)
    applied_payload = {
        "schema": APPLIED_SCHEMA, "operation": details["operation"], "operation_id": operation_id,
        "plan_sha256": checked["plan_sha256"], "scope_sha256": details["scope_sha256"],
        "approval_scope_sha256": checked["approval_scope_sha256"],
        "repository": checked["repository"], "repository_id": checked["repository_id"],
        "issue_number": checked["target_issue_number"], "issue_id": facts["issue_id"],
        "pr_number": checked["pr_number"], "pr_database_id": facts["pr"]["pr_database_id"],
        "pr_base_ref": facts["pr"]["pr_base_ref"],
        "pr_base_sha40": facts["pr"]["pr_base_sha40"],
        "pr_association": facts["pr"]["pr_association"],
        "pr_head_sha40": checked["pr_head_sha40"], "branch_ref": facts["branch_ref"],
        "active_epoch_id": post_epoch.epoch_id, "active_epoch_sha256": post_epoch.sha256,
        "adc_comment_id": facts["adc"].get("comment_id"), "adc_sha256": facts["adc"].get("sha256"),
        "intent_comment_id": intent_id, "intent_body_sha256": intent_sha,
        "from_phase": facts["phase"], "to_phase": details["target_phase"],
        "labels_before": details["labels_before"], "labels_after": details["labels_after"],
        "owner_decision_comment_id": decision.comment_id,
        "recovery_status": "RECOVERY_AUTHORIZED", "verification_status": "NOT_RUN",
        "created_at": intent_payload["created_at"],
        "applied_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    applied_existing = [row for row in records if row[1] == APPLIED_SCHEMA]
    if applied_existing:
        if len(applied_existing) != 1 or applied_existing[0][2] != applied_payload:
            # A retry after a lost Applied response must reuse the original event time,
            # not create a new claimed timestamp.
            actual = applied_existing[0][2] if len(applied_existing) == 1 else None
            if (not isinstance(actual, dict) or any(actual.get(key) != applied_payload.get(key)
                    for key in ("operation_id", "plan_sha256", "scope_sha256", "intent_comment_id",
                                "intent_body_sha256", "active_epoch_id", "active_epoch_sha256",
                                "labels_after", "recovery_status", "verification_status"))):
                raise OwnerRecoveryError("existing Recovery Applied conflicts with this operation")
        applied_id = applied_existing[0][0]
        applied_sha = _sha(applied_existing[0][3]["body"].encode("utf-8"))
        state = _set_stage(state_path, state, "complete", root=Path(root))
    else:
        if _STAGES[state["stage"]] >= _STAGES["applied-attempted"]:
            raise OwnerRecoveryError("Applied POST was already attempted and has no unique readback; no retry")
        state = _set_stage(state_path, state, "applied-attempted", root=Path(root))
        applied_id, applied_sha = _post_once(github, checked["target_issue_number"], APPLIED_SCHEMA,
                                             applied_payload, post_epoch, operation_id)
        state = _set_stage(state_path, state, "complete", root=Path(root))
    with verification_read_pass(github, check="owner_recovery.recovery_final",
                                issue_number=checked["target_issue_number"]):
        try:
            final_epoch = read_current_epoch(github, Path(root), checked["target_issue_number"])
        except (CurrentEpochError, GitHubError, OSError, ValueError) as exc:
            raise OwnerRecoveryError(f"Recovery Applied did not become a readable active root: {exc}") from exc
        if (final_epoch.epoch_id != epoch.epoch_id or final_epoch.sha256 != epoch.sha256
                or final_epoch.applied_comment_id != applied_id
                or final_epoch.applied_body_sha256 != applied_sha):
            raise OwnerRecoveryError("Recovery Applied readback differs from the exact new active root")
        final_snapshot = _snapshot(
            github, Path(root), checked["target_issue_number"], checked["pr_number"],
        )
        final_epoch_facts = final_snapshot.get("epoch", {})
        if (final_snapshot.get("repository") != facts["repository"]
                or final_snapshot.get("repository_id") != facts["repository_id"]
                or final_snapshot.get("issue_number") != checked["target_issue_number"]
                or final_snapshot.get("issue_id") != facts["issue_id"]
                or final_snapshot.get("issue_state") != "open"
                or final_snapshot.get("issue_labels") != details["labels_after"]
                or final_snapshot.get("phase") != details["target_phase"]
                or final_snapshot.get("branch_ref") != facts["branch_ref"]
                or final_snapshot.get("local_head_sha40") != facts["local_head_sha40"]
                or final_snapshot.get("remote_head_sha40") != facts["remote_head_sha40"]
                or final_snapshot.get("pr") != facts["pr"]
                or final_snapshot.get("adc") != facts["adc"]
                or final_epoch_facts.get("status") != "ACTIVE_EPOCH"
                or final_epoch_facts.get("id") != epoch.epoch_id
                or final_epoch_facts.get("sha256") != epoch.sha256
                or final_epoch_facts.get("active_phase_record_comment_id") != applied_id
                or final_epoch_facts.get("active_phase_record_sha256") != applied_sha):
            raise OwnerRecoveryError("Recovery final live subject or complete labels differ from the Applied root")
    return {"status": "RECOVERY_AUTHORIZED", "recovery_status": "RECOVERY_AUTHORIZED",
            "quality_status": "NOT_RUN", "verification_status": "NOT_RUN",
            "operation_id": operation_id, "intent_comment_id": intent_id,
            "applied_comment_id": applied_id, "phase": details["target_phase"],
            "owner_decision_comment_id": decision.comment_id}


@verified_exception_owner
def apply_recovery(github: Any, root: Path, plan: dict[str, Any], *,
                   approval_comment_id: int) -> dict[str, Any]:
    """Apply one Recovery under an OS lock so concurrent callers cannot duplicate writes."""
    from .owner_authorization import _validate_plan

    try:
        checked = validate_recovery_plan(_validate_plan(plan))
    except (TypeError, ValueError) as exc:
        raise OwnerRecoveryError(f"Owner Recovery authorization plan is invalid: {exc}") from exc
    details = checked["details"]
    if type(approval_comment_id) is not int or approval_comment_id < 1:
        raise OwnerRecoveryError("a positive exact Owner Decision comment ID is required")
    if _utc(details["expires_at"], "recovery expiry") <= datetime.now(timezone.utc):
        raise OwnerRecoveryError("Owner Recovery authorization has expired")
    try:
        decision = read_verified_owner_decision(
            github, issue_number=checked["target_issue_number"], owner_id=owner_identity().owner_id,
            operation="OWNER_RECOVERY", subject_sha256=checked["subject_sha256"],
            expected_pr_number=checked["pr_number"], expected_pr_head_sha40=checked["pr_head_sha40"],
            expected_plan_sha256=checked["plan_sha256"], repository_id=owner_identity().repository_id,
            expected_approval_scope_sha256=checked["approval_scope_sha256"],
            expected_schema=SCHEMA_V4,
        )
    except OwnerDecisionError as exc:
        raise OwnerRecoveryError(f"exact OWNER_RECOVERY decision is unavailable: {exc}") from exc
    if decision.comment_id != approval_comment_id:
        raise OwnerRecoveryError("Owner Decision comment ID differs from the exact approved plan")
    operation_id = _operation_id(checked)
    with _operation_lock(Path(root), checked["target_issue_number"], operation_id):
        return _apply_recovery_unlocked(
            github, root, checked, approval_comment_id=approval_comment_id,
        )


def _exception_operation_id(plan: Mapping[str, Any]) -> str:
    return _sha(_payload({
        "schema": "PASES_OWNER_EXCEPTION_OPERATION_V1",
        "plan_sha256": plan["plan_sha256"],
        "scope_sha256": plan["details"]["scope_sha256"],
        "issue_number": plan["target_issue_number"],
        "operation": plan["operation"],
    }))


@verified_reads
def _read_exception_records(github: Any, issue_number: int,
                            operation_id: str) -> tuple[list[tuple[int, str, dict[str, Any], dict[str, Any]]], int]:
    """Read exception journals with stable complete list and direct readbacks."""
    try:
        issue = github.issue(issue_number)
        count = issue.get("comments") if isinstance(issue, dict) else None
        first = github.issue_comments(issue_number)
        if (type(count) is not int or count < 0 or not isinstance(first, list)
                or len(first) != count):
            raise OwnerRecoveryError("owner exception comment history is incomplete")
        marked: list[dict[str, Any]] = []
        ids: list[int] = []
        for row in first:
            if not isinstance(row, dict) or type(row.get("id")) is not int or row["id"] < 1:
                raise OwnerRecoveryError("owner exception comment list is malformed")
            ids.append(row["id"])
            body = row.get("body")
            if isinstance(body, str) and body.startswith("<!-- PASES_OWNER_EXCEPTION"):
                schema = EXCEPTION_INTENT_SCHEMA if body.startswith(f"<!-- {EXCEPTION_INTENT_SCHEMA}\n") else (
                    EXCEPTION_APPLIED_SCHEMA if body.startswith(f"<!-- {EXCEPTION_APPLIED_SCHEMA}\n") else None
                )
                if schema is None:
                    raise OwnerRecoveryError("owner exception journal marker is malformed or unsupported")
                payload = _parse_record(body, schema)
                if payload.get("operation_id") == operation_id:
                    marked.append({"id": row["id"], "body": body, "created_at": row.get("created_at"),
                                   "updated_at": row.get("updated_at"), "user": row.get("user"),
                                   "schema": schema, "payload": payload})
        if ids != sorted(set(ids)):
            raise OwnerRecoveryError("owner exception comment IDs are nonmonotonic or duplicated")
        direct_before: dict[int, dict[str, Any]] = {}
        for row in marked:
            direct_before[row["id"]] = github.issue_comment(issue_number, row["id"])
        listed_again = github.issue_comments(issue_number)
        if (not isinstance(listed_again, list) or len(listed_again) != count
                or [row.get("id") for row in listed_again if isinstance(row, dict)] != ids
                or github.issue(issue_number).get("comments") != count):
            raise OwnerRecoveryError("owner exception history changed during direct/list/direct readback")
        selected_again = []
        for row in listed_again:
            body = row.get("body")
            if isinstance(body, str) and body.startswith("<!-- PASES_OWNER_EXCEPTION"):
                schema = EXCEPTION_INTENT_SCHEMA if body.startswith(f"<!-- {EXCEPTION_INTENT_SCHEMA}\n") else (
                    EXCEPTION_APPLIED_SCHEMA if body.startswith(f"<!-- {EXCEPTION_APPLIED_SCHEMA}\n") else None
                )
                if schema is None:
                    raise OwnerRecoveryError("owner exception journal marker changed or became malformed")
                payload = _parse_record(body, schema)
                if payload.get("operation_id") == operation_id:
                    selected_again.append((row["id"], schema, payload, row))
        if [row[0] for row in selected_again] != [row["id"] for row in marked]:
            raise OwnerRecoveryError("owner exception journal changed during complete history readback")
        verified: list[tuple[int, str, dict[str, Any], dict[str, Any]]] = []
        for comment_id, schema, payload, row in selected_again:
            direct = direct_before.get(comment_id)
            if (not isinstance(direct, dict) or direct.get("id") != comment_id
                    or direct.get("body") != row.get("body")
                    or direct.get("created_at") != row.get("created_at")
                    or direct.get("updated_at") != row.get("updated_at")
                    or direct.get("created_at") != direct.get("updated_at")
                    or not isinstance(direct.get("user"), dict)
                    or direct["user"].get("id") != owner_identity().owner_id
                    or direct["user"].get("type") != "User"):
                raise OwnerRecoveryError("owner exception record direct/list/direct readback differs")
            event_field = "applied_at" if schema == EXCEPTION_APPLIED_SCHEMA else "created_at"
            event_at = _utc(payload.get(event_field), f"owner exception {event_field}")
            published_at = _utc(row.get("created_at"), "owner exception comment created_at")
            delta = int((published_at - event_at).total_seconds())
            if delta < 0 or delta > 300:
                raise OwnerRecoveryError("owner exception event/publication time is outside 0..300 seconds")
            verified.append((comment_id, schema, payload, row))
        return verified, count
    except GitHubError as exc:
        raise OwnerRecoveryError(f"owner exception history readback failed: {exc}") from exc


@verified_reads
@verified_exception_owner
def exception_merge_details(github: Any, *, issue_number: int, pr_number: int,
                            pr_head_sha40: str, completion_comment_id: int | None = None,
                            allow_merged: bool = False) -> dict[str, Any]:
    """Bind a protected PR merge to one applied Owner Exception completion.

    This route requires the completion receipt to explicitly select ``merge``.
    It also requires the PR to keep the Issue open through a deferred-close
    association, so the later Issue close remains a separate authorized write.
    """
    if (type(issue_number) is not int or issue_number < 1
            or type(pr_number) is not int or pr_number < 1
            or not isinstance(pr_head_sha40, str) or SHA40.fullmatch(pr_head_sha40) is None
            or (completion_comment_id is not None
                and (type(completion_comment_id) is not int or completion_comment_id < 1))):
        raise OwnerRecoveryError("exception merge requires an exact Issue, PR, HEAD, and optional completion ID")
    issue_before = github.issue(issue_number)
    count = issue_before.get("comments") if isinstance(issue_before, dict) else None
    comments = github.issue_comments(issue_number)
    if (not isinstance(issue_before, dict) or issue_before.get("number") != issue_number
            or issue_before.get("state") != "open" or issue_before.get("repository_url")
            != f"https://api.github.com/repos/{github.repo}"
            or type(count) is not int or len(comments) != count):
        raise OwnerRecoveryError("exception merge target Issue identity or comment history is incomplete")
    candidates: list[tuple[int, dict[str, Any]]] = []
    ids: list[int] = []
    for row in comments:
        if not isinstance(row, dict) or type(row.get("id")) is not int or row["id"] < 1:
            raise OwnerRecoveryError("exception merge Issue comment list is malformed")
        ids.append(row["id"])
        body = row.get("body")
        if not isinstance(body, str) or not body.startswith(f"<!-- {EXCEPTION_APPLIED_SCHEMA}\n"):
            continue
        payload = _parse_record(body, EXCEPTION_APPLIED_SCHEMA)
        if (payload.get("operation") == "OWNER_EXCEPTION_COMPLETE"
                and payload.get("issue_number") == issue_number
                and payload.get("pr_number") == pr_number
                and payload.get("pr_head_sha40") == pr_head_sha40
                and payload.get("exception_status") == "EXCEPTION_COMPLETED"
                and payload.get("pr_disposition") == "merge"
                and (completion_comment_id is None or row["id"] == completion_comment_id)):
            candidates.append((row["id"], payload))
    if ids != sorted(set(ids)):
        raise OwnerRecoveryError("exception merge Issue comment IDs are nonmonotonic or duplicated")
    if len(candidates) != 1:
        raise OwnerRecoveryError("exception merge requires one exact applied completion that selected merge")
    applied_id, applied = candidates[0]
    operation_id = applied.get("operation_id")
    if not isinstance(operation_id, str) or not operation_id:
        raise OwnerRecoveryError("exception completion operation identity is missing")
    records, _count = _read_exception_records(github, issue_number, operation_id)
    intents = [item for item in records if item[1] == EXCEPTION_INTENT_SCHEMA]
    applied_rows = [item for item in records if item[1] == EXCEPTION_APPLIED_SCHEMA]
    if len(intents) != 1 or len(applied_rows) != 1 or applied_rows[0][0] != applied_id:
        raise OwnerRecoveryError("exception completion Intent/Applied pair is missing or duplicated")
    intent_id, _intent_schema, intent, intent_row = intents[0]
    applied_id, _applied_schema, applied, applied_row = applied_rows[0]
    expected_applied = {
        key: value for key, value in intent.items()
        if key not in {"schema", "created_at", "quality_status"}
    }
    expected_applied.update({
        "schema": EXCEPTION_APPLIED_SCHEMA,
        "intent_comment_id": intent_id,
        "intent_body_sha256": _sha(intent_row["body"].encode("utf-8")),
        "created_at": intent.get("created_at"),
        "quality_status": "NOT_RUN",
    })
    applied_without_time = dict(applied)
    applied_at = applied_without_time.pop("applied_at", None)
    if (applied_id <= intent_id or applied_without_time != expected_applied
            or not isinstance(applied_at, str)
            or applied_row.get("body") != _record_body(EXCEPTION_APPLIED_SCHEMA, applied)):
        raise OwnerRecoveryError("exception completion Intent/Applied pair does not match exact bytes")
    try:
        from .current_epoch import _verify_exception_owner_decision
        _verify_exception_owner_decision(github, issue_number, intent, owner_identity().owner_id)
    except CurrentEpochError as exc:
        raise OwnerRecoveryError("exception completion Owner Decision is not independently verified") from exc

    try:
        pr = github.pull_request(pr_number)
        head = pr.get("head") if isinstance(pr, dict) else None
        base = pr.get("base") if isinstance(pr, dict) else None
        if (pr.get("number") != pr_number
                or (not allow_merged and (pr.get("state") != "open" or pr.get("merged") is True))
                or (allow_merged and (pr.get("state") != "closed" or pr.get("merged") is not True))
                or not isinstance(head, dict) or head.get("sha") != pr_head_sha40
                or not isinstance(base, dict) or not isinstance(base.get("ref"), str)
                or not isinstance(base.get("sha"), str) or SHA40.fullmatch(base["sha"]) is None):
            raise OwnerRecoveryError("exception merge PR identity, state, or HEAD is invalid")
        if allow_merged:
            merger = pr.get("merged_by") if isinstance(pr, dict) else None
            merge_sha = pr.get("merge_commit_sha") if isinstance(pr, dict) else None
            if (not isinstance(merger, dict) or merger.get("id") != owner_identity().owner_id
                    or merger.get("type") != "User" or not isinstance(merge_sha, str)
                    or SHA40.fullmatch(merge_sha) is None):
                raise OwnerRecoveryError("exception merge readback does not identify the exact owner and merge commit")
        if (base.get("ref") != intent.get("pr_base_ref")
                or (not allow_merged and base.get("sha") != intent.get("pr_base_sha40"))):
            raise OwnerRecoveryError("exception merge PR base differs from its completion scope")
        from .owner_authorization import deferred_merge_details
        deferred = deferred_merge_details(
            github, issue_number=issue_number, pr_number=pr_number,
            pr_head_sha40=pr_head_sha40, allow_merged=allow_merged,
        )
    except GitHubError as exc:
        raise OwnerRecoveryError("exception merge PR identity or protection inputs are unavailable") from exc
    issue_after = github.issue(issue_number)
    if (issue_after.get("number") != issue_number or issue_after.get("state") != "open"
            or issue_after.get("comments") != count):
        raise OwnerRecoveryError("exception merge Issue changed during readback")
    return {
        "schema": EXCEPTION_MERGE_SCOPE_SCHEMA,
        **deferred,
        "pr_base_ref": intent["pr_base_ref"], "pr_base_sha40": intent["pr_base_sha40"],
        "exception_operation_id": operation_id,
        "exception_intent_comment_id": intent_id,
        "exception_intent_sha256": _sha(intent_row["body"].encode("utf-8")),
        "exception_applied_comment_id": applied_id,
        "exception_applied_sha256": _sha(applied_row["body"].encode("utf-8")),
        "exception_plan_sha256": applied["plan_sha256"],
        "exception_scope_sha256": applied["scope_sha256"],
        "exception_owner_decision_comment_id": applied["owner_decision_comment_id"],
        "unmet_gates": {name: observation for name, observation in applied["gates"].items()
                        if observation["status"] in EXCEPTION_GATE_STATUSES},
        "residual_risks": applied["residual_risks"],
        "follow_up": applied["follow_up"],
        "pr_disposition": applied["pr_disposition"],
    }


@verified_reads
@verified_exception_owner
def exception_close_details(github: Any, *, issue_number: int, pr_number: int,
                            pr_head_sha40: str) -> tuple[dict[str, Any], str]:
    """Build a close plan only after exact exception merge and decision readback."""
    from .owner_authorization import pr_merge_subject_sha256
    from .work import closing_issue_references

    merge_details = exception_merge_details(
        github, issue_number=issue_number, pr_number=pr_number,
        pr_head_sha40=pr_head_sha40, allow_merged=True,
    )
    merge_subject = pr_merge_subject_sha256({
        "repository": github.repo, "target_issue_number": issue_number,
        "pr_number": pr_number, "pr_head_sha40": pr_head_sha40,
        "details": merge_details,
    })
    try:
        merge_decision = read_verified_owner_decision(
            github, issue_number=issue_number, owner_id=owner_identity().owner_id,
            operation="PR_MERGE", subject_sha256=merge_subject,
            expected_pr_number=pr_number, expected_pr_head_sha40=pr_head_sha40,
            repository_id=owner_identity().repository_id, expected_schema=SCHEMA_V4,
        )
    except OwnerDecisionError as exc:
        raise OwnerRecoveryError("exception close requires the exact V4 PR_MERGE decision readback") from exc
    pr = github.pull_request(pr_number)
    merge_sha = pr.get("merge_commit_sha") if isinstance(pr, dict) else None
    issue = github.issue(issue_number)
    if (not isinstance(merge_sha, str) or SHA40.fullmatch(merge_sha) is None
            or issue.get("number") != issue_number or issue.get("state") != "open"
            or issue.get("repository_url") != f"https://api.github.com/repos/{github.repo}"):
        raise OwnerRecoveryError("exception close requires a fresh successful merge and open Issue readback")
    try:
        commit = github.commit_details(merge_sha)
    except GitHubError as exc:
        raise OwnerRecoveryError("exception merge commit details are unavailable") from exc
    message = commit.get("message") if isinstance(commit, dict) else None
    if not isinstance(message, str) or closing_issue_references(message):
        raise OwnerRecoveryError("exception merge commit message is invalid or auto-closes its Issue")
    details = {
        "schema": "PASES_OWNER_EXCEPTION_CLOSE_SCOPE_V1",
        "target_issue_number": issue_number, "pr_number": pr_number,
        "pr_head_sha40": pr_head_sha40, "merge_commit_sha40": merge_sha,
        "merge_subject_sha256": merge_subject,
        "merge_plan_sha256": merge_decision.decision.plan_sha256,
        "merge_approval_scope_sha256": merge_decision.decision.approval_scope_sha256,
        "merge_owner_decision_comment_id": merge_decision.comment_id,
        "exception_operation_id": merge_details["exception_operation_id"],
        "exception_scope_sha256": merge_details["exception_scope_sha256"],
        "exception_applied_comment_id": merge_details["exception_applied_comment_id"],
        "exception_applied_sha256": merge_details["exception_applied_sha256"],
        "follow_up": merge_details["follow_up"],
        "quality_status": "NOT_RUN",
    }
    subject = _sha(_payload({
        "schema": "PASES_OWNER_EXCEPTION_CLOSE_SUBJECT_V1",
        "repository": github.repo, "issue_number": issue_number,
        "pr_number": pr_number, "pr_head_sha40": pr_head_sha40,
        "merge_commit_sha40": merge_sha,
        "merge_subject_sha256": merge_subject,
    }))
    return details, subject


def _post_exception_once(github: Any, issue_number: int, schema: str,
                         payload: dict[str, Any], operation_id: str) -> tuple[int, str]:
    body = _record_body(schema, payload)
    records, _count = _read_exception_records(github, issue_number, operation_id)
    same = [row for row in records if row[1] == schema]
    if same:
        if len(same) != 1 or same[0][2] != payload or same[0][3].get("body") != body:
            raise OwnerRecoveryError("owner exception operation has a conflicting or duplicate record")
        return same[0][0], _sha(body.encode("utf-8"))
    try:
        github.create_issue_comment(issue_number, body)
    except GitHubError as exc:
        try:
            records, _count = _read_exception_records(github, issue_number, operation_id)
        except (OwnerRecoveryError, GitHubError) as read_error:
            raise OwnerRecoveryError("owner exception POST is ambiguous; no retry was attempted") from read_error
        same = [row for row in records if row[1] == schema and row[3].get("body") == body]
        if len(same) != 1:
            raise OwnerRecoveryError("owner exception POST is ambiguous; no retry was attempted") from exc
        return same[0][0], _sha(body.encode("utf-8"))
    records, _count = _read_exception_records(github, issue_number, operation_id)
    same = [row for row in records if row[1] == schema and row[3].get("body") == body]
    if len(same) != 1:
        raise OwnerRecoveryError("owner exception POST has no unique direct/list/direct readback")
    return same[0][0], _sha(body.encode("utf-8"))


@verified_reads
def _exception_snapshot_matches(github: Any, root: Path, plan: dict[str, Any], *,
                                after_labels: bool,
                                pending_operation_id: str | None = None) -> dict[str, Any]:
    details, facts = plan["details"], plan["details"]["facts"]
    current = _snapshot(
        github, root, plan["target_issue_number"], plan["pr_number"],
        **({"pre_pr_base_ref": facts["pre_pr"]["base_ref"]} if plan["pr_number"] is None else {}),
        allow_pending_exception_operation_id=pending_operation_id,
    )
    if current.get("pre_pr") != facts.get("pre_pr"):
        raise OwnerRecoveryError("owner exception pre-PR refs changed")
    for key in ("repository", "repository_id", "owner_id", "issue_number", "issue_id",
                "issue_state", "branch_ref", "local_head_sha40", "remote_head_sha40"):
        if current.get(key) != facts.get(key):
            raise OwnerRecoveryError(f"owner exception subject drifted at {key}")
    expected_labels = details["labels_after"] if after_labels else facts["issue_labels"]
    expected_phase = details["target_phase"] if after_labels else facts["phase"]
    if current.get("issue_labels") != expected_labels or current.get("phase") != expected_phase:
        raise OwnerRecoveryError("owner exception Issue labels or Phase drifted")
    if current.get("pr") != facts["pr"] or current.get("adc") != facts["adc"]:
        raise OwnerRecoveryError("owner exception PR or current ADC changed")
    epoch_keys = ("status", "id", "sha256", "adc_comment_id", "adc_sha256", "base_ref", "base_sha40")
    epoch = current.get("epoch", {})
    planned_epoch = facts.get("epoch", {})
    changed = [key for key in epoch_keys if epoch.get(key) != planned_epoch.get(key)]
    if changed:
        raise OwnerRecoveryError(f"owner exception active epoch identity changed at {', '.join(changed)}: "
                                 f"{epoch.get('reason', epoch.get('status'))}")
    return current


def _apply_exception_unlocked(github: Any, root: Path, plan: dict[str, Any], *,
                              approval_comment_id: int) -> dict[str, Any]:
    from .owner_authorization import _validate_plan

    try:
        checked = validate_exception_plan(_validate_plan(plan))
    except (TypeError, ValueError) as exc:
        raise OwnerRecoveryError(f"owner exception authorization plan is invalid: {exc}") from exc
    details = checked["details"]
    if _utc(details["expires_at"], "exception expiry") <= datetime.now(timezone.utc):
        raise OwnerRecoveryError("owner exception authorization has expired")
    if not worktree_clean(Path(root)):
        raise OwnerRecoveryError("owner exception requires the exact clean reviewed HEAD")
    operation_id = _exception_operation_id(checked)
    with verification_read_pass(github, check="owner_recovery.exception_start",
                                issue_number=checked["target_issue_number"]):
        try:
            decision = read_verified_owner_decision(
                github, issue_number=checked["target_issue_number"], owner_id=owner_identity().owner_id,
                operation=checked["operation"], subject_sha256=checked["subject_sha256"],
                expected_pr_number=checked["pr_number"], expected_pr_head_sha40=checked["pr_head_sha40"],
                expected_plan_sha256=checked["plan_sha256"], repository_id=owner_identity().repository_id,
                expected_approval_scope_sha256=checked["approval_scope_sha256"],
                expected_schema=SCHEMA_V4,
            )
        except (OwnerDecisionError, OwnerRecoveryError) as exc:
            raise OwnerRecoveryError(f"exact {checked['operation']} decision or live scope is unavailable: {exc}") from exc
        if decision.comment_id != approval_comment_id:
            raise OwnerRecoveryError("Owner Decision comment ID differs from the exact approved plan")
        records, _count = _read_exception_records(github, checked["target_issue_number"], operation_id)
        intents = [row for row in records if row[1] == EXCEPTION_INTENT_SCHEMA]
        applied = [row for row in records if row[1] == EXCEPTION_APPLIED_SCHEMA]
        if len(intents) > 1 or len(applied) > 1:
            raise OwnerRecoveryError("owner exception has duplicate Intent or Applied records")
        current_issue = github.issue(checked["target_issue_number"])
        after_label_state = (
            checked["operation"] == "OWNER_EXCEPTION_CONTINUE" and bool(intents or applied)
            and _labels(current_issue) == tuple(details["labels_after"])
        )
        if not applied:
            validate_exception_details(
                github, root, details, operation=checked["operation"],
                allow_after_labels=after_label_state,
                pending_operation_id=operation_id if intents else None,
            )
    state_path = _state_path(Path(root), checked["target_issue_number"], operation_id)
    state = _read_state(state_path, operation_id, root=Path(root))
    if applied:
        expected_applied = {
            key: value for key, value in intents[0][2].items()
            if key not in {"schema", "created_at", "quality_status"}
        } if intents else {}
        expected_applied.update({
            "schema": EXCEPTION_APPLIED_SCHEMA,
            "intent_comment_id": intents[0][0] if intents else None,
            "intent_body_sha256": (_sha(intents[0][3]["body"].encode("utf-8")) if intents else None),
            "created_at": intents[0][2].get("created_at") if intents else None, "quality_status": "NOT_RUN",
        })
        actual_applied = dict(applied[0][2])
        applied_at = actual_applied.pop("applied_at", None)
        if (not intents or intents[0][0] >= applied[0][0]
                or applied[0][2].get("intent_comment_id") != intents[0][0]
                or applied[0][2].get("intent_body_sha256") != _sha(intents[0][3]["body"].encode("utf-8"))
                or applied[0][2].get("operation_id") != operation_id
                or applied[0][2].get("plan_sha256") != checked["plan_sha256"]
                or applied[0][2].get("scope_sha256") != details["scope_sha256"]
                or applied[0][2].get("exception_status") != details["exception_status"]
                or actual_applied != expected_applied
                or not isinstance(applied_at, str)):
            raise OwnerRecoveryError("completed owner exception has a mismatched Intent/Applied pair")
        current = _exception_snapshot_matches(
            github, Path(root), checked,
            after_labels=checked["operation"] == "OWNER_EXCEPTION_CONTINUE",
        )
        if checked["operation"] == "OWNER_EXCEPTION_CONTINUE":
            epoch = current.get("epoch", {})
            if checked["pr_number"] is None and epoch.get("status") != "ACTIVE_EPOCH":
                if epoch != details["facts"]["epoch"]:
                    raise OwnerRecoveryError("completed pre-PR exception epoch changed")
            elif (epoch.get("active_phase_record_comment_id") != applied[0][0]
                    or epoch.get("active_phase_record_sha256") != _sha(applied[0][3]["body"].encode("utf-8"))):
                raise OwnerRecoveryError("completed exception is not the current active epoch root")
        return {"status": "NOOP", "exception_status": details["exception_status"],
                "quality_status": "NOT_RUN", "operation_id": operation_id,
                "intent_comment_id": intents[0][0], "applied_comment_id": applied[0][0],
                "owner_decision_comment_id": decision.comment_id}
    if state is None:
        state = {"schema": "PASES_OWNER_RECOVERY_LOCAL_STATE_V1", "operation_id": operation_id,
                 "plan_sha256": checked["plan_sha256"], "stage": "intent-readback" if intents else "ready"}
        _write_state(state_path, state, root=Path(root))
    elif state.get("plan_sha256") != checked["plan_sha256"]:
        raise OwnerRecoveryError("owner exception local attempt state belongs to another plan")
    intent_payload = {
        "schema": EXCEPTION_INTENT_SCHEMA, "operation": checked["operation"],
        "operation_id": operation_id, "plan_sha256": checked["plan_sha256"],
        "scope_sha256": details["scope_sha256"],
        "approval_scope_sha256": checked["approval_scope_sha256"],
        "repository": checked["repository"], "repository_id": checked["repository_id"],
        "issue_number": checked["target_issue_number"], "issue_id": details["facts"]["issue_id"],
        "pr_number": checked["pr_number"],
        "pr_database_id": details["facts"]["pr"]["pr_database_id"] if checked["pr_number"] is not None else None,
        "pr_base_ref": (details["facts"]["pr"]["pr_base_ref"] if checked["pr_number"] is not None
                        else details["facts"]["pre_pr"]["base_ref"]),
        "pr_base_sha40": (details["facts"]["pr"]["pr_base_sha40"] if checked["pr_number"] is not None
                          else details["facts"]["pre_pr"]["base_sha40"]),
        "pr_association": (details["facts"]["pr"]["pr_association"] if checked["pr_number"] is not None else None),
        **({"pre_pr_subject": details["facts"]["pre_pr"]} if checked["pr_number"] is None else {}),
        "pr_head_sha40": checked["pr_head_sha40"], "branch_ref": details["facts"]["branch_ref"],
        "active_epoch_id": details["facts"]["epoch"].get("id"),
        "active_epoch_sha256": details["facts"]["epoch"].get("sha256"),
        "adc_comment_id": details["facts"]["adc"].get("comment_id"),
        "adc_sha256": details["facts"]["adc"].get("sha256"),
        "from_phase": details["facts"]["phase"], "to_phase": details["target_phase"],
        "labels_before": details["labels_before"], "labels_after": details["labels_after"],
        "gates": details["gates"], "reason": details["reason"],
        "residual_risks": details["residual_risks"], "allowed_paths": details["allowed_paths"],
        "pr_disposition": details["pr_disposition"], "follow_up": details["follow_up"],
        "expires_at": details["expires_at"], "exception_status": details["exception_status"],
        "prohibited_operations": details["prohibited_operations"],
        "owner_decision_comment_id": decision.comment_id,
        "quality_status": "NOT_RUN",
    }
    if not intents:
        if state["stage"] != "ready":
            raise OwnerRecoveryError("exception Intent was attempted but has no unique readback; no retry")
        validate_exception_details(
            github, Path(root), details, operation=checked["operation"],
            pending_operation_id=operation_id,
        )
        # The event is this publication, not the plan that the Owner approved earlier.
        intent_payload["created_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        state = _set_stage(state_path, state, "intent-attempted", root=Path(root))
        intent_id, intent_sha = _post_exception_once(
            github, checked["target_issue_number"], EXCEPTION_INTENT_SCHEMA,
            intent_payload, operation_id,
        )
        state = _set_stage(state_path, state, "intent-readback", root=Path(root))
    else:
        intent_id, _schema, existing_payload, existing_row = intents[0]
        intent_sha = _sha(existing_row["body"].encode("utf-8"))
        if {key: value for key, value in existing_payload.items() if key != "created_at"} != intent_payload:
            raise OwnerRecoveryError("existing owner exception Intent differs from the exact plan")
        intent_payload = existing_payload
        if _STAGES[state["stage"]] < _STAGES["intent-readback"]:
            state = _set_stage(state_path, state, "intent-readback", root=Path(root))

    after_labels = (checked["operation"] == "OWNER_EXCEPTION_CONTINUE"
                    and details["labels_after"] != details["labels_before"])
    # Every read here follows the Intent and precedes the label write.
    with verification_read_pass(github, check="owner_recovery.exception_labels",
                                issue_number=checked["target_issue_number"]):
        observed_labels = _labels(github.issue(checked["target_issue_number"]))
        already_after = after_labels and observed_labels == tuple(details["labels_after"])
        if already_after and not intents:
            raise OwnerRecoveryError("exception labels changed without the exact durable Intent")
        current = _exception_snapshot_matches(
            github, Path(root), checked, after_labels=already_after, pending_operation_id=operation_id,
        )
        if after_labels and not already_after:
            if _STAGES[state["stage"]] >= _STAGES["labels-attempted"]:
                raise OwnerRecoveryError("Issue label update was already attempted and is not verified; no retry")
            validate_exception_details(
                github, Path(root), details, operation=checked["operation"],
                pending_operation_id=operation_id,
            )
    if after_labels and not already_after:
        state = _set_stage(state_path, state, "labels-attempted", root=Path(root))
        try:
            github.replace_issue_labels(checked["target_issue_number"], details["labels_after"])
        except GitHubError as exc:
            try:
                observed = github.issue(checked["target_issue_number"])
            except GitHubError as read_error:
                raise OwnerRecoveryError("exception label update is ambiguous; no retry was attempted") from read_error
            if _labels(observed) != tuple(details["labels_after"]):
                raise OwnerRecoveryError("exception label update is ambiguous; no retry was attempted") from exc
        with verification_read_pass(github, check="owner_recovery.exception_readback",
                                    issue_number=checked["target_issue_number"]):
            current = _exception_snapshot_matches(
                github, Path(root), checked, after_labels=True, pending_operation_id=operation_id,
            )
            if _labels(github.issue(checked["target_issue_number"])) != tuple(details["labels_after"]):
                raise OwnerRecoveryError("exception label update lacks exact Issue readback")
        state = _set_stage(state_path, state, "labels-readback", root=Path(root))
    elif after_labels:
        if state["stage"] != "labels-readback" and _STAGES[state["stage"]] < _STAGES["labels-readback"]:
            # An exact after-state can only follow this operation's unique Intent.
            if state["stage"] != "labels-attempted":
                raise OwnerRecoveryError("exception labels changed without a durable label attempt")
            state = _set_stage(state_path, state, "labels-readback", root=Path(root))
        current = _exception_snapshot_matches(
            github, Path(root), checked, after_labels=True, pending_operation_id=operation_id,
        )
    else:
        current = _exception_snapshot_matches(
            github, Path(root), checked, after_labels=False, pending_operation_id=operation_id,
        )

    applied_payload = {
        **{key: value for key, value in intent_payload.items()
           if key not in {"schema", "created_at", "quality_status"}},
        "schema": EXCEPTION_APPLIED_SCHEMA, "intent_comment_id": intent_id,
        "intent_body_sha256": intent_sha, "exception_status": details["exception_status"],
        "quality_status": "NOT_RUN", "created_at": intent_payload["created_at"],
        "applied_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    records, _count = _read_exception_records(github, checked["target_issue_number"], operation_id)
    existing = [row for row in records if row[1] == EXCEPTION_APPLIED_SCHEMA]
    if existing:
        if len(existing) != 1 or existing[0][2] != applied_payload:
            raise OwnerRecoveryError("owner exception Applied already exists with a conflicting body")
        applied_id = existing[0][0]
    else:
        if _STAGES[state["stage"]] >= _STAGES["applied-attempted"]:
            raise OwnerRecoveryError("exception Applied POST was attempted without unique readback; no retry")
        state = _set_stage(state_path, state, "applied-attempted", root=Path(root))
        applied_id, _applied_sha = _post_exception_once(
            github, checked["target_issue_number"], EXCEPTION_APPLIED_SCHEMA,
            applied_payload, operation_id,
        )
        state = _set_stage(state_path, state, "complete", root=Path(root))
    final = _exception_snapshot_matches(github, Path(root), checked, after_labels=after_labels)
    return {"status": details["exception_status"], "exception_status": details["exception_status"],
            "quality_status": "NOT_RUN", "operation_id": operation_id,
            "intent_comment_id": intent_id, "applied_comment_id": applied_id,
            "owner_decision_comment_id": decision.comment_id,
            "phase": final["phase"], "gates": details["gates"]}


@verified_exception_owner
def apply_exception(github: Any, root: Path, plan: dict[str, Any], *,
                    approval_comment_id: int) -> dict[str, Any]:
    """Apply one exact owner exception under a cross-process operation lock."""
    from .owner_authorization import _validate_plan

    try:
        checked = validate_exception_plan(_validate_plan(plan))
    except (TypeError, ValueError) as exc:
        raise OwnerRecoveryError(f"owner exception authorization plan is invalid: {exc}") from exc
    if type(approval_comment_id) is not int or approval_comment_id < 1:
        raise OwnerRecoveryError("a positive exact Owner Decision comment ID is required")
    operation_id = _exception_operation_id(checked)
    with _operation_lock(Path(root), checked["target_issue_number"], operation_id):
        return _apply_exception_unlocked(
            github, Path(root), checked, approval_comment_id=approval_comment_id,
        )


@verified_exception_owner
def plan_recovery(github: Any, root: Path, *, issue_number: int, pr_number: int,
                  target_phase: str, allowed_paths: list[str], blockers: list[str],
                  expires_at: str, output: Path) -> dict[str, Any]:
    """Create one canonical OWNER_RECOVERY authorization plan without GitHub writes."""
    from .owner_authorization import write_authorization_plan
    with verification_read_pass(github, check="owner_recovery.plan_recovery", issue_number=issue_number):
        from .owner_authorization import create_authorization_plan
        details, subject, scope = build_recovery_details(
            github, root, issue_number=issue_number, pr_number=pr_number,
            target_phase=target_phase, allowed_paths=allowed_paths, blockers=blockers,
            expires_at=expires_at, max_uses=1,
        )
        details["scope_sha256"] = scope
        validate_recovery_details(github, Path(root), details)
        plan = create_authorization_plan(
            github, root, operation="OWNER_RECOVERY", subject_sha256=subject,
            issue_number=issue_number, target_issue_number=issue_number,
            pr_number=pr_number, pr_head_sha40=details["facts"]["pr"]["pr_head_sha40"],
            details=details,
        )
        validate_recovery_plan(plan)
    write_authorization_plan(output, plan)
    return plan


def _diagnostic_result(status: str, provenance: Mapping[str, Any], **facts: Any) -> dict[str, Any]:
    return {"status": status, "provenance": dict(provenance), **facts}


def _diagnose_gate_files(root: Path, issue_number: int, area: str, reader: Any,
                         *, filename_prefix: str | None = None) -> dict[str, Any]:
    """Inspect one gate's bounded local record tree without invoking its evaluator."""
    directory = Path(root) / ".p_ases" / area / str(issue_number)
    try:
        if path_has_symlink(directory, root=Path(root)):
            return _diagnostic_result("untrusted", {"source": "local", "path": f".p_ases/{area}/{issue_number}"},
                                      reason="evidence directory traverses a symbolic link")
        if not directory.exists():
            return _diagnostic_result("missing", {"source": "local", "path": f".p_ases/{area}/{issue_number}"})
        if not directory.is_dir():
            return _diagnostic_result("invalid", {"source": "local", "path": f".p_ases/{area}/{issue_number}"},
                                      reason="evidence location is not a directory")
        subject_dirs = sorted(directory.iterdir(), key=lambda item: item.name)
        paths: list[Path] = []
        for subject_dir in subject_dirs:
            if subject_dir.is_symlink():
                return _diagnostic_result("untrusted", {"source": "local", "path": f".p_ases/{area}/{issue_number}"},
                                          reason="evidence tree contains a symbolic link")
            if not subject_dir.is_dir():
                continue
            for path in sorted(subject_dir.glob("*.json"), key=lambda item: item.name):
                if filename_prefix is not None and not path.name.startswith(filename_prefix):
                    continue
                paths.append(path)
                if len(paths) > DIAGNOSTIC_FILE_LIMIT:
                    return _diagnostic_result(
                        "unavailable", {"source": "local", "path": f".p_ases/{area}/{issue_number}"},
                        reason=f"evidence count exceeds the diagnostic limit of {DIAGNOSTIC_FILE_LIMIT}",
                    )
        if not paths:
            return _diagnostic_result("missing", {"source": "local", "path": f".p_ases/{area}/{issue_number}"})
        records: list[dict[str, Any]] = []
        failures: list[dict[str, str]] = []
        for path in paths:
            relative = path.relative_to(Path(root)).as_posix()
            try:
                if path.is_symlink() or path_has_symlink(path, root=Path(root)) or not path.is_file():
                    raise OwnerRecoveryError("evidence file is not a regular non-symlink file")
                record = reader(path)
                subject = getattr(record, "subject", None)
                subject_digest = getattr(subject, "sha256", None)
                record_digest = getattr(record, "sha256", None)
                if (getattr(subject, "issue_number", None) != issue_number
                        or not isinstance(subject_digest, str) or not SHA256.fullmatch(subject_digest)):
                    raise OwnerRecoveryError("evidence has no validated subject digest")
                if not isinstance(record_digest, str) or not SHA256.fullmatch(record_digest):
                    raise OwnerRecoveryError("evidence has no validated record digest")
                verdict = getattr(record, "verdict", None) or getattr(record, "status", None)
                if not isinstance(verdict, str):
                    raise OwnerRecoveryError("evidence has no validated quality verdict")
                records.append({"path": relative, "subject_sha256": subject_digest,
                                "subject": subject.as_dict(), "record_sha256": record_digest,
                                "result": verdict})
            except (OSError, TypeError, ValueError) as exc:
                failures.append({"path": relative, "reason": str(exc)[:240]})
        if failures and records:
            status = "conflicting"
        elif failures:
            status = "invalid"
        else:
            status = "verified"
        return _diagnostic_result(status, {"source": "local", "path": f".p_ases/{area}/{issue_number}"},
                                  records=records, failures=failures)
    except OSError as exc:
        return _diagnostic_result("unavailable", {"source": "local", "path": f".p_ases/{area}/{issue_number}"},
                                  reason=str(exc)[:240])


def diagnose_recovery(github: Any, root: Path, *, issue_number: int,
                      pr_number: int | None = None,
                      allow_pending_exception_operation_id: str | None = None) -> dict[str, Any]:
    """Return independent read-only lifecycle probes even when a normal validator fails."""
    from .acceptance import read_acceptance_result
    from .adc import verify_adc
    from .audits import read_independent_review
    from .current_epoch import epoch_paths, read_current_epoch
    from .delivery import read_readiness
    from .execution import read_binding
    from .verification import read_verification_result
    from .work import execution_binding_path, read_pr_binding

    root = Path(root).resolve()
    repository = getattr(github, "repo", None)
    if (type(issue_number) is not int or issue_number < 1
            or (pr_number is not None and (type(pr_number) is not int or pr_number < 1))):
        raise OwnerRecoveryError("diagnostic requires a positive Issue and optional PR number")
    components: dict[str, Any] = {}

    try:
        metadata = github.repository_metadata()
        issue = github.issue(issue_number)
        owner = metadata.get("owner") if isinstance(metadata, dict) else None
        full_name = metadata.get("full_name") if isinstance(metadata, dict) else None
        production = (isinstance(repository, str)
                      and repository.casefold() == owner_identity().repository.casefold())
        if (not isinstance(metadata, dict) or not isinstance(full_name, str)
                or full_name.casefold() != str(repository).casefold()
                or type(metadata.get("id")) is not int or metadata["id"] < 1
                or not isinstance(owner, dict) or owner.get("type") != "User"
                or type(owner.get("id")) is not int or owner["id"] < 1
                or production and (metadata["id"] != owner_identity().repository_id
                                   or owner["id"] != owner_identity().owner_id)
                or not isinstance(issue, dict) or issue.get("number") != issue_number
                or issue.get("pull_request") is not None
                or issue.get("repository_url") != f"https://api.github.com/repos/{repository}"
                or type(issue.get("id")) is not int or issue["id"] < 1):
            components["issue"] = _diagnostic_result("untrusted", {"source": "GitHub API"},
                                                       reason="repository or Issue identity does not match the configured owner")
        elif issue.get("state") not in {"open", "closed"}:
            components["issue"] = _diagnostic_result("invalid", {"source": "GitHub API"},
                                                       reason="Issue state is unavailable or malformed")
        else:
            components["issue"] = _diagnostic_result(
                "verified", {"source": "GitHub API", "repository_id": metadata["id"]},
                issue_number=issue_number, issue_id=issue["id"], state=issue["state"],
                labels=_labels(issue),
            )
    except (GitHubError, OSError, TypeError, ValueError) as exc:
        components["issue"] = _diagnostic_result("unavailable", {"source": "GitHub API"},
                                                   reason=str(exc)[:240])

    try:
        adc = verify_adc(github, issue_number)
        components["adc"] = _diagnostic_result(
            "verified", {"source": "ADC pointer journal and named comment",
                         "comment_id": adc.pointer.comment_id},
            state=adc.pointer.state, sha256=adc.pointer.sha256,
            byte_length=adc.pointer.byte_length,
        )
    except (ADCError, GitHubError, OSError, TypeError, ValueError) as exc:
        components["adc"] = _diagnostic_result("invalid", {"source": "ADC pointer journal and named comment"},
                                                reason=str(exc)[:240])

    binding_path = execution_binding_path(root, issue_number)
    try:
        if path_has_symlink(binding_path, root=root):
            components["binding"] = _diagnostic_result("untrusted", {"source": "local ExecutionBinding"},
                                                         reason="binding path traverses a symbolic link")
        elif not binding_path.exists():
            components["binding"] = _diagnostic_result("missing", {"source": "local ExecutionBinding"})
        else:
            binding = read_binding(binding_path)
            components["binding"] = _diagnostic_result(
                "verified", {"source": "local canonical ExecutionBinding",
                             "path": binding_path.relative_to(root).as_posix()},
                adc_comment_id=binding.adc_comment_id, adc_sha256=binding.adc_sha256,
                base_ref=binding.base_ref, base_sha40=binding.base_sha,
                branch_ref=binding.branch_ref, initial_head_sha40=binding.initial_head_sha,
            )
    except (OSError, TypeError, ValueError) as exc:
        components["binding"] = _diagnostic_result("invalid", {"source": "local ExecutionBinding"},
                                                     reason=str(exc)[:240])

    local_pr_binding = None
    state_dir = root / ".p_ases" / "state" / str(issue_number)
    try:
        if path_has_symlink(state_dir, root=root):
            raise OwnerRecoveryError("local PRBinding directory traverses a symbolic link")
        if state_dir.exists() and not state_dir.is_dir():
            raise OwnerRecoveryError("local execution state is not a directory")
        legacy_pr_binding = state_dir / "pr-binding.json"
        pr_files = ([legacy_pr_binding] if legacy_pr_binding.exists() else [])
        pr_files.extend(sorted(state_dir.glob("pr-binding-*.json"), key=lambda path: path.name))
        if any(path.is_symlink() for path in pr_files):
            raise OwnerRecoveryError("local PRBinding history contains a symbolic link")
        if pr_files:
            local_pr_binding = read_pr_binding(pr_files[-1])
    except FileNotFoundError:
        pass
    except (OSError, TypeError, ValueError) as exc:
        components["pr_binding"] = _diagnostic_result("invalid", {"source": "local PRBinding history"},
                                                        reason=str(exc)[:240])
    if "pr_binding" not in components:
        if local_pr_binding is None:
            components["pr_binding"] = _diagnostic_result("missing", {"source": "local PRBinding history"})
        else:
            components["pr_binding"] = _diagnostic_result(
                "untrusted", {"source": "local canonical PRBinding",
                              "path": pr_files[-1].relative_to(root).as_posix()},
                pr_number=local_pr_binding.pr_number, branch_ref=local_pr_binding.branch_ref,
                head_sha40=local_pr_binding.pr_head_sha40, base_sha40=local_pr_binding.base_sha40,
                adc_comment_id=local_pr_binding.adc_comment_id, adc_sha256=local_pr_binding.adc_sha256,
                reason="local bytes validate structurally; no live PRBinding history readback was performed",
            )

    selected_pr = pr_number if pr_number is not None else getattr(local_pr_binding, "pr_number", None)
    if selected_pr is None:
        components["pr"] = _diagnostic_result("missing", {"source": "GitHub API"},
                                               reason="no PR number was supplied or available in local PRBinding")
    else:
        try:
            pr = github.pull_request(selected_pr)
            head, base = pr.get("head"), pr.get("base")
            head_repo = head.get("repo") if isinstance(head, dict) else None
            base_repo = base.get("repo") if isinstance(base, dict) else None
            if (not isinstance(pr, dict) or pr.get("number") != selected_pr
                    or type(pr.get("id")) is not int or pr["id"] < 1
                    or not isinstance(head_repo, dict) or head_repo.get("full_name", "").casefold() != str(repository).casefold()
                    or not isinstance(base_repo, dict) or base_repo.get("full_name", "").casefold() != str(repository).casefold()
                    or not isinstance(head.get("sha"), str) or SHA40.fullmatch(head["sha"]) is None
                    or not isinstance(base.get("sha"), str) or SHA40.fullmatch(base["sha"]) is None):
                components["pr"] = _diagnostic_result("untrusted", {"source": "GitHub API"},
                                                        reason="PR identity or same-repository refs are invalid")
            else:
                live_matches_binding = (
                    local_pr_binding is None
                    or (selected_pr == local_pr_binding.pr_number
                        and head.get("ref") == local_pr_binding.branch_ref
                        and head.get("sha") == local_pr_binding.pr_head_sha40
                        and base.get("sha") == (local_pr_binding.current_base_sha40
                                                or local_pr_binding.base_sha40))
                )
                components["pr"] = _diagnostic_result(
                    "verified" if live_matches_binding else "conflicting",
                    {"source": "GitHub API", "pr_id": pr["id"]},
                    pr_number=selected_pr, state=pr.get("state"), draft=pr.get("draft"),
                    branch_ref=head.get("ref"), head_sha40=head["sha"],
                    base_ref=base.get("ref"), base_sha40=base["sha"],
                    **({} if live_matches_binding else {
                        "reason": "live PR identity differs from the local canonical PRBinding",
                    }),
                )
        except (GitHubError, OSError, TypeError, ValueError) as exc:
            components["pr"] = _diagnostic_result("unavailable", {"source": "GitHub API"},
                                                   pr_number=selected_pr, reason=str(exc)[:240])

    try:
        epoch_path, attachment_path = epoch_paths(root, issue_number)
        epoch_files = (epoch_path, attachment_path)
        if any(path_has_symlink(path, root=root) for path in epoch_files):
            components["active_epoch"] = _diagnostic_result(
                "untrusted", {"source": "active execution epoch journal"},
                reason="epoch path traverses a symbolic link",
            )
        elif not any(path.exists() for path in epoch_files):
            components["active_epoch"] = _diagnostic_result(
                "missing", {"source": "active execution epoch journal"},
            )
        elif not all(path.is_file() for path in epoch_files):
            components["active_epoch"] = _diagnostic_result(
                "invalid", {"source": "active execution epoch journal"},
                reason="epoch and attachment must both be regular files",
            )
        else:
            epoch = read_current_epoch(
                github, root, issue_number,
                allow_pending_exception_operation_id=allow_pending_exception_operation_id,
            )
            components["active_epoch"] = _diagnostic_result(
                "verified", {"source": "active execution epoch journal",
                             "applied_comment_id": epoch.applied_comment_id},
                epoch_id=epoch.epoch_id, sha256=epoch.sha256, adc_comment_id=epoch.adc_comment_id,
                adc_sha256=epoch.adc_sha256, branch_ref=epoch.branch_ref, base_ref=epoch.base_ref,
                base_sha40=epoch.base_sha40,
            )
    except (CurrentEpochError, GitHubError, OSError, TypeError, ValueError) as exc:
        components["active_epoch"] = _diagnostic_result("invalid", {"source": "active execution epoch journal"},
                                                         reason=str(exc)[:240])

    components["verification"] = _diagnose_gate_files(
        root, issue_number, "verification", read_verification_result,
    )
    components["acceptance"] = _diagnose_gate_files(
        root, issue_number, "acceptance", read_acceptance_result,
    )
    components["independent_review"] = _diagnose_gate_files(
        root, issue_number, "audits", read_independent_review, filename_prefix="independent-",
    )
    components["readiness"] = _diagnose_gate_files(
        root, issue_number, "readiness", read_readiness,
    )
    stable_issue = components["issue"]["status"] == "verified"
    next_action = None
    if not stable_issue:
        next_action = "Re-establish the exact repository and Issue identity from an authoritative readback before planning a write."
    elif any(item["status"] in {"invalid", "conflicting", "untrusted", "unavailable"}
             for item in components.values()):
        next_action = "Review the listed evidence and use a separate exact Owner-authorized repair plan only when its trust anchor is verified."
    elif any(item["status"] == "missing" for item in components.values()):
        next_action = "Use the ordinary workflow to create missing evidence; this diagnostic grants no exception or repair authority."
    result = {
        "schema": DIAGNOSTIC_SCHEMA, "status": "DIAGNOSED", "repository": repository,
        "issue_number": issue_number, "pr_number": selected_pr,
        "components": components, "next_owner_action": next_action,
        "quality_status": "NOT_RUN", "mutation": "NONE",
    }
    return result
