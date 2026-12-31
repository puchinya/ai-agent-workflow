"""Current-only, Issue-neutral reader for an immutable execution epoch.

The current approved ADC, local canonical epoch/attachment and exact GitHub
applied carriers are authoritative. Superseded ADC bodies and chains are never
read by this module.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from .adc import VerifiedADC, verify_adc
from .git import (
    GitError, commit_parents_sha40, current_branch, head_sha40, is_ancestor, run_git,
)
from .github import GitHub, GitHubError
from .path_safety import path_has_symlink
from .phases import Phase, PhaseError, parse_phase_labels, resolve_issue_kind
from .owner_consent import OWNER_ID, SCHEMA_V4, parse_owner_decision
from .verification_reads import verified_reads


class CurrentEpochError(ValueError):
    pass


def _exception_commit_paths(root: Path, base: str, head: str) -> set[str]:
    """Read both sides of renames as separate changes without Git rename detection."""
    output = run_git(root, "diff", "--no-renames", "--name-status", "-z", base, head, "--")
    if not output:
        return set()
    fields = output.split("\0")
    if fields[-1] != "" or len(fields) % 2 != 1:
        raise CurrentEpochError("Owner Exception changed-path output is malformed")
    paths = set()
    for status, path in zip(fields[0:-1:2], fields[1:-1:2]):
        if status not in {"A", "D", "M", "T"} or not path or any(c in path for c in "\r\n\ufffd"):
            raise CurrentEpochError("Owner Exception changed-path identity is invalid")
        paths.add(path)
    return paths


def _verify_exception_paths(root: Path, start: str, allowed: list[str]) -> None:
    """Check each descendant commit against the exact owner-authorized paths."""
    try:
        end = head_sha40(root)
        if not isinstance(start, str) or not SHA40.fullmatch(start) or not SHA40.fullmatch(end):
            raise CurrentEpochError("Owner Exception HEAD identity is invalid")
        if start == end:
            return
        if not is_ancestor(root, start, end):
            raise CurrentEpochError("Owner Exception starting HEAD is not an ancestor")
        previous = start
        for commit in run_git(root, "rev-list", "--first-parent", "--reverse", f"{start}..{end}").splitlines():
            if commit_parents_sha40(root, commit) != (previous,):
                raise CurrentEpochError("Owner Exception cannot authorize a merge or discontinuous history")
            outside = _exception_commit_paths(root, previous, commit) - set(allowed)
            if outside:
                raise CurrentEpochError("Owner Exception changes exceed authorized paths: " + ", ".join(sorted(outside)))
            previous = commit
        if previous != end:
            raise CurrentEpochError("Owner Exception commit history is incomplete")
    except (GitError, TypeError, ValueError) as exc:
        if isinstance(exc, CurrentEpochError):
            raise
        raise CurrentEpochError(f"Owner Exception path scope cannot be verified: {exc}") from exc


def _verify_latest_exception_paths(root: Path, applied_records: list) -> None:
    # Ordinary recovery may advance the active record without granting new paths.
    for _comment_id, data, _digest in reversed(applied_records):
        if data.get("exception_status") == "EXCEPTION_CONTINUED":
            start = data.get("pr_head_sha40")
            if start is None:
                start = data["pre_pr_subject"]["head_sha40"]
            _verify_exception_paths(root, start, data["allowed_paths"])
            return


SHA40 = re.compile(r"[0-9a-f]{40}\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")
ORIGIN_SCHEMA = "PASES_ISSUE_EXECUTION_EPOCH_V3"
ATTACHMENT_SCHEMA = "PASES_EXECUTION_EPOCH_ATTACHMENT_V3"
ORIGIN_INTENT = "PASES_ISSUE_PHASE_EPOCH_REBASE_INTENT_V1"
ORIGIN_APPLIED = "PASES_ISSUE_PHASE_EPOCH_REBASE_APPLIED_V1"
REWORK_INTENT = "PASES_ISSUE_VERIFICATION_REWORK_INTENT_V3"
REWORK_APPLIED = "PASES_ISSUE_VERIFICATION_REWORK_APPLIED_V3"
RECOVERY_INTENT = "PASES_OWNER_RECOVERY_INTENT_V1"
RECOVERY_APPLIED = "PASES_OWNER_RECOVERY_ROOT_APPLIED_V1"
EXCEPTION_INTENT = "PASES_OWNER_EXCEPTION_INTENT_V1"
EXCEPTION_APPLIED = "PASES_OWNER_EXCEPTION_APPLIED_V1"
REWORK_TIMESTAMP_MARKER = "PASES_ISSUE71_PHASE_REWORK_TIMESTAMP_CONTINUATION_V2"
UTC_TIMESTAMP = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z\Z")


def _canonical(data: Mapping[str, Any]) -> bytes:
    return (json.dumps(dict(data), ensure_ascii=True, separators=(",", ":"),
                       sort_keys=True) + "\n").encode("utf-8")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _compact_sha(value: Mapping[str, Any]) -> str:
    raw = json.dumps(dict(value), sort_keys=True, ensure_ascii=True,
                     separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _validate_recovery_labels(before_value: Any, after_value: Any,
                              from_phase: Any, to_phase: Any) -> None:
    try:
        before, after = tuple(before_value), tuple(after_value)
        source, target = Phase(from_phase), Phase(to_phase)
        expected = tuple(sorted([name for name in before if not name.startswith("phase:")]
                                + [f"phase:{target.value}"]))
        if (before != tuple(sorted(set(before))) or after != tuple(sorted(set(after)))
                or parse_phase_labels(before) is not source
                or parse_phase_labels(after) is not target or after != expected
                or target is Phase.CLOSED):
            raise CurrentEpochError("Owner Recovery Phase labels are invalid")
    except (TypeError, ValueError, PhaseError) as exc:
        raise CurrentEpochError("Owner Recovery Phase labels are malformed") from exc


def _decision_comment_identity(row: Mapping[str, Any]) -> tuple[Any, ...]:
    """Return the content and author identity that every read of one comment must share.

    GitHub renders presentation fields such as ``avatar_url`` differently in direct
    and list responses, so the whole user object is not comparable.
    """
    user = row.get("user")
    author = tuple(user.get(key) for key in ("id", "login", "type")) if isinstance(user, dict) else None
    return (*(row.get(key) for key in ("id", "body", "created_at", "updated_at")), author)


def _verify_recovery_owner_decision(github: GitHub, issue_number: int,
                                    payload: Mapping[str, Any], owner_id: int) -> None:
    """Read the immutable V4 decision bound by a Recovery Intent, without requiring
    its PR HEAD to remain current after subsequent authorized work."""
    try:
        before_issue = github.issue(issue_number)
        comment_id = payload["owner_decision_comment_id"]
        direct_before = github.issue_comment(issue_number, comment_id)
        listed = github.issue_comments(issue_number)
        direct_after = github.issue_comment(issue_number, comment_id)
        after_issue = github.issue(issue_number)
    except (KeyError, GitHubError) as exc:
        raise CurrentEpochError("Owner Recovery decision direct/list/direct readback failed") from exc
    rows = [row for row in listed if isinstance(row, dict) and row.get("id") == comment_id]
    if (not isinstance(before_issue, dict) or not isinstance(after_issue, dict)
            or type(before_issue.get("comments")) is not int
            or len(listed) != before_issue["comments"]
            or after_issue.get("comments") != before_issue["comments"]
            or len(rows) != 1 or not isinstance(direct_before, dict) or not isinstance(direct_after, dict)
            or any(_decision_comment_identity(row) != _decision_comment_identity(direct_before)
                   for row in (rows[0], direct_after))):
        raise CurrentEpochError("Owner Recovery decision changed during direct/list/direct readback")
    row = rows[0]
    user = row.get("user")
    if (not isinstance(user, dict) or user.get("id") != owner_id or user.get("type") != "User"
            or row.get("created_at") != row.get("updated_at") or not isinstance(row.get("body"), str)):
        raise CurrentEpochError("Owner Recovery decision author or immutable timestamps are invalid")
    try:
        decision = parse_owner_decision(row["body"])
    except ValueError as exc:
        raise CurrentEpochError("Owner Recovery decision has an invalid canonical body") from exc
    subject = _compact_sha({
        "schema": "PASES_OWNER_RECOVERY_SUBJECT_V1",
        "repository": payload["repository"], "issue_number": issue_number,
        "pr_number": payload["pr_number"], "pr_head_sha40": payload["pr_head_sha40"],
        "scope_sha256": payload["scope_sha256"],
    })
    if (decision.schema != SCHEMA_V4 or decision.repository.casefold() != github.repo.casefold()
            or decision.issue_number != issue_number or decision.operation != "OWNER_RECOVERY"
            or decision.owner_id != owner_id or decision.subject_sha256 != subject
            or decision.pr_number != payload["pr_number"]
            or decision.pr_head_sha40 != payload["pr_head_sha40"]
            or decision.plan_sha256 != payload["plan_sha256"]
            or decision.approval_scope_sha256 != payload["approval_scope_sha256"]):
        raise CurrentEpochError("Owner Recovery decision does not authorize the exact recorded operation")


def _verify_exception_owner_decision(github: GitHub, issue_number: int,
                                     payload: Mapping[str, Any], owner_id: int) -> None:
    """Verify the exact V4 decision bound by a typed Owner Exception Intent."""
    try:
        before_issue = github.issue(issue_number)
        comment_id = payload["owner_decision_comment_id"]
        direct_before = github.issue_comment(issue_number, comment_id)
        listed = github.issue_comments(issue_number)
        direct_after = github.issue_comment(issue_number, comment_id)
        after_issue = github.issue(issue_number)
    except (KeyError, GitHubError) as exc:
        raise CurrentEpochError("Owner Exception decision direct/list/direct readback failed") from exc
    rows = [row for row in listed if isinstance(row, dict) and row.get("id") == comment_id]
    if (not isinstance(before_issue, dict) or not isinstance(after_issue, dict)
            or type(before_issue.get("comments")) is not int
            or len(listed) != before_issue["comments"]
            or after_issue.get("comments") != before_issue["comments"]
            or len(rows) != 1 or not isinstance(direct_before, dict) or not isinstance(direct_after, dict)
            or any(_decision_comment_identity(row) != _decision_comment_identity(direct_before)
                   for row in (rows[0], direct_after))):
        raise CurrentEpochError("Owner Exception decision changed during direct/list/direct readback")
    row = rows[0]
    user = row.get("user")
    if (not isinstance(user, dict) or user.get("id") != owner_id or user.get("type") != "User"
            or row.get("created_at") != row.get("updated_at") or not isinstance(row.get("body"), str)):
        raise CurrentEpochError("Owner Exception decision author or immutable timestamps are invalid")
    try:
        decision = parse_owner_decision(row["body"])
    except ValueError as exc:
        raise CurrentEpochError("Owner Exception decision has an invalid canonical body") from exc
    decision_at = _strict_utc(row.get("created_at"), "Owner Exception decision created_at")
    expiry = _strict_utc(payload.get("expires_at"), "Owner Exception expiry")
    intent_at = _strict_utc(payload.get("created_at"), "Owner Exception Intent created_at")
    if decision_at >= expiry or intent_at >= expiry:
        raise CurrentEpochError("Owner Exception decision or Intent was published after plan expiry")
    operation = payload.get("operation")
    subject = _compact_sha({
        "schema": "PASES_OWNER_EXCEPTION_SUBJECT_V1",
        "repository": payload["repository"], "issue_number": issue_number,
        "pr_number": payload["pr_number"], "pr_head_sha40": payload["pr_head_sha40"],
        "operation": operation, "scope_sha256": payload["scope_sha256"],
    })
    if (decision.schema != SCHEMA_V4 or decision.repository.casefold() != github.repo.casefold()
            or decision.issue_number != issue_number or decision.operation != operation
            or decision.owner_id != owner_id or decision.subject_sha256 != subject
            or decision.pr_number != payload["pr_number"]
            or decision.pr_head_sha40 != payload["pr_head_sha40"]
            or decision.plan_sha256 != payload["plan_sha256"]
            or decision.approval_scope_sha256 != payload["approval_scope_sha256"]):
        raise CurrentEpochError("Owner Exception decision does not authorize the exact recorded operation")


def _require_no_branch_pr(github: GitHub, branch: str) -> None:
    """Require complete PR history for this repository branch before a pre-PR action."""
    rows = github.pull_requests_all()
    if not isinstance(rows, list):
        raise CurrentEpochError("pre-PR pull request history is unavailable")
    for row in rows:
        head = row.get("head") if isinstance(row, dict) else None
        if not isinstance(head, dict) or not isinstance(head.get("ref"), str):
            raise CurrentEpochError("pre-PR pull request history is malformed")
        if head["ref"] == branch:
            repository = head.get("repo")
            if repository is None or (isinstance(repository, dict)
                                      and _repo_matches(repository.get("full_name"), github.repo)):
                raise CurrentEpochError("pre-PR exception requires no existing PR for this branch")
            if not isinstance(repository, dict) or not isinstance(repository.get("full_name"), str):
                raise CurrentEpochError("pre-PR branch repository identity is unavailable")


def _verify_exception_live_refs(root: Path, github: GitHub, payload: Mapping[str, Any],
                                *, applied: bool, execution_epoch: ActiveExecutionEpoch) -> None:
    """Validate historical exception refs against the current PR and binding proofs."""
    def verified_binding() -> Any:
        from .work import _read_pr_binding_history
        history = _read_pr_binding_history(root, payload["issue_number"], github=github,
                                           resolve_latest=False, execution_epoch=execution_epoch)
        return history[-1][1] if history else None

    try:
        pre = payload.get("pre_pr_subject")
        if pre is not None:
            if (not isinstance(pre, dict) or set(pre) != {"base_ref", "base_sha40", "branch_ref", "head_sha40"}
                    or pre["branch_ref"] != payload["branch_ref"]
                    or pre["base_ref"] != payload["pr_base_ref"]
                    or pre["base_sha40"] != payload["pr_base_sha40"]
                    or not isinstance(pre["head_sha40"], str) or not SHA40.fullmatch(pre["head_sha40"])
                    or pre["base_ref"] == pre["branch_ref"]):
                raise CurrentEpochError("Owner Exception pre-PR subject is malformed")
            live_head = head_sha40(root)
            live_base = github.branch(pre["base_ref"]).get("commit", {}).get("sha")
            if github.branch(pre["branch_ref"]).get("commit", {}).get("sha") != live_head:
                raise CurrentEpochError("Owner Exception pre-PR branch changed")
            if not applied:
                if live_head != pre["head_sha40"] or live_base != pre["base_sha40"]:
                    raise CurrentEpochError("pending Owner Exception pre-PR refs changed")
                _require_no_branch_pr(github, pre["branch_ref"])
            elif live_base != pre["base_sha40"]:
                binding = verified_binding()
                if (binding is None or binding.repository.casefold() != github.repo.casefold()
                        or binding.issue_number != payload["issue_number"]
                        or binding.branch_ref != pre["branch_ref"]
                        or binding.current_base_sha40 != live_base
                        or not is_ancestor(root, pre["base_sha40"], live_base)):
                    raise CurrentEpochError("Owner Exception pre-PR base advance lacks binding proof")
            if not is_ancestor(root, pre["head_sha40"], live_head):
                raise CurrentEpochError("Owner Exception pre-PR HEAD is not an ancestor")
            return
        pr = github.pull_request(payload["pr_number"])
        head, base = pr.get("head"), pr.get("base")
        if (pr.get("id") != payload["pr_database_id"] or not isinstance(head, dict)
                or not isinstance(base, dict) or head.get("ref") != payload["branch_ref"]
                or base.get("ref") != payload["pr_base_ref"]):
            raise CurrentEpochError("Owner Exception PR identity changed")
        live_head, live_base = head.get("sha"), base.get("sha")
        if (not isinstance(live_head, str) or not SHA40.fullmatch(live_head)
                or not isinstance(live_base, str) or not SHA40.fullmatch(live_base)
                or live_head != head_sha40(root)
                or github.branch(payload["branch_ref"]).get("commit", {}).get("sha") != live_head):
            raise CurrentEpochError("Owner Exception live PR refs are invalid")
        if not applied:
            if live_head != payload["pr_head_sha40"] or live_base != payload["pr_base_sha40"]:
                raise CurrentEpochError("pending Owner Exception PR refs changed")
            return
        if not is_ancestor(root, payload["pr_head_sha40"], live_head):
            raise CurrentEpochError("Owner Exception HEAD is not an ancestor of the current PR")
        if live_head != payload["pr_head_sha40"] or live_base != payload["pr_base_sha40"]:
            binding = verified_binding()
            if (binding is None or binding.repository.casefold() != github.repo.casefold()
                    or binding.issue_number != payload["issue_number"]
                    or binding.pr_number != payload["pr_number"] or binding.branch_ref != payload["branch_ref"]
                    or (binding.current_base_sha40 or binding.base_sha40) != live_base
                    or not is_ancestor(root, binding.pr_head_sha40, live_head)
                    or not is_ancestor(root, payload["pr_base_sha40"], live_base)):
                raise CurrentEpochError("Owner Exception advance lacks a verified PRBinding proof")
    except (GitHubError, GitError, KeyError, IndexError, TypeError, AttributeError) as exc:
        raise CurrentEpochError("Owner Exception PR history cannot be verified") from exc


def _repo_matches(value: Any, repository: str) -> bool:
    return isinstance(value, str) and value.casefold() == repository.casefold()


def _strict_utc(value: Any, label: str) -> datetime:
    if not isinstance(value, str) or UTC_TIMESTAMP.fullmatch(value) is None:
        raise CurrentEpochError(f"{label} must be a canonical UTC Z timestamp")
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc:
        raise CurrentEpochError(f"{label} is not a valid UTC timestamp") from exc
    if parsed.strftime("%Y-%m-%dT%H:%M:%SZ") != value:
        raise CurrentEpochError(f"{label} is not canonical UTC")
    return parsed


def _rework_candidate_kind(body: str) -> str | None:
    """Recognize reserved rework headers even after punctuation/spacing edits."""
    if not isinstance(body, str):
        return None
    first_line = body.splitlines()[0] if body.splitlines() else ""
    header = first_line.lstrip()
    if not header.startswith("<!--"):
        return None
    normalized = "<!--" + "".join(
        character for character in header[4:]
        if not character.isspace() and character not in "_-"
    ).casefold()
    family = "<!--pasesissueverificationrework"
    if not normalized.startswith(family):
        return None
    if normalized.startswith(family + "intent"):
        return "intent"
    if normalized.startswith(family + "applied"):
        return "applied"
    return "unknown"


def _recovery_candidate_kind(body: str) -> str | None:
    """Recognize reserved recovery journal headers so malformed records fail closed."""
    if not isinstance(body, str):
        return None
    first_line = body.splitlines()[0] if body.splitlines() else ""
    header = first_line.lstrip()
    if not header.startswith("<!--"):
        return None
    normalized = "<!--" + "".join(
        character for character in header[4:]
        if not character.isspace() and character not in "_-"
    ).casefold()
    family = "<!--pasesownerrecovery"
    if not normalized.startswith(family):
        return None
    if normalized.startswith(family + "intent"):
        return "intent"
    if normalized.startswith(family + "rootapplied"):
        return "applied"
    return "unknown"


def _exception_candidate_kind(body: str) -> str | None:
    """Recognize reserved exception journal headers so malformed records fail closed."""
    if not isinstance(body, str):
        return None
    first_line = body.splitlines()[0] if body.splitlines() else ""
    header = first_line.lstrip()
    if not header.startswith("<!--"):
        return None
    normalized = "<!--" + "".join(
        character for character in header[4:]
        if not character.isspace() and character not in "_-"
    ).casefold()
    family = "<!--pasesownerexception"
    if not normalized.startswith(family):
        return None
    if normalized.startswith(family + "intent"):
        return "intent"
    if normalized.startswith(family + "applied"):
        return "applied"
    return "unknown"


def _validate_recovery_publication(payload: Mapping[str, Any], row: Mapping[str, Any],
                                   event_field: str) -> None:
    event_time = _strict_utc(payload.get(event_field), f"Owner Recovery {event_field}")
    published_at = _strict_utc(row.get("created_at"), "Owner Recovery comment created_at")
    if row.get("created_at") != row.get("updated_at"):
        raise CurrentEpochError("Owner Recovery comment timestamps are mutable")
    delta = int((published_at - event_time).total_seconds())
    if delta < 0 or delta > 300:
        raise CurrentEpochError("Owner Recovery event/publication time is outside 0..300 seconds")


def validate_rework_publication_window(payload: Mapping[str, Any], row: Mapping[str, Any],
                                       event_field: str) -> int:
    """Validate an immutable V2/V3 rework event against GitHub publication time."""
    event_time = _strict_utc(payload.get(event_field), f"Phase rework {event_field}")
    published_at = _strict_utc(row.get("created_at"), "Phase rework comment created_at")
    if row.get("created_at") != row.get("updated_at"):
        raise CurrentEpochError("Phase rework comment timestamps are mutable")
    delta = int((published_at - event_time).total_seconds())
    if delta < 0 or delta > 300:
        raise CurrentEpochError("Phase rework event/publication time is outside 0..300 seconds")
    return delta


def _unique_pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in items:
        if key in result:
            raise CurrentEpochError("epoch JSON contains a duplicate field")
        result[key] = value
    return result


def _private_json(path: Path, root: Path) -> dict[str, Any]:
    if path_has_symlink(path, root=root) or not path.is_file():
        raise CurrentEpochError("epoch state must be a regular non-symlink file")
    raw = path.read_bytes()
    try:
        value = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_unique_pairs)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise CurrentEpochError("epoch state is not valid canonical JSON") from exc
    if not isinstance(value, dict) or _canonical(value) != raw:
        raise CurrentEpochError("epoch state bytes are not canonical")
    return value


def epoch_paths(root: Path, issue_number: int) -> tuple[Path, Path]:
    if type(issue_number) is not int or issue_number < 1:
        raise CurrentEpochError("epoch Issue number must be positive")
    state = Path(root) / ".p_ases" / "state" / str(issue_number)
    return state / "execution-epoch.json", state / "execution-epoch-attachment.json"


@dataclass(frozen=True)
class ActiveExecutionEpoch:
    """Current authority projected onto one origin record without history traversal."""

    origin: Mapping[str, Any]
    adc_comment_id: int
    adc_sha256: str
    applied_comment_id: int
    applied_body_sha256: str

    @property
    def schema(self) -> str:
        return str(self.origin["schema"])

    @property
    def repository(self) -> str:
        return str(self.origin["repository"])

    @property
    def issue_number(self) -> int:
        return int(self.origin["issue_number"])

    @property
    def issue_id(self) -> int:
        return int(self.origin["issue_id"])

    @property
    def base_ref(self) -> str:
        return str(self.origin["base_ref"])

    @property
    def base_sha40(self) -> str:
        return str(self.origin["base_sha40"])

    @property
    def branch_ref(self) -> str:
        return str(self.origin["branch_ref"])

    @property
    def epoch_id(self) -> str:
        return str(self.origin["epoch_id"])

    @property
    def sha256(self) -> str:
        return str(self.origin["sha256"])

    @property
    def historical_binding_provenance(self) -> str:
        return str(self.origin["historical_binding_provenance"])

    def validate(self) -> "ActiveExecutionEpoch":
        if (self.schema != ORIGIN_SCHEMA
                or not REPOSITORY.fullmatch(self.repository)
                or self.issue_number < 1 or self.issue_id < 1
                or not SHA40.fullmatch(self.base_sha40)
                or not SHA256.fullmatch(self.sha256)
                or not SHA256.fullmatch(self.epoch_id)
                or self.adc_comment_id < 1 or not SHA256.fullmatch(self.adc_sha256)
                or self.applied_comment_id < 1 or not SHA256.fullmatch(self.applied_body_sha256)):
            raise CurrentEpochError("current execution epoch identity is invalid")
        return self


def _carrier(github: GitHub, issue_number: int, comment_id: int, expected_schema: str,
             expected_sha: str | None, owner_id: int) -> tuple[dict[str, Any], str, dict[str, Any]]:
    row = github.issue_comment(issue_number, comment_id)
    if not isinstance(row, dict):
        raise CurrentEpochError("execution epoch carrier is malformed")
    body = row.get("body")
    prefix = f"<!-- {expected_schema}\n"
    if not isinstance(body, str) or not body.startswith(prefix) or not body.endswith("\n-->"):
        raise CurrentEpochError("execution epoch applied carrier has an unexpected schema")
    if (row.get("id") != comment_id
            or row.get("issue_url") != f"https://api.github.com/repos/{github.repo}/issues/{issue_number}"
            or row.get("created_at") != row.get("updated_at")
            or not isinstance(row.get("user"), dict)
            or row["user"].get("id") != owner_id):
        raise CurrentEpochError("execution epoch applied carrier identity, author, or timestamps changed")
    digest = _sha(body.encode("utf-8"))
    if expected_sha is not None and digest != expected_sha:
        raise CurrentEpochError("execution epoch applied carrier digest does not match")
    raw = body[len(prefix):-len("\n-->")]
    try:
        value = json.loads(raw, object_pairs_hook=_unique_pairs)
    except json.JSONDecodeError as exc:
        raise CurrentEpochError("execution epoch applied carrier JSON is invalid") from exc
    if (not isinstance(value, dict)
            or json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(",", ":")) != raw
            or value.get("schema") != expected_schema):
        raise CurrentEpochError("execution epoch applied carrier is not canonical")
    return value, digest, row


def _validate_pinned_rework_timestamps(
        github: GitHub, issue_number: int, verified: VerifiedADC, owner_id: int,
) -> tuple[set[int], set[int]] | None:
    """Read only the four V2/V3 carriers directly pinned by the current ADC marker."""
    content = getattr(getattr(verified, "contract", None), "content", None)
    if not isinstance(content, bytes):
        return None
    prefix = f"<!-- {REWORK_TIMESTAMP_MARKER}\n".encode("ascii")
    if prefix not in content:
        return None
    if content.count(prefix) != 1:
        raise CurrentEpochError("current Phase timestamp continuation marker is ambiguous")
    start = content.index(prefix) + len(prefix)
    end = content.find(b"\n-->", start)
    if end < 0:
        raise CurrentEpochError("current Phase timestamp continuation marker is incomplete")
    raw = content[start:end]
    try:
        marker = json.loads(raw.decode("utf-8", errors="strict"), object_pairs_hook=_unique_pairs)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise CurrentEpochError("current Phase timestamp continuation marker is malformed") from exc
    if (not isinstance(marker, dict)
            or json.dumps(marker, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode() != raw
            or marker.get("schema") != REWORK_TIMESTAMP_MARKER):
        raise CurrentEpochError("current Phase timestamp continuation marker is not canonical")
    policy = marker.get("timestamp_policy")
    expected_schemas = {
        "PASES_ISSUE_VERIFICATION_REWORK_INTENT_V2": "created_at",
        "PASES_ISSUE_VERIFICATION_REWORK_APPLIED_V2": "applied_at",
        REWORK_INTENT: "created_at",
        REWORK_APPLIED: "applied_at",
    }
    if (not isinstance(policy, dict)
            or policy.get("schema") != "PASES_ISSUE_PHASE_EVENT_PUBLICATION_WINDOW_V1"
            or policy.get("applies_to") != list(expected_schemas)
            or policy.get("intent_event_field") != "created_at"
            or policy.get("applied_event_field") != "applied_at"
            or type(policy.get("minimum_skew_seconds")) is not int
            or policy.get("minimum_skew_seconds") != 0
            or type(policy.get("max_skew_seconds")) is not int
            or policy.get("max_skew_seconds") != 300):
        raise CurrentEpochError("current Phase timestamp policy does not match its declared schemas")
    origin = marker.get("phase_rework_origin")
    if not isinstance(origin, dict):
        raise CurrentEpochError("current Phase timestamp marker lacks its pinned rework records")
    references = (
        (origin.get("prior_v2_intent"), "PASES_ISSUE_VERIFICATION_REWORK_INTENT_V2", "created_at", False),
        (origin.get("prior_v2_applied"), "PASES_ISSUE_VERIFICATION_REWORK_APPLIED_V2", "applied_at", False),
        (origin.get("intent"), REWORK_INTENT, "created_at", True),
        (origin.get("applied"), REWORK_APPLIED, "applied_at", True),
    )
    ids: set[int] = set()
    v3_ids: set[int] = set()
    for reference, schema, event_field, detailed in references:
        if (not isinstance(reference, dict)
                or detailed and reference.get("schema") != schema
                or type(reference.get("comment_id")) is not int or reference["comment_id"] < 1
                or not isinstance(reference.get("body_sha256"), str)
                or SHA256.fullmatch(reference["body_sha256"]) is None
                or detailed and (type(reference.get("body_byte_length")) is not int
                                or reference["body_byte_length"] < 1)):
            raise CurrentEpochError("current Phase timestamp marker has an invalid direct reference")
        comment_id = reference["comment_id"]
        if comment_id in ids:
            raise CurrentEpochError("current Phase timestamp marker repeats a comment ID")
        ids.add(comment_id)
        if schema in {REWORK_INTENT, REWORK_APPLIED}:
            v3_ids.add(comment_id)
        payload, _digest, row = _carrier(
            github, issue_number, comment_id, schema, reference["body_sha256"], owner_id,
        )
        body = row.get("body")
        if (not isinstance(body, str)
                or detailed and len(body.encode("utf-8")) != reference["body_byte_length"]
                or detailed and row.get("created_at") != reference.get("comment_created_at")
                or not _repo_matches(payload.get("repository"), github.repo)
                or payload.get("issue_number") != issue_number):
            raise CurrentEpochError("current Phase timestamp direct reference differs from its pinned metadata")
        delta = validate_rework_publication_window(payload, row, event_field)
        if (detailed and (payload.get(event_field) != reference.get("event_time")
                          or delta != reference.get("event_to_publication_delta_seconds"))):
            raise CurrentEpochError("current Phase timestamp event differs from its pinned metadata")
    return ids, v3_ids


@verified_reads
def read_current_epoch(github: GitHub, root: Path, issue_number: int,
                       verified: VerifiedADC | None = None, *,
                       allow_pending_recovery_operation_id: str | None = None,
                       allow_pending_exception_operation_id: str | None = None,
                       restoration_candidate: Mapping[str, Any] | None = None) -> ActiveExecutionEpoch:
    """Read the active epoch using the latest current state, never older ADCs.

    ``restoration_candidate`` lets the epoch restore writer run every check
    below on a rebuilt origin before it creates the two missing local files.

    A recovery writer may opt into reading through its own single unmatched
    Intent while resuming the exact operation. Ordinary callers remain
    fail-closed on every unmatched recovery record.
    """
    if (allow_pending_recovery_operation_id is not None
            and (not isinstance(allow_pending_recovery_operation_id, str)
                 or re.fullmatch(r"[0-9a-f]{64}", allow_pending_recovery_operation_id) is None)):
        raise CurrentEpochError("pending Owner Recovery operation ID is invalid")
    if (allow_pending_exception_operation_id is not None
            and (not isinstance(allow_pending_exception_operation_id, str)
                 or re.fullmatch(r"[0-9a-f]{64}", allow_pending_exception_operation_id) is None)):
        raise CurrentEpochError("pending Owner Exception operation ID is invalid")
    root = Path(root).resolve()
    epoch_path, attachment_path = epoch_paths(root, issue_number)
    if restoration_candidate is None:
        epoch = _private_json(epoch_path, root)
        attachment = _private_json(attachment_path, root)
    else:
        if any(path.exists() or path_has_symlink(path, root=root) for path in (epoch_path, attachment_path)):
            raise CurrentEpochError("epoch restoration requires both local epoch files to be absent")
        epoch, attachment = dict(restoration_candidate), None
    base = dict(epoch)
    digest = base.pop("sha256", None)
    if (epoch.get("schema") != ORIGIN_SCHEMA or not isinstance(digest, str)
            or digest != _sha(_canonical(base).rstrip(b"\n"))
            or not _repo_matches(epoch.get("repository"), github.repo)
            or epoch.get("issue_number") != issue_number):
        raise CurrentEpochError("execution epoch record digest or Issue identity is invalid")
    expected_attachment = {
        "schema": ATTACHMENT_SCHEMA,
        "repository": epoch["repository"], "issue_number": issue_number,
        "adc_comment_id": epoch["adc_comment_id"], "adc_sha256": epoch["adc_sha256"],
        "base_ref": epoch["base_ref"], "base_sha40": epoch["base_sha40"],
        "branch_ref": epoch["branch_ref"], "epoch_id": epoch["epoch_id"],
        "epoch_sha256": digest,
        "intent_comment_id": epoch["intent_comment_id"],
        "intent_body_sha256": epoch["intent_body_sha256"],
        "applied_comment_id": epoch["applied_comment_id"],
        "applied_body_sha256": epoch["applied_body_sha256"],
        "work_directory": str(root),
    }
    if restoration_candidate is None and attachment != expected_attachment:
        raise CurrentEpochError("execution epoch attachment does not match the exact checkout")
    current = verified or verify_adc(github, issue_number)
    if current.pointer.state != "approved":
        raise CurrentEpochError("execution epoch requires the current approved ADC")
    metadata = github.repository_metadata()
    owner = metadata.get("owner") if isinstance(metadata, dict) else None
    owner_id = owner.get("id") if isinstance(owner, dict) else None
    issue = github.issue(issue_number)
    labels = issue.get("labels") if isinstance(issue, dict) else None
    names = ([row.get("name") for row in labels]
             if isinstance(labels, list) and all(isinstance(row, dict) for row in labels) else [])
    if (type(owner_id) is not int or owner_id < 1
            or not isinstance(labels, list) or any(not isinstance(row, dict) for row in labels)
            or not isinstance(issue, dict) or issue.get("number") != issue_number
            or issue.get("id") != epoch.get("issue_id") or issue.get("state") != "open"
            or issue.get("pull_request") is not None
            or issue.get("repository_url") != f"https://api.github.com/repos/{github.repo}"
            or len(names) != len(set(names))
            or sum(isinstance(n, str) and n.startswith("phase:") for n in names) != 1):
        raise CurrentEpochError("execution epoch Issue or owner identity changed")
    try:
        resolve_issue_kind(issue)
    except PhaseError as exc:
        raise CurrentEpochError(str(exc)) from exc
    if (current_branch(root) != epoch["branch_ref"]
            or not is_ancestor(root, epoch["base_sha40"], head_sha40(root))
            or github.branch(epoch["branch_ref"]).get("commit", {}).get("sha") != head_sha40(root)):
        raise CurrentEpochError("execution epoch local/remote HEAD or frozen base changed")
    origin, _digest, origin_row = _carrier(
        github, issue_number, epoch["applied_comment_id"], ORIGIN_APPLIED,
        epoch["applied_body_sha256"], owner_id,
    )
    if (not _repo_matches(origin.get("repository"), github.repo)
            or origin.get("issue_number") != issue_number or origin.get("epoch_id") != epoch["epoch_id"]
            or origin.get("adc_comment_id") != epoch["adc_comment_id"]
            or origin.get("adc_sha256") != epoch["adc_sha256"]
            or origin.get("base_ref") != epoch.get("base_ref")
            or origin.get("base_sha40") != epoch.get("base_sha40")
            or origin.get("branch_ref") != epoch.get("branch_ref")):
        raise CurrentEpochError("execution epoch origin Applied does not match the immutable origin")
    if (origin.get("intent_comment_id") != epoch["intent_comment_id"]
            or origin.get("intent_body_sha256") != epoch["intent_body_sha256"]):
        raise CurrentEpochError("execution epoch origin Applied does not bind its exact Intent")
    origin_intent, _intent_digest, _origin_intent_row = _carrier(
        github, issue_number, epoch["intent_comment_id"], ORIGIN_INTENT,
        epoch["intent_body_sha256"], owner_id,
    )
    if (not _repo_matches(origin_intent.get("repository"), github.repo)
            or origin_intent.get("issue_number") != issue_number
            or origin_intent.get("epoch_id") != epoch["epoch_id"]
            or origin_intent.get("adc_comment_id") != epoch["adc_comment_id"]
            or origin_intent.get("adc_sha256") != epoch["adc_sha256"]
            or origin_intent.get("base_ref") != epoch.get("base_ref")
            or origin_intent.get("base_sha40") != epoch.get("base_sha40")
            or origin_intent.get("branch_ref") != epoch.get("branch_ref")):
        raise CurrentEpochError("execution epoch origin Intent does not match its Applied")
    pinned = _validate_pinned_rework_timestamps(github, issue_number, current, owner_id)
    pinned_rework_ids = pinned[0] if pinned is not None else None
    pinned_v3_ids = pinned[1] if pinned is not None else None
    active_id = epoch["applied_comment_id"]
    active_sha = epoch["applied_body_sha256"]
    # Only records newer than this immutable epoch origin can define its active
    # Phase generation. Every post-origin V3 Intent/Applied must form one exact pair.
    count = issue.get("comments")
    if type(count) is not int or count < 1:
        raise CurrentEpochError("current Issue comment count is unavailable")
    origin_id = epoch["applied_comment_id"]
    reached_origin = False
    rework_intents: list[tuple[int, dict[str, Any], str]] = []
    rework_applied: list[tuple[int, dict[str, Any], str]] = []
    recovery_intents: list[tuple[int, dict[str, Any], str]] = []
    recovery_applied: list[tuple[int, dict[str, Any], str]] = []
    exception_intents: list[tuple[int, dict[str, Any], str]] = []
    exception_applied: list[tuple[int, dict[str, Any], str]] = []
    scanned_ids: set[int] = set()
    previous_page_min: int | None = None
    for page in github.issue_comment_pages_newest(issue_number, count):
        if not isinstance(page, list):
            raise CurrentEpochError("current Issue comment page is malformed")
        page_ids = [row.get("id") if isinstance(row, dict) else None for row in page]
        if (any(type(identifier) is not int or identifier < 1 for identifier in page_ids)
                or page_ids != sorted(set(page_ids))):
            raise CurrentEpochError("current Issue comment page order or IDs are invalid")
        if previous_page_min is not None and page_ids and page_ids[-1] >= previous_page_min:
            raise CurrentEpochError("current Issue comment page order overlaps or regresses")
        if page_ids:
            previous_page_min = page_ids[0]
        for row in reversed(page):
            identifier = row["id"]
            if identifier in scanned_ids:
                raise CurrentEpochError("current Issue comment pages contain a duplicate ID")
            scanned_ids.add(identifier)
            if identifier == origin_id:
                if (row.get("body") != origin_row.get("body")
                        or row.get("created_at") != origin_row.get("created_at")
                        or row.get("updated_at") != origin_row.get("updated_at")):
                    raise CurrentEpochError("immutable epoch origin differs between direct and page reads")
                reached_origin = True
                break
            if identifier < origin_id:
                raise CurrentEpochError("current Issue comment ordering crossed the immutable epoch origin")
            body = row.get("body")
            if not isinstance(body, str):
                raise CurrentEpochError("current Issue comment body is malformed")
            candidate_kind = _rework_candidate_kind(body)
            if candidate_kind == "intent":
                if body.startswith("<!-- PASES_ISSUE_VERIFICATION_REWORK_INTENT_V2\n"):
                    if pinned_rework_ids is not None and identifier in pinned_rework_ids:
                        continue
                    raise CurrentEpochError("post-origin V2 Phase Intent is not pinned by the current ADC")
                if not body.startswith(f"<!-- {REWORK_INTENT}\n"):
                    raise CurrentEpochError("post-origin Phase Intent has an unsupported or malformed schema")
                data, _digest, direct = _carrier(
                    github, issue_number, identifier, REWORK_INTENT, None, owner_id,
                )
                if (row.get("body") != direct.get("body")
                        or row.get("created_at") != direct.get("created_at")
                        or row.get("updated_at") != direct.get("updated_at")
                        or not isinstance(direct.get("user"), dict)
                        or direct["user"].get("type") != "User"):
                    raise CurrentEpochError("current Phase Intent differs between direct and page reads")
                validate_rework_publication_window(data, direct, "created_at")
                if (not _repo_matches(data.get("repository"), github.repo)
                        or data.get("issue_number") != issue_number
                        or data.get("active_epoch_id") != epoch["epoch_id"]
                        or data.get("active_epoch_sha256") != digest
                        or data.get("branch_ref") != epoch["branch_ref"]):
                    raise CurrentEpochError("current Phase Intent does not bind the active epoch")
                rework_intents.append((identifier, data, _sha(direct["body"].encode("utf-8"))))
            elif candidate_kind == "applied":
                if body.startswith("<!-- PASES_ISSUE_VERIFICATION_REWORK_APPLIED_V2\n"):
                    if pinned_rework_ids is not None and identifier in pinned_rework_ids:
                        continue
                    raise CurrentEpochError("post-origin V2 Phase Applied is not pinned by the current ADC")
                if not body.startswith(f"<!-- {REWORK_APPLIED}\n"):
                    raise CurrentEpochError("post-origin Phase Applied has an unsupported or malformed schema")
                data, applied_digest, direct = _carrier(
                    github, issue_number, identifier, REWORK_APPLIED, None, owner_id,
                )
                if (row.get("body") != direct.get("body")
                        or row.get("created_at") != direct.get("created_at")
                        or row.get("updated_at") != direct.get("updated_at")
                        or not isinstance(direct.get("user"), dict)
                        or direct["user"].get("type") != "User"):
                    raise CurrentEpochError("current Phase Applied differs between direct and page reads")
                validate_rework_publication_window(data, direct, "applied_at")
                if (not _repo_matches(data.get("repository"), github.repo)
                        or data.get("issue_number") != issue_number
                        or data.get("active_epoch_id") != epoch["epoch_id"]
                        or data.get("active_epoch_sha256") != digest
                        or data.get("branch_ref") != epoch["branch_ref"]):
                    raise CurrentEpochError("current Phase Applied does not bind the active epoch")
                rework_applied.append((identifier, data, applied_digest))
            elif candidate_kind is not None:
                raise CurrentEpochError("post-origin Phase rework marker has an unsupported or malformed schema")
            recovery_kind = _recovery_candidate_kind(body)
            if recovery_kind == "intent":
                if not body.startswith(f"<!-- {RECOVERY_INTENT}\n"):
                    raise CurrentEpochError("post-origin Owner Recovery Intent has an unsupported schema")
                data, _digest, direct = _carrier(
                    github, issue_number, identifier, RECOVERY_INTENT, None, owner_id,
                )
                if (row.get("body") != direct.get("body")
                        or row.get("created_at") != direct.get("created_at")
                        or row.get("updated_at") != direct.get("updated_at")):
                    raise CurrentEpochError("Owner Recovery Intent differs between direct and page reads")
                _validate_recovery_publication(data, direct, "created_at")
                required = {
                    "schema", "operation", "operation_id", "plan_sha256", "scope_sha256",
                    "approval_scope_sha256",
                    "repository", "repository_id", "issue_number", "issue_id", "pr_number",
                    "pr_database_id", "pr_base_ref", "pr_base_sha40", "pr_association",
                    "pr_head_sha40", "branch_ref", "active_epoch_id",
                    "active_epoch_sha256", "adc_comment_id", "adc_sha256", "from_phase",
                    "to_phase", "labels_before", "labels_after", "allowed_paths", "blockers",
                    "prohibited_operations", "owner_decision_comment_id", "quality_status", "created_at",
                }
                operation_id = _compact_sha({
                    "schema": "PASES_OWNER_RECOVERY_OPERATION_V1",
                    "plan_sha256": data.get("plan_sha256"), "scope_sha256": data.get("scope_sha256"),
                    "issue_number": issue_number, "operation": data.get("operation"),
                }) if isinstance(data, dict) else ""
                if (set(data) != required or data.get("schema") != RECOVERY_INTENT
                        or data.get("operation") != "phase-reentry"
                        or not _repo_matches(data.get("repository"), github.repo)
                        or data.get("issue_number") != issue_number
                        or data.get("issue_id") != issue.get("id")
                        or data.get("repository_id") != metadata.get("id")
                        or data.get("active_epoch_id") != epoch["epoch_id"]
                        or data.get("active_epoch_sha256") != digest
                        or data.get("branch_ref") != epoch["branch_ref"]
                        or not isinstance(data.get("pr_number"), int) or data["pr_number"] < 1
                        or not isinstance(data.get("pr_database_id"), int) or data["pr_database_id"] < 1
                        or not isinstance(data.get("pr_base_ref"), str) or not data["pr_base_ref"]
                        or not isinstance(data.get("pr_base_sha40"), str)
                        or SHA40.fullmatch(data["pr_base_sha40"]) is None
                        or data.get("pr_association") not in {"auto_close", "deferred_close"}
                        or not isinstance(data.get("pr_head_sha40"), str)
                        or SHA40.fullmatch(data["pr_head_sha40"]) is None
                        or data.get("pr_head_sha40") == "0" * 40
                        or data.get("operation_id") != operation_id
                        or not isinstance(data.get("plan_sha256"), str)
                        or re.fullmatch(r"[0-9a-f]{64}", data["plan_sha256"]) is None
                        or not isinstance(data.get("scope_sha256"), str)
                        or re.fullmatch(r"[0-9a-f]{64}", data["scope_sha256"]) is None
                        or not isinstance(data.get("approval_scope_sha256"), str)
                        or SHA256.fullmatch(data["approval_scope_sha256"]) is None
                        or type(data.get("adc_comment_id")) is not int or data["adc_comment_id"] < 1
                        or not isinstance(data.get("adc_sha256"), str)
                        or SHA256.fullmatch(data["adc_sha256"]) is None
                        or type(data.get("owner_decision_comment_id")) is not int
                        or data.get("owner_decision_comment_id") < 1
                        or data.get("quality_status") != "NOT_RUN"):
                    raise CurrentEpochError("Owner Recovery Intent does not bind the active epoch and exact current ADC")
                before = data.get("labels_before")
                if (not isinstance(before, list) or not isinstance(data.get("labels_after"), list)
                        or not isinstance(data.get("allowed_paths"), list)
                        or data["allowed_paths"] != sorted(set(data["allowed_paths"]))
                        or any(not isinstance(path, str) or not path or path.startswith("/")
                               or "\\" in path or any(part in {"", ".", ".."}
                                                   for part in path.split("/"))
                               for path in data["allowed_paths"])
                        or not isinstance(data.get("blockers"), list) or not data["blockers"]
                        or any(not isinstance(value, str) or not value.strip() for value in data["blockers"])
                        or not isinstance(data.get("prohibited_operations"), list)
                        or any(not isinstance(value, str) or not value for value in data["prohibited_operations"])):
                    raise CurrentEpochError("Owner Recovery Intent limits and complete labels are malformed")
                _validate_recovery_labels(before, data["labels_after"],
                                          data.get("from_phase"), data.get("to_phase"))
                # Recorded ADC identity is immutable historical provenance; runtime authority
                # comes only from the current approved ADC pointer read above.
                _verify_recovery_owner_decision(github, issue_number, data, owner_id)
                try:
                    live_pr = github.pull_request(data["pr_number"])
                except GitHubError as exc:
                    raise CurrentEpochError("Owner Recovery PR identity cannot be read") from exc
                pr_head = live_pr.get("head") if isinstance(live_pr, dict) else None
                pr_base = live_pr.get("base") if isinstance(live_pr, dict) else None
                pr_head_repo = pr_head.get("repo") if isinstance(pr_head, dict) else None
                pr_base_repo = pr_base.get("repo") if isinstance(pr_base, dict) else None
                if (not isinstance(live_pr, dict) or live_pr.get("id") != data["pr_database_id"]
                        or not isinstance(pr_head_repo, dict)
                        or pr_head_repo.get("full_name", "").casefold() != github.repo.casefold()
                        or not isinstance(pr_base_repo, dict)
                        or pr_base_repo.get("full_name", "").casefold() != github.repo.casefold()):
                    raise CurrentEpochError("Owner Recovery PR database identity or repository changed")
                recovery_intents.append((identifier, data, _sha(direct["body"].encode("utf-8"))))
            elif recovery_kind == "applied":
                if not body.startswith(f"<!-- {RECOVERY_APPLIED}\n"):
                    raise CurrentEpochError("post-origin Owner Recovery Applied has an unsupported schema")
                data, applied_digest, direct = _carrier(
                    github, issue_number, identifier, RECOVERY_APPLIED, None, owner_id,
                )
                if (row.get("body") != direct.get("body")
                        or row.get("created_at") != direct.get("created_at")
                        or row.get("updated_at") != direct.get("updated_at")):
                    raise CurrentEpochError("Owner Recovery Applied differs between direct and page reads")
                _validate_recovery_publication(data, direct, "applied_at")
                required = {
                    "schema", "operation", "operation_id", "plan_sha256", "scope_sha256",
                    "approval_scope_sha256",
                    "repository", "repository_id", "issue_number", "issue_id", "pr_number",
                    "pr_database_id", "pr_base_ref", "pr_base_sha40", "pr_association",
                    "pr_head_sha40", "branch_ref", "active_epoch_id",
                    "active_epoch_sha256", "adc_comment_id", "adc_sha256", "intent_comment_id",
                    "intent_body_sha256", "from_phase", "to_phase", "labels_before", "labels_after",
                    "owner_decision_comment_id", "recovery_status", "verification_status",
                    "created_at", "applied_at",
                }
                if (set(data) != required or data.get("schema") != RECOVERY_APPLIED
                        or data.get("operation") != "phase-reentry"
                        or not _repo_matches(data.get("repository"), github.repo)
                        or data.get("issue_number") != issue_number
                        or data.get("issue_id") != issue.get("id")
                        or data.get("repository_id") != metadata.get("id")
                        or data.get("active_epoch_id") != epoch["epoch_id"]
                        or data.get("active_epoch_sha256") != digest
                        or data.get("branch_ref") != epoch["branch_ref"]
                        or not isinstance(data.get("pr_number"), int) or data["pr_number"] < 1
                        or not isinstance(data.get("pr_database_id"), int) or data["pr_database_id"] < 1
                        or not isinstance(data.get("pr_base_ref"), str) or not data["pr_base_ref"]
                        or not isinstance(data.get("pr_base_sha40"), str)
                        or SHA40.fullmatch(data["pr_base_sha40"]) is None
                        or data.get("pr_association") not in {"auto_close", "deferred_close"}
                        or not isinstance(data.get("pr_head_sha40"), str)
                        or SHA40.fullmatch(data["pr_head_sha40"]) is None
                        or not isinstance(data.get("operation_id"), str)
                        or re.fullmatch(r"[0-9a-f]{64}", data["operation_id"]) is None
                        or data.get("recovery_status") != "RECOVERY_AUTHORIZED"
                        or data.get("verification_status") != "NOT_RUN"
                        or type(data.get("intent_comment_id")) is not int or data["intent_comment_id"] < 1
                        or not isinstance(data.get("intent_body_sha256"), str)
                        or SHA256.fullmatch(data["intent_body_sha256"]) is None
                        or type(data.get("owner_decision_comment_id")) is not int
                        or data.get("owner_decision_comment_id") < 1):
                    raise CurrentEpochError("Owner Recovery Applied does not bind the active epoch and exact ADC")
                _validate_recovery_labels(data.get("labels_before"), data.get("labels_after"),
                                          data.get("from_phase"), data.get("to_phase"))
                recovery_applied.append((identifier, data, applied_digest))
            elif recovery_kind is not None:
                raise CurrentEpochError("post-origin Owner Recovery marker has an unsupported or malformed schema")
            exception_kind = _exception_candidate_kind(body)
            if exception_kind == "intent":
                if not body.startswith(f"<!-- {EXCEPTION_INTENT}\n"):
                    raise CurrentEpochError("post-origin Owner Exception Intent has an unsupported schema")
                data, _digest, direct = _carrier(
                    github, issue_number, identifier, EXCEPTION_INTENT, None, owner_id,
                )
                if (row.get("body") != direct.get("body")
                        or row.get("created_at") != direct.get("created_at")
                        or row.get("updated_at") != direct.get("updated_at")):
                    raise CurrentEpochError("Owner Exception Intent differs between direct and page reads")
                _validate_recovery_publication(data, direct, "created_at")
                required = {
                    "schema", "operation", "operation_id", "plan_sha256", "scope_sha256",
                    "approval_scope_sha256", "repository", "repository_id", "issue_number", "issue_id",
                    "pr_number", "pr_database_id", "pr_base_ref", "pr_base_sha40", "pr_association",
                    "pr_head_sha40", "branch_ref", "active_epoch_id", "active_epoch_sha256",
                    "adc_comment_id", "adc_sha256", "from_phase", "to_phase", "labels_before",
                    "labels_after", "gates", "reason", "residual_risks", "allowed_paths",
                    "pr_disposition", "follow_up", "expires_at", "exception_status",
                    "prohibited_operations", "owner_decision_comment_id", "quality_status", "created_at",
                }
                operation = data.get("operation") if isinstance(data, dict) else None
                operation_id = _compact_sha({
                    "schema": "PASES_OWNER_EXCEPTION_OPERATION_V1",
                    "plan_sha256": data.get("plan_sha256"), "scope_sha256": data.get("scope_sha256"),
                    "issue_number": issue_number, "operation": operation,
                }) if isinstance(data, dict) else ""
                expected_status = ("EXCEPTION_CONTINUED" if operation == "OWNER_EXCEPTION_CONTINUE"
                                   else "EXCEPTION_COMPLETED")
                pre = data.get("pre_pr_subject")
                if pre is not None:
                    required.add("pre_pr_subject")
                pr_valid = (
                    type(data.get("pr_number")) is int and data["pr_number"] > 0
                    and type(data.get("pr_database_id")) is int and data["pr_database_id"] > 0
                    and data.get("pr_association") in {"auto_close", "deferred_close"}
                    and isinstance(data.get("pr_head_sha40"), str)
                    and SHA40.fullmatch(data["pr_head_sha40"]) is not None
                ) if pre is None else (
                    operation == "OWNER_EXCEPTION_CONTINUE" and data.get("pr_number") is None
                    and data.get("pr_database_id") is None and data.get("pr_association") is None
                    and data.get("pr_head_sha40") is None and isinstance(pre, dict)
                    and set(pre) == {"base_ref", "base_sha40", "branch_ref", "head_sha40"}
                    and pre.get("base_ref") == data.get("pr_base_ref")
                    and pre.get("base_sha40") == data.get("pr_base_sha40")
                    and pre.get("branch_ref") == data.get("branch_ref")
                    and isinstance(pre.get("head_sha40"), str) and SHA40.fullmatch(pre["head_sha40"]) is not None
                )
                if (set(data) != required or data.get("schema") != EXCEPTION_INTENT
                        or operation not in {"OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE"}
                        or data.get("exception_status") != expected_status
                        or not _repo_matches(data.get("repository"), github.repo)
                        or data.get("issue_number") != issue_number
                        or data.get("issue_id") != issue.get("id")
                        or data.get("repository_id") != metadata.get("id")
                        or data.get("active_epoch_id") != epoch["epoch_id"]
                        or data.get("active_epoch_sha256") != digest
                        or data.get("branch_ref") != epoch["branch_ref"]
                        or not pr_valid
                        or not isinstance(data.get("pr_base_ref"), str) or not data["pr_base_ref"]
                        or not isinstance(data.get("pr_base_sha40"), str)
                        or SHA40.fullmatch(data["pr_base_sha40"]) is None
                        or data.get("operation_id") != operation_id
                        or not isinstance(data.get("plan_sha256"), str)
                        or SHA256.fullmatch(data["plan_sha256"]) is None
                        or not isinstance(data.get("scope_sha256"), str)
                        or SHA256.fullmatch(data["scope_sha256"]) is None
                        or not isinstance(data.get("approval_scope_sha256"), str)
                        or SHA256.fullmatch(data["approval_scope_sha256"]) is None
                        or type(data.get("adc_comment_id")) is not int
                        or data["adc_comment_id"] != current.pointer.comment_id
                        or data.get("adc_sha256") != current.contract.sha256
                        or type(data.get("owner_decision_comment_id")) is not int
                        or data["owner_decision_comment_id"] < 1
                        or data.get("quality_status") != "NOT_RUN"):
                    raise CurrentEpochError("Owner Exception Intent does not bind the active epoch and current ADC")
                for field in (("pr_base_ref", "pr_base_sha40") if pre is not None
                              else ("pr_head_sha40", "pr_base_ref", "pr_base_sha40")):
                    if not isinstance(data.get(field), str) or not data[field]:
                        raise CurrentEpochError("Owner Exception PR refs are incomplete")
                gates = data.get("gates")
                if (not isinstance(gates, dict)
                        or any(not isinstance(name, str) or not isinstance(value, dict)
                               or value.get("status") not in {"missing", "invalid", "conflicting",
                                                               "unavailable", "untrusted", "unmet", "verified"}
                               for name, value in gates.items())):
                    raise CurrentEpochError("Owner Exception gate observations are malformed")
                if (not isinstance(data.get("reason"), str) or not data["reason"].strip()
                        or not isinstance(data.get("residual_risks"), list)
                        or not data["residual_risks"]
                        or any(not isinstance(value, str) or not value.strip()
                               for value in data["residual_risks"])
                        or not isinstance(data.get("allowed_paths"), list)
                        or data["allowed_paths"] != sorted(set(data["allowed_paths"]))
                        or any(not isinstance(path, str) or not path or path.startswith("/")
                               or "\\" in path or any(part in {"", ".", ".."}
                                                   for part in path.split("/"))
                               for path in data["allowed_paths"])):
                    raise CurrentEpochError("Owner Exception reason, risks, or path limits are malformed")
                try:
                    before, after = tuple(data["labels_before"]), tuple(data["labels_after"])
                    source = Phase(data["from_phase"])
                    if operation == "OWNER_EXCEPTION_CONTINUE":
                        target = Phase(data["to_phase"])
                        if tuple(Phase).index(target) < tuple(Phase).index(source):
                            raise CurrentEpochError("Owner Exception cannot move Phase backwards")
                        _validate_recovery_labels(before, after, source.value, target.value)
                    elif (data.get("to_phase") is not None or before != after
                          or parse_phase_labels(before) is not source):
                        raise CurrentEpochError("Owner Exception completion must preserve Phase labels")
                except (TypeError, ValueError, PhaseError) as exc:
                    if isinstance(exc, CurrentEpochError):
                        raise
                    raise CurrentEpochError("Owner Exception phase labels are malformed") from exc
                if data.get("prohibited_operations") != [
                        "PR_MERGE", "RULESET_PLAN_APPLY", "ADMIN_AUTH", "SETUP_PR_MERGE",
                        "ACTIVATION_V2", "ISSUE_CLOSE", "RELEASE", "TAG_PUSH"]:
                    raise CurrentEpochError("Owner Exception prohibited operations are malformed")
                _strict_utc(data.get("expires_at"), "Owner Exception expiry")
                _strict_utc(data.get("created_at"), "Owner Exception created_at")
                _verify_exception_owner_decision(github, issue_number, data, owner_id)
                if pre is not None:
                    exception_intents.append((identifier, data, _sha(direct["body"].encode("utf-8"))))
                    continue
                try:
                    live_pr = github.pull_request(data["pr_number"])
                except GitHubError as exc:
                    raise CurrentEpochError("Owner Exception PR identity cannot be read") from exc
                pr_head = live_pr.get("head") if isinstance(live_pr, dict) else None
                pr_base = live_pr.get("base") if isinstance(live_pr, dict) else None
                pr_head_repo = pr_head.get("repo") if isinstance(pr_head, dict) else None
                pr_base_repo = pr_base.get("repo") if isinstance(pr_base, dict) else None
                if (not isinstance(live_pr, dict) or live_pr.get("id") != data["pr_database_id"]
                        or not isinstance(pr_head_repo, dict)
                        or not _repo_matches(pr_head_repo.get("full_name"), github.repo)
                        or not isinstance(pr_base_repo, dict)
                        or not _repo_matches(pr_base_repo.get("full_name"), github.repo)
                        or not isinstance(pr_head, dict) or pr_head.get("ref") != data["branch_ref"]
                        or not isinstance(pr_base, dict) or pr_base.get("ref") != data["pr_base_ref"]):
                    raise CurrentEpochError("Owner Exception PR database identity or refs changed")
                exception_intents.append((identifier, data, _sha(direct["body"].encode("utf-8"))))
            elif exception_kind == "applied":
                if not body.startswith(f"<!-- {EXCEPTION_APPLIED}\n"):
                    raise CurrentEpochError("post-origin Owner Exception Applied has an unsupported schema")
                data, applied_digest, direct = _carrier(
                    github, issue_number, identifier, EXCEPTION_APPLIED, None, owner_id,
                )
                if (row.get("body") != direct.get("body")
                        or row.get("created_at") != direct.get("created_at")
                        or row.get("updated_at") != direct.get("updated_at")):
                    raise CurrentEpochError("Owner Exception Applied differs between direct and page reads")
                _validate_recovery_publication(data, direct, "applied_at")
                required = {
                    "schema", "operation", "operation_id", "plan_sha256", "scope_sha256",
                    "approval_scope_sha256", "repository", "repository_id", "issue_number", "issue_id",
                    "pr_number", "pr_database_id", "pr_base_ref", "pr_base_sha40", "pr_association",
                    "pr_head_sha40", "branch_ref", "active_epoch_id", "active_epoch_sha256",
                    "adc_comment_id", "adc_sha256", "from_phase", "to_phase", "labels_before",
                    "labels_after", "gates", "reason", "residual_risks", "allowed_paths",
                    "pr_disposition", "follow_up", "expires_at", "exception_status",
                    "prohibited_operations", "owner_decision_comment_id", "intent_comment_id",
                    "intent_body_sha256", "quality_status", "created_at", "applied_at",
                }
                if "pre_pr_subject" in data:
                    required.add("pre_pr_subject")
                if (set(data) != required or data.get("schema") != EXCEPTION_APPLIED
                        or data.get("issue_number") != issue_number
                        or data.get("repository_id") != metadata.get("id")
                        or data.get("active_epoch_id") != epoch["epoch_id"]
                        or data.get("active_epoch_sha256") != digest
                        or data.get("branch_ref") != epoch["branch_ref"]
                        or data.get("exception_status") not in {"EXCEPTION_CONTINUED", "EXCEPTION_COMPLETED"}
                        or data.get("quality_status") != "NOT_RUN"
                        or type(data.get("intent_comment_id")) is not int or data["intent_comment_id"] < 1
                        or not isinstance(data.get("intent_body_sha256"), str)
                        or SHA256.fullmatch(data["intent_body_sha256"]) is None):
                    raise CurrentEpochError("Owner Exception Applied does not bind the active epoch and issue")
                exception_applied.append((identifier, data, applied_digest))
            elif exception_kind is not None:
                raise CurrentEpochError("post-origin Owner Exception marker has an unsupported or malformed schema")
        if reached_origin:
            break
    if not reached_origin:
        raise CurrentEpochError("immutable epoch origin was not found in current Issue comments")
    if len(rework_intents) > 1 or len(rework_applied) > 1:
        raise CurrentEpochError("post-origin Phase rework contains duplicate Intent or Applied records")
    if len(rework_intents) != len(rework_applied):
        raise CurrentEpochError("post-origin Phase rework has an unmatched Intent or Applied record")
    if rework_intents:
        intent_id, intent_data, intent_sha = rework_intents[0]
        applied_id, applied_data, applied_sha = rework_applied[0]
        if (intent_id >= applied_id
                or applied_data.get("intent_comment_id") != intent_id
                or applied_data.get("intent_body_sha256") != intent_sha
                or any(intent_data.get(key) != applied_data.get(key)
                       for key in ("repository", "issue_number", "active_epoch_id",
                                   "active_epoch_sha256", "branch_ref", "adc_comment_id", "adc_sha256"))):
            raise CurrentEpochError("post-origin Phase Intent/Applied order or Intent digest is mismatched")
        active_id, active_sha = applied_id, applied_sha
    # Collection scans newest-first. Sort before validating pairs so a single
    # in-flight operation can only be the newest trailing Intent; it must not
    # shift pairwise comparisons for already completed operations.
    recovery_intents.sort(key=lambda row: row[0])
    recovery_applied.sort(key=lambda row: row[0])
    pending_recovery: tuple[int, dict[str, Any], str] | None = None
    if len(recovery_intents) != len(recovery_applied):
        if (allow_pending_recovery_operation_id is None
                or len(recovery_intents) != len(recovery_applied) + 1):
            raise CurrentEpochError("post-origin Owner Recovery has an unmatched Intent or Applied record")
        pending_recovery = recovery_intents[-1]
        if pending_recovery[1].get("operation_id") != allow_pending_recovery_operation_id:
            raise CurrentEpochError("unmatched Owner Recovery Intent is not this exact pending operation")
        recovery_intents = recovery_intents[:-1]
    if recovery_intents:
        operation_ids = [intent[1].get("operation_id") for intent in recovery_intents]
        if len(operation_ids) != len(set(operation_ids)):
            raise CurrentEpochError("post-origin Owner Recovery replays an operation ID")
        previous_recovery_id = 0
        for (intent_id, intent_data, intent_sha), (applied_id, applied_data, applied_sha) in zip(
                recovery_intents, recovery_applied):
            if (intent_id <= previous_recovery_id or intent_id >= applied_id
                    or applied_data.get("operation_id") != intent_data.get("operation_id")
                    or applied_data.get("intent_comment_id") != intent_id
                    or applied_data.get("intent_body_sha256") != intent_sha
                    or any(intent_data.get(key) != applied_data.get(key)
                           for key in ("operation", "operation_id", "plan_sha256", "scope_sha256",
                                       "approval_scope_sha256",
                                       "repository", "repository_id", "issue_number", "issue_id",
                                       "pr_number", "pr_database_id", "pr_base_ref", "pr_base_sha40",
                                       "pr_association", "pr_head_sha40", "branch_ref",
                                       "active_epoch_id", "active_epoch_sha256", "adc_comment_id",
                                       "adc_sha256", "from_phase", "to_phase", "labels_before",
                                       "labels_after", "owner_decision_comment_id"))):
                raise CurrentEpochError("Owner Recovery Intent/Applied order, digest, or subject is mismatched")
            previous_recovery_id = applied_id
            if applied_id > active_id:
                active_id, active_sha = applied_id, applied_sha
    if pending_recovery is not None and pending_recovery[0] <= active_id:
        raise CurrentEpochError("pending Owner Recovery Intent does not follow the active root")
    exception_intents.sort(key=lambda row: row[0])
    exception_applied.sort(key=lambda row: row[0])
    pending_exception: tuple[int, dict[str, Any], str] | None = None
    if len(exception_intents) != len(exception_applied):
        if (allow_pending_exception_operation_id is None
                or len(exception_intents) != len(exception_applied) + 1):
            raise CurrentEpochError("post-origin Owner Exception has an unmatched Intent or Applied record")
        pending_exception = exception_intents[-1]
        _verify_exception_live_refs(root, github, pending_exception[1], applied=False,
                                    execution_epoch=ActiveExecutionEpoch(
                                        epoch, current.pointer.comment_id, current.pointer.sha256,
                                        epoch["applied_comment_id"], epoch["applied_body_sha256"],
                                    ).validate())
        if pending_exception[1].get("operation_id") != allow_pending_exception_operation_id:
            raise CurrentEpochError("unmatched Owner Exception Intent is not this exact pending operation")
        exception_intents = exception_intents[:-1]
    if exception_intents:
        operation_ids = [intent[1].get("operation_id") for intent in exception_intents]
        if len(operation_ids) != len(set(operation_ids)):
            raise CurrentEpochError("post-origin Owner Exception replays an operation ID")
        previous_exception_id = 0
        common_fields = (
            "operation", "operation_id", "plan_sha256", "scope_sha256", "approval_scope_sha256",
            "repository", "repository_id", "issue_number", "issue_id", "pr_number",
            "pr_database_id", "pr_base_ref", "pr_base_sha40", "pr_association",
            "pr_head_sha40", "branch_ref", "active_epoch_id", "active_epoch_sha256",
            "adc_comment_id", "adc_sha256", "from_phase", "to_phase", "labels_before",
            "labels_after", "gates", "reason", "residual_risks", "allowed_paths",
            "pr_disposition", "follow_up", "expires_at", "exception_status",
            "prohibited_operations", "owner_decision_comment_id", "quality_status", "created_at",
        )
        for (intent_id, intent_data, intent_sha), (applied_id, applied_data, applied_sha) in zip(
                exception_intents, exception_applied):
            if (intent_id <= previous_exception_id or intent_id >= applied_id
                    or applied_data.get("operation_id") != intent_data.get("operation_id")
                    or applied_data.get("intent_comment_id") != intent_id
                    or applied_data.get("intent_body_sha256") != intent_sha
                        or intent_data.get("pre_pr_subject") != applied_data.get("pre_pr_subject")
                    or any(intent_data.get(key) != applied_data.get(key) for key in common_fields)):
                raise CurrentEpochError("Owner Exception Intent/Applied order, digest, or subject is mismatched")
            _verify_exception_live_refs(root, github, intent_data, applied=True,
                                        execution_epoch=ActiveExecutionEpoch(
                                            epoch, current.pointer.comment_id, current.pointer.sha256,
                                            epoch["applied_comment_id"], epoch["applied_body_sha256"],
                                        ).validate())
            previous_exception_id = applied_id
            if (applied_data.get("exception_status") == "EXCEPTION_CONTINUED"
                    and applied_id > active_id):
                active_id, active_sha = applied_id, applied_sha
    if pending_exception is not None and pending_exception[0] <= active_id:
        raise CurrentEpochError("pending Owner Exception Intent does not follow the active root")
    _verify_latest_exception_paths(root, exception_applied)
    if pinned_rework_ids is not None:
        v3_ids = {identifier for identifier, _data, _sha_value in rework_intents + rework_applied}
        if v3_ids != pinned_v3_ids:
            raise CurrentEpochError("current ADC-pinned V3 Phase pair differs from the active generation")
    # The newest-first window can shift as comments arrive; never return a
    # potentially stale generation selected from a changed pagination count.
    if github.issue(issue_number).get("comments") != count:
        raise CurrentEpochError("current Issue comment count changed during epoch lookup")
    refreshed = verify_adc(github, issue_number)
    if (refreshed.pointer != current.pointer
            or refreshed.contract.sha256 != current.contract.sha256
            or refreshed.pointer.state != current.pointer.state):
        raise CurrentEpochError("current ADC pointer changed during epoch lookup")
    return ActiveExecutionEpoch(
        epoch, current.pointer.comment_id, current.pointer.sha256, active_id, active_sha,
    ).validate()
