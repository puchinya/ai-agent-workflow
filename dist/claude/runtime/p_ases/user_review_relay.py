"""Verify User Review decision carriers from V1 through standard-host V5.

V1 remains delegated relay evidence. V2 is owner-local TTY evidence and does
not claim a ChatGPT signature. V3 records the existing Issue #63 chat-confirmed
route; V4 records the operator-reported standard-host route for ordinary
Issues. V5 records a separate operator-reported CHANGES_REQUESTED rework
decision. None is a signed chat-host attestation.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Mapping

from .verification_reads import verified_reads

USER_REVIEW_DECISION_SCHEMA = "PASES_USER_REVIEW_DECISION_V1"
USER_REVIEW_DECISION_SCHEMA_V2 = "PASES_USER_REVIEW_DECISION_V2"
USER_REVIEW_DECISION_SCHEMA_V3 = "PASES_USER_REVIEW_DECISION_V3"
USER_REVIEW_DECISION_SCHEMA_V4 = "PASES_USER_REVIEW_DECISION_V4"
USER_REVIEW_DECISION_SCHEMA_V5 = "PASES_USER_REVIEW_DECISION_V5"
USER_REVIEW_REWORK_RECOVERY_SCHEMA_V1 = "PASES_USER_REVIEW_REWORK_RECOVERY_V1"
FIELDS_V1 = frozenset({
    "schema", "repository", "issue_number", "pr_number", "decision",
    "owner_id", "review_session_id", "readiness_sha256", "adc_sha256",
    "pr_head_sha40", "evidence_channel", "predecessor_comment_id",
})
FIELDS_V2 = FIELDS_V1 | {"feedback_sha256", "plan_sha256"}
FIELDS_V3 = FIELDS_V2 | {"approval_scope_sha256"}
FIELDS_V4 = FIELDS_V3
FIELDS_V5 = FIELDS_V3 | {
    "session_adc_comment_id", "session_adc_sha256", "session_pr_head_sha40", "current_adc_comment_id",
    "current_adc_sha256", "source_head_sha40", "remediation_targets",
    "remediation_scope_sha256", "bootstrap",
}
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
SHA40 = re.compile(r"[0-9a-f]{40}\Z")
USER_REVIEW_SCHEMA_PREFIX = "PASES_USER_REVIEW_DECISION_"
USER_REVIEW_RECOVERY_SCHEMA_PREFIX = "PASES_USER_REVIEW_REWORK_RECOVERY_"
RECOVERY_FIELDS_V1 = frozenset({
    "schema", "repository", "issue_number", "pr_number", "decision", "owner_id",
    "review_session_sha256", "readiness_sha256", "session_adc_comment_id",
    "session_adc_sha256", "session_pr_head_sha40", "feedback_sha256",
    "original_plan_sha256", "original_approval_scope_sha256", "original_source_head_sha40",
    "original_v5_comment_id", "original_v5_body_sha256", "original_v5_owner_id",
    "original_v5_created_at", "original_v5_updated_at", "current_adc_comment_id",
    "current_adc_sha256", "remote_pr_head_sha40", "source_head_sha40",
    "source_paths", "source_paths_sha256", "recovery_plan_sha256",
    "recovery_scope_sha256", "evidence_channel", "predecessor_comment_id",
})


class UserReviewRelayError(ValueError):
    """Incomplete or contradictory dedicated User Review evidence."""


def _positive(value: Any) -> bool:
    return type(value) is int and value > 0


def _field(value: Any, key: str) -> Any:
    return value.get(key) if isinstance(value, dict) else getattr(value, key, None)


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _unique(items: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in items:
        if k in out:
            raise UserReviewRelayError("duplicate dedicated approval field")
        out[k] = v
    return out


def _timestamp(value: Any) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        raise UserReviewRelayError("approval timestamp is absent or not UTC")
    try:
        t = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise UserReviewRelayError("approval timestamp is malformed") from exc
    if t.utcoffset() != timezone.utc.utcoffset(t):
        raise UserReviewRelayError("approval timestamp is not UTC")
    return t


def parse_user_review_decision(body: Any) -> dict[str, Any]:
    if not isinstance(body, str):
        raise UserReviewRelayError("dedicated review record must be text")
    try:
        payload = json.loads(body, object_pairs_hook=_unique)
    except (ValueError, TypeError) as exc:
        raise UserReviewRelayError("invalid dedicated review JSON") from exc
    schema = payload.get("schema") if isinstance(payload, dict) else None
    if schema == USER_REVIEW_DECISION_SCHEMA:
        fields, channel = FIELDS_V1, "delegated_github_relay"
    elif schema == USER_REVIEW_DECISION_SCHEMA_V2:
        fields, channel = FIELDS_V2, "owner_local_tty_v1"
    elif schema == USER_REVIEW_DECISION_SCHEMA_V3:
        fields, channel = FIELDS_V3, "chat_confirmed_gh_v1"
    elif schema == USER_REVIEW_DECISION_SCHEMA_V4:
        fields, channel = FIELDS_V4, "operator_reported_cli_v1"
    elif schema == USER_REVIEW_DECISION_SCHEMA_V5:
        fields, channel = FIELDS_V5, "operator_reported_cli_v1"
    else:
        raise UserReviewRelayError("unknown dedicated User Review schema")
    if not isinstance(payload, dict) or set(payload) != fields or _canonical(payload) != body:
        raise UserReviewRelayError("dedicated review fields or canonical bytes differ")
    expected_decision = ("CHANGES_REQUESTED" if schema == USER_REVIEW_DECISION_SCHEMA_V5 else "APPROVED")
    if (payload["schema"] not in {USER_REVIEW_DECISION_SCHEMA, USER_REVIEW_DECISION_SCHEMA_V2,
                                   USER_REVIEW_DECISION_SCHEMA_V3, USER_REVIEW_DECISION_SCHEMA_V4,
                                   USER_REVIEW_DECISION_SCHEMA_V5}
            or payload["decision"] != expected_decision
            or payload["evidence_channel"] != channel
            or not isinstance(payload["repository"], str)
            or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", payload["repository"])
            or not all(_positive(payload[x]) for x in ("issue_number", "pr_number", "owner_id"))
            or not all(isinstance(payload[x], str) and SHA256.fullmatch(payload[x])
                       for x in ("review_session_id", "readiness_sha256", "adc_sha256"))
            or not isinstance(payload["pr_head_sha40"], str)
            or not SHA40.fullmatch(payload["pr_head_sha40"])
            or (payload["predecessor_comment_id"] is not None
                and not _positive(payload["predecessor_comment_id"]))):
        raise UserReviewRelayError("invalid review-decision subject, owner, or schema")
    if schema == USER_REVIEW_DECISION_SCHEMA_V4 and payload["issue_number"] in {57, 63}:
        raise UserReviewRelayError("standard-host V4 User Review is restricted to ordinary Issues")
    if schema in {USER_REVIEW_DECISION_SCHEMA_V2, USER_REVIEW_DECISION_SCHEMA_V3,
                  USER_REVIEW_DECISION_SCHEMA_V4, USER_REVIEW_DECISION_SCHEMA_V5} and not all(
            isinstance(payload[key], str) and SHA256.fullmatch(payload[key])
            for key in ("feedback_sha256", "plan_sha256")):
        raise UserReviewRelayError("owner-local User Review plan/feedback digest is invalid")
    if schema in {USER_REVIEW_DECISION_SCHEMA_V3, USER_REVIEW_DECISION_SCHEMA_V4,
                  USER_REVIEW_DECISION_SCHEMA_V5} and (
            not isinstance(payload["approval_scope_sha256"], str)
            or not SHA256.fullmatch(payload["approval_scope_sha256"])):
        raise UserReviewRelayError("owner User Review scope digest is invalid")
    if schema == USER_REVIEW_DECISION_SCHEMA_V5:
        targets = payload["remediation_targets"]
        if (payload["issue_number"] in {57, 63}
                or payload["adc_sha256"] != payload["session_adc_sha256"]
                or payload["pr_head_sha40"] != payload["session_pr_head_sha40"]
                or not all(isinstance(payload[key], str) and SHA256.fullmatch(payload[key])
                           for key in ("session_adc_sha256", "current_adc_sha256",
                                       "remediation_scope_sha256"))
                or not _positive(payload["session_adc_comment_id"])
                or not _positive(payload["current_adc_comment_id"])
                or not isinstance(payload["session_pr_head_sha40"], str)
                or not SHA40.fullmatch(payload["session_pr_head_sha40"])
                or not isinstance(payload["source_head_sha40"], str)
                or not SHA40.fullmatch(payload["source_head_sha40"])
                or type(payload["bootstrap"]) is not bool
                or not isinstance(targets, list) or not targets
                or any(not isinstance(item, str) or not item for item in targets)
                or targets != sorted(set(targets))):
            raise UserReviewRelayError("V5 User Review rework subject is invalid")
    return payload


def has_user_review_decision_marker(body: Any) -> bool:
    """Return true only for JSON carrier-shaped data with a decision schema.

    Contract prose can mention schema names. A carrier is the canonical JSON
    object whose top-level ``schema`` identifies the record; incidental text
    elsewhere in a comment is not an approval record.
    """
    return _user_review_decision_marker(body) is not None


def has_user_review_rework_recovery_marker(body: Any) -> bool:
    return _user_review_rework_recovery_marker(body) is not None


def _malformed_json_contains_marker(body: str, prefix: str) -> bool:
    # A broken object cannot be decoded as JSON. Recognize ASCII Unicode escapes
    # before checking its reserved marker, including truncated or duplicate keys.
    decoded = re.sub(r"\\u([0-9a-fA-F]{4})", lambda match: chr(int(match[1], 16)), body)
    return prefix in decoded


def _user_review_decision_marker(body: Any) -> str | None:
    if not isinstance(body, str) or not body.lstrip().startswith("{"):
        return None
    try:
        payload = json.loads(body, object_pairs_hook=_unique)
    except (ValueError, TypeError):
        # Malformed JSON that presents itself as a decision carrier remains a
        # blocker; ordinary prose containing the same text is ignored.
        return ("PASES_USER_REVIEW_DECISION_MALFORMED"
                if _malformed_json_contains_marker(body, USER_REVIEW_SCHEMA_PREFIX) else None)
    if not isinstance(payload, dict):
        return None
    schema = payload.get("schema")
    return schema if isinstance(schema, str) and schema.startswith(USER_REVIEW_SCHEMA_PREFIX) else None


def _user_review_rework_recovery_marker(body: Any) -> str | None:
    if not isinstance(body, str) or not body.lstrip().startswith("{"):
        return None
    try:
        payload = json.loads(body, object_pairs_hook=_unique)
    except (ValueError, TypeError):
        return ("PASES_USER_REVIEW_REWORK_RECOVERY_MALFORMED"
                if _malformed_json_contains_marker(body, USER_REVIEW_RECOVERY_SCHEMA_PREFIX) else None)
    if not isinstance(payload, dict):
        return None
    schema = payload.get("schema")
    return schema if isinstance(schema, str) and schema.startswith(USER_REVIEW_RECOVERY_SCHEMA_PREFIX) else None


@dataclass(frozen=True)
class UserReviewReworkRecoveryRecord:
    comment_id: int
    body_sha256: str
    owner_id: int
    created_at: str
    predecessor_comment_id: int
    recovery_plan_sha256: str
    recovery_scope_sha256: str
    original_v5_comment_id: int


def parse_user_review_rework_recovery(body: Any) -> dict[str, Any]:
    if not isinstance(body, str):
        raise UserReviewRelayError("recovery carrier must be text")
    try:
        payload = json.loads(body, object_pairs_hook=_unique)
    except (ValueError, TypeError) as exc:
        raise UserReviewRelayError("invalid recovery carrier JSON") from exc
    if (not isinstance(payload, dict) or set(payload) != RECOVERY_FIELDS_V1
            or payload.get("schema") != USER_REVIEW_REWORK_RECOVERY_SCHEMA_V1
            or _canonical(payload) != body):
        raise UserReviewRelayError("recovery carrier fields or canonical bytes differ")
    paths = payload.get("source_paths")
    if (payload.get("decision") != "RECOVERY_AUTHORIZED"
            or payload.get("evidence_channel") != "operator_reported_cli_v1"
            or payload.get("repository") != "puchinya/ai-agent-workflow"
            or payload.get("issue_number") != 81 or payload.get("pr_number") != 82
            or not _positive(payload.get("owner_id"))
            or not all(isinstance(payload.get(key), str) and SHA256.fullmatch(payload[key])
                       for key in (
                           "review_session_sha256", "readiness_sha256", "session_adc_sha256",
                           "feedback_sha256", "original_plan_sha256", "original_approval_scope_sha256",
                           "original_v5_body_sha256", "current_adc_sha256", "source_paths_sha256",
                           "recovery_plan_sha256", "recovery_scope_sha256",
                       ))
            or not all(_positive(payload.get(key)) for key in (
                "session_adc_comment_id", "original_v5_comment_id", "original_v5_owner_id",
                "current_adc_comment_id", "predecessor_comment_id",
            ))
            or not isinstance(payload.get("original_source_head_sha40"), str)
            or not SHA40.fullmatch(payload["original_source_head_sha40"])
            or not isinstance(payload.get("session_pr_head_sha40"), str)
            or not SHA40.fullmatch(payload["session_pr_head_sha40"])
            or not isinstance(payload.get("remote_pr_head_sha40"), str)
            or not SHA40.fullmatch(payload["remote_pr_head_sha40"])
            or not isinstance(payload.get("source_head_sha40"), str)
            or not SHA40.fullmatch(payload["source_head_sha40"])
            or not isinstance(paths, list) or not paths
            or any(not isinstance(path, str) or not path or path.startswith("/")
                   or ".." in path.split("/") for path in paths)
            or paths != sorted(set(paths))
            or not isinstance(payload.get("original_v5_created_at"), str)
            or not isinstance(payload.get("original_v5_updated_at"), str)
            or payload["original_v5_created_at"] != payload["original_v5_updated_at"]):
        raise UserReviewRelayError("recovery carrier subject, owner, scope, or decision is invalid")
    _timestamp(payload["original_v5_created_at"])
    return payload


def user_review_rework_recovery_body(*, plan: Mapping[str, Any],
                                     original_v5: UserReviewRelayChangeRequest,
                                     predecessor_comment_id: int) -> str:
    details = plan.get("details") if isinstance(plan, Mapping) else None
    if (not isinstance(details, Mapping) or plan.get("operation") != "USER_REVIEW_REWORK_RECOVERY"
            or not isinstance(original_v5, UserReviewRelayChangeRequest)
            or not _positive(predecessor_comment_id)):
        raise UserReviewRelayError("recovery writer requires one exact recovery plan and original V5")
    payload = {
        "schema": USER_REVIEW_REWORK_RECOVERY_SCHEMA_V1,
        "repository": plan["repository"], "issue_number": plan["issue_number"],
        "pr_number": plan["pr_number"], "decision": "RECOVERY_AUTHORIZED",
        "owner_id": plan["owner_id"],
        "review_session_sha256": details["review_session_sha256"],
        "readiness_sha256": details["readiness_sha256"],
        "session_adc_comment_id": details["session_adc_comment_id"],
        "session_adc_sha256": details["session_adc_sha256"],
        "session_pr_head_sha40": details["session_pr_head_sha40"],
        "feedback_sha256": details["feedback_sha256"],
        "original_plan_sha256": details["original_plan_sha256"],
        "original_approval_scope_sha256": details["original_approval_scope_sha256"],
        "original_source_head_sha40": details["original_source_head_sha40"],
        "original_v5_comment_id": original_v5.comment_id,
        "original_v5_body_sha256": original_v5.body_sha256,
        "original_v5_owner_id": original_v5.owner_id,
        "original_v5_created_at": original_v5.created_at,
        "original_v5_updated_at": original_v5.created_at,
        "current_adc_comment_id": details["current_adc_comment_id"],
        "current_adc_sha256": details["current_adc_sha256"],
        "remote_pr_head_sha40": details["remote_pr_head_sha40"],
        "source_head_sha40": details["source_head_sha40"],
        "source_paths": details["source_paths"],
        "source_paths_sha256": details["source_paths_sha256"],
        "recovery_plan_sha256": plan["plan_sha256"],
        "recovery_scope_sha256": plan["approval_scope_sha256"],
        "evidence_channel": "operator_reported_cli_v1",
        "predecessor_comment_id": predecessor_comment_id,
    }
    body = _canonical(payload)
    parse_user_review_rework_recovery(body)
    return body


def verify_user_review_rework_recovery_history(
    history: UserReviewDecisionHistory, *, plan: Mapping[str, Any],
    original_plan: Mapping[str, Any], session: Any, readiness: Any,
    verifier_id: int, original_v5: UserReviewRelayChangeRequest,
    allow_absent: bool = False,
) -> UserReviewReworkRecoveryRecord | None:
    if (not isinstance(history, UserReviewDecisionHistory) or history.pagination_complete is not True
            or plan.get("operation") != "USER_REVIEW_REWORK_RECOVERY"
            or original_plan.get("operation") != "USER_REVIEW_REWORK"):
        raise UserReviewRelayError("complete exact V5 and recovery plans are required")
    details = plan.get("details")
    if not isinstance(details, Mapping):
        raise UserReviewRelayError("recovery plan details are unavailable")
    old_details = original_plan.get("details")
    if (not isinstance(old_details, Mapping)
            or plan.get("repository") != original_plan.get("repository")
            or plan.get("issue_number") != original_plan.get("issue_number")
            or plan.get("pr_number") != original_plan.get("pr_number")
            or details.get("original_plan_sha256") != original_plan.get("plan_sha256")
            or details.get("original_approval_scope_sha256") != original_plan.get("approval_scope_sha256")
            or details.get("original_source_head_sha40") != original_plan.get("source_head_sha40")
            or details.get("review_session_sha256") != session.sha256
            or details.get("readiness_sha256") != getattr(readiness, "sha256", None)
            or details.get("session_adc_comment_id") != old_details.get("session_adc_comment_id")
            or details.get("session_adc_sha256") != old_details.get("session_adc_sha256")
            or details.get("session_pr_head_sha40") != old_details.get("session_pr_head_sha40")
            or details.get("feedback_sha256") != old_details.get("feedback_sha256")
            or original_v5.comment_id != details.get("original_v5_comment_id")
            or original_v5.body_sha256 != details.get("original_v5_body_sha256")
            or original_v5.owner_id != details.get("original_v5_owner_id")
            or original_v5.created_at != details.get("original_v5_created_at")
            or details.get("original_v5_updated_at") != details.get("original_v5_created_at")
            or original_v5.review_session_sha256 != details.get("review_session_sha256")
            or original_v5.feedback_sha256 != details.get("feedback_sha256")
            or original_v5.plan_sha256 != original_plan.get("plan_sha256")
            or original_v5.approval_scope_sha256 != original_plan.get("approval_scope_sha256")
            or original_v5.session_adc_comment_id != details.get("session_adc_comment_id")
            or original_v5.session_adc_sha256 != details.get("session_adc_sha256")
            or original_v5.session_pr_head_sha40 != details.get("session_pr_head_sha40")):
        raise UserReviewRelayError("recovery plan does not bind the exact original plan and V5 identity")
    # The existing verifier checks the entire V1-V5 chain and proves the
    # original V5 is the terminal User Review event. Recovery is a separate
    # marker and is deliberately omitted from that approval/change-request chain.
    verified_v5 = verify_user_review_rework_history(
        history, repository=plan["repository"], owner_id=plan["owner_id"],
        verifier_id=verifier_id, session=session, readiness=readiness, plan=original_plan,
    )
    if verified_v5 != original_v5:
        raise UserReviewRelayError("original V5 changed while verifying recovery")
    recovery_rows: list[tuple[int, dict[str, Any], tuple[Any, ...]]] = []
    for row in history.listed_comments:
        body = _field(row, "body")
        marker = _user_review_rework_recovery_marker(body)
        if marker is None:
            continue
        if marker != USER_REVIEW_REWORK_RECOVERY_SCHEMA_V1:
            raise UserReviewRelayError("unknown or malformed User Review recovery marker")
        payload = parse_user_review_rework_recovery(body)
        identity = _identity(row, plan["repository"], plan["issue_number"], plan["owner_id"])
        before = history.direct_before.get(identity[0])
        after = history.direct_after.get(identity[0])
        if (before is None or after is None
                or _identity(before, plan["repository"], plan["issue_number"], plan["owner_id"]) != identity
                or _identity(after, plan["repository"], plan["issue_number"], plan["owner_id"]) != identity):
            raise UserReviewRelayError("recovery carrier direct/list/direct readback disagrees")
        recovery_rows.append((identity[0], payload, identity))
    if not recovery_rows and allow_absent:
        return None
    if len(recovery_rows) != 1:
        raise UserReviewRelayError("exact recovery carrier is missing, duplicated, or replayed")
    comment_id, payload, identity = recovery_rows[0]
    expected_body = user_review_rework_recovery_body(
        plan=plan, original_v5=verified_v5, predecessor_comment_id=verified_v5.comment_id,
    )
    recovery_ids = [
        _field(row, "id") for row in history.listed_comments
        if has_user_review_decision_marker(_field(row, "body"))
        or has_user_review_rework_recovery_marker(_field(row, "body"))
    ]
    if (identity[1] != expected_body or comment_id <= verified_v5.comment_id
            or recovery_ids != sorted(set(recovery_ids)) or recovery_ids[-1] != comment_id
            or payload.get("predecessor_comment_id") != verified_v5.comment_id
            or _timestamp(identity[2]) <= _timestamp(verified_v5.created_at)):
        raise UserReviewRelayError("recovery carrier does not append the exact original V5 and approved plan")
    return UserReviewReworkRecoveryRecord(
        comment_id=comment_id, body_sha256=hashlib.sha256(identity[1].encode("utf-8")).hexdigest(),
        owner_id=plan["owner_id"], created_at=identity[2],
        predecessor_comment_id=verified_v5.comment_id,
        recovery_plan_sha256=plan["plan_sha256"],
        recovery_scope_sha256=plan["approval_scope_sha256"],
        original_v5_comment_id=verified_v5.comment_id,
    )


def _user_review_carrier_rows(github: Any, rows: Any, owner_id: int) -> list[Any]:
    """Verify publisher authority before interpreting any reserved carrier body."""
    from .adc import ADCError, _comment_carrier_role
    from .github import GitHubError

    cache: dict[str, tuple[int, str | None]] = {}
    selected = []
    for row in rows:
        body = _field(row, "body")
        if not isinstance(body, str) or not body.lstrip().startswith("{"):
            continue
        try:
            role = _comment_carrier_role(github, {"user": _field(row, "user")}, owner_id, cache)
        except (ADCError, GitHubError, AttributeError) as exc:
            raise UserReviewRelayError("cannot verify User Review carrier author permission") from exc
        if role is not None and (has_user_review_decision_marker(body)
                                 or has_user_review_rework_recovery_marker(body)):
            selected.append(row)
    return selected


@verified_reads
def _read_user_review_history(github: Any, issue_number: int, owner_id: int) -> UserReviewDecisionHistory:
    first = _user_review_carrier_rows(github, github.issue_comments(issue_number), owner_id)
    ids = [_field(row, "id") for row in first]
    if (any(not _positive(comment_id) for comment_id in ids)
            or ids != sorted(set(ids))):
        raise UserReviewRelayError("dedicated User Review carrier IDs are invalid or nonmonotonic")
    before = {comment_id: github.issue_comment(issue_number, comment_id) for comment_id in ids}
    listed = _user_review_carrier_rows(github, github.issue_comments(issue_number), owner_id)
    listed_ids = [_field(row, "id") for row in listed]
    if listed_ids != ids:
        raise UserReviewRelayError("complete User Review history changed during direct/list/direct readback")
    after = {comment_id: github.issue_comment(issue_number, comment_id) for comment_id in ids}
    return UserReviewDecisionHistory(tuple(listed), before, after, True)


def publish_operator_reported_user_review_rework_recovery(
    github: Any, *, plan: Mapping[str, Any], original_plan: Mapping[str, Any],
    session: Any, readiness: Any, verifier_id: int,
    original_v5: UserReviewRelayChangeRequest,
) -> UserReviewReworkRecoveryRecord:
    """Append one dedicated recovery carrier; an ambiguous POST is read-only reconciled."""
    if (not isinstance(plan, Mapping) or plan.get("operation") != "USER_REVIEW_REWORK_RECOVERY"
            or not isinstance(original_v5, UserReviewRelayChangeRequest)):
        raise UserReviewRelayError("recovery writer requires one exact approved plan and original V5")
    history = _read_user_review_history(github, plan["issue_number"], plan["owner_id"])
    if verify_user_review_rework_recovery_history(
            history, plan=plan, original_plan=original_plan, session=session,
            readiness=readiness, verifier_id=verifier_id, original_v5=original_v5,
            allow_absent=True) is not None:
        raise UserReviewRelayError("recovery plan already has a decision; no second POST is permitted")
    rows = _history_rows(
        history, plan["repository"], plan["issue_number"], plan["pr_number"], plan["owner_id"],
    )
    if not rows or rows[-1][0] != original_v5.comment_id:
        raise UserReviewRelayError("original V5 is no longer the terminal User Review carrier")
    body = user_review_rework_recovery_body(
        plan=plan, original_v5=original_v5, predecessor_comment_id=original_v5.comment_id,
    )
    write_error: Exception | None = None
    try:
        github.create_issue_comment(plan["issue_number"], body)
    except Exception as exc:
        write_error = exc
    try:
        record = verify_user_review_rework_recovery_history(
            _read_user_review_history(github, plan["issue_number"], plan["owner_id"]), plan=plan,
            original_plan=original_plan, session=session, readiness=readiness,
            verifier_id=verifier_id, original_v5=original_v5,
        )
        assert record is not None
        return record
    except Exception as read_error:
        if write_error is not None:
            raise UserReviewRelayError("recovery POST is ambiguous; no retry was attempted") from read_error
        raise


@dataclass(frozen=True)
class UserReviewDecisionHistory:
    listed_comments: tuple[Any, ...]
    direct_before: Mapping[int, Any]
    direct_after: Mapping[int, Any]
    pagination_complete: bool


@dataclass(frozen=True)
class UserReviewRelayApproval:
    comment_id: int
    body_sha256: str
    owner_id: int
    created_at: str
    review_session_sha256: str
    predecessor_comment_id: int | None
    evidence_channel: str = "delegated_github_relay"
    evidence_type: str = USER_REVIEW_DECISION_SCHEMA
    feedback_sha256: str | None = None
    plan_sha256: str | None = None
    approval_scope_sha256: str | None = None

    def as_selected_evidence(self) -> dict[str, Any]:
        evidence = {
            "evidence_type": self.evidence_type,
            "evidence_channel": self.evidence_channel,
            "comment_id": self.comment_id, "body_sha256": self.body_sha256,
            "owner_id": self.owner_id, "created_at": self.created_at,
            "review_session_sha256": self.review_session_sha256,
            "predecessor_comment_id": self.predecessor_comment_id,
        }
        if self.evidence_type in {USER_REVIEW_DECISION_SCHEMA_V2, USER_REVIEW_DECISION_SCHEMA_V3,
                                  USER_REVIEW_DECISION_SCHEMA_V4}:
            evidence["feedback_sha256"] = self.feedback_sha256
            evidence["plan_sha256"] = self.plan_sha256
        if self.evidence_type in {USER_REVIEW_DECISION_SCHEMA_V3, USER_REVIEW_DECISION_SCHEMA_V4}:
            evidence["approval_scope_sha256"] = self.approval_scope_sha256
        return evidence


@dataclass(frozen=True)
class UserReviewRelayChangeRequest:
    comment_id: int
    body_sha256: str
    owner_id: int
    created_at: str
    review_session_sha256: str
    predecessor_comment_id: int | None
    feedback_sha256: str
    plan_sha256: str
    approval_scope_sha256: str
    session_adc_comment_id: int
    session_adc_sha256: str
    session_pr_head_sha40: str
    current_adc_comment_id: int
    current_adc_sha256: str
    source_head_sha40: str
    remediation_targets: tuple[str, ...]
    remediation_scope_sha256: str
    bootstrap: bool
    evidence_channel: str = "operator_reported_cli_v1"
    evidence_type: str = USER_REVIEW_DECISION_SCHEMA_V5

    def as_selected_evidence(self) -> dict[str, Any]:
        return {
            "evidence_type": self.evidence_type,
            "evidence_channel": self.evidence_channel,
            "comment_id": self.comment_id, "body_sha256": self.body_sha256,
            "owner_id": self.owner_id, "created_at": self.created_at,
            "review_session_sha256": self.review_session_sha256,
            "predecessor_comment_id": self.predecessor_comment_id,
            "feedback_sha256": self.feedback_sha256, "plan_sha256": self.plan_sha256,
            "approval_scope_sha256": self.approval_scope_sha256,
            "session_adc_comment_id": self.session_adc_comment_id,
            "session_adc_sha256": self.session_adc_sha256,
            "session_pr_head_sha40": self.session_pr_head_sha40,
            "current_adc_comment_id": self.current_adc_comment_id,
            "current_adc_sha256": self.current_adc_sha256,
            "source_head_sha40": self.source_head_sha40,
            "remediation_targets": list(self.remediation_targets),
            "remediation_scope_sha256": self.remediation_scope_sha256,
            "bootstrap": self.bootstrap,
        }


def _identity(comment: Any, repo: str, issue: int, expected_owner_id: int) -> tuple[Any, ...]:
    comment_id = _field(comment, "id")
    user = _field(comment, "user")
    if not _positive(comment_id) or not isinstance(user, dict):
        raise UserReviewRelayError("comment ID or authenticated actor is missing")
    if user.get("id") != expected_owner_id or user.get("type") != "User":
        raise UserReviewRelayError("comment is not authored by the configured GitHub owner")
    urls = {
        "url": f"https://api.github.com/repos/{repo}/issues/comments/{comment_id}",
        "issue_url": f"https://api.github.com/repos/{repo}/issues/{issue}",
        "html_url": f"https://github.com/{repo}/issues/{issue}#issuecomment-{comment_id}",
    }
    if any(_field(comment, k) != value for k, value in urls.items()):
        raise UserReviewRelayError("dedicated review comment has incorrect GitHub origin")
    created, updated = _field(comment, "created_at"), _field(comment, "updated_at")
    _timestamp(created)
    if created != updated:
        raise UserReviewRelayError("dedicated review comment has been edited")
    body = _field(comment, "body")
    if not isinstance(body, str):
        raise UserReviewRelayError("comment has no body")
    return (comment_id, body, created, updated, user["id"], user["type"],
            urls["url"], urls["issue_url"], urls["html_url"])


def verify_user_review_decision_history(
    history: UserReviewDecisionHistory,
    *, repository: str, issue_number: int, pr_number: int,
    repository_owner_user_id: int, authenticated_verifier_user_id: int,
    session: Any, readiness_sha256: str, adc_sha256: str, pr_head_sha40: str,
    feedback_sha256: str | None = None, plan_sha256: str | None = None,
    approval_scope_sha256: str | None = None,
) -> UserReviewRelayApproval | None:
    if (not isinstance(history, UserReviewDecisionHistory)
            or history.pagination_complete is not True
            or not _positive(repository_owner_user_id)
            or not _positive(authenticated_verifier_user_id)
            or not _positive(issue_number) or not _positive(pr_number)
            or not isinstance(repository, str)):
        raise UserReviewRelayError("dedicated carrier collection is incomplete")
    try:
        session.validate()
    except (AttributeError, ValueError, TypeError) as exc:
        raise UserReviewRelayError("valid immutable UserReviewSession is required") from exc
    subj = session.subject.verification_subject
    if (subj.repository != repository or subj.issue_number != issue_number
            or subj.pr_number != pr_number or subj.adc_sha256 != adc_sha256
            or subj.pr_head_sha40 != pr_head_sha40
            or session.subject.readiness_sha256 != readiness_sha256):
        raise UserReviewRelayError("session and requested review subject mismatch")
    rows = _history_rows(
        history, repository, issue_number, pr_number, repository_owner_user_id,
    )
    current = [row for row in rows if row[1]["review_session_id"] == session.sha256]
    if any(decision["schema"] == USER_REVIEW_DECISION_SCHEMA_V5
           for _comment_id, decision, _identity_row in current):
        raise UserReviewRelayError("V5 CHANGES_REQUESTED cannot satisfy a User Review approval")
    if not current:
        return None
    comment_id, decision, identity = current[-1]
    if (_timestamp(identity[2]) <= _timestamp(session.started_at)
            or decision["readiness_sha256"] != readiness_sha256
            or decision["adc_sha256"] != adc_sha256
            or decision["pr_head_sha40"] != pr_head_sha40):
        raise UserReviewRelayError("carrier predates session or has stale approval subject")
    if decision["schema"] in {USER_REVIEW_DECISION_SCHEMA_V2, USER_REVIEW_DECISION_SCHEMA_V3,
                               USER_REVIEW_DECISION_SCHEMA_V4}:
        if ((feedback_sha256 is not None and decision["feedback_sha256"] != feedback_sha256)
                or (plan_sha256 is not None and decision["plan_sha256"] != plan_sha256)):
            raise UserReviewRelayError("owner-local User Review feedback or plan digest is stale")
    if (decision["schema"] in {USER_REVIEW_DECISION_SCHEMA_V3, USER_REVIEW_DECISION_SCHEMA_V4}
            and approval_scope_sha256 is not None
            and decision["approval_scope_sha256"] != approval_scope_sha256):
        raise UserReviewRelayError("chat-confirmed User Review scope is stale")
    return UserReviewRelayApproval(
        comment_id=comment_id, body_sha256=hashlib.sha256(identity[1].encode("utf-8")).hexdigest(),
        owner_id=repository_owner_user_id, created_at=identity[2],
        review_session_sha256=session.sha256, predecessor_comment_id=decision["predecessor_comment_id"],
        evidence_channel=decision["evidence_channel"], evidence_type=decision["schema"],
        feedback_sha256=decision.get("feedback_sha256"), plan_sha256=decision.get("plan_sha256"),
        approval_scope_sha256=decision.get("approval_scope_sha256"),
    )


def _history_rows(history: UserReviewDecisionHistory, repository: str, issue_number: int,
                  pr_number: int, owner_id: int) -> tuple[tuple[int, dict[str, Any], tuple[Any, ...]], ...]:
    if not isinstance(history, UserReviewDecisionHistory) or history.pagination_complete is not True:
        raise UserReviewRelayError("dedicated carrier collection is incomplete")
    collected: list[tuple[int, dict[str, Any], tuple[Any, ...]]] = []
    for row in history.listed_comments:
        body = _field(row, "body")
        recovery_marker = _user_review_rework_recovery_marker(body)
        if recovery_marker is not None:
            # Recovery is a separate chain, but every reader must reject an
            # invalid eligible recovery carrier before accepting a decision.
            if recovery_marker != USER_REVIEW_REWORK_RECOVERY_SCHEMA_V1:
                raise UserReviewRelayError("unknown or malformed User Review recovery marker")
            recovery = parse_user_review_rework_recovery(body)
            if (recovery["repository"] != repository or recovery["issue_number"] != issue_number
                    or recovery["pr_number"] != pr_number or recovery["owner_id"] != owner_id):
                raise UserReviewRelayError("recovery carrier has a different review subject")
            identity = _identity(row, repository, issue_number, owner_id)
            before, after = history.direct_before.get(identity[0]), history.direct_after.get(identity[0])
            if (before is None or after is None
                    or _identity(before, repository, issue_number, owner_id) != identity
                    or _identity(after, repository, issue_number, owner_id) != identity):
                raise UserReviewRelayError("recovery carrier direct/list/direct readback disagrees")
            continue
        marker = _user_review_decision_marker(body)
        if marker is None:
            continue
        if marker not in {
                USER_REVIEW_DECISION_SCHEMA, USER_REVIEW_DECISION_SCHEMA_V2,
                USER_REVIEW_DECISION_SCHEMA_V3, USER_REVIEW_DECISION_SCHEMA_V4,
                USER_REVIEW_DECISION_SCHEMA_V5}:
            raise UserReviewRelayError("unknown or malformed dedicated User Review marker")
        decision = parse_user_review_decision(body)
        if (decision["repository"] != repository or decision["issue_number"] != issue_number
                or decision["pr_number"] != pr_number or decision["owner_id"] != owner_id):
            raise UserReviewRelayError("dedicated carrier history contains a different repository, Issue, PR, or owner")
        identity = _identity(row, repository, issue_number, owner_id)
        before, after = history.direct_before.get(identity[0]), history.direct_after.get(identity[0])
        if (before is None or after is None
                or _identity(before, repository, issue_number, owner_id) != identity
                or _identity(after, repository, issue_number, owner_id) != identity):
            raise UserReviewRelayError("dedicated carrier direct/list/direct readback disagrees")
        collected.append((identity[0], decision, identity))
    collected.sort(key=lambda item: item[0])
    if len({item[0] for item in collected}) != len(collected):
        raise UserReviewRelayError("dedicated carrier comment ID is duplicated")
    predecessor: int | None = None
    session_records: dict[str, dict[str, Any]] = {}
    session_approvals: dict[str, list[dict[str, Any]]] = {}
    previous_session_id: str | None = None
    for comment_id, decision, _identity_row in collected:
        if decision["predecessor_comment_id"] != predecessor:
            raise UserReviewRelayError("dedicated carrier history has a skipped or wrong predecessor")
        session_id, schema = decision["review_session_id"], decision["schema"]
        prior = session_records.get(session_id)
        approvals = {USER_REVIEW_DECISION_SCHEMA_V2, USER_REVIEW_DECISION_SCHEMA_V3,
                     USER_REVIEW_DECISION_SCHEMA_V4}
        if prior is not None and not (
                schema in {USER_REVIEW_DECISION_SCHEMA_V4, USER_REVIEW_DECISION_SCHEMA_V5}
                and prior["schema"] in approvals and previous_session_id == session_id):
            raise UserReviewRelayError("dedicated User Review session is replayed across evidence versions")
        if prior is not None:
            immutable_fields = (
                "repository", "issue_number", "pr_number", "owner_id", "review_session_id",
                "readiness_sha256", "adc_sha256", "pr_head_sha40",
            )
            if any(decision.get(key) != prior.get(key) for key in immutable_fields):
                raise UserReviewRelayError("same-session V5 subject differs from its prior approval"
                                           if schema == USER_REVIEW_DECISION_SCHEMA_V5
                                           else "same-session approval subject differs")
            if schema == USER_REVIEW_DECISION_SCHEMA_V4:
                _require_fresh_approval(decision, session_approvals[session_id])
        if schema in approvals:
            session_approvals.setdefault(session_id, []).append(decision)
        session_records[session_id] = decision
        previous_session_id = session_id
        predecessor = comment_id
    return tuple(collected)


def _require_fresh_approval(decision: Mapping[str, Any], prior: list[dict[str, Any]]) -> None:
    """Reject reuse of any earlier approval digest in this session."""
    for key in ("feedback_sha256", "plan_sha256", "approval_scope_sha256"):
        if any(row.get(key) is not None and row[key] == decision.get(key) for row in prior):
            raise UserReviewRelayError("reconfirmation requires distinct feedback, plan and approval scope")


def user_review_decision_v5_body(
    *, repository: str, issue_number: int, pr_number: int, owner_id: int,
    review_session_id: str, readiness_sha256: str, session_adc_comment_id: int,
    session_adc_sha256: str,
    session_pr_head_sha40: str, feedback_sha256: str, plan_sha256: str,
    approval_scope_sha256: str, current_adc_comment_id: int,
    current_adc_sha256: str, source_head_sha40: str,
    remediation_targets: tuple[str, ...], remediation_scope_sha256: str,
    bootstrap: bool, predecessor_comment_id: int | None,
) -> str:
    payload = {
        "schema": USER_REVIEW_DECISION_SCHEMA_V5, "repository": repository,
        "issue_number": issue_number, "pr_number": pr_number,
        "decision": "CHANGES_REQUESTED", "owner_id": owner_id,
        "review_session_id": review_session_id, "readiness_sha256": readiness_sha256,
        "adc_sha256": session_adc_sha256, "pr_head_sha40": session_pr_head_sha40,
        "feedback_sha256": feedback_sha256, "plan_sha256": plan_sha256,
        "approval_scope_sha256": approval_scope_sha256,
        "session_adc_comment_id": session_adc_comment_id,
        "session_adc_sha256": session_adc_sha256,
        "session_pr_head_sha40": session_pr_head_sha40,
        "current_adc_comment_id": current_adc_comment_id,
        "current_adc_sha256": current_adc_sha256,
        "source_head_sha40": source_head_sha40,
        "remediation_targets": list(remediation_targets),
        "remediation_scope_sha256": remediation_scope_sha256,
        "bootstrap": bootstrap, "evidence_channel": "operator_reported_cli_v1",
        "predecessor_comment_id": predecessor_comment_id,
    }
    body = _canonical(payload)
    parse_user_review_decision(body)
    return body


def verify_user_review_rework_history(
    history: UserReviewDecisionHistory, *, repository: str, owner_id: int,
    verifier_id: int, session: Any, readiness: Any, plan: Mapping[str, Any],
) -> UserReviewRelayChangeRequest:
    if (not _positive(owner_id) or not _positive(verifier_id)
            or not isinstance(plan, Mapping) or plan.get("operation") != "USER_REVIEW_REWORK"):
        raise UserReviewRelayError("exact USER_REVIEW_REWORK plan and authenticated owner are required")
    try:
        session.validate()
    except (AttributeError, ValueError, TypeError) as exc:
        raise UserReviewRelayError("valid immutable UserReviewSession is required") from exc
    details = plan.get("details")
    subject = session.subject.verification_subject
    if (not isinstance(details, Mapping)
            or session.sha256 != details.get("review_session_sha256")
            or session.subject.readiness_sha256 != details.get("readiness_sha256")
            or readiness.status != "PASS" or readiness.sha256 != details.get("readiness_sha256")
            or readiness.subject != subject
            or subject.repository != repository or subject.issue_number != plan.get("issue_number")
            or subject.pr_number != plan.get("pr_number")
            or subject.adc_sha256 != details.get("session_adc_sha256")
            or subject.pr_head_sha40 != details.get("session_pr_head_sha40")
            or plan.get("pr_head_sha40") != details.get("session_pr_head_sha40")
            or plan.get("subject_sha256") is None
            or details.get("adc_sha256") != details.get("session_adc_sha256")
            or details.get("pr_head_sha40") != details.get("session_pr_head_sha40")):
        raise UserReviewRelayError("rework session, Readiness, or historical PR subject differs from the plan")
    rows = _history_rows(history, repository, plan["issue_number"], plan["pr_number"], owner_id)
    selected = [(comment_id, decision, identity) for comment_id, decision, identity in rows
                if decision["review_session_id"] == session.sha256]
    prior_approvals = [item for item in selected if item[1]["schema"] in {
        USER_REVIEW_DECISION_SCHEMA_V2, USER_REVIEW_DECISION_SCHEMA_V3,
        USER_REVIEW_DECISION_SCHEMA_V4,
    }]
    changes = [item for item in selected if item[1]["schema"] == USER_REVIEW_DECISION_SCHEMA_V5]
    prior_review_id = details.get("prior_review_decision_comment_id")
    if (len(changes) != 1
            or (prior_review_id is None and prior_approvals)
            or (prior_review_id is not None
                and (not prior_approvals or prior_approvals[-1][0] != prior_review_id))
            or changes[0][0] != rows[-1][0]):
        raise UserReviewRelayError("exact V5 decision or its prior review carrier is missing, duplicated or replayed")
    comment_id, decision, identity = changes[0]
    expected = {
        "schema": USER_REVIEW_DECISION_SCHEMA_V5, "repository": repository,
        "issue_number": plan["issue_number"], "pr_number": plan["pr_number"],
        "decision": "CHANGES_REQUESTED", "owner_id": owner_id,
        "review_session_id": session.sha256,
        "readiness_sha256": details["readiness_sha256"],
        "adc_sha256": details["session_adc_sha256"],
        "pr_head_sha40": details["session_pr_head_sha40"],
        "feedback_sha256": details["feedback_sha256"],
        "plan_sha256": plan["plan_sha256"],
        "approval_scope_sha256": plan["approval_scope_sha256"],
        "session_adc_comment_id": details["session_adc_comment_id"],
        "session_adc_sha256": details["session_adc_sha256"],
        "session_pr_head_sha40": details["session_pr_head_sha40"],
        "current_adc_comment_id": details["current_adc_comment_id"],
        "current_adc_sha256": details["current_adc_sha256"],
        "source_head_sha40": details["source_head_sha40"],
        "remediation_targets": details["remediation_targets"],
        "remediation_scope_sha256": details["remediation_scope_sha256"],
        "bootstrap": details["bootstrap"],
        "evidence_channel": "operator_reported_cli_v1",
        "predecessor_comment_id": decision["predecessor_comment_id"],
    }
    if (decision != expected or comment_id != rows[-1][0]
            or (prior_review_id is not None and decision["predecessor_comment_id"] != prior_review_id)
            or _timestamp(identity[2]) <= _timestamp(session.started_at)
            or decision["predecessor_comment_id"] != (rows[-2][0] if len(rows) > 1 else None)):
        raise UserReviewRelayError("V5 decision does not match the exact plan or append-only predecessor")
    return UserReviewRelayChangeRequest(
        comment_id=comment_id, body_sha256=hashlib.sha256(identity[1].encode("utf-8")).hexdigest(),
        owner_id=owner_id, created_at=identity[2], review_session_sha256=session.sha256,
        predecessor_comment_id=decision["predecessor_comment_id"],
        feedback_sha256=decision["feedback_sha256"], plan_sha256=decision["plan_sha256"],
        approval_scope_sha256=decision["approval_scope_sha256"],
        session_adc_comment_id=decision["session_adc_comment_id"],
        session_adc_sha256=decision["session_adc_sha256"],
        session_pr_head_sha40=decision["session_pr_head_sha40"],
        current_adc_comment_id=decision["current_adc_comment_id"],
        current_adc_sha256=decision["current_adc_sha256"],
        source_head_sha40=decision["source_head_sha40"],
        remediation_targets=tuple(decision["remediation_targets"]),
        remediation_scope_sha256=decision["remediation_scope_sha256"],
        bootstrap=decision["bootstrap"],
    )


def user_review_decision_v2_body(
    *, repository: str, issue_number: int, pr_number: int, owner_id: int,
    review_session_id: str, readiness_sha256: str, adc_sha256: str,
    pr_head_sha40: str, feedback_sha256: str, plan_sha256: str,
    predecessor_comment_id: int | None,
) -> str:
    payload = {
        "schema": USER_REVIEW_DECISION_SCHEMA_V2, "repository": repository,
        "issue_number": issue_number, "pr_number": pr_number, "decision": "APPROVED",
        "owner_id": owner_id, "review_session_id": review_session_id,
        "readiness_sha256": readiness_sha256, "adc_sha256": adc_sha256,
        "pr_head_sha40": pr_head_sha40, "feedback_sha256": feedback_sha256,
        "plan_sha256": plan_sha256, "evidence_channel": "owner_local_tty_v1",
        "predecessor_comment_id": predecessor_comment_id,
    }
    body = _canonical(payload)
    parse_user_review_decision(body)
    return body


def user_review_decision_v3_body(
    *, repository: str, issue_number: int, pr_number: int, owner_id: int,
    review_session_id: str, readiness_sha256: str, adc_sha256: str,
    pr_head_sha40: str, feedback_sha256: str, plan_sha256: str,
    approval_scope_sha256: str, predecessor_comment_id: int | None,
) -> str:
    payload = {
        "schema": USER_REVIEW_DECISION_SCHEMA_V3, "repository": repository,
        "issue_number": issue_number, "pr_number": pr_number, "decision": "APPROVED",
        "owner_id": owner_id, "review_session_id": review_session_id,
        "readiness_sha256": readiness_sha256, "adc_sha256": adc_sha256,
        "pr_head_sha40": pr_head_sha40, "feedback_sha256": feedback_sha256,
        "plan_sha256": plan_sha256, "approval_scope_sha256": approval_scope_sha256,
        "evidence_channel": "chat_confirmed_gh_v1",
        "predecessor_comment_id": predecessor_comment_id,
    }
    body = _canonical(payload)
    parse_user_review_decision(body)
    return body


def user_review_decision_v4_body(
    *, repository: str, issue_number: int, pr_number: int, owner_id: int,
    review_session_id: str, readiness_sha256: str, adc_sha256: str,
    pr_head_sha40: str, feedback_sha256: str, plan_sha256: str,
    approval_scope_sha256: str, predecessor_comment_id: int | None,
) -> str:
    payload = {
        "schema": USER_REVIEW_DECISION_SCHEMA_V4, "repository": repository,
        "issue_number": issue_number, "pr_number": pr_number, "decision": "APPROVED",
        "owner_id": owner_id, "review_session_id": review_session_id,
        "readiness_sha256": readiness_sha256, "adc_sha256": adc_sha256,
        "pr_head_sha40": pr_head_sha40, "feedback_sha256": feedback_sha256,
        "plan_sha256": plan_sha256, "approval_scope_sha256": approval_scope_sha256,
        "evidence_channel": "operator_reported_cli_v1",
        "predecessor_comment_id": predecessor_comment_id,
    }
    body = _canonical(payload)
    parse_user_review_decision(body)
    return body


def publish_owner_local_user_review_decision(
    github: Any, *, repository: str, issue_number: int, pr_number: int,
    repository_owner_user_id: int, session: Any, readiness_sha256: str,
    adc_sha256: str, pr_head_sha40: str, feedback_sha256: str,
    plan_sha256: str, approval_scope_sha256: str | None = None,
    operator_reported: bool = False, prior_review_comment_id: int | None = None,
) -> UserReviewRelayApproval:
    """Append a V2, V3, or operator-reported V4 carrier after its approval gate."""
    if type(operator_reported) is not bool:
        raise UserReviewRelayError("operator-reported route selector must be boolean")
    if operator_reported and (issue_number in {57, 63} or approval_scope_sha256 is None):
        raise UserReviewRelayError("operator-reported V4 is restricted to ordinary Issues and needs an exact scope")
    session.validate()

    def read_history() -> UserReviewDecisionHistory:
        history = _read_user_review_history(github, issue_number, repository_owner_user_id)
        _history_rows(history, repository, issue_number, pr_number, repository_owner_user_id)
        return history

    subject = session.subject.verification_subject
    if (subject.repository != repository or subject.issue_number != issue_number
            or subject.pr_number != pr_number or subject.adc_sha256 != adc_sha256
            or subject.pr_head_sha40 != pr_head_sha40
            or session.subject.readiness_sha256 != readiness_sha256):
        raise UserReviewRelayError("owner-local User Review plan differs from its immutable session")
    history = read_history()
    rows = _history_rows(history, repository, issue_number, pr_number, repository_owner_user_id)
    same_session = [row for row in rows if row[1]["review_session_id"] == session.sha256]
    if same_session:
        prior_id, prior, _identity_row = same_session[-1]
        if (not operator_reported or prior_review_comment_id != prior_id or rows[-1][0] != prior_id
                or prior["schema"] not in {USER_REVIEW_DECISION_SCHEMA_V2, USER_REVIEW_DECISION_SCHEMA_V3,
                                           USER_REVIEW_DECISION_SCHEMA_V4}):
            raise UserReviewRelayError("this immutable User Review session cannot be reconfirmed")
        _require_fresh_approval(
            {"feedback_sha256": feedback_sha256, "plan_sha256": plan_sha256,
             "approval_scope_sha256": approval_scope_sha256},
            [row[1] for row in same_session],
        )
    elif prior_review_comment_id is not None:
        raise UserReviewRelayError("preceding User Review approval changed before publication")
    predecessor = rows[-1][0] if rows else None
    if operator_reported:
        body = user_review_decision_v4_body(
            repository=repository, issue_number=issue_number, pr_number=pr_number,
            owner_id=repository_owner_user_id, review_session_id=session.sha256,
            readiness_sha256=readiness_sha256, adc_sha256=adc_sha256,
            pr_head_sha40=pr_head_sha40, feedback_sha256=feedback_sha256,
            plan_sha256=plan_sha256, approval_scope_sha256=approval_scope_sha256,
            predecessor_comment_id=predecessor,
        )
        expected_schema = USER_REVIEW_DECISION_SCHEMA_V4
    elif approval_scope_sha256 is None:
        body = user_review_decision_v2_body(
            repository=repository, issue_number=issue_number, pr_number=pr_number,
            owner_id=repository_owner_user_id, review_session_id=session.sha256,
            readiness_sha256=readiness_sha256, adc_sha256=adc_sha256,
            pr_head_sha40=pr_head_sha40, feedback_sha256=feedback_sha256,
            plan_sha256=plan_sha256, predecessor_comment_id=predecessor,
        )
        expected_schema = USER_REVIEW_DECISION_SCHEMA_V2
    else:
        body = user_review_decision_v3_body(
            repository=repository, issue_number=issue_number, pr_number=pr_number,
            owner_id=repository_owner_user_id, review_session_id=session.sha256,
            readiness_sha256=readiness_sha256, adc_sha256=adc_sha256,
            pr_head_sha40=pr_head_sha40, feedback_sha256=feedback_sha256,
            plan_sha256=plan_sha256, approval_scope_sha256=approval_scope_sha256,
            predecessor_comment_id=predecessor,
        )
        expected_schema = USER_REVIEW_DECISION_SCHEMA_V3
    write_error: Exception | None = None
    try:
        github.create_issue_comment(issue_number, body)
    except Exception as exc:  # the POST may have succeeded before transport loss
        write_error = exc
    try:
        new_history = read_history()
        approval = verify_user_review_decision_history(
            new_history, repository=repository, issue_number=issue_number, pr_number=pr_number,
            repository_owner_user_id=repository_owner_user_id,
            authenticated_verifier_user_id=repository_owner_user_id,
            session=session, readiness_sha256=readiness_sha256, adc_sha256=adc_sha256,
            pr_head_sha40=pr_head_sha40, feedback_sha256=feedback_sha256,
            plan_sha256=plan_sha256, approval_scope_sha256=approval_scope_sha256,
        )
        if approval is None:
            raise UserReviewRelayError("owner-local User Review carrier is missing after publication")
        if approval.evidence_type != expected_schema:
            raise UserReviewRelayError("readback did not select the requested User Review carrier version")
        return approval
    except Exception as read_error:
        if write_error is not None:
            raise UserReviewRelayError("owner-local User Review POST is ambiguous; no retry was attempted") from read_error
        raise


def publish_chat_confirmed_user_review_decision(
    github: Any, *, repository: str, issue_number: int, pr_number: int,
    repository_owner_user_id: int, session: Any, readiness_sha256: str,
    adc_sha256: str, pr_head_sha40: str, feedback_sha256: str,
    plan_sha256: str, approval_scope_sha256: str,
) -> UserReviewRelayApproval:
    """Publish V3 after the caller verifies an exact direct-chat grant."""
    return publish_owner_local_user_review_decision(
        github, repository=repository, issue_number=issue_number, pr_number=pr_number,
        repository_owner_user_id=repository_owner_user_id, session=session,
        readiness_sha256=readiness_sha256, adc_sha256=adc_sha256,
        pr_head_sha40=pr_head_sha40, feedback_sha256=feedback_sha256,
        plan_sha256=plan_sha256, approval_scope_sha256=approval_scope_sha256,
    )


def publish_operator_reported_user_review_decision(
    github: Any, *, repository: str, issue_number: int, pr_number: int,
    repository_owner_user_id: int, session: Any, readiness_sha256: str,
    adc_sha256: str, pr_head_sha40: str, feedback_sha256: str,
    plan_sha256: str, approval_scope_sha256: str, prior_review_comment_id: int | None = None,
) -> UserReviewRelayApproval:
    """Publish ordinary-Issue V4 evidence after the host reports direct approval."""
    return publish_owner_local_user_review_decision(
        github, repository=repository, issue_number=issue_number, pr_number=pr_number,
        repository_owner_user_id=repository_owner_user_id, session=session,
        readiness_sha256=readiness_sha256, adc_sha256=adc_sha256,
        pr_head_sha40=pr_head_sha40, feedback_sha256=feedback_sha256,
        plan_sha256=plan_sha256, approval_scope_sha256=approval_scope_sha256,
        operator_reported=True, prior_review_comment_id=prior_review_comment_id,
    )


def publish_operator_reported_user_review_rework_decision(
    github: Any, *, repository: str, owner_id: int, verifier_id: int,
    session: Any, readiness: Any, plan: Mapping[str, Any],
) -> UserReviewRelayChangeRequest:
    """Append one V5 change request after the exact operator-reported plan approval."""
    if (not isinstance(plan, Mapping) or plan.get("operation") != "USER_REVIEW_REWORK"
            or plan.get("repository") != repository or plan.get("owner_id") != owner_id):
        raise UserReviewRelayError("V5 writer requires one exact USER_REVIEW_REWORK plan")
    details = plan.get("details")
    if not isinstance(details, Mapping):
        raise UserReviewRelayError("V5 writer plan details are missing")
    session.validate()
    if (session.sha256 != details.get("review_session_sha256")
            or session.subject.readiness_sha256 != details.get("readiness_sha256")
            or readiness.status != "PASS" or readiness.sha256 != details.get("readiness_sha256")):
        raise UserReviewRelayError("V5 writer session or Readiness changed after plan creation")

    def read_history() -> UserReviewDecisionHistory:
        history = _read_user_review_history(github, plan["issue_number"], owner_id)
        _history_rows(history, repository, plan["issue_number"], plan["pr_number"], owner_id)
        return history

    history = read_history()
    rows = _history_rows(history, repository, plan["issue_number"], plan["pr_number"], owner_id)
    same_session = [(comment_id, decision) for comment_id, decision, _identity_row in rows
                    if decision["review_session_id"] == session.sha256]
    prior_review_id = details.get("prior_review_decision_comment_id")
    prior_approvals = [(comment_id, decision) for comment_id, decision in same_session
                       if decision["schema"] in {
                           USER_REVIEW_DECISION_SCHEMA_V2, USER_REVIEW_DECISION_SCHEMA_V3,
                           USER_REVIEW_DECISION_SCHEMA_V4,
                       }]
    if (any(decision["schema"] == USER_REVIEW_DECISION_SCHEMA_V5
            for _comment_id, decision in same_session)
            or (prior_review_id is None and prior_approvals)
            or (prior_review_id is not None
                and (not prior_approvals or prior_approvals[-1][0] != prior_review_id))
            or (prior_review_id is not None and (not rows or rows[-1][0] != prior_review_id))):
        raise UserReviewRelayError("this rework plan does not match the current User Review carrier predecessor")
    body = user_review_decision_v5_body(
        repository=repository, issue_number=plan["issue_number"], pr_number=plan["pr_number"],
        owner_id=owner_id, review_session_id=session.sha256,
        readiness_sha256=details["readiness_sha256"],
        session_adc_comment_id=details["session_adc_comment_id"],
        session_adc_sha256=details["session_adc_sha256"],
        session_pr_head_sha40=details["session_pr_head_sha40"],
        feedback_sha256=details["feedback_sha256"], plan_sha256=plan["plan_sha256"],
        approval_scope_sha256=plan["approval_scope_sha256"],
        current_adc_comment_id=details["current_adc_comment_id"],
        current_adc_sha256=details["current_adc_sha256"],
        source_head_sha40=details["source_head_sha40"],
        remediation_targets=tuple(details["remediation_targets"]),
        remediation_scope_sha256=details["remediation_scope_sha256"],
        bootstrap=details["bootstrap"], predecessor_comment_id=(rows[-1][0] if rows else None),
    )
    write_error: Exception | None = None
    try:
        github.create_issue_comment(plan["issue_number"], body)
    except Exception as exc:
        write_error = exc
    try:
        change_request = verify_user_review_rework_history(
            read_history(), repository=repository, owner_id=owner_id,
            verifier_id=verifier_id, session=session, readiness=readiness, plan=plan,
        )
        return change_request
    except Exception as read_error:
        if write_error is not None:
            raise UserReviewRelayError("V5 decision POST is ambiguous; no retry was attempted") from read_error
        raise
