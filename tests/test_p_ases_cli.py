from __future__ import annotations

import ast
import contextlib
import copy
import hashlib
import io
import itertools
import json
import re
import sys
import tempfile
import time
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.adc import publish_adc
from p_ases.approval_order import (
    ApprovalOrderError, record_answer, record_reply, register_plan, require_recorded_approval,
)
from p_ases.cli import (
    CLI_ADVANCE_TARGETS, CLIError, OwnerAuthorizationError, _activation_v2_proof,
    _audit_independent, _delivery_final, _exception_merge_gate, _owner_merge_gate, _parser, _read_json,
    _work_command, main,
    _apply_authorized_exception_issue_close, _read_user_review_relay_approval,
    _verify_adc_control_comment_readback,
    _advance_issue_with_adc_session, _audit_independent, _delivery_final, _delivery_readiness,
    _owner_merge_gate, _parser, _work_command, main,
    _read_user_review_relay_approval, _verify_adc_control_comment_readback,
    _user_review_rework_targets, _validate_owner_authorization_source,
    _owner_authorization_commit_command, _require_current_user_review_authority,
)
from p_ases.delivery import ReadinessResult
from p_ases.audits import AuditError, IndependentReviewV3, read_independent_review
from p_ases.evidence_store import VerificationSubject
from p_ases.execution import ExecutionBinding
from p_ases.checkpoint import PRBinding
from p_ases.github import GitHubError, ReadOnlyGitHub
from p_ases.git import GitError, push_bootstrap_commit_exact
from p_ases.owner_consent import OwnerDecisionError
from p_ases.owner_authorization import bind_adc_candidate_preflight, verify_adc_candidate_preflight
from p_ases.profile import ProfileError
from p_ases.phase_evidence import PhaseEvidenceError, VerifiedOrdinaryIssueContext
from p_ases.phases import IssueKind, Phase
from p_ases.user_review import (
    FeedbackEvent, FeedbackSnapshot, UserReviewResult, UserReviewSession, UserReviewSubject,
)
from p_ases.verification import VerificationResult
from test_adc_intake import FakeGitHub, adc_bytes


def verified_adc(comment_id: int = 77, digest: str = "a" * 64):
    return SimpleNamespace(
        pointer=SimpleNamespace(comment_id=comment_id, sha256=digest, byte_length=1, state="approved"),
        contract=SimpleNamespace(sha256=digest),
    )


def ordinary_context(github, adc=None):
    return VerifiedOrdinaryIssueContext(
        copy.deepcopy(github.record), adc or verified_adc(), IssueKind.CHILD,
        "pases/issue-1", "b" * 40, True,
    )


def child_review_context(root, subject, provenance=""):
    evidence = root / "review-unit-evidence.txt"
    evidence.write_text("child inspected the exact contract unit\n", encoding="utf-8")
    evidence_ref = f"review-unit-evidence.txt#sha256={hashlib.sha256(evidence.read_bytes()).hexdigest()}"
    return {
        "context_id": "fresh-child-context", "findings": [], "provenance": provenance,
        "review_units": [
            {"evidence_refs": [evidence_ref], "item_id": "REQ-F01-016", "status": "PASS"},
            {"evidence_refs": [evidence_ref], "item_id": "checklist:01", "status": "PASS"},
        ],
        "reviewed_head_sha40": subject.pr_head_sha40, "schema": "PASES_INDEPENDENT_REVIEW_CONTEXT_V2",
        "session_description": "Reviewed the exact contract units, checklist, diff, and tests",
        "subject": subject.as_dict(), "verdict": "PASS",
    }


def record_child_review(args, root):
    """Record the unchanged child output for the current pull request, without a published result."""
    args.output_sha256 = hashlib.sha256(Path(args.input).read_bytes()).hexdigest()
    github = Mock()
    github.pull_conversation_comments.return_value = []
    with patch("p_ases.cli._readback_current_pr"):
        return _audit_independent(args, "octo/repo", root, github)


def native_issue(kind, repository="octo/repo"):
    """Return the relation fields that GitHub sends for an Issue of this kind."""
    url = f"https://api.github.com/repos/{repository}"
    return {"number": 128, "repository_url": url, "sub_issues_summary": {"total": int(kind == "parent")},
            **({"parent_issue_url": f"{url}/issues/9"} if kind == "child" else {})}


class PasesCLITests(unittest.TestCase):
    def test_scope_block_prevents_phase_verification_and_readiness_pass(self):
        repository = "octo/repo"
        issue_row = {
            "number": 40, "state": "open", "pull_request": None,
            "sub_issues_summary": {"total": 0}, "labels": [{"name": "kind:single"}, {"name": "phase:execution"}],
        }
        context = SimpleNamespace(verified_adc=verified_adc(), commit_sha40="b" * 40)
        scope_report = {
            "status": "BLOCKED", "blockers": ["docs/spec.md is read-only"],
        }
        github = Mock()
        github.issue.return_value = issue_row
        advance_args = SimpleNamespace(
            issue=40, target="verification", kind="single", skip_phase=[], root=ROOT,
            phase_evidence_comment_id=None,
        )
        advance_output = io.StringIO()
        with patch("p_ases.cli._repo_root", return_value=ROOT), \
                patch("p_ases.cli.verify_ordinary_issue_context", return_value=context), \
                patch("p_ases.cli._read_execution_identity", return_value=object()), \
                patch("p_ases.cli.approved_path_scope", return_value=scope_report), \
                contextlib.redirect_stdout(advance_output):
            advance_status = _advance_issue_with_adc_session(advance_args, repository, github)
        advance_result = json.loads(advance_output.getvalue())
        self.assertEqual(advance_status, 2)
        self.assertEqual(advance_result["status"], "BLOCKED")
        self.assertIn("docs/spec.md", " ".join(advance_result["reasons"]))
        github.update_issue.assert_not_called()

        contract = SimpleNamespace(
            sha256="a" * 64, requirement_ids=(), section=lambda _name: "",
        )
        approved = SimpleNamespace(
            pointer=SimpleNamespace(comment_id=77, sha256="a" * 64, state="approved"),
            contract=contract,
        )
        subject = VerificationSubject(repository, 40, 64, 100, "1" * 64, "2" * 64, "b" * 40).validate()
        binding = ExecutionBinding(
            repository, 40, 77, "a" * 64, "main", "b" * 40,
            "issues/40", str(ROOT), "b" * 40,
        )
        pr_binding = PRBinding(
            repository, 40, 77, "a" * 64, "b" * 40, "issues/40", 64, "b" * 40,
        )
        result = SimpleNamespace(
            status="BLOCKED", subject=subject, sha256="e" * 64,
            ready_for_user_review=False, reasons=("scope blocked",),
        )
        readiness_args = SimpleNamespace(
            issue=40, plan=Path("plan.json"), pr=64, head="b" * 40,
            verification=Path("verification.json"), acceptance=Path("acceptance.json"),
            self_audit=Path("self-audit.json"), independent_review=Path("review.json"),
        )
        readiness_output: dict[str, object] = {}
        github = Mock()
        github.issue.return_value = {
            "number": 40, "state": "open", "pull_request": None,
            "sub_issues_summary": {"total": 0}, "labels": [{"name": "kind:single"}, {"name": "phase:verification"}],
        }
        with ExitStack() as stack:
            patches = (
                patch("p_ases.cli._approved_issue_adc", return_value=(github.issue.return_value, approved)),
                patch("p_ases.cli._issue_kind_phase", return_value=(
                    IssueKind.SINGLE, Phase.VERIFICATION, frozenset(),
                )),
                patch("p_ases.cli._load_plan", return_value=(object(), (), (), ())),
                patch("p_ases.cli._subject", return_value=subject),
                patch("p_ases.cli._readback_readiness_pr", return_value=None),
                patch("p_ases.cli._read_execution_identity", return_value=binding),
                patch("p_ases.cli.read_pr_binding", return_value=pr_binding),
                patch("p_ases.cli._identity_evidence_paths", return_value=()),
                patch("p_ases.cli.approved_path_scope", return_value=scope_report),
                patch("p_ases.cli.read_verification_result", side_effect=FileNotFoundError("missing")),
                patch("p_ases.cli.read_acceptance_result", side_effect=FileNotFoundError("missing")),
                patch("p_ases.cli.read_self_audit", side_effect=FileNotFoundError("missing")),
                patch("p_ases.cli.read_independent_review", side_effect=FileNotFoundError("missing")),
                patch("p_ases.cli._unaccepted_dependencies", return_value=()),
                patch("p_ases.cli.load_profile", side_effect=ProfileError("missing")),
                patch("p_ases.cli.refresh_adc_forward_generation_session"),
                patch("p_ases.cli.verify_adc", return_value=approved),
                patch("p_ases.cli.current_branch", return_value="issues/40"),
                patch("p_ases.cli.head_sha40", return_value="b" * 40),
                patch("p_ases.cli.worktree_clean", return_value=True),
                patch("p_ases.cli.execution_identity_digest", return_value="f" * 64),
                patch("p_ases.cli.evaluate_readiness", return_value=result),
                patch("p_ases.cli._readiness_phase_blocker", return_value=None),
                patch("p_ases.cli.readiness_path", return_value=ROOT / "readiness.json"),
                patch("p_ases.cli.write_readiness"),
                patch("p_ases.cli._json", side_effect=lambda value: readiness_output.update(value)),
            )
            scope_audit = None
            readiness_eval = None
            for item in patches:
                active = stack.enter_context(item)
                if item.attribute == "approved_path_scope":
                    scope_audit = active
                elif item.attribute == "evaluate_readiness":
                    readiness_eval = active
            _delivery_readiness(readiness_args, repository, ROOT, github)
        self.assertTrue(any("approved ADC scope audit failed" in reason
                            for reason in readiness_eval.call_args.kwargs["blocker_reasons"]))
        self.assertEqual(readiness_output["status"], "BLOCKED")
        scope_audit.assert_called_once()

    def test_adc_scope_preflight_and_phase_reissue_cli_routes(self):
        candidate_report = {
            "schema": "PASES_ADC_SCOPE_PREFLIGHT_V1", "status": "BLOCKED",
            "repository": "puchinya/ai-agent-workflow", "issue": 86,
            "candidate_sha256": "a" * 64, "source_head_sha40": "b" * 40,
            "requirements": [], "path_classes": [], "edit_paths": [],
            "read_only_paths": [], "blockers": ["missing path"], "writes_performed": 0,
        }
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary) / "candidate.md"
            candidate.write_bytes(b"exact candidate bytes")
            output: dict[str, object] = {}
            with patch("p_ases.cli._repo_root", return_value=ROOT), \
                    patch("p_ases.cli.candidate_preflight", return_value=candidate_report) as preflight, \
                    patch("p_ases.cli.GitHub") as github_factory, \
                    patch("p_ases.cli._json", side_effect=lambda value: output.update(value)):
                status = main([
                    "adc", "preflight", "86", "--candidate", str(candidate),
                    "--repo", "puchinya/ai-agent-workflow", "--root", str(ROOT),
                ])
            self.assertEqual(status, 2)
            self.assertEqual(output["candidate_sha256"], "a" * 64)
            self.assertEqual(output["writes_performed"], 0)
            preflight.assert_called_once_with(ROOT, b"exact candidate bytes", "puchinya/ai-agent-workflow", 86)
            github_factory.assert_not_called()

            current_report = {
                "schema": "PASES_ADC_SCOPE_AUDIT_V1", "status": "BLOCKED",
                "repository": "puchinya/ai-agent-workflow", "issue": 86,
                "candidate_sha256": "a" * 64, "source_head_sha40": "c" * 40,
                "initial_head_sha40": "b" * 40, "edit_paths": [], "read_only_paths": [],
                "changed_paths": [], "outside_paths": ["docs/spec.md"],
                "blockers": ["read-only path changed"], "writes_performed": 0,
            }
            output.clear()
            context = SimpleNamespace(verified_adc=verified_adc())
            github = Mock()
            with patch("p_ases.cli._repo_root", return_value=ROOT), \
                    patch("p_ases.cli.GitHub", return_value=github), \
                    patch("p_ases.cli.verify_ordinary_issue_context", return_value=context), \
                    patch("p_ases.cli._read_execution_identity", return_value=object()), \
                    patch("p_ases.cli.approved_path_scope", return_value=current_report), \
                    patch("p_ases.cli._json", side_effect=lambda value: output.update(value)):
                status = main([
                    "adc", "preflight", "86", "--current-worktree",
                    "--repo", "puchinya/ai-agent-workflow", "--root", str(ROOT),
                ])
            self.assertEqual(status, 2)
            self.assertEqual(output["outside_paths"], ["docs/spec.md"])
            github.issue_comment.assert_not_called()
            github.update_issue.assert_not_called()

            output.clear()
            with patch("p_ases.cli._repo_root", return_value=ROOT), \
                    patch("p_ases.cli.GitHub", return_value=github), \
                    patch("p_ases.cli.reissue_phase_receipts", return_value={
                        "status": "NOOP", "issue": 86, "phase": "design",
                        "adc_comment_id": 900, "adc_sha256": "d" * 64,
                        "verified_comment_ids": [901, 902], "appended_comment_ids": [],
                        "writes_performed": 0,
                    }) as reissue, \
                    patch("p_ases.cli._json", side_effect=lambda value: output.update(value)):
                status = main([
                    "issue", "phase-reissue", "86", "--repo", "puchinya/ai-agent-workflow",
                    "--root", str(ROOT),
                ])
            self.assertEqual(status, 0)
            self.assertEqual(output["status"], "NOOP")
            reissue.assert_called_once()

            plan_file = Path(temporary) / "scope-plan.json"
            plan_file.write_text("{}", encoding="utf-8")
            routes = (
                ("prepare", "PREPARED", "prepare_scope_record", ["--plan", str(plan_file)]),
                ("finalize", "FINALIZED", "finalize_scope_record", ["--plan-comment-id", "909"]),
                ("verify", "VERIFIED", "verify_scope_records", []),
            )
            for verb, expected, function, extra in routes:
                with self.subTest(verb=verb):
                    output.clear()
                    args = ["issue", "scope-record", verb, "86", *extra,
                            "--repo", "puchinya/ai-agent-workflow", "--root", str(ROOT)]
                    with patch("p_ases.cli._repo_root", return_value=ROOT), \
                            patch("p_ases.cli.GitHub", return_value=github), \
                            patch(f"p_ases.cli.{function}", return_value={
                                "status": expected, "issue": 86, "writes_performed": 0,
                            }) as route, \
                            patch("p_ases.cli._json", side_effect=lambda value: output.update(value)):
                        self.assertEqual(main(args), 0)
                    self.assertEqual(output["status"], expected)
                    route.assert_called_once()
            with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
                _parser().parse_args([
                    "issue", "scope-record", "finalize", "86", "--plan-comment-id", "909",
                    "--evidence-head", "a" * 40, "--repo", "puchinya/ai-agent-workflow",
                    "--root", str(ROOT),
                ])
            self.assertEqual(raised.exception.code, 2)
            github.issue_comment.assert_not_called()
            github.update_issue.assert_not_called()

    def test_adc_authorization_plan_binds_preflight_digest_and_source_head(self):
        report = {
            "schema": "PASES_ADC_SCOPE_PREFLIGHT_V1", "status": "PASS",
            "candidate_sha256": "a" * 64, "source_head_sha40": "b" * 40,
            "report_sha256": "c" * 64,
        }
        details = bind_adc_candidate_preflight({"publish_state": "approved"}, report)
        plan = {
            "details": details, "subject_sha256": report["candidate_sha256"],
            "source_head_sha40": report["source_head_sha40"],
        }
        verify_adc_candidate_preflight(plan, report)
        with self.assertRaisesRegex(OwnerAuthorizationError, "changed after plan creation"):
            verify_adc_candidate_preflight(plan, report | {"report_sha256": "d" * 64})

    def test_generic_owner_recovery_cli_routes_and_keeps_quality_not_run(self):
        plan = _parser().parse_args([
            "recovery", "plan", "71", "75", "requirements",
            "--allowed-path", "runtime/p_ases/owner_recovery.py",
            "--blocker", "exact current-head prerequisite is missing",
            "--expires-at", "2026-12-05T00:00:00Z", "--output", "recovery-plan.json",
            "--repo", "puchinya/ai-agent-workflow", "--root", str(ROOT),
        ])
        self.assertEqual((plan.namespace, plan.verb), ("recovery", "plan"))
        self.assertEqual((plan.issue, plan.pr, plan.target_phase), (71, 75, "requirements"))
        self.assertEqual(plan.allowed_path, ["runtime/p_ases/owner_recovery.py"])

        applied = _parser().parse_args([
            "recovery", "apply", "--plan", "recovery-plan.json",
            "--approval-comment-id", "900", "--repo", "puchinya/ai-agent-workflow",
            "--root", str(ROOT),
        ])
        self.assertEqual((applied.namespace, applied.verb), ("recovery", "apply"))
        approved_plan = {"target_issue_number": 71, "pr_number": 75,
                         "pr_head_sha40": "a" * 40}
        output = io.StringIO()
        with patch("p_ases.cli._runtime_root", return_value=ROOT), \
                patch("p_ases.cli.GitHub", return_value=Mock()), \
                patch("p_ases.owner_recovery.plan_recovery", return_value={
                    "plan_sha256": "b" * 64, "subject_sha256": "c" * 64,
                    "approval_scope_sha256": "d" * 64, "pr_head_sha40": "a" * 40,
                    "details": {"target_phase": "requirements",
                                "allowed_paths": ["runtime/p_ases/owner_recovery.py"],
                                "blockers": ["exact current-head prerequisite is missing"],
                                "quality_status": "NOT_RUN",
                                "prohibited_operations": ["merge", "issue-close"]},
                }) as plan_write, \
                patch("p_ases.cli._request_text", return_value=("text", None)), \
                patch("p_ases.cli._approval_request", return_value={"presentation": "text"}) as request, \
                contextlib.redirect_stdout(output):
            status = main([
                "recovery", "plan", "71", "75", "requirements",
                "--allowed-path", "runtime/p_ases/owner_recovery.py",
                "--blocker", "exact current-head prerequisite is missing",
                "--expires-at", "2026-12-05T00:00:00Z", "--output", "recovery-plan.json",
                "--repo", "puchinya/ai-agent-workflow", "--root", str(ROOT),
            ])
        plan_write.assert_called_once()
        request.assert_called_once()
        self.assertEqual("text", json.loads(output.getvalue())["presentation"])
        self.assertEqual(status, 0)
        self.assertIn('"quality_status": "NOT_RUN"', output.getvalue())

        output = io.StringIO()
        with patch("p_ases.cli._runtime_root", return_value=ROOT), \
                patch("p_ases.cli.GitHub", return_value=Mock()), \
                patch("p_ases.cli.read_authorization_plan", return_value=approved_plan), \
                patch("p_ases.owner_recovery.apply_recovery", return_value={
                    "status": "RECOVERY_AUTHORIZED", "recovery_status": "RECOVERY_AUTHORIZED",
                    "quality_status": "NOT_RUN", "verification_status": "NOT_RUN",
                    "operation_id": "e" * 64,
                }) as apply_write, \
                contextlib.redirect_stdout(output):
            status = main([
                "recovery", "apply", "--plan", "recovery-plan.json",
                "--approval-comment-id", "900", "--repo", "puchinya/ai-agent-workflow",
                "--root", str(ROOT),
            ])
        apply_write.assert_called_once()
        self.assertEqual(status, 0)
        self.assertIn('"merge_authorized": false', output.getvalue())
        self.assertIn('"issue_close_authorized": false', output.getvalue())
        self.assertIn('"quality_status": "NOT_RUN"', output.getvalue())

    def test_user_review_rework_targets_exclude_pre_session_history_and_control_carriers(self):
        verification_subject = VerificationSubject(
            "puchinya/ai-agent-workflow", 81, 82, 7255561938,
            "a" * 64, "b" * 64, "c" * 40,
        ).validate()
        review_subject = UserReviewSubject(verification_subject, "d" * 64).validate()
        started_at = "2026-11-29T16:34:50.317996Z"

        def event(channel, event_id, created_at, *, actor_id=3744776):
            if channel == "issue-comment":
                source_url = (f"https://github.com/puchinya/ai-agent-workflow/issues/81"
                              f"#issuecomment-{event_id}")
            elif channel == "pr-comment":
                source_url = (f"https://github.com/puchinya/ai-agent-workflow/pull/82"
                              f"#issuecomment-{event_id}")
            else:
                source_url = (f"https://github.com/puchinya/ai-agent-workflow/pull/82"
                              f"#pullrequestreview-{event_id}")
            return FeedbackEvent(
                channel=channel, event_id=str(event_id), actor_id=actor_id,
                actor_login="puchinya" if actor_id == 3744776 else "other",
                actor_type="User", created_at=created_at, updated_at=created_at,
                kind="questions", head_sha40=None, body_sha256="e" * 64,
                source_url=source_url,
            ).validate()

        events = tuple(sorted((
            event("issue-comment", 100, "2026-11-29T12:00:00Z"),
            event("pr-review", 200, "2026-11-29T13:00:00Z"),
            event("pr-comment", 300, "2026-11-30T14:50:17Z"),
            event("issue-comment", 400, "2026-11-30T15:00:00Z"),
            event("pr-comment", 500, "2026-11-30T15:05:00Z", actor_id=99),
        ), key=lambda row: (row.channel, row.event_id)))
        snapshot = FeedbackSnapshot(
            review_subject, events, (), "2026-11-30T15:10:00Z",
        ).validate()

        self.assertEqual(
            _user_review_rework_targets(
                snapshot, owner_id=3744776, session_started_at=started_at,
                control_comment_ids={400},
            ),
            ("pr-comment:300",),
        )
        historical_only_events = tuple(row for row in events if row.event_id in {"100", "200"})
        historical_only = FeedbackSnapshot(
            review_subject, historical_only_events, (), "2026-11-30T15:10:00Z",
        ).validate()
        with self.assertRaisesRegex(OwnerAuthorizationError, "after the exact User Review session began"):
            _user_review_rework_targets(
                historical_only, owner_id=3744776, session_started_at=started_at,
                control_comment_ids=set(),
            )

    def test_adc_control_comment_readback_ignores_avatar_url_but_checks_stable_identity(self):
        github = ReadOnlyGitHub("puchinya/ai-agent-workflow")
        issue_number, comment_id = 81, 7251801614
        body = "<!-- PASES_ADC_POINTER_V1\nexact carrier\n-->"
        created = "2026-11-29T06:21:05Z"

        def comment(*, avatar: str, actor_id: int = 3744776, updated: str = created):
            return {
                "id": comment_id, "body": body, "created_at": created, "updated_at": updated,
                "user": {"id": actor_id, "login": "puchinya", "type": "User", "avatar_url": avatar},
                "url": f"https://api.github.com/repos/puchinya/ai-agent-workflow/issues/comments/{comment_id}",
                "issue_url": f"https://api.github.com/repos/puchinya/ai-agent-workflow/issues/{issue_number}",
                "html_url": f"https://github.com/puchinya/ai-agent-workflow/issues/{issue_number}#issuecomment-{comment_id}",
            }

        with patch.object(github, "issue_comment", side_effect=[
                comment(avatar="https://avatars.example/old"),
                comment(avatar="https://avatars.example/new"),
        ]), patch.object(github, "issue_comments", return_value=[comment(avatar="https://avatars.example/list")]):
            _verify_adc_control_comment_readback(github, issue_number, comment_id, body)

        for direct_after, expected_error in (
            (comment(avatar="https://avatars.example/new", actor_id=99), "direct/list/direct"),
            (comment(avatar="https://avatars.example/new", updated="2026-11-29T06:22:05Z"), "direct/list/direct"),
        ):
            with self.subTest(expected_error=expected_error):
                with patch.object(github, "issue_comment", side_effect=[
                        comment(avatar="https://avatars.example/old"), direct_after,
                ]), patch.object(github, "issue_comments", return_value=[
                    comment(avatar="https://avatars.example/list"),
                ]):
                    with self.assertRaisesRegex(OwnerAuthorizationError, expected_error):
                        _verify_adc_control_comment_readback(github, issue_number, comment_id, body)

    def test_historical_user_review_approval_reader_accepts_exact_v4_prefix_before_v5(self):
        subject = VerificationSubject(
            "puchinya/ai-agent-workflow", 81, 82, 7249507024,
            "b" * 64, "c" * 64, "33496f67d9dad7734d0c5d514dc5f67c854c0aa8",
        ).validate()
        readiness = ReadinessResult("PASS", subject, (), ("f" * 64,), "a" * 64).validate()
        session = UserReviewSession(
            UserReviewSubject(subject, readiness.sha256).validate(), "2026-11-29T04:00:00Z",
        ).validate()
        owner = {"id": 3744776, "login": "puchinya", "type": "User"}
        v4 = {"id": 7250847719, "user": owner, "body": '{"schema":"PASES_USER_REVIEW_DECISION_V4"}'}
        v5 = {"id": 7251900000, "user": owner, "body": '{"schema":"PASES_USER_REVIEW_DECISION_V5"}'}
        github = ReadOnlyGitHub("puchinya/ai-agent-workflow")
        direct_rows = [copy.deepcopy(v4), copy.deepcopy(v5), copy.deepcopy(v4), copy.deepcopy(v5)]
        approval = SimpleNamespace(comment_id=7250847719)
        with patch.object(github, "verify_read_only_scope", return_value=None), \
                patch.object(github, "issue_comments", side_effect=[[v4, v5], [v4, v5]]), \
                patch.object(github, "issue_comment", side_effect=direct_rows), \
                patch("p_ases.cli._history_rows") as validate_history, \
                patch("p_ases.cli.verify_user_review_decision_history", return_value=approval) as verify:
            result = _read_user_review_relay_approval(
                github, session=session, readiness=readiness, owner_id=3744776,
                verifier_id=3744776, feedback_sha256="d" * 64,
                through_comment_id=7250847719,
            )
        self.assertIs(result, approval)
        self.assertEqual(len(validate_history.call_args.args[0].listed_comments), 2)
        history = verify.call_args.args[0]
        self.assertEqual([row["id"] for row in history.listed_comments], [7250847719])
        self.assertEqual(set(history.direct_before), {7250847719})
        self.assertEqual(set(history.direct_after), {7250847719})

    def test_user_review_reader_allows_valid_history_without_current_session_approval(self):
        subject = VerificationSubject(
            "puchinya/ai-agent-workflow", 81, 82, 7249507024,
            "b" * 64, "c" * 64, "33496f67d9dad7734d0c5d514dc5f67c854c0aa8",
        ).validate()
        readiness = ReadinessResult("PASS", subject, (), ("f" * 64,), "a" * 64).validate()
        session = UserReviewSession(
            UserReviewSubject(subject, readiness.sha256).validate(), "2026-11-30T04:00:00Z",
        ).validate()
        owner = {"id": 3744776, "login": "puchinya", "type": "User"}
        v4 = {"id": 7250847719, "user": owner, "body": '{"schema":"PASES_USER_REVIEW_DECISION_V4"}'}
        v5 = {"id": 7251900000, "user": owner, "body": '{"schema":"PASES_USER_REVIEW_DECISION_V5"}'}
        github = ReadOnlyGitHub("puchinya/ai-agent-workflow")
        direct_rows = [copy.deepcopy(v4), copy.deepcopy(v5), copy.deepcopy(v4), copy.deepcopy(v5)]
        with patch.object(github, "verify_read_only_scope", return_value=None), \
                patch.object(github, "issue_comments", side_effect=[[v4, v5], [v4, v5]]), \
                patch.object(github, "issue_comment", side_effect=direct_rows), \
                patch("p_ases.cli._history_rows") as validate_history, \
                patch("p_ases.cli.verify_user_review_decision_history", return_value=None) as verify:
            result = _read_user_review_relay_approval(
                github, session=session, readiness=readiness, owner_id=3744776,
                verifier_id=3744776,
            )
        self.assertIsNone(result)
        validate_history.assert_called_once()
        self.assertNotIn("allow_missing_current_approval", verify.call_args.kwargs)
        history = verify.call_args.args[0]
        self.assertEqual([row["id"] for row in history.listed_comments], [7250847719, 7251900000])

    def test_user_review_owner_authority_rechecks_live_phase_attention_and_adc_pointer(self):
        issue = {
            "number": 82, "state": "open", "pull_request": None,
            "sub_issues_summary": {"total": 0}, "labels": [{"name": "kind:single"}, {"name": "phase:user-review"}],
        }
        subject = SimpleNamespace(adc_comment_id=101, adc_sha256="a" * 64)
        pointer = SimpleNamespace(state="approved", comment_id=101, sha256="a" * 64)
        github = SimpleNamespace(issue=Mock(return_value=issue))

        with patch("p_ases.cli.verify_adc", return_value=SimpleNamespace(pointer=pointer)) as verify:
            _require_current_user_review_authority(github, 82, subject)
        verify.assert_called_once_with(github, 82)

        for labels, reason in (
            ([{"name": "kind:single"}, {"name": "phase:execution"}], "phase changed"),
            ([{"name": "kind:single"}, {"name": "phase:user-review"},
              {"name": "attention:blocked"}], "attention state"),
        ):
            with self.subTest(reason=reason):
                github.issue.return_value = {**issue, "labels": labels}
                with patch("p_ases.cli.verify_adc") as verify:
                    with self.assertRaisesRegex(OwnerAuthorizationError, reason):
                        _require_current_user_review_authority(github, 82, subject)
                verify.assert_not_called()

        github.issue.return_value = issue
        for stale_pointer in (
            SimpleNamespace(state="approved", comment_id=102, sha256="a" * 64),
            SimpleNamespace(state="approved", comment_id=101, sha256="b" * 64),
            SimpleNamespace(state="pending", comment_id=101, sha256="a" * 64),
        ):
            with self.subTest(pointer=stale_pointer):
                with patch("p_ases.cli.verify_adc", return_value=SimpleNamespace(pointer=stale_pointer)):
                    with self.assertRaisesRegex(OwnerAuthorizationError, "ADC pointer differs"):
                        _require_current_user_review_authority(github, 82, subject)

    def test_independent_audit_accepts_real_child_result_with_missing_host_ids_as_limited(self):
        subject = VerificationSubject("octo/repo", 30, 55, 123, "a" * 64, "b" * 64, "c" * 40)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            artifact = child_review_context(root, subject)
            (root / "child-review.json").write_text(json.dumps(artifact), encoding="utf-8")
            args = SimpleNamespace(input=root / "child-review.json", issue=30, plan=Path("plan.json"),
                                   pr=55, head=subject.pr_head_sha40)
            output = io.StringIO()
            with patch("p_ases.cli._audit_subject", return_value=(object(), subject,
                                                                   ("REQ-F01-016", "checklist:01"),
                                                                   {"checklist:01": "Independent review"})), \
                    patch("p_ases.cli._read_execution_identity", return_value=object()), \
                    patch("p_ases.cli.execution_identity_context_id", return_value="execution-binding:current"), \
                    contextlib.redirect_stdout(output):
                status = record_child_review(args, root)
            self.assertEqual(status, 0)
            result = json.loads(output.getvalue())
            self.assertEqual(result["status"], "PASS")
            self.assertEqual(result["review_schema"], "PASES_INDEPENDENT_REVIEW_V3")
            self.assertEqual(result["provenance_confidence"], "LIMITED")
            self.assertEqual(result["review_unit_count"], 2)
            review = read_independent_review(Path(result["path"]))
            self.assertIsInstance(review, IndependentReviewV3)
            self.assertEqual(tuple(item.item_id for item in review.review_units),
                             ("REQ-F01-016", "checklist:01"))
            self.assertIsNone(review.spawn_session_id)
            self.assertIsNone(review.reviewer_id)
            self.assertIsNone(review.implementation_binding_id)

    def test_independent_audit_accepts_matching_available_binding_and_rejects_mismatch(self):
        subject = VerificationSubject("octo/repo", 30, 55, 123, "a" * 64, "b" * 64, "c" * 40)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            provenance = json.dumps({
                "implementation_binding_id": "execution-binding:current",
                "reviewer_id": 456,
                "spawn_session_id": "spawn-123",
            }, sort_keys=True, separators=(",", ":"))
            artifact = child_review_context(root, subject, provenance)
            (root / "child-review.json").write_text(json.dumps(artifact), encoding="utf-8")
            args = SimpleNamespace(input=root / "child-review.json", issue=30, plan=Path("plan.json"),
                                   pr=55, head=subject.pr_head_sha40)
            output = io.StringIO()
            with patch("p_ases.cli._audit_subject", return_value=(object(), subject,
                                                                   ("REQ-F01-016", "checklist:01"),
                                                                   {"checklist:01": "Independent review"})), \
                    patch("p_ases.cli._read_execution_identity", return_value=object()), \
                    patch("p_ases.cli.execution_identity_context_id", return_value="execution-binding:current"), \
                    contextlib.redirect_stdout(output):
                self.assertEqual(record_child_review(args, root), 0)
            review = read_independent_review(Path(json.loads(output.getvalue())["path"]))
            self.assertEqual(review.provenance_confidence, "HIGH")
            self.assertEqual(review.implementation_binding_id, "execution-binding:current")

            (root / "child-review.json").write_text(json.dumps({
                **artifact,
                "provenance": json.dumps({
                    "implementation_binding_id": "execution-binding:stale",
                    "reviewer_id": 456, "spawn_session_id": "spawn-456",
                }, sort_keys=True, separators=(",", ":")),
            }), encoding="utf-8")
            with patch("p_ases.cli._audit_subject", return_value=(object(), subject,
                                                                   ("REQ-F01-016", "checklist:01"),
                                                                   {"checklist:01": "Independent review"})), \
                    patch("p_ases.cli._read_execution_identity", return_value=object()), \
                    patch("p_ases.cli.execution_identity_context_id", return_value="execution-binding:current"):
                with self.assertRaisesRegex(CLIError, "does not match the current execution"):
                    record_child_review(args, root)

    def test_independent_audit_rejects_missing_child_authored_review_unit(self):
        subject = VerificationSubject("octo/repo", 30, 55, 123, "a" * 64, "b" * 64, "c" * 40)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            artifact = child_review_context(root, subject)
            artifact["review_units"].pop()
            (root / "child-review.json").write_text(json.dumps(artifact), encoding="utf-8")
            args = SimpleNamespace(input=root / "child-review.json", issue=30, plan=Path("plan.json"),
                                   pr=55, head=subject.pr_head_sha40)
            with patch("p_ases.cli._audit_subject", return_value=(object(), subject,
                                                                   ("REQ-F01-016", "checklist:01"),
                                                                   {"checklist:01": "Independent review"})), \
                    patch("p_ases.cli._read_execution_identity", return_value=object()), \
                    patch("p_ases.cli.execution_identity_context_id", return_value="execution-binding:current"):
                with self.assertRaisesRegex(AuditError, "cover every required review unit exactly"):
                    record_child_review(args, root)
            self.assertFalse((root / ".p_ases" / "audits").exists())

    def test_independent_audit_rejects_legacy_context_without_review_units(self):
        subject = VerificationSubject("octo/repo", 30, 55, 123, "a" * 64, "b" * 64, "c" * 40)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            artifact = child_review_context(root, subject)
            artifact.pop("review_units")
            artifact["schema"] = "PASES_INDEPENDENT_REVIEW_CONTEXT_V1"
            (root / "child-review.json").write_text(json.dumps(artifact), encoding="utf-8")
            args = SimpleNamespace(input=root / "child-review.json", issue=30, plan=Path("plan.json"),
                                   pr=55, head=subject.pr_head_sha40)
            with patch("p_ases.cli._audit_subject", return_value=(object(), subject,
                                                                   ("REQ-F01-016", "checklist:01"),
                                                                   {"checklist:01": "Independent review"})):
                with self.assertRaisesRegex(CLIError, "unknown/missing fields"):
                    record_child_review(args, root)
            self.assertFalse((root / ".p_ases" / "audits").exists())

    def test_independent_audit_blocks_reviewer_designated_unresolved_c_finding(self):
        subject = VerificationSubject("octo/repo", 30, 55, 123, "a" * 64, "b" * 64, "c" * 40)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            artifact = child_review_context(root, subject)
            c_evidence = root / "c-finding-evidence.txt"
            c_evidence.write_text("reviewer-designated blocking C finding\n", encoding="utf-8")
            artifact["findings"] = [{
                "blocks_readiness": True, "description": "New required behavior", "evidence_ref":
                    f"c-finding-evidence.txt#sha256={hashlib.sha256(c_evidence.read_bytes()).hexdigest()}",
                "finding_id": "C-01", "resolved": False, "severity": "C",
            }]
            (root / "child-review.json").write_text(json.dumps(artifact), encoding="utf-8")
            args = SimpleNamespace(input=root / "child-review.json", issue=30, plan=Path("plan.json"),
                                   pr=55, head=subject.pr_head_sha40)
            with patch("p_ases.cli._audit_subject", return_value=(object(), subject,
                                                                   ("REQ-F01-016", "checklist:01"),
                                                                   {"checklist:01": "Independent review"})), \
                    patch("p_ases.cli._read_execution_identity", return_value=object()), \
                    patch("p_ases.cli.execution_identity_context_id", return_value="execution-binding:current"):
                with self.assertRaisesRegex(AuditError, "unresolved blocking findings"):
                    record_child_review(args, root)
            self.assertFalse((root / ".p_ases" / "audits").exists())

    def test_a_passing_review_records_an_unresolved_finding_only_with_a_reason(self):
        subject = VerificationSubject("octo/repo", 30, 55, 123, "a" * 64, "b" * 64, "c" * 40)
        reason = "Cannot be fixed in this work: "

        def record(*rows, unit_status="PASS", verdict="PASS"):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                artifact = child_review_context(root, subject)
                evidence_ref = artifact["review_units"][0]["evidence_refs"][0]
                artifact["verdict"] = verdict
                artifact["review_units"][0]["status"] = unit_status
                artifact["findings"] = [
                    {"blocks_readiness": False, "description": description, "evidence_ref": evidence_ref,
                     "finding_id": f"F-{number}", "resolved": resolved, "severity": severity}
                    for number, (severity, resolved, description) in enumerate(rows, 1)]
                (root / "child-review.json").write_text(json.dumps(artifact), encoding="utf-8")
                args = SimpleNamespace(input=root / "child-review.json", issue=30, plan=Path("plan.json"),
                                       pr=55, head=subject.pr_head_sha40)
                output = io.StringIO()
                with patch("p_ases.cli._audit_subject", return_value=(
                        object(), subject, ("REQ-F01-016", "checklist:01"),
                        {"checklist:01": "Independent review"})), \
                        patch("p_ases.cli._read_execution_identity", return_value=object()), \
                        patch("p_ases.cli.execution_identity_context_id", return_value="execution-binding:current"), \
                        contextlib.redirect_stdout(output):
                    try:
                        status = record_child_review(args, root)
                    except (AuditError, CLIError) as exc:
                        self.assertFalse((root / ".p_ases").exists())
                        return str(exc)
                saved = read_independent_review(Path(json.loads(output.getvalue())["path"]))
                self.assertEqual([row[2] for row in rows], [item.description for item in saved.findings])
                return status

        for severity in ("C", "D"):
            for description in (
                    "A small problem", reason, f"A small problem.\n{reason}   ", "Cannot be fixed", f"{reason}.",
                    f"{reason}\u200b", f"{reason}\nEvidence: a.py:1", f"{reason}\n\nSuggested fix: add a test",
                    f"{reason}<reason>", f"{reason}`<reason>`", f"- {reason}<Reason>.", f"{reason}<理由>",
                    f"{reason}<reason>, <issue>",
                    f"The text `{reason}` is missing in the Skill", f"The Skill says {reason}a limit"):
                with self.subTest(severity=severity, description=description):
                    message = record((severity, False, description))
                    self.assertIn("unresolved findings without a reason: F-1;", message)
                    self.assertIn("review the new HEAD", message)
                    self.assertIn("on a line of its own", message)
                    self.assertIn(reason + "<reason>", message)
            for description in (f"A small problem.\n{reason}the owner must decide", f"{reason}a limit",
                                f"A small problem\r\n  - {reason}`x` is missing", f"> {reason}a limit\nMore text",
                                f"小さな問題\n{reason}所有者が決める", f"{reason}<reason> needs the owner",
                                f"{reason}<https://github.com/octo/repo/issues/120>",
                                f"* {reason}a limit", f"\t{reason}a limit"):
                self.assertEqual(0, record((severity, False, description)))
            self.assertEqual(0, record((severity, True, "A small problem")))
        # A reason does not excuse an unresolved A or B finding.
        for severity in ("A", "B"):
            for description in ("A violation", reason, f"{reason}a limit"):
                with self.subTest(severity=severity, description=description):
                    self.assertIn("unresolved blocking findings cannot PASS", record((severity, False, description)))
            self.assertEqual(0, record((severity, True, "A violation")))
        message = record(("D", False, "One"), ("A", True, "Two"), ("D", False, f"{reason}a limit"), ("C", False, "Four"))
        self.assertIn("without a reason: F-1, F-4;", message)
        # Another verdict keeps its result: the findings are fixed before the next review.
        self.assertEqual(2, record(("A", False, "A violation"), ("D", False, "One"), verdict="FAIL"))
        self.assertEqual(2, record(("D", False, "One"), unit_status="FAIL", verdict="FAIL"))

    def test_a_long_description_is_checked_in_a_short_time(self):
        from p_ases.audits import ReviewFindingV3, unexplained_findings
        started = time.process_time()
        for part in ("\n", "  \n", "- ", "<", "<>", "<->", "_", "Cannot be fixed in this work: \n"):
            for start in ("x", "Cannot be fixed in this work: "):
                finding = ReviewFindingV3("D-1", "D", False, start + part * 50000, "a.txt#sha256=" + "d" * 64, False)
                expected = () if start != "x" and "Cannot" in part else ("D-1",)
                self.assertEqual(expected, unexplained_findings((finding,)))
        # A time that grows with the square of the length needs more than ten seconds here.
        self.assertLess(time.process_time() - started, 5)

    def test_a_damaged_record_blocks_a_command_outside_user_review(self):
        for error, text in ((RecursionError("too deep"), "unexpected RecursionError: too deep"),
                            (TypeError("a list"), "unexpected TypeError: a list"),
                            (AttributeError("no strip"), "unexpected AttributeError: no strip"),
                            (KeyError("row"), "unexpected KeyError: 'row'"),
                            (IndexError("no row"), "unexpected IndexError: no row"),
                            (OverflowError("a date"), "unexpected OverflowError: a date"),
                            (CLIError("stopped"), "stopped")):
            with self.subTest(error=text), tempfile.TemporaryDirectory() as temporary:
                output = io.StringIO()
                with contextlib.redirect_stdout(output), \
                        patch("p_ases.cli._delivery_gate_policy", side_effect=error):
                    status = main(["delivery", "gate-policy", "30", "--repo", "octo/repo", "--root", temporary])
                self.assertEqual((2, "BLOCKED", [text]),
                                 (status, *map(json.loads(output.getvalue()).get, ("status", "reasons"))))
                message = io.StringIO()
                with contextlib.redirect_stderr(message), \
                        patch("p_ases.cli.discover_repository", side_effect=error):
                    self.assertEqual(2, main(["adc", "verify", "30"]))
                self.assertEqual(f"p-ases: {text}\n", message.getvalue())

    def test_deeply_nested_json_is_reported_as_unreadable(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "input.json"
            path.write_bytes(b"[" * 200000)
            with self.assertRaisesRegex(CLIError, "input is not readable UTF-8 JSON"):
                _read_json(path, "input")

    def test_the_same_reviewer_records_a_review_for_each_head(self):
        with tempfile.TemporaryDirectory() as temporary:
            root, paths = Path(temporary), []
            for head in ("c" * 40, "d" * 40):
                subject = VerificationSubject("octo/repo", 30, 55, 123, "a" * 64, "b" * 64, head)
                source = root / "child-review.json"
                source.write_text(json.dumps(child_review_context(root, subject)), encoding="utf-8")
                args = SimpleNamespace(input=source, issue=30, plan=Path("plan.json"), pr=55, head=head)
                output = io.StringIO()
                with patch("p_ases.cli._audit_subject", return_value=(
                        object(), subject, ("REQ-F01-016", "checklist:01"),
                        {"checklist:01": "Independent review"})), \
                        patch("p_ases.cli._read_execution_identity", return_value=object()), \
                        patch("p_ases.cli.execution_identity_context_id", return_value="execution-binding:current"), \
                        contextlib.redirect_stdout(output):
                    self.assertEqual(0, record_child_review(args, root))
                paths.append(Path(json.loads(output.getvalue())["path"]))
            saved = [read_independent_review(path) for path in paths]
            self.assertEqual({"fresh-child-context"}, {review.reviewer_context_id for review in saved})
            self.assertEqual(["c" * 40, "d" * 40], [review.subject.pr_head_sha40 for review in saved])

    def test_a_saved_review_with_an_unexplained_finding_stays_readable(self):
        from p_ases.audits import ReviewFindingV3, ReviewUnitResult, unexplained_findings, write_independent_review
        subject = VerificationSubject("octo/repo", 30, 55, 123, "a" * 64, "b" * 64, "c" * 40)
        finding = ReviewFindingV3("D-5", "D", False, "Left without a reason", "a.txt#sha256=" + "d" * 64, False)
        self.assertEqual(("D-5",), unexplained_findings((finding,)))
        review = IndependentReviewV3(
            subject=subject, reviewer_context_id="child", implementation_context_id="execution-binding:current",
            context_artifact_ref=".p_ases/audits/30/context.json", context_artifact_sha256="e" * 64,
            review_units=(ReviewUnitResult("REQ-F01-016", "PASS", ("a.txt#sha256=" + "d" * 64,)),),
            findings=(finding,), verdict="PASS", provenance_confidence="LIMITED", spawn_session_id=None,
            reviewer_id=None, implementation_binding_id=None).validate()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / f"independent-{review.sha256}.json"
            write_independent_review(path, review)
            self.assertEqual(review, read_independent_review(path))

    def test_owner_merge_gate_accepts_only_well_shaped_final_delivery_schemas(self):
        head = "a" * 40
        subject = {
            "repository": "puchinya/ai-agent-workflow", "issue_number": 63,
            "pr_number": 64, "pr_head_sha40": head,
        }
        plan = {"repository": "puchinya/ai-agent-workflow",
                "target_issue_number": 63, "pr_number": 64, "pr_head_sha40": head}
        args = SimpleNamespace(
            delivery_plan=Path("plan.json"), readiness=Path("readiness.json"),
            verification=Path("verification.json"), acceptance=Path("acceptance.json"),
            self_audit=Path("self-audit.json"), independent_review=Path("independent-review.json"),
            user_review_record=Path("user-review.json"),
        )

        def check(payload):
            output = io.StringIO()
            with patch("p_ases.cli._delivery_final", side_effect=lambda *_args, **_kwargs: (
                    print(json.dumps(payload)), 0)[1]), contextlib.redirect_stdout(output):
                return _owner_merge_gate(args, Path("."), object(), plan)

        common = {
            "status": "READY_FOR_EXPLICIT_MERGE_AUTHORIZATION", "merge_authorized": False,
            "final_delivery_sha256": "9" * 64, "subject": subject, "blockers": [],
        }
        v3 = common | {
            "schema": "PASES_FINAL_DELIVERY_V3", "review_mode": "solo_owner",
            "branch_protection_sha256": None, "user_review_sha256": "1" * 64,
            "required_check_result_sha256": "2" * 64,
        }
        self.assertEqual(check(v3)["final_delivery_schema"], "PASES_FINAL_DELIVERY_V3")

        v1 = common | {
            "schema": "PASES_FINAL_DELIVERY_V1", "branch_protection_sha256": "3" * 64,
        }
        self.assertEqual(check(v1)["final_delivery_schema"], "PASES_FINAL_DELIVERY_V1")
        v2 = common | {
            "schema": "PASES_FINAL_DELIVERY_V2", "branch_protection_sha256": "3" * 64,
            "current_base_advance_sha256": "4" * 64,
        }
        self.assertEqual(check(v2)["final_delivery_schema"], "PASES_FINAL_DELIVERY_V2")

        for invalid in (
            v3 | {"review_mode": "external_reviewer"},
            v3 | {"branch_protection_sha256": "5" * 64},
            v3 | {"required_check_result_sha256": None},
            v1 | {"branch_protection_sha256": "not-a-digest"},
            v1 | {"review_mode": "solo_owner"},
            v2 | {"current_base_advance_sha256": None},
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaisesRegex(OwnerAuthorizationError, "Final Delivery gates"):
                    check(invalid)

    def test_exception_merge_gate_requires_exact_clean_github_protection_and_checks(self):
        details = {"schema": "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1", "pr_base_ref": "main",
                   "pr_base_sha40": "9" * 40}
        plan = {"target_issue_number": 71, "pr_number": 75, "pr_head_sha40": "a" * 40,
                "details": details}

        class GitHub:
            def __init__(self, conclusion="success", mergeable_state="clean"):
                self.conclusion = conclusion
                self.mergeable_state = mergeable_state

            def pull_request(self, number):
                return {"number": number, "state": "open", "merged": False, "draft": False,
                        "mergeable": True, "mergeable_state": self.mergeable_state,
                        "head": {"sha": "a" * 40},
                        "base": {"ref": "main", "sha": "9" * 40}}

            def effective_branch_rules(self, branch):
                return [{"type": "required_status_checks", "ruleset_id": 41,
                         "ruleset_source_type": "Repository",
                         "ruleset_source": "puchinya/ai-agent-workflow",
                         "parameters": {"required_status_checks": [{"context": "CI"}]}}]

            def branch_protection(self, branch):
                return {"required_status_checks": {"contexts": ["CI"]}}

            def check_runs_for_ref(self, sha):
                return [{"id": 1, "name": "CI", "app": {"id": 2}, "head_sha": sha,
                         "status": "completed", "conclusion": self.conclusion}]

        passing = _exception_merge_gate(GitHub(), plan)
        self.assertEqual(passing["status"], "GITHUB_MERGE_POLICY_PASS")
        self.assertEqual(passing["required_check_names"], ["CI"])
        self.assertFalse(passing["merge_authorized"])
        with self.assertRaisesRegex(OwnerAuthorizationError, "pending or unsuccessful"):
            _exception_merge_gate(GitHub("failure"), plan)
        with self.assertRaisesRegex(OwnerAuthorizationError, "clean exact-HEAD"):
            _exception_merge_gate(GitHub(mergeable_state="blocked"), plan)

    def test_exception_issue_close_uses_one_intent_and_exact_closed_readback(self):
        issue = {"number": 71, "repository_url": "https://api.github.com/repos/puchinya/ai-agent-workflow",
                 "pull_request": None, "state": "open", "closed_at": None}
        plan = {
            "operation": "ISSUE_CLOSE", "repository": "puchinya/ai-agent-workflow",
            "owner_id": 3744776, "repository_id": 1401910271,
            "issue_number": 71, "target_issue_number": 71, "pr_number": 75,
            "pr_head_sha40": "a" * 40, "source_head_sha40": "b" * 40,
            "subject_sha256": "c" * 64, "approval_scope_sha256": "d" * 64,
            "plan_sha256": "e" * 64,
            "details": {"merge_commit_sha40": "f" * 40,
                        "merge_subject_sha256": "1" * 64,
                        "exception_scope_sha256": "2" * 64},
        }

        class GitHub:
            repo = "puchinya/ai-agent-workflow"

            def __init__(self):
                self.close_writes = 0

            def issue(self, number):
                return dict(issue)

            def issues_all(self):
                return [dict(issue)]

            def close_issue(self, number):
                self.close_writes += 1
                issue.update(state="closed", closed_at="2026-12-12T03:00:00Z")

        github = GitHub()
        args = SimpleNamespace(root=None)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch("p_ases.owner_authorization._validate_plan", return_value=plan), \
                    patch("p_ases.delivery.worktree_clean", return_value=True), \
                    patch("p_ases.delivery.head_sha40", return_value=plan["source_head_sha40"]), \
                    patch("p_ases.owner_recovery.exception_close_details",
                          return_value=(plan["details"], plan["subject_sha256"])), \
                    patch("p_ases.owner_consent.read_verified_owner_decision",
                          return_value=SimpleNamespace(comment_id=800)), \
                    patch("p_ases.owner_recovery._operation_lock"):
                first = _apply_authorized_exception_issue_close(args, "puchinya/ai-agent-workflow",
                                                                 root, github, plan, 800)
                second = _apply_authorized_exception_issue_close(args, "puchinya/ai-agent-workflow",
                                                                  root, github, plan, 800)
        self.assertEqual(first["status"], "ISSUE_CLOSED")
        self.assertEqual(second["status"], "NOOP")
        self.assertEqual(github.close_writes, 1)

    def test_solo_owner_final_delivery_does_not_call_ruleset_or_branch_policy_apis(self):
        repository = "puchinya/ai-agent-workflow"
        head = "a" * 40
        subject = VerificationSubject(repository, 63, 64, 9064, "b" * 64, "c" * 64, head).validate()
        readiness = ReadinessResult("PASS", subject, (), ("d" * 64,), "e" * 64).validate()
        user_subject = UserReviewSubject(subject, readiness.sha256).validate()
        user_review = UserReviewResult(
            "APPROVED", user_subject, "f" * 64, (), "user-review", "user-review-relay:555", (),
            {
                "evidence_type": "PASES_USER_REVIEW_DECISION_V3",
                "evidence_channel": "chat_confirmed_gh_v1", "comment_id": 555,
                "body_sha256": "1" * 64, "owner_id": 3744776,
                "created_at": "2026-10-18T00:00:00Z", "review_session_sha256": "2" * 64,
                "predecessor_comment_id": None, "feedback_sha256": "3" * 64,
                "plan_sha256": "4" * 64, "approval_scope_sha256": "5" * 64,
            },
        ).validate()
        verification = VerificationResult("PASS", subject, (), "6" * 64, "7" * 64, ("8" * 64,), ()).validate()
        adc = verified_adc(700, "b" * 64)
        pr = {"number": 64, "state": "open", "head_sha": head, "base_ref": "main", "base_sha": "9" * 40}
        raw_pr = {"draft": False, "mergeable": True, "head": {"sha": head}}
        aggregate = {"headRefOid": head, "reviewDecision": None}
        snapshot_sha = "a" * 64
        session = SimpleNamespace(subject=user_subject, started_at="2026-10-18T00:00:00Z")
        snapshot = SimpleNamespace(sha256=snapshot_sha, subject=user_subject, events=())
        fresh = SimpleNamespace(events=(), unresolved_thread_ids=())
        readiness_path = Path("/tmp/pases-readiness.json")
        identity = object()
        pr_binding = object()
        profile = SimpleNamespace(final_delivery_review_mode="solo_owner", required_checks=(("ci", 15368),))
        github = SimpleNamespace(
            pull_request=Mock(return_value=raw_pr),
            pull_review_decision=Mock(return_value=aggregate),
            branch_protection=Mock(side_effect=GitHubError("forbidden", status_code=403)),
            repository_rulesets=Mock(side_effect=GitHubError("forbidden", status_code=403)),
            effective_branch_rules=Mock(side_effect=GitHubError("forbidden", status_code=403)),
            authenticated_user=Mock(return_value={"id": 3744776}),
        )
        read_only_github = ReadOnlyGitHub(repository)
        for method in ("pull_request", "pull_review_decision", "branch_protection", "authenticated_user"):
            setattr(read_only_github, method, getattr(github, method))
        args = SimpleNamespace(
            issue=63, pr=64, head=head, plan=Path("plan.json"),
            readiness=Path("readiness.json"), verification=Path("verification.json"),
            acceptance=Path("acceptance.json"), self_audit=Path("self-audit.json"),
            independent_review=Path("independent-review.json"),
            user_review_record=Path("user-review.json"),
        )

        def run_readiness(*_args, **_kwargs):
            print(json.dumps({"path": str(readiness_path)}))
            return 0

        patch_values = {
            "_approved_issue_adc": {"return_value": ({"number": 63}, adc)},
            "_load_plan": {"return_value": (object(), (), (), ())},
            "_subject": {"return_value": subject},
            "_readback_current_pr": {"return_value": pr},
            "load_profile": {"return_value": profile},
            "_read_execution_identity": {"return_value": identity},
            "pr_binding_path": {"return_value": Path("binding.json")},
            "read_pr_binding": {"return_value": pr_binding},
            "execution_identity_base": {"return_value": ("main", "9" * 40)},
            "_current_base_evidence_for_pr": {"return_value": None},
            "_solo_owner_identity": {"return_value": (3744776, 3744776, 3744776)},
            "read_readiness": {"return_value": readiness},
            "_delivery_readiness": {"side_effect": run_readiness},
            "_read_review_record": {"return_value": (user_subject, user_review, snapshot_sha)},
            "review_session_path": {"return_value": Path("session.json")},
            "read_review_session": {"return_value": session},
            "read_feedback_snapshot": {"return_value": snapshot},
            "feedback_digest": {"return_value": "f" * 64},
            "_review_payload_from_github": {"return_value": fresh},
            "_latest_review_snapshot": {"return_value": None},
            "merge_feedback_history": {"side_effect": lambda _old, current: current},
            "_read_user_review_relay_approval": {"return_value": {"approval": True}},
            "evaluate_user_review": {"return_value": user_review},
            "read_verification_result": {"return_value": verification},
            "_calculate_verification": {"return_value": (verification, ())},
            "verify_adc": {"return_value": adc},
            "_same_snapshot_payload": {"return_value": True},
            "_write_immutable": {"return_value": None},
            "build_ruleset_plan": {"side_effect": GitHubError("forbidden", status_code=403)},
            "_read_only_github": {"return_value": read_only_github},
        }
        def run_delivery():
            output = io.StringIO()
            with ExitStack() as stack, contextlib.redirect_stdout(output):
                patched = {
                    name: stack.enter_context(patch(f"p_ases.cli.{name}", **kwargs))
                    for name, kwargs in patch_values.items()
                }
                exit_code = _delivery_final(args, repository, Path("/tmp"), github)
            return exit_code, json.loads(output.getvalue()), patched

        exit_code, result, patched = run_delivery()
        self.assertEqual(exit_code, 0, result)
        self.assertEqual(result["status"], "READY_FOR_EXPLICIT_MERGE_AUTHORIZATION")
        self.assertEqual(result["schema"], "PASES_FINAL_DELIVERY_V3")
        self.assertEqual(result["review_mode"], "solo_owner")
        patched["build_ruleset_plan"].assert_not_called()
        github.repository_rulesets.assert_not_called()
        github.effective_branch_rules.assert_not_called()
        github.branch_protection.assert_not_called()

        protection = {
            "required_status_checks": {"contexts": ["ci"]},
            "required_pull_request_reviews": {"required_approving_review_count": 1},
        }
        profile.final_delivery_review_mode = "external_reviewer"
        aggregate["reviewDecision"] = "APPROVED"
        github.pull_review_decision.return_value = aggregate
        github.branch_protection.side_effect = None
        github.branch_protection.return_value = protection
        exit_code, external_result, external_patched = run_delivery()
        self.assertEqual(exit_code, 0, external_result)
        self.assertEqual(external_result["status"], "READY_FOR_EXPLICIT_MERGE_AUTHORIZATION")
        self.assertEqual(external_result["schema"], "PASES_FINAL_DELIVERY_V1")
        external_patched["build_ruleset_plan"].assert_not_called()
        github.repository_rulesets.assert_not_called()
        github.effective_branch_rules.assert_not_called()

        ordinary_subject = VerificationSubject(
            repository, 82, 90, 701, "b" * 64, "c" * 64, head,
        ).validate()
        ordinary_readiness = ReadinessResult("PASS", ordinary_subject, (), ("d" * 64,), "e" * 64).validate()
        ordinary_user_subject = UserReviewSubject(ordinary_subject, ordinary_readiness.sha256).validate()
        ordinary_review = UserReviewResult(
            "APPROVED", ordinary_user_subject, "f" * 64, (), "user-review", "user-review-relay:555", (),
            {
                "evidence_type": "PASES_USER_REVIEW_DECISION_V4",
                "evidence_channel": "operator_reported_cli_v1", "comment_id": 555,
                "body_sha256": "1" * 64, "owner_id": 3744776,
                "created_at": "2026-10-18T00:00:00Z", "review_session_sha256": "2" * 64,
                "predecessor_comment_id": None, "feedback_sha256": "f" * 64,
                "plan_sha256": "4" * 64, "approval_scope_sha256": "5" * 64,
            },
        ).validate()
        ordinary_verification = VerificationResult(
            "PASS", ordinary_subject, (), "6" * 64, "7" * 64, ("8" * 64,), (),
        ).validate()
        session.subject = ordinary_user_subject
        snapshot.subject = ordinary_user_subject
        args.issue, args.pr = 82, 90
        profile.final_delivery_review_mode = "solo_owner"
        patch_values["_approved_issue_adc"]["return_value"] = ({"number": 82}, adc)
        patch_values["_subject"]["return_value"] = ordinary_subject
        patch_values["_readback_current_pr"]["return_value"] = {
            "number": 90, "state": "open", "head_sha": head,
            "base_ref": "main", "base_sha": "9" * 40,
        }
        patch_values["read_readiness"]["return_value"] = ordinary_readiness
        patch_values["_read_review_record"]["return_value"] = (
            ordinary_user_subject, ordinary_review, snapshot_sha,
        )
        patch_values["evaluate_user_review"]["return_value"] = ordinary_review
        patch_values["read_verification_result"]["return_value"] = ordinary_verification
        patch_values["_calculate_verification"]["return_value"] = (ordinary_verification, ())
        exit_code, v4_result, v4_patched = run_delivery()
        self.assertEqual(exit_code, 0, v4_result)
        self.assertEqual(v4_result["status"], "READY_FOR_EXPLICIT_MERGE_AUTHORIZATION")
        self.assertEqual(v4_result["schema"], "PASES_FINAL_DELIVERY_V3")
        self.assertEqual(v4_patched["_read_user_review_relay_approval"].call_count, 2)

    def test_adoption_refresh_cli_is_exact_issue_scoped(self):
        args = _parser().parse_args([
            "work", "adoption-refresh", "63", "--repo", "puchinya/ai-agent-workflow",
            "--root", str(ROOT),
        ])
        self.assertEqual((args.namespace, args.verb, args.issue, args.repo),
                         ("work", "adoption-refresh", 63, "puchinya/ai-agent-workflow"))

    def test_adoption_refresh_rejects_other_issue_before_refresh(self):
        args = _parser().parse_args([
            "work", "adoption-refresh", "62", "--repo", "puchinya/ai-agent-workflow",
            "--root", str(ROOT),
        ])
        fake_github = SimpleNamespace()
        verified = verified_adc(200, "a" * 64)
        with patch("p_ases.cli._approved_issue_adc", return_value=({}, verified)), \
                patch("p_ases.cli.refresh_adopted_pr_binding") as refresh:
            with self.assertRaisesRegex(CLIError, "restricted to .* Issue #63"):
                _work_command(args, "puchinya/ai-agent-workflow", ROOT, fake_github)
        refresh.assert_not_called()

    def test_cli_exposes_expected_namespaces_and_adds_project_context(self):
        namespaces = _parser()._subparsers._group_actions[0].choices
        self.assertEqual(set(namespaces), {
            "project", "context", "adc", "issue", "docs", "work", "pr",
            "verification", "acceptance", "audit", "user-review", "delivery", "recovery",
        })
        self.assertEqual(_parser().parse_args(["project", "status", "--root", str(ROOT)]).verb, "status")
        context = _parser().parse_args(["context", "show", "32", "--root", str(ROOT),
                                        "--repo", "owner/repo"])
        self.assertEqual((context.verb, context.issue, context.repo), ("show", 32, "owner/repo"))

    def test_unbound_issue63_cannot_be_switched_to_a_new_work_branch(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            args = SimpleNamespace(verb="branch", issue=63, base_ref="main", base_sha="a" * 40,
                                   branch_ref="codex/issue-63-new", output=None)
            with patch("p_ases.cli._approved_issue_adc", return_value=(
                    {"number": 63}, verified_adc())):
                with patch("p_ases.cli.ensure_branch") as ensure_branch:
                    with self.assertRaisesRegex(CLIError, "open-PR continuation"):
                        _work_command(args, "puchinya/ai-agent-workflow", root, Mock())
            ensure_branch.assert_not_called()

    def test_consumer_ruleset_routes_parse_exact_approval_arguments(self):
        preflight = _parser().parse_args([
            "delivery", "consumer-activation-preflight", "--root", str(ROOT),
        ])
        self.assertEqual((preflight.namespace, preflight.verb),
                         ("delivery", "consumer-activation-preflight"))
        plan = _parser().parse_args([
            "delivery", "consumer-activation-ruleset-plan", "--output", "/tmp/pases-plan.json",
            "--root", str(ROOT),
        ])
        self.assertEqual((plan.verb, plan.output),
                         ("consumer-activation-ruleset-plan", Path("/tmp/pases-plan.json")))
        apply = _parser().parse_args([
            "delivery", "consumer-activation-ruleset-apply", "--plan", "/tmp/pases-plan.json",
            "--owner-decision-comment-id", "122", "--approval-comment-id", "123", "--root", str(ROOT),
        ])
        self.assertEqual((apply.verb, apply.plan, apply.owner_decision_comment_id, apply.approval_comment_id),
                         ("consumer-activation-ruleset-apply", Path("/tmp/pases-plan.json"), 122, 123))
        no_approval = _parser().parse_args([
            "delivery", "consumer-activation-ruleset-apply", "--plan", "/tmp/pases-plan.json",
            "--root", str(ROOT),
        ])
        self.assertIsNone(no_approval.approval_comment_id)
        admin_apply = _parser().parse_args([
            "delivery", "consumer-activation-admin-apply", "--plan", "/tmp/pases-plan.json",
            "--repo", "puchinya/ai-agent-workflow", "--root", str(ROOT),
        ])
        self.assertIsNone(admin_apply.approval_comment_id)
        self.assertIsNone(admin_apply.owner_decision_comment_id)
        self.assertEqual(admin_apply.auth_mode, "isolated-gh-device")
        admin_plan = _parser().parse_args([
            "delivery", "consumer-activation-admin-plan", "--output", "/tmp/pases-plan.json",
            "--auth-mode", "isolated-gh-device", "--root", str(ROOT),
        ])
        self.assertEqual(admin_plan.auth_mode, "isolated-gh-device")
        device_apply = _parser().parse_args([
            "delivery", "consumer-activation-admin-apply", "--plan", "/tmp/pases-plan.json",
            "--auth-mode", "isolated-gh-device", "--root", str(ROOT),
        ])
        self.assertEqual(device_apply.auth_mode, "isolated-gh-device")
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            _parser().parse_args([
                "delivery", "consumer-activation-admin-plan", "--output", "/tmp/pases-plan.json",
                "--auth-mode", "unknown", "--root", str(ROOT),
            ])

    def test_admin_plan_forwards_selected_auth_mode_to_temporary_client(self):
        admin = SimpleNamespace(
            authenticated_user=lambda: {"id": 3744776, "type": "User", "login": "owner"},
            repository_metadata=lambda: {
                "id": 1401910271, "full_name": "puchinya/ai-agent-workflow",
                "owner": {"id": 3744776, "type": "User", "login": "owner"},
                "permissions": {"admin": True}, "default_branch": "main",
            },
            collaborator_permission=lambda _login: {"permission": "admin"},
            branch_protection=Mock(side_effect=GitHubError("legacy protection is not configured", status_code=404)),
            repository_rulesets=Mock(return_value=[]), effective_branch_rules=Mock(return_value=[]),
        )
        modes = []

        def admin_context(_repository, *, auth_mode):
            modes.append(auth_mode)
            return contextlib.nullcontext(admin)

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            checkpoint = root / "missing-checkpoint.json"
            with patch("p_ases.cli._runtime_root", return_value=root), \
                 patch("p_ases.cli.discover_repository", return_value="puchinya/ai-agent-workflow"), \
                 patch("p_ases.cli.GitHub", return_value=SimpleNamespace(repo="puchinya/ai-agent-workflow")), \
                 patch("p_ases.cli.load_profile", return_value=SimpleNamespace(activation_issue_number=57)), \
                 patch("p_ases.cli.activation_checkpoint_path", return_value=checkpoint), \
                 patch("p_ases.cli.temporary_admin_client", side_effect=admin_context), \
                 patch("p_ases.cli.build_ruleset_plan", return_value={
                     "blockers": [], "plan_sha256": "a" * 64, "diff": {"operation": "create"},
                 }), patch("p_ases.cli.write_ruleset_plan"), patch("p_ases.cli._json"):
                result = main([
                    "delivery", "consumer-activation-admin-plan", "--output", str(root / "plan.json"),
                    "--auth-mode", "isolated-gh-device", "--repo", "puchinya/ai-agent-workflow",
                    "--root", str(root),
                ])
        self.assertEqual(result, 0)
        self.assertEqual(modes, ["isolated-gh-device"])
        admin.branch_protection.assert_not_called()
        admin.repository_rulesets.assert_not_called()
        admin.effective_branch_rules.assert_not_called()

    def test_admin_apply_leaves_policy_preflight_to_ruleset_apply_verifier(self):
        admin = SimpleNamespace(
            authenticated_user=lambda: {"id": 3744776, "type": "User", "login": "owner"},
            repository_metadata=lambda: {
                "id": 1401910271, "full_name": "puchinya/ai-agent-workflow",
                "owner": {"id": 3744776, "type": "User", "login": "owner"},
                "permissions": {"admin": True}, "default_branch": "main",
            },
            collaborator_permission=lambda _login: {"permission": "admin"},
            branch_protection=Mock(side_effect=GitHubError("legacy protection is not configured", status_code=404)),
            repository_rulesets=Mock(return_value=[]), effective_branch_rules=Mock(return_value=[]),
        )
        plan = {"plan_sha256": "a" * 64, "diff": {"operation": "create"},
                "profile_ref": None, "activation_binding": None}

        def admin_context(_repository, *, auth_mode):
            self.assertEqual(auth_mode, "isolated-gh-device")
            return contextlib.nullcontext(admin)

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            with patch("p_ases.cli._runtime_root", return_value=root), \
                    patch("p_ases.cli.discover_repository", return_value="puchinya/ai-agent-workflow"), \
                    patch("p_ases.cli.GitHub", return_value=SimpleNamespace(repo="puchinya/ai-agent-workflow")), \
                    patch("p_ases.cli.load_profile", return_value=SimpleNamespace(activation_issue_number=57)), \
                    patch("p_ases.cli.temporary_admin_client", side_effect=admin_context), \
                    patch("p_ases.cli._ruleset_operation_plan", return_value=(plan, 800)), \
                    patch("p_ases.cli._verify_activation_plan_checkpoint"), \
                    patch("p_ases.cli.apply_ruleset_plan", return_value={"status": "VERIFIED"}) as apply_plan, \
                    patch("p_ases.cli._json"):
                result = main([
                    "delivery", "consumer-activation-admin-apply", "--plan", str(root / "plan.json"),
                    "--approval-comment-id", "900", "--auth-mode", "isolated-gh-device",
                    "--repo", "puchinya/ai-agent-workflow", "--root", str(root),
                ])
        self.assertEqual(result, 0)
        apply_plan.assert_called_once()
        admin.branch_protection.assert_not_called()
        admin.repository_rulesets.assert_not_called()
        admin.effective_branch_rules.assert_not_called()

    def test_ruleset_write_route_never_self_authorizes_from_a_plan_or_admin_credential(self):
        plan = {
            "repository": "puchinya/ai-agent-workflow", "repository_id": 1401910271,
            "owner_id": 3744776, "activation_issue_number": 57,
            "plan_sha256": "a" * 64, "diff": {"operation": "create"},
        }
        fake_github = SimpleNamespace(
            repo="puchinya/ai-agent-workflow",
            repository_metadata=lambda: {
                "full_name": "puchinya/ai-agent-workflow", "id": 1401910271,
                "owner": {"id": 3744776, "type": "User"},
            },
            issue_comment=lambda issue, comment_id: {
                "id": comment_id,
                "issue_url": "https://api.github.com/repos/puchinya/ai-agent-workflow/issues/57",
            },
        )
        with patch("p_ases.cli._runtime_root", return_value=ROOT), \
                patch("p_ases.cli.discover_repository", return_value="puchinya/ai-agent-workflow"), \
                patch("p_ases.cli.GitHub", return_value=fake_github), \
                patch("p_ases.cli.read_ruleset_plan", return_value=plan), \
                patch("p_ases.cli.read_verified_owner_decision",
                      side_effect=OwnerDecisionError("missing exact owner operation/subject")), \
                patch("p_ases.cli.apply_ruleset_plan") as apply_plan, \
                patch("p_ases.cli._json") as emit:
            result = main([
                "delivery", "consumer-activation-ruleset-apply", "--plan", "/tmp/pases-plan.json",
                "--owner-decision-comment-id", "122", "--approval-comment-id", "123",
                "--repo", "puchinya/ai-agent-workflow", "--root", str(ROOT),
            ])
        self.assertEqual(result, 2)
        self.assertEqual(emit.call_args.args[0]["status"], "PENDING_APPROVAL")
        apply_plan.assert_not_called()

    def test_owner_authorize_commit_requires_a_plan_without_reading_stdin_or_writing(self):
        fake_github = SimpleNamespace(repo="puchinya/ai-agent-workflow", writes=0)
        stdin = Mock()
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as temp_dir, \
                patch("p_ases.cli._runtime_root", return_value=Path(temp_dir)), \
                patch("p_ases.cli.discover_repository", return_value="puchinya/ai-agent-workflow"), \
                patch("p_ases.cli.GitHub", return_value=fake_github), \
                patch("p_ases.cli.sys.stdin", stdin), \
                contextlib.redirect_stdout(output):
            status = main([
                "delivery", "owner-authorize-commit", "--plan", str(Path(temp_dir) / "plan.json"),
                "--repo", "puchinya/ai-agent-workflow", "--root", temp_dir,
            ])
        self.assertEqual(status, 2)
        self.assertIn("authorization plan", output.getvalue())
        stdin.read.assert_not_called()
        self.assertEqual(fake_github.writes, 0)

    def test_owner_authorize_commit_dispatches_ordinary_adc_via_v4_path(self):
        plan = {
            "operation": "ADC_APPROVE", "issue_number": 82, "target_issue_number": 82,
            "repository": "puchinya/ai-agent-workflow", "source_head_sha40": "d" * 40, "pr_number": None,
            "subject_sha256": "a" * 64, "plan_sha256": "b" * 64,
            "approval_scope_sha256": "c" * 64,
        }
        decision = {
            "status": "AUTHORIZED", "operation": "ADC_APPROVE",
            "evidence_type": "PASES_OWNER_DECISION_V4",
            "evidence_channel": "operator_reported_cli_v1", "owner_decision_comment_id": 101,
        }
        published = {"status": "PUBLISHED", "operation": "ADC_APPROVE", "adc_comment_id": 102}
        fake_github = SimpleNamespace(repo="puchinya/ai-agent-workflow")
        output = io.StringIO()
        with tempfile.TemporaryDirectory() as temp_dir:
            subject = Path(temp_dir) / "adc.md"
            subject.write_bytes(b"exact ADC bytes")
            plan_path = Path(temp_dir) / "plan.json"
            with patch("p_ases.cli._runtime_root", return_value=Path(temp_dir)), \
                    patch("p_ases.cli.discover_repository", return_value="puchinya/ai-agent-workflow"), \
                    patch("p_ases.cli.GitHub", return_value=fake_github), \
                    patch("p_ases.cli.read_authorization_plan", return_value=plan), \
                    patch("p_ases.cli._validate_owner_authorization_source", return_value=None), \
                    patch("p_ases.cli.authorize_operator_reported_plan", return_value=decision) as authorize, \
                    patch("p_ases.cli._publish_owner_approved_ordinary_adc", return_value=published) as publish, \
                    contextlib.redirect_stdout(output):
                command = [
                    "delivery", "owner-authorize-commit", "--plan", str(plan_path),
                    "--subject-file", str(subject), "--repo", "puchinya/ai-agent-workflow",
                    "--root", temp_dir,
                ]
                register_plan(Path(temp_dir), plan, "依頼の文")
                record_reply(Path(temp_dir), "session", "承認する")
                record_answer(Path(temp_dir), "session", "依頼の文")
                self.assertEqual(2, main(command))
                self.assertIn("APPROVAL_ORDER_MISSING", output.getvalue())
                authorize.assert_not_called()
                output.truncate(0)
                output.seek(0)
                record_reply(Path(temp_dir), "session", "承認する")
                status = main(command)
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(output.getvalue()), published)
        authorize.assert_called_once()
        self.assertEqual(authorize.call_args.kwargs["subject_bytes"], b"exact ADC bytes")
        publish.assert_called_once()

    def test_user_review_rework_commit_uses_the_operator_reported_v5_route(self):
        plan = {
            "operation": "USER_REVIEW_REWORK", "issue_number": 81,
            "target_issue_number": 81, "pr_number": 82,
            "pr_head_sha40": "a" * 40, "plan_sha256": "b" * 64,
        }
        decision = {
            "status": "AUTHORIZED", "operation": "USER_REVIEW_REWORK",
            "plan_sha256": plan["plan_sha256"], "decision": "CHANGES_REQUESTED",
            "evidence_type": "PASES_USER_REVIEW_DECISION_V5",
            "evidence_channel": "operator_reported_cli_v1",
        }
        args = SimpleNamespace(
            plan=Path("plan.json"), subject_file=None, ruleset_plan=None,
            session=Path("session.json"), readiness=Path("readiness.json"),
            feedback_snapshot=Path("feedback.json"), root=ROOT,
        )
        output = io.StringIO()
        def authorize_after_preflight(*_args, **kwargs):
            kwargs["source_validator"]()
            return decision

        with patch("p_ases.cli.read_authorization_plan", return_value=plan), \
                patch("p_ases.cli._validate_owner_authorization_source", return_value={}) as validate, \
                patch("p_ases.cli.require_recorded_approval") as order, \
                patch("p_ases.cli.authorize_operator_reported_plan",
                      side_effect=authorize_after_preflight) as authorize, \
                contextlib.redirect_stdout(output):
            status = _owner_authorization_commit_command(
                args, "puchinya/ai-agent-workflow", ROOT, SimpleNamespace(),
            )
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(output.getvalue()), decision)
        validate.assert_called_once()
        self.assertTrue(callable(authorize.call_args.kwargs["source_validator"]))
        order.assert_called_once_with(ROOT, plan)
        with patch("p_ases.cli.require_recorded_approval") as repeated:
            authorize.call_args.kwargs["approval_check"](plan)
        repeated.assert_called_once_with(ROOT, plan)

    def test_owner_recovery_commit_uses_the_standard_host_v4_route(self):
        plan = {
            "operation": "OWNER_RECOVERY", "issue_number": 71, "target_issue_number": 71,
            "pr_number": 75, "pr_head_sha40": "a" * 40, "plan_sha256": "b" * 64,
            "details": {"scope_sha256": "c" * 64},
        }
        decision = {"status": "AUTHORIZED", "operation": "OWNER_RECOVERY",
                    "plan_sha256": plan["plan_sha256"], "evidence_type": "PASES_OWNER_DECISION_V4"}
        args = SimpleNamespace(plan=Path("plan.json"), subject_file=None, root=ROOT)
        output = io.StringIO()

        def authorize_after_preflight(*_args, **kwargs):
            kwargs["source_validator"]()
            return decision

        with (
            patch("p_ases.cli.read_authorization_plan", return_value=plan),
            patch("p_ases.cli._validate_owner_authorization_source", return_value={"live": True}) as validate,
            patch("p_ases.cli.require_recorded_approval") as order,
            patch("p_ases.cli.authorize_operator_reported_plan",
                  side_effect=authorize_after_preflight) as authorize,
            contextlib.redirect_stdout(output),
        ):
            status = _owner_authorization_commit_command(
                args, "puchinya/ai-agent-workflow", ROOT, SimpleNamespace(),
            )
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(output.getvalue()), decision)
        validate.assert_called_once()
        self.assertEqual(authorize.call_args.args[2]["operation"], "OWNER_RECOVERY")

    def test_owner_recovery_source_revalidates_the_exact_live_recovery_plan(self):
        details = {"scope_sha256": "c" * 64}
        plan = {"operation": "OWNER_RECOVERY", "details": details}
        args = SimpleNamespace(root=ROOT)
        with patch("p_ases.owner_recovery.validate_recovery_details", return_value=details) as validate:
            result = _validate_owner_authorization_source(
                args, plan, "puchinya/ai-agent-workflow", SimpleNamespace(),
            )
        self.assertEqual(result, details)
        validate.assert_called_once()

    def test_owner_authorize_push_parser_requires_exact_rework_evidence(self):
        parsed = _parser().parse_args([
            "delivery", "owner-authorize-push", "--plan", "plan.json",
            "--session", "session.json", "--readiness", "readiness.json",
            "--feedback-snapshot", "feedback.json", "--repo", "puchinya/ai-agent-workflow",
            "--root", str(ROOT),
        ])
        self.assertEqual(parsed.verb, "owner-authorize-push")
        self.assertEqual(parsed.plan, Path("plan.json"))
        self.assertEqual(parsed.session, Path("session.json"))

    def test_bootstrap_push_is_one_exact_push_with_remote_readback(self):
        branch = "pases/issue-81-owner-authorization-cli"
        old_head, new_head = "a" * 40, "b" * 40
        with patch("p_ases.git.current_branch", return_value=branch), \
                patch("p_ases.git.head_sha40", return_value=new_head), \
                patch("p_ases.git.worktree_clean", return_value=True), \
                patch("p_ases.git.commit_parents_sha40", return_value=(old_head,)), \
                patch("p_ases.git.commit_parent_sha40", return_value=old_head), \
                patch("p_ases.git.is_ancestor", return_value=True), \
                patch("p_ases.git.remote_branch_sha", side_effect=(old_head, new_head)), \
                patch("p_ases.git.run_git") as run_git:
            performed = push_bootstrap_commit_exact(ROOT, branch, old_head, new_head)
        self.assertTrue(performed)
        run_git.assert_called_once_with(
            ROOT, "push", "origin", f"{new_head}:refs/heads/{branch}",
        )

    def test_bootstrap_push_ambiguous_response_is_read_only_after_one_push(self):
        branch = "pases/issue-81-owner-authorization-cli"
        old_head, new_head = "a" * 40, "b" * 40
        remote_read = Mock(side_effect=(old_head, GitError("readback unavailable")))
        push = Mock(side_effect=GitError("push response unavailable"))
        with patch("p_ases.git.current_branch", return_value=branch), \
                patch("p_ases.git.head_sha40", return_value=new_head), \
                patch("p_ases.git.worktree_clean", return_value=True), \
                patch("p_ases.git.commit_parents_sha40", return_value=(old_head,)), \
                patch("p_ases.git.commit_parent_sha40", return_value=old_head), \
                patch("p_ases.git.is_ancestor", return_value=True), \
                patch("p_ases.git.remote_branch_sha", remote_read), \
                patch("p_ases.git.run_git", push):
            with self.assertRaisesRegex(GitError, "no retry was attempted"):
                push_bootstrap_commit_exact(ROOT, branch, old_head, new_head)
        push.assert_called_once()
        self.assertEqual(remote_read.call_count, 2)

    def test_bootstrap_push_recovers_existing_exact_child_without_a_second_push(self):
        branch = "pases/issue-81-owner-authorization-cli"
        old_head, new_head = "a" * 40, "b" * 40
        with patch("p_ases.git.current_branch", return_value=branch), \
                patch("p_ases.git.head_sha40", return_value=new_head), \
                patch("p_ases.git.worktree_clean", return_value=True), \
                patch("p_ases.git.commit_parents_sha40", return_value=(old_head,)), \
                patch("p_ases.git.commit_parent_sha40", return_value=old_head), \
                patch("p_ases.git.is_ancestor", return_value=True), \
                patch("p_ases.git.remote_branch_sha", return_value=new_head), \
                patch("p_ases.git.run_git") as push:
            performed = push_bootstrap_commit_exact(ROOT, branch, old_head, new_head)
        self.assertFalse(performed)
        push.assert_not_called()

    def test_bootstrap_push_rejects_changed_remote_before_push(self):
        branch = "pases/issue-81-owner-authorization-cli"
        old_head, new_head = "a" * 40, "b" * 40
        with patch("p_ases.git.current_branch", return_value=branch), \
                patch("p_ases.git.head_sha40", return_value=new_head), \
                patch("p_ases.git.worktree_clean", return_value=True), \
                patch("p_ases.git.commit_parents_sha40", return_value=(old_head,)), \
                patch("p_ases.git.commit_parent_sha40", return_value=old_head), \
                patch("p_ases.git.is_ancestor", return_value=True), \
                patch("p_ases.git.remote_branch_sha", return_value="c" * 40), \
                patch("p_ases.git.run_git") as push:
            with self.assertRaisesRegex(GitError, "remote bootstrap branch changed"):
                push_bootstrap_commit_exact(ROOT, branch, old_head, new_head)
        push.assert_not_called()

    def test_owner_authorize_supersede_source_revalidates_ordinary_adc(self):
        raw = b"exact ADC bytes"
        plan = {
            "operation": "ADC_SUPERSEDE", "issue_number": 81, "target_issue_number": 81,
            "subject_sha256": hashlib.sha256(raw).hexdigest(),
            "details": {"predecessor_comment_id": 7240361510},
        }
        github = SimpleNamespace(repo="puchinya/ai-agent-workflow")
        with tempfile.TemporaryDirectory() as temp_dir:
            subject = Path(temp_dir) / "adc.md"
            subject.write_bytes(raw)
            args = SimpleNamespace(subject_file=subject)
            parsed = SimpleNamespace(issue_number=81)
            with patch("p_ases.cli.parse_adc", return_value=parsed), \
                    patch("p_ases.cli._validate_ordinary_adc_authorization_subject") as validate, \
                    patch("p_ases.cli._verify_adc_candidate_preflight_binding") as preflight:
                _validate_owner_authorization_source(
                    args, plan, "puchinya/ai-agent-workflow", github,
                )
        validate.assert_called_once_with(github, plan, raw)
        preflight.assert_called_once()

    # Each place that opens the administrator login: the function, then the conditions around the call.
    ADMIN_LOGINS = {
        ("consumer-activation-admin-plan", "consumer-activation-admin-apply"): 1,
        ("consumer-activation-preflight",): 1,
        ("consumer-activation-ruleset-plan",): 1,
        ("consumer-activation-ruleset-apply", "noop"): 1,
        ("consumer-activation-setup", "activation_skip_requires_admin"): 1,
        ("consumer-activation-setup", "activation_setup_requires_admin"): 1,
        ("consumer-activation-verify", "activation_pr_requires_admin"): 1,
        ("_perform_authorized_merge", 57, "activation_pr_requires_admin"): 1,
        ("finalize", 63, 64, "schema_version", 2): 1,
    }

    @staticmethod
    def admin_logins(source):
        """Return the enclosing function or command of each login, with the words of its conditions."""
        found = []

        def words(node):
            names = [item.value if isinstance(item, ast.Constant) else item.attr if isinstance(item, ast.Attribute)
                     else item.id for item in ast.walk(node)
                     if isinstance(item, (ast.Constant, ast.Attribute, ast.Name))]
            return [name for name in names if isinstance(name, (str, int)) and not isinstance(name, bool)]

        def visit(node, function, conditions):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                function, conditions = node.name, []
            if (isinstance(node, ast.Call)
                    and "temporary_admin_client" in (getattr(node.func, "id", ""), getattr(node.func, "attr", ""))):
                found.append((function, tuple(conditions)))
            for name, value in ast.iter_fields(node):
                inner = conditions + words(node.test) if isinstance(node, ast.If) and name == "body" else conditions
                for child in value if isinstance(value, list) else [value]:
                    if isinstance(child, ast.AST):
                        visit(child, function, inner)

        visit(ast.parse(source), None, [])
        return found

    @staticmethod
    def admin_login_uses(source):
        """Name each use of the login in one module: its definition, its import, a direct call, or another use."""
        name, tree = "temporary_admin_client", ast.parse(source)
        called = {id(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}
        uses = []
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == name:
                uses.append("definition")
            elif isinstance(node, ast.alias) and name in (node.name, node.asname):
                uses.append("other" if node.asname else "import")
            elif isinstance(node, ast.Name) and node.id == name:
                uses.append("call" if id(node) in called else "other")
            elif (isinstance(node, ast.Attribute) and node.attr == name
                  or isinstance(node, ast.Constant) and isinstance(node.value, str) and name in node.value):
                uses.append("other")
        return sorted(uses, key=["definition", "import", "call", "other"].index)

    def listed_logins(self, logins):
        """Count the logins of each listed operation, and return the logins outside the list."""
        counts, outside = dict.fromkeys(self.ADMIN_LOGINS, 0), []
        for function, conditions in logins:
            present = {function, *conditions}
            operations = [key for key in self.ADMIN_LOGINS if set(key) <= present]
            if len(operations) == 1:
                counts[operations[0]] += 1
            else:
                outside.append((function, conditions))
        return counts, outside

    def test_every_admin_login_is_in_the_list_of_the_specification(self):
        runtime = ROOT / "runtime/p_ases"
        sources = {path.name: path.read_text(encoding="utf-8") for path in sorted(runtime.glob("*.py"))}
        # Any other use of the name could start a login that the list does not show.
        self.assertEqual({name: uses for name, source in sources.items() if (uses := self.admin_login_uses(source))},
                         {"admin_auth.py": ["definition"], "cli.py": ["import"] + ["call"] * 9})
        for added in ("login = temporary_admin_client\nlogin(repository)",
                      "functools.partial(temporary_admin_client, repository)()",
                      'getattr(admin_auth, "temporary_admin_client")(repository)',
                      "admin_auth.temporary_admin_client(repository)",
                      "from .admin_auth import temporary_admin_client as login"):
            with self.subTest(added=added):
                self.assertNotEqual(self.admin_login_uses(sources["cli.py"] + "\n" + added + "\n"),
                                    ["import"] + ["call"] * 9)
        users = [name for name, source in sources.items() if self.admin_logins(source)]
        self.assertEqual(users, ["cli.py"])
        logins = self.admin_logins(sources["cli.py"])
        self.assertEqual(len(logins), 9)
        self.assertEqual(self.listed_logins(logins), (self.ADMIN_LOGINS, []))

        specification = (ROOT / "docs/specs/workflow-spec.md").read_text(encoding="utf-8")
        section = specification.split('<a id="req-f01-206"></a>', 1)[1].split('<a id="req-f01-', 2)[1]
        rows = [line.split("|")[1] for line in section.splitlines() if line.startswith("| ")][1:]
        commands = {word for key in self.ADMIN_LOGINS for word in key
                    if isinstance(word, str) and word.startswith("consumer-activation-")}
        self.assertEqual(set(re.findall(r"`delivery (consumer-activation-[a-z-]+)`", " ".join(rows))), commands)
        self.assertEqual(sum("`delivery finalize`" in row for row in rows), 1)
        self.assertEqual(sum("`execute_chat_confirmed_authorization`" in row for row in rows), 1)
        self.assertEqual(len(rows), 7)

        added = sources["cli.py"] + "\n\ndef another(repository):\n    with temporary_admin_client(repository):\n        pass\n"
        self.assertEqual(self.listed_logins(self.admin_logins(added))[1], [("another", ())])
        second = sources["cli.py"].replace(
            "                        result = ruleset_preflight(root, admin)\n",
            "                        result = ruleset_preflight(root, admin)\n"
            "                    with temporary_admin_client(repository) as admin:\n                        pass\n")
        self.assertNotEqual(self.listed_logins(self.admin_logins(second)), (self.ADMIN_LOGINS, []))

    def test_setup_without_ruleset_logs_in_only_after_a_denied_write(self):
        fake_github = SimpleNamespace(repo="puchinya/ai-agent-workflow")
        for required in (True, False):
            with self.subTest(required=required), \
                    patch("p_ases.cli._runtime_root", return_value=ROOT), \
                    patch("p_ases.cli.discover_repository", return_value="puchinya/ai-agent-workflow"), \
                    patch("p_ases.cli.GitHub", return_value=fake_github), \
                    patch("p_ases.cli.activation_skip_requires_admin", return_value=required), \
                    patch("p_ases.cli.temporary_admin_client",
                          return_value=contextlib.nullcontext(fake_github)) as login, \
                    patch("p_ases.cli.setup_consumer_activation", return_value={"status": "ACTIVE"}), \
                    patch("p_ases.cli._json"):
                status = main(["delivery", "consumer-activation-setup", "--skip-ruleset", "--repo",
                               "puchinya/ai-agent-workflow", "--root", str(ROOT)])
                self.assertEqual((status, login.called), (0, required))

    def test_the_merge_logs_in_only_for_a_v2_setup_pull_request(self):
        from p_ases.cli import _perform_authorized_merge

        repository = "puchinya/ai-agent-workflow"
        github = SimpleNamespace(repo=repository)
        cases = ((57, True, None, True), (57, False, None, False), (63, True, None, False),
                 (57, True, "PASES_CONSUMER_ACTIVATION_SKIP_MERGE_SCOPE_V1", False),
                 (57, True, "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1", False))
        for issue, v2_setup, schema, expected in cases:
            plan = {"plan_sha256": "f" * 64, "repository": repository, "target_issue_number": issue,
                    "pr_number": 72, "pr_head_sha40": "c" * 40, "details": {"schema": schema}}
            exception = schema == "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1"
            decision = {"status": "AUTHORIZED", "operation": "PR_MERGE", "chat_signature": False,
                        "evidence_type": "PASES_OWNER_DECISION_V4" if exception else "PASES_OWNER_DECISION_V3",
                        "evidence_channel": "operator_reported_cli_v1" if exception else "chat_confirmed_gh_v1",
                        "owner_decision_comment_id": 123}
            with self.subTest(issue=issue, v2_setup=v2_setup, schema=schema), \
                    tempfile.TemporaryDirectory() as temporary, \
                    patch("p_ases.cli.activation_pr_requires_admin", return_value=v2_setup), \
                    patch("p_ases.cli.temporary_admin_client",
                          return_value=contextlib.nullcontext(github)) as login, \
                    patch("p_ases.cli._owner_merge_gate", side_effect=CLIError("stop after the login")):
                with self.assertRaisesRegex(CLIError, "stop after the login"):
                    _perform_authorized_merge(object(), Path(temporary), github, plan, decision)
                self.assertEqual(login.called, expected)

    def test_ruleset_apply_logs_in_only_to_verify_an_unchanged_ruleset(self):
        fake_github = SimpleNamespace(repo="puchinya/ai-agent-workflow")
        policy = {"ruleset_id": 1, "applied_record_id": 2, "effective_policy_sha256": "b" * 64}
        for operation, expected in (("noop", (0, True)), ("update", (2, False))):
            plan = {"plan_sha256": "a" * 64, "diff": {"operation": operation}}
            with self.subTest(operation=operation), \
                    patch("p_ases.cli._runtime_root", return_value=ROOT), \
                    patch("p_ases.cli.discover_repository", return_value="puchinya/ai-agent-workflow"), \
                    patch("p_ases.cli.GitHub", return_value=fake_github), \
                    patch("p_ases.cli._ruleset_operation_plan", return_value=(plan, None)), \
                    patch("p_ases.cli.temporary_admin_client",
                          return_value=contextlib.nullcontext(fake_github)) as login, \
                    patch("p_ases.cli._verify_ruleset_noop", return_value=policy), \
                    patch("p_ases.cli._json"):
                status = main(["delivery", "consumer-activation-ruleset-apply", "--plan", "/tmp/plan.json",
                               "--repo", "puchinya/ai-agent-workflow", "--root", str(ROOT)])
                self.assertEqual((status, login.called), expected)

    def test_activation_setup_pending_stage_is_not_a_success_exit_code(self):
        fake_github = SimpleNamespace(repo="puchinya/ai-agent-workflow")
        pending = {"status": "PENDING_APPROVAL", "stage": "AWAIT_OWNER_POLICY_DECISION",
                   "plan_sha256": "a" * 64}
        with patch("p_ases.cli._runtime_root", return_value=ROOT), \
                patch("p_ases.cli.discover_repository", return_value="puchinya/ai-agent-workflow"), \
                patch("p_ases.cli.GitHub", return_value=fake_github), \
                patch("p_ases.cli.activation_setup_requires_admin", return_value=True), \
                patch("p_ases.cli.temporary_admin_client", return_value=contextlib.nullcontext(fake_github)), \
                patch("p_ases.cli.setup_consumer_activation", return_value=pending), \
                patch("p_ases.cli._json") as emit:
            status = main(["delivery", "consumer-activation-setup", "--repo",
                           "puchinya/ai-agent-workflow", "--root", str(ROOT)])
        self.assertEqual(status, 2)
        self.assertEqual(emit.call_args.args[0], pending)

    def test_v1_activation_setup_uses_ordinary_client_without_opening_admin_session(self):
        fake_github = SimpleNamespace(repo="owner/consumer")
        pending = {"status": "SETUP_PENDING"}
        with tempfile.TemporaryDirectory() as temporary, \
                patch("p_ases.cli._runtime_root", return_value=Path(temporary)), \
                patch("p_ases.cli.discover_repository", return_value="owner/consumer"), \
                patch("p_ases.cli.GitHub", return_value=fake_github), \
                patch("p_ases.cli.activation_setup_requires_admin", return_value=False), \
                patch("p_ases.cli.temporary_admin_client", side_effect=AssertionError("V1 opened Admin")), \
                patch("p_ases.cli.setup_consumer_activation", return_value=pending) as setup, \
                patch("p_ases.cli._json"):
            status = main(["delivery", "consumer-activation-setup", "--repo", "owner/consumer",
                           "--root", temporary])
        self.assertEqual(status, 2)
        setup.assert_called_once_with(Path(temporary), fake_github)

    def test_v2_activation_verify_keeps_journal_writes_on_ordinary_client(self):
        ordinary = SimpleNamespace(repo="puchinya/ai-agent-workflow")
        admin = SimpleNamespace(repo="puchinya/ai-agent-workflow")
        record = SimpleNamespace(
            activation_issue_number=57, activated_at="2026-11-14T00:00:00Z", sha256="a" * 64,
            review_mode="solo_owner", required_check_runs=(object(),), schema_version=2,
        )
        def admin_context(_repository):
            return contextlib.nullcontext(admin)

        with tempfile.TemporaryDirectory() as temporary, \
                patch("p_ases.cli._runtime_root", return_value=Path(temporary)), \
                patch("p_ases.cli.discover_repository", return_value="puchinya/ai-agent-workflow"), \
                patch("p_ases.cli.GitHub", return_value=ordinary), \
                patch("p_ases.cli.activation_pr_requires_admin", return_value=True), \
                patch("p_ases.cli.temporary_admin_client", side_effect=admin_context), \
                patch("p_ases.cli.verify_and_record_activation", return_value=(record, 900)) as verify, \
                patch("p_ases.cli._json"):
            status = main(["delivery", "consumer-activation-verify", "82", "--repo",
                           "puchinya/ai-agent-workflow", "--root", temporary])
        self.assertEqual(status, 0)
        verify.assert_called_once_with(ordinary, 82, root=Path(temporary), policy_github=admin)

    def test_v1_activation_verify_uses_ordinary_client_without_admin_session(self):
        ordinary = SimpleNamespace(repo="owner/consumer")
        record = SimpleNamespace(
            activation_issue_number=71, activated_at="2026-11-14T00:00:00Z", sha256="b" * 64,
            review_mode="external_reviewer", required_check_runs=(object(),), schema_version=1,
        )
        with tempfile.TemporaryDirectory() as temporary, \
                patch("p_ases.cli._runtime_root", return_value=Path(temporary)), \
                patch("p_ases.cli.discover_repository", return_value="owner/consumer"), \
                patch("p_ases.cli.GitHub", return_value=ordinary), \
                patch("p_ases.cli.activation_pr_requires_admin", return_value=False), \
                patch("p_ases.cli.temporary_admin_client", side_effect=AssertionError("V1 opened Admin")), \
                patch("p_ases.cli.verify_and_record_activation", return_value=(record, 901)) as verify, \
                patch("p_ases.cli._json"):
            status = main(["delivery", "consumer-activation-verify", "82", "--repo", "owner/consumer",
                           "--root", temporary])
        self.assertEqual(status, 0)
        verify.assert_called_once_with(ordinary, 82, root=Path(temporary))

    def test_finalize_opens_admin_only_for_verified_v2_activation_history(self):
        ordinary = SimpleNamespace(repo="puchinya/ai-agent-workflow")
        ordinary.pull_request = lambda _number: {
            "state": "closed", "merged": True, "body": "Implementation delivered.\n\nRefs #63",
        }
        admin = SimpleNamespace(repo="puchinya/ai-agent-workflow")
        v1 = [(SimpleNamespace(schema_version=1), 100)]
        v2 = [(SimpleNamespace(schema_version=2), 200)]
        for history, expect_admin in ((v1, False), (v2, True)):
            with self.subTest(expect_admin=expect_admin), tempfile.TemporaryDirectory() as temporary:
                admin_context = contextlib.nullcontext(admin)
                with patch("p_ases.cli._runtime_root", return_value=Path(temporary)), \
                        patch("p_ases.cli.discover_repository", return_value="puchinya/ai-agent-workflow"), \
                        patch("p_ases.cli.GitHub", return_value=ordinary), \
                        patch("p_ases.cli.read_consumer_activation_history", return_value=history) as read_history, \
                        patch("p_ases.cli.temporary_admin_client", return_value=admin_context) as open_admin, \
                        patch("p_ases.cli._delivery_finalize", return_value=0) as finalize:
                    status = main(["delivery", "finalize", "63", "64", "--repo",
                                   "puchinya/ai-agent-workflow", "--root", temporary])
                self.assertEqual(status, 0)
                read_history.assert_called_once_with(ordinary, "puchinya/ai-agent-workflow", 57)
                self.assertEqual(open_admin.called, expect_admin)
                if expect_admin:
                    self.assertIs(finalize.call_args.kwargs["policy_github"], admin)
                else:
                    self.assertNotIn("policy_github", finalize.call_args.kwargs)

    def test_issue63_activation_proof_separates_historical_and_current_policy_readers(self):
        repository = "puchinya/ai-agent-workflow"
        main_sha = "c" * 40
        profile_bytes = b'{"activation":{"issue_number":57},"final_delivery":{"review_mode":"solo_owner"}}\n'
        policy_evidence = {
            "ruleset_id": 7, "effective_policy_sha256": "d" * 64, "applied_record_id": 499,
        }
        ordinary = SimpleNamespace(
            repo=repository,
            repository_metadata=lambda: {"default_branch": "main"},
            branch=lambda _branch: {"commit": {"sha": main_sha}},
            regular_content_at_ref=lambda _path, _ref: profile_bytes,
        )
        admin = SimpleNamespace(repo=repository)
        profile = SimpleNamespace(
            activation_issue_number=57, final_delivery_review_mode="solo_owner",
            required_checks=(("ci", 15368),),
            required_check_policy=lambda: SimpleNamespace(sha256="e" * 64),
        )
        record = SimpleNamespace(
            schema_version=2, activation_issue_number=57, repository=repository,
            review_mode="solo_owner", ruleset_id=7, branch_policy_sha256="d" * 64,
            ruleset_applied_record_id=499, adc_sha256="a" * 64, adc_comment_id=600,
            activation_profile_sha256=hashlib.sha256(profile_bytes).hexdigest(),
            activated_at="2026-11-14T00:00:00Z", payload=lambda: {"schema": "PASES_CONSUMER_ACTIVATION_V2"},
        )
        adc = SimpleNamespace(pointer=SimpleNamespace(
            state="approved", sha256="a" * 64, comment_id=600,
        ))
        with tempfile.TemporaryDirectory() as temporary, \
                patch("p_ases.cli.read_consumer_activation_history",
                      return_value=[(record, 601)]) as read_history, \
                patch("p_ases.cli.load_profile", return_value=profile), \
                patch("p_ases.cli.current_branch", return_value="main"), \
                patch("p_ases.cli.worktree_clean", return_value=True), \
                patch("p_ases.cli.head_sha40", return_value=main_sha), \
                patch("p_ases.cli.verify_adc", return_value=adc), \
                patch("p_ases.cli.require_local_activation_execution"), \
                patch("p_ases.cli.require_isolated_device_admin_client") as require_admin, \
                patch("p_ases.cli.read_verified_managed_policy", return_value=policy_evidence) as read_policy:
            result = _activation_v2_proof(
                Path(temporary), ordinary, repository, policy_github=admin,
            )
        self.assertEqual(result["status"], "ACTIVE")
        read_history.assert_called_once_with(ordinary, repository, 57)
        require_admin.assert_called_once_with(admin)
        self.assertEqual(read_policy.call_count, 2)
        self.assertTrue(all(call.args[0] is admin for call in read_policy.call_args_list))

    def test_advance_cli_excludes_readiness_approval_and_close_targets(self):
        self.assertNotIn("user-review", CLI_ADVANCE_TARGETS)
        self.assertNotIn("closed", CLI_ADVANCE_TARGETS)
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
            _parser().parse_args([
                "issue", "advance", "1", "closed", "--kind", "child", "--repo", "octo/repo",
            ])
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("invalid choice", stderr.getvalue())

    def test_advance_help_documents_later_evidence_and_github_readback(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout), self.assertRaises(SystemExit) as raised:
            _parser().parse_args(["issue", "advance", "--help"])
        self.assertEqual(raised.exception.code, 0)
        help_text = stdout.getvalue()
        self.assertIn("Review Readiness", help_text)
        self.assertIn("Issues #30 and #31", help_text)
        self.assertNotIn("closed", help_text)

    def test_phase_evidence_route_and_advance_require_explicit_receipt_reference(self):
        rebaseline = _parser().parse_args([
            "issue", "phase-rebaseline", "63", "--repo", "puchinya/ai-agent-workflow",
        ])
        self.assertEqual((rebaseline.namespace, rebaseline.verb, rebaseline.issue),
                         ("issue", "phase-rebaseline", 63))
        evidence = _parser().parse_args([
            "issue", "phase-evidence", "12", "requirements", "specification",
            "--repo", "octo/repo", "--root", str(ROOT),
        ])
        self.assertEqual((evidence.namespace, evidence.verb, evidence.issue),
                         ("issue", "phase-evidence", 12))
        advance = _parser().parse_args([
            "issue", "advance", "12", "specification", "--kind", "child",
            "--phase-evidence-comment-id", "99", "--root", str(ROOT), "--repo", "octo/repo",
        ])
        self.assertEqual((advance.phase_evidence_comment_id, advance.root), (99, ROOT))
        restart = _parser().parse_args([
            "issue", "phase-restart", "72", "--repo", "puchinya/ai-agent-workflow", "--root", str(ROOT),
        ])
        self.assertEqual((restart.namespace, restart.verb, restart.issue), ("issue", "phase-restart", 72))
        rework = _parser().parse_args([
            "issue", "phase-rework", "71", "--repo", "puchinya/ai-agent-workflow",
            "--root", str(ROOT), "--plan", "plan.json", "--verification", "verification.json",
            "--acceptance", "acceptance.json", "--self-audit", "self-audit.json",
            "--independent-review", "independent-review.json",
        ])
        self.assertEqual((rework.namespace, rework.verb, rework.issue), ("issue", "phase-rework", 71))
        self.assertEqual(rework.independent_review, Path("independent-review.json"))

    def test_phase_restart_cli_dispatches_to_generic_authorized_route(self):
        expected = {"status": "APPLIED", "issue": 72, "label_write_count": 1}
        github = SimpleNamespace(repo="puchinya/ai-agent-workflow")
        with patch("p_ases.cli._repo_root", return_value=ROOT), \
                patch("p_ases.cli.discover_repository", return_value=github.repo), \
                patch("p_ases.cli.GitHub", return_value=github) as make_github, \
                patch("p_ases.cli.restart_issue_phase", return_value=expected) as restart, \
                patch("p_ases.cli._json") as emit:
            status = main([
                "issue", "phase-restart", "72", "--repo", github.repo, "--root", str(ROOT),
            ])
        self.assertEqual(status, 0)
        restart.assert_called_once_with(github, ROOT.resolve(), 72)
        make_github.assert_called_once_with(github.repo)
        emit.assert_called_once_with(expected)

    def test_phase_rebaseline_compatibility_command_uses_generic_restart(self):
        github = SimpleNamespace(repo="owner/repo")
        for issue_number in (63, 128):
            expected = {"status": "NOOP", "issue": issue_number, "writes_performed": 0}
            with self.subTest(issue=issue_number), \
                    patch("p_ases.cli._repo_root", return_value=ROOT), \
                    patch("p_ases.cli.discover_repository", return_value=github.repo), \
                    patch("p_ases.cli.GitHub", return_value=github), \
                    patch("p_ases.cli.restart_issue_phase", return_value=expected) as restart, \
                    patch("p_ases.cli._json") as emit:
                result = main([
                    "issue", "phase-rebaseline", str(issue_number), "--repo", github.repo,
                ])
                self.assertEqual(result, 0)
                restart.assert_called_once_with(github, ROOT.resolve(), issue_number)
                emit.assert_called_once_with(expected)

    def test_generic_epoch_reset_cli_routes_without_issue_allowlist(self):
        expected = {"status": "NOOP", "issue": 128, "writes_performed": 0}
        github = SimpleNamespace(repo="owner/repo")
        for verb in ("epoch-reset", "phase-epoch-rebaseline"):
            with self.subTest(verb=verb), \
                    patch("p_ases.cli._repo_root", return_value=ROOT), \
                    patch("p_ases.cli.discover_repository", return_value=github.repo), \
                    patch("p_ases.cli.GitHub", return_value=github), \
                    patch("p_ases.cli.reset_execution_epoch", return_value=expected) as reset, \
                    patch("p_ases.cli._json") as emit:
                status = main([
                    "issue", verb, "128", "--repo", github.repo, "--root", str(ROOT),
                ])
                self.assertEqual(status, 0)
                reset.assert_called_once_with(github, ROOT.resolve(), 128)
                emit.assert_called_once_with(expected)

    def test_phase_rework_cli_dispatches_to_generic_current_adc_route(self):
        expected = {"status": "NOOP", "issue": 128, "writes_performed": 0}
        github = SimpleNamespace(repo="owner/repo")
        with patch("p_ases.cli._repo_root", return_value=ROOT), \
                patch("p_ases.cli.discover_repository", return_value=github.repo), \
                patch("p_ases.cli.GitHub", return_value=github) as make_github, \
                patch("p_ases.cli.apply_phase_rework", return_value=expected) as rework, \
                patch("p_ases.cli._json") as emit:
            status = main([
                "issue", "phase-rework", "128", "--repo", github.repo, "--root", str(ROOT),
            ])
        self.assertEqual(status, 0)
        rework.assert_called_once_with(github, ROOT.resolve(), 128, readiness_factory=None)
        make_github.assert_called_once_with(github.repo)
        emit.assert_called_once_with(expected)

    def test_phase_refresh_ready_cli_is_generic_and_reports_current_receipt(self):
        args = _parser().parse_args([
            "issue", "phase-refresh-ready", "40", "--repo", "octo/repo", "--root", str(ROOT),
        ])
        self.assertEqual((args.namespace, args.verb, args.issue), ("issue", "phase-refresh-ready", 40))
        receipt = SimpleNamespace(payload={
            "schema": "PASES_PHASE_READY_REFRESH_V1",
            "phase": "ready",
            "commit_sha40": "a" * 40,
            "ready_decision_comment_id": 90,
            "predecessor_comment_id": 90,
        })
        output = {}
        with patch("p_ases.cli._repo_root", return_value=ROOT), \
                patch("p_ases.cli.GitHub", return_value=SimpleNamespace(repo="octo/repo")), \
                patch("p_ases.cli.refresh_ready_phase_evidence", return_value=(101, receipt, "REFRESHED")) as refresh, \
                patch("p_ases.cli._json", side_effect=lambda value: output.update(value)):
            result = main([
                "issue", "phase-refresh-ready", "40", "--repo", "octo/repo", "--root", str(ROOT),
            ])
        self.assertEqual(result, 0)
        self.assertEqual(output, {
            "status": "REFRESHED", "issue": 40, "comment_id": 101,
            "schema": "PASES_PHASE_READY_REFRESH_V1", "phase": "ready",
            "commit_sha40": "a" * 40, "ready_decision_comment_id": 90,
            "predecessor_comment_id": 90,
        })
        refresh.assert_called_once()

    def test_approved_adc_publish_does_not_implicitly_transition_phase(self):
        pointer = SimpleNamespace(comment_id=6228771810, sha256="a" * 64,
                                  byte_length=7, state="approved")
        predecessor = SimpleNamespace(comment_id=6228771805, sha256="b" * 64,
                                      byte_length=7, state="approved")
        decision = SimpleNamespace(comment_id=8123)
        github = SimpleNamespace(
            repo="puchinya/ai-agent-workflow",
            repository_metadata=lambda: {
                "id": 1401910271, "full_name": "puchinya/ai-agent-workflow",
                "owner": {"id": 3744776, "type": "User"},
            },
        )
        output = io.StringIO()
        with patch("p_ases.cli.GitHub", return_value=github), \
                patch("p_ases.cli.parse_adc", return_value=SimpleNamespace(sha256="a" * 64)), \
                patch("p_ases.cli.read_verified_owner_decision", return_value=decision) as read_decision, \
                patch("p_ases.cli.verify_adc", return_value=SimpleNamespace(pointer=predecessor)), \
                patch("p_ases.cli.publish_adc", return_value=pointer) as publish, \
                patch("p_ases.cli.restart_issue_phase", side_effect=AssertionError(
                    "phase mutation must be explicit")) as rebaseline, \
                contextlib.redirect_stdout(output):
            status = main([
                "adc", "publish", "63", str(Path(__file__)),
                "--repo", "puchinya/ai-agent-workflow", "--state", "approved", "--supersede",
                "--approval-comment-id", str(decision.comment_id),
            ])
        self.assertEqual(status, 0)
        self.assertNotIn('"phase_rebaseline"', output.getvalue())
        read_decision.assert_called_once_with(
            github, issue_number=63, owner_id=3744776,
                operation="ADC_SUPERSEDE", subject_sha256="a" * 64,
                repository_id=1401910271,
        )
        publish.assert_called_once()
        self.assertIs(publish.call_args.kwargs["expected_current"], predecessor)
        rebaseline.assert_not_called()

    def test_adc_supersede_approval_is_enforced_for_other_issue_numbers(self):
        issue_number = 128
        pointer = SimpleNamespace(comment_id=200, sha256="a" * 64,
                                  byte_length=7, state="approved")
        previous = SimpleNamespace(comment_id=199, sha256="b" * 64,
                                   byte_length=7, state="approved")
        github = SimpleNamespace(
            repo="puchinya/ai-agent-workflow",
            repository_metadata=lambda: {
                "id": 1401910271, "full_name": "puchinya/ai-agent-workflow",
                "owner": {"id": 3744776, "type": "User"},
            },
        )
        decisions = SimpleNamespace(comment_id=1234)
        with patch("p_ases.cli.GitHub", return_value=github), \
                patch("p_ases.cli.candidate_preflight", return_value={"status": "PASS"}) as preflight, \
                patch("p_ases.cli.parse_adc", return_value=SimpleNamespace(sha256="a" * 64)), \
                patch("p_ases.cli.read_verified_owner_decision", return_value=decisions) as authorization, \
                patch("p_ases.cli.verify_adc", return_value=SimpleNamespace(pointer=previous)), \
                patch("p_ases.cli.publish_adc", return_value=pointer) as publisher, \
                contextlib.redirect_stdout(io.StringIO()):
            status = main([
                "adc", "publish", str(issue_number), str(Path(__file__)),
                "--repo", "puchinya/ai-agent-workflow", "--state", "approved",
                "--supersede", "--approval-comment-id", str(decisions.comment_id),
            ])
        self.assertEqual(status, 0)
        preflight.assert_called_once()
        self.assertEqual(authorization.call_args.kwargs["issue_number"], issue_number)
        self.assertEqual(publisher.call_args.args[1], issue_number)

    def test_an_approved_adc_of_an_ordinary_issue_needs_its_owner_decision(self):
        github = SimpleNamespace(
            repo="puchinya/ai-agent-workflow",
            issue=lambda _number: {**native_issue(kind), "labels": [{"name": f"kind:{kind}"}] if labeled else []},
            repository_metadata=lambda: {
                "id": 1401910271, "full_name": "puchinya/ai-agent-workflow",
                "owner": {"id": 3744776, "type": "User"},
            },
        )
        pointer = SimpleNamespace(comment_id=200, sha256="a" * 64, byte_length=7, state="approved")
        missing = OwnerDecisionError("missing exact owner operation/subject")
        found = SimpleNamespace(comment_id=1234)
        for labeled, (kind, state, extra, decision, status, published) in itertools.product((True, False), (
                ("single", "approved", [], missing, 2, False),
                ("child", "approved", [], missing, 2, False),
                ("single", "approved", ["--approval-comment-id", "9"], found, 2, False),
                ("single", "approved", ["--approval-comment-id", "1234"], found, 0, True),
                ("single", "approved", [], found, 0, True),
                ("single", "draft", [], missing, 0, True),
                ("parent", "approved", [], missing, 0, True))):
            with self.subTest(labeled=labeled, kind=kind, state=state, extra=extra, status=status), \
                    patch("p_ases.cli.GitHub", return_value=github), \
                    patch("p_ases.cli.candidate_preflight", return_value={"status": "PASS"}), \
                    patch("p_ases.cli.parse_adc", return_value=SimpleNamespace(sha256="a" * 64)), \
                    patch("p_ases.cli.read_verified_owner_decision", side_effect=[decision]) as read, \
                    patch("p_ases.cli.publish_adc", return_value=pointer) as publisher, \
                    contextlib.redirect_stdout(io.StringIO()) as output, \
                    contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(status, main([
                    "adc", "publish", "128", str(Path(__file__)), "--repo", "puchinya/ai-agent-workflow",
                    "--state", state, *extra]))
                self.assertEqual(published, publisher.called)
                if decision is missing and not published:
                    self.assertEqual("PENDING_APPROVAL", json.loads(output.getvalue())["status"])
                if read.called:
                    self.assertEqual(("ADC_APPROVE", "a" * 64), (
                        read.call_args.kwargs["operation"], read.call_args.kwargs["subject_sha256"]))
                    self.assertIsNone(publisher.call_args and publisher.call_args.kwargs["expected_current"])

    def test_a_wrong_kind_label_never_hides_that_an_owner_decision_is_needed(self):
        single, parent = native_issue("single"), native_issue("parent")
        unknown = {key: value for key, value in single.items() if key != "sub_issues_summary"}
        for row, labels, reason in (
                (single, ["kind:single", "kind:parent"], "remove the contradicting or duplicate labels: kind:parent, kind:single"),
                (single, ["kind:singel"], "remove the contradicting or duplicate labels: kind:singel"),
                (single, ["kind:parent"], "remove the contradicting or duplicate labels: kind:parent"),
                (parent, ["kind:single"], "remove the contradicting or duplicate labels: kind:single"),
                (unknown, [], "kind is undecided"), (unknown, ["kind:parent"], "kind is undecided"),
                ({**native_issue("child"), "sub_issues_summary": {"total": 1}}, [], "has a parent and Sub-issues")):
            github = SimpleNamespace(repo="puchinya/ai-agent-workflow", issue=lambda _number: {
                **row, "labels": [{"name": name} for name in labels]})
            with self.subTest(labels=labels, reason=reason), \
                    patch("p_ases.cli.GitHub", return_value=github), \
                    patch("p_ases.cli.candidate_preflight", return_value={"status": "PASS"}), \
                    patch("p_ases.cli.publish_adc", side_effect=AssertionError("published")), \
                    contextlib.redirect_stdout(io.StringIO()) as output, \
                    contextlib.redirect_stderr(io.StringIO()) as errors:
                self.assertEqual(2, main(["adc", "publish", "128", str(Path(__file__)), "--repo",
                                          "puchinya/ai-agent-workflow", "--state", "approved"]))
                self.assertIn(reason, output.getvalue() + errors.getvalue())

    def test_the_special_issues_keep_their_own_publication_route(self):
        pointer = SimpleNamespace(comment_id=200, sha256="a" * 64, byte_length=7, state="approved")
        for repository, number, published in (("puchinya/ai-agent-workflow", 57, True),
                                              ("puchinya/ai-agent-workflow", 63, True),
                                              ("puchinya/ai-agent-workflow", 26, True),
                                              ("puchinya/ai-agent-workflow", 128, False),
                                              ("octo/repo", 57, False)):
            github = SimpleNamespace(repo=repository, issue=lambda _number: {"labels": []})
            with self.subTest(repository=repository, number=number), \
                    patch("p_ases.cli.GitHub", return_value=github), \
                    patch("p_ases.cli.candidate_preflight", return_value={"status": "PASS"}), \
                    patch("p_ases.cli.publish_adc", return_value=pointer) as publisher, \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(0 if published else 2, main([
                    "adc", "publish", str(number), str(Path(__file__)), "--repo", repository,
                    "--state", "approved"]))
                self.assertEqual(published, publisher.called)

    def test_guard_commands_report_the_hooks_and_the_exit_status(self):
        for verb, status, expected in (("install", "INSTALLED", 0), ("install", "INCOMPLETE", 2),
                                       ("status", "NOT_INSTALLED", 0), ("uninstall", "NOT_INSTALLED", 0)):
            with self.subTest(verb=verb, status=status), \
                    patch(f"p_ases.cli.{'guard_status' if verb == 'status' else verb + '_guard'}",
                          return_value={"status": status}) as action, \
                    patch("p_ases.cli.GitHub", side_effect=AssertionError("GitHub is not used")), \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(expected, main(["project", "guard", verb, "--root", str(ROOT)]))
                self.assertEqual({"status": status}, json.loads(output.getvalue()))
                action.assert_called_once_with(ROOT)

    def test_a_failed_scope_snapshot_is_reported_and_changes_no_result(self):
        plan = ["issue", "scope-record", "prepare", "1", "--plan", "plan.json", "--root", str(ROOT),
                "--repo", "octo/repo"]
        done = ["issue", "scope-record", "finalize", "1", "--plan-comment-id", "9", "--root", str(ROOT),
                "--repo", "octo/repo"]
        for command, name, result in ((plan, "prepare_scope_record", "PREPARED"),
                                      (done, "finalize_scope_record", "FINALIZED")):
            for failure in (None, ValueError("no space")):
                def writer(*_args, observer, **_kwargs):
                    observer("adc", "binding", "history")
                    return {"status": result}

                with self.subTest(name, failure=failure), \
                        patch(f"p_ases.cli.{name}", side_effect=writer), \
                        patch("p_ases.cli.GitHub", return_value=SimpleNamespace(repo="octo/repo")), \
                        patch("p_ases.cli.operation_client", side_effect=lambda client: client), \
                        patch("p_ases.cli.refresh_snapshot", side_effect=[failure]) as refresh, \
                        contextlib.redirect_stdout(io.StringIO()) as output:
                    self.assertEqual(0, main(command))
                    self.assertEqual(("adc", "binding", "history"), refresh.call_args.args[2:])
                    snapshot = json.loads(output.getvalue())["scope_snapshot"]
                    self.assertEqual({"status": "WRITTEN"} if failure is None else
                                     {"status": "NOT_WRITTEN", "reason": "no space"}, snapshot)

    def test_owner_authorize_confirm_needs_an_interactive_terminal(self):
        plan = {"operation": "ADC_APPROVE", "issue_number": 82, "repository": "puchinya/ai-agent-workflow",
                "source_head_sha40": "d" * 40, "pr_number": None, "subject_sha256": "a" * 64,
                "plan_sha256": "b" * 64, "approval_scope_sha256": "c" * 64}
        for terminal, typed, status in ((False, "承認する\n", 2), (True, "いいえ\n", 2), (True, "承認する\n", 0)):
            stdin = io.StringIO(typed)
            stdin.isatty = lambda terminal=terminal: terminal
            with self.subTest(terminal=terminal, typed=typed), tempfile.TemporaryDirectory() as temp_dir, \
                    patch.dict("os.environ", {}, clear=True), \
                    patch("p_ases.cli._runtime_root", return_value=Path(temp_dir)), \
                    patch("p_ases.cli.GitHub", return_value=SimpleNamespace(repo="puchinya/ai-agent-workflow")), \
                    patch("p_ases.cli.read_authorization_plan", return_value=plan), \
                    patch("sys.stdin", stdin), contextlib.redirect_stdout(io.StringIO()) as output:
                register_plan(Path(temp_dir), plan, "依頼の文")
                self.assertEqual(status, main([
                    "delivery", "owner-authorize-confirm", "--plan", "plan.json",
                    "--repo", "puchinya/ai-agent-workflow", "--root", temp_dir]))
                self.assertEqual(terminal, "依頼の文" in output.getvalue())
                if status:
                    with self.assertRaises(ApprovalOrderError):
                        require_recorded_approval(Path(temp_dir), plan)
                else:
                    self.assertEqual("owner_terminal", require_recorded_approval(Path(temp_dir), plan)["channel"])

    def test_issue_63_approved_adc_without_exact_supersede_is_pending_and_never_publishes(self):
        github = SimpleNamespace(repo="puchinya/ai-agent-workflow")
        output = io.StringIO()
        with patch("p_ases.cli.GitHub", return_value=github), \
                patch("p_ases.cli.publish_adc") as publish, \
                contextlib.redirect_stdout(output):
            status = main([
                "adc", "publish", "63", str(Path(__file__)),
                "--repo", "puchinya/ai-agent-workflow", "--state", "approved", "--supersede",
            ])
        self.assertEqual(status, 2)
        self.assertIn('"status": "PENDING_APPROVAL"', output.getvalue())
        publish.assert_not_called()

    def test_advance_refuses_caller_kind_mismatch_without_label_write(self):
        class GitHub:
            repo = "octo/repo"

            def __init__(self):
                self.record = {
                    "id": 1, "number": 1, "repository_url": "https://api.github.com/repos/octo/repo",
                    "state": "open", "body": "Issue body", "pull_request": None,
                    "sub_issues_summary": {"total": 0}, "labels": [{"name": "kind:single"}, {"name": "phase:requirements"}],
                }
                self.writes = 0

            def issue(self, _number):
                return copy.deepcopy(self.record)

            def replace_issue_labels(self, _number, _labels):
                self.writes += 1

        github = GitHub()
        stderr = io.StringIO()
        with patch("p_ases.cli._repo_root", return_value=ROOT), \
                patch("p_ases.cli.GitHub", return_value=github), \
                contextlib.redirect_stderr(stderr):
            status = main(["issue", "advance", "1", "specification", "--kind", "child",
                           "--phase-evidence-comment-id", "9", "--root", str(ROOT), "--repo", "octo/repo"])
        self.assertEqual(status, 2)
        self.assertEqual(github.writes, 0)
        self.assertIn("--kind child differs from the Issue kind single", stderr.getvalue())

    def test_advance_finds_the_newest_record_of_its_transition(self):
        from test_phase_evidence import decision

        class GitHub:
            repo = "octo/repo"

            def __init__(self):
                self.record = {
                    "id": 1, "number": 1, "repository_url": "https://api.github.com/repos/octo/repo",
                    "state": "open", "body": "Issue body", "pull_request": None,
                    "sub_issues_summary": {"total": 0}, "labels": [{"name": "phase:requirements"}],
                }
                self.comments, self.writes = [], 0

            def issue(self, _number):
                return copy.deepcopy(self.record)

            def issue_comments(self, _number):
                return copy.deepcopy(self.comments)

            def replace_issue_labels(self, _number, _labels):
                self.writes += 1

        github = GitHub()
        context = ordinary_context(github)
        context.verified_adc.pointer = SimpleNamespace(comment_id=77, sha256="a" * 64)

        def record(number, **changes):
            payload = {**decision().payload, "repository": "octo/repo", "issue_number": 1, "adc_comment_id": 77,
                       "adc_sha256": "a" * 64, **changes}
            return {"id": number, "body": type(decision())(payload).body()}

        design = {"from_phase": "specification", "to_phase": "design",
                  "documents": [{"role": "design", "path": "docs/design/x.md", "sha256": "c" * 64}]}
        others = [record(30, adc_comment_id=78), record(31, adc_sha256="b" * 64), record(32, issue_number=2),
                  record(33, repository="octo/other"), record(34, **design), {"id": 35, "body": "Text"}]

        def advance_issue():
            stderr = io.StringIO()
            with patch("p_ases.cli._repo_root", return_value=ROOT), \
                    patch("p_ases.cli.GitHub", return_value=github), \
                    patch("p_ases.cli.verify_ordinary_issue_context", return_value=context), \
                    patch("p_ases.cli.verify_phase_evidence", side_effect=PhaseEvidenceError("not valid")) as verify, \
                    contextlib.redirect_stderr(stderr):
                status = main(["issue", "advance", "1", "specification", "--phase-evidence-comment-id", "auto",
                               "--root", str(ROOT), "--repo", "octo/repo"])
            return status, verify, stderr.getvalue()

        github.comments = others
        status, verify, text = advance_issue()
        self.assertEqual(2, status)
        self.assertIn("no phase evidence exists for requirements to specification", text)
        verify.assert_not_called()
        # The newest matching record is taken, and the same check as before decides about it.
        github.comments = [record(21), *others, record(20)]
        status, verify, text = advance_issue()
        self.assertEqual((2, 21), (status, verify.call_args.args[3]))
        self.assertIn('{"filled_from_records": {"phase_evidence_comment_id": 21}}', text)
        self.assertIn("not valid", text)
        self.assertEqual(0, github.writes)

    def test_a_scope_record_is_finalized_for_its_newest_plan(self):
        from p_ases import implementation_scope
        rows = [(21, implementation_scope.PLAN_SCHEMA_V2, {}, ""), (30, implementation_scope.APPLIED_SCHEMA_V2, {}, ""),
                (20, implementation_scope.PLAN_SCHEMA_V2, {}, "")]
        # Each function opens the shared read context of its own command.
        for name in ("newest_scope_plan_id", "finalize_scope_record", "prepare_scope_record", "verify_scope_records"):
            self.assertTrue(hasattr(getattr(implementation_scope, name), "__wrapped__"), name)
        for given, records, expected in (("auto", rows, 21), ("20", rows, 20), ("auto", rows[1:2], None)):
            output, errors = io.StringIO(), io.StringIO()
            with patch("p_ases.cli._repo_root", return_value=ROOT), patch("p_ases.cli.GitHub"), \
                    patch("p_ases.cli._ScopeSnapshot", return_value=SimpleNamespace(refresh=None, output={})), \
                    patch("p_ases.implementation_scope._read_record_comments", return_value=records), \
                    patch("p_ases.cli.finalize_scope_record", return_value={"status": "FINALIZED"}) as finalize, \
                    contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                status = main(["issue", "scope-record", "finalize", "1", "--plan-comment-id", given,
                               "--root", str(ROOT), "--repo", "octo/repo"])
            if expected is None:
                self.assertEqual(2, status)
                self.assertIn("has no scope plan", output.getvalue())
                finalize.assert_not_called()
            else:
                self.assertEqual((0, expected), (status, finalize.call_args.args[3]))
                self.assertEqual(given == "auto", '"plan_comment_id": 21' in errors.getvalue())

    def test_the_base_of_a_binding_comes_from_the_record_or_the_remote(self):
        from p_ases.execution import ExecutionBinding, write_binding
        from p_ases.work import execution_binding_path

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            pointer = SimpleNamespace(comment_id=77, sha256="a" * 64)
            received = []

            def work(*positional, **named):
                received.append(named.get("expected_base_sha40", positional[2] if len(positional) > 2 else None))
                raise CLIError("stop here")

            def run(verb, sha):
                args = _parser().parse_args(["work", verb, "40", "--base-ref", "main", "--base-sha", sha,
                                             "--branch-ref", "work"])
                with patch("p_ases.cli._approved_issue_adc", return_value=({}, SimpleNamespace(pointer=pointer))), \
                        patch("p_ases.cli.remote_branch_sha", return_value="c" * 40) as remote, \
                        patch("p_ases.cli.ensure_branch", side_effect=work), \
                        patch("p_ases.cli.bind_work", side_effect=work), \
                        contextlib.redirect_stderr(io.StringIO()) as errors, \
                        self.assertRaisesRegex(CLIError, "stop here"):
                    _work_command(args, "octo/repo", root, Mock())
                self.assertEqual({"filled_from_records": {"base_sha": received[-1]}} if sha == "auto" else None,
                                 json.loads(errors.getvalue() or "null"))
                return received[-1], remote.called

            for verb in ("branch", "bind"):
                self.assertEqual(("c" * 40, True), run(verb, "auto"))
                self.assertEqual(("d" * 40, False), run(verb, "d" * 40))
            path = execution_binding_path(root, 40)
            write_binding(path, ExecutionBinding("octo/repo", 40, 76, "b" * 64, "main", "e" * 40, "work", str(root),
                                                 "e" * 40))
            for verb in ("branch", "bind"):
                self.assertEqual(("e" * 40, False), run(verb, "auto"))

    def test_advance_refuses_labels_changed_during_proof_readback_without_write(self):
        class GitHub:
            repo = "octo/repo"

            def __init__(self):
                self.record = {
                    "id": 1, "number": 1, "repository_url": "https://api.github.com/repos/octo/repo",
                    "state": "open", "body": "Issue body", "pull_request": None,
                    "sub_issues_summary": {"total": 0},
                    "parent_issue_url": "https://api.github.com/repos/octo/repo/issues/9",
                    "labels": [{"name": "kind:child"}, {"name": "phase:requirements"}],
                }
                self.writes = 0

            def issue(self, _number):
                return copy.deepcopy(self.record)

            def replace_issue_labels(self, _number, _labels):
                self.writes += 1

        github = GitHub()
        reads = 0

        def change_after_proof(*_args, **_kwargs):
            nonlocal reads
            reads += 1
            if reads == 2:
                github.record["labels"] = [
                    {"name": "kind:child"}, {"name": "phase:design"},
                ]

        stderr = io.StringIO()
        with patch("p_ases.cli._repo_root", return_value=ROOT), \
                patch("p_ases.cli.GitHub", return_value=github), \
                patch("p_ases.cli.verify_ordinary_issue_context",
                      side_effect=lambda *_args, **_kwargs: ordinary_context(github)), \
                patch("p_ases.cli.verify_phase_evidence", side_effect=change_after_proof), \
                contextlib.redirect_stderr(stderr):
            status = main(["issue", "advance", "1", "specification", "--kind", "child",
                           "--phase-evidence-comment-id", "9", "--root", str(ROOT), "--repo", "octo/repo"])
        self.assertEqual(status, 2)
        self.assertEqual(github.writes, 0)
        self.assertIn("changed before the phase label write", stderr.getvalue())

    def test_advance_recovers_lost_label_write_response_only_after_exact_readback(self):
        class GitHub:
            repo = "octo/repo"

            def __init__(self):
                self.record = {
                    "id": 1, "number": 1, "repository_url": "https://api.github.com/repos/octo/repo",
                    "state": "open", "body": "Issue body", "pull_request": None,
                    "sub_issues_summary": {"total": 0},
                    "parent_issue_url": "https://api.github.com/repos/octo/repo/issues/9",
                    "labels": [{"name": "enhancement"}, {"name": "kind:child"},
                               {"name": "phase:execution"}, {"name": "priority:high"}],
                }
                self.writes = 0

            def issue(self, _number):
                return copy.deepcopy(self.record)

            def issue_comments(self, _number):
                return []

            def replace_issue_labels(self, _number, labels):
                self.writes += 1
                self.record["labels"] = [{"name": label} for label in labels]
                raise GitHubError("simulated successful write with lost response")

        github = GitHub()
        stdout = io.StringIO()
        with patch("p_ases.cli.GitHub", return_value=github), \
                patch("p_ases.cli.verify_ordinary_issue_context",
                      side_effect=lambda *_args, **_kwargs: ordinary_context(github)), \
                patch("p_ases.cli._read_execution_identity", return_value=object()), \
                patch("p_ases.cli.approved_path_scope", return_value={"status": "PASS", "blockers": []}), \
                contextlib.redirect_stdout(stdout):
            status = main(["issue", "advance", "1", "verification", "--kind", "child",
                           "--root", str(ROOT), "--repo", "octo/repo"])
        self.assertEqual(status, 0)
        self.assertEqual(github.writes, 1)
        self.assertIn('"status": "ADVANCED"', stdout.getvalue())
        self.assertEqual({row["name"] for row in github.record["labels"]}, {
            "enhancement", "kind:child", "phase:verification", "priority:high",
        })

    def test_advance_blocks_successful_put_when_postwrite_issue_identity_or_body_changes(self):
        for changed_field in ("body", "repository_url"):
            class GitHub:
                repo = "octo/repo"

                def __init__(self):
                    self.record = {
                        "id": 1, "number": 1, "repository_url": "https://api.github.com/repos/octo/repo",
                        "state": "open", "body": "Issue body", "pull_request": None,
                        "sub_issues_summary": {"total": 0},
                        "parent_issue_url": "https://api.github.com/repos/octo/repo/issues/9",
                        "labels": [{"name": "kind:child"}, {"name": "phase:execution"}],
                    }
                    self.writes = 0

                def issue(self, _number):
                    return copy.deepcopy(self.record)

                def issue_comments(self, _number):
                    return []

                def replace_issue_labels(self, _number, labels):
                    self.writes += 1
                    self.record["labels"] = [{"name": label} for label in labels]
                    self.record[changed_field] = (
                        "changed after PUT" if changed_field == "body"
                        else "https://api.github.com/repos/other/repo"
                    )

            github = GitHub()
            stderr = io.StringIO()
            with self.subTest(changed_field=changed_field), \
                    patch("p_ases.cli.GitHub", return_value=github), \
                    patch("p_ases.cli.verify_ordinary_issue_context",
                          side_effect=lambda *_args, **_kwargs: ordinary_context(github)), \
                    patch("p_ases.cli._read_execution_identity", return_value=object()), \
                    patch("p_ases.cli.approved_path_scope", return_value={"status": "PASS", "blockers": []}), \
                    contextlib.redirect_stderr(stderr):
                status = main(["issue", "advance", "1", "verification", "--kind", "child",
                               "--root", str(ROOT), "--repo", "octo/repo"])
            self.assertEqual(status, 2)
            self.assertEqual(github.writes, 1)
            self.assertIn("BLOCKED after phase label write", stderr.getvalue())
            self.assertIn("label PUT may already have applied", stderr.getvalue())

    def test_advance_blocks_lost_put_response_when_body_changes_after_write(self):
        class GitHub:
            repo = "octo/repo"

            def __init__(self):
                self.record = {
                    "id": 1, "number": 1, "repository_url": "https://api.github.com/repos/octo/repo",
                    "state": "open", "body": "Issue body", "pull_request": None,
                    "sub_issues_summary": {"total": 0},
                    "parent_issue_url": "https://api.github.com/repos/octo/repo/issues/9",
                    "labels": [{"name": "kind:child"}, {"name": "phase:execution"}],
                }
                self.writes = 0

            def issue(self, _number):
                return copy.deepcopy(self.record)

            def issue_comments(self, _number):
                return []

            def replace_issue_labels(self, _number, labels):
                self.writes += 1
                self.record["labels"] = [{"name": label} for label in labels]
                self.record["body"] = "ADC pointer changed after label PUT"
                raise GitHubError("simulated lost response")

        github = GitHub()
        stderr = io.StringIO()
        with patch("p_ases.cli.GitHub", return_value=github), \
                patch("p_ases.cli.verify_ordinary_issue_context",
                      side_effect=lambda *_args, **_kwargs: ordinary_context(github)), \
                patch("p_ases.cli._read_execution_identity", return_value=object()), \
                patch("p_ases.cli.approved_path_scope", return_value={"status": "PASS", "blockers": []}), \
                contextlib.redirect_stderr(stderr):
            status = main(["issue", "advance", "1", "verification", "--kind", "child",
                           "--root", str(ROOT), "--repo", "octo/repo"])
        self.assertEqual(status, 2)
        self.assertEqual(github.writes, 1)
        self.assertIn("BLOCKED after phase label write", stderr.getvalue())
        self.assertIn("label PUT may already have applied", stderr.getvalue())

    def test_advance_blocks_when_approved_adc_generation_changes_after_put(self):
        class GitHub:
            repo = "octo/repo"

            def __init__(self):
                self.record = {
                    "id": 1, "number": 1, "repository_url": "https://api.github.com/repos/octo/repo",
                    "state": "open", "body": "Issue body", "pull_request": None,
                    "sub_issues_summary": {"total": 0},
                    "parent_issue_url": "https://api.github.com/repos/octo/repo/issues/9",
                    "labels": [{"name": "kind:child"}, {"name": "phase:execution"}],
                }

            def issue(self, _number):
                return copy.deepcopy(self.record)

            def issue_comments(self, _number):
                return []

            def replace_issue_labels(self, _number, labels):
                self.record["labels"] = [{"name": label} for label in labels]

        github = GitHub()
        context_calls = 0

        def context_after_current_read(*_args, **_kwargs):
            nonlocal context_calls
            context_calls += 1
            adc = verified_adc() if context_calls < 3 else verified_adc(88, "c" * 64)
            return ordinary_context(github, adc)

        stderr = io.StringIO()
        with patch("p_ases.cli.GitHub", return_value=github), \
                patch("p_ases.cli.verify_ordinary_issue_context", side_effect=context_after_current_read), \
                patch("p_ases.cli._read_execution_identity", return_value=object()), \
                patch("p_ases.cli.approved_path_scope", return_value={"status": "PASS", "blockers": []}), \
                contextlib.redirect_stderr(stderr):
            status = main(["issue", "advance", "1", "verification", "--kind", "child",
                           "--root", str(ROOT), "--repo", "octo/repo"])
        self.assertEqual(status, 2)
        self.assertIn("approved ADC pointer or generation changed after the phase label write", stderr.getvalue())
        self.assertNotIn("ADVANCED", stderr.getvalue())

    def test_ordinary_phase_advance_blocks_missing_activation_adc_or_binding(self):
        class GitHub:
            repo = "octo/repo"

            def __init__(self):
                self.record = {
                    "id": 40, "number": 40, "repository_url": "https://api.github.com/repos/octo/repo",
                    "state": "open", "body": "Issue body", "pull_request": None,
                    "sub_issues_summary": {"total": 0},
                    "parent_issue_url": "https://api.github.com/repos/octo/repo/issues/9",
                    "labels": [{"name": "kind:child"}, {"name": "phase:ready"}],
                }
                self.writes = 0

            def issue(self, _number):
                return copy.deepcopy(self.record)

            def replace_issue_labels(self, _number, _labels):
                self.writes += 1

        for failure in ("Activation missing", "approved ADC missing", "frozen binding missing"):
            github = GitHub()
            stderr = io.StringIO()
            with self.subTest(failure=failure), \
                    patch("p_ases.cli.GitHub", return_value=github), \
                    patch("p_ases.cli.verify_ordinary_issue_context",
                          side_effect=PhaseEvidenceError(failure)), \
                    contextlib.redirect_stderr(stderr):
                status = main(["issue", "advance", "40", "execution", "--kind", "child",
                               "--root", str(ROOT), "--repo", "octo/repo"])
            self.assertEqual(status, 2)
            self.assertEqual(github.writes, 0)
            self.assertIn(failure, stderr.getvalue())

    def test_ready_to_execution_requires_current_ready_receipt_before_label_write(self):
        class GitHub:
            repo = "octo/repo"

            def __init__(self):
                self.record = {
                    "id": 40, "number": 40, "repository_url": "https://api.github.com/repos/octo/repo",
                    "state": "open", "body": "Issue body", "pull_request": None,
                    "sub_issues_summary": {"total": 0},
                    "parent_issue_url": "https://api.github.com/repos/octo/repo/issues/9",
                    "labels": [{"name": "kind:child"}, {"name": "phase:ready"}],
                }
                self.writes = 0

            def issue(self, _number):
                return copy.deepcopy(self.record)

            def replace_issue_labels(self, _number, _labels):
                self.writes += 1

        github = GitHub()
        context = ordinary_context(github)
        stderr = io.StringIO()
        with patch("p_ases.cli.GitHub", return_value=github), \
                patch("p_ases.cli.verify_ordinary_issue_context",
                      return_value=context), \
                patch("p_ases.cli.verify_ready_preparation",
                      side_effect=PhaseEvidenceError("ready receipt is stale")) as ready_check, \
                contextlib.redirect_stderr(stderr):
            status = main(["issue", "advance", "40", "execution", "--kind", "child",
                           "--root", str(ROOT), "--repo", "octo/repo"])
        self.assertEqual(status, 2)
        self.assertEqual(github.writes, 0)
        self.assertIn("ready receipt is stale", stderr.getvalue())
        ready_check.assert_called_once()
        self.assertIs(ready_check.call_args.kwargs["verified_context"], context)

    def test_ready_to_execution_reuses_each_boundary_snapshot_without_duplicate_history_reads(self):
        class GitHub:
            repo = "octo/repo"

            def __init__(self):
                self.record = {
                    "id": 40, "number": 40, "repository_url": "https://api.github.com/repos/octo/repo",
                    "state": "open", "body": "Issue body", "pull_request": None,
                    "sub_issues_summary": {"total": 0},
                    "parent_issue_url": "https://api.github.com/repos/octo/repo/issues/9",
                    "labels": [{"name": "kind:child"}, {"name": "phase:ready"}],
                }
                self.writes = 0

            def issue(self, _number):
                return copy.deepcopy(self.record)

            def replace_issue_labels(self, _number, labels):
                self.writes += 1
                self.record["labels"] = [{"name": label} for label in labels]

        github = GitHub()
        contexts = []

        def read_context(*_args, **_kwargs):
            context = ordinary_context(github)
            contexts.append(context)
            return context

        stdout = io.StringIO()
        with patch("p_ases.cli._repo_root", return_value=ROOT), \
                patch("p_ases.cli.GitHub", return_value=github), \
                patch("p_ases.cli.verify_ordinary_issue_context", side_effect=read_context) as context_reader, \
                patch("p_ases.cli.verify_ready_preparation") as ready_check, \
                contextlib.redirect_stdout(stdout):
            status = main(["issue", "advance", "40", "execution", "--kind", "child",
                           "--root", str(ROOT), "--repo", "octo/repo"])

        self.assertEqual(status, 0, stdout.getvalue())
        self.assertEqual(github.writes, 1)
        self.assertEqual(context_reader.call_count, 3)
        self.assertEqual(ready_check.call_count, 2)
        self.assertIs(ready_check.call_args_list[0].kwargs["verified_context"], contexts[0])
        self.assertIs(ready_check.call_args_list[1].kwargs["verified_context"], contexts[1])
        self.assertIn('"status": "ADVANCED"', stdout.getvalue())

    def test_explicit_repository_lets_github_commands_run_without_local_checkout(self):
        github = FakeGitHub()
        publish_adc(github, 1, adc_bytes(), state="approved", explicitly_approved=True)
        output = io.StringIO()
        with patch("p_ases.cli._repo_root", side_effect=AssertionError("checkout lookup was attempted")), \
                patch("p_ases.cli.GitHub", return_value=github), \
                contextlib.redirect_stdout(output):
            status = main(["adc", "verify", "1", "--repo", "octo/repo"])
        self.assertEqual(status, 0)
        self.assertIn('"status": "VERIFIED"', output.getvalue())

    def test_issue_31_cli_namespaces_are_present_and_chat_file_fails_closed(self):
        args = _parser().parse_args([
            "user-review", "start", "31", "37", "a" * 40, "plan.json", "readiness.json",
            "--repo", "octo/repo", "--root", str(ROOT),
        ])
        self.assertEqual((args.namespace, args.verb), ("user-review", "start"))
        args = _parser().parse_args([
            "issue", "integration-check", "26", "--verification-comment-id", "100",
            "--acceptance-comment-id", "101",
            "--repo", "octo/repo", "--root", str(ROOT),
        ])
        self.assertEqual((args.namespace, args.verb), ("issue", "integration-check"))
        self.assertEqual((args.verification_comment_id, args.acceptance_comment_id), (100, 101))
        migration = _parser().parse_args([
            "delivery", "parent-migrate-labels", "26", "--repo", "octo/repo", "--root", str(ROOT),
        ])
        self.assertFalse(migration.apply)
        evidence = _parser().parse_args([
            "delivery", "parent-evidence", "26", "verification", "600",
            "--repo", "octo/repo", "--root", str(ROOT),
        ])
        self.assertEqual((evidence.verb, evidence.kind), ("parent-evidence", "verification"))
        self.assertEqual(evidence.run_id, 600)
        stdout = io.StringIO()
        with patch("p_ases.cli._repo_root", return_value=ROOT), contextlib.redirect_stdout(stdout):
            status = main(["user-review", "record", "31", "37", "untrusted.json",
                           "--repo", "octo/repo", "--root", str(ROOT)])
        self.assertEqual(status, 2)
        self.assertIn("UNVERIFIABLE_CHAT_IDENTITY", stdout.getvalue())

    def test_final_delivery_cli_exposes_all_distinct_gates(self):
        args = _parser().parse_args([
            "delivery", "final", "31", "37", "a" * 40, "plan.json", "verification.json",
            "acceptance.json", "self.json", "independent.json", "readiness.json", "review.json",
            "--repo", "octo/repo", "--root", str(ROOT),
        ])
        self.assertEqual((args.namespace, args.verb), ("delivery", "final"))


class CommandReadStateTests(unittest.TestCase):
    def test_every_command_has_its_own_state_that_ends_with_it(self):
        from p_ases import verification_reads

        seen = []
        with tempfile.TemporaryDirectory() as root, \
                patch("p_ases.cli._run", side_effect=lambda _args: seen.append(verification_reads._COMMAND.get()) or 0):
            for argv in (["delivery", "gate-policy", "7"], ["delivery", "gate-policy", "7"],
                         ["issue", "scope-record", "verify", "7"]):
                self.assertEqual(0, main([*argv, "--root", root]))
        self.assertEqual(["delivery-gate-policy", "delivery-gate-policy", "issue-scope-record-verify"],
                         [state.command for state in seen])
        self.assertEqual(3, len({id(state) for state in seen}))
        self.assertIsNone(verification_reads._COMMAND.get())


class OperationDiagnosticsTests(unittest.TestCase):
    def test_diagnostics_use_stderr_and_preserve_stdout(self):
        def run(_argv):
            from p_ases.operation_metrics import current_metrics
            current_metrics().stage("readiness", 3)
            print('{"status":"PASS"}')
            return 0

        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.dict("os.environ", {"PASES_OPERATION_DIAGNOSTICS": "1"}), \
                patch("p_ases.cli._main", side_effect=run), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            self.assertEqual(main([]), 0)
        self.assertEqual(json.loads(stdout.getvalue()), {"status": "PASS"})
        rows = [json.loads(line) for line in stderr.getvalue().splitlines()]
        self.assertEqual(rows[0], {"stage": "readiness", "count": 3})
        self.assertIn("wall_ms", rows[1]["operation_metrics"])


if __name__ == "__main__":
    unittest.main()
