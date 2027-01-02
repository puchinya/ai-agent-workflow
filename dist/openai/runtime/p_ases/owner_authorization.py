"""Exact-scope owner authorization plans and GitHub decision records.

V1/V2 remain read-compatible. The standard V3 path records an operator-reported
direct chat confirmation followed by a GitHub-authenticated owner action. The
runtime cannot cryptographically attest the chat host or its user-role metadata.
"""
from __future__ import annotations

import functools
import hashlib
import json
import os
import re
import stat
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .git import (
    GitError, changed_paths_between, commit_parent_sha40, commit_parents_sha40,
    head_sha40, is_ancestor, worktree_clean,
)
from .github import GitHubError, ReadOnlyGitHub
from .adc import ADCError, is_ordinary_issue_target
from .phases import PhaseError, resolve_issue_kind
from .approval_order import APPROVAL_PHRASES, normalized_reply
from .owner_consent import (
    END, EXCEPTION_OPERATIONS, FIELDS_V2, FIELDS_V3, FIELDS_V4, OPERATIONS, OWNER_ID, REPOSITORY_ID,
    SCHEMA_V2, SCHEMA_V3, SCHEMA_V4, START_V2, START_V3, START_V4,
    OwnerDecisionError, read_verified_owner_decision,
    is_production_owner_repository, owner_identity, validate_with_plan_owner, verified_exception_owner,
    verify_owner_decision_history_tail, _comment_fingerprint, _has_owner_decision_marker,
)
from .profile import ProfileError, canonical_project_profile_sha256, load_profile
from .work import WorkError, closing_issue_references, parse_issue_association
from .verification_reads import (
    VerificationReadError, command_reader, verification_read_pass, verified_reads,
)

REPOSITORY = "puchinya/ai-agent-workflow"
ISSUE_NUMBER = 63


def _legacy_issue(number: Any) -> bool:
    return is_production_owner_repository() and number in {57, 63}


def _legacy_activation(number: Any) -> bool:
    return is_production_owner_repository() and number == 57


def _legacy_parent(number: Any) -> bool:
    return is_production_owner_repository() and number == 63


PLAN_SCHEMA = "PASES_OWNER_AUTHORIZATION_PLAN_V2"
PLAN_OPERATIONS = OPERATIONS | {
    "ADC_APPROVE", "USER_REVIEW", "USER_REVIEW_REWORK", "USER_REVIEW_REWORK_RECOVERY",
    "OWNER_RECOVERY", "OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE",
    "ISSUE_CLOSE", "ADC_POINTER_REPAIR",
}
PLAN_FIELDS = frozenset({
    "schema", "repository", "repository_id", "owner_id", "issue_number",
    "operation", "subject_sha256", "pr_number", "pr_head_sha40",
    "target_issue_number", "source_head_sha40", "details",
    "approval_scope_sha256", "plan_sha256",
})
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
SHA40 = re.compile(r"[0-9a-f]{40}\Z")
RULESET_APPROVAL_PREFIX = "PASES-RULESET-APPROVE: "
ISSUE63_MERGE_COMMIT_MESSAGE = (
    "Implementation delivered. Issue #63 remains open pending verified Consumer Activation V2."
)
BOOTSTRAP_REWORK = {
    "review_session_sha256": "a013911387321ccd68bdb663da304a586a59ca659caa2969bcbbcdc7a83a8e4a",
    "readiness_sha256": "1778ee92c572d75f8695e612be09da24415d27680b1275a2b92cd797a19d9fcb",
    "session_adc_sha256": "b36267029a2a9effed9cce640985f33a688ecfed32e98106c9d9c8eab933807b",
    "session_pr_head_sha40": "33496f67d9dad7734d0c5d514dc5f67c854c0aa8",
    "feedback_sha256": "10743805c9503c483e0d4a761211789e717cc127de601b8e63cb53f649294aaf",
    "current_adc_comment_id": 7251801078,
    "current_adc_sha256": "38863b5666b74fcec13458b0f64448014d754f9085e3819225914e5a252a095b",
}
BOOTSTRAP_REWORK_TARGETS = (
    "pr-review:6101461887:P1-legacy-issue63-adc-supersede-resume",
    "pr-review:6101461887:P1-pr-merge-recovery-v3-compatibility",
)
BOOTSTRAP_REWORK_RECOVERY = {
    "original_plan_sha256": "469b97a2fb3a1051fa0b196ff640a626aef9e339ef8c91c71be1de0715f85f24",
    "original_approval_scope_sha256": "3df633de7f1858e583c1abc2eb5b6dff569ae3862ce5653dd7b492f0aa5bd925",
    "original_source_head_sha40": "76670a0c9140149b388013f8402e5082eb5e70cd",
    "original_v5_comment_id": 7253466549,
    "review_session_sha256": BOOTSTRAP_REWORK["review_session_sha256"],
    "readiness_sha256": BOOTSTRAP_REWORK["readiness_sha256"],
    "session_adc_comment_id": 7249507024,
    "session_adc_sha256": BOOTSTRAP_REWORK["session_adc_sha256"],
    "session_pr_head_sha40": BOOTSTRAP_REWORK["session_pr_head_sha40"],
    "feedback_sha256": BOOTSTRAP_REWORK["feedback_sha256"],
    "current_adc_comment_id": 7255561938,
    "current_adc_sha256": "483365f836715a2a37f7a2593e9d40fa30101527a9e3471e76855607bab57e7f",
    "remote_pr_head_sha40": BOOTSTRAP_REWORK["session_pr_head_sha40"],
}
BOOTSTRAP_REWORK_ADDITIONAL_POST_V5_FEEDBACK = {
    "channel": "pr-comment",
    "event_id": "7253706085",
    "actor_id": OWNER_ID,
    "actor_type": "User",
    "created_at": "2026-11-29T09:21:14Z",
    "updated_at": "2026-11-29T09:21:14Z",
    "body_sha256": "bb5465b76dedb6ac7ce4f2487911c3e765e3f0fd5fd2dcb4cc279d839c494510",
    "source_url": "https://github.com/puchinya/ai-agent-workflow/pull/82#issuecomment-7253706085",
}
_BOOTSTRAP_REWORK_SOURCE_PATHS = frozenset({
    "runtime/p_ases/owner_authorization.py", "runtime/p_ases/owner_consent.py",
    "runtime/p_ases/cli.py", "runtime/p_ases/git.py", "runtime/p_ases/user_review_relay.py",
    "runtime/p_ases/user_review.py", "runtime/p_ases/phases.py",
    "tests/test_owner_authorization.py", "tests/test_owner_consent.py",
    "tests/test_user_review_relay.py", "tests/test_user_review.py",
    "tests/test_user_review_cli.py", "tests/test_p_ases_cli.py",
    "docs/specs/workflow-spec.md", "docs/specs/runtime-spec.md",
    "docs/design/workflow-design.md", "docs/design/runtime-design.md",
    "docs/testing/pases-lifecycle-tests.md", "docs/testing/runtime-tests.md",
    "docs/testing/traceability.md", "workflow/skills/user-review/SKILL.md",
    "workflow/skills/work-execution/SKILL.md", "workflow/skills/delivery-control/SKILL.md",
    "adapters/openai/README.md", "adapters/claude/README.md",
    "dist/openai/docs/specs/workflow-spec.md", "dist/claude/docs/specs/workflow-spec.md",
    "dist/antigravity/docs/specs/workflow-spec.md", "docs/status/issue-81-owner-authorization.md",
})
_BOOTSTRAP_REWORK_DIST_PATHS = frozenset(
    f"dist/{host}/{path}"
    for host in ("openai", "claude", "antigravity")
    for path in (
        "runtime/p_ases/owner_authorization.py", "runtime/p_ases/owner_consent.py",
        "runtime/p_ases/cli.py", "runtime/p_ases/git.py", "runtime/p_ases/user_review_relay.py",
        "runtime/p_ases/user_review.py", "runtime/p_ases/phases.py",
        "docs/specs/workflow-spec.md", "docs/specs/runtime-spec.md",
        "docs/design/workflow-design.md", "docs/design/runtime-design.md",
        "skills/user-review/SKILL.md", "skills/work-execution/SKILL.md",
        "skills/delivery-control/SKILL.md",
    )
) | frozenset({"dist/openai/README.md", "dist/claude/README.md"})
BOOTSTRAP_REWORK_PATHS = _BOOTSTRAP_REWORK_SOURCE_PATHS | _BOOTSTRAP_REWORK_DIST_PATHS


def rework_scope_sha256(issue_number: int, pr_number: int, details: dict[str, Any]) -> str:
    payload = {
        "schema": "PASES_USER_REVIEW_REWORK_SCOPE_V2",
        "issue_number": issue_number, "pr_number": pr_number,
        "session_pr_head_sha40": details.get("session_pr_head_sha40"),
        "feedback_sha256": details.get("feedback_sha256"),
        "prior_review_decision_comment_id": details.get("prior_review_decision_comment_id"),
        "remediation_targets": details.get("remediation_targets"),
        "remediation_feedback_sha256": details.get("remediation_feedback_sha256"),
    }
    return hashlib.sha256(_canonical(payload)).hexdigest()


def recovery_scope_sha256(issue_number: int, pr_number: int, details: dict[str, Any]) -> str:
    payload = {
        "schema": "PASES_USER_REVIEW_REWORK_RECOVERY_SCOPE_V1",
        "issue_number": issue_number, "pr_number": pr_number,
        "details": {key: value for key, value in details.items()
                    if key != "recovery_scope_sha256"},
    }
    return hashlib.sha256(_canonical(payload)).hexdigest()


def recovery_subject_sha256(details: dict[str, Any]) -> str:
    payload = {
        "schema": "PASES_USER_REVIEW_REWORK_RECOVERY_SUBJECT_V1",
        "repository": owner_identity().repository, "issue_number": 81, "pr_number": 82,
        "remote_pr_head_sha40": details.get("remote_pr_head_sha40"),
        "source_head_sha40": details.get("source_head_sha40"),
        "details": details,
    }
    return hashlib.sha256(_canonical(payload)).hexdigest()


def validate_bootstrap_rework_source(root: Path, *, source_head_sha40: str,
                                     pr_head_sha40: str) -> tuple[str, ...]:
    """Require the one permitted local bootstrap commit and exact path set."""
    try:
        parents = commit_parents_sha40(root, source_head_sha40)
        if (parents != (pr_head_sha40,) or commit_parent_sha40(root, source_head_sha40) != pr_head_sha40
                or not is_ancestor(root, pr_head_sha40, source_head_sha40)):
            raise OwnerAuthorizationError("bootstrap commit must be the single direct child of the old PR HEAD")
        paths = changed_paths_between(root, pr_head_sha40, source_head_sha40)
    except GitError as exc:
        raise OwnerAuthorizationError(str(exc)) from exc
    if not paths or not set(paths).issubset(BOOTSTRAP_REWORK_PATHS):
        raise OwnerAuthorizationError("bootstrap commit contains paths outside the approved REQ-OAC-007/008/009 scope")
    return paths


class OwnerAuthorizationError(ValueError):
    """Invalid exact plan, unavailable owner transport, or failed readback."""


@dataclass(frozen=True)
class ChatApprovalGrant:
    """Ephemeral operator-reported confirmation from this direct chat session.

    This is an in-memory orchestration value, not a signed host attestation.
    It must be created only after the current owner directly approves the exact
    scope in the same conversation.
    """

    operation: str
    repository: str
    issue_number: int
    subject_sha256: str
    plan_sha256: str
    approval_scope_sha256: str
    pr_number: int | None
    pr_head_sha40: str | None
    outcome: str
    source: str


def _approval_scope_payload(plan: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema": "PASES_CHAT_APPROVAL_SCOPE_V1",
        "repository": plan["repository"], "repository_id": plan["repository_id"],
        "owner_id": plan["owner_id"], "issue_number": plan["issue_number"],
        "operation": plan["operation"], "subject_sha256": plan["subject_sha256"],
        "pr_number": plan["pr_number"], "pr_head_sha40": plan["pr_head_sha40"],
        "target_issue_number": plan["target_issue_number"],
        "source_head_sha40": plan["source_head_sha40"], "details": plan["details"],
    }


def _approval_scope_sha256(plan: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical(_approval_scope_payload(plan))).hexdigest()


def authorization_presentation(plan: dict[str, Any]) -> dict[str, Any]:
    """Return the exact structured scope the agent must show before asking."""
    checked = _validate_plan(plan)
    return {
        **_approval_scope_payload(checked),
        "plan_sha256": checked["plan_sha256"],
        "approval_scope_sha256": checked["approval_scope_sha256"],
        "assurance": "operator-reported direct chat confirmation plus GitHub-authenticated action; not a signed chat-host attestation",
    }


def capture_direct_chat_confirmation(
    plan: dict[str, Any], *, response: str, user_role: str,
    same_conversation: bool,
) -> ChatApprovalGrant:
    """Capture a direct same-conversation answer; caller is the chat operator.

    The runtime checks the declared role, answer and exact plan binding, but it
    cannot independently authenticate chat-role metadata. This function must
    never be exposed as an approval CLI flag or accept a file as consent.
    """
    checked = _validate_plan(plan)
    if user_role != "user" or same_conversation is not True:
        raise OwnerAuthorizationError("CHAT_PROVENANCE_UNAVAILABLE: direct same-conversation user role is required")
    if normalized_reply(response) not in APPROVAL_PHRASES:
        raise OwnerAuthorizationError("CHAT_CONFIRMATION_REQUIRED: response is not an explicit approval")
    return ChatApprovalGrant(
        operation=checked["operation"], repository=checked["repository"],
        issue_number=checked["issue_number"], subject_sha256=checked["subject_sha256"],
        plan_sha256=checked["plan_sha256"], approval_scope_sha256=checked["approval_scope_sha256"],
        pr_number=checked["pr_number"], pr_head_sha40=checked["pr_head_sha40"],
        outcome="APPROVED", source="operator_reported_direct_user_message",
    )


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode("utf-8")


def pr_merge_subject_sha256(value: dict[str, Any]) -> str:
    """Hash one PR_MERGE subject identically for plan creation and every later check."""
    return hashlib.sha256(_canonical(value)).hexdigest()


def _positive(value: Any) -> bool:
    return type(value) is int and value > 0


@verified_reads
def _check_identity(github: Any, issue_number: int, target_issue_number: int | None,
                    pr_number: int | None, pr_head_sha40: str | None, *,
                    check_pr_association: bool = True,
                    allow_merged_pr: bool = False, activation_skip: bool = False) -> None:
    if getattr(github, "repo", None) != owner_identity().repository:
        raise OwnerAuthorizationError("owner authorization is configured only for the approved repository")
    metadata = github.repository_metadata()
    owner = metadata.get("owner") if isinstance(metadata, dict) else None
    if (not isinstance(metadata, dict) or metadata.get("id") != owner_identity().repository_id
            or metadata.get("full_name") != owner_identity().repository
            or not isinstance(owner, dict) or owner.get("type") != "User"
            or owner.get("id") != owner_identity().owner_id):
        raise OwnerAuthorizationError("fresh repository identity differs from the pinned owner and repository IDs")
    issue = github.issue(issue_number)
    repo_url = f"https://api.github.com/repos/{owner_identity().repository}"
    if (not isinstance(issue, dict) or issue.get("number") != issue_number
            or issue.get("state") != "open" or issue.get("pull_request") is not None
            or issue.get("repository_url") != repo_url):
        raise OwnerAuthorizationError("authorization carrier is not the configured open repository Issue")
    if target_issue_number is not None:
        target = github.issue(target_issue_number)
        if (not isinstance(target, dict) or target.get("number") != target_issue_number
                or target.get("state") != "open" or target.get("pull_request") is not None
                or target.get("repository_url") != repo_url):
            raise OwnerAuthorizationError("operation target is not the configured open repository Issue")
        try:
            ordinary = (activation_skip or _legacy_issue(target_issue_number)
                        or is_ordinary_issue_target(target, target_issue_number, repository=github.repo))
        except ADCError as exc:
            raise OwnerAuthorizationError(str(exc)) from exc
        if not ordinary:
            raise OwnerAuthorizationError("V4 operation target must be an ordinary single or child Issue")
    if (pr_number is None) != (pr_head_sha40 is None):
        raise OwnerAuthorizationError("PR authorization requires both the exact number and HEAD")
    if pr_number is not None:
        pr = github.pull_request(pr_number)
        head = pr.get("head") if isinstance(pr, dict) else None
        base = pr.get("base") if isinstance(pr, dict) else None
        head_repo = head.get("repo") if isinstance(head, dict) else None
        base_repo = base.get("repo") if isinstance(base, dict) else None
        state_ok = (pr.get("state") == "open" and pr.get("merged") is not True)
        if allow_merged_pr:
            merger = pr.get("merged_by") if isinstance(pr, dict) else None
            state_ok = (pr.get("state") == "closed" and pr.get("merged") is True
                        and isinstance(merger, dict) and merger.get("id") == owner_identity().owner_id
                        and merger.get("type") == "User")
        if (not state_ok or pr.get("draft") is True
                or not isinstance(head, dict) or head.get("sha") != pr_head_sha40
                or not isinstance(head_repo, dict) or head_repo.get("full_name") != owner_identity().repository
                or not isinstance(base_repo, dict) or base_repo.get("full_name") != owner_identity().repository):
            raise OwnerAuthorizationError("live PR identity, state, repository, or HEAD differs from the plan")
        if target_issue_number is not None and check_pr_association and not activation_skip:
            body = pr.get("body")
            if not _legacy_activation(target_issue_number):
                try:
                    association = parse_issue_association(body, target_issue_number)
                except WorkError as exc:
                    raise OwnerAuthorizationError(f"implementation PR Issue association is invalid: {exc}") from exc
                if association == "auto_close":
                    ordinary_merge_details(
                        github, issue_number=target_issue_number, pr_number=pr_number,
                        pr_head_sha40=pr_head_sha40,
                    )
                elif association != "deferred_close":
                    raise OwnerAuthorizationError("implementation PR must use one exact Issue association")
            else:
                # The Activation Setup PR is about Issue #57 but must leave that
                # long-lived control Issue open. Its canonical V2 carrier binds
                # the target Issue without using a Closes keyword.
                from .consumer_activation import ConsumerActivationError, SETUP_MARKER_V2, _decode
                try:
                    payload = _decode(body, SETUP_MARKER_V2, "Activation Setup PR", allow_trailer=True)
                except ConsumerActivationError as exc:
                    raise OwnerAuthorizationError("PR is not the exact Activation Setup PR for Issue #57") from exc
                if payload.get("activation_issue_number") != 57:
                    raise OwnerAuthorizationError("Activation Setup PR does not bind Issue #57")


@verified_reads
def _validate_user_review_subject(
    github: Any, root: Path, *, issue_number: int, pr_number: int | None,
    pr_head_sha40: str | None, details: dict[str, Any],
) -> None:
    """Validate current Issue, PR, profile and approved ADC; never scan ADC history."""
    from .adc import ADCError, verify_adc
    from .path_safety import path_has_symlink

    expected = {"review_session_sha256", "readiness_sha256", "adc_sha256",
                "pr_head_sha40", "feedback_sha256", "project_profile_sha256",
                "verifier_user_id"}
    expected |= {"merge_scope_sha256"} & set(details)
    digests = expected - {"pr_head_sha40", "verifier_user_id"}
    if (not _positive(issue_number) or not _positive(pr_number)
            or not isinstance(pr_head_sha40, str) or SHA40.fullmatch(pr_head_sha40) is None
            or set(details) != expected or details.get("pr_head_sha40") != pr_head_sha40
            or not _positive(details.get("verifier_user_id"))
            or any(not isinstance(details.get(key), str) or SHA256.fullmatch(details[key]) is None
                   for key in digests)):
        raise OwnerAuthorizationError("User Review details do not bind the exact session, profile and PR")
    root = Path(root)
    profile_path = root / ".agent" / "project.json"
    if path_has_symlink(profile_path, root=root) or not profile_path.is_file():
        raise OwnerAuthorizationError("User Review project profile must be a regular file")
    try:
        profile_digest = canonical_project_profile_sha256(profile_path.read_bytes())
        profile = load_profile(root)
    except (OSError, ProfileError) as exc:
        raise OwnerAuthorizationError("User Review project profile is invalid") from exc
    if (profile_digest != details["project_profile_sha256"]
            or profile.final_delivery_review_mode != "solo_owner"):
        raise OwnerAuthorizationError("User Review project profile differs from the approved solo_owner profile")
    try:
        current = verify_adc(github, issue_number)
    except (ADCError, GitHubError) as exc:
        raise OwnerAuthorizationError(f"User Review current ADC verification failed: {exc}") from exc
    if current.pointer.state != "approved" or current.contract.sha256 != details["adc_sha256"]:
        raise OwnerAuthorizationError("User Review approved current ADC differs from the exact session")
    metadata = github.repository_metadata()
    issue = github.issue(issue_number)
    labels = issue.get("labels") if isinstance(issue, dict) else None
    names = [row.get("name") for row in labels] if isinstance(labels, list) else []
    if (not isinstance(issue, dict) or issue.get("number") != issue_number
            or issue.get("state") != "open" or issue.get("pull_request") is not None
            or issue.get("repository_url") != f"https://api.github.com/repos/{owner_identity().repository}"
            or not isinstance(labels, list) or any(not isinstance(x, str) for x in names)
            or len(names) != len(set(names))
            or [x for x in names if x.startswith("phase:")] != ["phase:user-review"]):
        raise OwnerAuthorizationError("User Review Issue identity or phase changed")
    try:
        resolve_issue_kind(issue)
    except PhaseError as exc:
        raise OwnerAuthorizationError(str(exc)) from exc
    pull = github.pull_request(pr_number)
    head = pull.get("head") if isinstance(pull, dict) else None
    base = pull.get("base") if isinstance(pull, dict) else None
    author = pull.get("user") if isinstance(pull, dict) else None
    head_repo = head.get("repo") if isinstance(head, dict) else None
    base_repo = base.get("repo") if isinstance(base, dict) else None
    if (not isinstance(pull, dict) or pull.get("number") != pr_number
            or pull.get("state") != "open" or pull.get("draft") is not False
            or pull.get("merged_at") is not None or pull.get("merged") is True
            or not isinstance(head, dict) or head.get("sha") != pr_head_sha40
            or not isinstance(head_repo, dict) or head_repo.get("id") != metadata.get("id")
            or not isinstance(base_repo, dict) or base_repo.get("id") != metadata.get("id")
            or not isinstance(author, dict) or author.get("type") != "User"
            or author.get("id") != owner_identity().owner_id):
        raise OwnerAuthorizationError("User Review PR identity, owner or exact HEAD changed")
    try:
        association = parse_issue_association(pull.get("body"), issue_number)
    except WorkError as exc:
        raise OwnerAuthorizationError(f"User Review PR Issue association is invalid: {exc}") from exc
    if association not in {"auto_close", "deferred_close"}:
        raise OwnerAuthorizationError("User Review PR does not associate the exact Issue")
    verifier = github.authenticated_user()
    if (not isinstance(verifier, dict) or verifier.get("type") != "User"
            or verifier.get("id") != details["verifier_user_id"]):
        raise OwnerAuthorizationError("User Review independent verifier identity changed")


def merge_commit_message(issue_number: int) -> str:
    if not _positive(issue_number):
        raise OwnerAuthorizationError("merge message requires a positive Issue number")
    if _legacy_parent(issue_number):
        # Existing V1 owner-approved merge plans pin these exact historical bytes.
        return ISSUE63_MERGE_COMMIT_MESSAGE
    return f"Implementation delivered. Issue #{issue_number} remains open pending verified Consumer Activation V2."


@verified_exception_owner
def deferred_merge_details(github: Any, *, issue_number: int, pr_number: int,
                           pr_head_sha40: str,
                                   allow_merged: bool = False) -> dict[str, Any]:
    """Read all GitHub auto-close surfaces for one exact deferred-close Issue/PR."""
    if (not _positive(issue_number) or not _positive(pr_number)
            or not isinstance(pr_head_sha40, str) or SHA40.fullmatch(pr_head_sha40) is None):
        raise OwnerAuthorizationError("deferred-close merge requires an exact Issue, PR and HEAD")
    try:
        pr = github.pull_request(pr_number)
        body, title = pr.get("body"), pr.get("title")
        if (pr.get("number") != pr_number
                or (not allow_merged and (pr.get("state") != "open" or pr.get("merged") is True))
                or (allow_merged and (pr.get("state") != "closed" or pr.get("merged") is not True))):
            raise OwnerAuthorizationError("deferred-close PR state does not match the expected merge phase")
        head = pr.get("head") if isinstance(pr, dict) else None
        if not isinstance(head, dict) or head.get("sha") != pr_head_sha40:
            raise OwnerAuthorizationError("deferred-close PR HEAD changed during association readback")
        if parse_issue_association(body, issue_number) != "deferred_close":
            raise OwnerAuthorizationError("deferred-close Issue PR body does not uniquely use Refs #N")
        if not isinstance(title, str) or not title.strip() or closing_issue_references(title):
            raise OwnerAuthorizationError("PR title is invalid or contains an auto-close reference")
        commits = github.pull_request_commits(pr_number)
        if not commits:
            raise OwnerAuthorizationError("deferred-close Issue PR commit history is unavailable or empty")
        commit_rows = []
        for row in commits:
            if (not isinstance(row, dict) or not isinstance(row.get("sha"), str)
                    or not SHA40.fullmatch(row["sha"]) or not isinstance(row.get("commit"), dict)
                    or not isinstance(row["commit"].get("message"), str)):
                raise OwnerAuthorizationError("deferred-close Issue PR commit history is incomplete")
            message = row["commit"]["message"]
            if closing_issue_references(message):
                raise OwnerAuthorizationError("deferred-close Issue PR commit message contains an auto-close reference")
            commit_rows.append({"sha": row["sha"], "message": message})
        closing_issues = github.pull_request_closing_issues(pr_number)
        if closing_issues:
            raise OwnerAuthorizationError("GitHub reports one or more Issues that this PR will auto-close")
        timeline = github.issue_pull_request_cross_references(issue_number)
        close_links = [row for row in timeline
                       if row.get("pr_number") == pr_number
                       and str(row.get("repository", "")).casefold() == owner_identity().repository.casefold()
                       and row.get("will_close_target") is True]
        if close_links:
            raise OwnerAuthorizationError("GitHub Issue metadata reports an auto-closing PR link for deferred-close Issue")
    except WorkError as exc:
        raise OwnerAuthorizationError(f"deferred-close Issue deferred-close association is invalid: {exc}") from exc
    except GitHubError as exc:
        raise OwnerAuthorizationError(f"deferred-close Issue auto-close metadata could not be read completely: {exc}") from exc
    merge_title = f"Merge PR #{pr_number} at {pr_head_sha40[:12]}"
    if closing_issue_references(merge_title) or closing_issue_references(merge_commit_message(issue_number)):
        raise OwnerAuthorizationError("planned merge metadata contains an auto-close token")
    return {
        "target_issue_number": issue_number,
        "association_mode": "deferred_close",
        "pr_body_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        "pr_title_sha256": hashlib.sha256(title.encode("utf-8")).hexdigest(),
        "pr_commits_sha256": hashlib.sha256(_canonical(commit_rows)).hexdigest(),
        "closing_issue_numbers": [],
        "issue_auto_close_link": False,
        "merge_commit_title": merge_title,
        "merge_commit_message": merge_commit_message(issue_number),
    }


def issue63_deferred_merge_details(github: Any, *, pr_number: int,
                                   pr_head_sha40: str,
                                   allow_merged: bool = False) -> dict[str, Any]:
    """Legacy exact #63/#64 adapter; never migrate an old plan or merge record."""
    if pr_number != 64:
        raise OwnerAuthorizationError("historical Issue #63 deferred-close merge is bound only to PR #64")
    try:
        return deferred_merge_details(
            github, issue_number=63, pr_number=pr_number,
            pr_head_sha40=pr_head_sha40, allow_merged=allow_merged,
        )
    except OwnerAuthorizationError as exc:
        if "deferred-close association is invalid" in str(exc):
            raise OwnerAuthorizationError(
                "Issue #63 deferred-close association is invalid: " + str(exc)
            ) from exc
        raise

def _ordinary_merge_autoclose_scope(github: Any, *, issue_number: int,
                                    pr_number: int, title: str) -> str:
    """Bind the full commit list; reject every unexpected auto-close carrier."""
    def validate_closer_text(value: str) -> None:
        all_refs = closing_issue_references(value)
        local_refs = closing_issue_references(value, owner_identity().repository)
        if all_refs != local_refs or any(number != issue_number for number in all_refs):
            raise OwnerAuthorizationError("ordinary merge metadata could auto-close a different Issue")

    validate_closer_text(title)
    commits = github.pull_request_commits(pr_number)
    if not isinstance(commits, list) or not commits:
        raise OwnerAuthorizationError("ordinary merge requires complete PR commit history")
    rows: list[dict[str, str]] = []
    for row in commits:
        commit = row.get("commit") if isinstance(row, dict) else None
        if (not isinstance(row, dict) or not isinstance(row.get("sha"), str)
                or SHA40.fullmatch(row["sha"]) is None
                or not isinstance(commit, dict) or not isinstance(commit.get("message"), str)):
            raise OwnerAuthorizationError("ordinary merge PR commit history is incomplete")
        message = commit["message"]
        validate_closer_text(message)
        rows.append({"sha": row["sha"], "message": message})

    closing = github.pull_request_closing_issues(pr_number)
    if (not isinstance(closing, list) or len(closing) != 1
            or not isinstance(closing[0], dict)
            or closing[0].get("number") != issue_number
            or not isinstance(closing[0].get("repository"), str)
            or closing[0]["repository"].casefold() != owner_identity().repository.casefold()):
        raise OwnerAuthorizationError("ordinary PR GitHub closing-Issue set is not this sole target")
    references = github.issue_pull_request_cross_references(issue_number)
    if not isinstance(references, list):
        raise OwnerAuthorizationError("ordinary Issue cross-reference history is unavailable")
    for row in references:
        if not isinstance(row, dict):
            raise OwnerAuthorizationError("ordinary Issue cross-reference history is malformed")
        if (row.get("pr_number") == pr_number
                and str(row.get("repository", "")).casefold() == owner_identity().repository.casefold()
                and row.get("will_close_target") is False):
            raise OwnerAuthorizationError("GitHub does not confirm the ordinary PR closes its target Issue")
    return hashlib.sha256(_canonical(rows)).hexdigest()


@verified_reads
@verified_exception_owner
def ordinary_merge_details(github: Any, *, issue_number: int,
                           pr_number: int, pr_head_sha40: str,
                           final_delivery_sha256: str | None = None,
                           final_delivery_subject_sha256: str | None = None,
                           ) -> dict[str, Any]:
    """Freeze an ordinary Issue's exact standalone auto-close association.

    This path deliberately does not adopt Issue #57 setup or Issue #63's
    deferred-close transaction. A different HEAD/body/title requires a new plan.
    """
    if (type(issue_number) is not int or issue_number < 1 or _legacy_issue(issue_number)
            or type(pr_number) is not int or pr_number < 1
            or not isinstance(pr_head_sha40, str) or SHA40.fullmatch(pr_head_sha40) is None):
        raise OwnerAuthorizationError("ordinary merge subject is invalid")
    pr = github.pull_request(pr_number)
    if (pr.get("number") != pr_number or pr.get("state") != "open"
            or pr.get("merged") is True or pr.get("draft") is not False
            or not isinstance(pr.get("head"), dict)
            or pr["head"].get("sha") != pr_head_sha40):
        raise OwnerAuthorizationError("ordinary merge requires the exact open non-draft PR HEAD")
    base = pr.get("base")
    base_repo = base.get("repo") if isinstance(base, dict) else None
    head_repo = pr["head"].get("repo")
    if (not isinstance(base, dict) or not isinstance(base_repo, dict)
            or base_repo.get("full_name") != owner_identity().repository
            or not isinstance(head_repo, dict) or head_repo.get("full_name") != owner_identity().repository
            or not isinstance(base.get("ref"), str) or not base["ref"]
            or not isinstance(base.get("sha"), str)
            or SHA40.fullmatch(base["sha"]) is None):
        raise OwnerAuthorizationError("ordinary merge requires an exact same-repository target base")
    metadata = github.repository_metadata()
    if (not isinstance(metadata, dict)
            or not isinstance(metadata.get("default_branch"), str)
            or not metadata["default_branch"]
            or base["ref"] != metadata["default_branch"]):
        raise OwnerAuthorizationError("ordinary auto-close merge requires the repository default branch")
    body, title = pr.get("body"), pr.get("title")
    if not isinstance(body, str) or not isinstance(title, str) or not title.strip():
        raise OwnerAuthorizationError("ordinary PR title/body is incomplete")
    try:
        association = parse_issue_association(body, issue_number)
    except WorkError as exc:
        raise OwnerAuthorizationError(f"ordinary PR Issue association is invalid: {exc}") from exc
    if association != "auto_close":
        raise OwnerAuthorizationError("ordinary PR must use a standalone Closes #N association")
    try:
        commits_sha256 = _ordinary_merge_autoclose_scope(
            github, issue_number=issue_number, pr_number=pr_number, title=title,
        )
    except (GitHubError, WorkError) as exc:
        raise OwnerAuthorizationError("ordinary merge auto-close metadata is unavailable") from exc
    details = {
        "target_issue_number": issue_number,
        "association_mode": "auto_close",
        "pr_body_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        "pr_title_sha256": hashlib.sha256(title.encode("utf-8")).hexdigest(),
        "pr_commits_sha256": commits_sha256,
        "closing_issue_numbers": [issue_number],
        "pr_base_ref": base["ref"],
        "pr_base_sha40": base["sha"],
        "merge_method": "merge",
    }
    if final_delivery_sha256 is None and final_delivery_subject_sha256 is None:
        # Identity-only preflight. A persisted approval plan must include both
        # checked final-delivery digests and is validated separately below.
        return details
    if (not isinstance(final_delivery_sha256, str)
            or SHA256.fullmatch(final_delivery_sha256) is None
            or not isinstance(final_delivery_subject_sha256, str)
            or SHA256.fullmatch(final_delivery_subject_sha256) is None):
        raise OwnerAuthorizationError("ordinary merge requires exact Final Delivery hashes")
    return {**details, "final_delivery_sha256": final_delivery_sha256,
            "final_delivery_subject_sha256": final_delivery_subject_sha256}


@verified_reads
@verified_exception_owner
def create_authorization_plan(
    github: Any, root: Path, *, operation: str, subject_sha256: str,
    issue_number: int = ISSUE_NUMBER, target_issue_number: int | None = None,
    pr_number: int | None = None, pr_head_sha40: str | None = None,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Read live GitHub subjects and create an immutable canonical plan."""
    if operation not in PLAN_OPERATIONS:
        raise OwnerAuthorizationError("unsupported owner operation")
    ordinary_target = (target_issue_number is not None and (not _legacy_issue(target_issue_number)))
    expected_issue = (target_issue_number if ordinary_target else
                      issue_number if operation in {"USER_REVIEW", "ADC_SUPERSEDE", "OWNER_RECOVERY",
                                                     "OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE",
                                                     "ISSUE_CLOSE", "ADC_POINTER_REPAIR"}
                      and target_issue_number is None else ISSUE_NUMBER)
    if (issue_number != expected_issue or not isinstance(subject_sha256, str)
            or SHA256.fullmatch(subject_sha256) is None
            or (target_issue_number is not None and not _positive(target_issue_number))
            or (pr_number is not None and not _positive(pr_number))
            or (pr_head_sha40 is not None and (not isinstance(pr_head_sha40, str)
                                               or SHA40.fullmatch(pr_head_sha40) is None))
            or ((operation in {"PR_MERGE", "USER_REVIEW", "USER_REVIEW_REWORK",
                               "USER_REVIEW_REWORK_RECOVERY", "EXECUTION_ADOPTION", "OWNER_RECOVERY",
                               "OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE", "ISSUE_CLOSE"})
                != (pr_number is not None)
                and not (operation == "OWNER_EXCEPTION_CONTINUE" and pr_number is None
                         and isinstance(details, dict) and isinstance(details.get("facts"), dict)
                         and isinstance(details["facts"].get("pre_pr"), dict)))):
        raise OwnerAuthorizationError("operation plan has an invalid exact subject")
    if operation == "ADC_APPROVE" and not ordinary_target:
        raise OwnerAuthorizationError("ADC_APPROVE is available only for an ordinary Issue")
    if operation == "ADC_SUPERSEDE" and _legacy_activation(target_issue_number):
        raise OwnerAuthorizationError("ADC_SUPERSEDE cannot target the Activation Issue")
    if operation == "PR_MERGE" and not _positive(target_issue_number):
        raise OwnerAuthorizationError("PR merge requires one exact target Issue")
    if operation == "PR_MERGE" and not _legacy_activation(target_issue_number) and issue_number != target_issue_number:
        raise OwnerAuthorizationError("PR_MERGE decision carrier must be the exact target Issue")
    if operation == "PR_MERGE" and _legacy_parent(target_issue_number) and pr_number != 64:
        raise OwnerAuthorizationError("Issue #63 merge authorization is bound only to existing PR #64")
    if operation == "EXECUTION_ADOPTION" and (not _legacy_parent(target_issue_number) or pr_number != 64):
        raise OwnerAuthorizationError("execution adoption is restricted to Issue #63 / PR #64")
    if operation == "USER_REVIEW" and target_issue_number is None and issue_number != 63:
        raise OwnerAuthorizationError("ordinary USER_REVIEW requires its exact target Issue")
    if operation == "USER_REVIEW" and _legacy_activation(target_issue_number):
        raise OwnerAuthorizationError("User Review cannot target the Activation Issue")
    if operation == "USER_REVIEW_REWORK" and (
            (target_issue_number is None or _legacy_issue(target_issue_number)) or pr_number is None or pr_head_sha40 is None):
        raise OwnerAuthorizationError("USER_REVIEW_REWORK requires one exact ordinary Issue, PR and remote HEAD")
    if operation == "USER_REVIEW_REWORK_RECOVERY" and (
            target_issue_number != 81 or pr_number != 82
            or pr_head_sha40 != BOOTSTRAP_REWORK_RECOVERY["remote_pr_head_sha40"]):
        raise OwnerAuthorizationError("USER_REVIEW_REWORK_RECOVERY is restricted to the fixed Issue #81 / PR #82 subject")
    if operation == "OWNER_RECOVERY" and (
            target_issue_number is None or _legacy_issue(target_issue_number)
            or issue_number != target_issue_number or pr_number is None or pr_head_sha40 is None):
        raise OwnerAuthorizationError("OWNER_RECOVERY requires one exact ordinary Issue, PR and HEAD")
    if operation in {"OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE", "ISSUE_CLOSE"} and (
            target_issue_number is None or _legacy_issue(target_issue_number)
            or issue_number != target_issue_number
            or ((pr_number is None or pr_head_sha40 is None)
                and not (operation == "OWNER_EXCEPTION_CONTINUE" and pr_number is None
                         and pr_head_sha40 is None and isinstance(details, dict)
                         and isinstance(details.get("facts"), dict)
                         and isinstance(details["facts"].get("pre_pr"), dict)))):
        raise OwnerAuthorizationError(f"{operation} requires one exact ordinary Issue, PR and HEAD")
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise OwnerAuthorizationError("owner authorization requires a regular repository root")
    try:
        if not worktree_clean(root):
            raise OwnerAuthorizationError("owner authorization requires the fixed reviewed commit in a clean worktree")
        source_head = head_sha40(root)
    except GitError as exc:
        raise OwnerAuthorizationError(str(exc)) from exc
    if details is None:
        details = {}
    if not isinstance(details, dict):
        raise OwnerAuthorizationError("authorization plan details must be an object")
    if operation in {"ADC_SUPERSEDE", "ADC_POINTER_REPAIR"} and (
            "predecessor_repair" in details or "pointer_repair" in details):
        from .phase_evidence import BOOTSTRAP_ISSUES
        excluded_targets = {None, 57, 63} | BOOTSTRAP_ISSUES
        if target_issue_number in excluded_targets:
            raise OwnerAuthorizationError("ADC repair requires an ordinary target Issue")
    try:
        _canonical(details)
        identity_github = github
        if operation == "USER_REVIEW":
            if type(github) is ReadOnlyGitHub:
                identity_github = github
            else:
                identity_github = command_reader(owner_identity().repository, ReadOnlyGitHub)
            identity_github.verify_read_only_scope()
        _check_identity(
            identity_github, issue_number, target_issue_number, pr_number, pr_head_sha40,
            check_pr_association=operation in {
                "PR_MERGE", "OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE", "ISSUE_CLOSE",
            },
            allow_merged_pr=operation == "ISSUE_CLOSE",
            activation_skip=(operation == "PR_MERGE" and
                             details.get("schema") == "PASES_CONSUMER_ACTIVATION_SKIP_MERGE_SCOPE_V1"),
        )
        if operation == "OWNER_RECOVERY":
            from .owner_recovery import validate_recovery_details
            validate_recovery_details(github, root, details)
            expected_subject = hashlib.sha256(_canonical({
                "schema": "PASES_OWNER_RECOVERY_SUBJECT_V1",
                "repository": details["facts"]["repository"],
                "issue_number": target_issue_number, "pr_number": pr_number,
                "pr_head_sha40": pr_head_sha40,
                "scope_sha256": details["scope_sha256"],
            })).hexdigest()
            if expected_subject != subject_sha256:
                raise OwnerAuthorizationError("OWNER_RECOVERY subject differs from its exact scope digest")
        if operation == "ADC_POINTER_REPAIR":
            from .adc import ADCError, inspect_adc_pointer_repair
            target = target_issue_number
            if target is None or issue_number != target:
                raise OwnerAuthorizationError("ADC_POINTER_REPAIR requires one exact ordinary Issue")
            try:
                anchor, observation = inspect_adc_pointer_repair(github, target)
            except ADCError as exc:
                raise OwnerAuthorizationError(f"ADC pointer repair preflight failed: {exc}") from exc
            if (details.get("predecessor_comment_id") != anchor.comment_id
                    or details.get("predecessor_sha256") != anchor.sha256
                    or details.get("predecessor_byte_length") != anchor.byte_length
                    or details.get("predecessor_state") != anchor.state
                    or details.get("pointer_repair") != observation):
                raise OwnerAuthorizationError("ADC pointer repair plan differs from its exact live observation")
        if operation in {"OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE"}:
            from .owner_recovery import validate_exception_details
            checked_details = validate_exception_details(
                github, root, details, operation=operation,
            )
            expected_subject = hashlib.sha256(_canonical({
                "schema": "PASES_OWNER_EXCEPTION_SUBJECT_V1",
                "repository": checked_details["facts"]["repository"],
                "issue_number": target_issue_number, "pr_number": pr_number,
                "pr_head_sha40": pr_head_sha40, "operation": operation,
                "scope_sha256": checked_details["scope_sha256"],
            })).hexdigest()
            if expected_subject != subject_sha256:
                raise OwnerAuthorizationError("owner exception subject differs from its exact scope digest")
        if operation == "USER_REVIEW":
            _validate_user_review_subject(
                identity_github, root, issue_number=issue_number, pr_number=pr_number,
                pr_head_sha40=pr_head_sha40, details=details,
            )
        if operation == "PR_MERGE":
            if details.get("schema") == "PASES_CONSUMER_ACTIVATION_SKIP_MERGE_SCOPE_V1":
                from .consumer_activation import skipped_setup_merge_details
                expected_details = skipped_setup_merge_details(
                    github, issue_number=target_issue_number, pr_number=pr_number, pr_head_sha40=pr_head_sha40,
                    solo_owner_review=details.get("review_authority") == "EXACT_OWNER_PR_MERGE_V1",
                )
                expected_subject = pr_merge_subject_sha256({
                    "repository": owner_identity().repository, "target_issue_number": target_issue_number,
                    "pr_number": pr_number, "pr_head_sha40": pr_head_sha40, "details": expected_details,
                })
                if details != expected_details or subject_sha256 != expected_subject:
                    raise OwnerAuthorizationError("Activation PR_MERGE scope differs from the exact setup PR")
            elif details.get("schema") == "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1":
                from .owner_recovery import exception_merge_details
                expected_details = exception_merge_details(
                    github, issue_number=target_issue_number, pr_number=pr_number,
                    pr_head_sha40=pr_head_sha40,
                    completion_comment_id=details.get("exception_applied_comment_id"),
                )
                expected_subject = pr_merge_subject_sha256({
                    "repository": owner_identity().repository, "target_issue_number": target_issue_number,
                    "pr_number": pr_number, "pr_head_sha40": pr_head_sha40,
                    "details": expected_details,
                })
                if details != expected_details or subject_sha256 != expected_subject:
                    raise OwnerAuthorizationError("exception PR_MERGE plan differs from its exact completion and PR")
            elif _legacy_parent(target_issue_number):
                expected_details = issue63_deferred_merge_details(
                    github, pr_number=pr_number, pr_head_sha40=pr_head_sha40,
                )
            elif _legacy_activation(target_issue_number):
                expected_details = {"target_issue_number": 57}
            else:
                expected_details = ordinary_merge_details(
                    github, issue_number=target_issue_number, pr_number=pr_number,
                    pr_head_sha40=pr_head_sha40,
                    final_delivery_sha256=details.get("final_delivery_sha256"),
                    final_delivery_subject_sha256=details.get("final_delivery_subject_sha256"),
                )
            if details != expected_details:
                raise OwnerAuthorizationError("PR merge plan no longer matches its exact subject")
        if operation == "ISSUE_CLOSE":
            from .owner_recovery import exception_close_details
            expected_details, expected_subject = exception_close_details(
                github, issue_number=target_issue_number, pr_number=pr_number,
                pr_head_sha40=pr_head_sha40,
            )
            if details != expected_details or subject_sha256 != expected_subject:
                raise OwnerAuthorizationError("ISSUE_CLOSE plan differs from the exact merged exception subject")
    except (GitHubError, TypeError, ValueError) as exc:
        if isinstance(exc, OwnerAuthorizationError):
            raise
        raise OwnerAuthorizationError(str(exc)) from exc
    payload = {
        "schema": PLAN_SCHEMA, "repository": owner_identity().repository, "repository_id": owner_identity().repository_id,
        "owner_id": owner_identity().owner_id, "issue_number": issue_number, "operation": operation,
        "subject_sha256": subject_sha256, "pr_number": pr_number,
        "pr_head_sha40": pr_head_sha40, "target_issue_number": target_issue_number,
        "source_head_sha40": source_head, "details": details,
    }
    payload["approval_scope_sha256"] = _approval_scope_sha256(payload)
    return _validate_plan({**payload, "plan_sha256": hashlib.sha256(_canonical(payload)).hexdigest()})


def bind_adc_candidate_preflight(details: dict[str, Any], report: dict[str, Any]) -> dict[str, Any]:
    """Bind a passing exact-byte ADC preflight into an ordinary ADC plan subject."""
    if (not isinstance(details, dict) or not isinstance(report, dict)
            or report.get("schema") != "PASES_ADC_SCOPE_PREFLIGHT_V1"
            or report.get("status") != "PASS"
            or not isinstance(report.get("report_sha256"), str)
            or SHA256.fullmatch(report["report_sha256"]) is None
            or not isinstance(report.get("source_head_sha40"), str)
            or SHA40.fullmatch(report["source_head_sha40"]) is None):
        raise OwnerAuthorizationError("ADC candidate preflight report is not a complete PASS")
    return {
        **details,
        "preflight_report_sha256": report["report_sha256"],
        "preflight_source_head_sha40": report["source_head_sha40"],
    }


def verify_adc_candidate_preflight(plan: dict[str, Any], report: dict[str, Any]) -> None:
    """Reject changed candidate bytes or source HEAD before authorization/publication."""
    details = plan.get("details") if isinstance(plan, dict) else None
    if (not isinstance(details, dict)
            or not isinstance(details.get("preflight_report_sha256"), str)
            or SHA256.fullmatch(details["preflight_report_sha256"]) is None
            or not isinstance(details.get("preflight_source_head_sha40"), str)
            or SHA40.fullmatch(details["preflight_source_head_sha40"]) is None
            or not isinstance(report, dict) or report.get("status") != "PASS"
            or report.get("schema") != "PASES_ADC_SCOPE_PREFLIGHT_V1"
            or report.get("candidate_sha256") != plan.get("subject_sha256")
            or report.get("report_sha256") != details["preflight_report_sha256"]
            or report.get("source_head_sha40") != details["preflight_source_head_sha40"]
            or report.get("source_head_sha40") != plan.get("source_head_sha40")):
        raise OwnerAuthorizationError("ADC candidate preflight report or source HEAD changed after plan creation")


def write_authorization_plan(path: Path, plan: dict[str, Any]) -> None:
    """Create a canonical plan file once; never replace an existing plan."""
    verified = _validate_plan(plan)
    path = Path(path)
    if path.exists() or path.is_symlink():
        raise OwnerAuthorizationError("authorization plan output already exists")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, stat.S_IRUSR | stat.S_IWUSR)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(_canonical(verified) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
    except OSError as exc:
        raise OwnerAuthorizationError("could not create immutable authorization plan") from exc


@validate_with_plan_owner
def _validate_plan(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != PLAN_FIELDS:
        raise OwnerAuthorizationError("authorization plan has unknown or missing fields")
    plan = dict(value)
    supplied = plan.pop("plan_sha256")
    allowed_issue = (_positive(plan.get("issue_number"))
                     if plan.get("operation") in {"USER_REVIEW", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR",
                                                   "RULESET_PLAN_APPLY", "PR_MERGE",
                                                   "OWNER_RECOVERY", "OWNER_EXCEPTION_CONTINUE",
                                                   "OWNER_EXCEPTION_COMPLETE", "ISSUE_CLOSE"}
                     else plan.get("issue_number") == ISSUE_NUMBER)
    if (plan.get("schema") != PLAN_SCHEMA or plan.get("repository") != owner_identity().repository
            or plan.get("repository_id") != owner_identity().repository_id or plan.get("owner_id") != owner_identity().owner_id
            or plan.get("issue_number") != (
                plan.get("target_issue_number")
                if plan.get("target_issue_number") is not None
                and (not _legacy_issue(plan.get("target_issue_number")))
                else plan.get("issue_number")
                if plan.get("operation") in {"USER_REVIEW", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR"}
                and plan.get("target_issue_number") is None
                else ISSUE_NUMBER
            ) or plan.get("operation") not in PLAN_OPERATIONS
            or not isinstance(plan.get("subject_sha256"), str)
            or SHA256.fullmatch(plan["subject_sha256"]) is None
            or (plan.get("target_issue_number") is not None and not _positive(plan["target_issue_number"]))
            or (plan.get("pr_number") is not None and not _positive(plan["pr_number"]))
            or (plan.get("pr_head_sha40") is not None and (not isinstance(plan["pr_head_sha40"], str)
                                                            or SHA40.fullmatch(plan["pr_head_sha40"]) is None))
            or ((plan.get("pr_number") is None) != (plan.get("pr_head_sha40") is None))
            or ((plan["operation"] in {"PR_MERGE", "USER_REVIEW", "USER_REVIEW_REWORK",
                                        "USER_REVIEW_REWORK_RECOVERY", "EXECUTION_ADOPTION",
                                        "OWNER_RECOVERY", "OWNER_EXCEPTION_CONTINUE",
                                        "OWNER_EXCEPTION_COMPLETE", "ISSUE_CLOSE"})
                != (plan.get("pr_number") is not None)
                and not (plan["operation"] == "OWNER_EXCEPTION_CONTINUE"
                         and plan.get("pr_number") is None
                         and isinstance(plan.get("details"), dict)
                         and isinstance(plan["details"].get("facts"), dict)
                         and isinstance(plan["details"]["facts"].get("pre_pr"), dict)))
            or not isinstance(plan.get("source_head_sha40"), str)
            or SHA40.fullmatch(plan["source_head_sha40"]) is None
            or not isinstance(plan.get("details"), dict)
            or not isinstance(plan.get("approval_scope_sha256"), str)
            or SHA256.fullmatch(plan["approval_scope_sha256"]) is None
            or plan["approval_scope_sha256"] != _approval_scope_sha256(plan)
            or not isinstance(supplied, str) or SHA256.fullmatch(supplied) is None
            or hashlib.sha256(_canonical(plan)).hexdigest() != supplied):
        raise OwnerAuthorizationError("authorization plan digest or subject is invalid")
    details = plan["details"]
    preflight_fields = {"preflight_report_sha256", "preflight_source_head_sha40"}
    if "proposal_comment_id" in details:
        # The comment that shows the complete contract to the owner before the approval.
        if plan["operation"] not in {"ADC_APPROVE", "ADC_SUPERSEDE"} or not _positive(details["proposal_comment_id"]):
            raise OwnerAuthorizationError("only a contract plan may bind the comment of its proposal")
        details = {key: value for key, value in details.items() if key != "proposal_comment_id"}
    if preflight_fields & set(details):
        if (not preflight_fields.issubset(details)
                or not isinstance(details.get("preflight_report_sha256"), str)
                or SHA256.fullmatch(details["preflight_report_sha256"]) is None
                or details.get("preflight_source_head_sha40") != plan["source_head_sha40"]):
            raise OwnerAuthorizationError("ADC plan preflight digest/source HEAD binding is invalid")
    ordinary_target = (plan["target_issue_number"] is not None
                       and (not _legacy_issue(plan["target_issue_number"])))
    if plan["operation"] == "ADC_APPROVE" and (
            not ordinary_target
            or details.get("publish_state") != "approved"
            or set(details) not in ({"publish_state"}, {"publish_state", *preflight_fields})):
        raise OwnerAuthorizationError("ADC_APPROVE plan must bind an ordinary Issue and approved publication")
    if plan["operation"] == "ADC_SUPERSEDE" and _legacy_activation(plan["target_issue_number"]):
        raise OwnerAuthorizationError("ADC_SUPERSEDE plan cannot target the Activation Issue")
    if plan["operation"] == "ADC_SUPERSEDE":
        predecessor_fields = {
            "predecessor_comment_id", "predecessor_sha256", "predecessor_byte_length", "predecessor_state",
        }
        allowed_details = {
            frozenset(predecessor_fields),
            frozenset(predecessor_fields | {"predecessor_repair"}),
            frozenset(predecessor_fields | preflight_fields),
            frozenset(predecessor_fields | {"predecessor_repair"} | preflight_fields),
        }
        if frozenset(details) not in allowed_details:
            raise OwnerAuthorizationError("ADC_SUPERSEDE plan predecessor fields are invalid")
        if (not _positive(details["predecessor_comment_id"])
                or not isinstance(details["predecessor_sha256"], str)
                or SHA256.fullmatch(details["predecessor_sha256"]) is None
                or not _positive(details["predecessor_byte_length"])
                or details["predecessor_state"] != "approved"):
            raise OwnerAuthorizationError("ADC_SUPERSEDE plan must bind its current approved predecessor")
        if "predecessor_repair" in details:
            repair = details["predecessor_repair"]
            from .phase_evidence import BOOTSTRAP_ISSUES
            if plan.get("target_issue_number") in ({None, 57, 63} | BOOTSTRAP_ISSUES):
                raise OwnerAuthorizationError("ADC supersede repair requires an ordinary target Issue")
            repair_fields = {
                "schema", "status", "pointer_record_comment_id", "pointer_record_body_sha256",
                "adc_comment_created_at", "adc_comment_updated_at", "adc_comment_author_id",
                "adc_comment_body_sha256", "adc_comment_byte_length",
            }
            if (not isinstance(repair, dict) or set(repair) != repair_fields
                    or repair.get("schema") != "PASES_ADC_SUPERSEDE_REPAIR_OBSERVATION_V1"
                    or repair.get("status") not in {"MISSING", "BODY_MISMATCH", "NON_TEXT"}
                    or not _positive(repair.get("pointer_record_comment_id"))
                    or not isinstance(repair.get("pointer_record_body_sha256"), str)
                    or SHA256.fullmatch(repair["pointer_record_body_sha256"]) is None):
                raise OwnerAuthorizationError("ADC_SUPERSEDE repair observation is malformed")
            missing = repair["status"] == "MISSING"
            if missing:
                if any(repair.get(key) is not None for key in (
                        "adc_comment_created_at", "adc_comment_updated_at", "adc_comment_author_id",
                        "adc_comment_body_sha256", "adc_comment_byte_length")):
                    raise OwnerAuthorizationError("missing ADC repair observation must not claim comment content")
            else:
                if (not isinstance(repair.get("adc_comment_created_at"), str)
                        or not isinstance(repair.get("adc_comment_updated_at"), str)
                        or not _positive(repair.get("adc_comment_author_id"))):
                    raise OwnerAuthorizationError("ADC repair observation lacks exact comment identity")
                if repair["status"] == "BODY_MISMATCH":
                    if (not isinstance(repair.get("adc_comment_body_sha256"), str)
                            or SHA256.fullmatch(repair["adc_comment_body_sha256"]) is None
                            or not _positive(repair.get("adc_comment_byte_length"))):
                        raise OwnerAuthorizationError("ADC body mismatch observation lacks exact bytes")
                elif (repair.get("adc_comment_body_sha256") is not None
                      or repair.get("adc_comment_byte_length") is not None):
                    raise OwnerAuthorizationError("non-text ADC observation must not claim a body digest")
    if plan["operation"] == "ADC_POINTER_REPAIR":
        fields = {
            "predecessor_comment_id", "predecessor_sha256", "predecessor_byte_length",
            "predecessor_state", "pointer_repair",
        }
        if (not ordinary_target or set(details) != fields
                or not _positive(details.get("predecessor_comment_id"))
                or not isinstance(details.get("predecessor_sha256"), str)
                or SHA256.fullmatch(details["predecessor_sha256"]) is None
                or not _positive(details.get("predecessor_byte_length"))
                or details.get("predecessor_state") != "approved"):
            raise OwnerAuthorizationError("ADC_POINTER_REPAIR plan has an invalid approved anchor")
        observation = details.get("pointer_repair")
        observation_fields = {
            "schema", "anchor_comment_id", "anchor_sha256", "anchor_byte_length", "anchor_state",
            "anchor_record_comment_id", "anchor_record_sha256", "damaged_records",
            "journal_observation_sha256", "observed_comment_count", "observed_last_comment_id",
        }
        if (not isinstance(observation, dict) or set(observation) != observation_fields
                or observation.get("schema") != "PASES_ADC_POINTER_REPAIR_OBSERVATION_V1"
                or observation.get("anchor_comment_id") != details["predecessor_comment_id"]
                or observation.get("anchor_sha256") != details["predecessor_sha256"]
                or observation.get("anchor_byte_length") != details["predecessor_byte_length"]
                or observation.get("anchor_state") != "approved"
                or not _positive(observation.get("anchor_record_comment_id"))
                or not isinstance(observation.get("anchor_record_sha256"), str)
                or SHA256.fullmatch(observation["anchor_record_sha256"]) is None
                or not isinstance(observation.get("journal_observation_sha256"), str)
                or SHA256.fullmatch(observation["journal_observation_sha256"]) is None
                or not _positive(observation.get("observed_comment_count"))
                or not _positive(observation.get("observed_last_comment_id"))
                or not isinstance(observation.get("damaged_records"), list)
                or not observation["damaged_records"]):
            raise OwnerAuthorizationError("ADC_POINTER_REPAIR complete observation is malformed")
        damaged_ids: list[int] = []
        for row in observation["damaged_records"]:
            if (not isinstance(row, dict) or set(row) != {"comment_id", "body_sha256"}
                    or not _positive(row.get("comment_id"))
                    or row["comment_id"] <= observation["anchor_record_comment_id"]
                    or row["comment_id"] > observation["observed_last_comment_id"]
                    or not isinstance(row.get("body_sha256"), str)
                    or SHA256.fullmatch(row["body_sha256"]) is None):
                raise OwnerAuthorizationError("ADC_POINTER_REPAIR damaged-tail observation is invalid")
            damaged_ids.append(row["comment_id"])
        if damaged_ids != sorted(set(damaged_ids)):
            raise OwnerAuthorizationError("ADC_POINTER_REPAIR damaged-tail IDs are duplicated or unordered")
    if plan["operation"] == "RULESET_PLAN_APPLY" and (
            not _positive(plan["target_issue_number"])
            or details != {"activation_issue_number": plan["target_issue_number"]}):
        raise OwnerAuthorizationError("Ruleset authorization plan must bind its exact Activation Issue")
    if plan["operation"] in {"OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE"}:
        from .owner_recovery import validate_exception_plan
        validate_exception_plan(plan)
    if plan["operation"] == "PR_MERGE":
        target = plan["target_issue_number"]
        if not _positive(target):
            raise OwnerAuthorizationError("PR merge requires an exact target Issue")
        if not _legacy_activation(target) and plan["issue_number"] != target:
            raise OwnerAuthorizationError("deferred-close plan carrier does not bind its target Issue")
        if details.get("schema") == "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1":
            expected_fields = {
                "schema", "target_issue_number", "association_mode", "pr_body_sha256",
                "pr_title_sha256", "pr_commits_sha256", "closing_issue_numbers",
                "issue_auto_close_link", "merge_commit_title", "merge_commit_message",
                "pr_base_ref", "pr_base_sha40", "exception_operation_id",
                "exception_intent_comment_id", "exception_intent_sha256",
                "exception_applied_comment_id", "exception_applied_sha256",
                "exception_plan_sha256", "exception_scope_sha256",
                "exception_owner_decision_comment_id", "unmet_gates", "residual_risks",
                "follow_up", "pr_disposition",
            }
            if (_legacy_issue(target) or set(details) != expected_fields
                    or details.get("target_issue_number") != target
                    or details.get("association_mode") != "deferred_close"
                    or details.get("closing_issue_numbers") != []
                    or details.get("issue_auto_close_link") is not False
                    or details.get("pr_disposition") != "merge"
                    or details.get("merge_commit_title") != f"Merge PR #{plan['pr_number']} at {plan['pr_head_sha40'][:12]}"
                    or closing_issue_references(details.get("merge_commit_title", ""))
                    or closing_issue_references(details.get("merge_commit_message", ""))
                    or not isinstance(details.get("pr_base_ref"), str) or not details["pr_base_ref"]
                    or not isinstance(details.get("pr_base_sha40"), str)
                    or SHA40.fullmatch(details["pr_base_sha40"]) is None
                    or not isinstance(details.get("exception_operation_id"), str)
                    or not details["exception_operation_id"]
                    or any(not _positive(details.get(key)) for key in (
                        "exception_intent_comment_id", "exception_applied_comment_id",
                        "exception_owner_decision_comment_id"))
                    or not isinstance(details.get("unmet_gates"), dict)
                    or not isinstance(details.get("residual_risks"), list) or not details["residual_risks"]
                    or not isinstance(details.get("follow_up"), str) or not details["follow_up"].strip()
                    or any(not isinstance(details.get(field), str) or SHA256.fullmatch(details[field]) is None
                           for field in ("pr_body_sha256", "pr_title_sha256", "pr_commits_sha256",
                                         "exception_intent_sha256", "exception_applied_sha256",
                                         "exception_plan_sha256", "exception_scope_sha256"))):
                raise OwnerAuthorizationError("exception PR merge plan is not bound to one applied completion")
        elif details.get("schema") == "PASES_CONSUMER_ACTIVATION_SKIP_MERGE_SCOPE_V1":
            expected_fields = {"schema", "target_issue_number", "pr_base_ref", "pr_base_sha40",
                               "pr_title_sha256", "pr_body_sha256", "merge_commit_title", "merge_commit_message"}
            if "review_authority" in details or "review_risk" in details:
                expected_fields |= {"review_authority", "review_risk"}
                if (details.get("review_authority") != "EXACT_OWNER_PR_MERGE_V1" or
                        details.get("review_risk") != "Independent GitHub review is waived for this isolated Setup PR only."):
                    raise OwnerAuthorizationError("Activation setup review authority is invalid")
            if (set(details) != expected_fields or details.get("target_issue_number") != target
                    or plan["issue_number"] != target or not isinstance(details.get("pr_base_ref"), str)
                    or not details["pr_base_ref"] or not isinstance(details.get("pr_base_sha40"), str)
                    or SHA40.fullmatch(details["pr_base_sha40"]) is None
                    or any(not isinstance(details.get(field), str) or SHA256.fullmatch(details[field]) is None
                           for field in ("pr_title_sha256", "pr_body_sha256"))
                    or details.get("merge_commit_title") != f"Merge PR #{plan['pr_number']} at {plan['pr_head_sha40'][:12]}"
                    or details.get("merge_commit_message") != "Merge the approved Activation Setup PR. Keep the Activation Issue open."
                    or closing_issue_references(details["merge_commit_title"])
                    or closing_issue_references(details["merge_commit_message"])):
                raise OwnerAuthorizationError("Activation PR merge authorization scope is invalid")
        elif _legacy_activation(target):
            if details != {"target_issue_number": 57}:
                raise OwnerAuthorizationError("Activation Setup PR merge authorization target is invalid")
        elif _legacy_parent(target):
            expected_fields = {
                "target_issue_number", "association_mode", "pr_body_sha256", "pr_title_sha256",
                "pr_commits_sha256", "closing_issue_numbers", "issue_auto_close_link",
                "merge_commit_title", "merge_commit_message",
            }
            if (set(details) != expected_fields or details.get("target_issue_number") != target
                    or details.get("association_mode") != "deferred_close"
                    or details.get("closing_issue_numbers") != []
                    or details.get("issue_auto_close_link") is not False
                    or any(not isinstance(details.get(field), str) or SHA256.fullmatch(details[field]) is None
                           for field in ("pr_body_sha256", "pr_title_sha256", "pr_commits_sha256"))
                    or details.get("merge_commit_title") != f"Merge PR #{plan['pr_number']} at {plan['pr_head_sha40'][:12]}"
                    or details.get("merge_commit_message") != merge_commit_message(target)
                    or closing_issue_references(details.get("merge_commit_title", ""))
                    or closing_issue_references(details.get("merge_commit_message", ""))):
                raise OwnerAuthorizationError("deferred-close PR merge authorization plan details are invalid")
        if not _legacy_issue(target) and details.get("schema") not in {
                "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1", "PASES_CONSUMER_ACTIVATION_SKIP_MERGE_SCOPE_V1"}:
            if (not _positive(target) or plan["issue_number"] != target
                    or set(details) != {"target_issue_number", "association_mode",
                                        "pr_body_sha256", "pr_title_sha256", "pr_commits_sha256",
                                        "closing_issue_numbers", "pr_base_ref", "pr_base_sha40", "merge_method",
                                        "final_delivery_sha256", "final_delivery_subject_sha256"}
                    or details.get("target_issue_number") != target
                    or details.get("association_mode") != "auto_close"
                    or details.get("closing_issue_numbers") != [target]
                    or details.get("merge_method") != "merge"
                    or not isinstance(details.get("pr_base_ref"), str) or not details["pr_base_ref"]
                    or not isinstance(details.get("pr_base_sha40"), str)
                    or SHA40.fullmatch(details["pr_base_sha40"]) is None
                    or any(not isinstance(details.get(field), str)
                           or SHA256.fullmatch(details[field]) is None
                           for field in ("pr_body_sha256", "pr_title_sha256", "pr_commits_sha256",
                                         "final_delivery_sha256", "final_delivery_subject_sha256"))):
                raise OwnerAuthorizationError("ordinary PR merge plan is not an exact auto-close subject")
    if plan["operation"] == "ISSUE_CLOSE":
        expected_fields = {
            "schema", "target_issue_number", "pr_number", "pr_head_sha40", "merge_commit_sha40",
            "merge_subject_sha256", "merge_plan_sha256", "merge_approval_scope_sha256",
            "merge_owner_decision_comment_id", "exception_operation_id", "exception_scope_sha256",
            "exception_applied_comment_id", "exception_applied_sha256", "follow_up", "quality_status",
        }
        if ((plan["target_issue_number"] is None or _legacy_issue(plan["target_issue_number"]))
                or set(details) != expected_fields
                or details.get("schema") != "PASES_OWNER_EXCEPTION_CLOSE_SCOPE_V1"
                or details.get("target_issue_number") != plan["target_issue_number"]
                or details.get("pr_number") != plan["pr_number"]
                or details.get("pr_head_sha40") != plan["pr_head_sha40"]
                or not isinstance(details.get("merge_commit_sha40"), str)
                or SHA40.fullmatch(details["merge_commit_sha40"]) is None
                or details.get("quality_status") != "NOT_RUN"
                or any(not isinstance(details.get(field), str) or SHA256.fullmatch(details[field]) is None
                       for field in ("merge_subject_sha256", "merge_plan_sha256",
                                     "merge_approval_scope_sha256", "exception_scope_sha256",
                                     "exception_applied_sha256"))
                or not isinstance(details.get("exception_operation_id"), str)
                or not details["exception_operation_id"]
                or not _positive(details.get("merge_owner_decision_comment_id"))
                or not _positive(details.get("exception_applied_comment_id"))
                or not isinstance(details.get("follow_up"), str) or not details["follow_up"].strip()):
            raise OwnerAuthorizationError("ISSUE_CLOSE plan is not bound to an exact owner-merged exception PR")
        expected_subject = hashlib.sha256(_canonical({
            "schema": "PASES_OWNER_EXCEPTION_CLOSE_SUBJECT_V1",
            "repository": plan["repository"], "issue_number": plan["target_issue_number"],
            "pr_number": plan["pr_number"], "pr_head_sha40": plan["pr_head_sha40"],
            "merge_commit_sha40": details["merge_commit_sha40"],
            "merge_subject_sha256": details["merge_subject_sha256"],
        })).hexdigest()
        if plan["subject_sha256"] != expected_subject:
            raise OwnerAuthorizationError("ISSUE_CLOSE subject digest differs from its exact merged PR")
    if plan["operation"] == "USER_REVIEW":
        common_fields = {"review_session_sha256", "readiness_sha256", "adc_sha256",
                         "pr_head_sha40", "feedback_sha256"}
        current_fields = common_fields | {"project_profile_sha256", "verifier_user_id"}
        merge_fields = current_fields | {"merge_scope_sha256"}
        expected_fields = (common_fields, current_fields, merge_fields)
        digest_fields = (common_fields | {"merge_scope_sha256"} & set(details)) - {"pr_head_sha40"}
        if (set(details) not in expected_fields
                or (plan["target_issue_number"] is not None and not ordinary_target)
                or details.get("pr_head_sha40") != plan["pr_head_sha40"]
                or any(not isinstance(details.get(key), str) or SHA256.fullmatch(details[key]) is None
                       for key in digest_fields)
                or not isinstance(details.get("pr_head_sha40"), str)
                or SHA40.fullmatch(details["pr_head_sha40"]) is None
                or (set(details) in (current_fields, merge_fields)
                    and (not isinstance(details.get("project_profile_sha256"), str)
                         or SHA256.fullmatch(details["project_profile_sha256"]) is None
                         or not _positive(details.get("verifier_user_id"))))):
            raise OwnerAuthorizationError("User Review authorization plan details are invalid")
    if plan["operation"] == "USER_REVIEW_REWORK":
        expected_fields = {
            "review_session_sha256", "readiness_sha256", "adc_sha256", "pr_head_sha40",
            "session_adc_comment_id", "session_adc_sha256", "session_pr_head_sha40",
            "feedback_sha256", "current_adc_comment_id", "current_adc_sha256",
            "source_head_sha40", "prior_review_decision_comment_id",
            "remediation_targets", "remediation_feedback_sha256",
            "remediation_scope_sha256", "bootstrap",
        }
        targets = details.get("remediation_targets")
        if ((plan["target_issue_number"] is None or _legacy_issue(plan["target_issue_number"]))
                or set(details) != expected_fields
                or details.get("pr_head_sha40") != plan["pr_head_sha40"]
                or details.get("session_pr_head_sha40") != plan["pr_head_sha40"]
                or details.get("source_head_sha40") != plan["source_head_sha40"]
                or any(not isinstance(details.get(key), str) or SHA256.fullmatch(details[key]) is None
                       for key in ("review_session_sha256", "readiness_sha256", "adc_sha256",
                                   "session_adc_sha256", "feedback_sha256", "current_adc_sha256",
                                   "remediation_feedback_sha256", "remediation_scope_sha256"))
                or details.get("adc_sha256") != details.get("session_adc_sha256")
                or not _positive(details.get("session_adc_comment_id"))
                or not _positive(details.get("current_adc_comment_id"))
                or (details.get("prior_review_decision_comment_id") is not None
                    and not _positive(details.get("prior_review_decision_comment_id")))
                or not isinstance(details.get("session_pr_head_sha40"), str)
                or SHA40.fullmatch(details["session_pr_head_sha40"]) is None
                or not isinstance(details.get("source_head_sha40"), str)
                or SHA40.fullmatch(details["source_head_sha40"]) is None
                or type(details.get("bootstrap")) is not bool
                or not isinstance(targets, list) or not targets
                or any(not isinstance(item, str) or not item for item in targets)
                or targets != sorted(set(targets))
                or details.get("remediation_scope_sha256")
                   != rework_scope_sha256(plan["issue_number"], plan["pr_number"], details)):
            raise OwnerAuthorizationError("USER_REVIEW_REWORK plan details are invalid")
        if details["bootstrap"]:
            for key, value in BOOTSTRAP_REWORK.items():
                actual_key = key
                if details.get(actual_key) != value:
                    raise OwnerAuthorizationError("bootstrap USER_REVIEW_REWORK subject differs from Issue #81 contract")
            if (plan["issue_number"] != 81 or plan["target_issue_number"] != 81
                    or plan["pr_number"] != 82
                    or details["session_adc_comment_id"] != 7249507024
                    or details["session_pr_head_sha40"] != BOOTSTRAP_REWORK["session_pr_head_sha40"]
                    or not _positive(details.get("prior_review_decision_comment_id"))
                    or targets != list(BOOTSTRAP_REWORK_TARGETS)):
                raise OwnerAuthorizationError("bootstrap USER_REVIEW_REWORK is outside the fixed Issue #81 subject")
        elif (details["adc_sha256"] != details["current_adc_sha256"]
              or details["session_adc_comment_id"] != details["current_adc_comment_id"]
              or details["session_pr_head_sha40"] != details["source_head_sha40"]):
            raise OwnerAuthorizationError("ordinary USER_REVIEW_REWORK must use one current exact subject")
    if plan["operation"] == "USER_REVIEW_REWORK_RECOVERY":
        expected_fields = {
            "original_plan_sha256", "original_approval_scope_sha256", "original_source_head_sha40",
            "original_v5_comment_id", "original_v5_body_sha256", "original_v5_owner_id",
            "original_v5_created_at", "original_v5_updated_at", "review_session_sha256",
            "readiness_sha256", "session_adc_comment_id", "session_adc_sha256",
            "session_pr_head_sha40", "feedback_sha256", "current_adc_comment_id",
            "current_adc_sha256", "remote_pr_head_sha40", "source_head_sha40",
            "source_paths", "source_paths_sha256", "additional_post_v5_feedback_event",
            "recovery_scope_sha256",
        }
        paths = details.get("source_paths")
        if (plan["issue_number"] != 81 or plan["target_issue_number"] != 81
                or plan["pr_number"] != 82
                or plan["pr_head_sha40"] != BOOTSTRAP_REWORK_RECOVERY["remote_pr_head_sha40"]
                or set(details) != expected_fields
                or any(details.get(key) != value for key, value in BOOTSTRAP_REWORK_RECOVERY.items())
                or details.get("original_v5_owner_id") != owner_identity().owner_id
                or details.get("additional_post_v5_feedback_event")
                   != BOOTSTRAP_REWORK_ADDITIONAL_POST_V5_FEEDBACK
                or details.get("source_head_sha40") != plan["source_head_sha40"]
                or not all(isinstance(details.get(key), str) and SHA256.fullmatch(details[key])
                           for key in ("original_v5_body_sha256", "source_paths_sha256"))
                or not isinstance(details.get("original_v5_created_at"), str)
                or not details["original_v5_created_at"].endswith("Z")
                or details.get("original_v5_updated_at") != details.get("original_v5_created_at")
                or not isinstance(paths, list) or not paths
                or paths != sorted(set(paths))
                or any(not isinstance(path, str) or not path for path in paths)
                or not set(paths).issubset(BOOTSTRAP_REWORK_PATHS)
                or hashlib.sha256(_canonical(paths)).hexdigest() != details.get("source_paths_sha256")
                or details.get("recovery_scope_sha256")
                   != recovery_scope_sha256(plan["issue_number"], plan["pr_number"], details)
                or plan["subject_sha256"] != recovery_subject_sha256(details)):
            raise OwnerAuthorizationError("USER_REVIEW_REWORK_RECOVERY details differ from the fixed Issue #81 contract")
    if plan["operation"] == "EXECUTION_ADOPTION":
        adoption = details.get("adoption_plan") if set(details) == {"adoption_plan"} else None
        required = {
            "schema", "repository", "repository_id", "owner_id", "issue_number", "issue_kind",
            "issue_phase", "issue_labels", "adc_comment_id", "adc_sha256", "phase_intent_comment_id",
            "phase_applied_comment_id", "phase_applied_payload_sha256", "pr_number", "pr_url",
            "pr_id", "pr_title_sha256", "pr_body_sha256", "pr_author_user_id",
            "selected_base_ref", "selected_base_sha40", "branch_ref", "observed_start_head_sha40",
            "attachment_id", "adoption_id", "historical_binding_provenance", "ci_check_runs",
            "ci_evidence_sha256", "plan_sha256",
        }
        if (not _legacy_parent(plan["target_issue_number"]) or plan["pr_number"] != 64
                or not isinstance(adoption, dict) or set(adoption) != required
                or adoption.get("schema") != "PASES_EXECUTION_ADOPTION_PLAN_V1"
                or adoption.get("repository") != owner_identity().repository
                or adoption.get("repository_id") != owner_identity().repository_id
                or adoption.get("owner_id") != owner_identity().owner_id
                or adoption.get("issue_number") != ISSUE_NUMBER
                or adoption.get("pr_number") != 64
                or not _positive(adoption.get("pr_author_user_id"))
                or adoption.get("issue_kind") != "single"
                or adoption.get("issue_phase") != "requirements"
                or not isinstance(adoption.get("issue_labels"), list)
                or any(not isinstance(label, str) for label in adoption.get("issue_labels", []))
                or adoption.get("issue_labels") != sorted(set(adoption.get("issue_labels", [])))
                or not {"kind:single", "phase:requirements"}.issubset(set(adoption.get("issue_labels", [])))
                or any(label.startswith("attention:") for label in adoption.get("issue_labels", []))
                or adoption.get("historical_binding_provenance") != "UNVERIFIED"
                or adoption.get("observed_start_head_sha40") != plan["pr_head_sha40"]
                or adoption.get("adc_comment_id") != 6248703643
                or adoption.get("adc_sha256") != "b83620dc5d977c3f96c7ad792fded202b70a78f0c97d637bfcc64d8ef8e89306"
                or not _positive(adoption.get("phase_intent_comment_id"))
                or not _positive(adoption.get("phase_applied_comment_id"))
                or adoption.get("phase_applied_comment_id") <= adoption.get("phase_intent_comment_id")
                or adoption.get("pr_url") != f"https://github.com/{owner_identity().repository}/pull/64"
                or not isinstance(adoption.get("plan_sha256"), str)
                or SHA256.fullmatch(adoption["plan_sha256"]) is None
                or not _positive(adoption.get("pr_id"))
                or any(not isinstance(adoption.get(key), str) or SHA256.fullmatch(adoption[key]) is None
                       for key in ("pr_title_sha256", "pr_body_sha256"))
                or plan["subject_sha256"] != adoption["plan_sha256"]
                or not isinstance(adoption.get("selected_base_sha40"), str)
                or SHA40.fullmatch(adoption["selected_base_sha40"]) is None
                or not isinstance(adoption.get("ci_evidence_sha256"), str)
                or SHA256.fullmatch(adoption["ci_evidence_sha256"]) is None
                or not isinstance(adoption.get("attachment_id"), str)
                or SHA256.fullmatch(adoption["attachment_id"]) is None
                or not isinstance(adoption.get("adoption_id"), str)
                or SHA256.fullmatch(adoption["adoption_id"]) is None
                or hashlib.sha256(_canonical({key: value for key, value in adoption.items()
                                              if key != "plan_sha256"})).hexdigest()
                   != adoption["plan_sha256"]):
            raise OwnerAuthorizationError("execution adoption authorization does not bind a valid exact plan")
    return {**plan, "plan_sha256": supplied}


def read_authorization_plan(path: Path) -> dict[str, Any]:
    path = Path(path)
    try:
        if path.is_symlink() or not path.is_file():
            raise OwnerAuthorizationError("authorization plan must be a regular file")
        raw = path.read_bytes()
        value = json.loads(raw.decode("utf-8", errors="strict"))
    except OwnerAuthorizationError:
        raise
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise OwnerAuthorizationError("authorization plan is unreadable or invalid JSON") from exc
    plan = _validate_plan(value)
    if raw != _canonical(plan) + b"\n":
        raise OwnerAuthorizationError("authorization plan is not in canonical byte form")
    return plan


@verified_reads
def _read_back_decision(github: Any, *, issue_number: int, **expected: Any) -> Any:
    """Run the complete decision verifier after a POST, in a pass of its own."""
    return read_verified_owner_decision(github, issue_number=issue_number, **expected)


@verified_reads
@verified_exception_owner
def _read_history(
    github: Any, issue_number: int = ISSUE_NUMBER, *, reject_foreign_markers: bool = False,
) -> tuple[tuple[int, Any], ...]:
    """Read owner decisions direct/list/direct, optionally rejecting foreign markers."""
    _check_identity(github, issue_number, None, None, None)
    initial = github.issue_comments(issue_number)
    def marked(rows: list[Any]) -> list[dict[str, Any]]:
        selected = []
        for row in rows:
            body = row.get("body") if isinstance(row, dict) else None
            user = row.get("user") if isinstance(row, dict) else None
            trusted_owner = (isinstance(user, dict) and user.get("type") == "User"
                             and user.get("id") == owner_identity().owner_id)
            # Writers include foreign-authored reserved markers so the complete
            # history validator rejects them before any dependent owner-decision
            # write. Feedback readers keep treating those comments as feedback.
            if (_has_owner_decision_marker(body)
                    and (reject_foreign_markers or trusted_owner)):
                selected.append(row)
        return selected
    first = marked(initial)
    ids = [row.get("id") for row in first]
    if (any(not _positive(value) for value in ids) or ids != sorted(ids)
            or len(ids) != len(set(ids))):
        raise OwnerAuthorizationError("owner decision history IDs are invalid or nonmonotonic")
    direct_before = {comment_id: github.issue_comment(issue_number, comment_id) for comment_id in ids}
    second = marked(github.issue_comments(issue_number))
    second_ids = [row.get("id") for row in second]
    if second_ids != ids:
        raise OwnerAuthorizationError("owner decision history changed during direct/list/direct readback")
    direct_after = {comment_id: github.issue_comment(issue_number, comment_id) for comment_id in ids}
    for row in second:
        fingerprint = _comment_fingerprint(row, owner_identity().repository, issue_number)
        comment_id = fingerprint[0]
        if (_comment_fingerprint(direct_before[comment_id], owner_identity().repository, issue_number) != fingerprint
                or _comment_fingerprint(direct_after[comment_id], owner_identity().repository, issue_number) != fingerprint):
            raise OwnerAuthorizationError("owner decision carrier changed during direct/list/direct readback")
    try:
        return verify_owner_decision_history_tail(second, owner_identity().repository, issue_number, owner_identity().owner_id)
    except OwnerDecisionError as exc:
        raise OwnerAuthorizationError(str(exc)) from exc


def _check_owner_local_tty(stdin: Any) -> None:
    terminal = sys.stdin if stdin is None else stdin
    try:
        interactive = bool(terminal.isatty())
    except (AttributeError, OSError, ValueError) as exc:
        raise OwnerAuthorizationError("AUTH_TRANSPORT_UNAVAILABLE: owner-local interactive TTY is required") from exc
    cloud_markers = ("CODEX_ENVIRONMENT_ID", "CODEX_EXEC_SERVER_REMOTE_BASE_URL", "CODEX_CLOUD", "CODESPACE_NAME")
    has_cloud_marker = any(os.environ.get(key) for key in cloud_markers)
    shared_auth = any(os.environ.get(key) for key in (
        "GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN"))
    if not interactive or has_cloud_marker or shared_auth:
        raise OwnerAuthorizationError(
            "AUTH_TRANSPORT_UNAVAILABLE: use the owner's independent trusted local TTY and local gh authentication"
        )


def _decision_body_v2(plan: dict[str, Any], predecessor: int | None) -> str:
    payload = {
        "schema": SCHEMA_V2, "repository": owner_identity().repository, "issue_number": plan["issue_number"],
        "operation": plan["operation"], "subject_sha256": plan["subject_sha256"],
        "plan_sha256": plan["plan_sha256"],
        "operation_plan_sha256": (plan["subject_sha256"]
                                  if plan["operation"] == "RULESET_PLAN_APPLY" else None),
        "pr_number": plan["pr_number"],
        "pr_head_sha40": plan["pr_head_sha40"], "owner_id": owner_identity().owner_id,
        "evidence_channel": "owner_local_tty_v1", "predecessor_comment_id": predecessor,
    }
    if set(payload) != FIELDS_V2:
        raise OwnerAuthorizationError("owner decision V2 schema contract is inconsistent")
    return f"{START_V2}{_canonical(payload).decode('utf-8')}\n-->"


def _decision_body_v3(plan: dict[str, Any], predecessor: int | None,
                      grant: ChatApprovalGrant) -> str:
    if (grant.outcome != "APPROVED"
            or grant.operation != plan["operation"]
            or grant.repository != plan["repository"]
            or grant.issue_number != plan["issue_number"]
            or grant.subject_sha256 != plan["subject_sha256"]
            or grant.plan_sha256 != plan["plan_sha256"]
            or grant.approval_scope_sha256 != plan["approval_scope_sha256"]
            or grant.pr_number != plan["pr_number"]
            or grant.pr_head_sha40 != plan["pr_head_sha40"]
            or grant.source != "operator_reported_direct_user_message"):
        raise OwnerAuthorizationError("CHAT_CONFIRMATION_REQUIRED: grant does not bind this exact operation")
    payload = {
        "schema": SCHEMA_V3, "repository": owner_identity().repository, "issue_number": plan["issue_number"],
        "operation": plan["operation"], "subject_sha256": plan["subject_sha256"],
        "plan_sha256": plan["plan_sha256"],
        "operation_plan_sha256": (plan["subject_sha256"]
                                  if plan["operation"] in {"RULESET_PLAN_APPLY", "EXECUTION_ADOPTION"} else None),
        "approval_scope_sha256": plan["approval_scope_sha256"],
        "pr_number": plan["pr_number"], "pr_head_sha40": plan["pr_head_sha40"],
        "owner_id": owner_identity().owner_id, "evidence_channel": "chat_confirmed_gh_v1",
        "predecessor_comment_id": predecessor,
    }
    if set(payload) != FIELDS_V3:
        raise OwnerAuthorizationError("owner decision V3 schema contract is inconsistent")
    return f"{START_V3}{_canonical(payload).decode('utf-8')}\n-->"


def _decision_body_v4(plan: dict[str, Any], predecessor: int | None, *,
                      evidence_channel: str = "operator_reported_cli_v1") -> str:
    if (plan["operation"] not in {"ADC_APPROVE", "ADC_SUPERSEDE", "PR_MERGE", "OWNER_RECOVERY",
                                   "OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE",
                                   "ISSUE_CLOSE", "ADC_POINTER_REPAIR"}
            or (plan["target_issue_number"] is None or _legacy_issue(plan["target_issue_number"]))
            or plan["issue_number"] != plan["target_issue_number"]):
        raise OwnerAuthorizationError("V4 owner decisions are limited to ordinary Issue operations")
    if (evidence_channel not in {"operator_reported_cli_v1", "operator_reported_chat_v1"}
            or (evidence_channel == "operator_reported_chat_v1"
                and plan["operation"] != "OWNER_RECOVERY")
            or (plan["operation"] in {"OWNER_RECOVERY", "OWNER_EXCEPTION_CONTINUE",
                                      "OWNER_EXCEPTION_COMPLETE", "ISSUE_CLOSE"}
                and (not _positive(plan["pr_number"])
                     or not isinstance(plan["pr_head_sha40"], str)
                     or SHA40.fullmatch(plan["pr_head_sha40"]) is None)
                and not (plan["operation"] == "OWNER_EXCEPTION_CONTINUE"
                         and plan["pr_number"] is None and plan["pr_head_sha40"] is None
                         and isinstance(plan.get("details", {}).get("facts", {}).get("pre_pr"), dict)))):
        raise OwnerAuthorizationError("V4 owner decision channel or exact PR subject is invalid")
    payload = {
        "schema": SCHEMA_V4, "repository": owner_identity().repository, "issue_number": plan["issue_number"],
        "operation": plan["operation"], "subject_sha256": plan["subject_sha256"],
        "plan_sha256": plan["plan_sha256"],
        "operation_plan_sha256": (plan["subject_sha256"]
                                  if plan["operation"] in {"ADC_APPROVE", "ADC_SUPERSEDE",
                                                            "ADC_POINTER_REPAIR"} else None),
        "approval_scope_sha256": plan["approval_scope_sha256"],
        "pr_number": plan["pr_number"], "pr_head_sha40": plan["pr_head_sha40"],
        "owner_id": owner_identity().owner_id, "evidence_channel": evidence_channel,
        "predecessor_comment_id": predecessor,
    }
    if set(payload) != FIELDS_V4:
        raise OwnerAuthorizationError("owner decision V4 schema contract is inconsistent")
    return f"{START_V4}{_canonical(payload).decode('utf-8')}\n-->"


def _verify_ruleset_plan_approval(github: Any, plan: dict[str, Any], *, write_missing: bool) -> int:
    if (plan["operation"] != "RULESET_PLAN_APPLY"
            or not _positive(plan["target_issue_number"])):
        raise OwnerAuthorizationError("Ruleset plan approval requires a configured positive Activation Issue")
    issue_number = plan["target_issue_number"]
    expected = f"{RULESET_APPROVAL_PREFIX}{plan['subject_sha256']}\nPASES-REPOSITORY: {owner_identity().repository}"
    issue = github.issue(issue_number)
    comments = [row for row in github.issue_comments(issue_number) if isinstance(row, dict)]
    matches = [row for row in comments if row.get("body") == expected]
    if len(matches) > 1:
        raise OwnerAuthorizationError("exact Ruleset plan approval is duplicated")
    if not matches and write_missing:
        try:
            response = github.create_issue_comment(issue_number, expected)
            comment_id = response.get("id") if isinstance(response, dict) else None
            if not _positive(comment_id):
                raise OwnerAuthorizationError("Ruleset plan approval response lacks a comment ID")
        except (GitHubError, OwnerAuthorizationError) as exc:
            # The result may be ambiguous. Read back once; never retry the POST.
            comments = [row for row in github.issue_comments(issue_number) if isinstance(row, dict)]
            matches = [row for row in comments if row.get("body") == expected]
            if len(matches) != 1:
                raise OwnerAuthorizationError("Ruleset plan approval write is ambiguous; no retry was attempted") from exc
        else:
            comments = [row for row in github.issue_comments(issue_number) if isinstance(row, dict)]
            matches = [row for row in comments if row.get("body") == expected]
    if len(matches) != 1:
        raise OwnerAuthorizationError("exact Ruleset plan approval is missing")
    selected = matches[0]
    comment_id = selected.get("id")
    if not _positive(comment_id):
        raise OwnerAuthorizationError("Ruleset plan approval comment ID is invalid")
    first = github.issue_comment(issue_number, comment_id)
    listed_again = [row for row in github.issue_comments(issue_number) if row.get("id") == comment_id]
    final = github.issue_comment(issue_number, comment_id)
    user = final.get("user") if isinstance(final.get("user"), dict) else {}
    fingerprints = (_comment_fingerprint(first, owner_identity().repository, issue_number),
                    _comment_fingerprint(listed_again[0], owner_identity().repository, issue_number),
                    _comment_fingerprint(final, owner_identity().repository, issue_number)) if len(listed_again) == 1 else ()
    if (len(listed_again) != 1 or fingerprints[0] != fingerprints[1]
            or fingerprints[1] != fingerprints[2] or final.get("body") != expected
            or user.get("id") != owner_identity().owner_id or user.get("type") != "User"
            or not isinstance(issue, dict) or issue.get("number") != issue_number
            or issue.get("state") != "open" or issue.get("repository_url") != f"https://api.github.com/repos/{owner_identity().repository}"):
        raise OwnerAuthorizationError("exact Ruleset approval failed owner/source/direct-list-direct verification")
    return comment_id


def _validate_adc_authorization_subject(
    github: Any, plan: dict[str, Any], subject_bytes: bytes | None,
    *, issue_number: int = ISSUE_NUMBER,
) -> None:
    """Revalidate final ADC bytes and their live predecessor before any decision write."""
    if subject_bytes is None or not isinstance(subject_bytes, bytes):
        raise OwnerAuthorizationError("ADC_SUPERSEDE requires the exact approval-ready ADC bytes")
    if hashlib.sha256(subject_bytes).hexdigest() != plan.get("subject_sha256"):
        raise OwnerAuthorizationError("ADC source bytes differ from the exact authorization plan")
    from .adc import (ADCError, inspect_adc_pointer_repair, inspect_adc_supersede_repair,
                      validate_approval_ready_adc, verify_adc)
    try:
        details = plan["details"]
        if "predecessor_repair" in details:
            predecessor, repair = inspect_adc_supersede_repair(github, issue_number)
            if repair != details["predecessor_repair"]:
                raise OwnerAuthorizationError("current ADC repair observation changed after plan creation")
        else:
            predecessor = verify_adc(github, issue_number).pointer
        if (predecessor.state != "approved"
                or predecessor.comment_id != details.get("predecessor_comment_id")
                or predecessor.sha256 != details.get("predecessor_sha256")
                or predecessor.byte_length != details.get("predecessor_byte_length")
                or predecessor.state != details.get("predecessor_state")):
            raise OwnerAuthorizationError("current approved ADC predecessor changed after plan creation")
        validate_approval_ready_adc(
            subject_bytes, owner_identity().repository, issue_number,
            current_pointer=predecessor, check_current_pointer=True,
        )
    except ADCError as exc:
        raise OwnerAuthorizationError(f"ADC approval-ready preflight failed: {exc}") from exc


def _validate_ordinary_adc_authorization_subject(
    github: Any, plan: dict[str, Any], subject_bytes: bytes | None,
) -> None:
    issue_number = plan["target_issue_number"]
    if (issue_number is None or _legacy_issue(issue_number)) or plan["issue_number"] != issue_number:
        raise OwnerAuthorizationError("ADC V4 authorization requires an ordinary target Issue")
    if subject_bytes is None or not isinstance(subject_bytes, bytes):
        raise OwnerAuthorizationError("ADC authorization requires the exact approval-ready ADC bytes")
    if hashlib.sha256(subject_bytes).hexdigest() != plan.get("subject_sha256"):
        raise OwnerAuthorizationError("ADC source bytes differ from the exact authorization plan")
    from .adc import (ADCError, inspect_adc_pointer_repair, inspect_adc_supersede_repair,
                      validate_approval_ready_adc, verify_adc)
    try:
        issue = github.issue(issue_number)
        if (not isinstance(issue, dict) or issue.get("number") != issue_number
                or issue.get("state") != "open" or issue.get("pull_request") is not None
                or issue.get("repository_url") != f"https://api.github.com/repos/{owner_identity().repository}"
                or not is_ordinary_issue_target(issue, issue_number, repository=github.repo)):
            raise OwnerAuthorizationError("ADC target must remain an open ordinary Issue")
        try:
            if plan["operation"] == "ADC_SUPERSEDE" and "predecessor_repair" in plan["details"]:
                current, repair = inspect_adc_supersede_repair(github, issue_number)
                if repair != plan["details"]["predecessor_repair"]:
                    raise OwnerAuthorizationError("current ADC repair observation changed after plan creation")
            elif plan["operation"] == "ADC_POINTER_REPAIR":
                current, repair = inspect_adc_pointer_repair(
                    github, issue_number, expected_observation=plan["details"].get("pointer_repair"),
                )
                if repair != plan["details"].get("pointer_repair"):
                    raise OwnerAuthorizationError("ADC pointer repair observation changed after plan creation")
            else:
                current = verify_adc(github, issue_number).pointer
        except ADCError as exc:
            if (plan["operation"] == "ADC_APPROVE"
                    and str(exc) == "Issue has no Agent Development Contract pointer"):
                current = None
            else:
                raise
        if plan["operation"] == "ADC_APPROVE":
            if current is not None:
                raise OwnerAuthorizationError("ADC_APPROVE requires that the Issue has no current ADC pointer")
        elif plan["operation"] in {"ADC_SUPERSEDE", "ADC_POINTER_REPAIR"}:
            details = plan["details"]
            if (current is None or current.state != "approved"
                    or current.comment_id != details.get("predecessor_comment_id")
                    or current.sha256 != details.get("predecessor_sha256")
                    or current.byte_length != details.get("predecessor_byte_length")
                    or current.state != details.get("predecessor_state")):
                raise OwnerAuthorizationError("current approved ADC predecessor changed after plan creation")
        else:
            raise OwnerAuthorizationError("operation is not an ADC approval route")
        validate_approval_ready_adc(
            subject_bytes, owner_identity().repository, issue_number,
            current_pointer=current, check_current_pointer=True,
        )
    except ADCError as exc:
        raise OwnerAuthorizationError(f"ADC approval-ready preflight failed: {exc}") from exc


@verified_exception_owner
def authorize_plan(
    github: Any, root: Path, plan_path: Path, *, stdin: Any = None,
    input_fn: Callable[[str], str] = input, user_review_context: dict[str, Any] | None = None,
    source_validator: Callable[[], Any] | None = None,
    subject_bytes: bytes | None = None,
) -> dict[str, Any]:
    """Confirm and append one V2 owner decision; no blind retry is attempted."""
    _check_owner_local_tty(stdin)
    plan = read_authorization_plan(plan_path)
    if plan.get("repository") != github.repo:
        raise OwnerAuthorizationError("owner plan repository differs from the live repository")
    if plan["operation"] == "USER_REVIEW":
        raise OwnerAuthorizationError(
            "User Review requires the direct in-process chat confirmation path; owner-local V2 is disabled"
        )
    if plan["operation"] == "EXECUTION_ADOPTION":
        raise OwnerAuthorizationError(
            "EXECUTION_ADOPTION requires an exact same-chat V3 decision; owner-local TTY/V2 cannot authorize it"
        )
    if plan["operation"] in {"ADC_APPROVE", "ADC_POINTER_REPAIR"}:
        raise OwnerAuthorizationError(
            "ADC_APPROVE requires the ordinary-Issue V4 standard-host route; ADC_POINTER_REPAIR uses that route"
        )
    if plan["operation"] in {"USER_REVIEW_REWORK", "USER_REVIEW_REWORK_RECOVERY"}:
        raise OwnerAuthorizationError("User Review rework/recovery requires its dedicated standard-host carrier")
    try:
        if not worktree_clean(Path(root)) or head_sha40(Path(root)) != plan["source_head_sha40"]:
            raise OwnerAuthorizationError("fixed reviewed source HEAD changed or worktree is dirty")
    except GitError as exc:
        raise OwnerAuthorizationError(str(exc)) from exc
    identity = github.authenticated_user()
    if identity.get("type") != "User" or identity.get("id") != owner_identity().owner_id:
        raise OwnerAuthorizationError("authenticated GitHub actor is not the configured owner")
    refreshed = create_authorization_plan(
        github, root, operation=plan["operation"], subject_sha256=plan["subject_sha256"],
        issue_number=plan["issue_number"], target_issue_number=plan["target_issue_number"],
        pr_number=plan["pr_number"], pr_head_sha40=plan["pr_head_sha40"], details=plan["details"],
    )
    if refreshed != plan:
        raise OwnerAuthorizationError("live repository, Issue, PR, subject, or plan changed; regenerate the plan")
    print("Owner-local GitHub authorization (this is not a ChatGPT signature):", file=sys.stderr)
    print(json.dumps({key: plan[key] for key in (
        "operation", "repository", "issue_number", "target_issue_number", "subject_sha256",
        "pr_number", "pr_head_sha40", "plan_sha256",
    )}, sort_keys=True, indent=2), file=sys.stderr)
    try:
        supplied = input_fn("Type the exact displayed plan SHA-256 to authorize: ").strip()
    except (EOFError, KeyboardInterrupt, OSError) as exc:
        raise OwnerAuthorizationError("owner authorization cancelled; no GitHub write was attempted") from exc
    if supplied != plan["plan_sha256"]:
        raise OwnerAuthorizationError("typed plan SHA does not match; no GitHub write was attempted")
    refreshed_after_confirmation = create_authorization_plan(
        github, root, operation=plan["operation"], subject_sha256=plan["subject_sha256"],
        issue_number=plan["issue_number"], target_issue_number=plan["target_issue_number"],
        pr_number=plan["pr_number"], pr_head_sha40=plan["pr_head_sha40"], details=plan["details"],
    )
    if refreshed_after_confirmation != plan:
        raise OwnerAuthorizationError("live subject changed after confirmation; no GitHub write was attempted")
    if plan["operation"] == "ADC_SUPERSEDE":
        if source_validator is None:
            raise OwnerAuthorizationError("ADC_SUPERSEDE requires a live source validator before authorization")
        _validate_adc_authorization_subject(github, plan, subject_bytes)
    if source_validator is not None:
        revalidated_context = source_validator()
        if plan["operation"] == "USER_REVIEW":
            user_review_context = revalidated_context

    if plan["operation"] == "USER_REVIEW":
        if not isinstance(user_review_context, dict):
            raise OwnerAuthorizationError("USER_REVIEW commit requires its exact validated session and feedback context")
        details = plan["details"]
        session = user_review_context.get("session")
        if (getattr(session, "sha256", None) != details.get("review_session_sha256")
                or getattr(getattr(session, "subject", None), "readiness_sha256", None)
                   != details.get("readiness_sha256")
                or plan["pr_head_sha40"] != details.get("pr_head_sha40")
                or plan["subject_sha256"] != user_review_context.get("subject_sha256")
                or user_review_context.get("details") != details):
            raise OwnerAuthorizationError("validated User Review context differs from the approved plan")
        from .user_review_relay import publish_owner_local_user_review_decision
        approval = publish_owner_local_user_review_decision(
            github, repository=owner_identity().repository, issue_number=plan["issue_number"],
            pr_number=plan["pr_number"], repository_owner_user_id=owner_identity().owner_id,
            session=session, readiness_sha256=details["readiness_sha256"],
            adc_sha256=details["adc_sha256"], pr_head_sha40=details["pr_head_sha40"],
            feedback_sha256=details["feedback_sha256"], plan_sha256=plan["plan_sha256"],
        )
        return {
            "status": "AUTHORIZED", "operation": "USER_REVIEW",
            "plan_sha256": plan["plan_sha256"], "subject_sha256": plan["subject_sha256"],
            "owner_decision_comment_id": approval.comment_id,
            "evidence_type": approval.evidence_type,
            "evidence_channel": approval.evidence_channel, "chat_signature": False,
        }

    history = _read_history(github, plan["issue_number"], reject_foreign_markers=True)
    same_subject = [(comment_id, decision) for comment_id, decision in history
                    if decision.operation == plan["operation"]
                    and decision.subject_sha256 == plan["subject_sha256"]
                    and decision.pr_number == plan["pr_number"]
                    and decision.pr_head_sha40 == plan["pr_head_sha40"]]
    if len(same_subject) > 1:
        raise OwnerAuthorizationError("operation subject already has duplicate owner decisions")
    if same_subject:
        comment_id, decision = same_subject[0]
        if (decision.schema != SCHEMA_V2 or decision.plan_sha256 != plan["plan_sha256"]
                or decision.evidence_channel != "owner_local_tty_v1"):
            raise OwnerAuthorizationError("operation subject is already authorized under a different record")
    else:
        predecessor = history[-1][0] if history else None
        body = _decision_body_v2(plan, predecessor)
        try:
            github.create_issue_comment(plan["issue_number"], body)
        except GitHubError as exc:
            # Reconcile a possibly successful POST by complete readback. Never issue a second POST.
            try:
                verified = read_verified_owner_decision(
                    github, issue_number=plan["issue_number"], owner_id=owner_identity().owner_id,
                    operation=plan["operation"], subject_sha256=plan["subject_sha256"],
                    expected_pr_number=plan["pr_number"], expected_pr_head_sha40=plan["pr_head_sha40"],
                    expected_plan_sha256=plan["plan_sha256"], repository_id=owner_identity().repository_id,
                )
            except OwnerDecisionError as verify_error:
                raise OwnerAuthorizationError("owner decision POST is ambiguous; no retry was attempted") from verify_error
            decision = verified.decision
            comment_id = verified.comment_id
        else:
            verified = read_verified_owner_decision(
                github, issue_number=plan["issue_number"], owner_id=owner_identity().owner_id,
                operation=plan["operation"], subject_sha256=plan["subject_sha256"],
                expected_pr_number=plan["pr_number"], expected_pr_head_sha40=plan["pr_head_sha40"],
                expected_plan_sha256=plan["plan_sha256"], repository_id=owner_identity().repository_id,
            )
            decision = verified.decision
            comment_id = verified.comment_id
    result: dict[str, Any] = {
        "status": "AUTHORIZED", "operation": plan["operation"], "plan_sha256": plan["plan_sha256"],
        "subject_sha256": plan["subject_sha256"], "owner_decision_comment_id": comment_id,
        "evidence_type": SCHEMA_V2, "evidence_channel": "owner_local_tty_v1",
        "chat_signature": False,
    }
    if plan["operation"] == "RULESET_PLAN_APPLY":
        result["ruleset_approval_comment_id"] = _verify_ruleset_plan_approval(
            github, plan, write_missing=True,
        )
    return result


def refuse_chat_only_exception(plan: Any) -> None:
    """Refuse a chat-only approval of an exception before any GitHub request."""
    if isinstance(plan, dict) and plan.get("operation") in EXCEPTION_OPERATIONS:
        raise OwnerAuthorizationError(
            f"{plan['operation']} needs the recorded approval of owner-authorize-commit, not a chat-only approval")


def _without_chat_only_exception(function: Callable[..., dict[str, Any]]) -> Callable[..., dict[str, Any]]:
    """Run the refusal outside the decorator that reads the repository owner."""
    @functools.wraps(function)
    def wrapped(github: Any, root: Path, plan: dict[str, Any], *args: Any, **kwargs: Any) -> dict[str, Any]:
        refuse_chat_only_exception(plan)
        return function(github, root, plan, *args, **kwargs)
    return wrapped


@_without_chat_only_exception
@verified_exception_owner
def authorize_chat_confirmed_plan(
    github: Any, root: Path, plan: dict[str, Any], grant: ChatApprovalGrant, *,
    user_review_context: dict[str, Any] | None = None,
    source_validator: Callable[[], Any] | None = None,
    subject_bytes: bytes | None = None,
) -> dict[str, Any]:
    """Append one V3 decision from an ephemeral same-chat confirmation grant.

    This is intentionally an in-process API: the CLI cannot authenticate a
    ChatGPT user-role event and therefore must never accept approval through a
    command-line switch or JSON file. The record describes operator-reported
    chat confirmation and the authenticated GitHub actor, not a signed chat.
    """
    checked = _validate_plan(plan)
    if checked["operation"] == "USER_REVIEW_REWORK_RECOVERY":
        raise OwnerAuthorizationError("USER_REVIEW_REWORK_RECOVERY requires its dedicated recovery carrier")
    if checked["operation"] == "USER_REVIEW_REWORK":
        raise OwnerAuthorizationError("USER_REVIEW_REWORK uses the standard-host V5 carrier, not V3")
    if (checked["operation"] in {"ADC_APPROVE", "ADC_POINTER_REPAIR"}
            or (checked["operation"] == "ADC_SUPERSEDE"
                and (checked["target_issue_number"] is not None and not _legacy_issue(checked["target_issue_number"])))):
        raise OwnerAuthorizationError("ordinary ADC operations require the standard-host V4 route")
    if not isinstance(grant, ChatApprovalGrant):
        raise OwnerAuthorizationError("CHAT_CONFIRMATION_REQUIRED: typed direct-chat grant is missing")
    # Bind every field before any GitHub write and verify the carrier body can
    # only be formed for this exact scope.
    _decision_body_v3(checked, None, grant)
    try:
        if not worktree_clean(Path(root)) or head_sha40(Path(root)) != checked["source_head_sha40"]:
            raise OwnerAuthorizationError("fixed reviewed source HEAD changed or worktree is dirty")
    except GitError as exc:
        raise OwnerAuthorizationError(str(exc)) from exc
    identity = github.authenticated_user()
    if identity.get("type") != "User" or identity.get("id") != owner_identity().owner_id:
        raise OwnerAuthorizationError("authenticated GitHub actor is not the configured owner")
    refreshed = create_authorization_plan(
        github, root, operation=checked["operation"], subject_sha256=checked["subject_sha256"],
        issue_number=checked["issue_number"], target_issue_number=checked["target_issue_number"],
        pr_number=checked["pr_number"], pr_head_sha40=checked["pr_head_sha40"],
        details=checked["details"],
    )
    if refreshed != checked:
        raise OwnerAuthorizationError("live repository, Issue, PR, source, or plan changed after chat approval")
    if checked["operation"] == "ADC_SUPERSEDE":
        if source_validator is None:
            raise OwnerAuthorizationError("ADC_SUPERSEDE requires a live source validator before authorization")
        _validate_adc_authorization_subject(github, checked, subject_bytes)
    if source_validator is not None:
        revalidated_context = source_validator()
        if checked["operation"] == "USER_REVIEW":
            user_review_context = revalidated_context
        if checked["operation"] == "EXECUTION_ADOPTION":
            if revalidated_context != checked["details"]["adoption_plan"]:
                raise OwnerAuthorizationError("live adoption preflight differs from the exact approved plan")

    if checked["operation"] == "OWNER_RECOVERY":
        if source_validator is None:
            raise OwnerAuthorizationError(f"{checked['operation']} requires a live exact-scope source validator")
        if revalidated_context != checked["details"]:
            raise OwnerAuthorizationError("live owner-operation scope differs from the approved plan")
        revalidated_context = source_validator()
        if revalidated_context != checked["details"]:
            raise OwnerAuthorizationError("live owner-operation scope changed before authorization")
        identity = github.authenticated_user()
        if identity.get("type") != "User" or identity.get("id") != owner_identity().owner_id:
            raise OwnerAuthorizationError("authenticated GitHub actor changed before OWNER_RECOVERY")
        history = _read_history(github, checked["issue_number"], reject_foreign_markers=True)
        same_subject = [(comment_id, decision) for comment_id, decision in history
                        if decision.operation == checked["operation"]
                        and decision.subject_sha256 == checked["subject_sha256"]]
        if same_subject:
            raise OwnerAuthorizationError("owner operation subject already has a decision; no replay was attempted")
        predecessor = history[-1][0] if history else None
        body = _decision_body_v4(
            checked, predecessor, evidence_channel="operator_reported_chat_v1",
        )
        try:
            github.create_issue_comment(checked["issue_number"], body)
        except GitHubError as exc:
            try:
                verified = read_verified_owner_decision(
                    github, issue_number=checked["issue_number"], owner_id=owner_identity().owner_id,
                    operation=checked["operation"], subject_sha256=checked["subject_sha256"],
                    expected_pr_number=checked["pr_number"], expected_pr_head_sha40=checked["pr_head_sha40"],
                    expected_plan_sha256=checked["plan_sha256"], repository_id=owner_identity().repository_id,
                    expected_approval_scope_sha256=checked["approval_scope_sha256"],
                    expected_schema=SCHEMA_V4,
                )
            except OwnerDecisionError as verify_error:
                raise OwnerAuthorizationError("owner-operation V4 POST is ambiguous; no retry was attempted") from verify_error
            if verified.decision.evidence_channel != "operator_reported_chat_v1":
                raise OwnerAuthorizationError("OWNER_RECOVERY readback selected another evidence channel") from exc
        else:
            verified = read_verified_owner_decision(
                github, issue_number=checked["issue_number"], owner_id=owner_identity().owner_id,
                operation=checked["operation"], subject_sha256=checked["subject_sha256"],
                expected_pr_number=checked["pr_number"], expected_pr_head_sha40=checked["pr_head_sha40"],
                expected_plan_sha256=checked["plan_sha256"], repository_id=owner_identity().repository_id,
                expected_approval_scope_sha256=checked["approval_scope_sha256"],
                expected_schema=SCHEMA_V4,
            )
        if verified.decision.evidence_channel != "operator_reported_chat_v1":
            raise OwnerAuthorizationError("owner-operation V4 readback has an incompatible evidence channel")
        return {
            "status": "AUTHORIZED", "operation": checked["operation"],
            "plan_sha256": checked["plan_sha256"], "subject_sha256": checked["subject_sha256"],
            "approval_scope_sha256": checked["approval_scope_sha256"],
            "owner_decision_comment_id": verified.comment_id,
            "evidence_type": SCHEMA_V4, "evidence_channel": "operator_reported_chat_v1",
            "chat_signature": False,
        }

    if checked["operation"] == "EXECUTION_ADOPTION" and source_validator is None:
        raise OwnerAuthorizationError("EXECUTION_ADOPTION requires a fresh exact-plan source validator")

    if checked["operation"] == "USER_REVIEW":
        if not isinstance(user_review_context, dict):
            raise OwnerAuthorizationError("USER_REVIEW requires its exact validated session and feedback context")
        details = checked["details"]
        session = user_review_context.get("session")
        if (getattr(session, "sha256", None) != details.get("review_session_sha256")
                or getattr(getattr(session, "subject", None), "readiness_sha256", None)
                   != details.get("readiness_sha256")
                or checked["pr_head_sha40"] != details.get("pr_head_sha40")
                or checked["subject_sha256"] != user_review_context.get("subject_sha256")
                or user_review_context.get("details") != details):
            raise OwnerAuthorizationError("validated User Review context differs from the approved plan")
        from .user_review_relay import publish_chat_confirmed_user_review_decision
        approval = publish_chat_confirmed_user_review_decision(
            github, repository=owner_identity().repository, issue_number=checked["issue_number"],
            pr_number=checked["pr_number"], repository_owner_user_id=owner_identity().owner_id,
            session=session, readiness_sha256=details["readiness_sha256"],
            adc_sha256=details["adc_sha256"], pr_head_sha40=details["pr_head_sha40"],
            feedback_sha256=details["feedback_sha256"], plan_sha256=checked["plan_sha256"],
            approval_scope_sha256=checked["approval_scope_sha256"],
        )
        return {
            "status": "AUTHORIZED", "operation": "USER_REVIEW",
            "plan_sha256": checked["plan_sha256"], "subject_sha256": checked["subject_sha256"],
            "approval_scope_sha256": checked["approval_scope_sha256"],
            "owner_decision_comment_id": approval.comment_id,
            "evidence_type": approval.evidence_type,
            "evidence_channel": approval.evidence_channel, "chat_signature": False,
        }

    history = _read_history(github, checked["issue_number"], reject_foreign_markers=True)
    same_subject = [(comment_id, decision) for comment_id, decision in history
                    if decision.operation == checked["operation"]
                    and decision.subject_sha256 == checked["subject_sha256"]
                    and decision.pr_number == checked["pr_number"]
                    and decision.pr_head_sha40 == checked["pr_head_sha40"]]
    if same_subject:
        raise OwnerAuthorizationError("operation subject already has an owner decision; no replay or second V3 record")
    predecessor = history[-1][0] if history else None
    body = _decision_body_v3(checked, predecessor, grant)
    try:
        github.create_issue_comment(checked["issue_number"], body)
    except GitHubError as exc:
        # Resolve an uncertain POST with reads only; never retry it.
        try:
            verified = read_verified_owner_decision(
                github, issue_number=checked["issue_number"], owner_id=owner_identity().owner_id,
                operation=checked["operation"], subject_sha256=checked["subject_sha256"],
                expected_pr_number=checked["pr_number"], expected_pr_head_sha40=checked["pr_head_sha40"],
                expected_plan_sha256=checked["plan_sha256"], repository_id=owner_identity().repository_id,
                expected_approval_scope_sha256=checked["approval_scope_sha256"],
                expected_schema=SCHEMA_V3,
            )
        except OwnerDecisionError as verify_error:
            raise OwnerAuthorizationError("V3 decision POST is ambiguous; no retry was attempted") from verify_error
        if verified.decision.evidence_channel != "chat_confirmed_gh_v1":
            raise OwnerAuthorizationError("readback selected an incompatible approval channel") from exc
    else:
        verified = read_verified_owner_decision(
            github, issue_number=checked["issue_number"], owner_id=owner_identity().owner_id,
            operation=checked["operation"], subject_sha256=checked["subject_sha256"],
            expected_pr_number=checked["pr_number"], expected_pr_head_sha40=checked["pr_head_sha40"],
            expected_plan_sha256=checked["plan_sha256"], repository_id=owner_identity().repository_id,
            expected_approval_scope_sha256=checked["approval_scope_sha256"],
            expected_schema=SCHEMA_V3,
        )
    if verified.decision.evidence_channel != "chat_confirmed_gh_v1":
        raise OwnerAuthorizationError("V3 decision readback has an incompatible evidence channel")
    result: dict[str, Any] = {
        "status": "AUTHORIZED", "operation": checked["operation"],
        "plan_sha256": checked["plan_sha256"], "subject_sha256": checked["subject_sha256"],
        "approval_scope_sha256": checked["approval_scope_sha256"],
        "owner_decision_comment_id": verified.comment_id,
        "evidence_type": SCHEMA_V3, "evidence_channel": "chat_confirmed_gh_v1",
        "chat_signature": False,
    }
    if checked["operation"] == "RULESET_PLAN_APPLY":
        result["ruleset_approval_comment_id"] = _verify_ruleset_plan_approval(
            github, checked, write_missing=True,
        )
    return result


@verified_exception_owner
def authorize_operator_reported_plan(
    github: Any, root: Path, plan: dict[str, Any], *,
    approval_check: Callable[[dict[str, Any]], Any],
    source_validator: Callable[[], Any] | None = None,
    subject_bytes: bytes | None = None,
) -> dict[str, Any]:
    """Append standard-host V4/V5 evidence for one exact ordinary-Issue plan.

    ``approval_check`` receives the validated plan and raises unless the local
    records show the owner's approval directly after its presentation. It runs
    before the first GitHub access. This function deliberately takes no
    transcript, consent flag, role, or conversation claim.
    """
    checked = _validate_plan(plan)
    operation = checked["operation"]
    issue_number = checked["target_issue_number"]
    if (operation not in {"ADC_APPROVE", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR",
                          "USER_REVIEW", "USER_REVIEW_REWORK",
                          "USER_REVIEW_REWORK_RECOVERY", "PR_MERGE", "OWNER_RECOVERY",
                          "OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE", "ISSUE_CLOSE"}
            or (issue_number is None or _legacy_issue(issue_number)) or checked["issue_number"] != issue_number):
        raise OwnerAuthorizationError("CLI V4 authorization is limited to ordinary Issue operations")
    approval_check(checked)
    try:
        if not worktree_clean(Path(root)) or head_sha40(Path(root)) != checked["source_head_sha40"]:
            raise OwnerAuthorizationError("authorization source HEAD changed or worktree is dirty")
    except GitError as exc:
        raise OwnerAuthorizationError(str(exc)) from exc
    identity = github.authenticated_user()
    if identity.get("type") != "User" or identity.get("id") != owner_identity().owner_id:
        raise OwnerAuthorizationError("authenticated GitHub actor is not the configured owner")

    context: Any = None

    def validate_user_review_context(candidate: Any) -> None:
        if not isinstance(candidate, dict):
            raise OwnerAuthorizationError("USER_REVIEW requires a live validated session and feedback context")
        details = checked["details"]
        session = candidate.get("session")
        if (getattr(session, "sha256", None) != details.get("review_session_sha256")
                or getattr(getattr(session, "subject", None), "readiness_sha256", None)
                   != details.get("readiness_sha256")
                or checked["pr_head_sha40"] != details.get("pr_head_sha40")
                or checked["subject_sha256"] != candidate.get("subject_sha256")
                or candidate.get("details") != details
                or candidate.get("pr_number") != checked["pr_number"]
                or candidate.get("pr_head_sha40") != checked["pr_head_sha40"]):
            raise OwnerAuthorizationError("validated User Review context differs from the approved plan")

    def validate_user_review_rework_context(candidate: Any) -> None:
        if not isinstance(candidate, dict):
            raise OwnerAuthorizationError("USER_REVIEW_REWORK requires a live exact session and feedback context")
        details = checked["details"]
        session = candidate.get("session")
        if (candidate.get("details") != details
                or getattr(session, "sha256", None) != details.get("review_session_sha256")
                or getattr(getattr(session, "subject", None), "readiness_sha256", None)
                   != details.get("readiness_sha256")
                or candidate.get("subject_sha256") != checked["subject_sha256"]
                or candidate.get("pr_number") != checked["pr_number"]
                or candidate.get("pr_head_sha40") != checked["pr_head_sha40"]
                or candidate.get("source_head_sha40") != checked["source_head_sha40"]):
            raise OwnerAuthorizationError("validated USER_REVIEW_REWORK context differs from the approved plan")

    def validate_user_review_rework_recovery_context(candidate: Any) -> None:
        if not isinstance(candidate, dict):
            raise OwnerAuthorizationError("USER_REVIEW_REWORK_RECOVERY requires a live exact recovery context")
        if (candidate.get("details") != checked["details"]
                or candidate.get("subject_sha256") != checked["subject_sha256"]
                or candidate.get("pr_number") != checked["pr_number"]
                or candidate.get("pr_head_sha40") != checked["pr_head_sha40"]
                or candidate.get("source_head_sha40") != checked["source_head_sha40"]
                or candidate.get("original_v5") is None
                or candidate.get("original_plan", {}).get("plan_sha256")
                   != checked["details"].get("original_plan_sha256")):
            raise OwnerAuthorizationError("validated recovery context differs from the approved plan")

    with verification_read_pass(github, check=f"owner_authorization.{operation}.plan",
                                issue_number=issue_number):
        if operation in {"ADC_APPROVE", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR"}:
            if operation == "ADC_POINTER_REPAIR" and source_validator is None:
                raise OwnerAuthorizationError("ADC_POINTER_REPAIR requires a live exact-scope source validator")
            _validate_ordinary_adc_authorization_subject(github, checked, subject_bytes)
        if source_validator is not None:
            context = source_validator()
        if operation in {"USER_REVIEW", "USER_REVIEW_REWORK", "USER_REVIEW_REWORK_RECOVERY"}:
            if source_validator is None:
                raise OwnerAuthorizationError(f"{operation} requires a live source validator before authorization")
            if operation == "USER_REVIEW":
                validate_user_review_context(context)
            elif operation == "USER_REVIEW_REWORK":
                validate_user_review_rework_context(context)
            else:
                validate_user_review_rework_recovery_context(context)
        if operation in {"OWNER_RECOVERY", "OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE", "ISSUE_CLOSE"} and (
                source_validator is None or context != checked["details"]):
            raise OwnerAuthorizationError(f"{operation} requires a live exact-scope source validator")

        refreshed = create_authorization_plan(
            github, root, operation=operation, subject_sha256=checked["subject_sha256"],
            issue_number=issue_number, target_issue_number=issue_number,
            pr_number=checked["pr_number"], pr_head_sha40=checked["pr_head_sha40"],
            details=checked["details"],
        )
        if refreshed != checked:
            raise OwnerAuthorizationError("live repository, Issue, PR, source, or plan changed after approval")
    # Revalidate the operation-specific inputs and authenticated actor at the
    # last possible point before the first GitHub mutation.
    # Values kept from the first pass are read again and compared before this pass ends.
    with verification_read_pass(github, check=f"owner_authorization.{operation}.last",
                                issue_number=issue_number):
        if operation in {"ADC_APPROVE", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR"}:
            _validate_ordinary_adc_authorization_subject(github, checked, subject_bytes)
        if source_validator is not None:
            context = source_validator()
        if operation == "USER_REVIEW":
            validate_user_review_context(context)
        elif operation == "USER_REVIEW_REWORK":
            validate_user_review_rework_context(context)
        elif operation == "USER_REVIEW_REWORK_RECOVERY":
            validate_user_review_rework_recovery_context(context)
        elif operation in {"OWNER_RECOVERY", "OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE", "ISSUE_CLOSE"} \
                and context != checked["details"]:
            raise OwnerAuthorizationError("live owner-operation scope changed before authorization")
        identity = github.authenticated_user()
        if identity.get("type") != "User" or identity.get("id") != owner_identity().owner_id:
            raise OwnerAuthorizationError("authenticated GitHub actor changed before authorization")

    if operation == "USER_REVIEW":
        if not isinstance(context, dict):
            raise OwnerAuthorizationError("live User Review context is unavailable")
        details = checked["details"]
        from .user_review_relay import publish_operator_reported_user_review_decision
        approval = publish_operator_reported_user_review_decision(
            github, repository=owner_identity().repository, issue_number=issue_number,
            pr_number=checked["pr_number"], repository_owner_user_id=owner_identity().owner_id,
            session=context["session"], readiness_sha256=details["readiness_sha256"],
            adc_sha256=details["adc_sha256"], pr_head_sha40=details["pr_head_sha40"],
            feedback_sha256=details["feedback_sha256"], plan_sha256=checked["plan_sha256"],
            approval_scope_sha256=checked["approval_scope_sha256"],
            prior_review_comment_id=context.get("prior_review_comment_id"),
        )
        return {
            "status": "AUTHORIZED", "operation": operation,
            "plan_sha256": checked["plan_sha256"], "subject_sha256": checked["subject_sha256"],
            "approval_scope_sha256": checked["approval_scope_sha256"],
            "owner_decision_comment_id": approval.comment_id,
            "evidence_type": approval.evidence_type,
            "evidence_channel": approval.evidence_channel, "chat_signature": False,
        }

    if operation == "USER_REVIEW_REWORK":
        if not isinstance(context, dict):
            raise OwnerAuthorizationError("live USER_REVIEW_REWORK context is unavailable")
        details = checked["details"]
        from .user_review_relay import publish_operator_reported_user_review_rework_decision
        decision = publish_operator_reported_user_review_rework_decision(
            github, repository=owner_identity().repository, owner_id=owner_identity().owner_id,
            verifier_id=identity["id"], session=context["session"],
            readiness=context["readiness"], plan=checked,
        )
        return {
            "status": "AUTHORIZED", "operation": operation,
            "plan_sha256": checked["plan_sha256"], "subject_sha256": checked["subject_sha256"],
            "approval_scope_sha256": checked["approval_scope_sha256"],
            "owner_decision_comment_id": decision.comment_id,
            "evidence_type": decision.evidence_type,
            "evidence_channel": decision.evidence_channel,
            "decision": "CHANGES_REQUESTED", "chat_signature": False,
        }

    if operation == "USER_REVIEW_REWORK_RECOVERY":
        if not isinstance(context, dict):
            raise OwnerAuthorizationError("live recovery context is unavailable")
        from .user_review_relay import publish_operator_reported_user_review_rework_recovery
        decision = publish_operator_reported_user_review_rework_recovery(
            github, plan=checked, original_plan=context["original_plan"],
            session=context["session"], readiness=context["readiness"],
            verifier_id=identity["id"], original_v5=context["original_v5"],
        )
        return {
            "status": "RECOVERY_AUTHORIZED", "operation": operation,
            "plan_sha256": checked["plan_sha256"], "subject_sha256": checked["subject_sha256"],
            "approval_scope_sha256": checked["approval_scope_sha256"],
            "owner_decision_comment_id": decision.comment_id,
            "evidence_type": "PASES_USER_REVIEW_REWORK_RECOVERY_V1",
            "evidence_channel": "operator_reported_cli_v1",
            "decision": "RECOVERY_AUTHORIZED", "chat_signature": False,
        }

    history = _read_history(github, issue_number, reject_foreign_markers=True)
    same_subject = [(comment_id, record) for comment_id, record in history
                    if record.operation == operation
                    and record.subject_sha256 == checked["subject_sha256"]
                    and record.pr_number == checked["pr_number"]
                    and record.pr_head_sha40 == checked["pr_head_sha40"]]
    if len(same_subject) > 1:
        raise OwnerAuthorizationError("operation subject already has duplicate owner decisions")
    if same_subject:
        comment_id, record = same_subject[0]
        if (record.schema != SCHEMA_V4 or record.plan_sha256 != checked["plan_sha256"]
                or record.approval_scope_sha256 != checked["approval_scope_sha256"]
                or record.evidence_channel != "operator_reported_cli_v1"):
            raise OwnerAuthorizationError("operation subject is already authorized under another record")
    else:
        predecessor = history[-1][0] if history else None
        body = _decision_body_v4(checked, predecessor)
        try:
            github.create_issue_comment(issue_number, body)
        except GitHubError as exc:
            # A lost POST response is reconciled by exact reads only.
            try:
                verified = _read_back_decision(
                    github, issue_number=issue_number, owner_id=owner_identity().owner_id,
                    operation=operation, subject_sha256=checked["subject_sha256"],
                    expected_pr_number=checked["pr_number"],
                    expected_pr_head_sha40=checked["pr_head_sha40"],
                    expected_plan_sha256=checked["plan_sha256"], repository_id=owner_identity().repository_id,
                    expected_approval_scope_sha256=checked["approval_scope_sha256"],
                    expected_schema=SCHEMA_V4,
                )
            except (OwnerDecisionError, VerificationReadError) as verify_error:
                raise OwnerAuthorizationError("V4 decision POST is ambiguous; no retry was attempted") from verify_error
            record, comment_id = verified.decision, verified.comment_id
            if record.evidence_channel != "operator_reported_cli_v1":
                raise OwnerAuthorizationError("V4 readback has an incompatible evidence channel") from exc
        else:
            verified = _read_back_decision(
                github, issue_number=issue_number, owner_id=owner_identity().owner_id,
                operation=operation, subject_sha256=checked["subject_sha256"],
                expected_pr_number=checked["pr_number"], expected_pr_head_sha40=checked["pr_head_sha40"],
                expected_plan_sha256=checked["plan_sha256"], repository_id=owner_identity().repository_id,
                expected_approval_scope_sha256=checked["approval_scope_sha256"],
                expected_schema=SCHEMA_V4,
            )
            record, comment_id = verified.decision, verified.comment_id
    return {
        "status": "AUTHORIZED", "operation": operation,
        "plan_sha256": checked["plan_sha256"], "subject_sha256": checked["subject_sha256"],
        "approval_scope_sha256": checked["approval_scope_sha256"],
        "owner_decision_comment_id": comment_id, "evidence_type": SCHEMA_V4,
        "evidence_channel": "operator_reported_cli_v1", "chat_signature": False,
    }


@verified_exception_owner
def resume_authorization(
    github: Any, plan_path: Path, *, merge_attempt_intent: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Read-only reconciliation for a decision or an already-claimed merge."""
    plan = read_authorization_plan(plan_path)
    if plan.get("repository") is not None and plan["repository"] != github.repo:
        raise OwnerAuthorizationError("owner plan repository differs from the live repository")
    if plan["operation"] == "USER_REVIEW_REWORK_RECOVERY":
        raise OwnerAuthorizationError("recovery requires the dedicated V1 direct/list/direct reader")
    if merge_attempt_intent is not None:
        if not isinstance(merge_attempt_intent, dict):
            return {"status": "NOT_FOUND_OR_BLOCKED", "plan_sha256": plan["plan_sha256"],
                    "reasons": ["merge attempt intent is not an object"]}
        expected_intent = {
            "schema": "PASES_PR_MERGE_ATTEMPT_V1",
            "plan_sha256": plan["plan_sha256"],
            "owner_decision_comment_id": merge_attempt_intent.get("owner_decision_comment_id"),
            "target_issue_number": plan["target_issue_number"],
            "pr_number": plan["pr_number"],
            "head_sha40": plan["pr_head_sha40"],
            "merge_method": "merge",
            "source_head_sha40": plan["source_head_sha40"],
        }
        if (plan["operation"] != "PR_MERGE"
                or not _positive(expected_intent["owner_decision_comment_id"])
                or merge_attempt_intent != expected_intent):
            return {"status": "NOT_FOUND_OR_BLOCKED", "plan_sha256": plan["plan_sha256"],
                    "reasons": ["merge attempt intent does not match the exact ordinary PR_MERGE plan"]}
    expected_schema = None
    allow_closed_recovery = False
    allow_closed_issue_close_recovery = False
    if merge_attempt_intent is not None:
        try:
            current_issue = github.issue(plan["issue_number"])
        except GitHubError as exc:
            return {"status": "NOT_FOUND_OR_BLOCKED", "plan_sha256": plan["plan_sha256"],
                    "reasons": [f"merge recovery Issue readback is unavailable: {exc}"]}
        closed_ordinary = ((not _legacy_issue(plan["target_issue_number"]))
                           and isinstance(current_issue, dict)
                           and current_issue.get("state") == "closed")
        if closed_ordinary:
            expected_schema = SCHEMA_V4
            allow_closed_recovery = True
    if plan["operation"] == "ISSUE_CLOSE":
        try:
            current_issue = github.issue(plan["issue_number"])
        except GitHubError as exc:
            return {"status": "NOT_FOUND_OR_BLOCKED", "plan_sha256": plan["plan_sha256"],
                    "reasons": [f"Issue close recovery readback is unavailable: {exc}"]}
        if isinstance(current_issue, dict) and current_issue.get("state") == "closed":
            expected_schema = SCHEMA_V4
            allow_closed_issue_close_recovery = True
    try:
        verified = read_verified_owner_decision(
            github, issue_number=plan["issue_number"], owner_id=owner_identity().owner_id,
            operation=plan["operation"], subject_sha256=plan["subject_sha256"],
            expected_pr_number=plan["pr_number"], expected_pr_head_sha40=plan["pr_head_sha40"],
            expected_plan_sha256=plan["plan_sha256"], repository_id=owner_identity().repository_id,
            expected_schema=expected_schema,
            allow_closed_pr_merge_recovery=allow_closed_recovery,
            allow_closed_issue_close_recovery=allow_closed_issue_close_recovery,
        )
    except OwnerDecisionError as exc:
        return {"status": "NOT_FOUND_OR_BLOCKED", "plan_sha256": plan["plan_sha256"], "reasons": [str(exc)]}
    decision = verified.decision
    if (merge_attempt_intent is not None
            and merge_attempt_intent["owner_decision_comment_id"] != verified.comment_id):
        return {"status": "NOT_FOUND_OR_BLOCKED", "plan_sha256": plan["plan_sha256"],
                "reasons": ["merge attempt intent references a different owner decision carrier"]}
    if (decision.schema in {SCHEMA_V3, SCHEMA_V4}
            and decision.approval_scope_sha256 != plan["approval_scope_sha256"]):
        return {"status": "NOT_FOUND_OR_BLOCKED", "plan_sha256": plan["plan_sha256"],
                "reasons": ["owner approval scope differs from the current canonical plan"]}
    result: dict[str, Any] = {
        "status": "AUTHORIZED", "operation": plan["operation"], "plan_sha256": plan["plan_sha256"],
        "subject_sha256": plan["subject_sha256"], "owner_decision_comment_id": verified.comment_id,
        "evidence_type": decision.schema, "evidence_channel": decision.evidence_channel,
        "chat_signature": False,
    }
    if decision.schema in {SCHEMA_V3, SCHEMA_V4}:
        result["approval_scope_sha256"] = decision.approval_scope_sha256
    if plan["operation"] == "RULESET_PLAN_APPLY":
        result["ruleset_approval_comment_id"] = _verify_ruleset_plan_approval(
            github, plan, write_missing=False,
        )
    return result
