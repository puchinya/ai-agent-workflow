"""Verify append-only owner decisions from all supported authorization routes.

V1 remains delegated relay evidence and V2 remains owner-local TTY evidence.
V3 records the existing Issue #63 chat-confirmed route. V4 records the
operator-reported standard-host route for ordinary Issues. Neither version is
a chat-host signature or an independent approval relay.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from inspect import signature

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from .github import GitHubError
from .verification_reads import VerificationReadError, verification_read_pass, verified_reads

SCHEMA = "PASES_OWNER_DECISION_V1"
SCHEMA_V2 = "PASES_OWNER_DECISION_V2"
SCHEMA_V3 = "PASES_OWNER_DECISION_V3"
SCHEMA_V4 = "PASES_OWNER_DECISION_V4"
SCHEMAS = frozenset({SCHEMA, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4})
OPERATIONS = frozenset({"ADC_SUPERSEDE", "RULESET_PLAN_APPLY", "PR_MERGE", "EXECUTION_ADOPTION"})
EXCEPTION_OPERATIONS = frozenset({"OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE"})
PR_BOUND_OPERATIONS = frozenset({
    "PR_MERGE", "EXECUTION_ADOPTION", "OWNER_RECOVERY", *EXCEPTION_OPERATIONS,
    "ISSUE_CLOSE",
})
OPERATIONS_V4 = OPERATIONS | {
    "ADC_APPROVE", "OWNER_RECOVERY", *EXCEPTION_OPERATIONS,
    "ISSUE_CLOSE", "ADC_POINTER_REPAIR",
}
FIELDS = frozenset({
    "schema", "repository", "issue_number", "operation", "subject_sha256",
    "pr_number", "pr_head_sha40", "owner_id", "evidence_channel",
    "predecessor_comment_id",
})
FIELDS_V2 = FIELDS | {"plan_sha256", "operation_plan_sha256"}
FIELDS_V3 = FIELDS | {
    "plan_sha256", "operation_plan_sha256", "approval_scope_sha256",
}
FIELDS_V4 = FIELDS_V3
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
SHA40 = re.compile(r"[0-9a-f]{40}\Z")
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
START = "<!-- PASES_OWNER_DECISION_V1\n"
START_V2 = "<!-- PASES_OWNER_DECISION_V2\n"
START_V3 = "<!-- PASES_OWNER_DECISION_V3\n"
START_V4 = "<!-- PASES_OWNER_DECISION_V4\n"
END = "\n-->"
OWNER_ID = 3744776
REPOSITORY_ID = 1401910271
OWNER_DECISION_MARKER_PREFIX = "<!-- PASES_OWNER_DECISION_"


class OwnerDecisionError(ValueError):
    """Invalid, ambiguous or unauthenticated delegated owner evidence."""


@dataclass(frozen=True)
class OwnerRepositoryIdentity:
    repository: str
    repository_id: int
    owner_id: int


_PRODUCTION_IDENTITY = OwnerRepositoryIdentity("puchinya/ai-agent-workflow", REPOSITORY_ID, OWNER_ID)
_OWNER_IDENTITY: ContextVar[OwnerRepositoryIdentity | None] = ContextVar("pases_owner_identity", default=None)


def owner_identity() -> OwnerRepositoryIdentity:
    return _OWNER_IDENTITY.get() or _PRODUCTION_IDENTITY


def is_production_owner_repository() -> bool:
    return owner_identity().repository.casefold() == _PRODUCTION_IDENTITY.repository.casefold()


def _exception_identity_operation(operation: Any, details: Any) -> bool:
    return (operation in {"OWNER_RECOVERY", "OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE"}
            or operation == "PR_MERGE" and isinstance(details, dict)
            and details.get("schema") in {"PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1",
                                          "PASES_CONSUMER_ACTIVATION_SKIP_MERGE_SCOPE_V1"}
            or operation == "ISSUE_CLOSE" and isinstance(details, dict)
            and details.get("schema") == "PASES_OWNER_EXCEPTION_CLOSE_SCOPE_V1")


def _consumer_identity_operation(operation: Any, details: Any) -> bool:
    """Operations whose consumer identity must be verified against its live gate."""
    return (_exception_identity_operation(operation, details)
            or operation in {"ADC_APPROVE", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR", "USER_REVIEW"}
            or operation == "PR_MERGE" and isinstance(details, dict)
            and isinstance(details.get("final_delivery_sha256"), str))


@contextmanager
def _owner_identity_scope(identity: OwnerRepositoryIdentity):
    existing = _OWNER_IDENTITY.get()
    if existing is not None and existing != identity:
        raise OwnerDecisionError("owner repository identity changed within the operation")
    token = _OWNER_IDENTITY.set(identity)
    try:
        yield
    finally:
        _OWNER_IDENTITY.reset(token)


def _identity_from_plan(plan: Any) -> OwnerRepositoryIdentity:
    if (not isinstance(plan, dict) or not _consumer_identity_operation(plan.get("operation"), plan.get("details"))
            or not isinstance(plan.get("repository"), str) or REPOSITORY.fullmatch(plan["repository"]) is None
            or not _positive(plan.get("repository_id")) or not _positive(plan.get("owner_id"))):
        raise OwnerDecisionError("exception plan repository identity is malformed")
    return OwnerRepositoryIdentity(plan["repository"], plan["repository_id"], plan["owner_id"])


def validate_with_plan_owner(function):
    """Use plan identity for structural validation only. Writers verify it against GitHub."""
    @wraps(function)
    def wrapped(plan, *args, **kwargs):
        if (isinstance(plan, dict) and _consumer_identity_operation(plan.get("operation"), plan.get("details"))
                and plan.get("repository") != _PRODUCTION_IDENTITY.repository):
            with _owner_identity_scope(_identity_from_plan(plan)):
                return function(plan, *args, **kwargs)
        return function(plan, *args, **kwargs)
    return wrapped


def verified_exception_owner(function):
    """Bind consumer exceptions to live repository ownership and a verified Gate Selection."""
    parameters = signature(function)

    @wraps(function)
    def wrapped(*args, **kwargs):
        bound = parameters.bind_partial(*args, **kwargs).arguments
        github = bound.get("github")
        if github is None:
            return function(*args, **kwargs)
        plan = bound.get("plan")
        if github.repo.casefold() == _PRODUCTION_IDENTITY.repository.casefold():
            if isinstance(plan, dict) and plan.get("repository", "").casefold() != github.repo.casefold():
                raise OwnerDecisionError("owner plan repository differs from the live repository")
            return function(*args, **kwargs)
        if plan is None and "plan_path" in bound:
            path = Path(bound["plan_path"])
            if path.is_symlink() or not path.is_file():
                raise OwnerDecisionError("owner authorization plan must be a regular file")
            try:
                plan = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_pairs)
            except (OSError, ValueError) as exc:
                raise OwnerDecisionError("owner authorization plan is invalid") from exc
        if plan is not None:
            if not _consumer_identity_operation(plan.get("operation"), plan.get("details")):
                raise OwnerDecisionError("consumer owner authorization is limited to supported operations")
            issue_number = plan.get("target_issue_number")
        else:
            operation = bound.get("operation")
            named = function.__name__
            if operation is not None and not _consumer_identity_operation(operation, bound.get("details")):
                if named == "create_authorization_plan":
                    # Other operations retain their existing pinned identity checks.
                    return function(*args, **kwargs)
                raise OwnerDecisionError("consumer owner authorization is limited to supported operations")
            if operation is None and named not in {"exception_merge_details", "exception_close_details",
                                                   "apply_recovery", "plan_recovery", "build_recovery_details",
                                                   "_read_history", "ordinary_merge_details",
                                                   "deferred_merge_details"}:
                raise OwnerDecisionError("consumer owner authorization has no supported operation")
            issue_number = bound.get("issue_number")
        if not _positive(issue_number):
            raise OwnerDecisionError("consumer owner authorization requires an exact Issue")
        existing = _OWNER_IDENTITY.get()
        if existing is not None:
            if existing.repository.casefold() != github.repo.casefold():
                raise OwnerDecisionError("consumer owner repository changed")
            if plan is not None and _identity_from_plan(plan) != existing:
                raise OwnerDecisionError("consumer owner plan identity differs from the verified repository")
            return function(*args, **kwargs)
        with verification_read_pass(github, check="owner_consent.identity", issue_number=issue_number):
            metadata = github.repository_metadata()
            owner = metadata.get("owner") if isinstance(metadata, dict) else None
            if (not isinstance(metadata, dict) or not isinstance(owner, dict)
                    or not isinstance(metadata.get("full_name"), str)
                    or metadata["full_name"].casefold() != github.repo.casefold()
                    or owner.get("type") != "User" or not _positive(metadata.get("id"))
                    or not _positive(owner.get("id"))):
                raise OwnerDecisionError("consumer repository or owner identity is invalid")
            identity = OwnerRepositoryIdentity(github.repo, metadata["id"], owner["id"])
            if plan is not None and _identity_from_plan(plan) != identity:
                raise OwnerDecisionError("consumer owner plan identity differs from the verified repository")
            details = plan.get("details") if isinstance(plan, dict) else bound.get("details")
            if isinstance(details, dict) and details.get("schema") == "PASES_CONSUMER_ACTIVATION_SKIP_MERGE_SCOPE_V1":
                from .consumer_activation import skipped_setup_merge_details
                pr_number = plan.get("pr_number") if isinstance(plan, dict) else bound.get("pr_number")
                head = plan.get("pr_head_sha40") if isinstance(plan, dict) else bound.get("pr_head_sha40")
                pr = github.pull_request(pr_number)
                merged = pr.get("merged") is True
                current = skipped_setup_merge_details(
                    github, issue_number=issue_number, pr_number=pr_number, pr_head_sha40=head,
                    merged=merged, frozen_base_sha40=details.get("pr_base_sha40") if merged else None,
                    solo_owner_review=details.get("review_authority") == "EXACT_OWNER_PR_MERGE_V1",
                )
                if current != details:
                    raise OwnerDecisionError("Activation Setup merge scope differs from the live PR")
            else:
                from .phase_evidence import _check_activation
                _check_activation(github, issue_number)
        with _owner_identity_scope(identity):
            return function(*args, **kwargs)
    return wrapped


@dataclass(frozen=True)
class VerifiedOwnerDecision:
    """One exact, immutable GitHub carrier verified against its Issue history."""

    comment_id: int
    decision: "OwnerDecision"
    body_sha256: str
    created_at: str


def _positive(value: Any) -> bool:
    return type(value) is int and value > 0


def _pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in items:
        if key in result:
            raise OwnerDecisionError("duplicate owner-decision field")
        result[key] = value
    return result


@dataclass(frozen=True)
class OwnerDecision:
    repository: str
    issue_number: int
    operation: str
    subject_sha256: str
    owner_id: int
    pr_number: int | None
    pr_head_sha40: str | None
    predecessor_comment_id: int | None
    evidence_channel: str = "delegated_github_relay"
    schema: str = SCHEMA
    plan_sha256: str | None = None
    operation_plan_sha256: str | None = None
    approval_scope_sha256: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema, "repository": self.repository, "issue_number": self.issue_number,
            "operation": self.operation, "subject_sha256": self.subject_sha256,
            "owner_id": self.owner_id, "pr_number": self.pr_number,
            "pr_head_sha40": self.pr_head_sha40,
            "predecessor_comment_id": self.predecessor_comment_id,
            "evidence_channel": self.evidence_channel,
            **({"plan_sha256": self.plan_sha256,
                "operation_plan_sha256": self.operation_plan_sha256}
               if self.schema in {SCHEMA_V2, SCHEMA_V3, SCHEMA_V4} else {}),
            **({"approval_scope_sha256": self.approval_scope_sha256}
               if self.schema in {SCHEMA_V3, SCHEMA_V4} else {}),
        }


def parse_owner_decision(body: str) -> OwnerDecision:
    if not isinstance(body, str) or not body.endswith(END):
        raise OwnerDecisionError("owner decision marker is missing")
    if body.startswith(START):
        schema, start, expected_fields, channel = SCHEMA, START, FIELDS, "delegated_github_relay"
    elif body.startswith(START_V2):
        schema, start, expected_fields, channel = SCHEMA_V2, START_V2, FIELDS_V2, "owner_local_tty_v1"
    elif body.startswith(START_V3):
        schema, start, expected_fields, channel = SCHEMA_V3, START_V3, FIELDS_V3, "chat_confirmed_gh_v1"
    elif body.startswith(START_V4):
        schema, start, expected_fields, channel = SCHEMA_V4, START_V4, FIELDS_V4, None
    else:
        raise OwnerDecisionError("owner decision marker is missing")
    raw = body[len(start):-len(END)]
    try:
        data = json.loads(raw, object_pairs_hook=_pairs)
    except (ValueError, TypeError) as exc:
        raise OwnerDecisionError("invalid owner decision JSON") from exc
    if not isinstance(data, dict) or set(data) != expected_fields:
        raise OwnerDecisionError("unexpected owner decision fields")
    valid_channel = (data.get("evidence_channel") == "operator_reported_cli_v1"
                     or (data.get("evidence_channel") == "operator_reported_chat_v1"
                         and data.get("operation") in {"OWNER_RECOVERY", *EXCEPTION_OPERATIONS})) if schema == SCHEMA_V4 else (
                             data.get("evidence_channel") == channel)
    if (json.dumps(data, sort_keys=True, ensure_ascii=True, separators=(",", ":")) != raw
            or data["schema"] != schema
            or data["operation"] not in (OPERATIONS_V4 if schema == SCHEMA_V4 else OPERATIONS)
            or not valid_channel):
        raise OwnerDecisionError("noncanonical or unsupported owner decision")
    channel = data["evidence_channel"]
    if (not isinstance(data["repository"], str) or REPOSITORY.fullmatch(data["repository"]) is None
            or not _positive(data["issue_number"]) or not _positive(data["owner_id"])
            or not isinstance(data["subject_sha256"], str)
            or SHA256.fullmatch(data["subject_sha256"]) is None):
        raise OwnerDecisionError("owner decision subject is invalid")
    if schema in {SCHEMA_V2, SCHEMA_V3, SCHEMA_V4} and (not isinstance(data["plan_sha256"], str)
                                            or SHA256.fullmatch(data["plan_sha256"]) is None):
        raise OwnerDecisionError("owner-local decision plan digest is invalid")
    operation_plan_sha256 = data.get("operation_plan_sha256")
    if schema in {SCHEMA_V2, SCHEMA_V3, SCHEMA_V4} and operation_plan_sha256 is not None and (
            not isinstance(operation_plan_sha256, str)
            or SHA256.fullmatch(operation_plan_sha256) is None):
        raise OwnerDecisionError("operation plan digest is invalid")
    if (schema in {SCHEMA_V2, SCHEMA_V3, SCHEMA_V4} and data["operation"] in {"RULESET_PLAN_APPLY", "EXECUTION_ADOPTION"}
            and operation_plan_sha256 != data["subject_sha256"]):
        raise OwnerDecisionError("operation plan digest differs from its decision subject")
    approval_scope_sha256 = data.get("approval_scope_sha256")
    if schema in {SCHEMA_V3, SCHEMA_V4} and (not isinstance(approval_scope_sha256, str)
                                or SHA256.fullmatch(approval_scope_sha256) is None):
        raise OwnerDecisionError("owner approval scope digest is invalid")
    if schema == SCHEMA_V4:
        if (data["repository"].casefold() == _PRODUCTION_IDENTITY.repository.casefold()
                and data["issue_number"] in {57, 63}):
            raise OwnerDecisionError("ordinary Issue V4 cannot reinterpret #57 or #63 history")
        if data["operation"] in {"ADC_APPROVE", "ADC_SUPERSEDE"} and operation_plan_sha256 != data["subject_sha256"]:
            raise OwnerDecisionError("ADC operation-plan digest differs from its exact ADC subject")
        if data["operation"] in {"RULESET_PLAN_APPLY", "EXECUTION_ADOPTION"}:
            raise OwnerDecisionError("ordinary Issue V4 cannot authorize Activation or adoption operations")
    if data["operation"] == "EXECUTION_ADOPTION" and schema != SCHEMA_V3:
        raise OwnerDecisionError("execution adoption requires the exact chat-confirmed V3 decision")
    predecessor = data["predecessor_comment_id"]
    if predecessor is not None and not _positive(predecessor):
        raise OwnerDecisionError("owner decision predecessor is invalid")
    pr, head = data["pr_number"], data["pr_head_sha40"]
    if (pr is None) != (head is None):
        raise OwnerDecisionError("PR subject must contain both number and HEAD")
    if pr is not None and (not _positive(pr) or not isinstance(head, str) or SHA40.fullmatch(head) is None):
        raise OwnerDecisionError("owner decision PR subject is invalid")
    if data["operation"] in {"ADC_APPROVE", "ADC_SUPERSEDE"} and pr is not None:
        raise OwnerDecisionError("ADC operations must not bind a PR")
    if data["operation"] == "RULESET_PLAN_APPLY" and pr is not None:
        raise OwnerDecisionError("Ruleset plan decisions must not bind a PR")
    if data["operation"] in PR_BOUND_OPERATIONS and pr is None and not (
            schema == SCHEMA_V4 and data["operation"] == "OWNER_EXCEPTION_CONTINUE"):
        raise OwnerDecisionError("PR-bound owner decision must bind an exact PR")
    if data["operation"] == "EXECUTION_ADOPTION" and pr != 64:
        raise OwnerDecisionError("execution adoption is bound only to PR #64")
    return OwnerDecision(
        data["repository"], data["issue_number"], data["operation"],
        data["subject_sha256"], data["owner_id"], pr, head, predecessor,
        channel, schema, data.get("plan_sha256"), operation_plan_sha256,
        approval_scope_sha256,
    )


def _has_owner_decision_marker(body: Any) -> bool:
    # Carrier markers are structural prefixes. Prose may discuss the schema
    # names without creating an owner-decision record.
    return isinstance(body, str) and body.startswith(OWNER_DECISION_MARKER_PREFIX)


def _comment_fingerprint(row: Any, repository: str, issue_number: int) -> tuple[Any, ...]:
    if not isinstance(row, dict):
        raise OwnerDecisionError("owner decision carrier is not an object")
    comment_id = row.get("id")
    user = row.get("user")
    if not _positive(comment_id) or not isinstance(user, dict):
        raise OwnerDecisionError("owner decision carrier identity is incomplete")
    if (type(user.get("id")) is not int or user.get("id") < 1
            or not isinstance(user.get("login"), str) or not user["login"]
            or user.get("type") != "User"):
        raise OwnerDecisionError("owner decision carrier has no stable human author")
    body, created, updated = row.get("body"), row.get("created_at"), row.get("updated_at")
    if not isinstance(body, str) or not isinstance(created, str) or created != updated:
        raise OwnerDecisionError("owner decision carrier was edited or lacks exact timestamps")
    if not created.endswith("Z"):
        raise OwnerDecisionError("owner decision carrier timestamp is not UTC")
    try:
        parsed = datetime.fromisoformat(created[:-1] + "+00:00")
    except ValueError as exc:
        raise OwnerDecisionError("owner decision carrier timestamp is malformed") from exc
    if parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise OwnerDecisionError("owner decision carrier timestamp is not UTC")
    expected = {
        "url": f"https://api.github.com/repos/{repository}/issues/comments/{comment_id}",
        "issue_url": f"https://api.github.com/repos/{repository}/issues/{issue_number}",
        "html_url": f"https://github.com/{repository}/issues/{issue_number}#issuecomment-{comment_id}",
    }
    if any(row.get(key) != value for key, value in expected.items()):
        raise OwnerDecisionError("owner decision carrier belongs to a different repository or Issue")
    return (comment_id, body, created, updated, user["id"], user["login"].casefold(),
            user["type"], row.get("url"), row.get("issue_url"), row.get("html_url"))


def _decision_reads(function: Any) -> Any:
    """Share the reads of one decision readback and report a change as a decision error."""
    shared = verified_reads(function)

    @wraps(function)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        try:
            return shared(*args, **kwargs)
        except VerificationReadError as exc:
            raise OwnerDecisionError(str(exc)) from exc
    return wrapped


@_decision_reads
def read_verified_owner_decision(
    github: Any, *, issue_number: int, owner_id: int, operation: str,
    subject_sha256: str, expected_pr_number: int | None = None,
    expected_pr_head_sha40: str | None = None, expected_plan_sha256: str | None = None,
    repository_id: int | None = None, expected_approval_scope_sha256: str | None = None,
    expected_schema: str | None = None, allow_closed_pr_merge_recovery: bool = False,
    allow_closed_issue_close_recovery: bool = False,
) -> VerifiedOwnerDecision:
    """Read one exact owner decision after full issue and direct/list/direct checks.

    This is a read-only verifier. Chat-origin handling belongs to the in-process
    host integration and is reported rather than cryptographically attested; a
    GitHub comment alone never creates consent. Closed ordinary Issues are
    readable only for a caller-proven exact merge attempt or ISSUE_CLOSE
    recovery whose PR reads back as merged by the configured owner at the HEAD.
    """
    repository = getattr(github, "repo", None)
    if (not isinstance(repository, str) or REPOSITORY.fullmatch(repository) is None
            or not _positive(issue_number) or not _positive(owner_id) or operation not in OPERATIONS_V4
            or not isinstance(subject_sha256, str) or SHA256.fullmatch(subject_sha256) is None):
        raise OwnerDecisionError("invalid requested owner decision scope")
    if ((expected_pr_number is None) != (expected_pr_head_sha40 is None)
            or (expected_pr_number is not None and (not _positive(expected_pr_number)
                or not isinstance(expected_pr_head_sha40, str)
                or SHA40.fullmatch(expected_pr_head_sha40) is None))):
        raise OwnerDecisionError("expected PR identity must contain both number and HEAD")
    if ((operation in PR_BOUND_OPERATIONS) != (expected_pr_number is not None)
            and not (operation == "OWNER_EXCEPTION_CONTINUE" and expected_pr_number is None
                     and expected_schema == SCHEMA_V4 and expected_plan_sha256 is not None
                     and expected_approval_scope_sha256 is not None)):
        raise OwnerDecisionError("PR-bound operations require an exact PR number and HEAD")
    if operation == "EXECUTION_ADOPTION" and (issue_number != 63 or expected_pr_number != 64):
        raise OwnerDecisionError("execution adoption is restricted to Issue #63 / PR #64")
    if repository_id is not None and not _positive(repository_id):
        raise OwnerDecisionError("configured repository ID is invalid")
    if expected_plan_sha256 is not None and (
            not isinstance(expected_plan_sha256, str) or SHA256.fullmatch(expected_plan_sha256) is None):
        raise OwnerDecisionError("expected owner decision plan digest is invalid")
    if expected_approval_scope_sha256 is not None and (
            not isinstance(expected_approval_scope_sha256, str)
            or SHA256.fullmatch(expected_approval_scope_sha256) is None):
        raise OwnerDecisionError("expected approval scope digest is invalid")
    if expected_schema is not None and expected_schema not in SCHEMAS:
        raise OwnerDecisionError("expected owner decision schema is unsupported")
    try:
        metadata = github.repository_metadata()
        owner = metadata.get("owner") if isinstance(metadata, dict) else None
        issue = github.issue(issue_number)
        expected_repo_url = f"https://api.github.com/repos/{repository}"
        full_name = metadata.get("full_name") if isinstance(metadata, dict) else None
        if (not isinstance(metadata, dict) or not isinstance(full_name, str)
                or full_name.casefold() != repository.casefold()
                or (repository_id is not None and metadata.get("id") != repository_id)
                or not isinstance(owner, dict) or owner.get("type") != "User" or owner.get("id") != owner_id):
            raise OwnerDecisionError("repository identity differs from the configured decision owner")
        issue_is_open = (isinstance(issue, dict) and issue.get("number") == issue_number
                         and issue.get("state") == "open")
        closed_pr_merge_recovery = (
            allow_closed_pr_merge_recovery and operation == "PR_MERGE"
            and (repository.casefold() != _PRODUCTION_IDENTITY.repository.casefold()
                 or issue_number not in {57, 63}) and expected_pr_number is not None
            and expected_pr_head_sha40 is not None and isinstance(issue, dict)
            and issue.get("number") == issue_number and issue.get("state") == "closed"
        )
        closed_issue_close_recovery = (
            allow_closed_issue_close_recovery and operation == "ISSUE_CLOSE"
            and (repository.casefold() != _PRODUCTION_IDENTITY.repository.casefold()
                 or issue_number not in {57, 63}) and expected_pr_number is not None
            and expected_pr_head_sha40 is not None and isinstance(issue, dict)
            and issue.get("number") == issue_number and issue.get("state") == "closed"
            and isinstance(issue.get("closed_at"), str)
        )
        if (not (issue_is_open or closed_pr_merge_recovery or closed_issue_close_recovery)
                or issue.get("pull_request") is not None or issue.get("repository_url") != expected_repo_url):
            raise OwnerDecisionError("owner decision target is not the configured Issue in its authorized state")
        if closed_pr_merge_recovery or closed_issue_close_recovery:
            pr = github.pull_request(expected_pr_number)
            head = pr.get("head") if isinstance(pr, dict) else None
            base = pr.get("base") if isinstance(pr, dict) else None
            head_repo = head.get("repo") if isinstance(head, dict) else None
            base_repo = base.get("repo") if isinstance(base, dict) else None
            merger = pr.get("merged_by") if isinstance(pr, dict) else None
            if (pr.get("number") != expected_pr_number or pr.get("state") != "closed"
                    or pr.get("merged") is not True or not isinstance(head, dict)
                    or head.get("sha") != expected_pr_head_sha40
                    or not isinstance(head_repo, dict) or head_repo.get("full_name") != repository
                    or not isinstance(base_repo, dict) or base_repo.get("full_name") != repository
                    or not isinstance(merger, dict) or merger.get("id") != owner_id
                    or merger.get("type") != "User"
                    or not isinstance(pr.get("merge_commit_sha"), str)
                    or SHA40.fullmatch(pr["merge_commit_sha"]) is None):
                raise OwnerDecisionError("closed target Issue recovery requires the exact owner-merged PR HEAD")

        initial = github.issue_comments(issue_number)
        initial_candidates = [row for row in initial if _has_owner_decision_marker(
            row.get("body") if isinstance(row, dict) else None)]
        initial_ids: list[int] = []
        for row in initial_candidates:
            if not isinstance(row, dict) or not _positive(row.get("id")):
                raise OwnerDecisionError("owner decision carrier has no valid comment ID")
            initial_ids.append(row["id"])
        if len(initial_ids) != len(set(initial_ids)):
            raise OwnerDecisionError("owner decision carrier ID is duplicated")
        direct_before = {comment_id: github.issue_comment(issue_number, comment_id)
                         for comment_id in initial_ids}
        listed = github.issue_comments(issue_number)
        listed_candidates = [row for row in listed if _has_owner_decision_marker(
            row.get("body") if isinstance(row, dict) else None)]
        listed_ids = [row.get("id") if isinstance(row, dict) else None for row in listed_candidates]
        if listed_ids != initial_ids:
            raise OwnerDecisionError("complete owner decision history changed during direct/list/direct readback")
        direct_after = {comment_id: github.issue_comment(issue_number, comment_id)
                        for comment_id in initial_ids}
        for row in listed_candidates:
            fingerprint = _comment_fingerprint(row, repository, issue_number)
            comment_id = fingerprint[0]
            if (_comment_fingerprint(direct_before[comment_id], repository, issue_number) != fingerprint
                    or _comment_fingerprint(direct_after[comment_id], repository, issue_number) != fingerprint):
                raise OwnerDecisionError("owner decision carrier changed during direct/list/direct readback")
        decision = verify_owner_decision_history(
            listed, repository, issue_number, owner_id, operation, subject_sha256,
        )
        if decision.schema == SCHEMA_V4 and repository.casefold() == "puchinya/ai-agent-workflow":
            from .phase_evidence import BOOTSTRAP_ISSUES
            from .phases import IssueKind, PhaseError, resolve_issue_kind
            try:
                kind = resolve_issue_kind(issue)
            except PhaseError as exc:
                raise OwnerDecisionError(str(exc)) from exc
            if issue_number in BOOTSTRAP_ISSUES or kind not in {IssueKind.SINGLE, IssueKind.CHILD}:
                raise OwnerDecisionError("V4 owner decision is not on an ordinary single or child Issue")
        if (decision.pr_number != expected_pr_number
                or decision.pr_head_sha40 != expected_pr_head_sha40):
            raise OwnerDecisionError("owner decision PR identity differs from the requested operation")
        if closed_pr_merge_recovery and decision.schema != SCHEMA_V4:
            raise OwnerDecisionError("closed target Issue recovery requires the ordinary Issue V4 decision")
        if expected_plan_sha256 is not None and decision.plan_sha256 != expected_plan_sha256:
            raise OwnerDecisionError("owner decision plan digest differs from the requested operation")
        if (expected_approval_scope_sha256 is not None
                and decision.approval_scope_sha256 != expected_approval_scope_sha256):
            raise OwnerDecisionError("owner decision approval scope differs from the presented operation")
        if expected_schema is not None and decision.schema != expected_schema:
            raise OwnerDecisionError("owner decision evidence version differs from the required route")
        selected = [(comment_id, row) for comment_id, row in zip(listed_ids, listed_candidates)
                    if parse_owner_decision(row["body"]) == decision]
        if len(selected) != 1:
            raise OwnerDecisionError("exact owner decision carrier is missing or ambiguous")
        if operation in EXCEPTION_OPERATIONS and decision.evidence_channel == "operator_reported_chat_v1":
            # The parser still reads this record, so the history of the Issue stays readable.
            raise OwnerDecisionError("a chat-only approval does not authorize an owner exception")
        comment_id, row = selected[0]
        return VerifiedOwnerDecision(comment_id, decision,
                                     hashlib.sha256(row["body"].encode("utf-8")).hexdigest(),
                                     row["created_at"])
    except (GitHubError, AttributeError) as exc:
        raise OwnerDecisionError(str(exc)) from exc


def verify_owner_decision_history(
    comments: Iterable[dict[str, Any]], repository: str, issue_number: int,
    owner_id: int, operation: str, subject_sha256: str, *,
    expected_plan_sha256: str | None = None,
    expected_approval_scope_sha256: str | None = None,
    expected_schema: str | None = None,
) -> OwnerDecision:
    """Verify an append-only chain and select exactly one matching operation.

    For a live operation the caller must first obtain a complete paginated
    comment list and independently read back each linked comment by ID.
    No caller-provided identity or comment body is itself human consent.
    """
    if (not isinstance(repository, str) or not _positive(issue_number)
            or not _positive(owner_id) or operation not in OPERATIONS_V4
            or not isinstance(subject_sha256, str) or SHA256.fullmatch(subject_sha256) is None):
        raise OwnerDecisionError("invalid requested owner decision scope")
    scoped = verify_owner_decision_history_tail(comments, repository, issue_number, owner_id)
    matches = [record for _id, record in scoped
               if record.operation == operation and record.subject_sha256 == subject_sha256]
    if expected_plan_sha256 is not None:
        matches = [record for record in matches if record.plan_sha256 == expected_plan_sha256]
    if expected_approval_scope_sha256 is not None:
        matches = [record for record in matches
                   if record.approval_scope_sha256 == expected_approval_scope_sha256]
    if expected_schema is not None:
        matches = [record for record in matches if record.schema == expected_schema]
    if not matches:
        raise OwnerDecisionError("missing exact owner operation/subject")
    if len(matches) != 1:
        raise OwnerDecisionError("ambiguous exact owner operation/subject")
    return matches[0]


def verify_owner_decision_history_tail(
    comments: Iterable[dict[str, Any]], repository: str, issue_number: int, owner_id: int,
) -> tuple[tuple[int, OwnerDecision], ...]:
    """Verify the complete cross-version append-only decision chain."""
    if (not isinstance(repository, str) or REPOSITORY.fullmatch(repository) is None
            or not _positive(issue_number) or not _positive(owner_id)):
        raise OwnerDecisionError("invalid requested owner history scope")
    scoped: list[tuple[int, OwnerDecision]] = []
    for row in comments:
        if not isinstance(row, dict):
            raise OwnerDecisionError("malformed owner comment")
        body = row.get("body")
        if not isinstance(body, str):
            continue
        if (body.startswith(OWNER_DECISION_MARKER_PREFIX)
                and not any(body.startswith(f"<!-- {schema}\n") for schema in SCHEMAS)):
            raise OwnerDecisionError("unknown or malformed owner decision marker")
        if not any(body.startswith(f"<!-- {schema}") for schema in SCHEMAS):
            continue
        record = parse_owner_decision(body)
        if record.repository != repository or record.issue_number != issue_number:
            raise OwnerDecisionError("owner decision belongs to another repository or Issue")
        user = row.get("user")
        if (not isinstance(user, dict) or user.get("type") != "User"
                or user.get("id") != owner_id or record.owner_id != owner_id):
            raise OwnerDecisionError("owner decision actor is not the configured owner")
        comment_id = row.get("id")
        if not _positive(comment_id):
            raise OwnerDecisionError("owner decision comment ID is invalid")
        scoped.append((comment_id, record))
    scoped.sort(key=lambda pair: pair[0])
    prior: int | None = None
    seen: set[tuple[str, str, int | None, str | None]] = set()
    for comment_id, record in scoped:
        if record.predecessor_comment_id != prior:
            raise OwnerDecisionError("broken owner decision predecessor chain")
        key = (record.operation, record.subject_sha256, record.pr_number, record.pr_head_sha40)
        if key in seen:
            raise OwnerDecisionError("replayed owner decision across evidence versions")
        seen.add(key)
        prior = comment_id
    return tuple(scoped)
