"""Exact-subject human User Review: GitHub evidence and a fail-closed chat boundary.

Only the host can authenticate a direct chat event. Never deserialize a claimed
chat identity from a file or external text as a trusted approval.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Iterable

from .delivery import ReadinessResult
from .evidence_store import VerificationSubject
from .path_safety import path_has_symlink

SHA40 = re.compile(r"^[0-9a-f]{40}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
REPOSITORY = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
CHANNELS = {"issue-comment", "pr-comment", "pr-review", "diff-comment", "chat"}
KINDS = {"pending", "questions", "changes_requested", "blocked", "approved"}
STATES = {"PENDING", "QUESTIONS", "CHANGES_REQUESTED", "BLOCKED", "APPROVED"}
PARENT_REVIEW_CHILD_ISSUES = (27, 28, 29, 30, 31, 32)


# validate_review_approval_feedback refuses a comment that was edited or deleted after the start.
COMMENT_NOTICE = ("until the merge, do not edit or delete an existing comment on the pull request or the Issue: "
                  "it stops this User Review, and the same HEAD cannot start again; add a new comment instead")


class UserReviewError(ValueError):
    pass


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _time(value: str) -> datetime:
    if not isinstance(value, str) or not value or not value.endswith("Z"):
        raise UserReviewError("feedback timestamp must be UTC ISO-8601")
    try:
        result = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise UserReviewError("feedback timestamp is invalid") from exc
    if result.utcoffset() != timezone.utc.utcoffset(result):
        raise UserReviewError("feedback timestamp is not UTC")
    return result


def _comment_decision(row: dict[str, Any], channel: str, body: str) -> tuple[str, str | None, str | None]:
    """Parse only whole-body, subject-bound GitHub decision commands.

    Natural language and quoted copies remain ordinary questions. PR conversation
    decisions name the exact head; inline decisions must also match GitHub's
    commit_id. Parent Issue decisions use the separate exact subject syntax.
    """
    lines = body.splitlines()
    if channel == "issue-comment" and len(lines) == 2:
        decision = re.fullmatch(r"P-ASES-DECISION: (APPROVED|CHANGES_REQUESTED)", lines[0])
        subject = re.fullmatch(r"P-ASES-SUBJECT: ([0-9a-f]{64})", lines[1])
        if decision and subject:
            return decision.group(1).lower(), None, subject.group(1)
    if channel in {"pr-comment", "diff-comment"} and len(lines) == 2:
        decision = re.fullmatch(r"P-ASES-DECISION: CHANGES_REQUESTED", lines[0])
        head = re.fullmatch(r"P-ASES-HEAD: ([0-9a-f]{40})", lines[1])
        if decision and head:
            named_head = head.group(1)
            if channel == "diff-comment" and row.get("commit_id") != named_head:
                return "questions", row.get("commit_id"), None
            return "changes_requested", named_head, None
    return "questions", row.get("commit_id") if channel == "diff-comment" else None, None


def _saved_record(label: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Report every damaged record as a UserReviewError, also a value of a wrong type or too many nested levels."""
    def decorate(read: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(read)
        def checked(cls: type, raw: bytes) -> Any:
            try:
                return read(cls, raw)
            except UserReviewError:
                raise
            except (AttributeError, KeyError, RecursionError, TypeError, ValueError) as exc:
                raise UserReviewError(f"{label} is damaged: {exc}") from exc
        return checked
    return decorate


@dataclass(frozen=True)
class UserReviewSubject:
    verification_subject: VerificationSubject
    readiness_sha256: str

    def validate(self) -> "UserReviewSubject":
        if not isinstance(self.verification_subject, VerificationSubject):
            raise UserReviewError("User Review must bind to the exact Verification subject")
        self.verification_subject.validate()
        if not isinstance(self.readiness_sha256, str) or not SHA256.fullmatch(self.readiness_sha256):
            raise UserReviewError("User Review needs a full Readiness SHA-256")
        return self

    def as_dict(self) -> dict[str, Any]:
        self.validate()
        return {"verification_subject": self.verification_subject.as_dict(),
                "readiness_sha256": self.readiness_sha256}

    @property
    def sha256(self) -> str:
        return hashlib.sha256(_canonical(self.as_dict())).hexdigest()


@dataclass(frozen=True)
class UserReviewSession:
    """Immutable start point; only feedback created or updated after it can decide."""

    subject: UserReviewSubject
    started_at: str

    def validate(self) -> "UserReviewSession":
        self.subject.validate()
        _time(self.started_at)
        return self

    def as_dict(self) -> dict[str, Any]:
        self.validate()
        return {"schema": "PASES_USER_REVIEW_SESSION_V1", "started_at": self.started_at,
                "subject": self.subject.as_dict()}

    @property
    def sha256(self) -> str:
        return hashlib.sha256(_canonical(self.as_dict())).hexdigest()

    def to_bytes(self) -> bytes:
        value = {**self.as_dict(), "session_sha256": self.sha256}
        return _canonical(value) + b"\n"

    @classmethod
    @_saved_record("User Review session")
    def from_bytes(cls, raw: bytes) -> "UserReviewSession":
        try:
            value = json.loads(raw.decode("utf-8", errors="strict"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise UserReviewError("User Review session is not valid UTF-8 JSON") from exc
        expected = {"schema", "started_at", "subject", "session_sha256"}
        if not isinstance(value, dict) or set(value) != expected or value.get("schema") != "PASES_USER_REVIEW_SESSION_V1":
            raise UserReviewError("User Review session has unknown or missing fields")
        raw_subject = value["subject"]
        if not isinstance(raw_subject, dict) or set(raw_subject) != {"verification_subject", "readiness_sha256"}:
            raise UserReviewError("User Review session subject is invalid")
        subject = UserReviewSubject(
            VerificationSubject.from_dict(raw_subject["verification_subject"]), raw_subject["readiness_sha256"]
        ).validate()
        session = cls(subject, value["started_at"]).validate()
        if value["session_sha256"] != session.sha256 or session.to_bytes() != raw:
            raise UserReviewError("User Review session digest or canonical bytes do not match")
        return session


@dataclass(frozen=True)
class FeedbackEvent:
    channel: str
    event_id: str
    actor_id: int | None
    actor_login: str | None
    actor_type: str
    created_at: str
    updated_at: str
    kind: str
    head_sha40: str | None
    body_sha256: str
    source_url: str
    deleted: bool = False
    resolved: bool | None = None
    host_attestation_sha256: str | None = None
    deleted_at: str | None = None
    edited: bool = False
    subject_sha256: str | None = None

    def validate(self) -> "FeedbackEvent":
        if self.channel not in CHANNELS or self.kind not in KINDS:
            raise UserReviewError("unknown feedback channel or decision")
        if not isinstance(self.event_id, str) or not self.event_id or len(self.event_id) > 256:
            raise UserReviewError("feedback event ID is invalid")
        if self.actor_id is not None and (type(self.actor_id) is not int or self.actor_id < 1):
            raise UserReviewError("feedback actor ID is invalid")
        if self.actor_login is not None and (not isinstance(self.actor_login, str) or not self.actor_login):
            raise UserReviewError("feedback actor login is invalid")
        if not isinstance(self.actor_type, str) or not self.actor_type:
            raise UserReviewError("feedback actor type is missing")
        if _time(self.updated_at) < _time(self.created_at):
            raise UserReviewError("feedback edit timestamp predates creation")
        if self.head_sha40 is not None and (not isinstance(self.head_sha40, str) or not SHA40.fullmatch(self.head_sha40)):
            raise UserReviewError("feedback HEAD must be a full SHA-40")
        if not isinstance(self.body_sha256, str) or not SHA256.fullmatch(self.body_sha256):
            raise UserReviewError("feedback body digest must be SHA-256")
        if not isinstance(self.source_url, str) or not self.source_url.strip():
            raise UserReviewError("feedback permalink is missing")
        if type(self.deleted) is not bool:
            raise UserReviewError("feedback deletion flag is not boolean")
        if self.deleted:
            _time(self.deleted_at)
        elif self.deleted_at is not None:
            raise UserReviewError("live feedback cannot carry a deletion timestamp")
        if type(self.edited) is not bool:
            raise UserReviewError("feedback edit state is invalid")
        if self.resolved is not None and type(self.resolved) is not bool:
            raise UserReviewError("feedback resolution flag is invalid")
        if self.channel == "chat":
            if not isinstance(self.host_attestation_sha256, str) or not SHA256.fullmatch(self.host_attestation_sha256):
                raise UserReviewError("chat feedback requires host identity attestation")
            if not isinstance(self.subject_sha256, str) or not SHA256.fullmatch(self.subject_sha256):
                raise UserReviewError("chat feedback requires an exact review-subject digest")
        elif self.host_attestation_sha256 is not None:
            raise UserReviewError("GitHub feedback cannot carry a chat host attestation")
        elif self.subject_sha256 is not None and (
                self.channel != "issue-comment" or self.kind not in {"approved", "changes_requested"}
                or not SHA256.fullmatch(self.subject_sha256)):
            raise UserReviewError("only an explicit parent Issue decision may carry a subject digest")
        return self

    def as_dict(self) -> dict[str, Any]:
        self.validate()
        return {key: getattr(self, key) for key in (
            "channel", "event_id", "actor_id", "actor_login", "actor_type",
            "created_at", "updated_at", "kind", "head_sha40", "body_sha256",
            "source_url", "deleted", "resolved", "host_attestation_sha256", "deleted_at", "edited",
            "subject_sha256",
        )}


def _feedback_row(row: dict[str, Any], channel: str) -> FeedbackEvent:
    if not isinstance(row, dict) or channel not in CHANNELS - {"chat"}:
        raise UserReviewError("GitHub feedback row is malformed")
    identifier, user = row.get("id"), row.get("user")
    if type(identifier) is not int or identifier < 1 or not isinstance(user, dict):
        raise UserReviewError("GitHub feedback is missing numeric ID or user")
    actor_id, login, actor_type = user.get("id"), user.get("login"), user.get("type")
    if type(actor_id) is not int or actor_id < 1:
        raise UserReviewError("GitHub feedback actor has no verified numeric user ID")
    if not isinstance(login, str) or not login or not isinstance(actor_type, str):
        raise UserReviewError("GitHub feedback actor login/type is missing")
    created = row.get("submitted_at") if channel == "pr-review" else row.get("created_at")
    # PENDING PR reviews are unpublished and may not have submitted_at.
    if created is None and channel == "pr-review":
        created = row.get("created_at")
    updated = row.get("updated_at") or created
    body = row.get("body")
    if body is not None and not isinstance(body, str):
        raise UserReviewError("GitHub feedback body is not text")
    if channel == "pr-review":
        state = row.get("state")
        if state == "APPROVED":
            kind = "approved"
        elif state == "CHANGES_REQUESTED":
            kind = "changes_requested"
        elif state == "DISMISSED":
            kind = "blocked"
        elif state in {"PENDING", "COMMENTED"}:
            kind = "pending" if state == "PENDING" else "questions"
        else:
            raise UserReviewError("GitHub review has unsupported state")
        head = row.get("commit_id")
    else:
        # Natural language is never interpreted as a decision. Only the exact
        # command grammar can request changes or approve a parent Integration.
        kind, head, subject_sha256 = _comment_decision(row, channel, body or "")
    if channel == "pr-review":
        subject_sha256 = None
    link = row.get("html_url")
    if not isinstance(link, str) or not link.startswith("https://github.com/"):
        raise UserReviewError("GitHub feedback has no canonical permalink")
    return FeedbackEvent(channel, str(identifier), actor_id, login, actor_type, created,
                         updated, kind, head, hashlib.sha256((body or "").encode("utf-8")).hexdigest(),
                         link, bool(row.get("deleted", False)), row.get("is_resolved"),
                         edited=_time(updated) > _time(created),
                         subject_sha256=subject_sha256).validate()


def normalize_github_feedback(
    *,
    issue_comments: Iterable[dict[str, Any]],
    pr_comments: Iterable[dict[str, Any]],
    pr_reviews: Iterable[dict[str, Any]],
    diff_comments: Iterable[dict[str, Any]],
) -> tuple[FeedbackEvent, ...]:
    """Time-order all GitHub surfaces; conflicting duplicates reject the snapshot."""
    found: dict[tuple[str, str], FeedbackEvent] = {}
    for channel, rows in (
        ("issue-comment", issue_comments), ("pr-comment", pr_comments),
        ("pr-review", pr_reviews), ("diff-comment", diff_comments),
    ):
        for row in rows:
            event = _feedback_row(row, channel)
            key = (event.channel, event.event_id)
            if key in found and found[key] != event:
                raise UserReviewError("GitHub feedback contains conflicting duplicate IDs")
            found[key] = event
    return tuple(sorted(found.values(), key=lambda e: (_time(e.updated_at), _time(e.created_at), e.channel, e.event_id)))


def feedback_digest(events: Iterable[FeedbackEvent]) -> str:
    ordered = tuple(events)
    if len({(e.channel, e.event_id) for e in ordered}) != len(ordered):
        raise UserReviewError("feedback snapshot has duplicate IDs")
    return hashlib.sha256(_canonical([event.as_dict() for event in ordered])).hexdigest()


@dataclass(frozen=True)
class UserReviewResult:
    status: str
    subject: UserReviewSubject
    feedback_sha256: str
    reasons: tuple[str, ...]
    next_phase: str
    selected_approval_event: str | None = None
    unresolved_thread_ids: tuple[str, ...] = ()
    selected_approval_evidence: dict[str, Any] | None = None
    selected_change_request_evidence: dict[str, Any] | None = None

    def validate(self) -> "UserReviewResult":
        self.subject.validate()
        if self.selected_approval_evidence is not None and self.selected_change_request_evidence is not None:
            raise UserReviewError("User Review cannot select both approval and change-request carriers")
        if self.status not in STATES:
            raise UserReviewError("User Review status is invalid")
        if not SHA256.fullmatch(self.feedback_sha256):
            raise UserReviewError("User Review feedback SHA-256 is invalid")
        if not isinstance(self.reasons, tuple) or any(not isinstance(x, str) or not x for x in self.reasons):
            raise UserReviewError("User Review reasons are invalid")
        if self.status == "APPROVED" and (self.reasons or not self.selected_approval_event):
            raise UserReviewError("User Review approval needs a proven event and no reasons")
        if self.status != "APPROVED" and not self.reasons:
            raise UserReviewError("non-approved User Review needs reasons")
        if self.next_phase not in {"user-review", "execution", "requirements"}:
            raise UserReviewError("User Review next phase is invalid")
        if (type(self.unresolved_thread_ids) is not tuple
                or any(not isinstance(x, str) or not x for x in self.unresolved_thread_ids)
                or self.unresolved_thread_ids != tuple(sorted(set(self.unresolved_thread_ids)))):
            raise UserReviewError("unresolved review thread IDs are invalid")
        if self.status == "APPROVED" and self.unresolved_thread_ids:
            raise UserReviewError("User Review cannot approve with unresolved discussion threads")
        if self.selected_approval_evidence is not None:
            evidence = self.selected_approval_evidence
            evidence_type = evidence.get("evidence_type") if isinstance(evidence, dict) else None
            base_expected = {"evidence_type", "evidence_channel", "comment_id", "body_sha256",
                             "owner_id", "created_at", "review_session_sha256", "predecessor_comment_id"}
            if evidence_type == "PASES_USER_REVIEW_DECISION_V1":
                expected = base_expected
                expected_channel = "delegated_github_relay"
            elif evidence_type == "PASES_USER_REVIEW_DECISION_V2":
                expected = base_expected | {"feedback_sha256", "plan_sha256"}
                expected_channel = "owner_local_tty_v1"
            elif evidence_type == "PASES_USER_REVIEW_DECISION_V3":
                expected = base_expected | {"feedback_sha256", "plan_sha256", "approval_scope_sha256"}
                expected_channel = "chat_confirmed_gh_v1"
            elif evidence_type == "PASES_USER_REVIEW_DECISION_V4":
                expected = base_expected | {"feedback_sha256", "plan_sha256", "approval_scope_sha256"}
                expected_channel = "operator_reported_cli_v1"
            else:
                expected = base_expected
                expected_channel = None
            if (not isinstance(self.selected_approval_evidence, dict)
                    or set(evidence) != expected
                    or evidence_type not in {
                        "PASES_USER_REVIEW_DECISION_V1", "PASES_USER_REVIEW_DECISION_V2",
                        "PASES_USER_REVIEW_DECISION_V3", "PASES_USER_REVIEW_DECISION_V4"}
                    or evidence["evidence_channel"] != expected_channel
                    or type(evidence["comment_id"]) is not int
                    or evidence["comment_id"] < 1
                    or type(evidence["owner_id"]) is not int
                    or evidence["owner_id"] < 1
                    or not isinstance(evidence["body_sha256"], str)
                    or not SHA256.fullmatch(evidence["body_sha256"])
                    or not isinstance(evidence["review_session_sha256"], str)
                    or not SHA256.fullmatch(evidence["review_session_sha256"])
                    or not isinstance(evidence["created_at"], str)
                    or (evidence["predecessor_comment_id"] is not None
                        and (type(evidence["predecessor_comment_id"]) is not int
                             or evidence["predecessor_comment_id"] < 1))
                    or self.selected_approval_event != "user-review-relay:"
                       + str(evidence["comment_id"])
                    or self.status != "APPROVED"):
                raise UserReviewError("invalid dedicated relay approval evidence")
            if (evidence_type in {"PASES_USER_REVIEW_DECISION_V2", "PASES_USER_REVIEW_DECISION_V3",
                                  "PASES_USER_REVIEW_DECISION_V4"}
                    and any(not isinstance(evidence.get(key), str) or not SHA256.fullmatch(evidence[key])
                            for key in ("feedback_sha256", "plan_sha256"))):
                raise UserReviewError("invalid owner-local User Review plan/feedback digests")
            if (evidence_type in {"PASES_USER_REVIEW_DECISION_V3", "PASES_USER_REVIEW_DECISION_V4"}
                    and (not isinstance(evidence.get("approval_scope_sha256"), str)
                         or not SHA256.fullmatch(evidence["approval_scope_sha256"]))):
                raise UserReviewError("invalid owner V3/V4 User Review scope digest")
            _time(evidence["created_at"])
        if self.selected_change_request_evidence is not None:
            evidence = self.selected_change_request_evidence
            expected = {
                "evidence_type", "evidence_channel", "comment_id", "body_sha256",
                "owner_id", "created_at", "review_session_sha256", "predecessor_comment_id",
                "feedback_sha256", "plan_sha256", "approval_scope_sha256",
                "session_adc_comment_id", "session_adc_sha256", "session_pr_head_sha40", "current_adc_comment_id",
                "current_adc_sha256", "source_head_sha40", "remediation_targets",
                "remediation_scope_sha256", "bootstrap",
            }
            targets = evidence.get("remediation_targets") if isinstance(evidence, dict) else None
            if (not isinstance(evidence, dict) or set(evidence) != expected
                    or evidence.get("evidence_type") != "PASES_USER_REVIEW_DECISION_V5"
                    or evidence.get("evidence_channel") != "operator_reported_cli_v1"
                    or self.status != "CHANGES_REQUESTED" or self.next_phase != "execution"
                    or self.feedback_sha256 != evidence.get("feedback_sha256")
                    or self.selected_approval_event is not None
                    or any(type(evidence.get(key)) is not int or evidence[key] < 1
                           for key in ("comment_id", "owner_id", "session_adc_comment_id",
                                       "current_adc_comment_id"))
                    or any(not isinstance(evidence.get(key), str) or not SHA256.fullmatch(evidence[key])
                           for key in ("body_sha256", "review_session_sha256", "feedback_sha256",
                                       "plan_sha256", "approval_scope_sha256", "session_adc_sha256",
                                       "current_adc_sha256", "remediation_scope_sha256"))
                    or any(not isinstance(evidence.get(key), str) or not SHA40.fullmatch(evidence[key])
                           for key in ("session_pr_head_sha40", "source_head_sha40"))
                    or type(evidence.get("bootstrap")) is not bool
                    or not isinstance(targets, list) or not targets
                    or any(not isinstance(item, str) or not item for item in targets)
                    or targets != sorted(set(targets))
                    or (evidence.get("predecessor_comment_id") is not None
                        and (type(evidence["predecessor_comment_id"]) is not int
                             or evidence["predecessor_comment_id"] < 1))):
                raise UserReviewError("invalid dedicated V5 User Review change-request evidence")
            _time(evidence["created_at"])
        return self

    @property
    def sha256(self) -> str:
        return hashlib.sha256(_canonical(self.as_dict())).hexdigest()

    def as_dict(self) -> dict[str, Any]:
        self.validate()
        value = {"status": self.status, "subject": self.subject.as_dict(),
                 "feedback_sha256": self.feedback_sha256, "reasons": list(self.reasons),
                 "next_phase": self.next_phase, "selected_approval_event": self.selected_approval_event,
                 "unresolved_thread_ids": list(self.unresolved_thread_ids)}
        if self.selected_approval_evidence is not None:
            value["selected_approval_evidence"] = self.selected_approval_evidence
        if self.selected_change_request_evidence is not None:
            value["selected_change_request_evidence"] = self.selected_change_request_evidence
        return value

    @classmethod
    def from_dict(cls, value: Any) -> "UserReviewResult":
        expected = {"feedback_sha256", "next_phase", "reasons", "selected_approval_event",
                    "status", "subject", "unresolved_thread_ids"}
        optional = {"selected_approval_evidence", "selected_change_request_evidence"}
        if not isinstance(value, dict) or set(value) not in (
                expected, expected | {"selected_approval_evidence"},
                expected | {"selected_change_request_evidence"}, expected | optional):
            raise UserReviewError("User Review result has unknown or missing fields")
        raw_subject = value["subject"]
        if not isinstance(raw_subject, dict) or set(raw_subject) != {"verification_subject", "readiness_sha256"}:
            raise UserReviewError("User Review subject is invalid")
        subject = UserReviewSubject(
            VerificationSubject.from_dict(raw_subject["verification_subject"]), raw_subject["readiness_sha256"]
        ).validate()
        if (not isinstance(value["reasons"], list)
                or not isinstance(value["unresolved_thread_ids"], list)):
            raise UserReviewError("User Review reasons or thread IDs are invalid")
        return cls(value["status"], subject, value["feedback_sha256"], tuple(value["reasons"]),
                   value["next_phase"], value["selected_approval_event"],
                   tuple(value["unresolved_thread_ids"]),
                   value.get("selected_approval_evidence"),
                   value.get("selected_change_request_evidence")).validate()


def validate_review_approval_feedback(snapshot: FeedbackSnapshot, participant_ids: Iterable[int], *,
                                      session_started_at: str | None = None,
                                      pr_author_user_id: int | None = None) -> None:
    """Reject current change requests from verified repository participants."""
    snapshot.validate()
    participants = frozenset(participant_ids)
    subject = snapshot.subject
    head = subject.verification_subject.pr_head_sha40
    if session_started_at is not None:
        started = _time(session_started_at)
        if any(row.deleted or (row.edited and _time(row.updated_at) >= started)
               for row in snapshot.events):
            raise UserReviewError("GitHub feedback was deleted or edited during this review session")
    if pr_author_user_id is not None and any(
            row.channel == "pr-review" and row.kind == "approved" and row.actor_id == pr_author_user_id
            for row in snapshot.events):
        raise UserReviewError("formal self-approval is not accepted as solo_owner User Review evidence")
    for row in snapshot.events:
        if (row.deleted or row.actor_type != "User" or row.actor_id not in participants
                or row.kind not in {"changes_requested", "blocked"}
                or not (row.head_sha40 == head or row.subject_sha256 == subject.sha256
                        or (row.channel == "pr-review" and row.head_sha40 is None))):
            continue
        # GitHub represents a dismissed formal review as blocked. A dismissal
        # removes that review's opinion, and a later approval by the same
        # reviewer supersedes an earlier request on the same commit.
        if row.channel == "pr-review" and row.kind == "blocked":
            continue
        if row.channel == "pr-review" and row.head_sha40 == head and any(
                later.channel == "pr-review" and later.kind == "approved"
                and later.actor_type == "User" and later.actor_id == row.actor_id
                and later.head_sha40 == head and not later.deleted and not later.edited
                and _time(later.created_at) > _time(row.created_at)
                for later in snapshot.events):
            continue
        raise UserReviewError("current subject has unresolved change requests or blocked reviews")


def validate_review_reconfirmation(snapshot: FeedbackSnapshot, approval: Any,
                                   owner_id: int, approved_snapshot: FeedbackSnapshot,
                                   participant_ids: Iterable[int] = ()) -> None:
    """Compare saved approved events with live feedback, including same-second additions."""
    from .user_review_relay import UserReviewRelayApproval
    if not isinstance(approval, UserReviewRelayApproval):
        raise UserReviewError("reconfirmation requires a preceding owner approval")
    snapshot.validate()
    approved_snapshot.validate()
    if (approved_snapshot.subject != snapshot.subject
            or feedback_digest(approved_snapshot.events) != approval.feedback_sha256):
        raise UserReviewError("saved approved feedback does not match the preceding approval")
    if snapshot.unresolved_thread_ids or approved_snapshot.unresolved_thread_ids:
        raise UserReviewError("unresolved review threads prevent reconfirmation")
    carriers = [row for row in snapshot.events if row.channel == "issue-comment"
                and row.event_id == str(approval.comment_id)]
    if (len(carriers) != 1 or carriers[0].body_sha256 != approval.body_sha256
            or carriers[0].actor_id != owner_id or carriers[0].actor_type != "User"
            or carriers[0].created_at != approval.created_at or carriers[0].updated_at != approval.created_at
            or carriers[0].edited or carriers[0].deleted
            or approval.owner_id != owner_id):
        raise UserReviewError("preceding approval is missing or changed")
    if any(row.deleted for row in snapshot.events):
        raise UserReviewError("edited or deleted feedback prevents reconfirmation")
    # The approval bound these exact events. Current permission cannot prove
    # that a historical author was a nonparticipant when approval was given.
    baseline = {(row.channel, row.event_id): row for row in approved_snapshot.events}
    current = {(row.channel, row.event_id): row for row in snapshot.events}
    carrier_key = (carriers[0].channel, carriers[0].event_id)
    if carrier_key in baseline or any(current.get(key) != row for key, row in baseline.items()):
        raise UserReviewError("preceding approval feedback was changed or deleted")
    additions = [row for key, row in current.items() if key not in baseline and key != carrier_key]
    if any(row.edited for row in additions):
        raise UserReviewError("edited or deleted feedback prevents reconfirmation")
    participants = frozenset(participant_ids) | {owner_id}
    additions = [row for row in additions if row.actor_type == "User" and row.actor_id in participants]
    if not additions:
        raise UserReviewError("reconfirmation requires new feedback")
    if any(row.channel != "pr-review" and row.kind in {"changes_requested", "blocked"}
           for row in additions):
        raise UserReviewError("unresolved human feedback prevents reconfirmation")
    validate_review_approval_feedback(snapshot, participants)

def _evaluate_typed_relay_review(
    session: UserReviewSession,
    readiness: ReadinessResult,
    current_pr_head_sha40: str,
    snapshot: "FeedbackSnapshot",
    *, review_mode: str | None, pr_author_user_id: int | None,
    repository_owner_user_id: int | None,
    authenticated_verifier_user_id: int | None,
    allowed_human_user_ids: Iterable[int],
    all_feedback_surfaces_read: bool,
    previous_feedback_sha256: str | None,
    new_scope_requested: bool,
    approval: Any,
    participant_ids: Iterable[int],
) -> UserReviewResult:
    """Keep delegated owner evidence separate from formal and attested chat."""
    from .user_review_relay import UserReviewRelayApproval, UserReviewRelayChangeRequest

    subject = session.subject
    rows = snapshot.events
    digest = feedback_digest(rows)
    reasons: list[str] = []
    if new_scope_requested:
        reasons.append("new requirements scope requires separate execution decision")
    if previous_feedback_sha256 is not None and previous_feedback_sha256 != digest:
        reasons.append("feedback snapshot changed since the previous decision")
    allowed = tuple(allowed_human_user_ids)
    if not isinstance(approval, UserReviewRelayApproval):
        if isinstance(approval, UserReviewRelayChangeRequest):
            reasons.append("V5 CHANGES_REQUESTED cannot satisfy a User Review approval")
        elif approval is not None:
            reasons.append("verified typed owner relay approval is missing")
    if review_mode != "solo_owner":
        reasons.append("relay approval requires solo_owner review mode")
    if (type(repository_owner_user_id) is not int or repository_owner_user_id <= 0
            or type(pr_author_user_id) is not int
            or pr_author_user_id != repository_owner_user_id
            or type(authenticated_verifier_user_id) is not int
            or authenticated_verifier_user_id <= 0
            or repository_owner_user_id not in allowed):
        reasons.append("repository owner, PR author, policy or read-only verifier identity mismatch")
    if (readiness.status != "PASS" or readiness.subject != subject.verification_subject
            or readiness.sha256 != subject.readiness_sha256
            or current_pr_head_sha40 != subject.verification_subject.pr_head_sha40):
        reasons.append("Review Readiness or current PR HEAD is stale")
    if not all_feedback_surfaces_read:
        reasons.append("GitHub feedback enumeration is incomplete")
    if snapshot.unresolved_thread_ids:
        reasons.append("unresolved GitHub review threads remain")
    try:
        validate_review_approval_feedback(snapshot, participant_ids, session_started_at=session.started_at,
                                          pr_author_user_id=pr_author_user_id)
    except UserReviewError as exc:
        reasons.append(str(exc))
    if isinstance(approval, UserReviewRelayApproval):
        if (approval.review_session_sha256 != session.sha256
                or approval.owner_id != repository_owner_user_id):
            reasons.append("relay owner or session does not match")
        try:
            if _time(approval.created_at) <= _time(session.started_at):
                reasons.append("relay approval predates or equals session start")
        except UserReviewError:
            reasons.append("invalid relay approval timestamp")
        matching = [row for row in rows
                    if row.channel == "issue-comment" and row.event_id == str(approval.comment_id)
                    and row.actor_id == approval.owner_id and row.actor_type == "User"
                    and row.body_sha256 == approval.body_sha256
                    and row.created_at == approval.created_at
                    and row.updated_at == approval.created_at and not row.edited and not row.deleted]
        if len(matching) != 1:
            reasons.append("dedicated carrier is absent or changed in complete feedback snapshot")
        feedback_bound = approval.evidence_type in {
            "PASES_USER_REVIEW_DECISION_V2", "PASES_USER_REVIEW_DECISION_V3",
            "PASES_USER_REVIEW_DECISION_V4",
        }
        if feedback_bound:
            prior_events = [row for row in rows
                            if not (row.channel == "issue-comment" and row.event_id == str(approval.comment_id))]
            if (not isinstance(approval.feedback_sha256, str)
                    or feedback_digest(prior_events) != approval.feedback_sha256):
                reasons.append("owner-local User Review approval is bound to a different prior feedback snapshot")
        # The digest covers every event before publication, including events in
        # the same GitHub timestamp second. Unbound V1 evidence still needs
        # the timestamp check.
        for row in (() if feedback_bound else rows):
            if (row.actor_id in allowed and row.kind in {"questions", "changes_requested", "blocked"}
                    and not (row.channel == "issue-comment" and row.event_id == str(approval.comment_id))
                    and _time(row.updated_at) >= _time(approval.created_at)):
                reasons.append("later unresolved human feedback supersedes relay approval")
    if reasons:
        return UserReviewResult("BLOCKED", subject, digest, tuple(dict.fromkeys(reasons)),
                                "user-review", None, snapshot.unresolved_thread_ids).validate()
    if approval is None:
        return UserReviewResult(
            "PENDING", subject, digest, ("awaiting verified owner User Review decision",),
            "user-review", None, snapshot.unresolved_thread_ids,
        ).validate()
    return UserReviewResult(
        "APPROVED", subject, digest, (), "user-review",
        "user-review-relay:" + str(approval.comment_id), snapshot.unresolved_thread_ids,
        approval.as_selected_evidence(),
    ).validate()


def _evaluate_typed_rework_review(
    session: UserReviewSession, readiness: ReadinessResult, current_pr_head_sha40: str,
    snapshot: "FeedbackSnapshot", *, review_mode: str | None,
    pr_author_user_id: int | None, repository_owner_user_id: int | None,
    authenticated_verifier_user_id: int | None, allowed_human_user_ids: Iterable[int],
    all_feedback_surfaces_read: bool, previous_feedback_sha256: str | None,
    new_scope_requested: bool, change_request: Any,
    separately_bound_feedback_events: Iterable[FeedbackEvent] = (),
) -> UserReviewResult:
    """Evaluate exact V5 evidence; only the recovery caller supplies separately bound events."""
    from .user_review_relay import UserReviewRelayChangeRequest

    subject = session.subject
    carrier_id = (str(change_request.comment_id)
                  if isinstance(change_request, UserReviewRelayChangeRequest) else None)
    separately_bound = tuple(separately_bound_feedback_events)
    separately_bound_keys = {(event.channel, event.event_id) for event in separately_bound
                             if isinstance(event, FeedbackEvent)}
    invalid_separately_bound = (
        len(separately_bound_keys) != len(separately_bound)
        or any(not isinstance(event, FeedbackEvent) or event.channel == "issue-comment"
               or not any(candidate == event for candidate in snapshot.events)
               for event in separately_bound)
    )
    if invalid_separately_bound:
        separately_bound_keys = set()
    prior_events = tuple(event for event in snapshot.events
                         if not (event.channel == "issue-comment" and event.event_id == carrier_id)
                         and (event.channel, event.event_id) not in separately_bound_keys)
    digest = feedback_digest(prior_events)
    reasons: list[str] = []
    if invalid_separately_bound:
        reasons.append("separately bound recovery feedback is missing, duplicated or changed")
    allowed = tuple(allowed_human_user_ids)
    if not isinstance(change_request, UserReviewRelayChangeRequest):
        reasons.append("verified exact V5 User Review rework decision is missing")
    if review_mode != "solo_owner":
        reasons.append("V5 rework decision requires solo_owner review mode")
    if (type(repository_owner_user_id) is not int or repository_owner_user_id <= 0
            or type(pr_author_user_id) is not int or pr_author_user_id != repository_owner_user_id
            or type(authenticated_verifier_user_id) is not int or authenticated_verifier_user_id <= 0
            or repository_owner_user_id not in allowed):
        reasons.append("repository owner, PR author, policy or read-only verifier identity mismatch")
    if (readiness.status != "PASS" or readiness.subject != subject.verification_subject
            or readiness.sha256 != subject.readiness_sha256
            or current_pr_head_sha40 != subject.verification_subject.pr_head_sha40):
        reasons.append("historical session Readiness or remote PR HEAD is stale")
    if not all_feedback_surfaces_read:
        reasons.append("GitHub feedback enumeration is incomplete")
    if snapshot.unresolved_thread_ids:
        reasons.append("unresolved GitHub review threads remain")
    if new_scope_requested:
        reasons.append("new scope requires a separate requirements decision")
    if isinstance(change_request, UserReviewRelayChangeRequest):
        if (change_request.review_session_sha256 != session.sha256
                or change_request.owner_id != repository_owner_user_id
                or change_request.feedback_sha256 != digest
                or (previous_feedback_sha256 is not None
                    and previous_feedback_sha256 != change_request.feedback_sha256)):
            reasons.append("V5 rework decision does not match this exact session and full feedback snapshot")
        carrier = [event for event in snapshot.events
                   if event.channel == "issue-comment" and event.event_id == str(change_request.comment_id)]
        if (len(carrier) != 1 or carrier[0].actor_id != change_request.owner_id
                or carrier[0].actor_type != "User"
                or carrier[0].body_sha256 != change_request.body_sha256
                or carrier[0].created_at != change_request.created_at
                or carrier[0].updated_at != change_request.created_at
                or carrier[0].edited or carrier[0].deleted):
            reasons.append("exact V5 carrier is absent or changed in the complete feedback snapshot")
    if reasons:
        return UserReviewResult("BLOCKED", subject, digest, tuple(dict.fromkeys(reasons)),
                                "user-review", None, snapshot.unresolved_thread_ids).validate()
    assert isinstance(change_request, UserReviewRelayChangeRequest)
    return UserReviewResult(
        "CHANGES_REQUESTED", subject, change_request.feedback_sha256,
        ("exact-scope owner rework decision requests execution",), "execution", None,
        snapshot.unresolved_thread_ids, None, change_request.as_selected_evidence(),
    ).validate()


def evaluate_user_review(
    subject: UserReviewSubject | UserReviewSession,
    readiness: ReadinessResult,
    current_pr_head_sha40: str,
    events: Iterable[FeedbackEvent] | "FeedbackSnapshot",
    *,
    allowed_human_user_ids: Iterable[int],
    review_mode: str | None = None,
    pr_author_user_id: int | None = None,
    repository_owner_user_id: int | None = None,
    authenticated_verifier_user_id: int | None = None,
    relay_approval: Any = None,
    previous_feedback_sha256: str | None = None,
    required_after: str | None = None,
    all_feedback_surfaces_read: bool = True,
    new_scope_requested: bool = False,
    unresolved_thread_ids: Iterable[str] = (),
    participant_ids: Iterable[int] = (),
) -> UserReviewResult:
    """Read-only gate. This function never calls GitHub or changes an Issue."""
    if review_mode is not None and review_mode not in {"solo_owner", "external_reviewer"}:
        raise UserReviewError("unsupported review mode")
    if isinstance(subject, UserReviewSession):
        session = subject.validate()
        if not isinstance(events, FeedbackSnapshot):
            raise UserReviewError("session evaluation requires a full FeedbackSnapshot")
        snapshot = events.validate()
        subject = session.subject
        from .user_review_relay import UserReviewRelayChangeRequest
        if snapshot.subject != subject:
            raise UserReviewError("feedback snapshot belongs to a different User Review subject")
        if isinstance(relay_approval, UserReviewRelayChangeRequest):
            return _evaluate_typed_rework_review(
                session, readiness, current_pr_head_sha40, snapshot,
                review_mode=review_mode, pr_author_user_id=pr_author_user_id,
                repository_owner_user_id=repository_owner_user_id,
                authenticated_verifier_user_id=authenticated_verifier_user_id,
                allowed_human_user_ids=allowed_human_user_ids,
                all_feedback_surfaces_read=all_feedback_surfaces_read,
                previous_feedback_sha256=previous_feedback_sha256,
                new_scope_requested=new_scope_requested, change_request=relay_approval,
            )
        if snapshot.subject != subject:
            raise UserReviewError("feedback snapshot belongs to a different User Review subject")
        if relay_approval is not None or review_mode == "solo_owner":
            return _evaluate_typed_relay_review(
                session, readiness, current_pr_head_sha40, snapshot,
                review_mode=review_mode, pr_author_user_id=pr_author_user_id,
                repository_owner_user_id=repository_owner_user_id,
                authenticated_verifier_user_id=authenticated_verifier_user_id,
                allowed_human_user_ids=allowed_human_user_ids,
                all_feedback_surfaces_read=all_feedback_surfaces_read,
                previous_feedback_sha256=previous_feedback_sha256,
                new_scope_requested=new_scope_requested,
                approval=relay_approval,
                participant_ids=frozenset(participant_ids) | ({repository_owner_user_id} if repository_owner_user_id else set()),
            )
        events = snapshot.events
        required_after = session.started_at
        unresolved_thread_ids = snapshot.unresolved_thread_ids
    subject.validate()
    rows = tuple(events)
    digest = feedback_digest(rows)
    ids = tuple(allowed_human_user_ids)
    if not ids or any(type(x) is not int or x < 1 for x in ids) or len(set(ids)) != len(ids):
        raise UserReviewError("trusted human user ID allowlist must be nonempty and unique")
    reasons: list[str] = []
    unresolved = tuple(sorted(set(unresolved_thread_ids)))
    if any(not isinstance(value, str) or not value for value in unresolved):
        raise UserReviewError("unresolved review thread IDs must be non-empty strings")
    if not isinstance(readiness, ReadinessResult):
        reasons.append("Review Readiness is missing")
    else:
        readiness.validate()
        if (readiness.status != "PASS" or readiness.subject != subject.verification_subject
                or readiness.sha256 != subject.readiness_sha256):
            reasons.append("current exact-subject Review Readiness PASS is missing or stale")
    if not isinstance(current_pr_head_sha40, str) or not SHA40.fullmatch(current_pr_head_sha40):
        reasons.append("current PR HEAD is invalid")
    elif current_pr_head_sha40 != subject.verification_subject.pr_head_sha40:
        reasons.append("PR HEAD changed; approval is stale")
    if not all_feedback_surfaces_read:
        reasons.append("GitHub feedback enumeration is incomplete")
    if required_after is not None:
        _time(required_after)
    if previous_feedback_sha256 is not None and previous_feedback_sha256 != digest:
        reasons.append("feedback snapshot changed since the previous decision")
    deletion_times = [event.deleted_at for event in rows if event.deleted and event.deleted_at is not None]
    if unresolved:
        reasons.append("unresolved GitHub review threads remain")
    eligible = [event for event in rows if event.actor_id in ids and event.actor_type == "User"
                and not (review_mode == "solo_owner" and event.channel == "pr-review"
                         and event.actor_id == pr_author_user_id)
                and not event.deleted and (event.channel != "chat" or
                    (event.host_attestation_sha256 is not None and event.subject_sha256 == subject.sha256))]
    eligible.sort(key=lambda x: (_time(x.updated_at), _time(x.created_at), x.channel, x.event_id))
    latest = eligible[-1] if eligible else None
    if deletion_times and (latest is None or _time(latest.updated_at) <= max(_time(value) for value in deletion_times)):
        reasons.append("GitHub feedback was deleted; prior approval is invalid")
    if latest and latest.kind == "approved":
        if required_after is not None and _time(latest.updated_at) <= _time(required_after):
            reasons.append("latest approval predates or is simultaneous with this exact User Review session")
        if latest.edited:
            reasons.append("latest formal approval was edited; a fresh approval is required")
        if any(event.kind == "questions" and _time(event.updated_at) >= _time(latest.updated_at)
               for event in eligible):
            reasons.append("authorized human questions are not resolved by a later formal approval")
    if new_scope_requested:
        return UserReviewResult("CHANGES_REQUESTED", subject, digest,
                                tuple(reasons + ["change requires new requirements decision"]),
                                "requirements", None, unresolved).validate()
    if latest and latest.kind == "changes_requested":
        if latest.edited and latest.channel in {"pr-comment", "diff-comment"}:
            reasons.append("latest change request comment was edited; a fresh command is required")
        elif latest.head_sha40 != current_pr_head_sha40:
            reasons.append("latest change request targets a stale PR HEAD")
        elif required_after is not None and _time(latest.updated_at) <= _time(required_after):
            reasons.append("latest change request predates or is simultaneous with this exact User Review session")
        else:
            return UserReviewResult("CHANGES_REQUESTED", subject, digest,
                                    tuple(reasons + ["authorized user requested changes; reuse same PR"]),
                                    "execution", None, unresolved).validate()
    if (latest and latest.channel in {"pr-review", "chat"} and latest.kind == "approved"
            and latest.head_sha40 == current_pr_head_sha40 and not reasons):
        return UserReviewResult("APPROVED", subject, digest, (), "user-review",
                                f"{latest.channel}:{latest.event_id}", unresolved).validate()
    if latest and latest.kind == "approved" and latest.head_sha40 != current_pr_head_sha40:
        reasons.append("latest human approval targets a stale or missing commit")
    if not latest:
        reasons.append("no eligible authenticated human GitHub PR review")
    if latest and latest.kind in {"blocked", "pending"}:
        reasons.append("latest human review is blocked or pending")
    if latest and latest.kind == "questions":
        reasons.append("latest authorized human feedback contains questions; approval is still required")
    status = "BLOCKED" if reasons and any(
        token in reason for reason in reasons
        for token in ("stale", "missing", "changed", "incomplete", "deleted", "edited", "unresolved", "predates")
    ) else "PENDING"
    return UserReviewResult(status, subject, digest, tuple(reasons or ["no explicit current user approval"]),
                            "user-review", None, unresolved).validate()


def reject_unattested_chat_event(_: Any) -> None:
    """The CLI/filesystem has no authenticated host identity capability."""
    raise UserReviewError("UNVERIFIABLE_CHAT_IDENTITY: only a trusted direct host event can assert chat provenance")


def capture_authenticated_chat_event(payload: Any, host_verifier: Any) -> FeedbackEvent:
    """Convert a direct host event only after an installed host adapter verifies its provenance.

    The verifier is a capability supplied by the active chat host, not data from
    the event itself or a CLI file. It returns a structured assertion after
    checking the author, direct conversation, quote/attachment state, and the
    explicit decision produced by the host UI.
    """
    if not callable(host_verifier):
        return reject_unattested_chat_event(payload)
    try:
        assertion = host_verifier(payload)
    except Exception as exc:
        raise UserReviewError("UNVERIFIABLE_CHAT_IDENTITY: host provenance check failed") from exc
    required = {"event_id", "actor_id", "actor_login", "actor_type", "created_at", "updated_at",
                "decision", "conversation_ref", "body_sha256", "attestation_sha256",
                "is_direct", "is_quoted", "has_attachments", "author_is_current_user", "head_sha40",
                "subject_sha256"}
    if not isinstance(assertion, dict) or set(assertion) != required:
        raise UserReviewError("UNVERIFIABLE_CHAT_IDENTITY: host assertion is incomplete")
    if (assertion["is_direct"] is not True or assertion["is_quoted"] is not False
            or assertion["has_attachments"] is not False or assertion["author_is_current_user"] is not True):
        raise UserReviewError("UNVERIFIABLE_CHAT_IDENTITY: chat event is not a direct unquoted user decision")
    event = FeedbackEvent(
        "chat", assertion["event_id"], assertion["actor_id"], assertion["actor_login"],
        assertion["actor_type"], assertion["created_at"], assertion["updated_at"],
        assertion["decision"], assertion["head_sha40"], assertion["body_sha256"],
        assertion["conversation_ref"], False, None, assertion["attestation_sha256"],
        subject_sha256=assertion["subject_sha256"],
    )
    return event.validate()


def add_authenticated_chat_event(
    snapshot: "FeedbackSnapshot", session: UserReviewSession, payload: Any,
    host_verifier: Any,
) -> "FeedbackSnapshot":
    """Attach a verified direct chat decision to the current GitHub feedback snapshot."""
    snapshot.validate()
    session.validate()
    if snapshot.subject != session.subject:
        raise UserReviewError("chat decision and feedback snapshot belong to different review sessions")
    event = capture_authenticated_chat_event(payload, host_verifier)
    if event.subject_sha256 != session.subject.sha256:
        raise UserReviewError("chat decision belongs to a stale or different User Review subject")
    if _time(event.updated_at) <= _time(session.started_at):
        raise UserReviewError("chat decision predates or is simultaneous with this exact User Review session")
    events = {(item.channel, item.event_id): item for item in snapshot.events}
    key = (event.channel, event.event_id)
    if key in events and events[key] != event:
        raise UserReviewError("host chat event ID conflicts with existing feedback bytes")
    events[key] = event
    observed_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    return FeedbackSnapshot(session.subject, tuple(sorted(events.values(), key=lambda item: (item.channel, item.event_id))),
                            snapshot.unresolved_thread_ids, observed_at).validate()


@dataclass(frozen=True)
class FeedbackSnapshot:
    """Immutable readback of all GitHub feedback surfaces for one User Review subject."""

    subject: UserReviewSubject
    events: tuple[FeedbackEvent, ...]
    unresolved_thread_ids: tuple[str, ...]
    observed_at: str

    def validate(self) -> "FeedbackSnapshot":
        self.subject.validate()
        if type(self.events) is not tuple or any(not isinstance(row, FeedbackEvent) for row in self.events):
            raise UserReviewError("feedback snapshot events are invalid")
        for row in self.events:
            row.validate()
        keys = [(row.channel, row.event_id) for row in self.events]
        if keys != sorted(set(keys)):
            raise UserReviewError("feedback snapshot rows must be sorted and unique")
        if (type(self.unresolved_thread_ids) is not tuple
                or self.unresolved_thread_ids != tuple(sorted(set(self.unresolved_thread_ids)))
                or any(not isinstance(x, str) or not x for x in self.unresolved_thread_ids)):
            raise UserReviewError("feedback snapshot unresolved thread IDs are invalid")
        _time(self.observed_at)
        return self

    def payload(self) -> dict[str, Any]:
        self.validate()
        return {"events": [row.as_dict() for row in self.events],
                "observed_at": self.observed_at,
                "schema": "PASES_USER_REVIEW_FEEDBACK_V1",
                "subject": self.subject.as_dict(),
                "unresolved_thread_ids": list(self.unresolved_thread_ids)}

    @property
    def sha256(self) -> str:
        return hashlib.sha256(_canonical(self.payload())).hexdigest()

    def to_bytes(self) -> bytes:
        value = self.payload()
        value["snapshot_sha256"] = self.sha256
        return _canonical(value) + b"\n"

    @classmethod
    @_saved_record("feedback snapshot")
    def from_bytes(cls, raw: bytes) -> "FeedbackSnapshot":
        try:
            value = json.loads(raw.decode("utf-8", errors="strict"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise UserReviewError("feedback snapshot is not valid UTF-8 JSON") from exc
        expected = {"events", "observed_at", "schema", "snapshot_sha256", "subject", "unresolved_thread_ids"}
        if not isinstance(value, dict) or set(value) != expected or value.get("schema") != "PASES_USER_REVIEW_FEEDBACK_V1":
            raise UserReviewError("feedback snapshot has unknown or missing fields")
        subject_raw = value["subject"]
        if not isinstance(subject_raw, dict) or set(subject_raw) != {"verification_subject", "readiness_sha256"}:
            raise UserReviewError("feedback snapshot subject is invalid")
        subject = UserReviewSubject(VerificationSubject.from_dict(subject_raw["verification_subject"]),
                                    subject_raw["readiness_sha256"]).validate()
        events = tuple(FeedbackEvent(**row) for row in value["events"] if isinstance(row, dict))
        if len(events) != len(value["events"]):
            raise UserReviewError("feedback snapshot contains a malformed event")
        snapshot = cls(subject, events, tuple(value["unresolved_thread_ids"]), value["observed_at"]).validate()
        if value["snapshot_sha256"] != snapshot.sha256 or snapshot.to_bytes() != raw:
            raise UserReviewError("feedback snapshot digest or canonical bytes do not match")
        return snapshot


def merge_feedback_history(previous: FeedbackSnapshot | None, current: FeedbackSnapshot) -> FeedbackSnapshot:
    """Preserve deletions and edits from API snapshots as immutable tombstones."""
    current.validate()
    if previous is None:
        return current
    previous.validate()
    if previous.subject != current.subject:
        raise UserReviewError("feedback history belongs to another exact User Review subject")
    live = {(event.channel, event.event_id): event for event in current.events}
    for old in previous.events:
        key = (old.channel, old.event_id)
        if key not in live:
            if old.channel == "chat":
                # Chat events are supplied by the host adapter, not a GitHub collection.
                live[key] = old
            else:
                live[key] = FeedbackEvent(**{**old.as_dict(), "deleted": True,
                                             "deleted_at": current.observed_at})
        elif old != live[key] and not live[key].edited:
            live[key] = FeedbackEvent(**{**live[key].as_dict(), "edited": True})
    return FeedbackSnapshot(current.subject, tuple(sorted(live.values(), key=lambda x: (x.channel, x.event_id))),
                            current.unresolved_thread_ids, current.observed_at).validate()


def feedback_snapshot_path(root: Path, snapshot: FeedbackSnapshot) -> Path:
    snapshot.validate()
    return Path(root).absolute() / ".p_ases" / "user-review" / str(snapshot.subject.verification_subject.issue_number) / snapshot.subject.sha256 / f"{snapshot.sha256}.json"


def review_session_path(root: Path, session: UserReviewSession | UserReviewSubject) -> Path:
    subject = session.subject if isinstance(session, UserReviewSession) else session
    subject.validate()
    return (Path(root).absolute() / ".p_ases" / "user-review"
            / str(subject.verification_subject.issue_number) / subject.sha256 / "session.json")


def read_review_session(path: Path) -> UserReviewSession:
    location = Path(path)
    if path_has_symlink(location):
        raise UserReviewError("User Review session path must not traverse a symbolic link")
    try:
        return UserReviewSession.from_bytes(location.read_bytes())
    except OSError as exc:
        raise UserReviewError("User Review session is missing or unreadable") from exc


def write_review_session(path: Path, session: UserReviewSession) -> UserReviewSession:
    session.validate()
    destination = Path(path)
    if path_has_symlink(destination):
        raise UserReviewError("User Review session path must not traverse a symbolic link")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if path_has_symlink(destination):
        raise UserReviewError("User Review session path must not traverse a symbolic link")
    raw = session.to_bytes()
    if destination.exists():
        prior = read_review_session(destination)
        if prior.subject != session.subject:
            raise UserReviewError("User Review session path belongs to another exact subject")
        return prior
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
            prior = read_review_session(destination)
            if prior.subject != session.subject:
                raise UserReviewError("User Review session path belongs to another exact subject")
            return prior
        finally:
            temporary.unlink(missing_ok=True)
    except OSError as exc:
        try:
            os.close(descriptor)
        except OSError:
            pass
        temporary.unlink(missing_ok=True)
        raise UserReviewError("could not atomically store User Review session") from exc
    if read_review_session(destination) != session:
        raise UserReviewError("User Review session readback changed")
    return session


def read_feedback_snapshot(path: Path) -> FeedbackSnapshot:
    location = Path(path)
    if path_has_symlink(location):
        raise UserReviewError("feedback snapshot path must not traverse a symbolic link")
    try:
        return FeedbackSnapshot.from_bytes(location.read_bytes())
    except OSError as exc:
        raise UserReviewError("feedback snapshot is missing or unreadable") from exc


def write_feedback_snapshot(path: Path, snapshot: FeedbackSnapshot) -> str:
    snapshot.validate()
    destination = Path(path)
    if path_has_symlink(destination):
        raise UserReviewError("feedback snapshot path must not traverse a symbolic link")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if path_has_symlink(destination):
        raise UserReviewError("feedback snapshot path must not traverse a symbolic link")
    raw = snapshot.to_bytes()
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
            if destination.is_symlink() or destination.read_bytes() != raw:
                raise UserReviewError("feedback snapshot identity exists with different bytes")
        finally:
            temporary.unlink(missing_ok=True)
    except OSError as exc:
        try:
            os.close(descriptor)
        except OSError:
            pass
        temporary.unlink(missing_ok=True)
        raise UserReviewError("could not atomically store feedback snapshot") from exc
    if read_feedback_snapshot(destination) != snapshot:
        raise UserReviewError("feedback snapshot readback changed")
    return snapshot.sha256


@dataclass(frozen=True)
class ParentReviewSubject:
    """Frozen human review scope after all parent Integration gates pass."""

    repository: str
    parent_issue_number: int
    parent_adc_sha256: str
    child_merge_set: tuple[tuple[int, str], ...]
    integration_evidence_digest: str

    def validate(self) -> "ParentReviewSubject":
        if not isinstance(self.repository, str) or not REPOSITORY.fullmatch(self.repository):
            raise UserReviewError("parent User Review repository is invalid")
        if type(self.parent_issue_number) is not int or self.parent_issue_number != 26:
            raise UserReviewError("parent User Review is fixed to migration Issue #26")
        if not isinstance(self.parent_adc_sha256, str) or not SHA256.fullmatch(self.parent_adc_sha256):
            raise UserReviewError("parent User Review needs the approved parent ADC digest")
        if (type(self.child_merge_set) is not tuple
                or any(type(row) is not tuple or len(row) != 2 or type(row[0]) is not int
                       or not isinstance(row[1], str) or not SHA40.fullmatch(row[1])
                       for row in self.child_merge_set)
                or tuple(issue for issue, _sha in self.child_merge_set) != PARENT_REVIEW_CHILD_ISSUES
                or len({sha for _issue, sha in self.child_merge_set}) != len(self.child_merge_set)):
            raise UserReviewError("parent User Review needs the exact frozen child and merge SHA set")
        if (not isinstance(self.integration_evidence_digest, str)
                or not SHA256.fullmatch(self.integration_evidence_digest)):
            raise UserReviewError("parent User Review needs the exact Integration evidence digest")
        return self

    def as_dict(self) -> dict[str, Any]:
        self.validate()
        return {"schema": "PASES_PARENT_USER_REVIEW_SUBJECT_V1",
                "repository": self.repository, "parent_issue_number": self.parent_issue_number,
                "parent_adc_sha256": self.parent_adc_sha256,
                "child_merge_set": [{"issue_number": issue, "merge_sha40": sha}
                                    for issue, sha in self.child_merge_set],
                "integration_evidence_digest": self.integration_evidence_digest}

    @property
    def sha256(self) -> str:
        return hashlib.sha256(_canonical(self.as_dict())).hexdigest()

    @classmethod
    def from_dict(cls, value: Any) -> "ParentReviewSubject":
        expected = {"schema", "repository", "parent_issue_number", "parent_adc_sha256",
                    "child_merge_set", "integration_evidence_digest"}
        if not isinstance(value, dict) or set(value) != expected or value.get("schema") != "PASES_PARENT_USER_REVIEW_SUBJECT_V1":
            raise UserReviewError("parent User Review subject has unknown or missing fields")
        rows = value["child_merge_set"]
        if not isinstance(rows, list) or any(not isinstance(row, dict) or set(row) != {"issue_number", "merge_sha40"}
                                             for row in rows):
            raise UserReviewError("parent User Review child merge set is malformed")
        return cls(value["repository"], value["parent_issue_number"], value["parent_adc_sha256"],
                   tuple((row["issue_number"], row["merge_sha40"]) for row in rows),
                   value["integration_evidence_digest"]).validate()


@dataclass(frozen=True)
class ParentUserReviewSession:
    subject: ParentReviewSubject
    started_at: str

    def validate(self) -> "ParentUserReviewSession":
        self.subject.validate()
        _time(self.started_at)
        return self

    def as_dict(self) -> dict[str, Any]:
        self.validate()
        return {"schema": "PASES_PARENT_USER_REVIEW_SESSION_V1", "started_at": self.started_at,
                "subject": self.subject.as_dict()}

    @property
    def sha256(self) -> str:
        return hashlib.sha256(_canonical(self.as_dict())).hexdigest()

    def to_bytes(self) -> bytes:
        return _canonical({**self.as_dict(), "session_sha256": self.sha256}) + b"\n"

    @classmethod
    @_saved_record("parent User Review session")
    def from_bytes(cls, raw: bytes) -> "ParentUserReviewSession":
        try:
            value = json.loads(raw.decode("utf-8", errors="strict"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise UserReviewError("parent User Review session is not valid UTF-8 JSON") from exc
        if (not isinstance(value, dict) or set(value) != {"schema", "started_at", "subject", "session_sha256"}
                or value.get("schema") != "PASES_PARENT_USER_REVIEW_SESSION_V1"):
            raise UserReviewError("parent User Review session has unknown or missing fields")
        session = cls(ParentReviewSubject.from_dict(value["subject"]), value["started_at"]).validate()
        if value["session_sha256"] != session.sha256 or session.to_bytes() != raw:
            raise UserReviewError("parent User Review session digest or bytes do not match")
        return session


@dataclass(frozen=True)
class ParentFeedbackSnapshot:
    subject: ParentReviewSubject
    events: tuple[FeedbackEvent, ...]
    observed_at: str

    def validate(self) -> "ParentFeedbackSnapshot":
        self.subject.validate()
        if type(self.events) is not tuple or any(not isinstance(row, FeedbackEvent) for row in self.events):
            raise UserReviewError("parent User Review feedback rows are invalid")
        for event in self.events:
            event.validate()
            if event.channel != "issue-comment":
                raise UserReviewError("parent User Review accepts only parent Issue comments")
        keys = [(event.channel, event.event_id) for event in self.events]
        if keys != sorted(set(keys)):
            raise UserReviewError("parent User Review feedback rows must be sorted and unique")
        _time(self.observed_at)
        return self

    def payload(self) -> dict[str, Any]:
        self.validate()
        return {"schema": "PASES_PARENT_USER_REVIEW_FEEDBACK_V1",
                "subject": self.subject.as_dict(), "events": [event.as_dict() for event in self.events],
                "observed_at": self.observed_at}

    @property
    def sha256(self) -> str:
        return hashlib.sha256(_canonical(self.payload())).hexdigest()

    def to_bytes(self) -> bytes:
        return _canonical({**self.payload(), "snapshot_sha256": self.sha256}) + b"\n"

    @classmethod
    @_saved_record("parent User Review feedback")
    def from_bytes(cls, raw: bytes) -> "ParentFeedbackSnapshot":
        try:
            value = json.loads(raw.decode("utf-8", errors="strict"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise UserReviewError("parent User Review feedback is not valid UTF-8 JSON") from exc
        expected = {"schema", "subject", "events", "observed_at", "snapshot_sha256"}
        if (not isinstance(value, dict) or set(value) != expected
                or value.get("schema") != "PASES_PARENT_USER_REVIEW_FEEDBACK_V1"
                or not isinstance(value["events"], list)):
            raise UserReviewError("parent User Review feedback has unknown or missing fields")
        events = tuple(FeedbackEvent(**row) for row in value["events"] if isinstance(row, dict))
        if len(events) != len(value["events"]):
            raise UserReviewError("parent User Review feedback has a malformed event")
        snapshot = cls(ParentReviewSubject.from_dict(value["subject"]), events, value["observed_at"]).validate()
        if value["snapshot_sha256"] != snapshot.sha256 or snapshot.to_bytes() != raw:
            raise UserReviewError("parent User Review feedback digest or bytes do not match")
        return snapshot


@dataclass(frozen=True)
class ParentUserReviewResult:
    status: str
    subject: ParentReviewSubject
    feedback_sha256: str
    reasons: tuple[str, ...]
    selected_decision_event: str | None = None

    def validate(self) -> "ParentUserReviewResult":
        self.subject.validate()
        if self.status not in {"PENDING", "CHANGES_REQUESTED", "BLOCKED", "APPROVED"}:
            raise UserReviewError("parent User Review status is invalid")
        if not isinstance(self.feedback_sha256, str) or not SHA256.fullmatch(self.feedback_sha256):
            raise UserReviewError("parent User Review feedback digest is invalid")
        if type(self.reasons) is not tuple or any(not isinstance(row, str) or not row for row in self.reasons):
            raise UserReviewError("parent User Review reasons are invalid")
        if self.status == "APPROVED" and (self.reasons or not self.selected_decision_event):
            raise UserReviewError("parent User Review approval needs one proven decision and no reasons")
        if self.status != "APPROVED" and not self.reasons:
            raise UserReviewError("non-approved parent User Review needs a reason")
        return self

    def as_dict(self) -> dict[str, Any]:
        self.validate()
        return {"status": self.status, "subject": self.subject.as_dict(),
                "feedback_sha256": self.feedback_sha256, "reasons": list(self.reasons),
                "selected_decision_event": self.selected_decision_event}

    @property
    def sha256(self) -> str:
        return hashlib.sha256(_canonical(self.as_dict())).hexdigest()


def evaluate_parent_user_review(
    subject: ParentReviewSubject,
    session: ParentUserReviewSession,
    events: Iterable[FeedbackEvent],
    *,
    allowed_human_user_ids: Iterable[int],
    all_feedback_read: bool = True,
) -> ParentUserReviewResult:
    """Evaluate a parent Issue decision after exact-subject Integration PASS."""
    subject.validate()
    session.validate()
    if session.subject != subject:
        raise UserReviewError("parent User Review session belongs to a stale Integration subject")
    rows = tuple(events)
    digest = feedback_digest(rows)
    ids = tuple(allowed_human_user_ids)
    if not ids or any(type(row) is not int or row < 1 for row in ids) or len(set(ids)) != len(ids):
        raise UserReviewError("trusted parent reviewer ID must be nonempty and unique")
    reasons: list[str] = []
    if not all_feedback_read:
        reasons.append("parent Issue feedback readback is incomplete")
    deletion_times = [event.deleted_at for event in rows if event.deleted
                     and event.subject_sha256 == subject.sha256 and event.deleted_at is not None]
    eligible = [event for event in rows if event.channel == "issue-comment" and event.actor_id in ids
                and event.actor_type == "User" and event.subject_sha256 == subject.sha256]
    eligible.sort(key=lambda event: (_time(event.updated_at), _time(event.created_at), event.event_id))
    latest = eligible[-1] if eligible else None
    if deletion_times and (latest is None or _time(latest.updated_at) <= max(_time(value) for value in deletion_times)):
        reasons.append("parent Issue decision was deleted; prior approval is invalid")
        return ParentUserReviewResult("BLOCKED", subject, digest, tuple(reasons)).validate()
    if reasons:
        return ParentUserReviewResult("BLOCKED", subject, digest, tuple(reasons)).validate()
    if latest is None:
        reasons.append("no exact-subject parent Issue decision by the authenticated human")
        return ParentUserReviewResult("PENDING", subject, digest, tuple(reasons)).validate()
    if latest.deleted:
        reasons.append("latest parent Issue decision was deleted")
        return ParentUserReviewResult("BLOCKED", subject, digest, tuple(reasons)).validate()
    if _time(latest.updated_at) <= _time(session.started_at):
        reasons.append("parent Issue decision predates or is simultaneous with this Integration-bound User Review session")
        return ParentUserReviewResult("PENDING", subject, digest, tuple(reasons)).validate()
    if latest.edited:
        reasons.append("parent Issue decision was edited; a fresh decision is required")
        return ParentUserReviewResult("BLOCKED", subject, digest, tuple(reasons)).validate()
    if latest.kind == "changes_requested":
        return ParentUserReviewResult("CHANGES_REQUESTED", subject, digest,
                                      ("authenticated human requested a new parent Integration review",),
                                      f"issue-comment:{latest.event_id}").validate()
    if latest.kind != "approved":
        return ParentUserReviewResult("PENDING", subject, digest,
                                      ("parent User Review needs an explicit exact-subject approval",)).validate()
    return ParentUserReviewResult("APPROVED", subject, digest, (),
                                  f"issue-comment:{latest.event_id}").validate()


def parent_review_session_path(root: Path, session: ParentUserReviewSession | ParentReviewSubject) -> Path:
    subject = session.subject if isinstance(session, ParentUserReviewSession) else session
    subject.validate()
    return (Path(root).absolute() / ".p_ases" / "user-review" / str(subject.parent_issue_number)
            / subject.sha256 / "parent-session.json")


def read_parent_review_session(path: Path) -> ParentUserReviewSession:
    location = Path(path)
    if path_has_symlink(location):
        raise UserReviewError("parent User Review session path must not traverse a symbolic link")
    try:
        return ParentUserReviewSession.from_bytes(location.read_bytes())
    except OSError as exc:
        raise UserReviewError("parent User Review session is missing or unreadable") from exc


def write_parent_review_session(path: Path, session: ParentUserReviewSession) -> ParentUserReviewSession:
    session.validate()
    destination = Path(path)
    if path_has_symlink(destination):
        raise UserReviewError("parent User Review session path must not traverse a symbolic link")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if path_has_symlink(destination):
        raise UserReviewError("parent User Review session path must not traverse a symbolic link")
    raw = session.to_bytes()
    if destination.exists():
        prior = read_parent_review_session(destination)
        if prior.subject != session.subject:
            raise UserReviewError("parent User Review session path belongs to another subject")
        return prior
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
            prior = read_parent_review_session(destination)
            if prior.subject != session.subject:
                raise UserReviewError("parent User Review session path belongs to another subject")
            return prior
        finally:
            temporary.unlink(missing_ok=True)
    except OSError as exc:
        try:
            os.close(descriptor)
        except OSError:
            pass
        temporary.unlink(missing_ok=True)
        raise UserReviewError("could not atomically store parent User Review session") from exc
    if read_parent_review_session(destination) != session:
        raise UserReviewError("parent User Review session readback changed")
    return session


def parent_feedback_snapshot_path(root: Path, snapshot: ParentFeedbackSnapshot) -> Path:
    snapshot.validate()
    return (Path(root).absolute() / ".p_ases" / "user-review" / str(snapshot.subject.parent_issue_number)
            / snapshot.subject.sha256 / f"{snapshot.sha256}.json")


def read_parent_feedback_snapshot(path: Path) -> ParentFeedbackSnapshot:
    location = Path(path)
    if path_has_symlink(location):
        raise UserReviewError("parent User Review feedback path must not traverse a symbolic link")
    try:
        return ParentFeedbackSnapshot.from_bytes(location.read_bytes())
    except OSError as exc:
        raise UserReviewError("parent User Review feedback is missing or unreadable") from exc


def write_parent_feedback_snapshot(path: Path, snapshot: ParentFeedbackSnapshot) -> str:
    snapshot.validate()
    destination = Path(path)
    if path_has_symlink(destination):
        raise UserReviewError("parent User Review feedback path must not traverse a symbolic link")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if path_has_symlink(destination):
        raise UserReviewError("parent User Review feedback path must not traverse a symbolic link")
    raw = snapshot.to_bytes()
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
            if destination.is_symlink() or destination.read_bytes() != raw:
                raise UserReviewError("parent User Review feedback identity exists with different bytes")
        finally:
            temporary.unlink(missing_ok=True)
    except OSError as exc:
        try:
            os.close(descriptor)
        except OSError:
            pass
        temporary.unlink(missing_ok=True)
        raise UserReviewError("could not atomically store parent User Review feedback") from exc
    if read_parent_feedback_snapshot(destination) != snapshot:
        raise UserReviewError("parent User Review feedback readback changed")
    return snapshot.sha256


def merge_parent_feedback_history(
    previous: ParentFeedbackSnapshot | None, current: ParentFeedbackSnapshot,
) -> ParentFeedbackSnapshot:
    current.validate()
    if previous is None:
        return current
    previous.validate()
    if previous.subject != current.subject:
        raise UserReviewError("parent User Review history belongs to another Integration subject")
    live = {(event.channel, event.event_id): event for event in current.events}
    for old in previous.events:
        key = (old.channel, old.event_id)
        if key not in live:
            live[key] = FeedbackEvent(**{**old.as_dict(), "deleted": True,
                                         "deleted_at": current.observed_at})
        elif old != live[key] and not live[key].edited:
            live[key] = FeedbackEvent(**{**live[key].as_dict(), "edited": True})
    return ParentFeedbackSnapshot(current.subject,
                                  tuple(sorted(live.values(), key=lambda event: (event.channel, event.event_id))),
                                  current.observed_at).validate()
