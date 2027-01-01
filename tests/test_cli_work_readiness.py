from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases import cli, next_action
from p_ases.acceptance import AcceptanceObservation, AcceptanceResult, write_acceptance_result
from p_ases.audits import (
    AuditItem, IndependentReview, IndependentReviewV2, IndependentReviewV3, ReviewFindingV3,
    ReviewUnitResult, SelfAudit, write_independent_review, write_self_audit,
)
from p_ases.checkpoint import PRBinding
from p_ases.cli import _parser, main
from p_ases.delivery import ReadinessError, ReadinessResult, evaluate_readiness, write_readiness
from p_ases.evidence_store import VerificationSubject
from p_ases.execution import ExecutionBinding
from p_ases.github import GitHubError
from p_ases.owner_authorization import OwnerAuthorizationError
from p_ases.phases import IssueKind, Phase
from p_ases.profile import ProfileError
from p_ases.user_review import UserReviewSubject, review_session_path
from p_ases.verification import VerificationResult, write_verification_result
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
        self.adc = SimpleNamespace(contract=SimpleNamespace(sha256=ADC))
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

    def evaluate(self):
        def read(name, value):
            if name in self.unreadable:
                raise self.unreadable[name]
            return value() if callable(value) else value

        def state(_row):
            return read("issue_state", (IssueKind.SINGLE, self.phase, self.attention))

        github = SimpleNamespace(
            issue=lambda _number: read("issue", {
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
            result = next_action.next_conditions(next_action.State(github, self.root, 40, readers))
        return result, {row["condition"]: row for row in result["conditions"]}

    def test_only_the_merge_remains_when_every_gate_is_current(self):
        result, rows = self.evaluate()
        self.assertEqual(("INCOMPLETE", "merge", 0), (result["status"], result["next"], result["writes_performed"]))
        self.assertEqual({"merge"}, {name for name, row in rows.items() if row["status"] != "SATISFIED"})
        self.assertTrue(rows["merge"]["owner_approval_required"])
        self.assertEqual([name for name, _needs, _function in next_action.CONDITIONS], list(rows))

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
                self.assertRegex(row["next_step"], r"fix its findings in a new commit.*audit independent 40 64")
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


if __name__ == "__main__":
    unittest.main()
