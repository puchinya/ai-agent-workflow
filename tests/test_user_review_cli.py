from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import io
import json
import sys
import tempfile
import unittest
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.approval_order import merge_scope_sha256
from p_ases.delivery import ReadinessResult
from p_ases.evidence_store import VerificationSubject
from p_ases.git import GitError
from p_ases.github import GitHub, GitHubError, ReadOnlyGitHub
from p_ases.owner_authorization import OwnerAuthorizationError
from p_ases.phase_evidence import PhaseEvidenceError
from p_ases.phases import Attention, IssueKind, Phase
from p_ases.profile import canonical_project_profile_sha256
from p_ases.user_review import (
    FeedbackEvent, FeedbackSnapshot, UserReviewError, UserReviewResult, UserReviewSession, UserReviewSubject,
    feedback_snapshot_path, read_review_session, review_session_path, write_review_session,
)
from p_ases.user_review_relay import (
    user_review_decision_v4_body, user_review_decision_v5_body,
)
from p_ases.cli import (
    CLIError, _latest_review_snapshot, _merge_readback, _parser, _read_only_github, _read_review_record,
    _readiness_phase_blocker, _review_participant_ids, _review_payload_from_github, _review_phase_transition, _review_repository_owner_id, _solo_owner_identity,
    _user_review_owner_context, _user_review_rework_recovery_run, _user_review_run, _user_review_session_saved,
    PhaseRestartError, main,
)
from p_ases.verification_plan import PlanEntry, create_plan
from p_ases.work import WorkError


HEAD = "a" * 40
VERIFICATION_SUBJECT = VerificationSubject(
    "octo/repo", 31, 37, 123, "b" * 64, "c" * 64, HEAD).validate()
READINESS = ReadinessResult("PASS", VERIFICATION_SUBJECT, (), ("d" * 64,), "e" * 64).validate()
USER_SUBJECT = UserReviewSubject(VERIFICATION_SUBJECT, READINESS.sha256).validate()


def readonly_fake(github):
    reader = ReadOnlyGitHub(getattr(github, "repository", "octo/repo"))
    for name in (
        "issue", "pull_request", "authenticated_user", "repository_metadata",
        "issue_comments", "issue_comment", "pull_conversation_comments", "pull_reviews",
        "pull_diff_comments", "pull_review_threads",
    ):
        if hasattr(github, name):
            setattr(reader, name, getattr(github, name))
    reader.verify_read_only_scope()
    return reader


class UserReviewCliRegressionTests(unittest.TestCase):
    def test_review_repository_owner_supports_organizations_without_implicit_human_authority(self):
        github = SimpleNamespace(repo="org/repo", repository_metadata=lambda: {
            "full_name": "org/repo", "owner": {"id": 7, "login": "org", "type": "Organization"},
        })
        self.assertEqual(_review_repository_owner_id(github), 0)
        github.repo = "other/repo"
        with self.assertRaisesRegex(ValueError, "identity"):
            _review_repository_owner_id(github)

    def test_external_review_preserves_historical_feedback_before_merging(self):
        event = FeedbackEvent("pr-comment", "12", 2, "outsider", "User", "2026-01-01T00:00:00Z",
                              "2026-01-01T00:00:00Z", "questions", None, "a" * 64, "https://example.com/12")
        historical = FeedbackSnapshot(USER_SUBJECT, (event,), (), "2026-01-01T00:00:00Z").validate()
        with tempfile.TemporaryDirectory() as temporary, \
                patch("p_ases.cli._latest_review_snapshot", return_value=historical), \
                patch("p_ases.cli.merge_feedback_history", return_value=historical) as merge:
            self._run_review(Path(temporary), self.FakeGitHub(), "start")
            self.assertEqual(merge.call_args.args[0], historical)

    def test_only_verified_participant_threads_block(self):
        class Permissions:
            def issue_comments(self, number): return []
            def pull_conversation_comments(self, number): return []
            def pull_reviews(self, number): return []
            def pull_diff_comments(self, number): return []
            def pull_review_threads(self, number):
                return [{"id": "thread", "isResolved": False, "isOutdated": False,
                         "comments": [{"databaseId": 12}]}]
            def collaborator_permission(self, login):
                return {"permission": "write" if login == "writer" else "read",
                        "user": {"id": 2, "login": login, "type": "User"}}

        event = FeedbackEvent("diff-comment", "12", 2, "writer", "User", "2026-01-01T00:00:00Z",
                              "2026-01-01T00:00:00Z", "questions", HEAD, "a" * 64, "https://example.com/12")
        deleted = replace(event, deleted=True, deleted_at="2026-01-02T00:00:00Z")
        history = FeedbackSnapshot(USER_SUBJECT, (deleted,), (), "2026-01-02T00:00:00Z").validate()
        from p_ases.user_review import merge_feedback_history
        current = replace(history, events=(), observed_at="2026-01-03T00:00:00Z")
        self.assertTrue(merge_feedback_history(history, current).events[0].deleted)
        with patch("p_ases.cli._review_repository_owner_id", return_value=1), \
                patch("p_ases.cli.normalize_github_feedback", return_value=(event,)):
            snapshot = _review_payload_from_github(Permissions(), USER_SUBJECT, observed_at="2026-01-01T00:00:00Z", verify_participants=True)
            self.assertEqual(snapshot.unresolved_thread_ids, ("thread",))
        outsider = FeedbackEvent(**{**event.__dict__, "actor_login": "outsider"})
        with patch("p_ases.cli._review_repository_owner_id", return_value=1), \
                patch("p_ases.cli.normalize_github_feedback", return_value=(outsider,)):
            snapshot = _review_payload_from_github(Permissions(), USER_SUBJECT, observed_at="2026-01-01T00:00:00Z", verify_participants=True)
            self.assertEqual(snapshot.unresolved_thread_ids, ())
            self.assertEqual(snapshot.events, ())
        with patch("p_ases.cli._review_repository_owner_id", return_value=1), \
                patch("p_ases.cli.normalize_github_feedback", return_value=()):
            with self.assertRaises(GitHubError):
                _review_payload_from_github(Permissions(), USER_SUBJECT, observed_at="2026-01-01T00:00:00Z", verify_participants=True)

    def test_nonparticipant_decision_comment_cannot_block_review(self):
        event = FeedbackEvent("pr-comment", "12", 2, "reader", "User", "2026-01-01T00:00:00Z",
                              "2026-01-01T00:00:00Z", "changes_requested", HEAD, "a" * 64,
                              "https://example.com/12")
        github = SimpleNamespace(issue_comments=lambda _: [], pull_conversation_comments=lambda _: [],
                                 pull_reviews=lambda _: [], pull_diff_comments=lambda _: [],
                                 pull_review_threads=lambda _: [],
                                 collaborator_permission=lambda _: {"permission": "read",
                                     "user": {"id": 2, "login": "reader", "type": "User"}})
        with patch("p_ases.cli._review_repository_owner_id", return_value=1),                 patch("p_ases.cli.normalize_github_feedback", return_value=(event,)):
            snapshot = _review_payload_from_github(github, USER_SUBJECT,
                observed_at="2026-01-01T00:00:00Z", verify_participants=True)
        self.assertEqual(snapshot.events, ())

    def test_external_review_preserves_explicit_reviewer_and_ignores_unrelated_feedback(self):
        from p_ases.user_review import evaluate_user_review, feedback_digest
        timestamp = "2026-01-01T00:00:00Z"
        approval = FeedbackEvent("pr-review", "12", 2, "reader", "User", timestamp,
                                 timestamp, "approved", HEAD, "a" * 64, "https://example.com/12")
        outsider = FeedbackEvent("pr-comment", "13", 3, "outsider", "User", timestamp,
                                 timestamp, "questions", None, "b" * 64, "https://example.com/13")
        diff = replace(outsider, channel="diff-comment", event_id="14", head_sha40=HEAD)
        writer = replace(diff, event_id="15", actor_id=4, actor_login="writer")
        permissions = {"reader": (2, "read"), "outsider": (3, "read"), "writer": (4, "write")}
        threads = []
        github = SimpleNamespace(issue_comments=lambda _: [], pull_conversation_comments=lambda _: [],
                                 pull_reviews=lambda _: [], pull_diff_comments=lambda _: [],
                                 pull_review_threads=lambda _: threads,
                                 collaborator_permission=lambda login: {
                                     "permission": permissions[login][1], "user": {
                                         "id": permissions[login][0], "login": login, "type": "User"}})
        def collect(events):
            with patch("p_ases.cli._review_repository_owner_id", return_value=1),                     patch("p_ases.cli.normalize_github_feedback", return_value=events):
                return _review_payload_from_github(github, USER_SUBJECT, observed_at=timestamp,
                                                   verify_participants=True, reviewer_ids=(2,))
        baseline = collect((approval,))
        threads.append({"id": "outsider-thread", "isResolved": False, "isOutdated": False,
                        "comments": [{"databaseId": 14}]})
        current = collect((approval, outsider, diff))
        self.assertEqual(current.events, baseline.events)
        self.assertEqual(current.unresolved_thread_ids, ())
        self.assertEqual(feedback_digest(current.events), feedback_digest(baseline.events))
        def evaluate(snapshot):
            return evaluate_user_review(USER_SUBJECT, READINESS, HEAD, snapshot.events,
                review_mode="external_reviewer", allowed_human_user_ids=(2,),
                unresolved_thread_ids=snapshot.unresolved_thread_ids)
        self.assertEqual(evaluate(baseline).status, "APPROVED")
        self.assertEqual(evaluate(current), evaluate(baseline))
        threads.append({"id": "writer-thread", "isResolved": False, "isOutdated": False,
                        "comments": [{"databaseId": 15}]})
        blocked = collect((approval, outsider, diff, writer))
        self.assertEqual(blocked.unresolved_thread_ids, ("writer-thread",))
        self.assertEqual(evaluate(blocked).status, "BLOCKED")

    def test_review_participants_require_verified_repository_permission(self):
        class Permissions:
            def __init__(self):
                self.calls = []

            def collaborator_permission(self, login):
                self.calls.append(login)
                if login == "unavailable":
                    raise GitHubError("unavailable", status_code=503)
                permission = {"writer": "write", "outsider": "read"}[login]
                return {"permission": permission, "user": {
                    "id": {"writer": 2, "outsider": 3}[login], "login": login, "type": "User",
                }}

        def event(identifier, login, actor_type="User"):
            return SimpleNamespace(actor_id=identifier, actor_login=login, actor_type=actor_type,
                                   kind="changes_requested", deleted=False)

        github = Permissions()
        snapshot = SimpleNamespace(events=(event(1, "owner"), event(2, "writer"),
                                           event(2, "writer"), event(3, "outsider"),
                                           event(4, "robot[bot]", "Bot")))
        self.assertEqual(_review_participant_ids(github, snapshot, 1), {1, 2})
        self.assertEqual(github.calls, ["writer", "outsider"])
        with self.assertRaisesRegex(ValueError, "permission"):
            _review_participant_ids(github, SimpleNamespace(events=(event(9, "unavailable"),)), 1)
        with self.assertRaisesRegex(ValueError, "mismatched"):
            _review_participant_ids(github, SimpleNamespace(events=(event(9, "writer"),)), 1)

    def test_historical_participant_is_preserved_after_permission_downgrade(self):
        from p_ases.user_review import merge_feedback_history
        event = FeedbackEvent("pr-comment", "12", 2, "writer", "User", "2026-01-01T00:00:00Z",
                              "2026-01-01T00:00:00Z", "questions", None, "a" * 64, "https://example.com/12")
        previous = FeedbackSnapshot(USER_SUBJECT, (event,), (), "2026-01-01T00:00:00Z").validate()
        github = SimpleNamespace(issue_comments=lambda _: [], pull_conversation_comments=lambda _: [],
                                 pull_reviews=lambda _: [], pull_diff_comments=lambda _: [],
                                 pull_review_threads=lambda _: [],
                                 collaborator_permission=lambda login: {"permission": "read", "user": {
                                     "id": 2, "login": login, "type": "User"}})
        def collect(events, historical=None):
            with patch("p_ases.cli._review_repository_owner_id", return_value=1), \
                    patch("p_ases.cli.normalize_github_feedback", return_value=events):
                return _review_payload_from_github(github, USER_SUBJECT, observed_at="2026-01-02T00:00:00Z",
                                                   verify_participants=True, historical=historical)
        self.assertEqual(collect((event,)).events, ())
        live = collect((event,), previous)
        self.assertEqual(merge_feedback_history(previous, live).events, (event,))
        changed = replace(event, body_sha256="b" * 64, updated_at="2026-01-02T00:00:00Z", edited=True)
        self.assertTrue(merge_feedback_history(previous, collect((changed,), previous)).events[0].edited)
        self.assertTrue(merge_feedback_history(previous, collect((), previous)).events[0].deleted)

    def test_initial_owner_plan_rejects_feedback_changed_during_session(self):
        session = UserReviewSession(USER_SUBJECT, "2026-01-01T00:01:00Z").validate()
        event = FeedbackEvent("pr-comment", "12", 42, "writer", "User", "2026-01-01T00:00:00Z",
                              "2026-01-01T00:02:00Z", "questions", None, "a" * 64,
                              "https://example.com/12", edited=True).validate()
        args = SimpleNamespace(session=Path("session"), readiness=Path("readiness"), feedback_snapshot=Path("feedback"))
        self_approval = replace(event, channel="pr-review", kind="approved", head_sha40=HEAD,
                                updated_at=event.created_at, edited=False)
        cases = ((event, "deleted or edited"),
                 (replace(event, edited=False, deleted=True, deleted_at="2026-01-01T00:02:00Z"), "deleted or edited"),
                 (self_approval, "formal self-approval"))
        for changed, reason in cases:
            snapshot = FeedbackSnapshot(USER_SUBJECT, (changed,), (), "2026-01-01T00:03:00Z").validate()
            with patch("p_ases.cli.read_review_session", return_value=session), \
                    patch("p_ases.cli.read_readiness", return_value=READINESS), \
                    patch("p_ases.cli.read_feedback_snapshot", return_value=snapshot), \
                    patch("p_ases.cli._require_current_user_review_authority"), \
                    patch("p_ases.cli._solo_owner_identity", return_value=(42, 42, 99)), \
                    patch("p_ases.cli._review_payload_from_github", return_value=snapshot), \
                    patch("p_ases.cli._review_participant_ids", return_value={42}):
                with self.assertRaisesRegex(UserReviewError, reason):
                    _user_review_owner_context(args, "octo/repo", ROOT, ReadOnlyGitHub("octo/repo"), issue_number=31)

    class FakeGitHub:
        def __init__(self, phase="verification", attention=None, kind_labels=None,
                     repository="octo/repo", issue_number=31, pr_number=37):
            self.phase = phase
            self.issue_number = issue_number
            self.pr_number = pr_number
            self.repository = repository
            self.attention = attention
            self.kind_labels = list(kind_labels if kind_labels is not None else ["kind:child"])
            self.label_writes = []
            self.lose_next_label_response = False
            self.issue_reads = 0
            self.add_attention_on_issue_read = None
            self.comments = []
            self.comment_writes = 0

        def issue(self, _number):
            self.issue_reads += 1
            if self.issue_reads == self.add_attention_on_issue_read:
                self.attention = "blocked"
            labels = ([{"name": name} for name in self.kind_labels]
                      + [{"name": f"phase:{self.phase}"}])
            if self.attention is not None:
                labels.append({"name": f"attention:{self.attention}"})
            return {
                "number": self.issue_number, "state": "open", "pull_request": None,
                "repository_url": f"https://api.github.com/repos/{self.repository}", "labels": labels,
                "sub_issues_summary": {"total": 0},
                **({"parent_issue_url": f"https://api.github.com/repos/{self.repository}/issues/1"}
                   if "kind:child" in self.kind_labels else {}),
            }

        def replace_issue_labels(self, _number, labels):
            self.label_writes.append(list(labels))
            self.phase = next(label.removeprefix("phase:") for label in labels
                              if label.startswith("phase:"))
            attention_labels = [label.removeprefix("attention:") for label in labels
                                if label.startswith("attention:")]
            self.attention = attention_labels[0] if attention_labels else None
            if self.lose_next_label_response:
                self.lose_next_label_response = False
                raise GitHubError("simulated lost label PUT response")

        def pull_request(self, _number):
            return {
                "number": self.pr_number, "state": "open", "draft": False,
                "base": {"ref": "main", "sha": "1" * 40,
                         "repo": {"id": 1401910271, "full_name": self.repository}},
                "head": {"ref": "pases/user-review-integration", "sha": HEAD,
                         "repo": {"id": 1401910271, "full_name": self.repository}},
                "body": f"Closes #{self.issue_number}",
                "user": {"id": 3744776, "login": "puchinya", "type": "User"},
            }

        def authenticated_user(self):
            return {"id": 91827364, "login": "review-verifier", "type": "User"}

        def repository_metadata(self):
            return {
                "id": 1401910271, "full_name": self.repository,
                "owner": {"id": 3744776, "login": "puchinya", "type": "User"},
            }

        def issue_comments(self, number):
            if number != self.issue_number:
                raise AssertionError("wrong Issue comment read")
            return list(self.comments)

        def issue_comment(self, number, comment_id):
            if number != self.issue_number:
                raise AssertionError("wrong direct Issue comment read")
            return next((row for row in self.comments if row["id"] == comment_id), None)

        def create_issue_comment(self, number, body):
            if number != self.issue_number:
                raise AssertionError("wrong Issue comment write")
            self.comment_writes += 1
            raise AssertionError("PENDING User Review must not write a decision carrier")

        @staticmethod
        def _empty_pr_surface(_number):
            return []

        pull_conversation_comments = _empty_pr_surface
        pull_reviews = _empty_pr_surface
        pull_diff_comments = _empty_pr_surface
        pull_review_threads = _empty_pr_surface

    @staticmethod
    def _run_review(root, github, verb, *, readiness=READINESS, current_adc=None,
                    final_adc=None, requested_head=HEAD, requested_kind=None,
                    review_mode="external_reviewer", real_pr_subject=False,
                    real_feedback=False, real_plan=False, repository="octo/repo",
                    issue_number=31, pr_number=37):
        verified_adc = current_adc or SimpleNamespace(
            pointer=SimpleNamespace(state="approved", comment_id=5, sha256="f" * 64),
        )

        def feedback(_github, subject, *, observed_at, verify_participants=False, reviewer_ids=(), historical=None):
            return FeedbackSnapshot(subject, (), (), observed_at).validate()

        argv = ["user-review", verb, str(issue_number), str(pr_number), requested_head,
                str(root / "plan.json"), str(root / "readiness.json"),
                "--repo", repository, "--root", str(root)]
        if requested_kind is not None:
            argv.extend(["--kind", requested_kind])
        args = _parser().parse_args(argv)
        output = io.StringIO()
        plan = SimpleNamespace(repository=repository, issue_number=issue_number, sha256="c" * 64)
        subject_patch = (contextlib.nullcontext() if real_pr_subject else
                         patch("p_ases.cli._subject", return_value=VERIFICATION_SUBJECT))
        pr_patch = (contextlib.nullcontext() if real_pr_subject else
                    patch("p_ases.cli._readback_current_pr", return_value={"head_sha": HEAD}))
        feedback_patch = (contextlib.nullcontext() if real_feedback else patch(
            "p_ases.cli._review_payload_from_github", side_effect=feedback,
        ))
        plan_patch = (contextlib.nullcontext() if real_plan else
                      patch("p_ases.cli._load_plan", return_value=(plan, (), (), ())))
        with patch("p_ases.cli._approved_issue_adc", side_effect=lambda gh, number, _r: (gh.issue(number), verified_adc)), \
                patch("p_ases.cli.verify_adc", return_value=final_adc or verified_adc), \
                plan_patch, \
                subject_patch, pr_patch, \
                patch("p_ases.cli.load_profile", return_value=SimpleNamespace(
                    final_delivery_review_mode=review_mode)), \
                patch("p_ases.cli._read_execution_identity", return_value=object()), \
                patch("p_ases.cli.read_pr_binding", return_value=object()), \
                patch("p_ases.cli._current_base_evidence_for_pr", return_value=None), \
                patch("p_ases.cli.read_readiness", return_value=readiness), \
                feedback_patch, \
                patch("p_ases.cli._review_phase_transition", wraps=_review_phase_transition) as transition, \
                patch("p_ases.cli._read_only_github", side_effect=lambda _github: readonly_fake(github)), \
                contextlib.redirect_stdout(output):
            status = _user_review_run(args, repository, root, github)
        return status, json.loads(output.getvalue()), transition

    def test_solo_owner_start_sync_and_status_wait_on_valid_historical_v4_v5(self):
        repository = "puchinya/ai-agent-workflow"
        issue_number = 81
        pr_number = 82
        subject = VerificationSubject(
            repository, issue_number, pr_number, 123, "b" * 64, "c" * 64, HEAD,
        ).validate()
        readiness = ReadinessResult("PASS", subject, (), ("d" * 64,), "e" * 64).validate()
        review_subject = UserReviewSubject(subject, readiness.sha256).validate()

        def issue_comment(identifier, body, created_at):
            return {
                "id": identifier, "body": body,
                "user": {"id": 3744776, "login": "puchinya", "type": "User"},
                "created_at": created_at, "updated_at": created_at,
                "url": f"https://api.github.com/repos/{repository}/issues/comments/{identifier}",
                "issue_url": f"https://api.github.com/repos/{repository}/issues/{issue_number}",
                "html_url": f"https://github.com/{repository}/issues/{issue_number}#issuecomment-{identifier}",
            }

        old_session = "9" * 64
        feedback_sha = "d" * 64
        plan_sha = "e" * 64
        scope_sha = "f" * 64
        v4 = user_review_decision_v4_body(
            repository=repository, issue_number=issue_number, pr_number=pr_number, owner_id=3744776,
            review_session_id=old_session, readiness_sha256=readiness.sha256,
            adc_sha256=subject.adc_sha256, pr_head_sha40=HEAD,
            feedback_sha256=feedback_sha, plan_sha256=plan_sha,
            approval_scope_sha256=scope_sha, predecessor_comment_id=None,
        )
        v5 = user_review_decision_v5_body(
            repository=repository, issue_number=issue_number, pr_number=pr_number, owner_id=3744776,
            review_session_id=old_session, readiness_sha256=readiness.sha256,
            session_adc_comment_id=subject.adc_comment_id,
            session_adc_sha256=subject.adc_sha256,
            session_pr_head_sha40=HEAD, feedback_sha256=feedback_sha,
            plan_sha256=plan_sha, approval_scope_sha256=scope_sha,
            current_adc_comment_id=subject.adc_comment_id,
            current_adc_sha256=subject.adc_sha256,
            source_head_sha40=HEAD, remediation_targets=("pr-review:old",),
            remediation_scope_sha256="a" * 64, bootstrap=False,
            predecessor_comment_id=100,
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".agent").mkdir()
            (root / ".agent" / "project.json").write_bytes((ROOT / ".agent" / "project.json").read_bytes())
            github = self.FakeGitHub(
                phase="verification", kind_labels=["kind:child"], repository=repository,
                issue_number=issue_number, pr_number=pr_number,
            )
            github.comments = [
                issue_comment(100, v4, "2026-11-28T09:00:00Z"),
                issue_comment(101, v5, "2026-11-28T09:01:00Z"),
            ]
            current_adc = SimpleNamespace(pointer=SimpleNamespace(
                state="approved", comment_id=subject.adc_comment_id,
                sha256=subject.adc_sha256,
            ))
            def start():
                return self._run_review(
                    root, github, "start", readiness=readiness, current_adc=current_adc,
                    review_mode="solo_owner", real_pr_subject=True, real_feedback=True,
                    repository=repository, issue_number=issue_number, pr_number=pr_number,
                )

            # A request that cannot be written stops before the session is saved.
            with patch("p_ases.cli._require_review_request", side_effect=CLIError("no request")):
                status, result, _transition = start()
            self.assertEqual((status, result["reasons"], github.phase), (2, ["no request"], "verification"))
            self.assertFalse(review_session_path(root, review_subject).exists())
            with patch("p_ases.cli._require_review_request") as request:
                status, result, transition = start()
            self.assertEqual((repository, issue_number, pr_number, HEAD), request.call_args.args[1:])
            self.assertEqual((status, result["status"]), (2, "PENDING"), result)
            self.assertEqual(github.phase, "user-review")
            self.assertEqual(github.label_writes, [["kind:child", "phase:user-review"]])
            transition.assert_called_once()
            self.assertIsNone(result["selected_approval_event"])
            self.assertIsNone(result["selected_change_request_evidence"])
            saved_session = read_review_session(review_session_path(root, review_subject))

            for verb in ("sync", "status"):
                status, result, _transition = self._run_review(
                    root, github, verb, readiness=readiness, current_adc=current_adc,
                    review_mode="solo_owner", real_pr_subject=True, real_feedback=True,
                    repository=repository, issue_number=issue_number, pr_number=pr_number,
                )
                self.assertEqual((status, result["status"]), (2, "PENDING"))
                self.assertEqual(read_review_session(review_session_path(root, review_subject)), saved_session)
            self.assertEqual(github.label_writes, [["kind:child", "phase:user-review"]])
            self.assertEqual(github.comment_writes, 0)

            approved_at = (datetime.fromisoformat(saved_session.started_at.replace("Z", "+00:00"))
                           + timedelta(minutes=1)).isoformat(timespec="microseconds").replace("+00:00", "Z")
            approval_body = user_review_decision_v4_body(
                repository=repository, issue_number=issue_number, pr_number=pr_number,
                owner_id=3744776, review_session_id=saved_session.sha256,
                readiness_sha256=readiness.sha256, adc_sha256=subject.adc_sha256,
                pr_head_sha40=HEAD, feedback_sha256=result["feedback_sha256"],
                plan_sha256="5" * 64, approval_scope_sha256="6" * 64,
                predecessor_comment_id=101,
            )
            github.comments.append(issue_comment(103, approval_body, approved_at))
            status, approved, _transition = self._run_review(
                root, github, "sync", readiness=readiness, current_adc=current_adc,
                review_mode="solo_owner", real_pr_subject=True, real_feedback=True,
                repository=repository, issue_number=issue_number, pr_number=pr_number,
            )
            self.assertEqual((status, approved["status"]), (0, "APPROVED"), approved)
            self.assertEqual(approved["selected_approval_event"], "user-review-relay:103")
            self.assertEqual(approved["selected_approval_evidence"]["evidence_type"],
                             "PASES_USER_REVIEW_DECISION_V4")
            self.assertEqual(read_review_session(review_session_path(root, review_subject)), saved_session)
            self.assertEqual(github.label_writes, [["kind:child", "phase:user-review"]])
            github.comments.append(issue_comment(
                104, '{"schema":"PASES\\u005fUSER_REVIEW_REWORK_RECOVERY_V1",',
                "2026-11-28T09:03:00Z",
            ))
            status, blocked, _transition = self._run_review(
                root, github, "status", readiness=readiness, current_adc=current_adc,
                review_mode="solo_owner", real_pr_subject=True, real_feedback=True,
                repository=repository, issue_number=issue_number, pr_number=pr_number,
            )
            self.assertEqual((status, blocked["status"]), (2, "BLOCKED"), blocked)
            self.assertEqual(github.comment_writes, 0)

    def test_solo_owner_identity_rejects_generic_writable_github_client(self):
        with self.assertRaisesRegex(CLIError, "dedicated read-only"):
            _solo_owner_identity(GitHub("puchinya/ai-agent-workflow"),
                                 "puchinya/ai-agent-workflow", 63, 64, HEAD)

    def test_user_review_constructs_a_distinct_read_only_client(self):
        broker = GitHub("puchinya/ai-agent-workflow")
        reader = _read_only_github(broker)
        self.assertIsNot(reader, broker)
        self.assertIs(type(reader), ReadOnlyGitHub)
        reader.verify_read_only_scope()

    def test_solo_owner_identity_uses_verifier_principal_from_read_only_route(self):
        reader = ReadOnlyGitHub("puchinya/ai-agent-workflow")
        reader.repository_metadata = lambda: {
            "id": 1401910271, "full_name": "puchinya/ai-agent-workflow",
            "owner": {"type": "User", "id": 3744776, "login": "puchinya"},
        }
        reader.pull_request = lambda _number: {
            "head": {"sha": HEAD}, "user": {"type": "User", "id": 3744776},
        }
        reader.authenticated_user = lambda: {"type": "User", "id": 9881, "login": "verifier-bot"}
        self.assertEqual(
            _solo_owner_identity(reader, "puchinya/ai-agent-workflow", 63, 64, HEAD),
            (3744776, 3744776, 9881),
        )

    def test_solo_owner_identity_uses_current_issue_and_pr_without_history(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".agent").mkdir()
            profile_bytes = (ROOT / ".agent" / "project.json").read_bytes()
            profile_path = root / ".agent" / "project.json"
            crlf_profile_bytes = profile_bytes.replace(b"\r\n", b"\n").replace(
                b"\n", b"\r\n",
            )
            self.assertEqual(
                canonical_project_profile_sha256(profile_bytes),
                canonical_project_profile_sha256(crlf_profile_bytes),
            )
            self.assertNotEqual(
                canonical_project_profile_sha256(profile_bytes),
                canonical_project_profile_sha256(profile_bytes + b" "),
            )
            profile_path.write_bytes(crlf_profile_bytes)
            issue_body = "Exact current Issue body"
            pr_body = "Refs #128"
            branch_ref = "pases/issue-128-user-review"
            reader = ReadOnlyGitHub("puchinya/ai-agent-workflow")
            reader.verify_read_only_scope()
            issue_numbers, children = [], 0
            reader.repository_metadata = lambda: {
                "id": 1401910271, "full_name": "puchinya/ai-agent-workflow",
                "owner": {"id": 3744776, "login": "puchinya", "type": "User"},
            }

            def read_issue(number):
                issue_numbers.append(number)
                if number != 128:
                    raise AssertionError("User Review must read only its requested Issue")
                return {
                    "number": 128, "id": 128001, "state": "open", "pull_request": None,
                    "repository_url": "https://api.github.com/repos/puchinya/ai-agent-workflow",
                    "body": issue_body,
                    "sub_issues_summary": {"total": children},
                    "labels": [{"name": label} for label in ("enhancement", "phase:user-review")],
                }

            reader.issue = read_issue
            reader.pull_request = lambda number: {
                "number": number, "state": "open", "draft": False, "merged": False,
                "merged_at": None, "title": "Test PR for Issue #128", "body": pr_body,
                "head": {"sha": HEAD, "ref": branch_ref,
                         "repo": {"id": 1401910271}},
                "base": {"ref": "main", "sha": "b" * 40, "repo": {"id": 1401910271}},
                "user": {"id": 3744776, "type": "User"},
            }
            reader.authenticated_user = lambda: {"id": 9881, "type": "User"}
            verified = SimpleNamespace(
                pointer=SimpleNamespace(
                    comment_id=456,
                    sha256="f" * 64,
                    state="approved",
                ),
                contract=SimpleNamespace(
                    sha256="f" * 64,
                    content=b"current approved ADC bytes",
                ),
            )
            with patch("p_ases.cli.verify_adc", return_value=verified):
                self.assertEqual(
                    _solo_owner_identity(reader, "puchinya/ai-agent-workflow", 128, 129, HEAD, root=root),
                    (3744776, 3744776, 9881),
                )
                for children, reason in ((2, "ordinary single or child Issue"), (None, "kind is undecided")):
                    with self.subTest(children=children), self.assertRaisesRegex((CLIError, ValueError), reason):
                        _solo_owner_identity(reader, "puchinya/ai-agent-workflow", 128, 129, HEAD, root=root)
                children = 0
                read, position = reader.issue, len(issue_numbers)
                _solo_owner_identity(reader, "puchinya/ai-agent-workflow", 128, 129, HEAD, root=root)
                last = len(issue_numbers) - position

                def becomes_parent(number):
                    nonlocal children
                    children = 1 if len(issue_numbers) - position == last - 1 else 0
                    return read(number)

                position, reader.issue = len(issue_numbers), becomes_parent
                with self.assertRaisesRegex(CLIError, "kind changed during the identity check"):
                    _solo_owner_identity(reader, "puchinya/ai-agent-workflow", 128, 129, HEAD, root=root)
                reader.issue, children = read, 0
                for invalid_profile in (
                        profile_bytes.replace(b"\n", b"\r", 1),
                        b"{malformed-json"):
                    profile_path.write_bytes(invalid_profile)
                    with self.assertRaisesRegex(CLIError, "project profile"):
                        _solo_owner_identity(
                            reader, "puchinya/ai-agent-workflow", 128, 129, HEAD, root=root,
                        )
            self.assertTrue(issue_numbers and all(item == 128 for item in issue_numbers))

    def test_solo_owner_identity_accepts_only_a_verified_consumer(self):
        repository, owner_id, repository_id = "owner/consumer", 440, 556
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".agent").mkdir()
            profile_path = root / ".agent" / "project.json"
            profile = json.loads((ROOT / ".agent" / "project.json").read_text(encoding="utf-8"))
            profile["final_delivery"] = {"review_mode": "solo_owner"}
            profile_path.write_text(json.dumps(profile), encoding="utf-8")
            reader = ReadOnlyGitHub(repository)
            metadata = {"id": repository_id, "full_name": repository,
                        "owner": {"id": owner_id, "login": "owner", "type": "User"}}
            pull = {
                "number": 9, "state": "open", "draft": False, "merged": False, "merged_at": None,
                "body": "Closes #57", "head": {"sha": HEAD, "repo": {"id": repository_id}},
                "base": {"ref": "main", "sha": "b" * 40, "repo": {"id": repository_id}},
                "user": {"id": owner_id, "type": "User"},
            }
            reader.repository_metadata = lambda: metadata
            reader.pull_request = lambda _number: pull
            reader.authenticated_user = lambda: {"id": 9881, "type": "User"}
            # Production-only Issue numbers are ordinary Issues in a consumer.
            reader.issue = lambda number: {
                "number": number, "id": 1, "state": "open", "pull_request": None, "body": "body",
                "repository_url": f"https://api.github.com/repos/{repository}",
                "sub_issues_summary": {"total": 0}, "labels": [{"name": "kind:single"}, {"name": "phase:verification"}],
            }
            verified = SimpleNamespace(pointer=SimpleNamespace(state="approved"))
            pinned = SimpleNamespace(activation_issue_number=1, activation_comment_id=70)
            record = SimpleNamespace(review_mode="solo_owner")

            def identity(name=repository):
                return _solo_owner_identity(reader, name, 57, 9, HEAD, root=root)

            with patch("p_ases.cli.verify_adc", return_value=verified), \
                    patch("p_ases.phase_evidence._check_activation") as activation, \
                    patch("p_ases.cli.read_gate_selection", return_value=(60, pinned, "body")), \
                    patch("p_ases.cli.read_consumer_activation_history", return_value=[(record, 70)]):
                self.assertEqual(identity(), (owner_id, owner_id, 9881))
                with self.assertRaisesRegex(CLIError, "malformed"):
                    identity("puchinya/ai-agent-workflow")
                with self.assertRaisesRegex(CLIError, "malformed"):
                    identity("owner/another")

                activation.side_effect = PhaseEvidenceError("Activation is missing")
                with self.assertRaisesRegex(CLIError, "Activation is not verified"):
                    identity()
                activation.side_effect = None
                record.review_mode = None
                with self.assertRaisesRegex(CLIError, "did not select solo_owner"):
                    identity()
                record.review_mode = "solo_owner"

                pull["user"] = {"id": 7, "type": "User"}
                with self.assertRaisesRegex(CLIError, "authored by its repository owner"):
                    identity()
                pull["user"] = {"id": owner_id, "type": "User"}
                pull["head"]["sha"] = "c" * 40
                with self.assertRaisesRegex(CLIError, "current PR HEAD"):
                    identity()
                pull["head"]["sha"] = HEAD
                metadata["owner"]["type"] = "Organization"
                with self.assertRaisesRegex(CLIError, "user-owned"):
                    identity()
                metadata["owner"]["type"] = "User"
                profile["final_delivery"] = {"review_mode": "external_reviewer"}
                profile_path.write_text(json.dumps(profile), encoding="utf-8")
                with self.assertRaisesRegex(CLIError, "does not enable solo_owner"):
                    identity()

    def test_solo_owner_identity_keeps_production_repository_and_owner_pins(self):
        reader = ReadOnlyGitHub("puchinya/ai-agent-workflow")
        reader.pull_request = lambda _number: {
            "head": {"sha": HEAD}, "user": {"type": "User", "id": 3744776},
        }
        reader.authenticated_user = lambda: {"type": "User", "id": 9881}
        for repository_id, owner_id in ((556, 3744776), (1401910271, 440)):
            reader.repository_metadata = lambda: {
                "id": repository_id, "full_name": "puchinya/ai-agent-workflow",
                "owner": {"type": "User", "id": owner_id, "login": "puchinya"},
            }
            with self.assertRaisesRegex(CLIError, "pinned identity"):
                _solo_owner_identity(reader, "puchinya/ai-agent-workflow", 63, 64, HEAD)
        with self.assertRaisesRegex(CLIError, "malformed"):
            _solo_owner_identity(reader, "puchinya/ai-agent-workflow", 57, 64, HEAD)

    def test_consumer_feedback_reads_owner_decisions_with_its_verified_identity(self):
        repository, owner_id = "owner/consumer", 440
        payload = {
            "schema": "PASES_OWNER_DECISION_V4", "repository": repository, "issue_number": 57,
            "operation": "ADC_APPROVE", "subject_sha256": "a" * 64, "plan_sha256": "f" * 64,
            "operation_plan_sha256": "a" * 64, "approval_scope_sha256": "d" * 64, "pr_number": None,
            "pr_head_sha40": None, "owner_id": owner_id,
            "evidence_channel": "operator_reported_cli_v1", "predecessor_comment_id": None,
        }

        def carrier(**changes):
            canonical = json.dumps({**payload, **changes}, sort_keys=True, separators=(",", ":"))
            return {
                "id": 70, "body": f"<!-- PASES_OWNER_DECISION_V4\n{canonical}\n-->",
                "url": f"https://api.github.com/repos/{repository}/issues/comments/70",
                "issue_url": f"https://api.github.com/repos/{repository}/issues/57",
                "html_url": f"https://github.com/{repository}/issues/57#issuecomment-70",
                "created_at": "2026-12-25T00:00:00Z", "updated_at": "2026-12-25T00:00:00Z",
                "user": {"id": owner_id, "login": "owner", "type": "User"},
            }

        rows = [carrier()]
        reader = ReadOnlyGitHub(repository)
        reader.repository_metadata = lambda: {
            "id": 556, "full_name": repository, "owner": {"id": owner_id, "login": "owner", "type": "User"},
        }
        reader.issue = lambda number: {
            "number": number, "id": 1, "state": "open", "pull_request": None,
            "repository_url": f"https://api.github.com/repos/{repository}",
            "sub_issues_summary": {"total": 0}, "labels": [{"name": "kind:single"}, {"name": "phase:verification"}],
        }
        reader.issue_comments = lambda _number: rows
        reader.issue_comment = lambda _issue, _comment: rows[0]
        for name in ("pull_conversation_comments", "pull_reviews", "pull_diff_comments", "pull_review_threads"):
            setattr(reader, name, lambda _number: [])
        subject = UserReviewSubject(
            replace(VERIFICATION_SUBJECT, repository=repository, issue_number=57), READINESS.sha256,
        ).validate()

        def read():
            return _review_payload_from_github(reader, subject, observed_at="2026-12-26T00:00:00Z")

        with patch("p_ases.phase_evidence._check_activation") as activation:
            self.assertEqual([event.event_id for event in read().events], ["70"])
            activation.assert_called_once_with(reader, 57)
            rows[:] = [carrier(owner_id=3744776)]
            with self.assertRaises(OwnerAuthorizationError):
                read()
            rows[:] = [carrier()]
            activation.side_effect = PhaseEvidenceError("no gate")
            with self.assertRaisesRegex(PhaseEvidenceError, "no gate"):
                read()

    def test_consumer_merge_readback_verifies_its_own_closed_issue(self):
        repository, body, title = "owner/consumer", "Closes #57", "Consumer change"
        full = {"full_name": repository}
        issue = {"number": 57, "state": "closed",
                 "repository_url": f"https://api.github.com/repos/{repository}"}
        github = SimpleNamespace(repo=repository, issue=lambda _number: issue, pull_request=lambda _number: {
            "number": 9, "merged": True, "state": "closed", "title": title, "body": body,
            "merge_commit_sha": "c" * 40, "head": {"sha": HEAD, "repo": full},
            "base": {"ref": "main", "repo": full}, "merged_by": {"id": 440, "type": "User"},
        })
        plan = {
            "repository": repository, "owner_id": 440, "pr_number": 9, "pr_head_sha40": HEAD,
            "target_issue_number": 57, "details": {
                "pr_base_ref": "main", "pr_body_sha256": hashlib.sha256(body.encode()).hexdigest(),
                "pr_title_sha256": hashlib.sha256(title.encode()).hexdigest(),
            },
        }
        self.assertEqual(_merge_readback(github, plan)["issue_state"], "closed")
        for change in ({"state": "open"},
                       {"repository_url": "https://api.github.com/repos/puchinya/ai-agent-workflow"}):
            with patch.dict(issue, change), \
                    self.assertRaisesRegex(OwnerAuthorizationError, "did not close the exact target Issue"):
                _merge_readback(github, plan)

    def owner_details(self, issue_number=128, *, named=True):
        """Return the details of the User Review plan, the profile bytes, and the read of the merge data."""
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".agent").mkdir()
            profile_bytes = (ROOT / ".agent" / "project.json").read_bytes()
            crlf_profile_bytes = profile_bytes.replace(b"\r\n", b"\n").replace(
                b"\n", b"\r\n",
            )
            (root / ".agent" / "project.json").write_bytes(crlf_profile_bytes)
            verification_subject = SimpleNamespace(
                repository="puchinya/ai-agent-workflow", issue_number=issue_number, pr_number=129,
                pr_head_sha40=HEAD, adc_sha256="a" * 64,
            )
            subject = SimpleNamespace(
                verification_subject=verification_subject, readiness_sha256="b" * 64,
            )
            session = SimpleNamespace(subject=subject, sha256="c" * 64, started_at="2026-01-01T00:00:00Z")
            readiness = SimpleNamespace(status="PASS", subject=verification_subject, sha256="b" * 64)
            snapshot = SimpleNamespace(subject=subject, unresolved_thread_ids=(), events=())
            current = SimpleNamespace(events=(), unresolved_thread_ids=())
            args = SimpleNamespace(session=Path("session.json"), readiness=Path("readiness.json"),
                                   feedback_snapshot=Path("feedback.json"))
            with patch("p_ases.cli.read_review_session", return_value=session), \
                    patch("p_ases.cli.read_readiness", return_value=readiness), \
                    patch("p_ases.cli.read_feedback_snapshot", return_value=snapshot), \
                    patch("p_ases.cli._require_current_user_review_authority"), \
                    patch("p_ases.cli._solo_owner_identity", return_value=(3744776, 3744776, 9881)), \
                    patch("p_ases.cli._review_payload_from_github", return_value=current), \
                    patch("p_ases.cli.merge_feedback_history", return_value=current), \
                    patch("p_ases.user_review.validate_review_approval_feedback"), \
                    patch("p_ases.cli._names_the_merge", return_value=named), \
                    patch("p_ases.cli.ordinary_merge_details", return_value={"pr_base_sha40": "d" * 40}) as merge, \
                    patch("p_ases.cli._read_user_review_relay_approval", return_value=None):
                result = _user_review_owner_context(
                    args, "puchinya/ai-agent-workflow", root,
                    ReadOnlyGitHub("puchinya/ai-agent-workflow"), issue_number=issue_number,
                )
            return result["details"], profile_bytes, merge

    def test_user_review_owner_context_produces_canonical_profile_digest(self):
        details, profile_bytes, merge = self.owner_details()
        self.assertEqual(details["project_profile_sha256"], canonical_project_profile_sha256(profile_bytes))
        self.assertEqual(details["merge_scope_sha256"],
                         merge_scope_sha256({"pr_base_sha40": "d" * 40, "final_delivery_sha256": "e" * 64}))
        self.assertEqual({"issue_number": 128, "pr_number": 129, "pr_head_sha40": HEAD}, merge.call_args.kwargs)

    def test_a_review_without_a_summary_or_of_a_special_issue_permits_no_merge(self):
        for values in ({"named": False}, {"issue_number": 57}, {"issue_number": 63}):
            with self.subTest(values):
                details, _profile_bytes, merge = self.owner_details(**values)
                self.assertNotIn("merge_scope_sha256", details)
                merge.assert_not_called()

    def test_user_review_parser_leaves_kind_unset_unless_explicitly_requested(self):
        for verb in ("start", "sync", "status"):
            with self.subTest(verb=verb):
                args = _parser().parse_args([
                    "user-review", verb, "31", "37", HEAD, "plan.json", "readiness.json",
                ])
                self.assertIsNone(args.kind)
                explicit = _parser().parse_args([
                    "user-review", verb, "31", "37", HEAD, "plan.json", "readiness.json",
                    "--kind", "single",
                ])
                self.assertEqual(explicit.kind, "single")

    def test_single_issue_omitted_kind_starts_and_syncs_from_issue_authority(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            github = self.FakeGitHub(phase="verification", kind_labels=["kind:single"])
            status, result, transition = self._run_review(root, github, "start")
            self.assertEqual((status, result["status"]), (2, "PENDING"))
            self.assertTrue(review_session_path(root, USER_SUBJECT).is_file())
            self.assertEqual(github.phase, "user-review")
            self.assertEqual(github.kind_labels, ["kind:single"])
            self.assertEqual(github.label_writes, [["kind:single", "phase:user-review"]])
            transition.assert_called_once()

            status, result, transition = self._run_review(root, github, "sync")
            self.assertEqual((status, result["status"]), (2, "PENDING"))
            self.assertEqual(github.phase, "user-review")
            self.assertEqual(len(github.label_writes), 1)
            transition.assert_called_once()

    def test_child_issue_omitted_kind_remains_compatible(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            github = self.FakeGitHub(phase="verification", kind_labels=["kind:child"])
            status, result, _transition = self._run_review(root, github, "start")
            self.assertEqual((status, result["status"]), (2, "PENDING"))
            self.assertEqual(github.kind_labels, ["kind:child"])
            self.assertEqual(github.label_writes, [["kind:child", "phase:user-review"]])

    def test_explicit_kind_mismatch_blocks_before_session_snapshot_result_or_label_write(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            github = self.FakeGitHub(phase="verification", kind_labels=["kind:single"])
            status, result, transition = self._run_review(
                root, github, "start", requested_kind="child",
            )
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "BLOCKED")
            self.assertIn("--kind differs", " ".join(result["reasons"]))
            self.assertEqual(list(root.rglob("*")), [])
            self.assertEqual(github.label_writes, [])
            transition.assert_not_called()

    def test_malformed_or_duplicate_kind_labels_block_before_any_write(self):
        cases = (
            ("malformed", ["kind:singel"]),
            ("duplicate", ["kind:single", "kind:child"]),
        )
        for name, kind_labels in cases:
            with self.subTest(case=name), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                github = self.FakeGitHub(phase="verification", kind_labels=kind_labels)
                status, result, transition = self._run_review(root, github, "start")
                self.assertEqual(status, 2)
                self.assertEqual(result["status"], "BLOCKED")
                self.assertFalse(review_session_path(root, USER_SUBJECT).exists())
                self.assertEqual(list(root.rglob("*")), [])
                self.assertEqual(github.label_writes, [])
                transition.assert_not_called()

    def test_start_sync_status_reaches_pending_and_preserves_session_across_interruption(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            github = self.FakeGitHub(phase="verification")
            saved_bytes = None
            for verb in ("start", "sync", "status"):
                status, result, transition = self._run_review(root, github, verb)
                self.assertEqual(result["status"], "PENDING")
                self.assertEqual(status, 2)
                session_path = review_session_path(root, USER_SUBJECT)
                self.assertTrue(session_path.is_file())
                if saved_bytes is None:
                    saved_bytes = session_path.read_bytes()
                self.assertEqual(session_path.read_bytes(), saved_bytes)
                self.assertEqual(transition.call_count, 0 if verb == "status" else 1)
            self.assertEqual(github.phase, "user-review")
            self.assertEqual(len(github.label_writes), 1)
            self.assertIsNone(result["selected_approval_event"])

    def test_only_a_started_review_shows_the_comment_notice_and_no_record_contains_it(self):
        fields = {"status", "subject", "subject_sha256", "result_sha256", "feedback_sha256", "next_phase",
                  "selected_approval_event", "selected_approval_evidence", "selected_change_request_evidence",
                  "unresolved_thread_ids", "reasons", "evidence_refs"}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            github = self.FakeGitHub(phase="verification")
            for verb, extra in (("start", {"comment_notice"}), ("sync", set()), ("status", set()),
                                ("start", {"comment_notice"})):
                _status, result, _transition = self._run_review(root, github, verb)
                self.assertEqual("PENDING", result["status"])
                self.assertEqual(fields | extra, set(result), verb)
                if extra:
                    self.assertIn("do not edit or delete an existing comment", result["comment_notice"])
            saved = [path for path in root.rglob("*.json") if path.is_file()]
            self.assertGreaterEqual(len(saved), 3)
            for path in saved:
                self.assertNotIn("comment_notice", path.read_text(encoding="utf-8"))
            record = json.loads(next(root.rglob("*.result.json")).read_text(encoding="utf-8"))
            self.assertEqual({"result", "result_sha256", "schema", "snapshot_sha256", "subject"}, set(record))
        with tempfile.TemporaryDirectory() as directory:
            _status, result, _transition = self._run_review(Path(directory), self.FakeGitHub(phase="ready"), "start")
            self.assertEqual("BLOCKED", result["status"])
            self.assertNotIn("comment_notice", result)

    def test_a_blocked_start_shows_the_notice_only_when_the_session_was_saved(self):
        seen = set()
        for read in range(1, 8):
            with self.subTest(read=read), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                github = self.FakeGitHub(phase="verification")
                github.add_attention_on_issue_read = read
                _status, result, _transition = self._run_review(root, github, "start")
                self.assertEqual("BLOCKED", result["status"])
                saved = any(root.rglob("session.json"))
                seen.add(saved)
                self.assertEqual(saved, "comment_notice" in result)
                if saved:
                    self.assertIn("do not edit or delete an existing comment", result["comment_notice"])
                    # The other verbs stop at the same place, with the session present, and keep their fields.
                    for verb in ("sync", "status"):
                        github.attention, github.issue_reads = None, 0
                        github.add_attention_on_issue_read = 3
                        _status, result, _transition = self._run_review(root, github, verb)
                        self.assertEqual("BLOCKED", result["status"])
                        self.assertIn("during User Review", result["reasons"][0])
                        self.assertNotIn("comment_notice", result)
        self.assertEqual({True, False}, seen)

    def test_a_repeated_start_shows_the_notice_wherever_it_stops(self):
        for read in range(1, 8):
            with self.subTest(read=read), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                github = self.FakeGitHub(phase="verification")
                _status, result, _transition = self._run_review(root, github, "start")
                self.assertEqual("PENDING", result["status"])
                github.phase = "verification"
                for verb, expected in (("start", True), ("sync", False), ("status", False)):
                    github.attention, github.issue_reads = None, 0
                    github.add_attention_on_issue_read = read
                    _status, result, _transition = self._run_review(root, github, verb)
                    if verb == "start":
                        self.assertEqual("BLOCKED", result["status"])
                        # The read that shows the label is the last one: the notice needs no request.
                        self.assertEqual(read, github.issue_reads)
                    self.assertEqual(expected, "comment_notice" in result, verb)

    def test_a_start_without_a_saved_session_shows_no_notice(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("p_ases.user_review.os.link", side_effect=OSError("disk full")):
                _status, result, _transition = self._run_review(root, self.FakeGitHub(phase="verification"), "start")
            self.assertEqual(["could not atomically store User Review session"], result["reasons"])
            # The write made the folder of the session, but no session.
            self.assertTrue(review_session_path(root, USER_SUBJECT).parent.is_dir())
            self.assertNotIn("comment_notice", result)
            self.assertFalse(any(root.rglob("session.json")))
            github = self.FakeGitHub(phase="verification")
            self._run_review(root, github, "start")
            self.assertTrue(any(root.rglob("session.json")))
            _status, result, _transition = self._run_review(root, github, "start", requested_head="9" * 40)
            self.assertEqual("BLOCKED", result["status"])
            self.assertNotIn("comment_notice", result)
            with patch("p_ases.cli.read_readiness", return_value=READINESS):
                same = {"issue": 31, "pr": 37, "head": HEAD}
                self.assertTrue(_user_review_session_saved(
                    SimpleNamespace(root=root, readiness=root / "readiness.json", **same), "octo/repo"))
                upper = dataclasses.replace(READINESS, subject=dataclasses.replace(
                    VERIFICATION_SUBJECT, repository="Octo/Repo"))
                write_review_session(review_session_path(root, UserReviewSubject(upper.subject, upper.sha256)),
                                     UserReviewSession(UserReviewSubject(upper.subject, upper.sha256),
                                                       "2026-08-01T00:00:00Z"))
                with patch("p_ases.cli.read_readiness", return_value=upper):
                    self.assertTrue(_user_review_session_saved(
                        SimpleNamespace(root=root, readiness=root / "readiness.json", **same), "octo/repo"))
                # The saved session belongs to another HEAD, pull request, Issue, or repository.
                for other, repository in (({"head": "9" * 40}, "octo/repo"), ({"pr": 38}, "octo/repo"),
                                          ({"issue": 32}, "octo/repo"), ({}, "octo/other")):
                    with self.subTest(other=other, repository=repository):
                        args = SimpleNamespace(root=root, readiness=root / "readiness.json", **(same | other))
                        self.assertFalse(_user_review_session_saved(args, repository))
            with patch("p_ases.cli._user_review_evaluation", side_effect=CLIError("stopped")):
                _status, result, _transition = self._run_review(root, github, "start")
                self.assertIn("comment_notice", result)
                args = SimpleNamespace(root=root, readiness=root / "missing.json", issue=31, pr=37, head=HEAD)
                self.assertFalse(_user_review_session_saved(args, "octo/repo"))

    def test_damaged_review_records_block_a_repeated_start_with_the_notice(self):
        deep = b"[" * 200000
        for damaged in (deep, b"", b"[]", b"null", b"event", b"events"):
            for name in ("session", "snapshot"):
                with self.subTest(name=name, damaged=damaged[:10]), tempfile.TemporaryDirectory() as directory:
                    root = Path(directory)
                    github = self.FakeGitHub(phase="verification")
                    _status, result, _transition = self._run_review(root, github, "start")
                    self.assertEqual("PENDING", result["status"])
                    session, snapshot = map(Path, result["evidence_refs"][:2])
                    path = session if name == "session" else snapshot
                    raw = damaged
                    if damaged in {b"event", b"events"}:
                        raw = json.dumps({**json.loads(path.read_bytes()),
                                          "events": [{}] if damaged == b"event" else None}).encode()
                    path.write_bytes(raw)
                    with patch("p_ases.cli._review_payload_from_github", side_effect=CLIError("stopped")):
                        status, result, _transition = self._run_review(root, github, "start")
                    self.assertEqual((2, "BLOCKED"), (status, result["status"]))
                    self.assertIn("comment_notice", result)

    def test_a_damaged_result_record_is_reported_as_one(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _status, result, _transition = self._run_review(root, self.FakeGitHub(phase="verification"), "start")
            self.assertEqual("PENDING", result["status"])
            path = next(root.rglob("*.result.json"))
            raw = path.read_bytes()
            self.assertEqual(3, len(_read_review_record(path)))
            for value in ([], {}, None, 1, "x"):
                record = json.loads(raw)
                variants = [{**record, name: value} for name in record]
                variants += [{**record, "result": {**record["result"], name: value}} for name in record["result"]]
                for variant in variants:
                    if variant == record:
                        continue
                    path.write_text(json.dumps(variant), encoding="utf-8")
                    with self.assertRaises(UserReviewError):
                        _read_review_record(path)
            path.write_bytes(raw.replace(b'{"', b'{"a":' + b"[" * 200000 + b',"', 1))
            with self.assertRaisesRegex(CLIError, "User Review result is not readable"):
                _read_review_record(path)

    def test_a_damaged_plan_blocks_a_repeated_start_with_the_notice(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            github = self.FakeGitHub(phase="verification")
            _status, result, _transition = self._run_review(root, github, "start")
            self.assertEqual("PENDING", result["status"])
            plan = create_plan(
                repository="octo/repo", issue_number=31, adc_comment_id=1, adc_sha256="a" * 64,
                source_digests=(("specification", "spec.md", "c" * 64), ("test_specification", "test.md", "d" * 64),
                                ("oracle", "docs/specs/core.md", "e" * 64)),
                entries=(PlanEntry(
                    "REQ-01", "ORACLE-core", "TEST-core", "linux", "python", ("/usr/bin/python",), risk="high",
                    acceptance="the result", evidence_required=("result",)),), required_req_ids=("REQ-01",))
            value = json.loads(plan.to_bytes())
            value["entries"][0]["manual_procedure"] = None
            wrong_type = json.dumps(value).encode("utf-8")
            for damaged in (None, b"", b"[]", b"[" * 200000, b"9" * 5000, wrong_type):
                if damaged is not None:
                    (root / "plan.json").write_bytes(damaged)
                for verb in ("start", "sync"):
                    with self.subTest(verb=verb, damaged=damaged and damaged[:10]):
                        status, result, _transition = self._run_review(root, github, verb, real_plan=True)
                        self.assertEqual((2, "BLOCKED"), (status, result["status"]))
                        self.assertIn("frozen Verification Plan", result["reasons"][0])
                        self.assertEqual(verb == "start", "comment_notice" in result)

    def test_the_command_shows_the_notice_for_every_error_that_stops_a_start(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            _status, result, _transition = self._run_review(root, self.FakeGitHub(phase="verification"), "start")
            self.assertEqual("PENDING", result["status"])
            readiness = root / "readiness.json"
            readiness.write_bytes(READINESS.to_bytes())
            reasons = []

            def run(verb, *options, head=HEAD):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    status = main(["user-review", verb, "31", "37", head, str(root / "plan.json"), str(readiness),
                                   "--root", str(root), *options])
                self.assertEqual(2, status)
                result = json.loads(output.getvalue())
                self.assertEqual("BLOCKED", result["status"])
                reasons.append(result["reasons"])
                return "comment_notice" in result

            for error in (WorkError, GitError, GitHubError, CLIError, OSError, ValueError, PhaseRestartError,
                          TypeError, KeyError, AttributeError, RecursionError, AssertionError):
                with self.subTest(error=error.__name__), \
                        patch("p_ases.cli._user_review_evaluation", side_effect=error("stopped")):
                    self.assertTrue(run("start", "--repo", "octo/repo"))
                    self.assertTrue(run("start", "--repo", "Octo/Repo"))
                    self.assertFalse(run("start", "--repo", "octo/repo", head="9" * 40))
                    self.assertFalse(run("start", "--repo", "octo/other"))
                    self.assertFalse(run("sync", "--repo", "octo/repo"))
                    self.assertFalse(run("status", "--repo", "octo/repo"))
            for error, text in ((KeyError("row"), "unexpected KeyError: 'row'"), (WorkError("stopped"), "stopped"),
                                (RecursionError("deep"), "unexpected RecursionError: deep")):
                for function, options in (("_user_review_evaluation", ()),
                                          ("_user_review_rework_run", ("--rework-plan", str(root / "plan.json")))):
                    with patch(f"p_ases.cli.{function}", side_effect=error):
                        self.assertFalse(run("sync", "--repo", "octo/repo", *options))
                    self.assertEqual([text], reasons[-1])
            with patch("p_ases.cli.discover_repository", side_effect=GitError("no origin")):
                self.assertTrue(run("start"))
                self.assertFalse(run("start", head="9" * 40))
                self.assertFalse(run("sync"))
            self.assertFalse(run("start", "--repo", "bad"))
            wrong_type = READINESS.to_bytes().replace(b'"' + b"e" * 64 + b'"', b"1")
            self.assertNotEqual(READINESS.to_bytes(), wrong_type)
            for damaged in (b"{}", b"[" * 200000, wrong_type):
                readiness.write_bytes(damaged)
                with self.subTest(damaged=damaged[:20]), \
                        patch("p_ases.cli.discover_repository", side_effect=GitError("no origin")):
                    self.assertFalse(run("start"))

    def test_the_notice_adds_no_github_request(self):
        requests = []

        class CountingGitHub(self.FakeGitHub):
            def __getattribute__(self, name):
                value = super().__getattribute__(name)
                if not callable(value) or name.startswith("_"):
                    return value

                def call(*args, **kwargs):
                    requests.append(name)
                    return value(*args, **kwargs)
                return call

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            github = CountingGitHub(phase="verification")
            counts = []
            for verb in ("start", "sync", "status", "start"):
                requests.clear()
                self._run_review(root, github, verb)
                counts.append(len(requests))
        # The numbers of the runtime before the notice was added.
        self.assertEqual([13, 10, 7, 10], counts)

    def test_phase_user_review_resumes_only_existing_exact_session(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            session_path = review_session_path(root, USER_SUBJECT)
            write_review_session(session_path, UserReviewSession(USER_SUBJECT, "2026-10-12T00:00:00Z"))
            original = session_path.read_bytes()
            status, result, transition = self._run_review(root, self.FakeGitHub(phase="user-review"), "start")
            self.assertEqual(result["status"], "PENDING")
            self.assertEqual(status, 2)
            self.assertEqual(session_path.read_bytes(), original)
            transition.assert_called_once()

    def test_phase_user_review_without_session_blocks_before_snapshot_or_session_write(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            status, result, transition = self._run_review(root, self.FakeGitHub(phase="user-review"), "start")
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "BLOCKED")
            self.assertFalse(review_session_path(root, USER_SUBJECT).exists())
            self.assertFalse(feedback_snapshot_path(root, FeedbackSnapshot(
                USER_SUBJECT, (), (), "2026-10-12T00:00:00Z").validate()).parent.exists())
            transition.assert_not_called()

    def test_user_review_rejects_phases_before_session_or_snapshot_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            status, result, transition = self._run_review(root, self.FakeGitHub(phase="ready"), "start")
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "BLOCKED")
            self.assertFalse(review_session_path(root, USER_SUBJECT).exists())
            transition.assert_not_called()

    def test_sync_without_session_does_not_create_session_or_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            status, result, transition = self._run_review(root, self.FakeGitHub(phase="verification"), "sync")
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "BLOCKED")
            self.assertFalse(review_session_path(root, USER_SUBJECT).exists())
            self.assertFalse(feedback_snapshot_path(root, FeedbackSnapshot(
                USER_SUBJECT, (), (), "2026-10-12T00:00:00Z").validate()).parent.exists())
            transition.assert_not_called()

    def test_sync_recovers_phase_transition_from_verification_with_same_session(self):
        class MutableIssue:
            phase = "verification"
            writes = 0

            def issue(self, _number):
                return {"number": 31, "state": "open", "pull_request": None,
                        "repository_url": "https://api.github.com/repos/octo/repo", "sub_issues_summary": {"total": 0},
                        "parent_issue_url": "https://api.github.com/repos/octo/repo/issues/1",
                        "labels": [{"name": "kind:child"}, {"name": f"phase:{self.phase}"}]}

            def replace_issue_labels(self, _number, labels):
                self.writes += 1
                self.phase = next(label.removeprefix("phase:") for label in labels
                                  if label.startswith("phase:"))

        github = MutableIssue()
        pending = UserReviewResult("PENDING", USER_SUBJECT, "f" * 64, ("awaiting review",),
                                   "user-review").validate()
        _review_phase_transition(github, 31, IssueKind.CHILD, pending, "sync")
        self.assertEqual(github.phase, "user-review")
        self.assertEqual(github.writes, 1)

    def test_exact_v5_changes_requested_result_transitions_user_review_once(self):
        evidence = {
            "evidence_type": "PASES_USER_REVIEW_DECISION_V5",
            "evidence_channel": "operator_reported_cli_v1",
            "comment_id": 901, "body_sha256": "f" * 64,
            "owner_id": 42, "created_at": "2026-11-29T00:00:00Z",
            "review_session_sha256": "a" * 64, "predecessor_comment_id": None,
            "feedback_sha256": "b" * 64, "plan_sha256": "c" * 64,
            "approval_scope_sha256": "d" * 64,
            "session_adc_comment_id": 123, "session_adc_sha256": "e" * 64,
            "session_pr_head_sha40": "a" * 40,
            "current_adc_comment_id": 124, "current_adc_sha256": "9" * 64,
            "source_head_sha40": "b" * 40,
            "remediation_targets": ["issue-comment:7250413476"],
            "remediation_scope_sha256": "8" * 64, "bootstrap": True,
        }
        result = UserReviewResult(
            "CHANGES_REQUESTED", USER_SUBJECT, "b" * 64,
            ("approved V5 request requires in-scope changes",), "execution",
            selected_change_request_evidence=evidence,
        ).validate()
        github = self.FakeGitHub(phase="user-review", kind_labels=["kind:child"])

        _review_phase_transition(github, 31, IssueKind.CHILD, result, "sync")

        self.assertEqual(github.phase, "execution")
        self.assertEqual(github.kind_labels, ["kind:child"])
        self.assertEqual(github.label_writes, [["kind:child", "phase:execution"]])

    def test_recovery_sync_requires_exact_recovery_record_before_phase_transition(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            verification_subject = VerificationSubject(
                "octo/repo", 81, 82, 456, "b" * 64, "c" * 64, HEAD,
            ).validate()
            readiness = ReadinessResult(
                "PASS", verification_subject, (), ("d" * 64,), "e" * 64,
            ).validate()
            review_subject = UserReviewSubject(verification_subject, readiness.sha256).validate()
            session = UserReviewSession(review_subject, "2026-11-29T00:00:00Z").validate()
            verification_plan = SimpleNamespace(
                repository="octo/repo", issue_number=81, adc_comment_id=456,
                adc_sha256="b" * 64, sha256="c" * 64,
            )
            original_plan = {"plan_sha256": "f" * 64,
                             "details": {"feedback_sha256": "1" * 64}}
            recovery_plan = {
                "operation": "USER_REVIEW_REWORK_RECOVERY", "issue_number": 81,
                "pr_number": 82, "pr_head_sha40": HEAD, "plan_sha256": "2" * 64,
                "details": {},
            }
            snapshot = SimpleNamespace(
                sha256="3" * 64, events=(), unresolved_thread_ids=(),
            )
            result = UserReviewResult(
                "CHANGES_REQUESTED", review_subject, original_plan["details"]["feedback_sha256"],
                ("exact original V5 recovery",), "execution",
                selected_change_request_evidence={
                    "evidence_type": "PASES_USER_REVIEW_DECISION_V5",
                    "evidence_channel": "operator_reported_cli_v1",
                    "comment_id": 901, "body_sha256": "7" * 64,
                    "owner_id": 42, "created_at": "2026-11-29T00:01:00Z",
                    "review_session_sha256": session.sha256,
                    "predecessor_comment_id": None,
                    "feedback_sha256": original_plan["details"]["feedback_sha256"],
                    "plan_sha256": original_plan["plan_sha256"],
                    "approval_scope_sha256": "8" * 64,
                    "session_adc_comment_id": verification_subject.adc_comment_id,
                    "session_adc_sha256": verification_subject.adc_sha256,
                    "session_pr_head_sha40": HEAD,
                    "current_adc_comment_id": verification_subject.adc_comment_id,
                    "current_adc_sha256": verification_subject.adc_sha256,
                    "source_head_sha40": HEAD,
                    "remediation_targets": ["pr-review:1:item"],
                    "remediation_scope_sha256": "9" * 64, "bootstrap": False,
                },
            ).validate()
            context = {
                "original_plan": original_plan,
                "original_v5": SimpleNamespace(comment_id=901),
                "session": session, "readiness": readiness,
                "snapshot": snapshot, "details": {}, "subject_sha256": "5" * 64,
                "separately_bound_feedback_events": (),
                "pr_number": 82, "pr_head_sha40": HEAD, "source_head_sha40": "6" * 40,
                "owner_id": 42, "pr_author_user_id": 42, "verifier_id": 43,
                "issue_kind": IssueKind.SINGLE, "issue_phase": Phase.USER_REVIEW,
            }
            args = SimpleNamespace(
                verb="sync", issue=81, pr=82, head=HEAD,
                plan=root / "verification-plan.json", readiness=root / "readiness.json",
                session=root / "session.json", feedback_snapshot=root / "feedback.json",
                recovery_plan=root / "recovery-plan.json", original_rework_plan=root / "old-plan.json",
                rework_plan=None, new_scope=False,
            )
            args.plan.write_bytes(b"verification")
            args.readiness.write_bytes(b"readiness")
            broker = self.FakeGitHub(phase="user-review", kind_labels=["kind:single"])
            broker.issue_number = 81
            recovery_record = SimpleNamespace(comment_id=902)
            output = io.StringIO()
            with patch("p_ases.cli.read_authorization_plan", side_effect=[recovery_plan]), \
                    patch("p_ases.cli.read_plan", return_value=verification_plan), \
                    patch("p_ases.cli.read_review_session", return_value=session), \
                    patch("p_ases.cli.read_readiness", return_value=readiness), \
                    patch("p_ases.cli._user_review_rework_recovery_context", return_value=context), \
                    patch("p_ases.cli._read_user_review_rework_recovery_decision",
                          return_value=recovery_record) as read_recovery, \
                    patch("p_ases.cli._read_only_github", return_value=broker), \
                    patch("p_ases.cli._evaluate_typed_rework_review", return_value=result), \
                    patch("p_ases.cli.feedback_snapshot_path", return_value=root / "snapshot.json"), \
                    patch("p_ases.cli._review_record_path", return_value=root / "result.json"), \
                    patch("p_ases.cli.write_feedback_snapshot"), \
                    patch("p_ases.cli.read_feedback_snapshot", return_value=snapshot), \
                    patch("p_ases.cli._write_immutable"), \
                    patch("p_ases.cli._read_review_record",
                          return_value=(review_subject, result, snapshot.sha256)), \
                    patch("p_ases.cli._review_phase_transition",
                          side_effect=lambda _gh, _issue, _kind, _result, _op:
                          setattr(broker, "phase", "execution")) as transition, \
                    contextlib.redirect_stdout(output):
                status = _user_review_rework_recovery_run(args, "octo/repo", root, broker)

            self.assertEqual(status, 0, output.getvalue())
            self.assertEqual(json.loads(output.getvalue())["operation"], "USER_REVIEW_REWORK_RECOVERY")
            self.assertEqual(broker.phase, "execution")
            transition.assert_called_once()
            self.assertGreaterEqual(read_recovery.call_count, 2)

    def test_readiness_phase_guard_requires_verification_or_exact_user_review_session(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertIsNone(_readiness_phase_blocker(
                IssueKind.CHILD, Phase.VERIFICATION, frozenset(), VERIFICATION_SUBJECT, READINESS, root))
            self.assertIn("phase is ready", _readiness_phase_blocker(
                IssueKind.CHILD, Phase.READY, frozenset(), VERIFICATION_SUBJECT, READINESS, root))
            reason = _readiness_phase_blocker(
                IssueKind.CHILD, Phase.USER_REVIEW, frozenset(), VERIFICATION_SUBJECT, READINESS, root)
            self.assertIn("immutable session", reason)
            review_subject = UserReviewSubject(VERIFICATION_SUBJECT, READINESS.sha256).validate()
            write_review_session(review_session_path(root, review_subject),
                                 UserReviewSession(review_subject, "2026-10-12T00:00:00Z"))
            self.assertIsNone(_readiness_phase_blocker(
                IssueKind.CHILD, Phase.USER_REVIEW, frozenset(), VERIFICATION_SUBJECT, READINESS, root))

    def test_attention_blocks_readiness_and_user_review_before_any_session_or_label_write(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for attention in (Attention.BLOCKED, Attention.WAITING_USER, Attention.WAITING_DEPENDENCY):
                with self.subTest(attention=attention.value):
                    github = self.FakeGitHub(phase="verification", attention=attention.value)
                    reason = _readiness_phase_blocker(
                        IssueKind.CHILD, Phase.VERIFICATION, frozenset({attention}),
                        VERIFICATION_SUBJECT, READINESS, root,
                    )
                    self.assertIn("attention:*", reason)
                    status, result, transition = self._run_review(root, github, "start")
                    self.assertEqual(status, 2)
                    self.assertEqual(result["status"], "BLOCKED")
                    self.assertIn("attention:*", " ".join(result["reasons"]))
                    self.assertFalse(review_session_path(root, USER_SUBJECT).exists())
                    snapshot_dir = feedback_snapshot_path(
                        root, FeedbackSnapshot(USER_SUBJECT, (), (), "2026-10-12T00:00:00Z").validate(),
                    ).parent
                    self.assertFalse(snapshot_dir.exists())
                    self.assertEqual(github.label_writes, [])
                    transition.assert_not_called()

    def test_attention_added_during_review_blocks_snapshot_result_and_phase_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            github = self.FakeGitHub(phase="verification")
            # _approved_issue_adc, pre-session check, and post-evaluation check run first.
            # The final pre-persistence read then observes a newly added attention label.
            github.add_attention_on_issue_read = 4
            status, result, transition = self._run_review(root, github, "start")
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "BLOCKED")
            self.assertIn("attention", " ".join(result["reasons"]))
            session_path = review_session_path(root, USER_SUBJECT)
            self.assertTrue(session_path.is_file())
            self.assertEqual(sorted(path.name for path in session_path.parent.iterdir()), ["session.json"])
            self.assertEqual(github.phase, "verification")
            self.assertEqual(github.attention, "blocked")
            self.assertEqual(github.label_writes, [])
            transition.assert_not_called()

    def test_lost_phase_put_response_is_recovered_by_exact_readback_and_retry_does_not_put_again(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            github = self.FakeGitHub(phase="verification")
            github.lose_next_label_response = True
            status, result, _transition = self._run_review(root, github, "start")
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "PENDING")
            self.assertEqual(github.phase, "user-review")
            self.assertEqual(len(github.label_writes), 1)
            session_path = review_session_path(root, USER_SUBJECT)
            self.assertTrue(session_path.is_file())
            started_at = json.loads(session_path.read_text(encoding="utf-8"))["started_at"]

            status, result, _transition = self._run_review(root, github, "sync")
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "PENDING")
            self.assertEqual(len(github.label_writes), 1)
            self.assertEqual(json.loads(session_path.read_text(encoding="utf-8"))["started_at"], started_at)

    def test_stale_head_readiness_or_adc_does_not_reuse_existing_review_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            session_path = review_session_path(root, USER_SUBJECT)
            write_review_session(session_path, UserReviewSession(USER_SUBJECT, "2026-10-12T00:00:00Z"))
            original = session_path.read_bytes()

            github = self.FakeGitHub(phase="verification")
            status, result, _transition = self._run_review(root, github, "start", requested_head="f" * 40)
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "BLOCKED")
            self.assertEqual(session_path.read_bytes(), original)
            self.assertEqual(github.label_writes, [])

            changed_subject = VerificationSubject(
                "octo/repo", 31, 37, 123, "b" * 64, "c" * 64, "f" * 40,
            ).validate()
            stale_readiness = ReadinessResult(
                "PASS", changed_subject, (), ("d" * 64,), "e" * 64,
            ).validate()
            status, result, _transition = self._run_review(
                root, github, "start", readiness=stale_readiness,
            )
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "BLOCKED")
            self.assertEqual(session_path.read_bytes(), original)
            self.assertEqual(github.label_writes, [])

            changed_adc = SimpleNamespace(
                pointer=SimpleNamespace(state="approved", comment_id=6, sha256="1" * 64),
            )
            status, result, _transition = self._run_review(
                root, github, "start", final_adc=changed_adc,
            )
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "BLOCKED")
            self.assertEqual(session_path.read_bytes(), original)
            self.assertEqual(sorted(path.name for path in session_path.parent.iterdir()), ["session.json"])
            self.assertEqual(github.label_writes, [])

    def test_snapshot_hash_name_is_required_and_tampered_snapshot_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot = FeedbackSnapshot(USER_SUBJECT, (), (), "2026-10-12T00:00:00Z").validate()
            path = feedback_snapshot_path(root, snapshot)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(snapshot.to_bytes())
            self.assertEqual(_latest_review_snapshot(root, USER_SUBJECT), snapshot)
            path.write_bytes(snapshot.to_bytes().replace(b"2026-10-12T00:00:00Z", b"2026-10-12T00:00:01Z"))
            with self.assertRaisesRegex(UserReviewError, "digest or canonical bytes"):
                _latest_review_snapshot(root, USER_SUBJECT)

    def test_suspicious_json_filename_is_rejected_without_reading_as_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / ".p_ases" / "user-review" / "31" / USER_SUBJECT.sha256
            folder.mkdir(parents=True)
            (folder / "not-a-snapshot.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(UserReviewError, "unexpected file"):
                _latest_review_snapshot(root, USER_SUBJECT)


if __name__ == "__main__":
    unittest.main()
