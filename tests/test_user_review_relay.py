"""Contract tests for the dedicated self-authored User Review relay evidence.

The relay runtime remains gated on Issue #63's successor ADC and phase evidence.
These tests define the verifier, evaluator, and persistence contract in advance.
"""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.delivery import ReadinessResult
from p_ases.evidence_store import VerificationSubject
from p_ases.cli import (
    OwnerAuthorizationError, _read_review_record, _verified_rework_feedback_events,
    _verified_bootstrap_additional_post_v5_feedback_event, _verified_rework_feedback_scope,
    _verify_rework_prior_approval,
)
from p_ases.github import GitHubError, ReadOnlyGitHub
from p_ases.owner_authorization import BOOTSTRAP_REWORK_ADDITIONAL_POST_V5_FEEDBACK
from p_ases.user_review import (
    FeedbackEvent,
    FeedbackSnapshot,
    UserReviewError,
    UserReviewResult,
    UserReviewSession,
    UserReviewSubject,
    evaluate_user_review,
    feedback_digest,
    _evaluate_typed_rework_review,
)
from p_ases.user_review_relay import (
    USER_REVIEW_DECISION_SCHEMA,
    USER_REVIEW_DECISION_SCHEMA_V2,
    USER_REVIEW_DECISION_SCHEMA_V3,
    USER_REVIEW_DECISION_SCHEMA_V4,
    USER_REVIEW_DECISION_SCHEMA_V5,
    USER_REVIEW_REWORK_RECOVERY_SCHEMA_V1,
    UserReviewDecisionHistory,
    UserReviewRelayChangeRequest,
    UserReviewRelayApproval,
    UserReviewRelayError,
    publish_operator_reported_user_review_rework_decision,
    has_user_review_decision_marker,
    parse_user_review_decision,
    parse_user_review_rework_recovery,
    publish_owner_local_user_review_decision,
    publish_operator_reported_user_review_decision,
    user_review_decision_v4_body,
    user_review_decision_v5_body,
    user_review_rework_recovery_body,
    has_user_review_rework_recovery_marker,
    publish_operator_reported_user_review_rework_recovery,
    verify_user_review_decision_history,
    verify_user_review_rework_history,
    verify_user_review_rework_recovery_history,
)


REPOSITORY = "puchinya/ai-agent-workflow"
ISSUE_NUMBER = 63
PR_NUMBER = 64
OWNER_ID = 3744776
READ_ONLY_VERIFIER_ID = 91827364
ADC_SHA256 = "c" * 64
PLAN_SHA256 = "e" * 64
PR_HEAD_SHA40 = "d" * 40
SESSION_STARTED_AT = "2026-10-17T09:00:00Z"
COMMENT_CREATED_AT = "2026-10-17T09:01:00Z"

VERIFICATION_SUBJECT = VerificationSubject(
    REPOSITORY, ISSUE_NUMBER, PR_NUMBER, 9001, ADC_SHA256, PLAN_SHA256, PR_HEAD_SHA40
).validate()
READINESS = ReadinessResult("PASS", VERIFICATION_SUBJECT, (), ("f" * 64,), "a" * 64).validate()
REVIEW_SUBJECT = UserReviewSubject(VERIFICATION_SUBJECT, READINESS.sha256).validate()
SESSION = UserReviewSession(REVIEW_SUBJECT, SESSION_STARTED_AT).validate()


def decision_body(**overrides: object) -> str:
    payload: dict[str, object] = {
        "schema": USER_REVIEW_DECISION_SCHEMA,
        "repository": REPOSITORY,
        "issue_number": ISSUE_NUMBER,
        "pr_number": PR_NUMBER,
        "decision": "APPROVED",
        "owner_id": OWNER_ID,
        "review_session_id": SESSION.sha256,
        "readiness_sha256": READINESS.sha256,
        "adc_sha256": ADC_SHA256,
        "pr_head_sha40": PR_HEAD_SHA40,
        "evidence_channel": "delegated_github_relay",
        "predecessor_comment_id": None,
    }
    payload.update(overrides)
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def owner_local_decision_body(*, feedback_sha256: str, plan_sha256: str,
                              **overrides: object) -> str:
    payload = json.loads(decision_body())
    payload.update({
        "schema": USER_REVIEW_DECISION_SCHEMA_V2,
        "evidence_channel": "owner_local_tty_v1",
        "feedback_sha256": feedback_sha256,
        "plan_sha256": plan_sha256,
    })
    payload.update(overrides)
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def chat_confirmed_decision_body(*, feedback_sha256: str, plan_sha256: str,
                                 approval_scope_sha256: str, **overrides: object) -> str:
    payload = json.loads(decision_body())
    payload.update({
        "schema": USER_REVIEW_DECISION_SCHEMA_V3,
        "evidence_channel": "chat_confirmed_gh_v1",
        "feedback_sha256": feedback_sha256,
        "plan_sha256": plan_sha256,
        "approval_scope_sha256": approval_scope_sha256,
    })
    payload.update(overrides)
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def operator_reported_decision_body(*, feedback_sha256: str, plan_sha256: str,
                                    approval_scope_sha256: str, **overrides: object) -> str:
    payload = json.loads(decision_body())
    payload.update({
        "schema": USER_REVIEW_DECISION_SCHEMA_V4,
        "issue_number": 82,
        "evidence_channel": "operator_reported_cli_v1",
        "feedback_sha256": feedback_sha256,
        "plan_sha256": plan_sha256,
        "approval_scope_sha256": approval_scope_sha256,
    })
    payload.update(overrides)
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def github_comment(
    body: str,
    *,
    comment_id: int = 101,
    actor_id: int = OWNER_ID,
    created_at: str = COMMENT_CREATED_AT,
    updated_at: str | None = None,
    comment_url_repo: str = REPOSITORY,
    comment_url_id: int | None = None,
    source_repo: str = REPOSITORY,
    source_issue: int = ISSUE_NUMBER,
    html_url_repo: str = REPOSITORY,
    html_url_issue: int = ISSUE_NUMBER,
    html_url_comment_id: int | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        id=comment_id,
        body=body,
        user={"id": actor_id, "type": "User", "login": "puchinya"},
        created_at=created_at,
        updated_at=updated_at or created_at,
        url=(f"https://api.github.com/repos/{comment_url_repo}/issues/comments/"
             f"{comment_url_id if comment_url_id is not None else comment_id}"),
        issue_url=f"https://api.github.com/repos/{source_repo}/issues/{source_issue}",
        html_url=(f"https://github.com/{html_url_repo}/issues/{html_url_issue}"
                  f"#issuecomment-{html_url_comment_id if html_url_comment_id is not None else comment_id}"),
    )


def decision_history(*comments: SimpleNamespace, complete: bool = True,
                     direct_before: dict[int, object] | None = None,
                     direct_after: dict[int, object] | None = None) -> UserReviewDecisionHistory:
    before = direct_before if direct_before is not None else {row.id: row for row in comments}
    after = direct_after if direct_after is not None else {row.id: row for row in comments}
    return UserReviewDecisionHistory(
        listed_comments=tuple(comments),
        direct_before=before,
        direct_after=after,
        pagination_complete=complete,
    )


def verify(history: UserReviewDecisionHistory, session: UserReviewSession = SESSION, **expected):
    return verify_user_review_decision_history(
        history,
        repository=REPOSITORY,
        issue_number=ISSUE_NUMBER,
        pr_number=PR_NUMBER,
        repository_owner_user_id=OWNER_ID,
        authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
        session=session,
        readiness_sha256=READINESS.sha256,
        adc_sha256=ADC_SHA256,
        pr_head_sha40=PR_HEAD_SHA40,
        **expected,
    )


def feedback_snapshot(*events: FeedbackEvent, unresolved: tuple[str, ...] = ()) -> FeedbackSnapshot:
    return FeedbackSnapshot(
        REVIEW_SUBJECT,
        tuple(sorted(events, key=lambda row: (row.channel, row.event_id))),
        tuple(sorted(set(unresolved))),
        "2026-10-17T09:02:00Z",
    ).validate()


def carrier_feedback_event(comment: SimpleNamespace) -> FeedbackEvent:
    return FeedbackEvent(
        channel="issue-comment",
        event_id=str(comment.id),
        actor_id=comment.user["id"],
        actor_login=comment.user["login"],
        actor_type=comment.user["type"],
        created_at=comment.created_at,
        updated_at=comment.updated_at,
        kind="questions",
        head_sha40=None,
        body_sha256=hashlib.sha256(comment.body.encode("utf-8")).hexdigest(),
        source_url=comment.html_url,
    ).validate()


def rework_fixture():
    issue_number = 82
    subject = replace(VERIFICATION_SUBJECT, issue_number=issue_number).validate()
    readiness = ReadinessResult("PASS", subject, (), ("f" * 64,), "a" * 64).validate()
    review_subject = UserReviewSubject(subject, readiness.sha256).validate()
    session = UserReviewSession(review_subject, SESSION_STARTED_AT).validate()
    owner_feedback = FeedbackEvent(
        channel="issue-comment", event_id="42", actor_id=OWNER_ID,
        actor_login="puchinya", actor_type="User", created_at="2026-10-17T08:30:00Z",
        updated_at="2026-10-17T08:30:00Z", kind="questions", head_sha40=None,
        body_sha256="1" * 64,
        source_url=f"https://github.com/{REPOSITORY}/issues/{issue_number}#issuecomment-42",
    ).validate()
    feedback_sha = feedback_digest((owner_feedback,))
    details = {
        "review_session_sha256": session.sha256,
        "readiness_sha256": readiness.sha256,
        "adc_sha256": subject.adc_sha256,
        "pr_head_sha40": subject.pr_head_sha40,
        "session_adc_comment_id": subject.adc_comment_id,
        "session_adc_sha256": subject.adc_sha256,
        "session_pr_head_sha40": subject.pr_head_sha40,
        "feedback_sha256": feedback_sha,
        "current_adc_comment_id": subject.adc_comment_id,
        "current_adc_sha256": subject.adc_sha256,
        "source_head_sha40": subject.pr_head_sha40,
        "prior_review_decision_comment_id": None,
        "remediation_targets": ["issue-comment:42"],
        "remediation_feedback_sha256": feedback_digest(()),
        "remediation_scope_sha256": "9" * 64,
        "bootstrap": False,
    }
    plan = {
        "operation": "USER_REVIEW_REWORK", "repository": REPOSITORY,
        "owner_id": OWNER_ID, "issue_number": issue_number, "target_issue_number": issue_number,
        "pr_number": PR_NUMBER, "pr_head_sha40": subject.pr_head_sha40,
        "subject_sha256": "8" * 64, "plan_sha256": "7" * 64,
        "approval_scope_sha256": "6" * 64, "details": details,
    }
    snapshot = FeedbackSnapshot(review_subject, (owner_feedback,), (), "2026-10-17T09:02:00Z").validate()
    return session, readiness, plan, owner_feedback, snapshot


class UserReviewRelayTests(unittest.TestCase):
    def test_rework_preserves_prior_approval_and_accepts_new_feedback(self):
        original = replace(carrier_feedback_event(github_comment(
            "Earlier feedback", comment_id=42, created_at="2026-10-17T09:00:30Z",
        )), kind="questions")
        approved = feedback_snapshot(original)
        carrier = carrier_feedback_event(github_comment("Approval", comment_id=100))
        new = replace(original, event_id="43", created_at="2026-10-17T09:03:00Z",
                      updated_at="2026-10-17T09:03:00Z", body_sha256="3" * 64,
                      source_url=f"https://github.com/{REPOSITORY}/pull/64#issuecomment-43")
        snapshot = feedback_snapshot(original, carrier, new)
        approval = UserReviewRelayApproval(
            comment_id=100, body_sha256=carrier.body_sha256, owner_id=OWNER_ID,
            created_at=carrier.created_at, review_session_sha256=SESSION.sha256,
            predecessor_comment_id=None, feedback_sha256=feedback_digest(approved.events),
        )
        _verify_rework_prior_approval(snapshot, approved, approval)
        baseline, _ = _verified_rework_feedback_scope(
            snapshot, snapshot, control_comment_ids={100}, bootstrap=False,
            owner_id=OWNER_ID, pr_head_sha40=PR_HEAD_SHA40,
        )
        self.assertEqual(baseline, snapshot.events)
        for bad in (replace(original, body_sha256="4" * 64), replace(carrier, edited=True)):
            changed = feedback_snapshot(*(bad if row.event_id == bad.event_id else row
                                          for row in snapshot.events))
            with self.assertRaises(OwnerAuthorizationError):
                _verify_rework_prior_approval(changed, approved, approval)
        with self.assertRaises(OwnerAuthorizationError):
            _verified_rework_feedback_scope(
                snapshot, feedback_snapshot(original, carrier, new, replace(new, event_id="44")),
                control_comment_ids={100}, bootstrap=False, owner_id=OWNER_ID,
                pr_head_sha40=PR_HEAD_SHA40,
            )

    def test_carrier_detection_ignores_prose_schema_mentions(self) -> None:
        self.assertFalse(has_user_review_decision_marker(
            "Contract prose mentions `PASES_USER_REVIEW_DECISION_V3` as a schema name."
        ))
        self.assertTrue(has_user_review_decision_marker(decision_body()))
        self.assertTrue(has_user_review_decision_marker(
            '{"schema":"PASES_USER_REVIEW_DECISION_V99"}'
        ))

    def test_recovery_carrier_is_separate_canonical_authority(self) -> None:
        original_plan = {
            "operation": "USER_REVIEW_REWORK_RECOVERY", "repository": REPOSITORY,
            "issue_number": 81, "pr_number": 82, "owner_id": OWNER_ID,
            "plan_sha256": "1" * 64, "approval_scope_sha256": "2" * 64,
            "details": {
                "review_session_sha256": "3" * 64, "readiness_sha256": "4" * 64,
                "session_adc_comment_id": 7249507024, "session_adc_sha256": "5" * 64,
                "session_pr_head_sha40": "6" * 40, "feedback_sha256": "7" * 64,
                "original_plan_sha256": "8" * 64, "original_approval_scope_sha256": "9" * 64,
                "original_source_head_sha40": "a" * 40,
                "current_adc_comment_id": 7254658105, "current_adc_sha256": "b" * 64,
                "remote_pr_head_sha40": "6" * 40, "source_head_sha40": "c" * 40,
                "source_paths": ["runtime/p_ases/cli.py"],
                "source_paths_sha256": "d" * 64,
            },
        }
        v5 = UserReviewRelayChangeRequest(
            comment_id=7253466549, body_sha256="e" * 64, owner_id=OWNER_ID,
            created_at="2026-11-28T20:00:00Z", review_session_sha256="3" * 64,
            predecessor_comment_id=7250847719, feedback_sha256="7" * 64,
            plan_sha256="f" * 64, approval_scope_sha256="0" * 64,
            session_adc_comment_id=7249507024, session_adc_sha256="5" * 64,
            session_pr_head_sha40="6" * 40, current_adc_comment_id=7251801078,
            current_adc_sha256="1" * 64, source_head_sha40="a" * 40,
            remediation_targets=("pr-review:6101461887:item",),
            remediation_scope_sha256="2" * 64, bootstrap=True,
        )
        body = user_review_rework_recovery_body(
            plan=original_plan, original_v5=v5, predecessor_comment_id=v5.comment_id,
        )
        parsed = parse_user_review_rework_recovery(body)
        self.assertEqual(parsed["schema"], USER_REVIEW_REWORK_RECOVERY_SCHEMA_V1)
        self.assertEqual(parsed["decision"], "RECOVERY_AUTHORIZED")
        self.assertEqual(parsed["predecessor_comment_id"], v5.comment_id)
        self.assertTrue(has_user_review_rework_recovery_marker(body))
        with self.assertRaises(UserReviewRelayError):
            parse_user_review_rework_recovery(body + " ")
        tampered = body.replace('"decision":"RECOVERY_AUTHORIZED"', '"decision":"APPROVED"')
        with self.assertRaises(UserReviewRelayError):
            parse_user_review_rework_recovery(tampered)

    def test_recovery_writer_reconciles_ambiguous_post_without_retry(self) -> None:
        subject = replace(VERIFICATION_SUBJECT, issue_number=81, pr_number=82).validate()
        readiness = ReadinessResult("PASS", subject, (), ("f" * 64,), "a" * 64).validate()
        session = UserReviewSession(
            UserReviewSubject(subject, readiness.sha256).validate(), SESSION_STARTED_AT,
        ).validate()
        feedback_sha = feedback_digest(())
        old_details = {
            "review_session_sha256": session.sha256, "readiness_sha256": readiness.sha256,
            "adc_sha256": subject.adc_sha256, "pr_head_sha40": subject.pr_head_sha40,
            "session_adc_comment_id": subject.adc_comment_id,
            "session_adc_sha256": subject.adc_sha256,
            "session_pr_head_sha40": subject.pr_head_sha40,
            "feedback_sha256": feedback_sha, "current_adc_comment_id": subject.adc_comment_id,
            "current_adc_sha256": subject.adc_sha256, "source_head_sha40": subject.pr_head_sha40,
            "prior_review_decision_comment_id": None, "remediation_targets": ["pr-review:1:item"],
            "remediation_feedback_sha256": feedback_sha, "remediation_scope_sha256": "9" * 64,
            "bootstrap": False,
        }
        old_plan = {
            "operation": "USER_REVIEW_REWORK", "repository": REPOSITORY,
            "owner_id": OWNER_ID, "issue_number": 81, "target_issue_number": 81,
            "pr_number": 82, "pr_head_sha40": subject.pr_head_sha40,
            "source_head_sha40": subject.pr_head_sha40, "subject_sha256": "8" * 64,
            "plan_sha256": "7" * 64, "approval_scope_sha256": "6" * 64,
            "details": old_details,
        }
        v5_body = user_review_decision_v5_body(
            repository=REPOSITORY, issue_number=81, pr_number=82, owner_id=OWNER_ID,
            review_session_id=session.sha256, readiness_sha256=readiness.sha256,
            session_adc_comment_id=subject.adc_comment_id, session_adc_sha256=subject.adc_sha256,
            session_pr_head_sha40=subject.pr_head_sha40, feedback_sha256=feedback_sha,
            plan_sha256=old_plan["plan_sha256"], approval_scope_sha256=old_plan["approval_scope_sha256"],
            current_adc_comment_id=subject.adc_comment_id, current_adc_sha256=subject.adc_sha256,
            source_head_sha40=subject.pr_head_sha40, remediation_targets=("pr-review:1:item",),
            remediation_scope_sha256="9" * 64, bootstrap=False, predecessor_comment_id=None,
        )
        original_v5_row = github_comment(
            v5_body, comment_id=101, created_at=COMMENT_CREATED_AT,
            source_issue=81, html_url_issue=81,
        )
        original_v5 = verify_user_review_rework_history(
            decision_history(original_v5_row), repository=REPOSITORY, owner_id=OWNER_ID,
            verifier_id=READ_ONLY_VERIFIER_ID, session=session, readiness=readiness, plan=old_plan,
        )
        recovery_plan = {
            "operation": "USER_REVIEW_REWORK_RECOVERY", "repository": REPOSITORY,
            "owner_id": OWNER_ID, "issue_number": 81, "pr_number": 82,
            "plan_sha256": "e" * 64, "approval_scope_sha256": "f" * 64,
            "details": {
                "review_session_sha256": session.sha256, "readiness_sha256": readiness.sha256,
                "session_adc_comment_id": subject.adc_comment_id,
                "session_adc_sha256": subject.adc_sha256,
                "session_pr_head_sha40": subject.pr_head_sha40, "feedback_sha256": feedback_sha,
                "original_plan_sha256": old_plan["plan_sha256"],
                "original_approval_scope_sha256": old_plan["approval_scope_sha256"],
                "original_source_head_sha40": old_plan["source_head_sha40"],
                "original_v5_comment_id": original_v5.comment_id,
                "original_v5_body_sha256": original_v5.body_sha256,
                "original_v5_owner_id": original_v5.owner_id,
                "original_v5_created_at": original_v5.created_at,
                "original_v5_updated_at": original_v5.created_at,
                "current_adc_comment_id": 7254658105, "current_adc_sha256": "5" * 64,
                "remote_pr_head_sha40": subject.pr_head_sha40, "source_head_sha40": "c" * 40,
                "source_paths": ["runtime/p_ases/cli.py"], "source_paths_sha256": "d" * 64,
            },
        }

        class FakeGitHub:
            repo = REPOSITORY

            def __init__(self, *, omit_post: bool):
                outsider = github_comment(v5_body, comment_id=999, actor_id=900,
                                          source_issue=81, html_url_issue=81)
                outsider.user["login"] = "outsider"
                self.comments = [original_v5_row, outsider]
                self.omit_post = omit_post
                self.writes = 0

            def collaborator_permission(self, login):
                return {"permission": "read", "user": {"id": 900, "login": login, "type": "User"}}

            def issue_comments(self, issue_number):
                if issue_number != 81:
                    raise AssertionError("wrong Issue")
                return list(self.comments)

            def issue_comment(self, issue_number, comment_id):
                if issue_number != 81:
                    raise AssertionError("wrong Issue")
                return next((row for row in self.comments if row.id == comment_id), None)

            def create_issue_comment(self, issue_number, body):
                if issue_number != 81:
                    raise AssertionError("wrong Issue")
                self.writes += 1
                if not self.omit_post:
                    self.comments.append(github_comment(
                        body, comment_id=102, created_at="2026-10-17T09:02:00Z",
                        source_issue=81, html_url_issue=81,
                    ))
                raise RuntimeError("simulated lost POST response")

        posted = FakeGitHub(omit_post=False)
        record = publish_operator_reported_user_review_rework_recovery(
            posted, plan=recovery_plan, original_plan=old_plan, session=session,
            readiness=readiness, verifier_id=READ_ONLY_VERIFIER_ID, original_v5=original_v5,
        )
        self.assertEqual(record.comment_id, 102)
        self.assertEqual(record.original_v5_comment_id, 101)
        self.assertEqual(posted.writes, 1)

        from p_ases.user_review_relay import _read_user_review_history
        for body in ('{"schema":"PASES\\u005fUSER_REVIEW_REWORK_RECOVERY_V1",',
                     '{"schema":"PASES_USER_REVIEW_REWORK_RECOVER\\u0059_V1","schema":"x"}'):
            with self.subTest(body=body):
                malformed = github_comment(body, comment_id=103, created_at="2026-10-17T09:03:00Z",
                                           source_issue=81, html_url_issue=81)
                posted.comments.append(malformed)
                try:
                    history = _read_user_review_history(posted, 81, OWNER_ID)
                    with self.assertRaisesRegex(UserReviewRelayError, "malformed.*recovery marker"):
                        verify_user_review_rework_recovery_history(
                            history, plan=recovery_plan, original_plan=old_plan, session=session,
                            readiness=readiness, verifier_id=READ_ONLY_VERIFIER_ID,
                            original_v5=original_v5, allow_absent=True,
                        )
                finally:
                    posted.comments.pop()

        missing = FakeGitHub(omit_post=True)
        with self.assertRaisesRegex(UserReviewRelayError, "no retry was attempted"):
            publish_operator_reported_user_review_rework_recovery(
                missing, plan=recovery_plan, original_plan=old_plan, session=session,
                readiness=readiness, verifier_id=READ_ONLY_VERIFIER_ID, original_v5=original_v5,
            )
        self.assertEqual(missing.writes, 1)

    def test_parses_only_canonical_dedicated_schema(self) -> None:
        body = decision_body()
        self.assertEqual(parse_user_review_decision(body)["schema"], USER_REVIEW_DECISION_SCHEMA)

        for invalid in (
            decision_body(schema="PASES_OWNER_DECISION_V1"),
            decision_body(unexpected="field"),
            decision_body(decision="CHANGES_REQUESTED"),
            json.dumps(json.loads(body), indent=2),
        ):
            with self.subTest(body=invalid), self.assertRaises(UserReviewRelayError):
                parse_user_review_decision(invalid)

    def test_operator_reported_v4_is_ordinary_issue_only(self) -> None:
        baseline = feedback_digest(())
        scope_sha = "9" * 64
        record = parse_user_review_decision(operator_reported_decision_body(
            feedback_sha256=baseline, plan_sha256="f" * 64, approval_scope_sha256=scope_sha,
        ))
        self.assertEqual(record["schema"], USER_REVIEW_DECISION_SCHEMA_V4)
        self.assertEqual(record["evidence_channel"], "operator_reported_cli_v1")
        with self.assertRaisesRegex(UserReviewRelayError, "restricted to ordinary Issues"):
            parse_user_review_decision(operator_reported_decision_body(
                feedback_sha256=baseline, plan_sha256="f" * 64,
                approval_scope_sha256=scope_sha, issue_number=63,
            ))

    def test_verifies_genesis_for_the_actual_session_and_returns_typed_evidence(self) -> None:
        comment = github_comment(decision_body())
        prose = github_comment(
            "Contract prose discusses `PASES_USER_REVIEW_DECISION_V3`.", comment_id=100,
        )
        approval = verify(decision_history(prose, comment))

        self.assertEqual(approval.comment_id, 101)
        self.assertEqual(approval.review_session_sha256, SESSION.sha256)
        self.assertEqual(approval.owner_id, OWNER_ID)
        self.assertEqual(approval.predecessor_comment_id, None)
        self.assertEqual(approval.evidence_channel, "delegated_github_relay")

    def test_owner_local_v2_binds_prior_feedback_and_keeps_verifier_identity_separate(self) -> None:
        prior = FeedbackEvent(
            channel="issue-comment", event_id="42", actor_id=OWNER_ID,
            actor_login="puchinya", actor_type="User",
            created_at="2026-10-17T08:30:00Z", updated_at="2026-10-17T08:30:00Z",
            kind="questions", head_sha40=None, body_sha256="1" * 64,
            source_url=f"https://github.com/{REPOSITORY}/issues/{ISSUE_NUMBER}#issuecomment-42",
        ).validate()
        baseline = feedback_digest((prior,))
        plan_sha = "f" * 64
        comment = github_comment(owner_local_decision_body(
            feedback_sha256=baseline, plan_sha256=plan_sha,
        ))
        approval = verify(
            decision_history(comment),
        )
        self.assertEqual(approval.evidence_type, USER_REVIEW_DECISION_SCHEMA_V2)
        self.assertEqual(approval.evidence_channel, "owner_local_tty_v1")
        self.assertEqual(approval.feedback_sha256, baseline)
        self.assertEqual(approval.plan_sha256, plan_sha)
        self.assertNotEqual(READ_ONLY_VERIFIER_ID, OWNER_ID)

        snapshot = feedback_snapshot(prior, carrier_feedback_event(comment))
        result = evaluate_user_review(
            SESSION, READINESS, PR_HEAD_SHA40, snapshot,
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), relay_approval=approval,
        )
        self.assertEqual(result.status, "APPROVED")
        self.assertEqual(result.selected_approval_evidence["evidence_type"], USER_REVIEW_DECISION_SCHEMA_V2)

        wrong = replace(approval, feedback_sha256="e" * 64)
        blocked = evaluate_user_review(
            SESSION, READINESS, PR_HEAD_SHA40, snapshot,
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), relay_approval=wrong,
        )
        self.assertNotEqual(blocked.status, "APPROVED")

    def test_owner_local_publisher_posts_v2_once_and_reads_it_back(self) -> None:
        class FakeGitHub:
            repo = REPOSITORY

            def __init__(self):
                self.comments: list[dict[str, object]] = []
                self.writes = 0

            def issue_comments(self, number):
                if number != ISSUE_NUMBER:
                    raise AssertionError("unexpected Issue")
                return list(self.comments)

            def issue_comment(self, number, comment_id):
                return next((row for row in self.comments if row["id"] == comment_id), None)

            def create_issue_comment(self, number, body):
                self.writes += 1
                row = {
                    "id": 101, "body": body,
                    "created_at": COMMENT_CREATED_AT, "updated_at": COMMENT_CREATED_AT,
                    "user": {"id": OWNER_ID, "type": "User", "login": "puchinya"},
                    "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/101",
                    "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/{ISSUE_NUMBER}",
                    "html_url": f"https://github.com/{REPOSITORY}/issues/{ISSUE_NUMBER}#issuecomment-101",
                }
                self.comments.append(row)
                return row

        github = FakeGitHub()
        approval = publish_owner_local_user_review_decision(
            github, repository=REPOSITORY, issue_number=ISSUE_NUMBER, pr_number=PR_NUMBER,
            repository_owner_user_id=OWNER_ID, session=SESSION,
            readiness_sha256=READINESS.sha256, adc_sha256=ADC_SHA256,
            pr_head_sha40=PR_HEAD_SHA40, feedback_sha256="e" * 64,
            plan_sha256="f" * 64,
        )
        self.assertEqual(approval.evidence_type, USER_REVIEW_DECISION_SCHEMA_V2)
        self.assertEqual(approval.evidence_channel, "owner_local_tty_v1")
        self.assertEqual(github.writes, 1)
        self.assertEqual(len(github.comments), 1)
        with self.assertRaises(UserReviewRelayError):
            publish_owner_local_user_review_decision(
                github, repository=REPOSITORY, issue_number=ISSUE_NUMBER, pr_number=PR_NUMBER,
                repository_owner_user_id=OWNER_ID, session=SESSION,
                readiness_sha256=READINESS.sha256, adc_sha256=ADC_SHA256,
                pr_head_sha40=PR_HEAD_SHA40, feedback_sha256="e" * 64,
                plan_sha256="f" * 64,
            )
        self.assertEqual(github.writes, 1)

    def test_operator_reported_v4_publisher_writes_ordinary_issue_once(self) -> None:
        issue_number = 82
        verification_subject = replace(VERIFICATION_SUBJECT, issue_number=issue_number).validate()
        readiness = ReadinessResult("PASS", verification_subject, (), ("f" * 64,), "a" * 64).validate()
        review_subject = UserReviewSubject(verification_subject, readiness.sha256).validate()
        session = UserReviewSession(review_subject, SESSION_STARTED_AT).validate()

        class FakeGitHub:
            repo = REPOSITORY

            def __init__(self):
                self.comments = []
                self.writes = 0

            def issue_comments(self, number):
                if number != issue_number:
                    raise AssertionError("unexpected Issue")
                return list(self.comments)

            def issue_comment(self, number, comment_id):
                if number != issue_number:
                    raise AssertionError("unexpected Issue")
                return next((row for row in self.comments if row["id"] == comment_id), None)

            def create_issue_comment(self, number, body):
                if number != issue_number:
                    raise AssertionError("unexpected Issue")
                self.writes += 1
                row = vars(github_comment(body, comment_id=101, source_issue=issue_number,
                                          html_url_issue=issue_number))
                self.comments.append(row)
                return {"id": row["id"]}

        github = FakeGitHub()
        baseline_feedback = feedback_digest(())
        approval = publish_operator_reported_user_review_decision(
            github, repository=REPOSITORY, issue_number=issue_number, pr_number=PR_NUMBER,
            repository_owner_user_id=OWNER_ID, session=session,
            readiness_sha256=readiness.sha256, adc_sha256=ADC_SHA256,
            pr_head_sha40=PR_HEAD_SHA40, feedback_sha256=baseline_feedback,
            plan_sha256="f" * 64, approval_scope_sha256="9" * 64,
        )
        self.assertEqual(approval.evidence_type, USER_REVIEW_DECISION_SCHEMA_V4)
        self.assertEqual(approval.evidence_channel, "operator_reported_cli_v1")
        self.assertEqual(approval.approval_scope_sha256, "9" * 64)
        self.assertEqual(github.writes, 1)
        carrier = SimpleNamespace(**github.comments[0])
        snapshot = FeedbackSnapshot(
            review_subject, (carrier_feedback_event(carrier),), (), "2026-10-17T09:02:00Z",
        ).validate()
        result = evaluate_user_review(
            session, readiness, PR_HEAD_SHA40, snapshot,
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), relay_approval=approval,
        )
        self.assertEqual(result.status, "APPROVED")
        self.assertEqual(result.selected_approval_evidence["evidence_type"], USER_REVIEW_DECISION_SCHEMA_V4)

        stale_digest = replace(approval, feedback_sha256="d" * 64)
        blocked = evaluate_user_review(
            session, readiness, PR_HEAD_SHA40, snapshot,
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), relay_approval=stale_digest,
        )
        self.assertEqual(blocked.status, "BLOCKED")
        self.assertIn("owner-local User Review approval is bound to a different prior feedback snapshot",
                      blocked.reasons)

    def test_chain_requires_null_genesis_and_immediate_predecessors(self) -> None:
        previous = github_comment(
            decision_body(review_session_id="e" * 64), comment_id=100,
            created_at="2026-10-17T08:00:00Z",
        )
        current = github_comment(decision_body(predecessor_comment_id=100), comment_id=101)
        self.assertEqual(verify(decision_history(previous, current)).comment_id, 101)

        invalid_histories = (
            decision_history(github_comment(decision_body(predecessor_comment_id=100))),
            decision_history(
                previous,
                github_comment(decision_body(predecessor_comment_id=99), comment_id=101),
            ),
            decision_history(
                github_comment(decision_body(review_session_id="e" * 64), comment_id=100,
                               actor_id=OWNER_ID + 1, created_at="2026-10-17T08:00:00Z"),
                github_comment(decision_body(predecessor_comment_id=100), comment_id=101),
            ),
            decision_history(
                github_comment(decision_body(review_session_id="e" * 64, pr_number=99),
                               comment_id=100, created_at="2026-10-17T08:00:00Z"),
                github_comment(decision_body(predecessor_comment_id=100), comment_id=101),
            ),
            decision_history(
                github_comment(decision_body(review_session_id="e" * 64), comment_id=102,
                               created_at="2026-10-17T08:00:00Z"),
                github_comment(decision_body(predecessor_comment_id=102), comment_id=101),
            ),
        )
        for history in invalid_histories:
            with self.subTest(history=history), self.assertRaises(UserReviewRelayError):
                verify(history)

    def test_rejects_pre_session_equal_time_edits_wrong_actor_and_stale_subject(self) -> None:
        current_body = decision_body()
        invalid_comments = (
            github_comment(current_body, created_at="2026-10-17T08:59:59Z"),
            github_comment(current_body, created_at=SESSION_STARTED_AT),
            github_comment(current_body, updated_at="2026-10-17T09:02:00Z"),
            github_comment(current_body, actor_id=OWNER_ID + 1),
            github_comment(current_body, actor_id=READ_ONLY_VERIFIER_ID),
            github_comment(decision_body(readiness_sha256="e" * 64)),
            github_comment(decision_body(adc_sha256="e" * 64)),
            github_comment(decision_body(pr_head_sha40="e" * 40)),
        )
        for comment in invalid_comments:
            with self.subTest(comment=comment), self.assertRaises(UserReviewRelayError):
                verify(decision_history(comment))
        self.assertIsNone(verify(decision_history(
            github_comment(decision_body(review_session_id="e" * 64)),
        )))

        next_session = UserReviewSession(REVIEW_SUBJECT, "2026-10-17T09:02:00Z").validate()
        self.assertIsNone(verify(decision_history(github_comment(current_body)), session=next_session))

    def test_rejects_incomplete_pagination_and_direct_list_direct_disagreement(self) -> None:
        comment = github_comment(decision_body())
        with self.assertRaises(UserReviewRelayError):
            verify(decision_history(comment, complete=False))

        self.assertIsNone(verify(decision_history()))

        edited = github_comment(decision_body(decision="APPROVED"), updated_at="2026-10-17T09:02:00Z")
        cases = (
            decision_history(comment, direct_before={101: None}),
            decision_history(comment, direct_after={101: None}),
            decision_history(comment, direct_after={101: edited}),
            decision_history(comment, direct_after={101: github_comment(
                decision_body(), source_issue=62)}),
        )
        for history in cases:
            with self.subTest(history=history), self.assertRaises(UserReviewRelayError):
                verify(history)

        for wrong_source in (
            github_comment(decision_body(), source_issue=62),
            github_comment(decision_body(), source_repo="someone/else"),
            github_comment(decision_body(), comment_url_repo="someone/else"),
            github_comment(decision_body(), comment_url_id=102),
            github_comment(decision_body(), html_url_repo="someone/else"),
            github_comment(decision_body(), html_url_issue=62),
            github_comment(decision_body(), html_url_comment_id=102),
        ):
            with self.subTest(wrong_source=wrong_source), self.assertRaises(UserReviewRelayError):
                verify(decision_history(wrong_source))

    def test_rejects_duplicate_or_replayed_current_session_decisions(self) -> None:
        first = github_comment(decision_body(), comment_id=101)
        repeated = github_comment(decision_body(predecessor_comment_id=101), comment_id=102)
        with self.assertRaises(UserReviewRelayError):
            verify(decision_history(first, repeated))

    def test_exact_typed_carrier_flows_through_full_snapshot_evaluator(self) -> None:
        comment = github_comment(decision_body())
        approval = verify(decision_history(comment))
        snapshot = feedback_snapshot(carrier_feedback_event(comment))

        result = evaluate_user_review(
            SESSION,
            READINESS,
            PR_HEAD_SHA40,
            snapshot,
            review_mode="solo_owner",
            pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,),
            relay_approval=approval,
        )

        self.assertEqual(result.status, "APPROVED")
        self.assertNotEqual(READ_ONLY_VERIFIER_ID, OWNER_ID)
        self.assertEqual(result.selected_approval_event, "user-review-relay:101")
        self.assertEqual(result.selected_approval_evidence, approval.as_selected_evidence())

    def test_feedback_edits_before_session_are_current_but_edits_during_session_block(self) -> None:
        def edited_comment(updated_at: str, event_id: str) -> FeedbackEvent:
            return FeedbackEvent(
                channel="pr-comment", event_id=event_id, actor_id=OWNER_ID,
                actor_login="puchinya", actor_type="User",
                created_at="2026-10-17T08:00:00Z", updated_at=updated_at,
                kind="questions", head_sha40=None, body_sha256="8" * 64,
                source_url=f"https://github.com/{REPOSITORY}/pull/{PR_NUMBER}#issuecomment-{event_id}",
                edited=True,
            ).validate()

        plan_sha, scope_sha = "f" * 64, "9" * 64
        before_session = edited_comment("2026-10-17T08:59:00Z", "pre-session-edit")
        prior_digest = feedback_digest((before_session,))
        comment = github_comment(chat_confirmed_decision_body(
            feedback_sha256=prior_digest, plan_sha256=plan_sha,
            approval_scope_sha256=scope_sha,
        ))
        approval = verify(
            decision_history(comment), feedback_sha256=prior_digest,
            plan_sha256=plan_sha, approval_scope_sha256=scope_sha,
        )
        result = evaluate_user_review(
            SESSION, READINESS, PR_HEAD_SHA40,
            feedback_snapshot(before_session, carrier_feedback_event(comment)),
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), relay_approval=approval,
        )
        self.assertEqual(result.status, "APPROVED")

        during_session = edited_comment("2026-10-17T09:00:00Z", "during-session-edit")
        prior_digest = feedback_digest((during_session,))
        later_comment = github_comment(chat_confirmed_decision_body(
            feedback_sha256=prior_digest, plan_sha256=plan_sha,
            approval_scope_sha256=scope_sha,
        ), comment_id=102)
        later_approval = verify(
            decision_history(later_comment), feedback_sha256=prior_digest,
            plan_sha256=plan_sha, approval_scope_sha256=scope_sha,
        )
        blocked = evaluate_user_review(
            SESSION, READINESS, PR_HEAD_SHA40,
            feedback_snapshot(during_session, carrier_feedback_event(later_comment)),
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), relay_approval=later_approval,
        )
        self.assertEqual(blocked.status, "BLOCKED")
        self.assertIn("GitHub feedback was deleted or edited during this review session", blocked.reasons)

    def test_wrong_mode_subject_feedback_and_unresolved_threads_never_approve(self) -> None:
        comment = github_comment(decision_body())
        approval = verify(decision_history(comment))
        carrier = carrier_feedback_event(comment)

        for mode, author, allowed, snapshot in (
            ("external_reviewer", OWNER_ID, (OWNER_ID,), feedback_snapshot(carrier)),
            ("solo_owner", OWNER_ID + 1, (OWNER_ID,), feedback_snapshot(carrier)),
            ("solo_owner", OWNER_ID, (OWNER_ID + 1,), feedback_snapshot(carrier)),
            ("solo_owner", OWNER_ID, (OWNER_ID,), feedback_snapshot(
                carrier, replace(carrier, event_id="999"))),
            ("solo_owner", OWNER_ID, (OWNER_ID,), feedback_snapshot(
                carrier, replace(carrier, event_id="202", kind="questions",
                                 created_at="2026-10-17T09:02:00Z",
                                 updated_at="2026-10-17T09:02:00Z"))),
            ("solo_owner", OWNER_ID, (OWNER_ID,), feedback_snapshot(
                carrier, unresolved=("thread-1",))),
        ):
            with self.subTest(mode=mode, author=author, allowed=allowed):
                result = evaluate_user_review(
                    SESSION, READINESS, PR_HEAD_SHA40, snapshot,
                    review_mode=mode, pr_author_user_id=author,
                    repository_owner_user_id=OWNER_ID,
                    authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
                    allowed_human_user_ids=allowed, relay_approval=approval,
                )
                self.assertNotEqual(result.status, "APPROVED")

        with self.assertRaises(UserReviewError):
            evaluate_user_review(
                SESSION, READINESS, PR_HEAD_SHA40, feedback_snapshot(carrier),
                review_mode="independent", pr_author_user_id=OWNER_ID,
                repository_owner_user_id=OWNER_ID,
                authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
                allowed_human_user_ids=(OWNER_ID,), relay_approval=approval,
            )

        wrong_owner = evaluate_user_review(
            SESSION, READINESS, PR_HEAD_SHA40, feedback_snapshot(carrier),
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID + 1,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), relay_approval=approval,
        )
        self.assertNotEqual(wrong_owner.status, "APPROVED")

        formal_self_approval = FeedbackEvent(
            channel="pr-review",
            event_id="self-approval-1",
            actor_id=OWNER_ID,
            actor_login="puchinya",
            actor_type="User",
            created_at="2026-10-17T09:01:00Z",
            updated_at="2026-10-17T09:01:00Z",
            kind="approved",
            head_sha40=PR_HEAD_SHA40,
            body_sha256="a" * 64,
            source_url=f"https://github.com/{REPOSITORY}/pull/{PR_NUMBER}#pullrequestreview-1",
        ).validate()
        executor_self_approval = evaluate_user_review(
            SESSION, READINESS, PR_HEAD_SHA40,
            feedback_snapshot(formal_self_approval),
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), relay_approval=None,
        )
        self.assertNotEqual(executor_self_approval.status, "APPROVED")

        incomplete = evaluate_user_review(
            SESSION, READINESS, PR_HEAD_SHA40, feedback_snapshot(carrier),
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), relay_approval=approval,
            all_feedback_surfaces_read=False,
        )
        self.assertNotEqual(incomplete.status, "APPROVED")

    def test_chat_confirmed_v3_binds_scope_and_keeps_verifier_identity_separate(self) -> None:
        baseline = feedback_digest(())
        scope_sha = "9" * 64
        comment = github_comment(chat_confirmed_decision_body(
            feedback_sha256=baseline, plan_sha256="f" * 64,
            approval_scope_sha256=scope_sha,
        ))
        approval = verify(
            decision_history(comment), feedback_sha256=baseline,
            plan_sha256="f" * 64, approval_scope_sha256=scope_sha,
        )
        self.assertEqual(approval.evidence_type, USER_REVIEW_DECISION_SCHEMA_V3)
        self.assertEqual(approval.evidence_channel, "chat_confirmed_gh_v1")
        self.assertEqual(approval.approval_scope_sha256, scope_sha)
        snapshot = feedback_snapshot(carrier_feedback_event(comment))
        result = evaluate_user_review(
            SESSION, READINESS, PR_HEAD_SHA40, snapshot,
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), relay_approval=approval,
        )
        self.assertEqual(result.status, "APPROVED")
        self.assertEqual(result.selected_approval_evidence["evidence_type"], USER_REVIEW_DECISION_SCHEMA_V3)
        self.assertEqual(result.selected_approval_evidence["approval_scope_sha256"], scope_sha)
        with self.assertRaises(UserReviewRelayError):
            verify(
                decision_history(comment), feedback_sha256=baseline,
                plan_sha256="f" * 64, approval_scope_sha256="8" * 64,
            )

    def test_result_persists_selected_carrier_and_complete_snapshot_digest(self) -> None:
        comment = github_comment(decision_body())
        approval = verify(decision_history(comment))
        snapshot = feedback_snapshot(carrier_feedback_event(comment))
        result = evaluate_user_review(
            SESSION, READINESS, PR_HEAD_SHA40, snapshot,
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), relay_approval=approval,
        )

        stored = {
            "schema": "PASES_USER_REVIEW_RESULT_V2",
            "subject": REVIEW_SUBJECT.as_dict(),
            "result": result.as_dict(),
            "result_sha256": result.sha256,
            "snapshot_sha256": snapshot.sha256,
        }
        restored = json.loads(json.dumps(stored, sort_keys=True))
        self.assertEqual(restored["schema"], "PASES_USER_REVIEW_RESULT_V2")
        self.assertEqual(restored["result"]["selected_approval_evidence"], approval.as_selected_evidence())
        self.assertEqual(restored["snapshot_sha256"], snapshot.sha256)
        self.assertEqual(UserReviewResult.from_dict(restored["result"]), result)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "relay-backed.result.json"
            path.write_text(json.dumps(stored, sort_keys=True, separators=(",", ":")) + "\n")
            saved_subject, saved_result, saved_snapshot_sha256 = _read_review_record(path)
        self.assertEqual(saved_subject, REVIEW_SUBJECT)
        self.assertEqual(saved_result, result)
        self.assertEqual(saved_snapshot_sha256, snapshot.sha256)

    def test_v5_rework_is_one_exact_changes_requested_carrier_and_never_an_approval(self) -> None:
        session, readiness, plan, owner_feedback, before_snapshot = rework_fixture()

        class FakeGitHub:
            repo = REPOSITORY

            def __init__(self):
                self.comments = []
                self.writes = 0
                self.lose_response = True

            def issue_comments(self, number):
                if number != plan["issue_number"]:
                    raise AssertionError("wrong Issue")
                return list(self.comments)

            def issue_comment(self, number, comment_id):
                if number != plan["issue_number"]:
                    raise AssertionError("wrong Issue")
                return next((row for row in self.comments if row["id"] == comment_id), None)

            def create_issue_comment(self, number, body):
                self.writes += 1
                row = vars(github_comment(
                    body, comment_id=101, created_at=COMMENT_CREATED_AT,
                    source_issue=number, html_url_issue=number,
                ))
                self.comments.append(row)
                if self.lose_response:
                    raise RuntimeError("simulated lost POST response")
                return {"id": row["id"]}

        github = FakeGitHub()
        change_request = publish_operator_reported_user_review_rework_decision(
            github, repository=REPOSITORY, owner_id=OWNER_ID,
            verifier_id=READ_ONLY_VERIFIER_ID, session=session, readiness=readiness, plan=plan,
        )
        self.assertEqual(change_request.evidence_type, USER_REVIEW_DECISION_SCHEMA_V5)
        self.assertEqual(change_request.evidence_channel, "operator_reported_cli_v1")
        self.assertEqual(github.writes, 1)

        carrier = SimpleNamespace(**github.comments[0])
        current = FeedbackSnapshot(
            session.subject,
            tuple(sorted((owner_feedback, carrier_feedback_event(carrier)),
                         key=lambda row: (row.channel, row.event_id))),
            (), "2026-10-17T09:02:00Z",
        ).validate()
        rework_events = _verified_rework_feedback_events(
            (owner_feedback,), current, change_request,
        )
        snapshot = FeedbackSnapshot(
            session.subject, rework_events, (), current.observed_at,
        ).validate()
        result = evaluate_user_review(
            session, readiness, PR_HEAD_SHA40, snapshot,
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), relay_approval=change_request,
            previous_feedback_sha256=plan["details"]["feedback_sha256"],
            all_feedback_surfaces_read=True,
        )
        self.assertEqual(result.status, "CHANGES_REQUESTED")
        self.assertEqual(result.next_phase, "execution")
        self.assertEqual(result.feedback_sha256, plan["details"]["feedback_sha256"])
        self.assertIsNone(result.selected_approval_evidence)
        self.assertEqual(result.selected_change_request_evidence["evidence_type"],
                         USER_REVIEW_DECISION_SCHEMA_V5)
        self.assertEqual(snapshot.events, tuple(sorted(
            (owner_feedback, carrier_feedback_event(carrier)),
            key=lambda row: (row.channel, row.event_id),
        )))
        separately_bound = (
            FeedbackEvent(
                channel="pr-review", event_id="review-rework", actor_id=OWNER_ID,
                actor_login="puchinya", actor_type="User", created_at=COMMENT_CREATED_AT,
                updated_at=COMMENT_CREATED_AT, kind="questions", head_sha40=PR_HEAD_SHA40,
                body_sha256="2" * 64,
                source_url=f"https://github.com/{REPOSITORY}/pull/{PR_NUMBER}#pullrequestreview-review-rework",
            ).validate(),
            FeedbackEvent(
                channel="pr-comment", event_id="followup-comment", actor_id=OWNER_ID,
                actor_login="puchinya", actor_type="User", created_at="2026-10-17T09:03:00Z",
                updated_at="2026-10-17T09:03:00Z", kind="questions", head_sha40=None,
                body_sha256="3" * 64,
                source_url=f"https://github.com/{REPOSITORY}/pull/{PR_NUMBER}#issuecomment-followup-comment",
            ).validate(),
        )
        full_snapshot = FeedbackSnapshot(
            session.subject,
            tuple(sorted((*snapshot.events, *separately_bound), key=lambda row: (row.channel, row.event_id))),
            (), current.observed_at,
        ).validate()
        without_binding = _evaluate_typed_rework_review(
            session, readiness, PR_HEAD_SHA40, full_snapshot,
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), change_request=change_request,
            previous_feedback_sha256=plan["details"]["feedback_sha256"],
            all_feedback_surfaces_read=True,
            new_scope_requested=False,
        )
        self.assertEqual(without_binding.status, "BLOCKED")
        with_binding = _evaluate_typed_rework_review(
            session, readiness, PR_HEAD_SHA40, full_snapshot,
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), change_request=change_request,
            previous_feedback_sha256=plan["details"]["feedback_sha256"],
            all_feedback_surfaces_read=True,
            new_scope_requested=False,
            separately_bound_feedback_events=separately_bound,
        )
        self.assertEqual(with_binding.status, "CHANGES_REQUESTED")
        self.assertEqual(with_binding.feedback_sha256, plan["details"]["feedback_sha256"])
        changed_carrier = replace(carrier_feedback_event(carrier), body_sha256="0" * 64)
        changed_current = FeedbackSnapshot(
            session.subject, tuple(sorted((owner_feedback, changed_carrier),
                                          key=lambda row: (row.channel, row.event_id))),
            (), current.observed_at,
        ).validate()
        with self.assertRaisesRegex(OwnerAuthorizationError, "V5 carrier differs"):
            _verified_rework_feedback_events((owner_feedback,), changed_current, change_request)
        restored = UserReviewResult.from_dict(json.loads(json.dumps(result.as_dict())))
        self.assertEqual(restored, result)
        self.assertEqual(before_snapshot.events, (owner_feedback,))

        with self.assertRaisesRegex(UserReviewRelayError, "cannot satisfy a User Review approval"):
            verify_user_review_decision_history(
                decision_history(carrier), repository=REPOSITORY, issue_number=82,
                pr_number=PR_NUMBER, repository_owner_user_id=OWNER_ID,
                authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID, session=session,
                readiness_sha256=readiness.sha256, adc_sha256=ADC_SHA256,
                pr_head_sha40=PR_HEAD_SHA40,
            )

    def test_v5_rework_follows_same_session_v4_and_preserves_predecessor(self) -> None:
        session, readiness, plan, owner_feedback, _before_snapshot = rework_fixture()
        v4_body = user_review_decision_v4_body(
            repository=REPOSITORY, issue_number=82, pr_number=PR_NUMBER, owner_id=OWNER_ID,
            review_session_id=session.sha256, readiness_sha256=readiness.sha256,
            adc_sha256=session.subject.verification_subject.adc_sha256,
            pr_head_sha40=PR_HEAD_SHA40, feedback_sha256=plan["details"]["feedback_sha256"],
            plan_sha256="5" * 64, approval_scope_sha256="4" * 64,
            predecessor_comment_id=None,
        )

        class FakeGitHub:
            repo = REPOSITORY

            def __init__(self):
                self.comments = [vars(github_comment(
                    v4_body, comment_id=100, source_issue=82, html_url_issue=82,
                ))]
                self.writes = 0

            def issue_comments(self, number):
                self.assert_issue(number)
                return list(self.comments)

            def issue_comment(self, number, comment_id):
                self.assert_issue(number)
                return next((row for row in self.comments if row["id"] == comment_id), None)

            def create_issue_comment(self, number, body):
                self.assert_issue(number)
                self.writes += 1
                self.comments.append(vars(github_comment(
                    body, comment_id=101, source_issue=number, html_url_issue=number,
                )))

            @staticmethod
            def assert_issue(number):
                if number != 82:
                    raise AssertionError("wrong Issue")

        github = FakeGitHub()
        plan["details"]["prior_review_decision_comment_id"] = 100
        change_request = publish_operator_reported_user_review_rework_decision(
            github, repository=REPOSITORY, owner_id=OWNER_ID,
            verifier_id=READ_ONLY_VERIFIER_ID, session=session, readiness=readiness, plan=plan,
        )
        self.assertEqual(github.writes, 1)
        self.assertEqual(change_request.comment_id, 101)
        self.assertEqual(change_request.predecessor_comment_id, 100)

        history = decision_history(
            SimpleNamespace(**github.comments[0]), SimpleNamespace(**github.comments[1]),
        )
        verified = verify_user_review_rework_history(
            history, repository=REPOSITORY, owner_id=OWNER_ID,
            verifier_id=READ_ONLY_VERIFIER_ID, session=session, readiness=readiness, plan=plan,
        )
        self.assertEqual(verified, change_request)
        with self.assertRaisesRegex(UserReviewRelayError, "cannot satisfy a User Review approval"):
            verify_user_review_decision_history(
                history, repository=REPOSITORY, issue_number=82, pr_number=PR_NUMBER,
                repository_owner_user_id=OWNER_ID,
                authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID, session=session,
                readiness_sha256=readiness.sha256,
                adc_sha256=session.subject.verification_subject.adc_sha256,
                pr_head_sha40=PR_HEAD_SHA40,
                feedback_sha256=plan["details"]["feedback_sha256"],
            )

        next_session = UserReviewSession(
            session.subject, "2026-10-18T09:00:00Z",
        ).validate()
        self.assertIsNone(verify_user_review_decision_history(
            history, repository=REPOSITORY, issue_number=82, pr_number=PR_NUMBER,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID, session=next_session,
            readiness_sha256=readiness.sha256,
            adc_sha256=session.subject.verification_subject.adc_sha256,
            pr_head_sha40=PR_HEAD_SHA40,
        ))

        prior_v5 = history.listed_comments[1]
        mutated_v5_payload = json.loads(prior_v5.body)
        mutated_v5_payload["pr_head_sha40"] = "f" * 40
        mutated_v5_payload["session_pr_head_sha40"] = "f" * 40
        mutated_v5 = github_comment(
            json.dumps(mutated_v5_payload, sort_keys=True, separators=(",", ":")),
            comment_id=prior_v5.id, source_issue=82, html_url_issue=82,
            created_at=prior_v5.created_at,
        )
        with self.assertRaisesRegex(UserReviewRelayError, "same-session V5 subject differs"):
            verify_user_review_decision_history(
                decision_history(history.listed_comments[0], mutated_v5),
                repository=REPOSITORY, issue_number=82, pr_number=PR_NUMBER,
                repository_owner_user_id=OWNER_ID,
                authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID, session=next_session,
                readiness_sha256=readiness.sha256,
                adc_sha256=session.subject.verification_subject.adc_sha256,
                pr_head_sha40=PR_HEAD_SHA40,
            )

        current_v4_body = user_review_decision_v4_body(
            repository=REPOSITORY, issue_number=82, pr_number=PR_NUMBER, owner_id=OWNER_ID,
            review_session_id=next_session.sha256, readiness_sha256=readiness.sha256,
            adc_sha256=session.subject.verification_subject.adc_sha256,
            pr_head_sha40=PR_HEAD_SHA40, feedback_sha256=plan["details"]["feedback_sha256"],
            plan_sha256="5" * 64, approval_scope_sha256="4" * 64,
            predecessor_comment_id=101,
        )
        current_v4 = github_comment(
            current_v4_body, comment_id=102, source_issue=82, html_url_issue=82,
            created_at="2026-10-18T09:01:00Z",
        )
        current_approval = verify_user_review_decision_history(
            decision_history(*history.listed_comments, current_v4),
            repository=REPOSITORY, issue_number=82, pr_number=PR_NUMBER,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID, session=next_session,
            readiness_sha256=readiness.sha256,
            adc_sha256=session.subject.verification_subject.adc_sha256,
            pr_head_sha40=PR_HEAD_SHA40,
            feedback_sha256=plan["details"]["feedback_sha256"],
            plan_sha256="5" * 64, approval_scope_sha256="4" * 64,
        )
        self.assertEqual(current_approval.comment_id, 102)
        self.assertEqual(current_approval.review_session_sha256, next_session.sha256)

    def test_solo_owner_without_current_decision_is_pending_but_stale_inputs_block(self) -> None:
        session, readiness, _plan, _owner_feedback, _snapshot = rework_fixture()
        snapshot = FeedbackSnapshot(
            session.subject, (), (), "2026-10-17T09:02:00Z",
        ).validate()
        result = evaluate_user_review(
            session, readiness, PR_HEAD_SHA40, snapshot,
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), relay_approval=None,
            all_feedback_surfaces_read=True,
        )
        self.assertEqual(result.status, "PENDING")
        self.assertEqual(result.next_phase, "user-review")
        self.assertIsNone(result.selected_approval_event)

        for changed in (
                {"current_pr_head_sha40": "f" * 40},
                {"all_feedback_surfaces_read": False},
                {"snapshot": replace(snapshot, unresolved_thread_ids=("thread-1",)).validate()},
                {"repository_owner_user_id": OWNER_ID + 1},
        ):
            values = {
                "session": session, "readiness": readiness,
                "current_pr_head_sha40": PR_HEAD_SHA40, "snapshot": snapshot,
                "review_mode": "solo_owner", "pr_author_user_id": OWNER_ID,
                "repository_owner_user_id": OWNER_ID,
                "authenticated_verifier_user_id": READ_ONLY_VERIFIER_ID,
                "allowed_human_user_ids": (OWNER_ID,),
                "all_feedback_surfaces_read": True,
                "previous_feedback_sha256": None, "new_scope_requested": False,
                "relay_approval": None,
            }
            values.update(changed)
            blocked = evaluate_user_review(
                values.pop("session"), values.pop("readiness"),
                values.pop("current_pr_head_sha40"), values.pop("snapshot"),
                review_mode=values.pop("review_mode"),
                pr_author_user_id=values.pop("pr_author_user_id"),
                repository_owner_user_id=values.pop("repository_owner_user_id"),
                authenticated_verifier_user_id=values.pop("authenticated_verifier_user_id"),
                allowed_human_user_ids=values.pop("allowed_human_user_ids"),
                all_feedback_surfaces_read=values.pop("all_feedback_surfaces_read"),
                previous_feedback_sha256=values.pop("previous_feedback_sha256"),
                new_scope_requested=values.pop("new_scope_requested"),
                relay_approval=values.pop("relay_approval"),
            )
            self.assertEqual(blocked.status, "BLOCKED")

        edited = replace(
            _owner_feedback, edited=True, updated_at="2026-10-17T09:03:00Z",
        ).validate()
        edited_snapshot = FeedbackSnapshot(
            session.subject, (edited,), (), "2026-10-17T09:04:00Z",
        ).validate()
        edited_result = evaluate_user_review(
            session, readiness, PR_HEAD_SHA40, edited_snapshot,
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), relay_approval=None,
            all_feedback_surfaces_read=True,
        )
        self.assertEqual(edited_result.status, "BLOCKED")

        deleted = replace(
            _owner_feedback, deleted=True, deleted_at="2026-10-17T09:03:00Z",
        ).validate()
        deleted_snapshot = FeedbackSnapshot(
            session.subject, (deleted,), (), "2026-10-17T09:04:00Z",
        ).validate()
        deleted_result = evaluate_user_review(
            session, readiness, PR_HEAD_SHA40, deleted_snapshot,
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), relay_approval=None,
            all_feedback_surfaces_read=True,
        )
        self.assertEqual(deleted_result.status, "BLOCKED")

    def test_bootstrap_rework_feedback_scope_binds_only_exact_named_remediation(self) -> None:
        session, _readiness, _plan, owner_feedback, snapshot = rework_fixture()
        prior_v4 = github_comment("verified V4 control", comment_id=100, source_issue=82)
        remediation = FeedbackEvent(
            channel="pr-review", event_id="6101461887", actor_id=OWNER_ID,
            actor_login="puchinya", actor_type="User", created_at=COMMENT_CREATED_AT,
            updated_at=COMMENT_CREATED_AT, kind="questions", head_sha40=PR_HEAD_SHA40,
            body_sha256="2" * 64,
            source_url=f"https://github.com/{REPOSITORY}/pull/82#pullrequestreview-6101461887",
        ).validate()
        control = carrier_feedback_event(prior_v4)
        descriptor = BOOTSTRAP_REWORK_ADDITIONAL_POST_V5_FEEDBACK
        additional = FeedbackEvent(
            channel=descriptor["channel"], event_id=descriptor["event_id"],
            actor_id=descriptor["actor_id"], actor_login="puchinya",
            actor_type=descriptor["actor_type"], created_at=descriptor["created_at"],
            updated_at=descriptor["updated_at"], kind="questions", head_sha40=None,
            body_sha256=descriptor["body_sha256"], source_url=descriptor["source_url"],
        ).validate()
        current = FeedbackSnapshot(
            session.subject, tuple(sorted((owner_feedback, remediation, additional, control),
                                          key=lambda row: (row.channel, row.event_id))),
            (), "2026-11-29T09:22:00Z",
        ).validate()
        targets = (
            "pr-review:6101461887:P1-legacy-issue63-adc-supersede-resume",
            "pr-review:6101461887:P1-pr-merge-recovery-v3-compatibility",
        )
        baseline, remediation_sha = _verified_rework_feedback_scope(
            snapshot, current, control_comment_ids={100}, bootstrap=True,
            owner_id=OWNER_ID, pr_head_sha40=PR_HEAD_SHA40, remediation_targets=targets,
            additional_events=(additional,),
        )
        self.assertEqual(baseline, snapshot.events)
        self.assertEqual(remediation_sha, feedback_digest((remediation,)))
        with self.assertRaisesRegex(OwnerAuthorizationError, "bootstrap feedback"):
            _verified_rework_feedback_scope(
                snapshot, current, control_comment_ids={100}, bootstrap=True,
                owner_id=OWNER_ID, pr_head_sha40=PR_HEAD_SHA40, remediation_targets=targets,
            )

        unknown = FeedbackEvent(
            channel="pr-comment", event_id="900", actor_id=OWNER_ID,
            actor_login="puchinya", actor_type="User", created_at=COMMENT_CREATED_AT,
            updated_at=COMMENT_CREATED_AT, kind="questions", head_sha40=None,
            body_sha256="3" * 64, source_url=f"https://github.com/{REPOSITORY}/pull/82#issuecomment-900",
        ).validate()
        for bad_event in (
                replace(remediation, edited=True),
                replace(remediation, deleted=True, deleted_at="2026-10-17T09:01:30Z"),
                replace(remediation, actor_id=OWNER_ID + 1),
                replace(remediation, head_sha40="e" * 40),
                unknown,
        ):
            with self.subTest(bad_event=bad_event.channel, event_id=bad_event.event_id):
                bad_events = ((owner_feedback, control, remediation, bad_event)
                              if bad_event.channel == "pr-comment"
                              else (owner_feedback, control, bad_event))
                bad_current = FeedbackSnapshot(
                    session.subject, tuple(sorted(bad_events, key=lambda row: (row.channel, row.event_id))),
                    (), "2026-10-17T09:02:00Z",
                ).validate()
                with self.assertRaisesRegex(OwnerAuthorizationError, "bootstrap feedback"):
                    _verified_rework_feedback_scope(
                        snapshot, bad_current, control_comment_ids={100}, bootstrap=True,
                        owner_id=OWNER_ID, pr_head_sha40=PR_HEAD_SHA40, remediation_targets=targets,
                    )

    def test_recovery_followup_comment_requires_exact_direct_list_direct_identity(self) -> None:
        descriptor = BOOTSTRAP_REWORK_ADDITIONAL_POST_V5_FEEDBACK
        event = FeedbackEvent(
            channel=descriptor["channel"], event_id=descriptor["event_id"],
            actor_id=descriptor["actor_id"], actor_login="puchinya",
            actor_type=descriptor["actor_type"], created_at=descriptor["created_at"],
            updated_at=descriptor["updated_at"], kind="questions", head_sha40=None,
            body_sha256=descriptor["body_sha256"], source_url=descriptor["source_url"],
        ).validate()
        current = FeedbackSnapshot(SESSION.subject, (event,), (), "2026-11-29T09:22:00Z").validate()
        rows = [{"id": int(descriptor["event_id"])}]
        github = ReadOnlyGitHub(REPOSITORY)
        github.issue_comment = lambda issue, comment_id: rows[0]  # type: ignore[method-assign]
        github.pull_conversation_comments = lambda pr: rows  # type: ignore[method-assign]
        original_v5 = SimpleNamespace(created_at="2026-11-29T09:20:00Z")
        with patch("p_ases.cli.normalize_github_feedback", return_value=(event,)) as normalize:
            self.assertEqual(
                _verified_bootstrap_additional_post_v5_feedback_event(github, current, original_v5), event,
            )
        self.assertEqual(normalize.call_count, 3)

        changes = (
            replace(event, actor_id=OWNER_ID + 1).validate(),
            replace(event, actor_type="Bot").validate(),
            replace(event, created_at="2026-11-29T09:21:13Z",
                    updated_at="2026-11-29T09:21:13Z").validate(),
            replace(event, updated_at="2026-11-29T09:22:14Z", edited=True).validate(),
            replace(event, body_sha256="0" * 64).validate(),
            replace(event, source_url=event.source_url + "-changed").validate(),
            replace(event, deleted=True, deleted_at="2026-11-29T09:22:14Z").validate(),
        )
        for changed in changes:
            with self.subTest(changed=changed):
                with patch("p_ases.cli.normalize_github_feedback",
                           side_effect=((changed,), (changed,), (changed,))):
                    with self.assertRaisesRegex(OwnerAuthorizationError, "exact owner/body/time/URL"):
                        _verified_bootstrap_additional_post_v5_feedback_event(github, current, original_v5)

        with patch("p_ases.cli.normalize_github_feedback", side_effect=((event,), (event,), (changes[4],))):
            with self.assertRaisesRegex(OwnerAuthorizationError, "exact owner/body/time/URL"):
                _verified_bootstrap_additional_post_v5_feedback_event(github, current, original_v5)

        github.pull_conversation_comments = lambda pr: [*rows, *rows]  # type: ignore[method-assign]
        with self.assertRaisesRegex(OwnerAuthorizationError, "direct/list/direct"):
            _verified_bootstrap_additional_post_v5_feedback_event(github, current, original_v5)

        github.pull_conversation_comments = lambda pr: rows  # type: ignore[method-assign]
        with patch("p_ases.cli.normalize_github_feedback", return_value=(event,)):
            with self.assertRaisesRegex(OwnerAuthorizationError, "exact owner/body/time/URL"):
                _verified_bootstrap_additional_post_v5_feedback_event(
                    github, current, SimpleNamespace(created_at="2026-11-29T09:22:00Z"),
                )

    def test_v5_rework_rejects_stale_feedback_and_unresolved_threads(self) -> None:
        session, readiness, plan, _owner_feedback, _before_snapshot = rework_fixture()
        wrong_readiness = replace(readiness, subject=replace(
            readiness.subject, pr_head_sha40="f" * 40,
        ).validate()).validate()
        row = github_comment(
            "not a decision", comment_id=101, source_issue=plan["issue_number"],
            html_url_issue=plan["issue_number"],
        )
        # The route rejects a stale Readiness before inspecting any carrier history.
        with self.assertRaisesRegex(UserReviewRelayError, "session, Readiness"):
            verify_user_review_rework_history(
                decision_history(row), repository=REPOSITORY, owner_id=OWNER_ID,
                verifier_id=READ_ONLY_VERIFIER_ID, session=session,
                readiness=wrong_readiness, plan=plan,
            )

        change_request = SimpleNamespace(
            comment_id=101, owner_id=OWNER_ID, review_session_sha256=session.sha256,
            feedback_sha256=plan["details"]["feedback_sha256"], body_sha256="1" * 64,
            created_at=COMMENT_CREATED_AT,
        )
        snapshot = FeedbackSnapshot(
            session.subject, (), ("thread-1",), "2026-10-17T09:02:00Z",
        ).validate()
        result = evaluate_user_review(
            session, readiness, PR_HEAD_SHA40, snapshot,
            review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID,
            authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,), relay_approval=change_request,
            previous_feedback_sha256=plan["details"]["feedback_sha256"],
            all_feedback_surfaces_read=True,
        )
        self.assertEqual(result.status, "BLOCKED")
        self.assertIn("unresolved GitHub review threads remain", result.reasons)


if __name__ == "__main__":
    unittest.main()

class ReviewReconfirmationTests(unittest.TestCase):
    def test_reconfirmation_requires_exact_predecessor_and_current_feedback(self):
        from p_ases.user_review import validate_review_reconfirmation
        issue = 82
        subject = replace(VERIFICATION_SUBJECT, issue_number=issue).validate()
        readiness = ReadinessResult("PASS", subject, (), ("f" * 64,), "a" * 64).validate()
        review_subject = UserReviewSubject(subject, readiness.sha256).validate()
        session = UserReviewSession(review_subject, SESSION_STARTED_AT).validate()

        class GitHub:
            def __init__(self):
                self.comments = []
            def issue_comments(self, number):
                return list(self.comments)
            def issue_comment(self, number, comment_id):
                return next(row for row in self.comments if row["id"] == comment_id)
            def create_issue_comment(self, number, body):
                n = 100 + len(self.comments)
                stamp = "2026-10-17T09:01:00Z" if n == 100 else "2026-10-17T09:03:00Z"
                self.comments.append(vars(github_comment(
                    body, comment_id=n, source_issue=issue, html_url_issue=issue, created_at=stamp,
                )))
        github = GitHub()
        args = dict(repository=REPOSITORY, issue_number=issue, pr_number=PR_NUMBER,
                    repository_owner_user_id=OWNER_ID, session=session,
                    readiness_sha256=readiness.sha256, adc_sha256=ADC_SHA256,
                    pr_head_sha40=PR_HEAD_SHA40, plan_sha256="1" * 64,
                    approval_scope_sha256="2" * 64)
        first = publish_operator_reported_user_review_decision(
            github, **args, feedback_sha256=feedback_digest(()),
        )
        carrier = carrier_feedback_event(SimpleNamespace(**github.comments[0]))
        carrier = replace(carrier, source_url=carrier.source_url)
        technical = replace(carrier, event_id="200", created_at="2026-10-17T09:02:00Z",
                            updated_at="2026-10-17T09:02:00Z", body_sha256="a" * 64)
        snapshot = FeedbackSnapshot(review_subject, tuple(sorted((carrier, technical),
                                    key=lambda row: (row.channel, row.event_id))), (),
                                    "2026-10-17T09:02:30Z").validate()
        approved_snapshot = FeedbackSnapshot(review_subject, (), (), "2026-10-17T09:00:00Z").validate()
        validate_review_reconfirmation(snapshot, first, OWNER_ID, approved_snapshot)
        old_edited = replace(technical, event_id="199", created_at="2026-10-17T08:57:00Z",
                             updated_at="2026-10-17T08:58:00Z", edited=True)
        edited_baseline = replace(approved_snapshot, events=(old_edited,))
        bound_first = replace(first, feedback_sha256=feedback_digest(edited_baseline.events))
        current_events = tuple(sorted((*snapshot.events, old_edited), key=lambda row: (row.channel, row.event_id)))
        current = replace(snapshot, events=current_events)
        validate_review_reconfirmation(current, bound_first, OWNER_ID, edited_baseline)
        changed_events = tuple(replace(row, body_sha256="b" * 64) if row == old_edited else row
                               for row in current_events)
        with self.assertRaisesRegex(UserReviewError, "changed or deleted"):
            validate_review_reconfirmation(replace(current, events=changed_events), bound_first,
                                           OWNER_ID, edited_baseline)
        outsider = replace(technical, actor_id=12345, actor_login="outsider")
        historical = replace(approved_snapshot, events=(outsider,))
        historical_approval = replace(first, feedback_sha256=feedback_digest(historical.events))
        with self.assertRaisesRegex(ValueError, "changed or deleted"):
            validate_review_reconfirmation(replace(snapshot, events=(carrier,)), historical_approval,
                                           OWNER_ID, historical)
        with self.assertRaisesRegex(ValueError, "requires new feedback"):
            validate_review_reconfirmation(replace(snapshot, events=(carrier, outsider)), first,
                                           OWNER_ID, approved_snapshot)
        digest = feedback_digest(snapshot.events)
        with self.assertRaises(UserReviewRelayError):
            publish_operator_reported_user_review_decision(
                github, **args, feedback_sha256=digest, prior_review_comment_id=999,
            )
        self.assertEqual(len(github.comments), 1)
        second = publish_operator_reported_user_review_decision(
            github, **{**args, "plan_sha256": "3" * 64, "approval_scope_sha256": "4" * 64},
            feedback_sha256=digest, prior_review_comment_id=first.comment_id,
        )
        self.assertEqual(second.evidence_type, USER_REVIEW_DECISION_SCHEMA_V4)
        self.assertEqual(second.predecessor_comment_id, first.comment_id)
        second_carrier = carrier_feedback_event(SimpleNamespace(**github.comments[1]))
        final = FeedbackSnapshot(review_subject, tuple(sorted((*snapshot.events, second_carrier),
                                 key=lambda row: (row.channel, row.event_id))), (),
                                 "2026-10-17T09:04:00Z").validate()
        options = dict(review_mode="solo_owner", pr_author_user_id=OWNER_ID,
                       repository_owner_user_id=OWNER_ID, authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
                       allowed_human_user_ids=(OWNER_ID,))
        self.assertEqual(evaluate_user_review(session, readiness, PR_HEAD_SHA40, snapshot,
                                              relay_approval=first, **options).status, "BLOCKED")
        self.assertEqual(evaluate_user_review(session, readiness, PR_HEAD_SHA40, final,
                                              relay_approval=second, **options).status, "APPROVED")
        with self.assertRaises(UserReviewRelayError):
            publish_operator_reported_user_review_decision(
                github, **args, feedback_sha256=digest, prior_review_comment_id=first.comment_id,
            )
        for bad in (replace(technical, kind="changes_requested"),
                    replace(technical, deleted=True, deleted_at="2026-10-17T09:03:00Z"),
                    replace(technical, edited=True)):
            with self.assertRaises(UserReviewError):
                validate_review_reconfirmation(replace(snapshot, events=(carrier, bad)), first, OWNER_ID,
                                               approved_snapshot)
        with self.assertRaises(UserReviewError):
            validate_review_reconfirmation(replace(snapshot, unresolved_thread_ids=("thread",)), first, OWNER_ID,
                                           approved_snapshot)

    def test_reconfirmation_cannot_replay_a_changed_subject(self):
        from p_ases.user_review_relay import _history_rows
        first = github_comment(operator_reported_decision_body(
            feedback_sha256="1" * 64, plan_sha256="2" * 64, approval_scope_sha256="3" * 64,
        ), comment_id=100, source_issue=82, html_url_issue=82)
        second = github_comment(operator_reported_decision_body(
            feedback_sha256="4" * 64, plan_sha256="5" * 64, approval_scope_sha256="6" * 64,
            predecessor_comment_id=100, pr_head_sha40="a" * 40,
        ), comment_id=101, source_issue=82, html_url_issue=82)
        with self.assertRaises(UserReviewRelayError):
            _history_rows(decision_history(first, second), REPOSITORY, 82, PR_NUMBER, OWNER_ID)


class ReviewHistoryReplayTests(unittest.TestCase):
    def setUp(self):
        subject = replace(VERIFICATION_SUBJECT, issue_number=82).validate()
        self.readiness = ReadinessResult("PASS", subject, (), ("f" * 64,), "a" * 64).validate()
        self.subject = UserReviewSubject(subject, self.readiness.sha256).validate()
        self.session = UserReviewSession(self.subject, SESSION_STARTED_AT).validate()
        self.comments = []
        test = self

        class GitHub:
            def issue_comments(self, number):
                return list(test.comments)

            def issue_comment(self, number, comment_id):
                return next(row for row in test.comments if row["id"] == comment_id)

            def create_issue_comment(self, number, body):
                index = len(test.comments)
                row = github_comment(body, comment_id=100 + index, source_issue=82, html_url_issue=82,
                                     created_at=f"2026-10-17T09:0{index + 1}:00Z")
                test.comments.append(vars(row))

        self.github = GitHub()
        self.args = dict(repository=REPOSITORY, issue_number=82, pr_number=PR_NUMBER,
                         repository_owner_user_id=OWNER_ID, session=self.session,
                         readiness_sha256=self.readiness.sha256, adc_sha256=ADC_SHA256,
                         pr_head_sha40=PR_HEAD_SHA40)

    def publish(self, feedback, plan, scope, predecessor=None):
        return publish_operator_reported_user_review_decision(
            self.github, **self.args, feedback_sha256=feedback * 64, plan_sha256=plan * 64,
            approval_scope_sha256=scope * 64, prior_review_comment_id=predecessor,
        )

    def test_reserved_markers_from_nonparticipants_do_not_block_carriers(self):
        from p_ases.user_review_relay import _read_user_review_history, _history_rows

        first = self.publish("1", "2", "3")
        owner = self.comments[0]
        outsider = {"id": 900, "login": "outsider", "type": "User"}
        self.github.collaborator_permission = lambda login: {"permission": "read", "user": outsider}
        self.comments.extend((
            {**owner, "id": 900, "user": outsider},
            {**owner, "id": 901, "user": outsider, "body": '{"schema":"PASES_USER_REVIEW_DECISION_V99"'},
            {**owner, "id": 902, "user": outsider, "body": '{"schema":"PASES_USER_REVIEW_DECISIO\\u004e_V99"}'},
        ))
        history = _read_user_review_history(self.github, 82, OWNER_ID)
        self.assertEqual([row[0] for row in _history_rows(history, REPOSITORY, 82, PR_NUMBER, OWNER_ID)],
                         [first.comment_id])
        second = self.publish("4", "5", "6", first.comment_id)
        self.assertEqual(second.predecessor_comment_id, first.comment_id)

        self.github.collaborator_permission = lambda login: {"permission": "write", "user": outsider}
        count = len(self.comments)
        with self.assertRaises(UserReviewRelayError):
            self.publish("7", "8", "9", second.comment_id)
        self.assertEqual(len(self.comments), count)

        self.github.collaborator_permission = lambda login: {"permission": "read", "user": outsider}
        self.comments[-1]["body"] = '{"schema":"PASES_USER_REVIEW_DECISIO\\u004e_V99"}'
        self.comments[-1]["user"] = owner["user"]
        with self.assertRaises(UserReviewRelayError):
            self.publish("7", "8", "9", second.comment_id)
        self.assertEqual(len(self.comments), count)
        self.comments[-1]["user"] = outsider

        def unavailable(_login):
            raise GitHubError("permission unavailable", status_code=503)

        self.github.collaborator_permission = unavailable
        with self.assertRaises(UserReviewRelayError):
            self.publish("7", "8", "9", second.comment_id)
        self.assertEqual(len(self.comments), count)

    def test_malformed_escaped_reserved_markers_block_participants(self):
        from p_ases.user_review_relay import (
            _user_review_decision_marker, _user_review_rework_recovery_marker,
        )

        first = self.publish("1", "2", "3")
        owner = self.comments[0]
        cases = (
            ('{"schema":"PASES_USER_REVIEW_DECISIO\\u004e_V5","schema":"x"}',
             _user_review_decision_marker),
            ('{"schema":"PASES\\u005fUSER_REVIEW_DECISION_V5",', _user_review_decision_marker),
            ('{"schema":"PASES\\u005fUSER_REVIEW_REWORK_RECOVERY_V1",',
             _user_review_rework_recovery_marker),
            ('{"schema":"PASES_USER_REVIEW_REWORK_RECOVER\\u0059_V1","schema":"x"}',
             _user_review_rework_recovery_marker),
        )
        for body, marker in cases:
            with self.subTest(body=body):
                self.assertIsNotNone(marker(body))
                self.comments.append({**owner, "id": 999, "body": body})
                try:
                    with self.assertRaises(UserReviewRelayError):
                        self.publish("4", "5", "6", first.comment_id)
                    self.assertEqual(len(self.comments), 2)
                finally:
                    self.comments.pop()
        self.assertIsNone(_user_review_decision_marker('{"schema":"unrelated",'))
        self.assertIsNone(_user_review_rework_recovery_marker('{"schema":"unrelated",'))

    def verify(self, comments):
        return verify_user_review_decision_history(
            UserReviewDecisionHistory(tuple(comments), {r["id"]: r for r in comments},
                                      {r["id"]: r for r in comments}, True),
            repository=REPOSITORY, issue_number=82, pr_number=PR_NUMBER,
            repository_owner_user_id=OWNER_ID, authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            session=self.session, readiness_sha256=self.readiness.sha256,
            adc_sha256=ADC_SHA256, pr_head_sha40=PR_HEAD_SHA40,
        )

    def test_all_prior_digests_are_rejected_before_write_and_on_readback(self):
        first = self.publish("1", "2", "3")
        second = self.publish("4", "5", "6", first.comment_id)
        for feedback, plan, scope in (("1", "8", "9"), ("7", "2", "9"),
                                      ("7", "8", "3"), ("7", "2", "3"),
                                      ("4", "8", "9"), ("7", "5", "9"), ("7", "8", "6")):
            with self.subTest(feedback=feedback, plan=plan, scope=scope):
                with self.assertRaises(UserReviewRelayError):
                    self.publish(feedback, plan, scope, second.comment_id)
                self.assertEqual(len(self.comments), 2)
                payload = json.loads(self.comments[1]["body"])
                payload.update(feedback_sha256=feedback * 64, plan_sha256=plan * 64,
                               approval_scope_sha256=scope * 64, predecessor_comment_id=second.comment_id)
                forged = vars(github_comment(json.dumps(payload, sort_keys=True, separators=(",", ":")),
                                             comment_id=102, source_issue=82, html_url_issue=82,
                                             created_at="2026-10-17T09:03:00Z"))
                with self.assertRaises(UserReviewRelayError):
                    self.verify([*self.comments, forged])
        third = self.publish("7", "8", "9", second.comment_id)
        self.assertEqual(self.verify(self.comments).comment_id, third.comment_id)

    def test_saved_snapshot_preflight_handles_same_second_additions(self):
        from p_ases.cli import (_approved_review_snapshot, _user_review_owner_context,
                                _user_review_rework_targets)
        from p_ases.user_review import (feedback_snapshot_path, validate_review_reconfirmation,
                                        write_feedback_snapshot)
        baseline_event = carrier_feedback_event(github_comment(
            "Earlier feedback", comment_id=42, source_issue=82, html_url_issue=82,
            created_at="2026-10-17T09:01:00Z",
        ))
        baseline = FeedbackSnapshot(self.subject, (baseline_event,), (), COMMENT_CREATED_AT).validate()
        first = publish_operator_reported_user_review_decision(
            self.github, **{k: v for k, v in self.args.items() if k != "repository_owner_user_id"},
            repository_owner_user_id=OWNER_ID, feedback_sha256=feedback_digest(baseline.events),
            plan_sha256="1" * 64, approval_scope_sha256="2" * 64,
        )
        carrier = carrier_feedback_event(SimpleNamespace(**self.comments[0]))
        same_second = replace(baseline_event, event_id="43", body_sha256="a" * 64)
        other_surface = replace(same_second, channel="pr-comment", event_id="44", body_sha256="b" * 64)
        current = FeedbackSnapshot(self.subject, tuple(sorted(
            (baseline_event, carrier, same_second, other_surface), key=lambda r: (r.channel, r.event_id),
        )), (), "2026-10-17T09:01:30Z").validate()
        self.assertEqual(
            _user_review_rework_targets(
                current, owner_id=OWNER_ID, session_started_at=first.created_at,
                control_comment_ids={first.comment_id}, approved_snapshot=baseline,
            ),
            ("issue-comment:43", "pr-comment:44"),
        )
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".agent").mkdir()
            (root / ".agent/project.json").write_bytes((ROOT / ".agent/project.json").read_bytes())
            saved_path = feedback_snapshot_path(root, baseline)
            write_feedback_snapshot(saved_path, baseline)
            current_path = feedback_snapshot_path(root, current)
            write_feedback_snapshot(current_path, current)
            args = SimpleNamespace(session=Path("session"), readiness=Path("readiness"),
                                   feedback_snapshot=current_path)
            with patch("p_ases.cli._read_only_github", return_value=self.github), \
                    patch("p_ases.cli.read_review_session", return_value=self.session), \
                    patch("p_ases.cli.read_readiness", return_value=self.readiness), \
                    patch("p_ases.cli._require_current_user_review_authority"), \
                    patch("p_ases.cli._solo_owner_identity", return_value=(OWNER_ID, OWNER_ID, READ_ONLY_VERIFIER_ID)), \
                    patch("p_ases.cli._review_payload_from_github", return_value=current), \
                    patch("p_ases.cli._names_the_merge", return_value=True), \
                    patch("p_ases.cli.ordinary_merge_details", return_value={}), \
                    patch("p_ases.cli._read_user_review_relay_approval", return_value=first):
                context = _user_review_owner_context(args, REPOSITORY, root, self.github, issue_number=82)
            self.assertEqual(context["prior_review_comment_id"], first.comment_id)
            self.assertEqual(context["details"]["feedback_sha256"], feedback_digest(current.events))
            for changed in (replace(baseline_event, body_sha256="c" * 64), None):
                events = [r for r in current.events if r != baseline_event]
                if changed is not None:
                    events.append(changed)
                altered = replace(current, events=tuple(sorted(events, key=lambda r: (r.channel, r.event_id))))
                with self.assertRaises(UserReviewError):
                    validate_review_reconfirmation(altered, first, OWNER_ID, baseline)
            saved_path.unlink()
            with self.assertRaisesRegex(Exception, "saved feedback"):
                _approved_review_snapshot(root, self.session, first.feedback_sha256)
        second = publish_operator_reported_user_review_decision(
            self.github, **{k: v for k, v in self.args.items() if k != "repository_owner_user_id"},
            repository_owner_user_id=OWNER_ID, feedback_sha256=context["details"]["feedback_sha256"],
            plan_sha256="3" * 64, approval_scope_sha256="4" * 64, prior_review_comment_id=first.comment_id,
        )
        self.comments[1]["created_at"] = self.comments[0]["created_at"]
        self.comments[1]["updated_at"] = self.comments[0]["created_at"]
        second = self.verify(self.comments)
        new_carrier = carrier_feedback_event(SimpleNamespace(**self.comments[1]))
        final = replace(current, events=tuple(sorted((*current.events, new_carrier),
                                                    key=lambda r: (r.channel, r.event_id))))
        self.assertEqual(self.verify(self.comments).comment_id, second.comment_id)
        result = evaluate_user_review(self.session, self.readiness, PR_HEAD_SHA40, final,
                                      relay_approval=second, review_mode="solo_owner",
                                      pr_author_user_id=OWNER_ID, repository_owner_user_id=OWNER_ID,
                                      authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
                                      allowed_human_user_ids=(OWNER_ID,))
        self.assertEqual(result.status, "APPROVED")
        foreign_request = replace(other_surface, channel="pr-review", event_id="45", actor_id=12345,
                                  kind="changes_requested", head_sha40=PR_HEAD_SHA40)
        with_request = replace(final, events=tuple(sorted((*final.events, foreign_request),
                                                         key=lambda r: (r.channel, r.event_id))))
        with self.assertRaisesRegex(UserReviewError, "requires new feedback"):
            validate_review_reconfirmation(with_request, second, OWNER_ID, current)
        with self.assertRaises(UserReviewError):
            validate_review_reconfirmation(with_request, second, OWNER_ID, current, (12345,))
        third = publish_operator_reported_user_review_decision(
            self.github, **self.args, feedback_sha256=feedback_digest(with_request.events),
            plan_sha256="5" * 64, approval_scope_sha256="6" * 64, prior_review_comment_id=second.comment_id,
        )
        third_carrier = carrier_feedback_event(SimpleNamespace(**self.comments[2]))
        with_request = replace(with_request, events=tuple(sorted((*with_request.events, third_carrier),
                                                               key=lambda r: (r.channel, r.event_id))))
        result = evaluate_user_review(self.session, self.readiness, PR_HEAD_SHA40, with_request,
                                      relay_approval=third, review_mode="solo_owner",
                                      pr_author_user_id=OWNER_ID, repository_owner_user_id=OWNER_ID,
                                      authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
                                      allowed_human_user_ids=(OWNER_ID,), participant_ids=(12345,))
        self.assertEqual(result.status, "BLOCKED")
        outsider_result = evaluate_user_review(
            self.session, self.readiness, PR_HEAD_SHA40, with_request,
            relay_approval=third, review_mode="solo_owner", pr_author_user_id=OWNER_ID,
            repository_owner_user_id=OWNER_ID, authenticated_verifier_user_id=READ_ONLY_VERIFIER_ID,
            allowed_human_user_ids=(OWNER_ID,),
        )
        self.assertEqual(outsider_result.status, "APPROVED")
