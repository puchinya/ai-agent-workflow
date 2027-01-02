from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import time
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases import cli
from p_ases.audits import (
    AuditError, AuditItem, IndependentReview, IndependentReviewV2, IndependentReviewV3,
    ReviewFinding, ReviewFindingV3, ReviewUnitResult, SelfAudit,
    provenance_limits, published_digests, read_independent_review, read_self_audit, review_comment,
    write_independent_review, write_self_audit,
)
from p_ases.evidence_store import VerificationSubject
from p_ases.github import GitHubError
from p_ases.profile import ProfileError, load_profile


SUBJECT = VerificationSubject("owner/repo", 30, 73, 123, "a" * 64, "b" * 64, "c" * 40)


def project_config(required_checks=None):
    return {
        "schema_version": 2, "initialized": True, "project_name": "test-project",
        "components": [], "branch": {
            "prefix": "feature", "max_slug_length": 48, "cleanup_on_switch": [],
            "required_checks": required_checks or [{"name": "ci"}],
        },
        "workspace": {}, "milestones": {}, "hooks": {},
    }


class WorkReadinessTests(unittest.TestCase):
    def test_skipped_or_flaky_self_audit_items_never_count_as_pass(self):
        items = tuple(sorted((
            AuditItem("REQ-08", "PASS", ("one#sha256=" + "1" * 64,)),
            AuditItem("REQ-09", "SKIPPED", ("two#sha256=" + "2" * 64,)),
            AuditItem("checklist:01", "PASS", ("three#sha256=" + "3" * 64,)),
        ), key=lambda item: item.item_id))
        with self.assertRaises(AuditError):
            SelfAudit(SUBJECT, items).validate(("REQ-08", "REQ-09", "checklist:01"))

    def test_self_audit_requires_every_requirement_and_checklist_evidence(self):
        items = tuple(sorted((
            AuditItem("REQ-08", "PASS", ("evidence.json#sha256=" + "1" * 64,)),
            AuditItem("REQ-09", "PASS", ("evidence.json#sha256=" + "1" * 64,)),
            AuditItem("checklist:01", "PASS", ("pr.json#sha256=" + "2" * 64,)),
        ), key=lambda item: item.item_id))
        audit = SelfAudit(SUBJECT, items)
        required = ("REQ-08", "REQ-09", "checklist:01")
        audit.validate(required)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "self-audit.json"
            self.assertEqual(write_self_audit(path, audit, required), audit.sha256)
            self.assertEqual(read_self_audit(path), audit)
            with self.assertRaises(AuditError):
                write_self_audit(path, SelfAudit(SUBJECT, items[:-1]), required)
        with self.assertRaises(AuditError):
            SelfAudit(SUBJECT, items[:-1]).validate(required)

    def test_independent_review_requires_a_separate_context_and_round_trips(self):
        review = IndependentReview(
            subject=SUBJECT, reviewer_context_id="fresh-review-context",
            implementation_context_id="implementation-context", context_artifact_ref="review-context.json",
            context_artifact_sha256="4" * 64,
            findings=(ReviewFinding("A-01", "A", True, "Resolved with code evidence", "evidence.json#sha256=" + "5" * 64),),
            verdict="PASS",
        ).validate()
        expected_v1 = (
            b'{"context_artifact_ref":"review-context.json","context_artifact_sha256":"'
            + b"4" * 64
            + b'","findings":[{"description":"Resolved with code evidence","evidence_ref":"evidence.json#sha256='
            + b"5" * 64
            + b'","finding_id":"A-01","resolved":true,"severity":"A"}],'
            b'"implementation_context_id":"implementation-context","review_sha256":"'
            b'4ebef294128dae743add4ed3a26fe6bf256115c56ba22e5b91ecade1eb2dce3d'
            b'","reviewer_context_id":"fresh-review-context","schema":"PASES_INDEPENDENT_REVIEW_V1",'
            b'"subject":{"adc_comment_id":123,"adc_sha256":"' + b"a" * 64
            + b'","issue_number":30,"plan_sha256":"' + b"b" * 64
            + b'","pr_head_sha40":"' + b"c" * 40
            + b'","pr_number":73,"repository":"owner/repo"},"verdict":"PASS"}\n'
        )
        self.assertEqual(review.to_bytes(), expected_v1)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "independent-review.json"
            self.assertEqual(write_independent_review(path, review), review.sha256)
            self.assertEqual(read_independent_review(path), review)
        same_context = IndependentReview(
            SUBJECT, "same", "same", "review.json", "6" * 64, (), "PASS",
        )
        with self.assertRaises(AuditError):
            same_context.validate()

    def test_independent_review_v2_records_limited_provenance_without_blocking_review(self):
        review = IndependentReviewV2(
            subject=SUBJECT, reviewer_context_id="fresh-review-context",
            implementation_context_id="execution-binding:current", context_artifact_ref="review-context.json",
            context_artifact_sha256="7" * 64, findings=(), verdict="PASS",
            provenance_confidence="LIMITED", spawn_session_id=None, reviewer_id=None,
            implementation_binding_id=None,
        ).validate()
        self.assertEqual(review.provenance_confidence, "LIMITED")
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "independent-review-v2.json"
            self.assertEqual(write_independent_review(path, review), review.sha256)
            restored = read_independent_review(path)
            self.assertIsInstance(restored, IndependentReviewV2)
            self.assertEqual(restored, review)

    def test_independent_review_v2_accepts_matching_binding_and_rejects_mismatch(self):
        matching = IndependentReviewV2(
            subject=SUBJECT, reviewer_context_id="fresh-review-context",
            implementation_context_id="execution-binding:current", context_artifact_ref="review-context.json",
            context_artifact_sha256="8" * 64, findings=(), verdict="PASS",
            provenance_confidence="HIGH", spawn_session_id="spawn-123", reviewer_id=456,
            implementation_binding_id="execution-binding:current",
        ).validate()
        self.assertEqual(matching.provenance_confidence, "HIGH")
        mismatched = IndependentReviewV2(
            **{**matching.__dict__, "implementation_binding_id": "execution-binding:other"},
        )
        with self.assertRaisesRegex(AuditError, "binding ID"):
            mismatched.validate()

    def test_independent_review_v3_round_trips_child_unit_coverage_and_blocking_c(self):
        required = ("REQ-F01-016", "checklist:01", "checklist:02")
        review = IndependentReviewV3(
            subject=SUBJECT, reviewer_context_id="fresh-review-context",
            implementation_context_id="execution-binding:current", context_artifact_ref="review-context.json",
            context_artifact_sha256="b" * 64,
            review_units=tuple(ReviewUnitResult(item_id, "PASS", (f"evidence/{index}.json#sha256=" + str(index) * 64,))
                               for index, item_id in enumerate(required, start=1)),
            findings=(ReviewFindingV3("C-01", "C", False, "Reviewer-designated blocker",
                                      "evidence/c.json#sha256=" + "d" * 64, True),),
            verdict="CONCERNS", provenance_confidence="LIMITED", spawn_session_id=None,
            reviewer_id=None, implementation_binding_id=None,
        ).validate(required)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "independent-review-v3.json"
            self.assertEqual(write_independent_review(path, review), review.sha256)
            restored = read_independent_review(path)
            self.assertIsInstance(restored, IndependentReviewV3)
            self.assertEqual(restored, review)
            with self.assertRaisesRegex(AuditError, "cover every required review unit exactly"):
                restored.validate(required[:-1])

    def test_independent_review_v2_still_rejects_same_context_and_unresolved_blockers(self):
        same_context = IndependentReviewV2(
            subject=SUBJECT, reviewer_context_id="execution-binding:current",
            implementation_context_id="execution-binding:current", context_artifact_ref="review-context.json",
            context_artifact_sha256="9" * 64, findings=(), verdict="PASS",
            provenance_confidence="LIMITED", spawn_session_id=None, reviewer_id=None,
            implementation_binding_id=None,
        )
        with self.assertRaisesRegex(AuditError, "separate context"):
            same_context.validate()
        blocker = IndependentReviewV2(
            subject=SUBJECT, reviewer_context_id="fresh-review-context",
            implementation_context_id="execution-binding:current", context_artifact_ref="review-context.json",
            context_artifact_sha256="a" * 64,
            findings=(ReviewFinding("A-01", "A", False, "Unresolved", "review.md#A-01"),),
            verdict="PASS", provenance_confidence="LIMITED", spawn_session_id=None,
            reviewer_id=None, implementation_binding_id=None,
        )
        with self.assertRaisesRegex(AuditError, "unresolved A/B"):
            blocker.validate()

    def test_profile_rejects_unknown_settings_and_missing_trusted_app_id(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".agent").mkdir()
            path = root / ".agent" / "project.json"
            path.write_text(json.dumps(project_config()), encoding="utf-8")
            profile = load_profile(root)
            self.assertEqual(profile.branch_prefix, "feature")
            with self.assertRaises(ProfileError):
                profile.required_check_policy()
            path.write_text(json.dumps(project_config([{"name": "ci", "trusted_app_id": 789}])), encoding="utf-8")
            self.assertEqual(load_profile(root).required_check_policy().checks, (("ci", 789),))
            invalid = project_config()
            invalid["branch"]["surprise"] = "unknown"
            path.write_text(json.dumps(invalid), encoding="utf-8")
            with self.assertRaises(ProfileError):
                load_profile(root)


REPO = "octo/repo"
BINDING = "execution-binding:current"
REQUIRED = ("REQ-X-001", "checklist:01")
REVIEWED = VerificationSubject(REPO, 30, 55, 123, "a" * 64, "b" * 64, "c" * 40)
MENTION = "Ask @octocat.\n```\n<!-- x -->\n# Title\n````"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


class FakePullRequest:
    """One open pull request with comments. Only reads and the creation of a comment exist."""

    repo = REPO

    def __init__(self, head=REVIEWED.pr_head_sha40):
        self.head, self.comments, self.role = head, [], "OWNER"
        self.draft, self.text, self.lose_answer = False, "Closes #30", False

    def pull_request(self, number):
        repo = {"full_name": REPO}
        return {"number": number, "state": "open", "draft": self.draft, "body": self.text,
                "base": {"ref": "main", "sha": "d" * 40, "repo": repo},
                "head": {"ref": "work", "sha": self.head, "repo": repo}}

    def pull_conversation_comments(self, _number):
        return copy.deepcopy(self.comments)

    def create_issue_comment(self, number, body):
        assert number == REVIEWED.pr_number
        row = {"id": max([899, *(row["id"] for row in self.comments)]) + 1, "body": body,
               "author_association": self.role}
        self.comments.append(row)
        if self.lose_answer:
            raise GitHubError("connection lost")
        return row


class ReviewOutputTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "evidence.txt").write_bytes(b"inspected\n")
        self.evidence = f"evidence.txt#sha256={digest(b'inspected' + bytes([10]))}"
        self.file = self.root / "review.json"
        self.github = FakePullRequest()
        self.subject = REVIEWED
        for name, value in (("_read_execution_identity", object()), ("execution_identity_context_id", BINDING)):
            patcher = patch(f"p_ases.cli.{name}", return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch("p_ases.cli._audit_subject", side_effect=lambda *_args: (
            SimpleNamespace(), self.subject, REQUIRED, {"checklist:01": "The Oracle is checked"}))
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_command(self, verb, *options):
        name = {"review-form": "_review_form", "review-publish": "_review_publish",
                "independent": "_audit_independent"}[verb]
        args = cli._parser().parse_args([
            "audit", verb, "30", "55", self.subject.pr_head_sha40, "plan.json", str(self.file), *options])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = getattr(cli, name)(args, REPO, self.root, self.github)
        return status, json.loads(output.getvalue())

    def complete(self, **changes):
        """Act as the reviewer: complete the form and return the digest of the file."""
        if not self.file.exists():
            self.run_command("review-form")
        value = json.loads(self.file.read_bytes())
        value.update({"context_id": "reviewer", "session_description": "Read the diff.", "verdict": "PASS"})
        for unit in value["review_units"]:
            unit.update(status="PASS", evidence_refs=[self.evidence])
        value.update(changes)
        raw = json.dumps(value, indent=1).encode()
        self.file.write_bytes(raw)
        return digest(raw)

    def finding(self, **changes):
        return {"blocks_readiness": False, "description": "Fixed.", "evidence_ref": self.evidence,
                "finding_id": "F-1", "resolved": True, "severity": "D", **changes}

    def record(self, reported):
        return self.run_command("independent", "--output-sha256", reported)

    def assert_nothing_recorded(self):
        self.assertFalse((self.root / ".p_ases").exists())

    def test_the_form_has_the_subject_and_every_item_and_no_result(self):
        status, result = self.run_command("review-form")
        self.assertEqual((0, "FORM"), (status, result["status"]))
        self.assertEqual({"checklist:01": "The Oracle is checked"}, result["checklist_labels"])
        form = json.loads(self.file.read_bytes())
        self.assertEqual(REVIEWED.as_dict(), form["subject"])
        self.assertEqual(REVIEWED.pr_head_sha40, form["reviewed_head_sha40"])
        self.assertEqual([{"evidence_refs": [], "item_id": item, "status": ""} for item in REQUIRED],
                         form["review_units"])
        self.assertEqual(["", "", "", []], [form[name] for name in (
            "context_id", "session_description", "verdict", "findings")])
        self.assertEqual({"implementation_binding_id": BINDING, "reviewer_id": None, "spawn_session_id": None},
                         json.loads(form["provenance"]))
        # An incomplete form is no review, and a completed file is not replaced.
        raw = self.file.read_bytes()
        for command in (lambda: self.record(digest(raw)), lambda: self.run_command("review-publish")):
            with self.assertRaisesRegex(cli.CLIError, "incomplete"):
                command()
        self.assertEqual([], self.github.comments)
        self.complete()
        (self.root / "deep").mkdir()
        (self.root / "linked").symlink_to(self.root, target_is_directory=True)
        completed, self.file = self.file.read_bytes(), self.root / "linked" / "deep" / "form.json"
        with self.assertRaisesRegex(cli.CLIError, "symbolic link"):
            self.run_command("review-form")
        self.file = self.root / "review.json"
        with self.assertRaises(cli.CLIError):
            self.run_command("review-form")
        self.assertEqual(completed, self.file.read_bytes())
        self.assert_nothing_recorded()

    def test_the_unchanged_output_is_recorded_without_host_identifiers(self):
        reported = self.complete()
        raw = self.file.read_bytes()
        status, result = self.record(reported)
        self.assertEqual((0, "PASS", "NOT_PUBLISHED", None), (
            status, result["status"], result["publication"], result["publication_comment_id"]))
        self.assertEqual(reported, result["output_sha256"])
        self.assertEqual(raw, Path(result["context_artifact"]).read_bytes())
        review = read_independent_review(Path(result["path"]))
        self.assertEqual(reported, review.context_artifact_sha256)
        self.assertEqual("LIMITED", result["provenance_confidence"])
        self.assertIn("did not report: spawn_session_id, reviewer_id.", result["provenance_limits"][0])
        self.assertEqual(3, len(result["provenance_limits"]))

    def test_only_passing_results_of_the_same_commit_support_a_passing_item(self):
        good = {"command": ["python", "run.py"], "environment": "local", "exit_status": 0,
                "head_sha40": REVIEWED.pr_head_sha40, "observed_at": "2026-01-01T00:00:00+00:00",
                "results": {"t.one": "PASS", "t.two": "SKIPPED"}, "schema": "PASES_TEST_RESULTS_V1"}
        other = "d" * 40

        def complete(value, status="PASS"):
            raw = value if isinstance(value, bytes) else json.dumps(value).encode()
            (self.root / "results.json").write_bytes(raw)
            self.file.unlink(missing_ok=True)
            self.run_command("review-form")
            units = json.loads(self.file.read_bytes())["review_units"]
            for unit in units:
                unit.update(status="PASS", evidence_refs=[self.evidence])
            units[1].update(status=status, evidence_refs=[self.evidence, f"results.json#sha256={digest(raw)}"])
            return self.complete_units(units, status)

        for change, reason in (({"head_sha40": other}, f"belong to the commit {other}"),
                               ({"results": {"t.one": "FAIL", "t.two": "PASS"}, "exit_status": 1}, "did not pass.*: t.one"),
                               ({"results": {"t.one": "FAIL", "t.two": "PASS"}}, "did not pass.*: t.one"),
                               ({"exit_status": 1}, "exit status 1"), ({"results": {}}, "list no test"), (json.dumps(good).encode()[:-3], "cut off or damaged"),
                               (json.dumps(good).encode()[:150], "cut off or damaged")):
            with self.subTest(change=change):
                reported = complete(change if isinstance(change, bytes) else {**good, **change})
                for command in (lambda: self.record(reported), lambda: self.run_command("review-publish")):
                    with self.assertRaisesRegex(cli.CLIError, f"{REQUIRED[1]} is PASS, but the test results.*{reason}"):
                        command()
                self.assertEqual([], self.github.comments)
                self.assert_nothing_recorded()
        # A failed item can name the failed run, and a file of another kind has no such rule.
        reported = complete({**good, "exit_status": 1, "results": {"t.one": "FAIL"}}, "FAIL")
        self.assertEqual("FAIL", self.record(reported)[1]["status"])
        for value in ({"schema": "other", "exit_status": 1}, [1], b"a log, head_sha40", b"{ cut", good):
            self.assertEqual("PASS", self.record(complete(value))[1]["status"])

    def complete_units(self, units, verdict):
        value = json.loads(self.file.read_bytes())
        value.update(context_id="reviewer", session_description="Read the diff.", verdict=verdict, review_units=units)
        raw = json.dumps(value).encode()
        self.file.write_bytes(raw)
        return digest(raw)

    def test_a_change_of_any_part_stops_the_record(self):
        first = self.finding()
        reported = self.complete(findings=[first])
        original = json.loads(self.file.read_bytes())
        unit = original["review_units"][0]
        changes = {
            "verdict": {"verdict": "FAIL", "review_units": [{**unit, "status": "FAIL"}, original["review_units"][1]]},
            "severity": {"findings": [{**first, "severity": "A"}]},
            "description": {"findings": [{**first, "description": "Fixed "}]},
            "removed finding": {"findings": []},
            "added finding": {"findings": [first, self.finding(finding_id="F-2")]},
            "unit evidence": {"review_units": [{**unit, "evidence_refs": [self.evidence] * 2},
                                               original["review_units"][1]]},
            "session": {"session_description": "Read all files."},
        }
        for published in (False, True):
            if published:
                self.complete(findings=[first])
                self.run_command("review-publish")
            # Only one more byte at the end, with no other change.
            self.assertEqual(reported, self.complete(findings=[first]))
            self.file.write_bytes(self.file.read_bytes() + b"\n")
            with self.assertRaisesRegex(cli.CLIError, f"the reviewer reported {reported}"):
                self.record(reported)
            if published:
                with self.assertRaisesRegex(cli.CLIError, "differs from the newest result.*comment 900"):
                    self.record(digest(self.file.read_bytes()))
            self.assert_nothing_recorded()
            for name, change in changes.items():
                with self.subTest(change=name, published=published):
                    changed = self.complete(**{"findings": [first], **change})
                    with self.assertRaisesRegex(cli.CLIError, f"the reviewer reported {reported}"):
                        self.record(reported)
                    if published:
                        # A newly calculated digest does not hide the difference.
                        with self.assertRaisesRegex(cli.CLIError, "differs from the newest result.*comment 900"):
                            self.record(changed)
                    self.assert_nothing_recorded()

    def fill(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            status = cli._fill_digests(SimpleNamespace(input=self.file), self.root)
        return status, json.loads(output.getvalue())

    def test_the_author_of_an_audit_file_names_only_the_evidence_files(self):
        written = self.complete(findings=[self.finding()])
        expected = json.loads(self.file.read_bytes())
        self.assertEqual((0, "UNCHANGED", written), (lambda row: (row[0], row[1]["status"], row[1]["output_sha256"]))(
            self.fill()))
        self.assertEqual(written, digest(self.file.read_bytes()))
        units = [{**unit, "evidence_refs": ["evidence.txt", self.evidence]} for unit in expected["review_units"]]
        text = "確認した。"
        self.complete(review_units=units, findings=[self.finding(evidence_ref="evidence.txt", description=text)])
        status, result = self.fill()
        self.assertEqual((0, "FILLED", ["evidence.txt"] * (len(units) + 1)), (status, result["status"], result["filled"]))
        self.assertEqual(result["output_sha256"], digest(self.file.read_bytes()))
        value = json.loads(self.file.read_bytes())
        self.assertEqual({**expected, "findings": [self.finding(description=text)], "review_units": [
            {**unit, "evidence_refs": [self.evidence] * 2} for unit in units]}, value)
        self.assertIn(text.encode(), self.file.read_bytes())
        self.assertEqual("UNCHANGED", self.fill()[1]["status"])
        self.assertEqual([], [path.name for path in self.root.iterdir() if path.name.endswith(".tmp")])

    def test_a_wrong_or_unsafe_evidence_file_changes_nothing(self):
        (self.root / "linked.txt").symlink_to(self.root / "evidence.txt")
        self.complete()
        units = json.loads(self.file.read_bytes())["review_units"]
        for reference, reason in (("missing.txt", "missing"), ("../evidence.txt", "canonical"),
                                  (str(self.root / "evidence.txt"), "canonical"), ("linked.txt", "symbolic link"),
                                  (f"evidence.txt#sha256={'0' * 64}", "digest changed"), (5, "must be text"),
                                  (self.file.name, "cannot be its own evidence")):
            with self.subTest(reference=reference):
                # The first reference is complete-able, so a partial change would be visible.
                self.complete(review_units=[{**units[0], "evidence_refs": ["evidence.txt", reference]}, *units[1:]])
                before = self.file.read_bytes()
                with self.assertRaisesRegex(cli.CLIError, reason):
                    self.fill()
                self.assertEqual(before, self.file.read_bytes())
        self.complete()
        value = json.loads(self.file.read_bytes())
        for change in ({"schema": "OTHER"}, {"schema": ["OTHER"]}, {"review_units": None}, {"review_units": [{}]}, {"findings": [{}]}):
            self.file.write_text(json.dumps({**value, **change}), encoding="utf-8")
            with self.subTest(change=change), self.assertRaises(cli.CLIError):
                self.fill()

    def test_the_completed_file_replaces_the_old_one_in_one_step(self):
        self.complete()
        units = json.loads(self.file.read_bytes())["review_units"]
        self.complete(review_units=[{**unit, "evidence_refs": ["evidence.txt"]} for unit in units])
        self.file.chmod(0o600)
        # Windows has no owner-only mode, so the test compares with the mode that the system really set.
        mode, before = self.file.stat().st_mode, self.file.read_bytes()
        with patch("p_ases.cli.os.replace", side_effect=OSError("full")), self.assertRaises(OSError):
            self.fill()
        self.assertEqual(before, self.file.read_bytes())
        self.assertEqual([], [path.name for path in self.root.iterdir() if path.name.endswith(".tmp")])
        self.fill()
        self.assertEqual(mode, self.file.stat().st_mode)

    def test_a_result_that_is_recorded_again_is_the_newest_one(self):
        """A failed result must win again when it is the last one, also with the bytes of an earlier one."""
        from p_ases.audits import read_self_audit
        from p_ases.next_action import newest_record

        args = cli._parser().parse_args(["audit", "self", *map(str, (30, 55, self.subject.pr_head_sha40, "plan.json",
                                                                     self.file))])
        state = SimpleNamespace(root=self.root, issue_number=30, values={
            "pr": {"number": 55, "head": {"sha": self.subject.pr_head_sha40}},
            "adc": SimpleNamespace(contract=SimpleNamespace(sha256=self.subject.adc_sha256))})
        for number, status in enumerate(("FAIL", "PASS", "FAIL", "PASS"), 1):
            self.file.write_text(json.dumps({
                "schema": "PASES_SELF_AUDIT_INPUT_V1", "subject": self.subject.as_dict(), "items": [
                    {"item_id": item, "status": status, "evidence_refs": [self.evidence]} for item in REQUIRED]}))
            with contextlib.redirect_stdout(io.StringIO()), patch("p_ases.cli._audit_subject", return_value=(
                    SimpleNamespace(pointer=SimpleNamespace(comment_id=1)), self.subject, REQUIRED, {})):
                cli._audit_self(args, REPO, self.root, self.github)
            path, value = newest_record(state, "audits", "self-*.json", read_self_audit)
            self.assertEqual(status, value.status)
            # Keep the order of the steps visible on a file system with coarse times.
            self.assertGreater(path.stat().st_mtime_ns, number)
            os.utime(path, ns=(number, number))
        # Each result that `auto` can find is saved through the function that keeps this order.
        source = Path(cli.__file__).read_text(encoding="utf-8")
        for name in ("verification_result", "acceptance_result", "self_audit", "independent_review", "readiness"):
            calls = re.findall(rf"(.*)\n +write_{name}\((\w+), ", source)
            self.assertTrue(calls, name)
            for before, path in calls:
                self.assertEqual(f"with _newest_result({path}):", before.strip())
        record = self.root / "review.result.json"
        cli._write_immutable(record, b"{}")
        os.utime(record, ns=(1, 1))
        cli._write_immutable(record, b"{}")
        self.assertGreater(record.stat().st_mtime_ns, 1)

    def test_the_self_audit_form_has_the_subject_and_no_result(self):
        args = cli._parser().parse_args(["audit", "self-form", "30", "55", self.subject.pr_head_sha40, "plan.json",
                                         str(self.file)])
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(0, cli._self_form(args, REPO, self.root, self.github))
        self.assertEqual({"checklist:01": "The Oracle is checked"}, json.loads(output.getvalue())["checklist_labels"])
        form = json.loads(self.file.read_bytes())
        self.assertEqual({"schema": "PASES_SELF_AUDIT_INPUT_V1", "subject": REVIEWED.as_dict(), "items": [
            {"item_id": item, "status": "", "evidence_refs": []} for item in REQUIRED]}, form)
        args = cli._parser().parse_args(["audit", "self", *map(str, (30, 55, self.subject.pr_head_sha40, "plan.json",
                                                                     self.file))])
        with self.assertRaises(ValueError):
            cli._audit_self(args, REPO, self.root, self.github)
        self.assert_nothing_recorded()
        for row in form["items"]:
            row.update(status="PASS", evidence_refs=["evidence.txt"])
        self.file.write_text(json.dumps(form), encoding="utf-8")
        self.fill()
        output = io.StringIO()
        with contextlib.redirect_stdout(output), patch("p_ases.cli._audit_subject", return_value=(
                SimpleNamespace(pointer=SimpleNamespace(comment_id=1)), self.subject, REQUIRED, {})):
            self.assertEqual(0, cli._audit_self(args, REPO, self.root, self.github))
        self.assertEqual("PASS", json.loads(output.getvalue())["status"])
        self.github.head = "f" * 40
        args.output = self.root / "other.json"
        with self.assertRaisesRegex(cli.CLIError, "differs from the current GitHub PR HEAD"):
            cli._self_form(args, REPO, self.root, self.github)
        self.assertFalse(args.output.exists())

    def test_a_review_of_another_subject_is_refused(self):
        other = {"pr_number": 56, "pr_head_sha40": "e" * 40, "adc_comment_id": 124, "adc_sha256": "e" * 64,
                 "plan_sha256": "e" * 64, "issue_number": 31, "repository": "octo/other"}
        for name, value in other.items():
            with self.subTest(field=name):
                reported = self.complete(subject={**REVIEWED.as_dict(), name: value})
                for command in (lambda: self.record(reported), lambda: self.run_command("review-publish")):
                    with self.assertRaisesRegex(cli.CLIError, f"another subject: {name}$"):
                        command()
        reported = self.complete(subject=REVIEWED.as_dict(), reviewed_head_sha40="e" * 40)
        with self.assertRaisesRegex(cli.CLIError, "another subject: reviewed_head_sha40$"):
            self.record(reported)
        # The whole command names an old HEAD, and the file agrees with it.
        reported = self.complete(reviewed_head_sha40=REVIEWED.pr_head_sha40)
        self.github.head = "f" * 40
        def form():
            self.file, complete = self.root / "other.json", self.file
            try:
                self.run_command("review-form")
            finally:
                self.assertFalse(self.file.exists())
                self.file = complete

        def refused(message):
            for command in (form, lambda: self.record(reported), lambda: self.run_command("review-publish")):
                with self.assertRaisesRegex(cli.CLIError, message):
                    command()

        refused("differs from the current GitHub PR HEAD")
        self.github.head, self.github.draft = REVIEWED.pr_head_sha40, True
        refused("closed, draft")
        self.github.draft, self.github.text = False, "No link"
        refused("Issue association is invalid")
        self.assertEqual([], self.github.comments)
        self.assert_nothing_recorded()

    def test_the_published_result_is_compared(self):
        reported = self.complete(findings=[self.finding(description=MENTION)])
        status, result = self.run_command("review-publish")
        self.assertEqual((0, "PUBLISHED", reported, 900), (
            status, result["status"], result["output_sha256"], result["comment_id"]))
        self.assertEqual(900, self.run_command("review-publish")[1]["comment_id"])
        self.assertEqual(1, len(self.github.comments))
        self.assertEqual(("MATCH", 900), tuple(self.record(reported)[1][name] for name in (
            "publication", "publication_comment_id")))
        body = self.github.comments[0]["body"]
        self.github.comments[0]["body"] = body.replace("\n", "\r\n") + "\r\n"
        self.assertEqual("MATCH", self.record(reported)[1]["publication"])
        for changed in (body.replace("Review: PASS", "Review: FAIL"), body + "\nMore"):
            self.github.comments[0]["body"] = changed
            with self.assertRaisesRegex(cli.CLIError, "differs from the newest result"):
                self.record(reported)
        # The same output can be published again after its comment was edited or deleted.
        self.assertEqual(901, self.run_command("review-publish")[1]["comment_id"])
        self.assertEqual(901, self.record(reported)[1]["publication_comment_id"])
        self.github.comments.clear()
        self.assertEqual(900, self.run_command("review-publish")[1]["comment_id"])
        self.assertEqual("MATCH", self.record(reported)[1]["publication"])

    def test_only_the_newest_result_for_the_subject_counts(self):
        reported = self.complete()
        self.run_command("review-publish")
        amended = self.complete(session_description="Read the diff again.")
        self.run_command("review-publish")
        self.assertEqual(("MATCH", 901), tuple(self.record(amended)[1][name] for name in (
            "publication", "publication_comment_id")))
        self.complete()
        with self.assertRaisesRegex(cli.CLIError, "comment 901"):
            self.record(reported)
        with self.assertRaisesRegex(cli.CLIError, "a newer result replaced"):
            self.run_command("review-publish")
        self.assertEqual(2, len(self.github.comments))
        # A moved first line stops the record. A deleted comment cannot be seen: this limit is documented.
        newest = self.github.comments[1]["body"]
        for moved in (" " + newest, "Text\n" + newest):
            self.github.comments[1]["body"] = moved
            with self.assertRaisesRegex(cli.CLIError, "comment 901: .*cannot be read"):
                self.record(reported)
        del self.github.comments[1]
        self.assertEqual(900, self.record(reported)[1]["publication_comment_id"])
        # A result for an earlier HEAD and ordinary comments do not take part.
        self.github.comments[:] = [
            {"id": 1, "body": "<!-- PASES_INDEPENDENT_REVIEW_OUTPUT_V1 broken", "author_association": "OWNER"},
            {"id": 2, "body": f"<!-- PASES_INDEPENDENT_REVIEW_OUTPUT_V1 output_sha256={'0' * 64} "
                              f"subject_sha256={'0' * 64} -->\nold", "author_association": "OWNER"},
            {"id": 3, "body": None, "author_association": "OWNER"},
            {"id": 4, "body": "## Independent Review: FAIL", "author_association": "OWNER"}]
        with self.assertRaisesRegex(cli.CLIError, "comment 1: .*cannot be read; let the reviewer publish"):
            self.record(reported)
        self.github.comments[0]["author_association"] = "NONE"
        self.assertEqual("NOT_PUBLISHED", self.record(reported)[1]["publication"])

    def test_a_publication_repairs_an_unreadable_comment_and_ignores_copies(self):
        reported = self.complete()
        self.run_command("review-publish")
        body = self.github.comments[0]["body"]
        self.github.comments.append({"id": 950, "body": body, "author_association": "NONE"})
        self.assertEqual(900, self.run_command("review-publish")[1]["comment_id"])
        self.github.comments.append({
            "id": 960, "body": "<!-- PASES_INDEPENDENT_REVIEW_OUTPUT_V1 broken", "author_association": "MEMBER"})
        with self.assertRaisesRegex(cli.CLIError, "comment 960: .*publish the result again"):
            self.record(reported)
        self.assertEqual(961, self.run_command("review-publish")[1]["comment_id"])
        self.assertEqual(961, self.record(reported)[1]["publication_comment_id"])
        # An unreadable comment does not make a replaced output current again.
        self.complete(session_description="Read the diff again.")
        self.run_command("review-publish")
        self.github.comments.append({**self.github.comments[2], "id": 970})
        self.complete()
        with self.assertRaisesRegex(cli.CLIError, "a newer result replaced"):
            self.run_command("review-publish")
        # A lost answer is repaired by the next read, and a failed post is reported.
        self.github.comments.clear()
        self.github.lose_answer = True
        self.assertEqual(900, self.run_command("review-publish")[1]["comment_id"])
        self.github.comments.clear()
        with patch.object(self.github, "create_issue_comment", side_effect=GitHubError("refused")), \
                self.assertRaisesRegex(GitHubError, "refused"):
            self.run_command("review-publish")

    def test_a_fixable_finding_is_published_but_not_recorded(self):
        reported = self.complete(findings=[self.finding(resolved=False, description="A small problem")])
        self.assertEqual("PASS", self.run_command("review-publish")[1]["verdict"])
        self.assertIn("#### `F-1`: D, not resolved", self.github.comments[0]["body"])
        with self.assertRaisesRegex(cli.CLIError, "without a reason: F-1;"):
            self.record(reported)
        self.assert_nothing_recorded()

    def test_a_comment_of_an_outsider_does_not_count(self):
        reported = self.complete()
        for role in ("NONE", "CONTRIBUTOR", None):
            self.github.comments[:] = [{
                "id": 5, "author_association": role,
                "body": f"<!-- PASES_INDEPENDENT_REVIEW_OUTPUT_V1 output_sha256={'0' * 64} "
                        f"subject_sha256={REVIEWED.sha256} -->"}]
            self.assertEqual("NOT_PUBLISHED", self.record(reported)[1]["publication"])
        for role in ("OWNER", "MEMBER", "COLLABORATOR"):
            self.github.comments[0]["author_association"] = role
            with self.assertRaisesRegex(cli.CLIError, "comment 5"):
                self.record(reported)
        self.github.comments[:], self.github.role = [], "NONE"
        with self.assertRaisesRegex(cli.CLIError, "not the newest result of a repository member"):
            self.run_command("review-publish")

    def test_a_matching_digest_does_not_prove_the_author(self):
        provenance = {"implementation_binding_id": BINDING, "reviewer_id": "r", "spawn_session_id": "s"}
        for missing in ((), ("reviewer_id",), ("spawn_session_id",), ("implementation_binding_id",), tuple(provenance)):
            with self.subTest(missing=missing):
                self.github.comments.clear()
                reported = self.complete(provenance=json.dumps(
                    {**provenance, **dict.fromkeys(missing)}, sort_keys=True, separators=(",", ":")))
                publication = self.run_command("review-publish")[1]
                result = self.record(reported)[1]
                self.assertEqual(publication["provenance_limits"], result["provenance_limits"])
                self.assertEqual(publication["provenance_confidence"], result["provenance_confidence"])
                self.assertEqual(("MATCH", "LIMITED" if missing else "HIGH"), (
                    result["publication"], result["provenance_confidence"]))
                for name in missing:
                    self.assertIn(name, result["provenance_limits"][0])
                if not missing:
                    self.assertIn("did not verify them", result["provenance_limits"][0])
                body = self.github.comments[0]["body"]
                self.assertIn(f"Confidence in the origin: {result['provenance_confidence']}", body)
                for limit in result["provenance_limits"]:
                    self.assertIn(limit, body)
                self.assertIn("does not show who wrote", " ".join(result["provenance_limits"]))
                self.assertIn("same GitHub account", " ".join(result["provenance_limits"]))

    def test_the_comment_shows_the_result_and_keeps_reviewer_text_literal(self):
        reason = "Cannot be fixed in this work: the owner must decide"
        self.complete(findings=[self.finding(description=MENTION),
                                self.finding(finding_id="F-2", resolved=False, description=reason)])
        self.run_command("review-publish")
        body = self.github.comments[0]["body"]
        self.assertEqual((digest(self.file.read_bytes()), REVIEWED.sha256), published_digests(body))
        for text in ("## Independent Review: PASS", f"HEAD: `{REVIEWED.pr_head_sha40}`", "comment 123", f"Plan: `{REVIEWED.plan_sha256}`",
                     "- `REQ-X-001`: PASS (`evidence.txt`)", "- `checklist:01`: PASS (`evidence.txt`)",
                     "#### `F-1`: D, resolved", "#### `F-2`: D, not resolved", "```text\nRead the diff.\n```",
                     f"`````text\n{MENTION}\n`````", reason):
            self.assertIn(text, body)
        self.assertIsNone(published_digests("text " + body))
        started = time.perf_counter()
        self.assertIsNone(published_digests("\n" * 65000 + "x"))
        self.assertLess(time.perf_counter() - started, 2)
        review = read_independent_review(Path(self.record(digest(self.file.read_bytes()))[1]["path"]))
        text = "a\u2028b\x0cc\x85d"
        self.assertIn(f"```text\n{text}\ne\nf\n```", review_comment(review, text + "\r\ne\rf"))
        blocking = ReviewFindingV3("F`<b>@x\n# T", "C", False, "Text", "evidence", True)
        body = review_comment(replace(review, findings=(blocking,), verdict="FAIL"), "Text")
        self.assertIn("\n#### `F'<b>@x # T`: C, not resolved, blocks Readiness\n", body)
        with self.assertRaises(AuditError):
            published_digests("<!-- PASES_INDEPENDENT_REVIEW_OUTPUT_V1 x -->")

    def test_a_failed_review_is_published_and_a_long_one_is_refused(self):
        rows = json.loads(self.file.read_bytes())["review_units"] if self.complete() else []
        self.complete(verdict="FAIL", review_units=[{**rows[0], "status": "FAIL"}, rows[1]])
        status, result = self.run_command("review-publish")
        self.assertEqual((0, "FAIL"), (status, result["verdict"]))
        self.assertIn("`REQ-X-001`: FAIL", self.github.comments[0]["body"])
        reported = self.complete(session_description="x" * 65536)
        with self.assertRaisesRegex(cli.CLIError, "at most 65536"):
            self.run_command("review-publish")
        self.assertEqual(1, len(self.github.comments))
        self.github.comments.clear()
        self.assertEqual("NOT_PUBLISHED", self.record(reported)[1]["publication"])
        for character in ("\0", "\x0c", "\x1b", "\ud800"):
            for changes in ({"session_description": f"a{character}b"}, {"context_id": f"a{character}b"},
                            {"findings": [self.finding(description=f"a{character}b")]}, {f"a{character}b": ""}):
                with self.subTest(character=character, changes=changes):
                    reported = self.complete(**changes)
                    for command in (lambda: self.record(reported), lambda: self.run_command("review-publish")):
                        with self.assertRaisesRegex(cli.CLIError, "control character"):
                            command()
                    self.file.unlink()
        self.assertEqual(0, self.record(self.complete(session_description="a\tb\r\nc"))[0])
        self.assertEqual([], self.github.comments)

    def test_saved_reviews_of_every_format_stay_readable(self):
        common = {"subject": REVIEWED, "reviewer_context_id": "reviewer", "implementation_context_id": BINDING,
                  "context_artifact_ref": "context.json", "context_artifact_sha256": "e" * 64}
        findings = (ReviewFinding("F-1", "C", True, "Text", "evidence"),)
        self.complete()
        third = read_independent_review(Path(self.record(digest(self.file.read_bytes()))[1]["path"]))
        reviews = (
            IndependentReview(**common, findings=findings, verdict="PASS"),
            IndependentReviewV2(**common, findings=findings, verdict="PASS", provenance_confidence="LIMITED",
                                spawn_session_id=None, reviewer_id=None, implementation_binding_id=None),
            third)
        for number, review in enumerate(reviews, 1):
            path = self.root / f"saved-{number}.json"
            write_independent_review(path, review)
            self.assertEqual(review, read_independent_review(path))
            self.assertEqual(f"PASES_INDEPENDENT_REVIEW_V{number}", json.loads(path.read_bytes())["schema"])
        self.assertIsInstance(third, IndependentReviewV3)
        self.assertEqual(3, len(provenance_limits(reviews[1])))
        self.assertTrue(review_comment(third, "Text"))

    def test_the_commands_reach_their_functions(self):
        for verb, name, options in (("review-form", "_review_form", ()), ("review-publish", "_review_publish", ()),
                                    ("independent", "_audit_independent", ("--output-sha256", "0" * 64))):
            with self.subTest(verb=verb), patch(f"p_ases.cli.{name}", return_value=7) as function:
                self.assertEqual(7, cli.main([
                    "audit", verb, "30", "55", "c" * 40, "plan.json", "file.json", "--repo", REPO,
                    "--root", str(self.root), *options]))
                function.assert_called_once()

    def test_the_digest_of_the_reviewer_is_required(self):
        with contextlib.redirect_stderr(io.StringIO()) as error, self.assertRaises(SystemExit):
            self.run_command("independent")
        self.assertIn("--output-sha256", error.getvalue())
        reported = self.complete()
        self.assertEqual(0, self.record(reported.upper())[0])
        with contextlib.redirect_stderr(io.StringIO()) as error, self.assertRaises(SystemExit):
            self.record(reported[:12])
        self.assertIn("64 hexadecimal digits", error.getvalue())


if __name__ == "__main__":
    unittest.main()
