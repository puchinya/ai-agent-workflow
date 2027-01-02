from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases import cli, next_action, record_refs
from p_ases.adc import ADCError
from p_ases.acceptance import AcceptanceObservation, AcceptanceResult, write_acceptance_result
from p_ases.audits import (
    AuditItem, IndependentReview, IndependentReviewV2, IndependentReviewV3, ReviewFindingV3,
    ReviewUnitResult, SelfAudit, write_independent_review, write_self_audit,
)
from p_ases.checkpoint import PRBinding, write_pr_binding
from p_ases.cli import _parser, main
from p_ases.delivery import ReadinessError, ReadinessResult, evaluate_readiness, write_readiness
from p_ases.evidence_store import VerificationSubject
from p_ases.execution import ExecutionBinding
from p_ases.github import GitHubError
from p_ases.owner_authorization import OwnerAuthorizationError
from p_ases.phases import IssueKind, Phase
from p_ases.profile import ProfileError
from p_ases.user_review import (
    FeedbackSnapshot, UserReviewSession, UserReviewSubject, feedback_snapshot_path, review_session_path,
    write_feedback_snapshot, write_review_session,
)
from p_ases.verification import VerificationResult, write_verification_result
from p_ases.verification_plan import PlanEntry, PlanError, create_plan
from p_ases.work import WorkError

REPOSITORY = "puchinya/ai-agent-workflow"
HEAD = "b" * 40
BASE = "c" * 40
ADC = "a" * 64


class WorkReadinessCLITests(unittest.TestCase):
    def _help(self, *argv: str) -> str:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            with self.assertRaises(SystemExit) as raised:
                _parser().parse_args(list(argv) + ["--help"])
        self.assertEqual(raised.exception.code, 0)
        return output.getvalue()

    def test_work_pr_audit_and_delivery_namespaces_are_exposed(self):
        self.assertIn("base,branch,bind,recover", self._help("work"))
        self.assertIn("ensure", self._help("pr"))
        self.assertIn("self,independent", self._help("audit"))
        self.assertIn("readiness", self._help("delivery"))

    def test_readiness_requires_evidence_paths_and_has_no_self_asserted_pass_flags(self):
        help_text = self._help("delivery", "readiness")
        for argument in ("verification", "acceptance", "self_audit", "independent_review"):
            self.assertIn(argument, help_text)
        self.assertNotIn("--passed", help_text)
        self.assertNotIn("--approved", help_text)

    def test_diagnostics_report_the_requests_that_a_command_sent(self):
        from test_github_pr import GitHubServer
        from p_ases.github import GitHub
        from p_ases.verification_reads import verification_read_pass

        server = GitHubServer()

        def run(_args):
            github = GitHub("owner/repo")
            for _index in range(2):
                with verification_read_pass(github, check="tests.check", issue_number=7):
                    github.issue(7)
                    github.issue_comments(7)
                    github.authenticated_user()
            github.create_issue_comment(7, "written")
            return 0

        errors = io.StringIO()
        with tempfile.TemporaryDirectory() as root, \
                patch.dict("os.environ", {"PASES_OPERATION_DIAGNOSTICS": "1"}), \
                patch("p_ases.github.subprocess.run", side_effect=server.run), \
                patch("p_ases.cli._run", side_effect=run), contextlib.redirect_stderr(errors):
            self.assertEqual(0, main(["delivery", "gate-policy", "7", "--root", root]))
        counts = json.loads(errors.getvalue().splitlines()[-1])["operation_metrics"]["counts"]
        self.assertEqual((3, 3, 1), (counts["remote_graphql"], counts["remote_rest"], counts["remote_write"]))
        self.assertEqual((server.count("QUERY"), server.count("GET"), server.count("POST")),
                         (counts["remote_graphql"], counts["remote_rest"], counts["remote_write"]))

    def test_nested_readiness_helpers_share_operation_context(self):
        from p_ases.github import GitHub
        from p_ases.immutable_object_reads import read_operation

        github = GitHub("octo/repo")
        with read_operation() as outer:
            self.assertIs(outer.client(github), github)
            with read_operation() as inner:
                self.assertIs(inner, outer)
                self.assertIs(inner.client(github), github)
        self.assertNotIn("request", vars(github))


class FakePullRequest:
    """GET-only facts of one ordinary pull request for Issue 40."""

    repo = REPOSITORY

    def __init__(self):
        self.calls = []
        self.pr = {
            "number": 64, "state": "open", "draft": False, "merged": False, "title": "Add a check",
            "body": "Text.\n\nCloses #40\n",
            "base": {"ref": "main", "sha": BASE, "repo": {"full_name": REPOSITORY}},
            "head": {"ref": "issues/40", "sha": HEAD, "repo": {"full_name": REPOSITORY}},
        }
        self.default_branch = "main"
        self.message = "Add a check\n\nRefs #40"
        self.closing = [{"number": 40, "repository": REPOSITORY}]

    def _read(self, name, value):
        self.calls.append(name)
        if isinstance(value, Exception):
            raise value
        return json.loads(json.dumps(value))

    def issue(self, _number):
        return self._read("issue", {"number": 40, "state": "open", "pull_request": None,
                                    "sub_issues_summary": {"total": 0}, "labels": [{"name": "kind:single"}, {"name": "phase:verification"}]})

    def pull_request(self, _number):
        return self._read("pull_request", self.pr)

    def repository_metadata(self):
        return self._read("repository", {"default_branch": self.default_branch})

    def pull_request_commits(self, _number):
        return self._read("commits", [{"sha": HEAD, "commit": {"message": self.message}}])

    def pull_request_closing_issues(self, _number):
        return self._read("closing", self.closing)

    def issue_pull_request_cross_references(self, _number):
        return self._read("references", [])


class ReadinessMergeCheckTests(unittest.TestCase):
    """Review Readiness repeats the check of the later merge plan (REQ-GRD-003)."""

    def readiness(self, github):
        contract = SimpleNamespace(sha256=ADC, requirement_ids=(), section=lambda _name: "")
        approved = SimpleNamespace(pointer=SimpleNamespace(comment_id=77, sha256=ADC, state="approved"),
                                   contract=contract)
        subject = VerificationSubject(REPOSITORY, 40, 64, 77, ADC, "2" * 64, HEAD).validate()
        binding = ExecutionBinding(REPOSITORY, 40, 77, ADC, "main", BASE, "issues/40", str(ROOT), BASE)
        pr_binding = PRBinding(REPOSITORY, 40, 77, ADC, BASE, "issues/40", 64, HEAD)
        args = SimpleNamespace(issue=40, plan=Path("plan.json"), pr=64, head=HEAD, verification=Path("v.json"),
                               acceptance=Path("a.json"), self_audit=Path("s.json"), independent_review=Path("i.json"))
        missing = {"side_effect": FileNotFoundError("missing")}
        replacements = {
            "_approved_issue_adc": {"return_value": (github.issue(40), approved)},
            "_load_plan": {"return_value": (object(), (), (), ())}, "_subject": {"return_value": subject},
            "_read_execution_identity": {"return_value": binding}, "read_pr_binding": {"return_value": pr_binding},
            "pr_binding_path": {"return_value": Path("binding.json")},
            "_identity_evidence_paths": {"return_value": ()},
            "approved_path_scope": {"return_value": {"status": "PASS", "blockers": []}},
            "_current_base_evidence_for_pr": {"return_value": object()},
            "read_verification_result": missing, "read_acceptance_result": missing,
            "read_self_audit": missing, "read_independent_review": missing,
            "_unaccepted_dependencies": {"return_value": ()}, "load_profile": {"side_effect": ProfileError("missing")},
            "refresh_adc_forward_generation_session": {}, "verify_adc": {"return_value": approved},
            "current_branch": {"return_value": "issues/40"}, "head_sha40": {"return_value": HEAD},
            "worktree_clean": {"return_value": True}, "remote_branch_sha": {"return_value": HEAD},
            "write_readiness": {},
        }
        saved = {}
        with contextlib.ExitStack() as stack:
            for name, options in replacements.items():
                stack.enter_context(patch.object(cli, name, **options))
            stack.enter_context(patch.object(cli, "_json", side_effect=saved.update))
            evaluate = stack.enter_context(patch.object(cli, "evaluate_readiness", wraps=evaluate_readiness))
            stack.enter_context(patch.object(cli, "readiness_path", return_value=ROOT / "readiness.json"))
            with contextlib.suppress(ReadinessError):
                cli._delivery_readiness(args, REPOSITORY, ROOT, github)
        last = evaluate.call_args.kwargs
        return last, [reason for reason in last["blocker_reasons"] if "merge plan" in reason]

    def test_a_correct_pull_request_passes_the_check_with_few_reads(self):
        github = FakePullRequest()
        arguments, blockers = self.readiness(github)
        self.assertEqual([], blockers)
        self.assertEqual([40], arguments["merge_details"]["closing_issue_numbers"])
        for name in ("repository", "commits", "closing", "references"):
            self.assertEqual(1, github.calls.count(name), name)

    def test_a_pull_request_that_no_merge_plan_accepts_is_blocked_before_user_review(self):
        def change(**values):
            return lambda github: [setattr(github, name, value) for name, value in values.items()]

        cases = {
            "another Issue in the title": lambda github: github.pr.update(title="Fixes #41"),
            "another Issue in a commit": change(message="Add a check\n\nCloses #41"),
            "GitHub closes nothing": change(closing=[]),
            "GitHub closes two Issues": change(closing=[{"number": 40, "repository": REPOSITORY},
                                                        {"number": 41, "repository": REPOSITORY}]),
            "GitHub closes another Issue": change(closing=[{"number": 41, "repository": REPOSITORY}]),
            "not the default branch": change(default_branch="develop"),
            "commits cannot be read": lambda github: setattr(
                github, "pull_request_commits", lambda _number: github._read("commits", GitHubError("offline"))),
        }
        for name, apply in cases.items():
            with self.subTest(name=name):
                github = FakePullRequest()
                apply(github)
                arguments, blockers = self.readiness(github)
                self.assertEqual(1, len(blockers), blockers)
                self.assertIsNone(arguments["merge_details"])

    def test_a_missing_or_wrong_closing_line_is_blocked(self):
        for body in ("Text only.", "Closes #41\n", "Closes #40\nCloses #41\n"):
            with self.subTest(body=body):
                github = FakePullRequest()
                github.pr["body"] = body
                arguments, _blockers = self.readiness(github)
                self.assertTrue(any("PR Issue association is invalid" in row for row in arguments["blocker_reasons"]))

    def test_a_deferred_close_keeps_its_own_check(self):
        github = FakePullRequest()
        github.pr["body"] = "Text.\n\nRefs #40\n"
        arguments, blockers = self.readiness(github)
        self.assertEqual([], blockers)
        self.assertIsNone(arguments["merge_details"])
        self.assertFalse({"commits", "closing", "references"} & set(github.calls))


def no_combined_read(*_arguments):
    raise GitHubError("offline")


class NextConditionTests(unittest.TestCase):
    """`delivery next` names every condition and hides none (REQ-GRD-004)."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.phase, self.attention = Phase.USER_REVIEW, frozenset()
        self.binding = ExecutionBinding(REPOSITORY, 40, 77, ADC, "main", BASE, "issues/40", str(self.root), BASE)
        self.adc = SimpleNamespace(contract=SimpleNamespace(sha256=ADC), pointer=SimpleNamespace(comment_id=77))
        self.pr_binding = PRBinding(REPOSITORY, 40, 77, ADC, BASE, "issues/40", 64, HEAD)
        self.subject = VerificationSubject(REPOSITORY, 40, 64, 77, ADC, "2" * 64, HEAD).validate()
        self.head, self.clean = HEAD, True
        self.guard = {"status": "INSTALLED", "snapshots": [{"issue": 40, "status": "CURRENT", "adc_sha256": ADC}]}
        self.rows = [{"number": 64, "state": "open", "merged_at": None, "head": {"sha": HEAD}}]
        self.issue_state, self.state_reason = "open", None
        self.scope = {"status": "PASS", "blockers": []}
        self.published = {"verification", "acceptance"}
        self.review = "APPROVED"
        self.unreadable = {}
        for name, folder, file in (("verification", "verification", "1.json"), ("acceptance", "acceptance", "1.json"),
                                   ("self_audit", "audits", "self-1.json"),
                                   ("independent_review", "audits", "independent-1.json"),
                                   ("readiness", "readiness", "1.json")):
            self.save(name, folder, file)
        self.review_subject = UserReviewSubject(self.subject, self.record("readiness", self.subject, "PASS").sha256)
        if isinstance(self, NextConditionTests):  # The other class that uses this setup writes a complete Plan.
            self.save_plan()
        session = review_session_path(self.root, self.review_subject.validate())
        session.parent.mkdir(parents=True)
        session.write_text("{}", encoding="utf-8")
        (session.parent / "1.result.json").write_text("{}", encoding="utf-8")

    @staticmethod
    def record(name, subject, status, version=3):
        """Build the real record that the command of this gate writes."""
        reasons = () if status == "PASS" else ("the check did not pass",)
        if name == "verification":
            return VerificationResult(status, subject, (), "1" * 64, "2" * 64, ("3" * 64,), reasons)
        if name == "acceptance":
            row = AcceptanceObservation("e2e_verification", subject, subject.pr_head_sha40, "PASS", "3" * 64, "e2e.json")
            return AcceptanceResult("feature_e2e", status, subject, ("3" * 64,), reasons, (row,))
        if name == "self_audit":
            return SelfAudit(subject, (AuditItem("REQ-GRD-004", status, ("evidence.json",)),))
        if name == "readiness":
            return ReadinessResult(status, subject, reasons, ("3" * 64,), "1" * 64)
        common = (subject, "review-context", "work-context", "context.json", "4" * 64)
        if version == 1:
            return IndependentReview(*common, (), status)
        if version == 2:
            return IndependentReviewV2(*common, (), status, "LIMITED", None, None, None)
        units = (ReviewUnitResult("REQ-GRD-004", "PASS" if status == "PASS" else "FAIL", ("evidence.json#sha256=" + "5" * 64,)),)
        return IndependentReviewV3(*common, units, (), status, "LIMITED", None, None, None)

    def save(self, name, folder, file, *, status="PASS", subject=None, version=3):
        path = self.root / ".p_ases" / folder / "40" / "x" / file
        path.unlink(missing_ok=True)
        value = self.record(name, subject or self.subject, status, version)
        if name == "self_audit":
            write_self_audit(path, value, ("REQ-GRD-004",))
        else:
            {"verification": write_verification_result, "acceptance": write_acceptance_result,
             "independent_review": write_independent_review, "readiness": write_readiness}[name](path, value)
        return path

    def evaluate(self, **options):
        def read(name, value):
            if name in self.unreadable:
                raise self.unreadable[name]
            return value() if callable(value) else value

        def state(_row):
            return read("issue_state", (IssueKind.SINGLE, self.phase, self.attention))

        github = SimpleNamespace(
            repo=REPOSITORY, issue=lambda _number: read("issue", {
                "state": self.issue_state, "state_reason": self.state_reason}),
            pull_requests_for_refs=lambda **_refs: read("pulls", self.rows),
            pull_request=lambda _number: read("pull", {
                "number": 64, "draft": False, "head": {"sha": HEAD}, "base": {"ref": "main"}}))
        readers = next_action.Readers(
            issue_state=state, approved_adc=lambda: read("adc", self.adc),
            execution_identity=lambda _adc: read("identity", self.binding),
            path_scope=lambda _adc, _identity: read("scope", self.scope),
            pr_binding=lambda: read("pr_binding", self.pr_binding),
            merge_details=lambda _pr, _head: read("merge", {}),
            published=lambda kind, _value: read("published", lambda: kind in self.published),
            review_record=lambda _path: read("review", (
                self.review_subject, SimpleNamespace(status=self.review), "")))
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(next_action, "guard_status", side_effect=lambda _root: read(
                "guard", self.guard)))
            stack.enter_context(patch.object(next_action, "head_sha40", side_effect=lambda _root: self.head))
            stack.enter_context(patch.object(next_action, "worktree_clean", side_effect=lambda _root: self.clean))
            result = next_action.next_conditions(next_action.State(github, self.root, 40, readers), **options)
        return result, {row["condition"]: row for row in result["conditions"]}

    def test_only_the_merge_remains_when_every_gate_is_current(self):
        result, rows = self.evaluate()
        self.assertEqual(("INCOMPLETE", "merge", 0), (result["status"], result["next"], result["writes_performed"]))
        self.assertEqual({"merge"}, {name for name, row in rows.items() if row["status"] != "SATISFIED"})
        self.assertTrue(rows["merge"]["owner_approval_required"])
        self.assertEqual([name for name, _needs, _function in next_action.CONDITIONS], list(rows))

    def test_the_merge_needs_no_approval_after_a_review_that_named_it(self):
        with patch("p_ases.next_action.merge_reviews", return_value=[{}]) as reviews:
            row = self.evaluate()[1]["merge"]
        reviews.assert_called_once_with(self.root, 40, 64, HEAD)
        self.assertFalse(row["owner_approval_required"])
        self.assertIn("without a new question", row["next_step"])
        self.assertIn("otherwise ask with its `approval_question`", row["next_step"])
        self.assertRegex(self.evaluate()[1]["merge"]["next_step"], "ask with its `approval_question`.*, and after the approval run")

    def test_each_step_with_an_approval_names_the_dialog_and_the_command(self):
        state = Mock(issue_number=40, subject_arguments="40 64", github=Mock())
        state.readers.approved_adc.side_effect = ADCError("no approved ADC")
        contract = next_action._adc(state)
        with patch("p_ases.next_action._review_folder", return_value=(self.root / "none" / "x", {})):
            review = next_action._user_review(state)
        self.assertIn("--plan PLAN_PATH --subject-file ADC_PATH", contract.next_step)
        for outcome in (contract, review):
            self.assertTrue(outcome.owner_approval)
            self.assertRegex(outcome.next_step, "ask with its `approval_question`.*owner-authorize-commit --plan PLAN_PATH")

    def test_the_list_can_end_at_one_condition(self):
        names = [name for name, _needs, _function in next_action.CONDITIONS]
        _result, rows = self.evaluate(until="closes")
        self.assertEqual(names[:names.index("closes") + 1], list(rows))

    def test_each_missing_condition_is_named_with_a_command_and_hides_no_other(self):
        def attribute(name, value):
            return lambda: setattr(self, name, value)

        stale = {"status": "INSTALLED", "snapshots": [{"issue": 40, "status": "CURRENT", "adc_sha256": "9" * 64}]}
        cases = {
            "issue": attribute("attention", frozenset({"x"})),
            "adc": lambda: self.unreadable.update(adc=ValueError("no approved ADC")),
            "binding": lambda: self.unreadable.update(identity=WorkError("no binding")),
            "phase-execution": attribute("phase", Phase.READY),
            "git-hooks": attribute("guard", {**self.guard, "status": "NOT_INSTALLED"}),
            "scope-snapshot": attribute("guard", stale),
            "traceability-and-scope": attribute("scope", {"status": "BLOCKED", "blockers": ["outside: x"]}),
            "pull-request": attribute("rows", []),
            "pr-binding": lambda: self.unreadable.update(pr_binding=FileNotFoundError("missing")),
            "closes": lambda: self.unreadable.update(merge=OwnerAuthorizationError("closes another Issue")),
            "verification": lambda: self.published.discard("verification"),
            "acceptance": lambda: self.published.discard("acceptance"),
            "self-audit": lambda: self.save("self_audit", "audits", "self-1.json", status="FAIL"),
            "independent-review": lambda: self.save("independent_review", "audits", "independent-1.json",
                                                    status="CONCERNS"),
            "phase-verification": attribute("phase", Phase.EXECUTION),
            "readiness": lambda: self.save("readiness", "readiness", "1.json", status="BLOCKED"),
            "user-review-session": lambda: next(self.root.rglob("session.json")).unlink(),
            "user-review": attribute("review", "PENDING"),
        }
        self.assertEqual({name for name, *_rest in next_action.CONDITIONS} - {"merge"}, set(cases))
        for name, apply in cases.items():
            with self.subTest(name=name):
                self.setUp()
                apply()
                result, rows = self.evaluate()
                self.assertEqual("MISSING", rows[name]["status"], rows[name])
                self.assertTrue(rows[name]["next_step"])
                self.assertTrue(rows[name]["reason"])
                self.assertEqual("INCOMPLETE", result["status"])
                self.assertEqual(len(next_action.CONDITIONS), len(rows))

    def test_no_next_step_contains_a_copied_identifier(self):
        """Every condition is missing once. Its command reads the identifiers from the records (REQ-AID-004)."""
        steps = []
        for state in ("empty", "no-records", "no-session", "pending", "merge"):
            self.setUp()
            if state == "empty":
                self.phase = Phase.REQUIREMENTS
                self.unreadable = {"identity": WorkError("no binding")}
            elif state == "no-records":
                for path in self.root.rglob("*.json"):
                    path.unlink()
            elif state == "no-session":
                next(self.root.rglob("session.json")).unlink()
            elif state == "pending":
                self.review = "PENDING"
            for row in self.evaluate()[1].values():
                steps.append(row["next_step"])
                self.assertNotRegex(row["reason"], r"python -m p_ases [^;,\n]*[0-9a-f]{40}")
        text = "\n".join(steps)
        commands = re.findall(r"python -m p_ases ([^;,\n]*)", text)
        self.assertNotRegex("\n".join(commands), r"[0-9a-f]{40}|\b(SHA|HEAD|SNAPSHOT|PLAN|VERIFICATION)\b")
        for command in ("verification final 40 auto", "acceptance prepare 40 auto TYPE", "audit self 40 auto INPUT",
                        "audit independent 40 auto INPUT --output-sha256 DIGEST", "user-review start 40 auto",
                        "user-review sync 40 auto", "USER_REVIEW --target-issue 40 --from-records",
                        "PR_MERGE --target-issue 40 --from-records", "--base-sha auto",
                        "--phase-evidence-comment-id auto"):
            self.assertIn(command, text)
        # The printed commands are complete: the real parser accepts them.
        for command in commands:
            words = command.replace("TYPE", "feature_e2e").replace("DIGEST", "0" * 64).split()
            with self.subTest(command=command):
                _parser().parse_args(record_refs.expand_auto(words))

    def test_the_comment_notice_appears_from_before_the_review_until_the_merge(self):
        fields = {"condition", "status", "reason", "next_step", "owner_approval_required"}
        for name, field, apply in (
                ("user-review-session", "next_step", lambda: next(self.root.rglob("session.json")).unlink()),
                ("user-review", "reason", lambda: setattr(self, "review", "PENDING")),
                ("merge", "reason", lambda: None)):
            with self.subTest(name=name):
                self.setUp()
                apply()
                result, rows = self.evaluate()
                self.assertEqual(name, result["next"])
                self.assertIn("do not edit or delete an existing comment", rows[name][field])
                self.assertEqual(fields, set(rows[name]))
                self.assertEqual([name], [key for key, row in rows.items()
                                          if "existing comment" in row["reason"] + row["next_step"]])
        self.setUp()
        next(self.root.rglob("session.json")).unlink()
        step = self.evaluate()[1]["user-review-session"]["next_step"]
        self.assertLess(step.index("finish every report"), step.index("user-review start"))

    def test_an_unreadable_state_is_unknown_only_for_its_own_condition(self):
        cases = {"adc": ("adc", GitHubError("offline")), "issue": ("issue", GitHubError("offline")),
                 "guard": ("git-hooks", OSError("denied")), "scope": ("traceability-and-scope", GitHubError("offline")),
                 "pulls": ("pull-request", GitHubError("offline")), "pr_binding": ("pr-binding", PermissionError("denied")),
                 "merge": ("closes", GitHubError("offline")), "published": ("verification", GitHubError("offline")),
                 "review": ("user-review", OSError("denied")), "identity": ("binding", KeyError("changed"))}
        for reader, (name, error) in cases.items():
            with self.subTest(name=name):
                self.unreadable = {reader: error}
                result, rows = self.evaluate()
                self.assertEqual(("UNKNOWN", "UNKNOWN"), (result["status"], rows[name]["status"]))
                self.assertEqual(len(next_action.CONDITIONS), len(rows))
                self.assertNotEqual("SATISFIED", rows["merge"]["status"])

    def test_a_wrapped_transport_error_is_not_reported_as_a_missing_condition(self):
        error = OwnerAuthorizationError("metadata is unavailable")
        error.__cause__ = GitHubError("offline")
        self.unreadable = {"merge": error}
        _result, rows = self.evaluate()
        self.assertEqual("UNKNOWN", rows["closes"]["status"])

    def test_results_count_only_for_the_current_head_and_the_newest_file(self):
        old = VerificationSubject(REPOSITORY, 40, 64, 77, ADC, "2" * 64, "e" * 40).validate()
        self.save("verification", "verification", "1.json", subject=old)
        _result, rows = self.evaluate()
        self.assertEqual("MISSING", rows["verification"]["status"])
        self.assertEqual("WAITING", rows["readiness"]["status"])
        newer = self.save("verification", "verification", "2.json", status="BLOCKED")
        older = self.save("verification", "verification", "1.json")
        os.utime(older, ns=(10**9, 10**9))
        os.utime(newer, ns=(2 * 10**9, 2 * 10**9))
        _result, rows = self.evaluate()
        self.assertEqual("MISSING", rows["verification"]["status"])

        for change in ({"adc_sha256": "9" * 64}, {"pr_number": 65}, {"issue_number": 41}):
            with self.subTest(change=change):
                self.setUp()
                self.save("verification", "verification", "1.json", subject=replace(self.subject, **change))
                self.assertEqual("MISSING", self.evaluate()[1]["verification"]["status"])

    def test_the_verdict_of_a_real_review_decides_its_condition(self):
        cases = {(3, "PASS"): None, (3, "CONCERNS"): "verdict CONCERNS", (3, "FAIL"): "verdict FAIL",
                 (3, "BLOCKED"): "verdict BLOCKED", (2, "PASS"): "older format", (1, "PASS"): "older format",
                 (2, "CONCERNS"): "older format", (1, "CONCERNS"): "older format"}
        for (version, verdict), reason in cases.items():
            with self.subTest(version=version, verdict=verdict):
                self.setUp()
                self.save("independent_review", "audits", "independent-1.json", status=verdict, version=version)
                result, rows = self.evaluate()
                row = rows["independent-review"]
                if reason is None:
                    self.assertEqual("SATISFIED", row["status"], row)
                    self.assertEqual({"merge"}, {name for name, other in rows.items() if other["status"] != "SATISFIED"})
                    continue
                self.assertEqual("MISSING", row["status"], row)
                self.assertIn(reason, row["reason"])
                self.assertRegex(row["next_step"], r"fix its findings in a new commit.*audit independent 40 auto INPUT")
                self.assertIn("let the same reviewer subagent (for the first review, a new one) review", row["next_step"])
                self.assertEqual("independent-review", result["next"])
                self.assertEqual("WAITING", rows["phase-verification"]["status"])

    def test_a_head_without_a_review_asks_for_the_same_reviewer(self):
        for path in (self.root / ".p_ases").rglob("independent-*.json"):
            path.unlink()
        row = self.evaluate()[1]["independent-review"]
        self.assertEqual(("MISSING", "no result exists for the current pull request HEAD"),
                         (row["status"], row["reason"]))
        self.assertIn("let the same reviewer subagent (for the first review, a new one) review", row["next_step"])

    def test_a_passing_review_with_a_non_blocking_finding_is_satisfied(self):
        path = self.save("independent_review", "audits", "independent-1.json")
        path.unlink()
        finding = ReviewFindingV3("C-01", "C", False, "A later improvement", "note.json#sha256=" + "6" * 64, False)
        write_independent_review(path, replace(self.record("independent_review", self.subject, "PASS"),
                                               findings=(finding,)))
        self.assertEqual("SATISFIED", self.evaluate()[1]["independent-review"]["status"])

    def test_the_newest_review_decides_and_a_damaged_one_is_unknown(self):
        for old, new, expected in (("CONCERNS", "PASS", "SATISFIED"), ("PASS", "CONCERNS", "MISSING")):
            with self.subTest(old=old, new=new):
                self.setUp()
                # The name order is the reverse of the time order. Windows stores times in steps of 100 ns.
                os.utime(self.save("independent_review", "audits", "independent-2.json", status=old), ns=(10**9, 10**9))
                os.utime(self.save("independent_review", "audits", "independent-1.json", status=new), ns=(2 * 10**9, 2 * 10**9))
                self.assertEqual(expected, self.evaluate()[1]["independent-review"]["status"])
        path = self.save("independent_review", "audits", "independent-1.json")
        path.write_bytes(path.read_bytes().replace(b'"verdict":"PASS"', b'"verdict":"FAIL"'))
        result, rows = self.evaluate()
        self.assertEqual(("UNKNOWN", "UNKNOWN"), (result["status"], rows["independent-review"]["status"]))
        self.assertEqual("WAITING", rows["merge"]["status"])

    def test_a_cut_review_of_this_head_is_unknown_and_one_of_another_head_does_not_count(self):
        whole = self.save("independent_review", "audits", "independent-1.json").read_bytes()
        other = self.root / ".p_ases" / "audits" / "40" / "another-subject"
        other.mkdir()
        (other / "independent-3.json").write_bytes(whole[:20])
        self.assertEqual("SATISFIED", self.evaluate()[1]["independent-review"]["status"])
        first = self.save("independent_review", "audits", "independent-1.json")
        cut = first.with_name("independent-2.json")
        for raw in (b"", whole[:len(whole) // 2]):
            for only in (False, True):
                with self.subTest(length=len(raw), only=only):
                    self.assertNotIn(HEAD.encode(), raw)
                    first.unlink(missing_ok=True)
                    if not only:
                        first.write_bytes(whole)
                    cut.write_bytes(raw)
                    rows = self.evaluate()[1]
                    self.assertEqual(("UNKNOWN", "WAITING"),
                                     (rows["independent-review"]["status"], rows["merge"]["status"]))

    def save_plan(self, plan="2" * 64):
        path = self.root / ".p_ases/plans/40" / f"{plan}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")
        return path

    def review_folder(self, *, head=HEAD, plan="2" * 64):
        """Return the folder of the reviews for this Plan and HEAD."""
        folder = self.root / ".p_ases/audits/40" / replace(self.subject, pr_head_sha40=head, plan_sha256=plan).sha256
        folder.mkdir(parents=True, exist_ok=True)
        return folder

    def review_status(self):
        rows = self.evaluate()[1]
        self.assertEqual("SATISFIED" if rows["independent-review"]["status"] == "SATISFIED" else "WAITING",
                         "WAITING" if rows["phase-verification"]["status"] == "WAITING" else "SATISFIED")
        return rows["independent-review"]["status"]

    def test_records_with_the_same_time_never_let_a_pass_win_by_its_name(self):
        for names in (("independent-1.json", "independent-2.json"), ("independent-2.json", "independent-1.json")):
            for other, expected in (("CONCERNS", "UNKNOWN"), ("PASS", "SATISFIED")):
                with self.subTest(names=names, other=other):
                    self.setUp()
                    for name, verdict in zip(names, (other, "PASS")):
                        path = self.save("independent_review", "audits", name, status=verdict)
                        os.utime(path, ns=(10**9, 10**9))
                    self.assertEqual(expected, self.review_status())
        # A result that is recorded again is the newest one, so it decides, as the reason says.
        for verdict, expected in (("CONCERNS", "MISSING"), ("PASS", "SATISFIED")):
            with self.subTest(again=verdict):
                self.setUp()
                saved = {status: self.save("independent_review", "audits", name, status=status)
                         for name, status in (("independent-1.json", "CONCERNS"), ("independent-2.json", "PASS"))}
                for path in saved.values():
                    os.utime(path, ns=(10**9, 10**9))
                self.assertIn("or record the correct result again", self.evaluate()[1]["independent-review"]["reason"])
                with cli._newest_result(saved[verdict]):  # The writer keeps a file that has the same bytes.
                    write_independent_review(saved[verdict], self.record("independent_review", self.subject, verdict))
                self.assertEqual(expected, self.review_status())
        # Two passing reviews of different Plans are different too.
        self.setUp()
        other = replace(self.subject, plan_sha256="3" * 64)
        for name, subject in (("independent-1.json", self.subject), ("independent-2.json", other)):
            os.utime(self.save("independent_review", "audits", name, subject=subject), ns=(10**9, 10**9))
        self.assertEqual("UNKNOWN", self.review_status())
        self.setUp()
        for name, verdict in (("independent-1.json", "CONCERNS"), ("independent-2.json", "PASS")):
            os.utime(self.save("independent_review", "audits", name, status=verdict), ns=(10**9, 10**9))
        os.utime(self.save("independent_review", "audits", "independent-3.json"), ns=(2 * 10**9, 2 * 10**9))
        self.assertEqual("SATISFIED", self.review_status())

    def test_user_review_results_with_the_same_time_never_approve_by_their_name(self):
        folder = next((self.root / ".p_ases").rglob("1.result.json")).parent
        (folder / "2.result.json").write_text("{}", encoding="utf-8")
        for approved in ("1.result.json", "2.result.json"):
            with self.subTest(approved=approved):
                for path in folder.glob("*.result.json"):
                    os.utime(path, ns=(10**9, 10**9))
                readers = next_action.Readers
                with patch.object(next_action, "Readers", lambda **values: readers(**{**values, "review_record": lambda path: (
                        self.review_subject, SimpleNamespace(status="APPROVED" if path.name == approved else "PENDING"), "")})):
                    rows = self.evaluate()[1]
                self.assertEqual(("UNKNOWN", "WAITING"), (rows["user-review"]["status"], rows["merge"]["status"]))

    def test_a_cut_review_without_another_record_in_its_folder_is_unknown(self):
        whole = self.save("independent_review", "audits", "independent-1.json").read_bytes()
        for raw in (b"", whole[:20]):
            with self.subTest(length=len(raw)):
                for plan in ("2" * 64, "3" * 64):  # A folder of every saved Plan belongs to this HEAD.
                    self.save_plan(plan)
                    cut = self.review_folder(plan=plan) / "independent-2.json"
                    cut.write_bytes(raw)
                    self.assertEqual("UNKNOWN", self.review_status())
                    cut.unlink()
        # The same file of another HEAD decides nothing.
        (self.review_folder(head="9" * 40) / "independent-2.json").write_bytes(whole[:20])
        self.assertEqual("SATISFIED", self.review_status())

    def test_an_unreadable_file_counts_only_in_a_folder_of_this_head(self):
        old, current = self.review_folder(head="9" * 40), self.review_folder()
        for name in ("independent-2.json", "review-context-2.json", "self-2.json"):
            (old / name).mkdir()
        self.assertEqual("SATISFIED", self.review_status())
        self.assertEqual("SATISFIED", self.evaluate()[1]["self-audit"]["status"])
        (current / "independent-2.json").mkdir()
        self.assertEqual("UNKNOWN", self.review_status())

    def test_a_missing_plan_file_never_hides_a_damaged_review(self):
        for older_plan in (False, True):
            for damage in (b"", b"{", None):
                with self.subTest(older_plan=older_plan, damage=damage):
                    self.setUp()
                    self.save_plan().unlink()
                    if older_plan:
                        self.save_plan("3" * 64)
                    self.assertEqual("SATISFIED", self.review_status())
                    path = self.review_folder() / "independent-2.json"
                    path.mkdir() if damage is None else path.write_bytes(damage)
                    self.assertEqual("UNKNOWN", self.review_status())
                    # To record the same result again does not help here, because its Plan file is still missing.
                    self.assertIn("store the same Plan again, or make a new result with a new run or a new review: ",
                                  self.evaluate()[1]["independent-review"]["reason"])
                    # A record of another HEAD in the folder shows that the damaged file is old.
                    (path.parent / "independent-1.json").write_text(
                        json.dumps({"subject": {"pr_head_sha40": "9" * 40}}), encoding="utf-8")
                    self.assertEqual("SATISFIED", self.review_status())

    def test_the_context_of_a_review_shows_the_head_of_its_folder(self):
        whole = self.save("independent_review", "audits", "independent-1.json").read_bytes()
        folder = self.root / ".p_ases/audits/40/other"
        folder.mkdir()
        (folder / "independent-2.json").write_bytes(whole[:20])
        self.assertEqual("SATISFIED", self.review_status())
        (folder / "review-context-2.json").write_text(json.dumps({"head": HEAD}), encoding="utf-8")
        self.assertEqual("UNKNOWN", self.review_status())

    def test_a_review_of_another_head_that_names_this_head_does_not_count(self):
        path = self.save("independent_review", "audits", "independent-1.json")
        path.unlink()
        other = replace(self.record("independent_review", replace(self.subject, pr_head_sha40="9" * 40), "PASS"),
                        context_artifact_ref=f"{HEAD}.json")
        write_independent_review(path, other)
        self.assertIn(HEAD.encode(), path.read_bytes())
        self.assertEqual("MISSING", self.review_status())

    def test_a_cut_result_of_every_kind_is_unknown(self):
        for folder, name, condition in (
                ("verification", "2.json", "verification"), ("acceptance", "2.json", "acceptance"),
                ("audits", "self-2.json", "self-audit"), ("audits", "independent-2.json", "independent-review"),
                ("readiness", "2.json", "readiness")):
            with self.subTest(condition=condition):
                self.setUp()
                self.assertEqual("SATISFIED", self.evaluate()[1][condition]["status"])
                (self.root / ".p_ases" / folder / "40/x" / name).write_bytes(b"{")
                rows = self.evaluate()[1]
                self.assertEqual(("UNKNOWN", "WAITING"), (rows[condition]["status"], rows["merge"]["status"]))

    def test_old_reviews_are_read_a_fixed_number_of_times(self):
        reads, counts = [], []
        for number in (10, 20):
            folder = self.review_folder(head="9" * 40)
            for index in range(number):
                (folder / f"independent-{index}.json").write_bytes(b"{}")
            original = Path.read_bytes

            def read(path):
                if path.parent == folder:
                    reads.append(path)
                return original(path)

            reads.clear()
            with patch.object(Path, "read_bytes", read):
                self.assertEqual("SATISFIED", self.review_status())
            counts.append(len(reads))
        self.assertEqual(2 * counts[0], counts[1])

    def test_a_binding_of_an_older_adc_is_missing(self):
        self.binding = replace(self.binding, adc_sha256="9" * 64)
        rows = self.evaluate()[1]
        self.assertEqual(("MISSING", "the work binding belongs to an older ADC"),
                         (rows["binding"]["status"], rows["binding"]["reason"]))
        self.assertEqual("WAITING", rows["merge"]["status"])

    def test_a_pushed_head_or_worktree_difference_is_missing(self):
        for name, value in (("head", "e" * 40), ("clean", False)):
            with self.subTest(name=name):
                self.setUp()
                setattr(self, name, value)
                _result, rows = self.evaluate()
                self.assertEqual("MISSING", rows["pull-request"]["status"])
                self.assertEqual("WAITING", rows["merge"]["status"])

    def test_a_closed_issue_or_a_merged_pull_request_has_no_next_condition(self):
        self.issue_state = "closed"
        self.assertEqual(("CLOSED", None), tuple(self.evaluate()[0][key] for key in ("status", "next")))
        self.state_reason = "not_planned"
        self.assertIn("without completion", self.evaluate()[1]["issue"]["reason"])
        self.issue_state = "open"
        self.rows = [{"number": 64, "state": "closed", "merged_at": "2026-10-11T00:00:00Z", "head": {"sha": HEAD}}]
        self.assertEqual("MERGED", self.evaluate()[0]["status"])

    def test_an_issue_without_labels_gets_the_same_list_with_the_same_reads(self):
        subprocess.run(["git", "init", "-q", "-b", "issues/40"], cwd=self.root, check=True)
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-q",
                        "--allow-empty", "-m", "Start"], cwd=self.root, check=True)
        results = {}
        for labels in ((), ("phase:requirements",), ("kind:single", "phase:requirements")):
            requests = []

            def run(_client, method, endpoint, payload=None):
                requests.append((method, endpoint))
                if endpoint.endswith("/issues/40"):
                    return {"number": 40, "state": "open", "pull_request": None, "body": "Text", "comments": 1,
                            "repository_url": f"https://api.github.com/repos/{REPOSITORY}",
                            "sub_issues_summary": {"total": 0}, "labels": [{"name": name} for name in labels]}
                if "/issues/40/comments" in endpoint:
                    return [{"id": 1, "body": "Text", "user": {"id": 1}, "created_at": "2026-12-30T00:00:00Z",
                             "updated_at": "2026-12-30T00:00:00Z",
                             "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/40"}]
                raise GitHubError("offline")

            output = io.StringIO()
            with patch("p_ases.github.GitHub.request", run), \
                    patch("p_ases.github.GitHub._graphql", no_combined_read), contextlib.redirect_stdout(output):
                main(["delivery", "next", "40", "--repo", REPOSITORY, "--root", str(self.root)])
            results[labels] = json.loads(output.getvalue())["conditions"], sorted(requests)
        conditions, requests = results[()]
        self.assertEqual([name for name, _needs, _function in next_action.CONDITIONS],
                         [row["condition"] for row in conditions])
        self.assertEqual(("SATISFIED", "kind single, phase requirements"),
                         (conditions[0]["status"], conditions[0]["reason"]), conditions[0])
        self.assertEqual({"GET"}, {method for method, _endpoint in requests})
        for labels, result in results.items():
            with self.subTest(labels=labels):
                self.assertEqual((conditions, requests), result)

    def test_the_command_reports_unknown_as_a_failure_and_never_writes(self):
        requests = []

        def run(_client, method, endpoint, payload=None):
            requests.append(method)
            raise GitHubError("offline")

        before = sorted(self.root.rglob("*"))
        output = io.StringIO()
        with patch("p_ases.github.GitHub.request", run), patch("p_ases.github.GitHub._graphql", no_combined_read), \
                contextlib.redirect_stdout(output):
            code = main(["delivery", "next", "40", "--repo", REPOSITORY, "--root", str(self.root)])
        self.assertEqual((2, "UNKNOWN"), (code, json.loads(output.getvalue())["status"]))
        self.assertEqual({"GET"}, set(requests))
        self.assertEqual(before, sorted(self.root.rglob("*")))

        def write(state):
            state.github.create_issue_comment(40, "text")

        requests.clear()
        with patch("p_ases.github.GitHub.request", run), patch("p_ases.cli.next_conditions", write), \
                contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            self.assertNotEqual(0, main(["delivery", "next", "40", "--repo", REPOSITORY, "--root", str(self.root)]))
        self.assertEqual([], requests)


class RecordedIdentifierTests(unittest.TestCase):
    """`auto` and `--from-records` give the values of the saved records and never choose (REQ-AID-001)."""

    record = staticmethod(NextConditionTests.record)
    save = NextConditionTests.save

    def setUp(self):
        NextConditionTests.setUp(self)
        for path in self.root.rglob("*.json"):
            path.unlink()
        for name in ("spec.md", "tests.md", "oracle.md"):
            (self.root / name).write_text("REQ-AA-001: one.\n", encoding="utf-8")
        self.plan_path, self.plan = self.add_plan()
        self.subject = replace(self.subject, plan_sha256=self.plan.sha256).validate()
        self.paths = {name: self.save(name, folder, file) for name, folder, file in (
            ("verification", "verification", "1.json"), ("acceptance", "acceptance", "1.json"),
            ("self_audit", "audits", "self-1.json"), ("independent_review", "audits", "independent-1.json"),
            ("readiness", "readiness", "1.json"))}
        self.review_subject = UserReviewSubject(
            self.subject, self.record("readiness", self.subject, "PASS").sha256).validate()
        session = review_session_path(self.root, self.review_subject)
        write_review_session(session, UserReviewSession(self.review_subject, "2026-10-11T00:00:00Z"))
        snapshot = FeedbackSnapshot(self.review_subject, (), (), "2026-10-11T00:00:01Z")
        snapshot_path = feedback_snapshot_path(self.root, snapshot)
        write_feedback_snapshot(snapshot_path, snapshot)
        self.review_file = session.parent / f"{'1' * 64}-{'2' * 64}.result.json"
        self.review_file.write_text("{}", encoding="utf-8")
        self.expected = {"pr": 64, "head": HEAD, "plan": self.plan_path, **self.paths, "session": session,
                         "feedback_snapshot": snapshot_path, "user_review_record": self.review_file}
        self.pull = {"number": 64, "state": "open", "draft": False, "head": {"ref": "issues/40", "sha": HEAD}}
        self.adc = SimpleNamespace(pointer=SimpleNamespace(comment_id=77, sha256=ADC),
                                   contract=SimpleNamespace(sha256=ADC))
        self.binding_file = self.root / ".p_ases" / "state" / "40" / "pr-binding-000001.json"
        write_pr_binding(self.binding_file, self.pr_binding)
        self.requests, self.real, self.review_subjects, self.review_statuses = [], set(), {}, {}

    def add_plan(self, **changes):
        sources = tuple((kind, name, hashlib.sha256((self.root / name).read_bytes()).hexdigest()) for kind, name in (
            ("specification", "spec.md"), ("test_specification", "tests.md"), ("oracle", "oracle.md")))
        entry = PlanEntry.from_dict({
            "acceptance": changes.pop("acceptance", "exact"), "command": ["/usr/bin/python"], "environment": "local",
            "evidence_required": ["result"], "manual_procedure": "", "oracle_id": "ORA-AA-001",
            "req_id": "REQ-AA-001", "risk": "high", "target": "local", "test_id": "TST-AA-001"})
        plan = create_plan(**{
            "repository": REPOSITORY, "issue_number": 40, "adc_comment_id": 77, "adc_sha256": ADC,
            "source_digests": sources, "entries": (entry,),
            "required_req_ids": ("REQ-AA-001",), **changes})
        path = self.root / ".p_ases" / "plans" / "40" / f"{plan.sha256}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(plan.to_bytes())
        return path, plan

    def run_cli(self, *arguments):
        """Run the real command line with the records of this test, and return what the command received."""
        received = {}

        def capture(args, *_rest, **_options):
            received.update(vars(args))
            return 0

        def request(_client, method, endpoint, payload=None):
            self.requests.append(method)
            if endpoint.endswith("/pulls/64"):
                return self.pull
            raise GitHubError("offline")

        def approved_adc(client, *_rest):
            if isinstance(self.adc, Exception):
                raise self.adc
            # The search gets a client that cannot write, whatever a reader tries.
            with self.assertRaisesRegex(GitHubError, "does not permit GitHub writes"):
                client.request("POST", "repos/octo/repo/issues/40/comments", {"body": "text"})
            return {}, self.adc

        names = ("_verification_gate", "_verification_collect", "_verification_published", "_acceptance_template",
                 "_acceptance_validate", "_acceptance_publish", "_acceptance_verify", "_audit_self", "_self_form",
                 "_audit_independent", "_review_form", "_review_publish", "_delivery_readiness", "_delivery_final",
                 "_delivery_finalize", "_user_review_run", "_owner_authorization_plan_command", "_owner_authorization_commit_command")
        output, errors = io.StringIO(), io.StringIO()
        before = {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()}
        with contextlib.ExitStack() as stack:
            for name in names:
                stack.enter_context(patch.object(cli, name, side_effect=capture))
            for name, value in (("_approved_issue_adc", approved_adc),
                                ("_read_execution_identity", lambda *_args: self.binding),
                                ("pr_binding_path", lambda *_args, **_options: self.root),
                                ("read_pr_binding", lambda _path: self.pr_binding),
                                ("read_authorization_plan", lambda _path: self.approved),
                                ("_read_review_record", lambda path: (
                                    self.review_subjects.get(path, self.review_subject),
                                    SimpleNamespace(status=self.review_statuses.get(path, "APPROVED")), ""))):
                if name not in self.real:
                    stack.enter_context(patch.object(cli, name, side_effect=value))
            stack.enter_context(patch("p_ases.record_refs.head_sha40", side_effect=lambda _root: self.head))
            stack.enter_context(patch("p_ases.github.GitHub.request", request))
            stack.enter_context(patch("p_ases.github.GitHub._graphql", no_combined_read))
            stack.enter_context(contextlib.redirect_stdout(output))
            stack.enter_context(contextlib.redirect_stderr(errors))
            code = main([*map(str, arguments), "--repo", REPOSITORY, "--root", str(self.root)])
        self.assertEqual(before, {path: path.read_bytes() for path in self.root.rglob("*") if path.is_file()})
        self.assertLessEqual(set(self.requests), {"GET"})
        return code, received, output.getvalue(), errors.getvalue()

    SUBJECT = ("pr", "head", "plan")
    COMMANDS = {
        ("verification", "collect"): (SUBJECT, ("observation", "o.json")),
        ("verification", "validate"): (SUBJECT,), ("verification", "final"): (SUBJECT,),
        ("verification", "published"): (("verification",),),
        ("acceptance", "prepare"): (SUBJECT, ("artifact_type", "feature_e2e"), ("output", "o.json")),
        ("acceptance", "validate"): (SUBJECT, ("artifact_type", "feature_e2e"), ("observations", "o.json"),
                                     ("verification",)),
        ("acceptance", "publish"): (("acceptance",),), ("acceptance", "verify"): (("acceptance",),),
        ("audit", "self"): (SUBJECT, ("input", "i.json")), ("audit", "self-form"): (SUBJECT, ("output", "i.json")),
        ("audit", "independent"): (SUBJECT, ("input", "i.json"), ("--output-sha256", "0" * 64)),
        ("audit", "review-form"): (SUBJECT, ("output", "i.json")),
        ("audit", "review-publish"): (SUBJECT, ("input", "i.json")),
        ("delivery", "readiness"): ((*SUBJECT, "verification", "acceptance", "self_audit", "independent_review"),),
        ("delivery", "final"): ((*SUBJECT, "verification", "acceptance", "self_audit", "independent_review",
                                 "readiness", "user_review_record"),),
        ("delivery", "finalize"): (("pr",),),
        ("user-review", "start"): ((*SUBJECT, "readiness"),), ("user-review", "sync"): ((*SUBJECT, "readiness"),),
        ("user-review", "status"): ((*SUBJECT, "readiness"),),
    }

    def test_auto_gives_each_command_the_same_values_as_the_written_form(self):
        self.assertEqual(set(self.COMMANDS), set(record_refs.RUNS))
        for command, parts in self.COMMANDS.items():
            with self.subTest(command=command):
                short, written = [*command, 40], [*command, 40]
                for part in parts:
                    values = [self.expected.get(name) for name in part]
                    if part[0].startswith("--"):
                        short.extend(part)
                        written.extend(part)
                    elif None in values:
                        short.append(part[1])
                        written.append(part[1])
                    else:
                        short.append("auto")
                        written.extend(values)
                code, received, _output, errors = self.run_cli(*short)
                self.assertEqual(0, code)
                expected_code, expected, _output, no_errors = self.run_cli(*written)
                self.assertEqual((0, expected), (expected_code, received))
                self.assertEqual("", no_errors)
                filled = json.loads(errors)["filled_from_records"]
                names = {"result" if name not in received else name for part in parts for name in part
                         if name in self.expected}
                self.assertEqual({name: str(received[name]) for name in names},
                                 {name: str(value) for name, value in filled.items()})

    def test_a_record_that_differs_stops_before_the_command(self):
        def attribute(name, value):
            return lambda: setattr(self, name, value)

        other = "e" * 40
        cases = {
            "another contract comment": (attribute("adc", SimpleNamespace(
                pointer=SimpleNamespace(comment_id=78, sha256=ADC), contract=self.adc.contract)), "binding", "STALE"),
            "a new contract": (attribute("adc", SimpleNamespace(
                pointer=SimpleNamespace(comment_id=77, sha256="9" * 64), contract=self.adc.contract)),
                "binding", "STALE"),
            "an old pull request record": (attribute("pr_binding", replace(self.pr_binding, adc_sha256="9" * 64)),
                                           "pr", "STALE"),
            "another Issue": (attribute("pr_binding", replace(self.pr_binding, issue_number=41)), "pr", "STALE"),
            "another repository": (attribute("pr_binding", replace(self.pr_binding, repository="octo/other")),
                                   "pr", "STALE"),
            "a commit that is not pushed": (attribute("head", other), "head", "STALE"),
            "a HEAD without a record": (lambda: (self.pull["head"].update(sha=other), setattr(self, "head", other)),
                                        "head", "STALE"),
            "a closed pull request": (lambda: self.pull.update(state="closed"), "pr", "STALE"),
            "another branch": (lambda: self.pull["head"].update(ref="issues/41"), "pr", "STALE"),
            "no answer": (lambda: setattr(self, "pull", {}), "pr", "UNREADABLE"),
            "a changed source": (lambda: (self.root / "spec.md").write_text("REQ-AA-001: two.\n"), "plan", "STALE"),
            "no plan": (lambda: self.plan_path.unlink(), "plan", "MISSING"),
            **{f"a plan with another {name}": (
                lambda name=name, value=value: (self.plan_path.unlink(), self.add_plan(**{name: value})),
                "plan", "MISSING") for name, value in (
                    ("adc_comment_id", 78), ("adc_sha256", "9" * 64), ("issue_number", 41), ("repository", "octo/other"))},
            **{f"a result with another {name}": (
                lambda name=name, value=value: self.save(
                    "verification", "verification", "1.json", subject=replace(self.subject, **{name: value})),
                "verification", "STALE") for name, value in (("adc_comment_id", 78), ("repository", "octo/other"))},
            "two plans": (lambda: self.add_plan(acceptance="other"), "plan", "AMBIGUOUS"),
            "a renamed plan": (lambda: self.plan_path.rename(self.plan_path.with_name("0" * 64 + ".json")),
                               "plan", "INVALID"),
            "a damaged plan": (lambda: self.plan_path.write_text("{"), "plan", "INVALID"),
            "no result": (lambda: self.paths["verification"].unlink(), "verification", "MISSING"),
            "a result of another plan": (lambda: self.save(
                "verification", "verification", "1.json", subject=replace(self.subject, plan_sha256="7" * 64)),
                "verification", "STALE"),
            "a damaged result": (lambda: self.paths["verification"].write_text('{"head": "' + HEAD), "verification",
                                 "INVALID"),
            "an older result beside a destroyed one": (
                lambda: self.paths["verification"].with_name("2.json").write_text("{"), "verification", "INVALID"),
        }
        for name, (change, identifier, state) in cases.items():
            with self.subTest(name=name):
                self.setUp()
                change()
                code, received, output, _errors = self.run_cli(
                    "acceptance", "validate", 40, "auto", "feature_e2e", "o.json", "auto")
                result = json.loads(output)
                self.assertEqual((2, {}, "BLOCKED"), (code, received, result["status"]))
                problem = result["record_problem"]
                self.assertEqual((identifier, state, False), (
                    problem["identifier"], problem["state"], problem["new_approval_required"]), problem)
                self.assertTrue(problem["source"] and problem["next_step"], problem)
                self.assertIn(identifier, result["reasons"][0])
        self.setUp()
        self.head = other
        problem = json.loads(self.run_cli("user-review", "status", 40, "auto")[2])["record_problem"]
        self.assertEqual((HEAD, other, "Git"), (problem["expected"], problem["observed"], problem["source"]))
        self.assertIn("push the local commits", problem["next_step"])

    def test_the_error_of_a_real_reader_names_its_cause(self):
        """The readers wrap the first error in their own type. The state still names the first error."""
        def refused(cause):
            error = ADCError("the contract could not be checked")
            error.__cause__ = cause
            return error

        for name, identifier in (("read_pr_binding", "pr"), ("_read_execution_identity", "binding")):
            self.setUp()
            self.real = {name, "pr_binding_path"}
            self.binding_file.unlink()
            problem = json.loads(self.run_cli("verification", "final", 40, "auto")[2])["record_problem"]
            self.assertEqual((identifier, "MISSING"), (problem["identifier"], problem["state"]))
            self.assertRegex(problem["next_step"], "pr ensure|work bind")
        for cause, state, step in ((GitHubError("network down"), "UNREADABLE", "again when the source can be read"),
                                   (None, "INVALID", "publish an approved contract")):
            self.setUp()
            self.adc = refused(cause)
            problem = json.loads(self.run_cli("verification", "final", 40, "auto")[2])["record_problem"]
            self.assertEqual(("contract", state), (problem["identifier"], problem["state"]))
            self.assertIn(step, problem["next_step"])
        self.setUp()
        error = PlanError("frozen Plan source is unreadable")
        error.__cause__ = PermissionError("denied")
        with patch("p_ases.record_refs.verify_plan_sources", side_effect=error):
            problem = json.loads(self.run_cli("verification", "final", 40, "auto")[2])["record_problem"]
        self.assertEqual(("plan", "UNREADABLE"), (problem["identifier"], problem["state"]))

    def test_a_merged_pull_request_is_found_without_a_new_proof(self):
        """A main integration cannot be proven again after the merge. Only the number is needed (REQ-AID-001)."""
        self.real = {"pr_binding_path", "read_pr_binding"}
        self.pull.update(state="closed", merged=True)
        integrated = replace(self.pr_binding, current_base_sha40="d" * 40, execution_epoch_sha256="e" * 64,
                             main_integration_sha256="f" * 64, main_integration_comment_id=902).validate()
        newer = self.binding_file.with_name("pr-binding-000002.json")
        write_pr_binding(newer, integrated)
        code, received, _output, _errors = self.run_cli("delivery", "finalize", 40, "auto")
        self.assertEqual((0, 64, []), (code, received["pr"], self.requests))
        for changes, state in (({"pr_number": 65}, "AMBIGUOUS"), ({"issue_number": 41}, "STALE"),
                               ({"repository": "octo/other"}, "STALE"), (None, "INVALID")):
            newer.unlink()
            if changes is None:
                newer.write_text("{", encoding="utf-8")
            else:
                write_pr_binding(newer, replace(integrated, **changes))
            problem = json.loads(self.run_cli("delivery", "finalize", 40, "auto")[2])["record_problem"]
            self.assertEqual(("pr", state, "write the number of the merged pull request"), (
                problem["identifier"], problem["state"], problem["next_step"]))
            self.assertEqual(state != "AMBIGUOUS", problem["source"].endswith(newer.name))
        newer.unlink()
        self.binding_file.unlink()
        problem = json.loads(self.run_cli("delivery", "finalize", 40, "auto")[2])["record_problem"]
        self.assertEqual(("MISSING", "write the number of the merged pull request"),
                         (problem["state"], problem["next_step"]))

    def test_a_stopped_start_still_shows_the_comment_notice(self):
        self.head = "e" * 40
        output = json.loads(self.run_cli("user-review", "start", 40, "auto")[2])
        self.assertEqual(next_action.COMMENT_NOTICE, output["comment_notice"])
        self.assertNotIn("comment_notice", json.loads(self.run_cli("user-review", "status", 40, "auto")[2]))
        self.expected["session"].unlink()
        older = UserReviewSubject(replace(self.subject, pr_head_sha40="d" * 40), "1" * 64).validate()
        path = review_session_path(self.root, older)
        write_review_session(path, UserReviewSession(older, "2026-10-11T00:00:00Z"))
        output = json.loads(self.run_cli("user-review", "start", 40, "auto")[2])
        self.assertEqual(next_action.COMMENT_NOTICE, output["comment_notice"])
        path.unlink()
        self.assertNotIn("comment_notice", json.loads(self.run_cli("user-review", "start", 40, "auto")[2]))

    def test_an_unreadable_state_is_not_called_missing(self):
        with patch("p_ases.record_refs.newest_record", side_effect=PermissionError("denied")):
            problem = json.loads(self.run_cli("verification", "published", 40, "auto")[2])["record_problem"]
        self.assertEqual("UNREADABLE", problem["state"])
        self.pr_binding = replace(self.pr_binding, pr_number=65)
        problem = json.loads(self.run_cli("verification", "final", 40, "auto")[2])["record_problem"]
        self.assertEqual(("pr", "UNREADABLE", "GitHub"), tuple(problem[key] for key in (
            "identifier", "state", "source")))

    def test_the_newest_result_is_taken_and_its_status_is_left_to_the_gate(self):
        failed = self.save("verification", "verification", "2.json", status="FAIL")
        os.utime(failed, ns=(2**62, 2**62))
        self.assertEqual(failed, self.run_cli("verification", "published", 40, "auto")[1]["result"])
        # A result of an older HEAD never takes part.
        old = self.save("verification", "verification", "3.json",
                        subject=replace(self.subject, pr_head_sha40="e" * 40))
        os.utime(old, ns=(2**62 + 1, 2**62 + 1))
        self.assertEqual(failed, self.run_cli("verification", "published", 40, "auto")[1]["result"])

    def test_auto_is_one_word_in_the_place_of_all_values(self):
        for arguments in (("verification", "final", 40, 64, "auto", "plan.json"),
                          ("verification", "final", 40, "auto", "auto"), ("verification", "final", "auto"),
                          ("verification", "published", 40, "x", "auto"),
                          ("delivery", "finalize", 40, "auto", "auto"), ("delivery", "readiness", 40, "auto", "v.json")):
            with self.subTest(arguments=arguments), self.assertRaises(SystemExit), \
                    contextlib.redirect_stderr(io.StringIO()) as errors:
                main(list(map(str, arguments)))
            self.assertNotRegex(errors.getvalue(), r"\x00|\\x00")
        # The value of an option and a path that only ends with the word are ordinary text.
        received = self.run_cli("verification", "collect", 40, "auto", "./auto", "--output-file", "auto")[1]
        self.assertEqual((Path("auto"), Path("auto"), 64),
                         (received["observation"], received["output_file"], received["pr"]))
        received = self.run_cli("verification", "collect", "--output-file", "auto", 40, "auto", "o.json")[1]
        self.assertEqual((Path("auto"), Path("o.json"), 64, HEAD),
                         tuple(received[name] for name in ("output_file", "observation", "pr", "head")))
        received = self.run_cli("verification", "published", 40, "./auto")
        self.assertEqual((Path("auto"), ""), (received[1]["result"], received[3]))
        received = self.run_cli("verification", "final", 40, 64, HEAD, "./auto")
        self.assertEqual((Path("auto"), ""), (received[1]["plan"], received[3]))
        received = self.run_cli("user-review", "sync", 40, "--new-scope", "auto")[1]
        self.assertEqual((True, 64), (received["new_scope"], received["pr"]))
        self.assertEqual([], self.run_cli("verification", "final", 40, 64, HEAD, "plan.json")[3].splitlines())

    REVIEW = ("session", "readiness", "feedback_snapshot")
    MERGE = ("verification", "acceptance", "self_audit", "independent_review", "readiness", "user_review_record")

    def test_from_records_fills_an_approval_plan_and_its_commit(self):
        for operation, names in (("USER_REVIEW", self.REVIEW), ("USER_REVIEW_REWORK", self.REVIEW),
                                 ("PR_MERGE", ("pr", "head", "delivery_plan", *self.MERGE))):
            expected = {name: self.expected["plan" if name == "delivery_plan" else name] for name in names}
            with self.subTest(operation=operation):
                code, received, _output, _errors = self.run_cli(
                    "delivery", "owner-authorize-plan", operation, "--target-issue", 40, "--from-records",
                    "--output", "p.json")
                self.assertEqual((0, expected), (code, {name: received[name] for name in names}))
                unset = {"pr", "head", "delivery_plan", *self.REVIEW, *self.MERGE} - set(names)
                self.assertEqual({None}, {received[name] for name in unset})
                self.approved = {"operation": operation, "target_issue_number": 40, "pr_number": 64,
                                 "pr_head_sha40": HEAD}
                received = self.run_cli("delivery", "owner-authorize-commit", "--plan", "p.json", "--from-records")[1]
                self.assertEqual({name: value for name, value in expected.items() if name not in {"pr", "head"}},
                                 {name: received[name] for name in names if name not in {"pr", "head"}})

    def test_an_approved_plan_is_never_adapted_to_new_values(self):
        for change in ({"pr_number": 65}, {"pr_head_sha40": "e" * 40}):
            for operation in record_refs.OPERATIONS:
                with self.subTest(change=change, operation=operation):
                    self.approved = {"operation": operation, "target_issue_number": 40, "pr_number": 64,
                                     "pr_head_sha40": HEAD, **change}
                    code, received, output, _errors = self.run_cli(
                        "delivery", "owner-authorize-commit", "--plan", "p.json", "--from-records")
                    problem = json.loads(output)["record_problem"]
                    self.assertEqual((2, {}, "CHANGED_AFTER_APPROVAL", True), (
                        code, received, problem["state"], problem["new_approval_required"]))
                    self.assertEqual([*change.values()][0], problem["expected"])

    def test_a_change_on_github_after_the_approval_needs_a_new_approval(self):
        other = "e" * 40

        def contract(comment_id, digest):
            self.adc = SimpleNamespace(pointer=SimpleNamespace(comment_id=comment_id, sha256=digest),
                                       contract=self.adc.contract)

        cases = {
            "a pushed commit": (lambda: self.pull["head"].update(sha=other), "head", True),
            "a pushed commit that is also local": (
                lambda: (self.pull["head"].update(sha=other), setattr(self, "head", other)), "head", True),
            "a new contract": (lambda: contract(78, "9" * 64), "contract", True),
            "the same contract in a new comment": (lambda: contract(78, ADC), "binding", True),
            "a removed result": (lambda: self.paths["readiness"].unlink(), "readiness", True),
            "another local commit": (lambda: setattr(self, "head", other), "head", False),
            "a changed local file": (lambda: (self.root / "spec.md").write_text("two"), "plan", False),
            "a closed pull request": (lambda: self.pull.update(state="closed"), "pr", False),
        }
        for operation in record_refs.OPERATIONS:
            for name, (change, identifier, new_approval) in cases.items():
                with self.subTest(operation=operation, name=name):
                    self.setUp()
                    self.approved = {"operation": operation, "target_issue_number": 40, "pr_number": 64,
                                     "pr_head_sha40": HEAD, "details": {"adc_sha256": ADC}}
                    change()
                    code, received, output, _errors = self.run_cli(
                        "delivery", "owner-authorize-commit", "--plan", "p.json", "--from-records")
                    problem = json.loads(output)["record_problem"]
                    self.assertEqual((2, {}, identifier, new_approval), (
                        code, received, problem["identifier"], problem["new_approval_required"]), problem)
                    self.assertEqual(new_approval, problem["state"] == "CHANGED_AFTER_APPROVAL")

    def test_from_records_refuses_other_operations_and_mixed_values(self):
        for arguments, reason in (
                (("ADC_APPROVE", "--target-issue", 40), "does not support ADC_APPROVE"),
                (("USER_REVIEW",), "requires --target-issue"),
                (("USER_REVIEW", "--target-issue", 40, "--session", "s.json"), "mixed with explicit values: session"),
                (("PR_MERGE", "--target-issue", 40, "--head", HEAD), "mixed with explicit values: head")):
            with self.subTest(arguments=arguments):
                code, received, output, _errors = self.run_cli(
                    "delivery", "owner-authorize-plan", *arguments, "--from-records", "--output", "p.json")
                self.assertEqual((2, {}), (code, received))
                self.assertIn(reason, json.loads(output)["reasons"][0])
        self.approved = {"operation": "PR_MERGE", "target_issue_number": None}
        output = self.run_cli("delivery", "owner-authorize-commit", "--plan", "p.json", "--from-records")[2]
        self.assertIn("needs a plan that names its target Issue", json.loads(output)["reasons"][0])

    def test_the_review_files_must_belong_to_the_newest_readiness(self):
        cases = {"session": "MISSING", "feedback_snapshot": "MISSING", "user_review_record": "MISSING"}
        for name, state in cases.items():
            operation = "PR_MERGE" if name == "user_review_record" else "USER_REVIEW"
            with self.subTest(name=name):
                self.setUp()
                self.expected[name].unlink()
                problem = json.loads(self.run_cli(
                    "delivery", "owner-authorize-plan", operation, "--target-issue", 40, "--from-records",
                    "--output", "p.json")[2])["record_problem"]
                self.assertEqual((name, state), (problem["identifier"], problem["state"]))
        self.setUp()
        other = UserReviewSubject(self.subject, "0" * 64).validate()
        self.expected["session"].unlink()
        write_review_session(self.expected["session"], UserReviewSession(other, "2026-10-11T00:00:00Z"))
        problem = json.loads(self.run_cli("delivery", "owner-authorize-plan", "USER_REVIEW", "--target-issue", 40,
                                          "--from-records", "--output", "p.json")[2])["record_problem"]
        self.assertEqual("session", problem["identifier"])
        # The newest result of the same review is taken, and never one of another review.
        self.setUp()
        newest, foreign = (self.review_file.with_name(f"{digit * 64}-{'2' * 64}.result.json") for digit in "03")
        for number, path in enumerate((newest, foreign), 1):
            path.write_text("{}", encoding="utf-8")
            os.utime(path, ns=(2**62 + number, 2**62 + number))
        self.review_subjects = {foreign: other}
        self.assertEqual(newest, self.run_cli("delivery", "owner-authorize-plan", "PR_MERGE", "--target-issue", 40,
                                              "--from-records", "--output", "p.json")[1]["user_review_record"])

    def test_user_review_results_with_the_same_time_and_different_results_stop_the_plan(self):
        other = self.review_file.with_name(f"{'f' * 64}-{'2' * 64}.result.json")
        other.write_text("{}", encoding="utf-8")
        for path in (self.review_file, other):
            os.utime(path, ns=(2**62, 2**62))
        for status, stops in (("APPROVED", False), ("PENDING", True)):
            with self.subTest(status=status):
                self.review_statuses = {self.review_file: status}
                code, received, output, _errors = self.run_cli(
                    "delivery", "owner-authorize-plan", "PR_MERGE", "--target-issue", 40, "--from-records",
                    "--output", "p.json")
                self.assertEqual(2 if stops else 0, code)
                if stops:
                    self.assertEqual({}, received)
                    problem = json.loads(output)["record_problem"]
                    self.assertEqual(("user_review_record", "AMBIGUOUS"), (problem["identifier"], problem["state"]))
                    self.assertEqual(next_action.NEW_RESULT, problem["next_step"])

    def test_a_rework_sync_also_finds_the_session_and_the_feedback(self):
        received = self.run_cli("user-review", "sync", 40, "auto", "--rework-plan", "p.json")[1]
        self.assertEqual([self.expected[name] for name in self.REVIEW], [received[name] for name in self.REVIEW])
        received = self.run_cli("user-review", "sync", 40, "auto")[1]
        self.assertEqual([None, None], [received["session"], received["feedback_snapshot"]])
        for name in ("session", "feedback_snapshot"):
            received = self.run_cli("user-review", "sync", 40, "auto", "--rework-plan", "p.json",
                                    f"--{name.replace('_', '-')}", "x.json")[1]
            self.assertEqual({name: Path("x.json")}, {key: received[key] for key in ("session", "feedback_snapshot")
                                                      if received[key] is not None})


if __name__ == "__main__":
    unittest.main()
