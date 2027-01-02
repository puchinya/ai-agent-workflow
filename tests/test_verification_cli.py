from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import shutil
import signal
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases import cli, delivery_run, test_evidence, verification
from p_ases.adc import ADCPointer
from p_ases.evidence_store import EvidenceRecord, VerificationSubject, evidence_path, write_evidence
from p_ases.execution import ExecutionBinding, write_binding
from p_ases.checkpoint import PRBinding, write_pr_binding
from p_ases.operation_metrics import current_metrics
from p_ases.verification import VerificationResult, write_verification_result
from p_ases.work import execution_binding_path, _pr_binding_version_path

REAL_READ_JSON = cli._read_json


class FakePullRequestGitHub:
    def __init__(self):
        self.current_head = "b" * 40
        self.head_reads: list[str] = []
        self.head_sequence: list[str] = []
        self.comments_created = 0

    def pull_request(self, number):
        if self.head_sequence:
            self.current_head = self.head_sequence.pop(0)
        self.head_reads.append(self.current_head)
        return {
            "number": number, "state": "open", "draft": False,
            "body": "Implementation details.\n\nCloses #29\n",
            "base": {"ref": "pases/adc-core", "sha": "c" * 40,
                     "repo": {"full_name": "owner/repo"}},
            "head": {"ref": "pases/verification", "sha": self.current_head,
                     "repo": {"full_name": "owner/repo"}},
        }

    def check_runs_for_ref(self, _head):
        return []

    def create_issue_comment(self, _issue, _body):
        self.comments_created += 1
        return {"id": self.comments_created}

    def issue_comments(self, _issue):
        return []

    def issue_comment(self, _issue, _comment):
        raise AssertionError("no result should be published for a stale PR HEAD")


class VerificationCLITests(unittest.TestCase):
    def test_verification_rejects_changed_paths_outside_approved_scope(self):
        args = SimpleNamespace(issue=40, plan=Path("plan.json"), pr=64, head="b" * 40)
        report = {
            "status": "BLOCKED",
            "blockers": ["committed changed paths are outside the approved edit set: docs/spec.md"],
        }
        with patch.object(cli, "verify_adc", return_value=object()), \
                patch.object(cli, "_require_current_adopted_generation"), \
                patch.object(cli, "_load_plan", return_value=(object(), (), (), ())), \
                patch.object(cli, "_subject", return_value=object()), \
                patch.object(cli, "_readback_current_pr", return_value={}), \
                patch.object(cli, "_read_execution_identity", return_value=object()), \
                patch.object(cli, "approved_path_scope", return_value=report) as scope_audit:
            with self.assertRaisesRegex(cli.CLIError, "scope audit blocked Verification.*docs/spec.md"):
                cli._calculate_verification(args, "octo/repo", ROOT, object())
        scope_audit.assert_called_once()

    def test_normative_req_ids_combine_adc_and_canonical_source_ids(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            specification = root / "spec.md"
            test_specification = root / "tests.md"
            specification.write_text(
                "### 3.1 REQ-DOC-001 Stable document IDs\n\n"
                "REQ-06: Legacy ADC-era requirement remains accepted.\n",
                encoding="utf-8",
            )
            test_specification.write_text(
                "| [REQ-DOC-001](spec.md#req-doc-001) | Oracle | Test |\n"
                "| [REQ-RT-001](spec.md#req-rt-001) | Oracle | Test |\n",
                encoding="utf-8",
            )
            sources = (
                ("specification", "spec.md", "a" * 64),
                ("test_specification", "tests.md", "b" * 64),
            )
            contract = SimpleNamespace(requirement_ids=("REQ-07",))
            self.assertEqual(
                cli._normative_req_ids(contract, sources, root),
                ("REQ-06", "REQ-07", "REQ-DOC-001", "REQ-RT-001"),
            )

    def test_current_pr_readback_binds_head_repo_state_base_and_issue_closing_line(self):
        subject = VerificationSubject("owner/repo", 29, 83, 501, "a" * 64, "c" * 64, "b" * 40)
        good = FakePullRequestGitHub().pull_request(83)

        class ResponseGitHub:
            def __init__(self, response):
                self.response = response

            def pull_request(self, _number):
                return self.response

        self.assertEqual(cli._readback_current_pr(ResponseGitHub(good), subject)["head_sha"], "b" * 40)
        invalid_rows = []
        for key, value in (("state", "closed"), ("draft", True), ("number", 84),
                           ("body", "Closes #30\n"), ("body", "Closes #29\nCloses #30\n")):
            changed = dict(good)
            changed[key] = value
            invalid_rows.append(changed)
        for side, key, value in (
            ("head", "sha", "f" * 40),
            ("head", "repo", {"full_name": "someone/fork"}),
            ("base", "sha", "not-a-sha"),
            ("base", "repo", {"full_name": "someone/other"}),
        ):
            changed = {**good, side: {**good[side], key: value}}
            invalid_rows.append(changed)
        for row in invalid_rows:
            with self.subTest(row=row), self.assertRaises(cli.CLIError):
                cli._readback_current_pr(ResponseGitHub(row), subject)

    def test_verification_pr_readback_accepts_any_issue_branch_and_association_mode(self):
        class ResponseGitHub:
            def __init__(self, response):
                self.response = response

            def pull_request(self, number):
                self.requested = number
                return self.response

        # Previously fixed Issue 29/31 refs and Issue 63/PR 64 are no longer
        # hidden authorization policies in the generic Verification reader.
        for issue, pr_number, body in (
                (29, 83, "Closes #29\n"),
                (31, 93, "Refs #31\n"),
                (63, 105, "Closes #63\n"),
                (63, 106, "Refs #63\n"),
                (128, 209, "Closes #128\n")):
            with self.subTest(issue=issue, pr=pr_number):
                row = FakePullRequestGitHub().pull_request(pr_number)
                row["body"] = body
                row["base"]["ref"] = "custom/base"
                row["head"]["ref"] = f"feature/issue-{issue}"
                subject = VerificationSubject(
                    "owner/repo", issue, pr_number, 501, "a" * 64, "c" * 64, "b" * 40,
                )
                result = cli._readback_current_pr(ResponseGitHub(row), subject)
                self.assertEqual(result["head_ref"], f"feature/issue-{issue}")
                self.assertEqual(result["base_ref"], "custom/base")
                self.assertEqual(result["association_mode"],
                                 "deferred_close" if body.startswith("Refs") else "auto_close")

    def test_acceptance_keeps_upstream_issues_in_waiting_dependency_state(self):
        class FakeGitHub:
            def issue(self, number):
                return {"number": number, "state": "open"}

        contract = SimpleNamespace(
            issue_number=29,
            section=lambda name: "Depends on #27 and #28" if name == "Dependencies" else "",
        )
        reasons = cli._unaccepted_dependencies(FakeGitHub(), contract)
        self.assertEqual(len(reasons), 2)
        self.assertIn("WAITING_DEPENDENCY #27", reasons[0])
        self.assertIn("WAITING_DEPENDENCY #28", reasons[1])
        # Legacy hardcoded dependencies are not silently inferred for Issue 30.
        undeclared = SimpleNamespace(issue_number=30, section=lambda _name: "")
        self.assertEqual(cli._unaccepted_dependencies(FakeGitHub(), undeclared), ())
        # Any Issue number uses exactly the declared upstream references.
        generic = SimpleNamespace(
            issue_number=412,
            section=lambda name: "Depends on #51 and #52" if name == "Dependencies" else "",
        )
        result = cli._unaccepted_dependencies(FakeGitHub(), generic)
        self.assertEqual(len(result), 2)
        self.assertIn("WAITING_DEPENDENCY #51", result[0])
        self.assertIn("WAITING_DEPENDENCY #52", result[1])

    def test_plan_collect_validate_uses_external_evidence_and_reports_missing_trust_policy(self):
        ancestry_patch = patch("p_ases.work.is_ancestor", return_value=True)
        ancestry_patch.start()
        self.addCleanup(ancestry_patch.stop)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".agent").mkdir()
            (root / ".agent" / "project.json").write_text(
                json.dumps({"branch": {"required_checks": [{"name": "required-ci"}]}}), encoding="utf-8",
            )
            (root / "spec.md").write_text("REQ-01: Frozen expected behavior.\n", encoding="utf-8")
            (root / "tests.md").write_text("REQ-01: Independently specified test.\n", encoding="utf-8")
            (root / "oracle.md").write_text("The independent behavior is exact.\n", encoding="utf-8")
            plan_input = {
                "sources": [
                    {"kind": "specification", "name": "spec.md"},
                    {"kind": "test_specification", "name": "tests.md"},
                    {"kind": "oracle", "name": "oracle.md"},
                ],
                "entries": [{
                    "acceptance": "assert the frozen expected behavior",
                    "command": ["/usr/bin/python", "-m", "unittest"],
                    "environment": "ubuntu-py314", "evidence_required": ["result"],
                    "manual_procedure": "", "oracle_id": "ORACLE-01", "req_id": "REQ-01",
                    "risk": "high", "target": "linux", "test_id": "TEST-01",
                }],
                "oracles": [{
                    "derived_from_implementation": False,
                    "expected_behavior": "The independent behavior is exact.",
                    "oracle_id": "ORACLE-01", "req_ids": ["REQ-01"],
                    "source_kind": "frozen_specification", "source_ref": "oracle.md",
                    "source_sha256": "",
                }],
                "tests": [{
                    "derived_from_implementation": False, "req_id": "REQ-01", "source_ref": "tests.md",
                    "source_sha256": "", "target": "linux", "test_id": "TEST-01",
                }],
            }
            import hashlib
            plan_input["oracles"][0]["source_sha256"] = hashlib.sha256((root / "oracle.md").read_bytes()).hexdigest()
            plan_input["tests"][0]["source_sha256"] = hashlib.sha256((root / "tests.md").read_bytes()).hexdigest()
            input_path = root / "plan-input.json"
            input_path.write_text(json.dumps(plan_input), encoding="utf-8")
            pointer = ADCPointer(501, "a" * 64, 1234, "approved")
            execution_binding = ExecutionBinding(
                repository="owner/repo", issue_number=29, adc_comment_id=pointer.comment_id,
                adc_sha256=pointer.sha256, base_ref="pases/adc-core", base_sha="c" * 40,
                branch_ref="pases/verification", work_directory=str(root),
                initial_head_sha="c" * 40,
            ).validate()
            write_binding(execution_binding_path(root, 29), execution_binding)
            pr_binding_path = _pr_binding_version_path(root, 29, 1)
            pr_binding_path.parent.mkdir(parents=True, exist_ok=True)
            write_pr_binding(pr_binding_path, PRBinding(
                "owner/repo", 29, pointer.comment_id, pointer.sha256, "c" * 40,
                "pases/verification", 83, "b" * 40,
            ).validate())
            verified = SimpleNamespace(pointer=pointer, contract=SimpleNamespace(requirement_ids=("REQ-01",)))
            fake_github = FakePullRequestGitHub()
            with patch.object(cli, "GitHub", return_value=fake_github), \
                    patch.object(cli, "verify_adc", return_value=verified), \
                    patch.object(cli, "approved_path_scope", return_value={"status": "PASS", "blockers": []}):
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    code = cli.main(["verification", "plan", "29", str(input_path),
                                     "--repo", "owner/repo", "--root", str(root)])
                self.assertEqual(code, 0)
                plan_output = json.loads(stdout.getvalue())
                plan_path = Path(plan_output["plan_path"])

                observation = {
                    "command": ["/usr/bin/python", "-m", "unittest"],
                    "entry_key": "REQ-01|ORACLE-01|TEST-01|linux",
                    "environment": "ubuntu-py314", "evidence_type": "result", "exit_status": 0,
                    "manual_procedure": "", "observed_at": "2026-10-11T00:00:00Z",
                    "outcome": "PASS", "output_sha256": "f" * 64, "runner_source": "local",
                }
                observation_path = root / "execution.json"
                observation_path.write_text(json.dumps(observation), encoding="utf-8")
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    code = cli.main(["verification", "collect", "29", "83", "b" * 40,
                                     str(plan_path), str(observation_path), "--repo", "owner/repo",
                                     "--root", str(root)])
                self.assertEqual(code, 0)
                collected = json.loads(stdout.getvalue())
                self.assertEqual(collected["status"], "EVIDENCE_RECORDED")
                self.assertTrue(Path(collected["evidence_refs"][0]).is_file())

                # A PR that advances after the initial A readback invalidates the whole calculation.
                changing_github = FakePullRequestGitHub()
                changing_github.head_sequence[:] = ["b" * 40, "f" * 40]
                with patch.object(cli, "GitHub", return_value=changing_github):
                    stdout = io.StringIO()
                    with contextlib.redirect_stdout(stdout):
                        code = cli.main(["verification", "validate", "29", "83", "b" * 40,
                                         str(plan_path), "--repo", "owner/repo", "--root", str(root)])
                    self.assertEqual(code, 2)
                    moved = json.loads(stdout.getvalue())
                    self.assertEqual(moved["status"], "BLOCKED")
                    self.assertIn("current GitHub PR HEAD", " ".join(moved["reasons"]))

                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    code = cli.main(["verification", "validate", "29", "83", "b" * 40,
                                     str(plan_path), "--repo", "owner/repo", "--root", str(root)])
                self.assertEqual(code, 2)
                blocked = json.loads(stdout.getvalue())
                self.assertEqual(blocked["status"], "BLOCKED")
                self.assertIn("trusted_app_id", " ".join(blocked["reasons"]))

                # Every evidence-producing or publishing entry point must refuse saved A evidence
                # once GitHub reports that the same PR now points at B.
                frozen_subject = VerificationSubject(
                    "owner/repo", 29, 83, pointer.comment_id, pointer.sha256,
                    plan_output["plan_sha256"], "b" * 40,
                ).validate()
                fake_github.current_head = "f" * 40

                def invoke(command):
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        return cli.main(command), json.loads(output.getvalue())

                observation_count_before = len(list((root / ".p_ases" / "evidence").rglob("*.json")))
                observation_path.write_text(json.dumps(observation), encoding="utf-8")
                stale_calls = [
                    ["verification", "collect", "29", "83", "b" * 40,
                     str(plan_path), str(observation_path), "--repo", "owner/repo", "--root", str(root)],
                    ["verification", "validate", "29", "83", "b" * 40,
                     str(plan_path), "--repo", "owner/repo", "--root", str(root)],
                    ["verification", "final", "29", "83", "b" * 40,
                     str(plan_path), "--repo", "owner/repo", "--root", str(root)],
                    ["acceptance", "prepare", "29", "83", "b" * 40,
                     str(plan_path), "documentation_only", str(root / "stale-template.json"),
                     "--repo", "owner/repo", "--root", str(root)],
                ]
                observations_path = root / "stale-observations.json"
                observations_path.write_text("{}\n", encoding="utf-8")
                stale_calls.append(["acceptance", "validate", "29", "83", "b" * 40,
                                    str(plan_path), "documentation_only", str(observations_path),
                                    str(root / "old-verification.json"),
                                    "--repo", "owner/repo", "--root", str(root)])
                for command in stale_calls:
                    code, stale = invoke(command)
                    self.assertEqual(code, 2, command[1])
                    self.assertEqual(stale["status"], "BLOCKED", command[1])
                    self.assertIn("current GitHub PR HEAD", " ".join(stale["reasons"]), command[1])
                self.assertFalse((root / "stale-template.json").exists())
                self.assertEqual(len(list((root / ".p_ases" / "evidence").rglob("*.json"))),
                                 observation_count_before)

                # Readback-only/publish operations also reject saved A results before comment I/O.
                verification_result_path = root / "old-verification.json"
                with patch.object(cli, "read_verification_result",
                                  return_value=SimpleNamespace(subject=frozen_subject)):
                    code, stale = invoke(["verification", "published", "29", str(verification_result_path),
                                          "--repo", "owner/repo", "--root", str(root)])
                self.assertEqual(code, 2)
                self.assertEqual(stale["status"], "BLOCKED")
                self.assertIn("current GitHub PR HEAD", " ".join(stale["reasons"]))

                acceptance_result = SimpleNamespace(subject=frozen_subject)
                for verb in ("publish", "verify"):
                    with patch.object(cli, "read_acceptance_result", return_value=acceptance_result):
                        code, stale = invoke(["acceptance", verb, "29", str(root / "old-acceptance.json"),
                                              "--repo", "owner/repo", "--root", str(root)])
                    self.assertEqual(code, 2, verb)
                    self.assertEqual(stale["status"], "BLOCKED", verb)
                    self.assertIn("current GitHub PR HEAD", " ".join(stale["reasons"]), verb)
                self.assertEqual(fake_github.comments_created, 0)

                trace_path = plan_path.with_suffix(".trace.json")
                trace = json.loads(trace_path.read_text(encoding="utf-8"))
                trace["oracles"][0]["expected_behavior"] = "tampered after Plan freeze"
                # Keep the deliberate file bytes identical across Windows' text newline translation.
                trace_path.write_bytes((json.dumps(trace, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8"))
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    code = cli.main(["verification", "validate", "29", "83", "b" * 40,
                                     str(plan_path), "--repo", "owner/repo", "--root", str(root)])
                self.assertEqual(code, 2)
                stale_trace = json.loads(stdout.getvalue())
                self.assertEqual(stale_trace["status"], "BLOCKED")
                self.assertIn("changed after Plan creation", " ".join(stale_trace["reasons"]))


class AcceptancePrepareTests(unittest.TestCase):
    """`acceptance prepare` fills its input only from clear stored evidence (REQ-GRD-004)."""

    BASE = "c" * 40
    HEAD = "b" * 40

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.subject = VerificationSubject("owner/repo", 29, 83, 501, "a" * 64, "d" * 64, self.HEAD).validate()

    def record(self, kind, outcome="PASS", *, at="2026-10-11T00:00:00Z", entry="REQ-01|O|T|linux",
               environment="local", subject=None):
        record = EvidenceRecord(
            subject or self.subject, entry, kind, ("python", "-m", "unittest"), "", environment, "local", at, outcome,
            0 if outcome == "PASS" else 1, "f" * 64).validate()
        write_evidence(evidence_path(self.root / ".p_ases" / "evidence", record), record)
        return record

    def fill(self, artifact_type, baseline=BASE):
        return cli._observations_from_evidence(
            self.root, self.subject, cli._acceptance_kinds(artifact_type), baseline)

    def test_prepared_input_passes_validation_unedited_for_every_artifact_type(self):
        verification = VerificationResult("PASS", self.subject, (), "1" * 64, "2" * 64, ("3" * 64,), ()).validate()
        verified = SimpleNamespace(contract=SimpleNamespace(issue_number=29, section=lambda _name: ""))
        plan = SimpleNamespace(entries=(SimpleNamespace(req_id="REQ-01"),))
        identity = object()
        for artifact_type in ("bug_fix", "design_change", "documentation_only", "feature_e2e", "feature_gui",
                              "feature_manual", "formatting_only", "spec_change", "test_improvement"):
            for kind in cli._acceptance_kinds(artifact_type):
                self.record(kind, "FAIL" if kind == "red_before" else "PASS")
            output, saved = self.root / f"{artifact_type}.json", self.root / f"{artifact_type}-verification.json"
            write_verification_result(saved, verification)
            subject_arguments = ["29", "83", self.HEAD, "plan.json", artifact_type]
            common = ["--repo", "owner/repo", "--root", str(self.root)]
            with self.subTest(artifact_type=artifact_type), \
                    patch.object(cli, "GitHub", return_value=FakePullRequestGitHub()), \
                    patch.object(cli, "verify_adc", return_value=verified), \
                    patch.object(cli, "_require_current_adopted_generation"), \
                    patch.object(cli, "_load_plan", return_value=(plan, ("REQ-01",), (), ())), \
                    patch.object(cli, "_subject", return_value=self.subject), \
                    patch.object(cli, "_read_execution_identity", return_value=identity), \
                    patch.object(cli, "execution_identity_base", return_value=("main", self.BASE)), \
                    patch.object(cli, "validate_plan_oracles"), \
                    patch.object(cli, "_calculate_verification", return_value=(verification, [])):
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    code = cli.main(["acceptance", "prepare", *subject_arguments, str(output), *common])
                self.assertEqual((0, []), (code, json.loads(stdout.getvalue())["missing_observations"]))
                prepared = json.loads(output.read_text(encoding="utf-8"))
                self.assertEqual(self.BASE if artifact_type == "bug_fix" else None, prepared["baseline_sha40"])
                stdout = io.StringIO()
                with contextlib.redirect_stdout(stdout):
                    code = cli.main(["acceptance", "validate", *subject_arguments, str(output), str(saved), *common])
                self.assertEqual((0, "PASS"), (code, json.loads(stdout.getvalue())["status"]), stdout.getvalue())

    def test_kinds_without_evidence_stay_empty_and_are_reported(self):
        self.record("link_validation")
        other = VerificationSubject("owner/repo", 29, 83, 501, "a" * 64, "d" * 64, "e" * 40).validate()
        self.record("acceptance_criteria", subject=other)
        observations, missing = self.fill("documentation_only")
        self.assertEqual(["link_validation"], [row.kind for row in observations])
        self.assertEqual([{"kind": "acceptance_criteria", "reason": "no stored evidence for the exact subject"}],
                         missing)

    def test_the_newest_record_counts_and_is_never_replaced_by_an_older_pass(self):
        self.record("oracle_validation", "PASS", at="2026-10-11T00:00:00Z")
        newest = self.record("oracle_validation", "FAIL", at="2026-10-12T00:00:00Z")
        observations, missing = self.fill("test_improvement")
        self.assertEqual([("FAIL", newest.evidence_sha256)],
                         [(row.outcome, row.evidence_sha256) for row in observations])
        self.assertEqual([], missing)

    def test_ambiguous_or_unusable_evidence_selects_no_outcome(self):
        cases = (
            ("same time", (("PASS", "2026-10-11T00:00:00Z", "A", "1"), ("FAIL", "2026-10-11T00:00:00+00:00", "A", "2"))),
            ("same time and outcome", (("PASS", "2026-10-11T00:00:00Z", "A", "1"),
                                       ("PASS", "2026-10-11T00:00:00+00:00", "A", "2"))),
            ("entries disagree", (("PASS", "2026-10-12T00:00:00Z", "A", "1"), ("FAIL", "2026-10-11T00:00:00Z", "B", "2"))),
            ("skipped", (("SKIPPED", "2026-10-11T00:00:00Z", "A", "1"),)),
            ("flaky", (("FLAKY", "2026-10-11T00:00:00Z", "A", "1"),)),
        )
        for name, rows in cases:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                self.root = Path(temporary).resolve()
                for outcome, at, entry, environment in rows:
                    self.record("oracle_validation", outcome, at=at, entry=entry, environment=environment)
                observations, missing = self.fill("test_improvement")
                self.assertEqual(([], ["oracle_validation"]), (observations, [row["kind"] for row in missing]))

    def test_red_evidence_is_bound_to_the_start_commit_of_the_work(self):
        self.record("red_before", "FAIL")
        self.record("green_after")
        observations, missing = self.fill("bug_fix")
        self.assertEqual({"red_before": self.BASE, "green_after": self.HEAD},
                         {row.kind: row.observed_revision_sha40 for row in observations})
        self.assertEqual([], missing)
        observations, missing = self.fill("bug_fix", baseline=None)
        self.assertEqual((["green_after"], ["red_before"]),
                         ([row.kind for row in observations], [row["kind"] for row in missing]))


class VerificationLiveReadTests(unittest.TestCase):
    def test_pr_head_is_rechecked_within_one_operation(self):
        from p_ases.github import GitHub
        from p_ases.immutable_object_reads import read_operation

        github = GitHub("owner/repo")
        responses = [{"number": 12, "head": {"sha": sha * 40}} for sha in ("a", "b")]
        with patch.object(GitHub, "request", side_effect=responses), read_operation() as context:
            context.client(github)
            self.assertNotEqual(github.pull_request(12)["head"], github.pull_request(12)["head"])
            self.assertEqual(context.metrics.report()["counts"]["github_gets"], 2)



class TestEvidenceCommandTests(unittest.TestCase):
    """The commands bind the map to the Plan and one results file to several requirements."""

    NAMES = {"TST-AA-001": "test_demo.DemoTests.test_one", "TST-AA-002": "test_demo.DemoTests.test_two"}
    COMMAND = ["/usr/bin/python", "tools/run_tests.py"]

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        for name, text in (("spec.md", "REQ-AA-001: one.\nREQ-AA-002: two.\n"), ("tests.md", "REQ-AA-001: one.\nREQ-AA-002: two.\n"),
                           ("oracle.md", "exact\n")):
            (self.root / name).write_text(text, encoding="utf-8")
        self.pointer = ADCPointer(501, "a" * 64, 1234, "approved")
        verified = SimpleNamespace(pointer=self.pointer, contract=SimpleNamespace(requirement_ids=("REQ-AA-001", "REQ-AA-002")))
        self.github = FakePullRequestGitHub()
        for target, value in (("GitHub", self.github), ("verify_adc", verified),
                              ("_require_current_adopted_generation", None),
                              ("_read_execution_identity", object()),
                              ("approved_path_scope", {"status": "PASS", "blockers": []}),
                              ("pr_binding_path", self.root), ("_current_base_evidence_for_pr", None),
                              ("read_pr_binding", SimpleNamespace(pr_head_sha40="b" * 40)),
                              ("required_check_fork_status", None)):
            patcher = patch.object(cli, target, return_value=value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def run_cli(self, *args):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = cli.main([*map(str, args), "--repo", "owner/repo", "--root", str(self.root)])
        return code, json.loads(output.getvalue())

    def write_map(self, **states):
        path = self.root / "docs/testing/test-map.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"schema": "PASES_TEST_MAP_V1", "mapped": {}, "manual": {}, "migrating": [],
                                    **states}), encoding="utf-8")
        (path.parent / "traceability.md").write_text("".join(
            f"| [REQ-AA-00{number}](a#b) | [TST-AA-00{number}](a#b) |\n" for number in (1, 2)), encoding="utf-8")

    def plan(self, evidence="test_results", *, frozen=True, matrix=True, map_name="docs/testing/test-map.json", tests=("TST-AA-001", "TST-AA-002")):
        sha = {name: hashlib.sha256((self.root / name).read_bytes()).hexdigest() for name in ("tests.md", "oracle.md")}
        sources = [{"kind": kind, "name": name} for kind, name in (
            ("specification", "spec.md"), ("test_specification", "tests.md"), ("oracle", "oracle.md"))]
        if frozen:
            sources.append({"kind": "test_map", "name": map_name})
        if frozen and matrix:
            sources.append({"kind": "oracle", "name": "docs/testing/traceability.md"})
        rows = [(f"REQ-AA-00{number}", test) for number, test in enumerate(tests, 1)]
        value = {
            "sources": sources,
            "entries": [{"acceptance": "exact", "command": self.COMMAND, "environment": "local",
                         "evidence_required": [evidence], "manual_procedure": "", "oracle_id": "ORA-AA-001",
                         "req_id": req, "risk": "high", "target": "local", "test_id": test} for req, test in rows],
            "oracles": [{"derived_from_implementation": False, "expected_behavior": "exact", "oracle_id": "ORA-AA-001",
                         "req_ids": [req for req, _test in rows], "source_kind": "frozen_specification",
                         "source_ref": "oracle.md", "source_sha256": sha["oracle.md"]}],
            "tests": [{"derived_from_implementation": False, "req_id": req, "source_ref": "tests.md",
                       "source_sha256": sha["tests.md"], "target": "local", "test_id": test} for req, test in rows],
        }
        path = self.root / "plan-input.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return self.run_cli("verification", "plan", 29, path)

    def results(self, outcomes, **changes):
        path = self.root / "results.json"
        path.write_bytes(json.dumps({
            "schema": "PASES_TEST_RESULTS_V1", "head_sha40": "b" * 40, "command": self.COMMAND,
            "environment": "local", "observed_at": "2026-10-11T00:00:00Z", "exit_status": 0, "results": outcomes,
            **changes}).encode("utf-8"))
        return path

    def collect(self, plan, test, results=None, *, evidence="test_results", **changes):
        value = {"command": self.COMMAND, "entry_key": f"REQ-AA-{test[-3:]}|ORA-AA-001|{test}|local", "environment": "local",
                 "evidence_type": evidence, "exit_status": 0, "manual_procedure": "",
                 "observed_at": "2026-10-11T00:00:00Z", "outcome": "PASS", "runner_source": "local",
                 "output_sha256": hashlib.sha256(results.read_bytes()).hexdigest() if results else "f" * 64, **changes}
        path = self.root / "observation.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return self.run_cli("verification", "collect", 29, 83, "b" * 40, plan, path,
                            *(("--test-results", results) if results else ()))

    def stored(self, folder):
        return list((self.root / ".p_ases" / folder).rglob("*.json"))

    def test_a_plan_must_freeze_an_existing_map(self):
        self.write_map(mapped={key: [name] for key, name in self.NAMES.items()})
        (self.root / "other.json").write_bytes((self.root / "docs/testing/test-map.json").read_bytes())
        for arguments, reason in (({"map_name": "other.json"}, "the test map must be docs/testing/test-map.json"),
                                  ({"frozen": False}, "must freeze it"), ({"evidence": "result"}, "one entry must require"),
                                  ({"matrix": False}, "must also freeze docs/testing/traceability.md")):
            code, output = self.plan(**arguments)
            self.assertEqual((code, output["status"]), (2, "BLOCKED"))
            self.assertIn(reason, " ".join(output["reasons"]))
        self.assertEqual(self.stored("plans"), [])
        code, output = self.plan()
        self.assertEqual((code, output["test_evidence"]),
                         (0, {"mapped": ["REQ-AA-001", "REQ-AA-002"], "manual": [], "migrating": []}))
        self.write_map(migrating=list(self.NAMES))
        code, output = self.run_cli("verification", "validate", 29, 83, "b" * 40, output["plan_path"])
        self.assertEqual(code, 2)
        self.assertIn("frozen Plan source changed: docs/testing/test-map.json", " ".join(output["reasons"]))

    def test_the_digest_of_a_source_or_an_output_is_calculated_from_its_file(self):
        self.write_map(mapped={key: [name] for key, name in self.NAMES.items()})
        code, written = self.plan()
        path = self.root / "plan-input.json"
        value = json.loads(path.read_bytes())
        for row in (*value["oracles"], *value["tests"]):
            del row["source_sha256"]
        path.write_text(json.dumps(value), encoding="utf-8")
        code, output = self.run_cli("verification", "plan", 29, path)
        self.assertEqual((0, written["plan_sha256"]), (code, output["plan_sha256"]))
        for change, reason in (({"source_ref": "other.md"}, "is not a source of this Plan"),
                               ({"source_sha256": "0" * 64}, "")):
            changed = json.loads(json.dumps(value))
            changed["tests"][0].update(change)
            path.write_text(json.dumps(changed), encoding="utf-8")
            code, refused = self.run_cli("verification", "plan", 29, path)
            self.assertEqual(2, code, refused)
            self.assertIn(reason, json.dumps(refused))
        self.assertEqual(2, len(self.stored("plans")))
        plan = output["plan_path"]
        results = self.results({name: "PASS" for name in self.NAMES.values()})
        observation = self.root / "observation.json"

        def collect(*options, **changes):
            self.collect(plan, "TST-AA-001", results)
            row = {**json.loads(observation.read_bytes()), **changes}
            observation.write_text(json.dumps({key: item for key, item in row.items() if item is not None}),
                                   encoding="utf-8")
            return self.run_cli("verification", "collect", 29, 83, "b" * 40, plan, observation, *options)

        code, same = self.collect(plan, "TST-AA-001", results)
        code, output = collect("--test-results", results, output_sha256=None)
        self.assertEqual((0, same["evidence_sha256"]), (code, output["evidence_sha256"]))
        log = self.root / "run.log"
        log.write_bytes("結果\r\n".encode("utf-8"))
        for options, changes, reason in (
                (("--output-file", log), {"output_sha256": "0" * 64}, "must be the digest of the output file"),
                (("--output-file", log, "--test-results", results), {"output_sha256": None}, "not both"),
                (("--test-results", results), {"output_sha256": "0" * 64}, "digest of the test results"),
                ((), {"output_sha256": None}, "unknown or missing fields"),
                (("--output-file", self.root / "none.log"), {"output_sha256": None}, "regular non-symlink file")):
            with self.subTest(reason=reason):
                code, output = collect(*options, **changes)
                self.assertEqual(2, code)
                self.assertIn(reason, output["reasons"][0])

    def test_the_digest_of_a_saved_output_is_stored(self):
        code, output = self.plan("result", frozen=False)
        self.assertEqual(0, code, output)
        log = self.root / "run.log"
        log.write_bytes("結果\r\n".encode("utf-8"))
        self.collect(output["plan_path"], "TST-AA-001", evidence="result")
        observation = self.root / "observation.json"
        value = {**json.loads(observation.read_bytes()), "observed_at": "2026-10-11T00:00:01Z"}
        del value["output_sha256"]
        observation.write_text(json.dumps(value), encoding="utf-8")
        code, result = self.run_cli("verification", "collect", 29, 83, "b" * 40, output["plan_path"], observation,
                                    "--output-file", log)
        self.assertEqual(0, code, result)
        self.assertEqual(hashlib.sha256(log.read_bytes()).hexdigest(),
                         json.loads(Path(result["evidence_refs"][0]).read_bytes())["output_sha256"])

    def write_test_specification(self, text="### 2.1 TST-AA-001 One\n\n### 2.2 TST-AA-002 Two\n"):
        (self.root / "tests.md").write_text(text, encoding="utf-8")

    def refused(self, *reasons, **arguments):
        code, output = self.plan(**arguments)
        self.assertEqual((code, output["status"]), (2, "BLOCKED"))
        for reason in reasons:
            self.assertIn(reason, " ".join(output["reasons"]))
        self.assertEqual(self.stored("plans"), [])

    def test_the_matrix_links_a_test_specification_to_its_requirements(self):
        self.write_map(mapped={key: [name] for key, name in self.NAMES.items()})
        matrix = self.root / "docs/testing/traceability.md"
        matrix.write_text(matrix.read_text(encoding="utf-8") + "| [REQ-ZZ-001](a#b) | [TST-ZZ-001](a#b) |\n", encoding="utf-8")
        for text in ("### 2.1 TST-AA-001 One\n\n### 2.2 TST-AA-002 Two\n", "# TST-AA-002\n",
                     "### 4.2 3.7 TST-AA-001 Two section numbers\n", "```\ncode\n```\n<!-- note -->\n## TST-AA-001\n",
                     "<!--\n```\n-->\n# TST-AA-001\n", "```\n<!--\n```\n# TST-AA-001\n", "~~~\n```\n~~~~\n# TST-AA-001\n",
                     "```\ncode\n````\n# TST-AA-001\n",
                     "## TST-AA-001: one\n\n## 3 TST-ZZ-001 Another area\n"):
            with self.subTest(text=text):
                self.write_test_specification(text)
                code, output = self.plan()
                self.assertEqual((code, output["reasons"]), (0, []))
                # The item of another area does not extend the work.
                self.assertEqual(output["required_req_ids"], ["REQ-AA-001", "REQ-AA-002"])
                code, result = self.run_cli("verification", "validate", 29, 83, "b" * 40, output["plan_path"])
                self.assertEqual((code, result["schema"], result["subject"]["plan_sha256"]),
                                 (2, "PASES_VERIFICATION_RESULT_V1", output["plan_sha256"]))
                self.assertEqual([reason.split(":")[0] for reason in result["reasons"]], [
                    "required Evidence is missing", "required Evidence is missing", "Required Checks could not be verified"])

    def test_a_stored_plan_needs_a_requirement_that_the_contract_gets_later(self):
        self.write_test_specification()
        self.write_map(mapped={key: [name] for key, name in self.NAMES.items()})
        plan_path = self.plan()[1]["plan_path"]
        cli.verify_adc.return_value.contract.requirement_ids += ("REQ-AA-003",)
        code, output = self.run_cli("verification", "validate", 29, 83, "b" * 40, plan_path)
        self.assertEqual((code, output["status"]), (2, "BLOCKED"))
        self.assertIn("REQ-AA-003", " ".join(output["reasons"]))

    def test_a_test_specification_without_a_linked_item_is_refused(self):
        self.write_map(mapped={key: [name] for key, name in self.NAMES.items()})
        for text in ("# Tests\n", "TST-AA-001 in a paragraph\n", "- [TST-AA-001](#a) in a list\n", "### See TST-AA-001\n",
                     "### 2.1 TST-AA-0011 Longer\n", "# TST-AA-001/x\n", "## TST-AA-001\u2013002\n", "    # TST-AA-001 Code\n",
                     "```\n# TST-AA-001 Code\n```\n", "````\n```\n# TST-AA-001 Code\n````\n", "~~~\n```\n# TST-AA-001 Code\n",
                     "```\n# TST-AA-001\n", "~~~\n# TST-AA-001\n", "<!--\n# TST-AA-001\n", "<!--\n# TST-AA-001 Comment\n-->\n", "<!-- note --># TST-AA-001\n", "### 2.1 ORA-AA-001 Oracle\n", "### 2.1 TST-ZZ-001 Not linked\n"):
            with self.subTest(text=text):
                self.write_test_specification(text)
                self.refused("links no test item of tests.md to a REQ-ID", "add the links to the matrix")

    def test_a_link_to_an_unneeded_requirement_or_a_bad_matrix_is_refused(self):
        self.write_test_specification()
        self.write_map(mapped={key: [name] for key, name in self.NAMES.items()})
        matrix = self.root / "docs/testing/traceability.md"
        matrix.write_text("| [REQ-ZZ-001](a#b) | [TST-AA-001](a#b) |\n", encoding="utf-8")
        self.refused("links no test item of the frozen test specifications (tests.md) to a required REQ-ID",
                     "freeze the test specification that defines")
        matrix.write_bytes(b"| [REQ-AA-001](a#b) | [TST-AA-001](a#b) | \xff |\n")
        self.refused("docs/testing/traceability.md is not valid UTF-8 text", "(tests.md)", "correct the file")
        self.refused("(tests.md) declare no normative REQ-ID", "freeze docs/testing/traceability.md", matrix=False)
        broken = ("docs/testing/traceability.md is missing or unreadable", "(tests.md)", "restore it as a readable regular file")
        read_bytes = Path.read_bytes

        def no_matrix(path):
            if path.name == matrix.name:
                raise PermissionError(13, "Permission denied", str(path))
            return read_bytes(path)

        with patch.object(Path, "read_bytes", no_matrix):
            self.refused(*broken)
        matrix.unlink()
        self.refused(*broken)

    def test_each_test_specification_needs_a_linked_item(self):
        self.write_test_specification()
        self.write_map()
        matrix = self.root / "docs/testing/traceability.md"
        matrix.write_text(matrix.read_text(encoding="utf-8") + "| [REQ-ZZ-001](a#b) | [TST-ZZ-001](a#b) |\n", encoding="utf-8")
        contract = SimpleNamespace(requirement_ids=("REQ-AA-001",))
        sources = (("test_specification", "tests.md", ""), ("test_specification", "other.md", ""),
                   ("oracle", "docs/testing/traceability.md", ""))
        (self.root / "other.md").write_text("# TST-ZZ-001 Another requirement\n", encoding="utf-8")
        self.assertEqual(cli._normative_req_ids(contract, sources, self.root), ("REQ-AA-001",))
        (self.root / "other.md").write_text("# Notes\n", encoding="utf-8")
        with self.assertRaisesRegex(cli.PlanError, r"links no test item of other\.md to a REQ-ID"):
            cli._normative_req_ids(contract, sources, self.root)

    def test_linked_test_items_do_not_reduce_the_required_set(self):
        self.write_test_specification()
        self.write_map(mapped={key: [name] for key, name in self.NAMES.items()})
        self.refused("missing: REQ-AA-002", tests=("TST-AA-001",))
        (self.root / "spec.md").write_text("REQ-AA-001: one.\n### 3.1 REQ-AA-003 Three\n", encoding="utf-8")
        self.refused("missing: REQ-AA-003")

    def test_a_declared_requirement_needs_no_matrix(self):
        sources = (("specification", "spec.md", ""), ("test_specification", "tests.md", ""))
        contract = SimpleNamespace(requirement_ids=("REQ-AA-001",))
        self.assertEqual(cli._normative_req_ids(contract, sources, self.root), ("REQ-AA-001", "REQ-AA-002"))
        self.write_map()
        (self.root / "docs/testing/traceability.md").write_bytes(b"\xff")
        sources += (("oracle", "docs/testing/traceability.md", ""),)
        self.assertEqual(cli._normative_req_ids(contract, sources, self.root), ("REQ-AA-001", "REQ-AA-002"))

    def test_the_real_distribution_tests_are_enough(self):
        root = Path(__file__).resolve().parents[1]
        names = (("oracle", "docs/testing/traceability.md"), ("specification", "docs/specs/distribution-spec.md"))
        contract = SimpleNamespace(requirement_ids=("REQ-DIST-001",))
        for tests in ("distribution-tests.md", "runtime-tests.md"):
            with self.subTest(tests=tests):
                sources = tuple((*row, "") for row in (*names, ("test_specification", f"docs/testing/{tests}")))
                if tests == "distribution-tests.md":
                    required = cli._normative_req_ids(contract, sources, root)
                    self.assertTrue(required and all(item.startswith("REQ-DIST-") for item in required))
                else:
                    with self.assertRaisesRegex(cli.PlanError, "links no test item"):
                        cli._normative_req_ids(contract, sources, root)

    def test_each_item_of_the_real_matrix_has_a_heading(self):
        folder = Path(__file__).resolve().parents[1] / "docs/testing"
        matrix = (folder / "traceability.md").read_bytes()
        items = frozenset().union(*test_evidence._matrix_links(matrix).values())
        text = "\n".join(path.read_text(encoding="utf-8") for path in folder.glob("*-tests.md"))
        rows = "".join(f"| [REQ-{number}](a#b) | [{item}](a#b) |\n" for number, item in enumerate(sorted(items)))
        self.assertEqual(len(test_evidence.linked_requirements(text, rows.encode("utf-8"))), len(items))
        known = json.loads((folder / "test-map.json").read_text(encoding="utf-8"))
        # Every test item of the matrix has exactly one state in the list of tests.
        states = [*known["mapped"], *known["manual"], *known["migrating"]]
        self.assertEqual(sorted(states), sorted(items))

    def test_a_plan_cannot_leave_out_a_linked_test_item(self):
        self.write_map(mapped={"TST-AA-001": [self.NAMES["TST-AA-001"]]}, migrating=["TST-AA-002"])
        code, output = self.plan("unit_suite", tests=("TST-AA-002", "TST-AA-002"))
        self.assertEqual(code, 2)
        self.assertIn("REQ-AA-001 needs exactly the test items of the traceability matrix: TST-AA-001",
                      " ".join(output["reasons"]))
        self.assertEqual(self.stored("plans"), [])

    def test_a_repository_without_a_map_works_as_before(self):
        code, output = self.plan("test_results", frozen=False)
        self.assertEqual(code, 2)
        self.assertIn("names no test for it", " ".join(output["reasons"]))
        code, output = self.plan("result", frozen=False)
        self.assertEqual((code, output["test_evidence"]),
                         (0, {"mapped": [], "manual": [], "migrating": ["REQ-AA-001", "REQ-AA-002"]}))
        plan_path = output["plan_path"]
        self.assertEqual(self.collect(plan_path, "TST-AA-001", evidence="result")[0], 0)
        self.assertEqual(self.stored("test-results"), [])
        # A map that appears later needs a new Plan before another Verification result.
        self.write_map(migrating=list(self.NAMES))
        code, output = self.run_cli("verification", "validate", 29, 83, "b" * 40, plan_path)
        self.assertEqual(code, 2)
        self.assertIn("must freeze it", " ".join(output["reasons"]))

    def test_one_results_file_serves_two_requirements(self):
        self.write_map(mapped={key: [name] for key, name in self.NAMES.items()})
        plan_path = self.plan()[1]["plan_path"]
        results = self.results({name: "PASS" for name in self.NAMES.values()})
        for test in self.NAMES:
            self.assertEqual(self.collect(plan_path, test, results)[0], 0)
        kept = self.stored("test-results")
        self.assertEqual([path.read_bytes() for path in kept], [results.read_bytes()])
        self.assertEqual(len(self.stored("evidence")), 2)

    def test_results_that_do_not_match_the_observation_are_refused(self):
        self.write_map(mapped={key: [name] for key, name in self.NAMES.items()})
        plan_path = self.plan()[1]["plan_path"]
        good = {name: "PASS" for name in self.NAMES.values()}
        for changes in ({"head_sha40": "c" * 40}, {"command": ["/other"]}, {"environment": "other"},
                        {"observed_at": "2026-10-11T00:00:01Z"}, {"exit_status": 1}, {"schema": "X"},
                        {"results": {self.NAMES["TST-AA-002"]: "PASS"}}):
            with self.subTest(changes=changes):
                self.assertEqual(self.collect(plan_path, "TST-AA-001", self.results(good, **changes))[0], 2)
                if "results" not in changes:
                    self.assertEqual(self.collect(plan_path, "TST-AA-001", self.results(good, **changes), outcome="FAIL")[0],
                                     2)
                    self.assertEqual((self.stored("evidence"), self.stored("test-results")), ([], []))
        for outcome in ("PASS", "FAIL"):
            self.assertEqual(self.collect(plan_path, "TST-AA-001", self.results(good), output_sha256="e" * 64,
                                          outcome=outcome)[0], 2)
        self.assertEqual(self.collect(plan_path, "TST-AA-001")[0], 2)
        self.assertEqual((self.stored("evidence"), self.stored("test-results")), ([], []))
        self.write_map(migrating=list(self.NAMES))
        plan_path = self.plan("result")[1]["plan_path"]
        self.assertEqual(self.collect(plan_path, "TST-AA-001", self.results(good), evidence="result")[0], 2)
        self.assertEqual((self.stored("evidence"), self.stored("test-results")), ([], []))

    def test_the_final_command_names_the_missing_test(self):
        self.write_map(mapped={key: [name] for key, name in self.NAMES.items()})
        plan_path = self.plan()[1]["plan_path"]
        results = self.results({name: "PASS" for name in self.NAMES.values()})
        for test in self.NAMES:
            self.collect(plan_path, test, results)

        def validate():
            return " ".join(self.run_cli("verification", "validate", 29, 83, "b" * 40, plan_path)[1]["reasons"])

        self.assertNotIn("TST-AA-0", validate())
        self.stored("test-results")[0].unlink()
        self.assertIn("the stored test results are missing or changed: TST-AA-001", validate())
        failed = self.results({self.NAMES["TST-AA-001"]: "FAIL"}, exit_status=1, observed_at="2026-10-11T00:00:02Z")
        self.assertEqual(self.collect(plan_path, "TST-AA-001", failed, outcome="FAIL", exit_status=1,
                                      observed_at="2026-10-11T00:00:02Z")[0], 2)
        code, output = self.run_cli("verification", "validate", 29, 83, "b" * 40, plan_path)
        self.assertEqual((code, output["status"]), (2, "FAIL"))
        self.assertEqual(output["test_evidence"], {"mapped": ["REQ-AA-001", "REQ-AA-002"], "manual": [], "migrating": []})


APPROVAL_SUMMARY = """## Approval summary

### What changes

- One result.

### What stays the same

- One limit.

### What to know

- なし
"""


class RunGitHub:
    """GitHub of one pull request and one Issue that keeps the comments it receives."""

    repo = "owner/repo"

    def __init__(self):
        self.comments, self.head, self.checks, self.lose_answer = [], "b" * 40, True, False
        self.summary = APPROVAL_SUMMARY
        self.reads = 0

    def __getattribute__(self, name):
        value = super().__getattribute__(name)
        if callable(value) and not name.startswith("_") and name != "create_issue_comment":
            self.reads += 1
            current_metrics().add("remote_rest")
        return value

    def pull_request(self, number):
        row = FakePullRequestGitHub.pull_request(
            SimpleNamespace(head_sequence=[], head_reads=[], current_head=self.head), number)
        return {**row, "body": row["body"] + "\n" + self.summary}

    def check_runs_for_ref(self, _head):
        return []

    def issue(self, number):
        return {"number": number, "state": "open", "comments": len(self.comments)}

    def issue_comments(self, _issue):
        return list(self.comments)

    def pull_conversation_comments(self, _number):
        return []

    def issue_comment_pages_newest(self, _issue, _count):
        return [list(self.comments)]

    def issue_comment(self, _issue, number):
        return self.comments[number - 1]

    def create_issue_comment(self, issue, body):
        current_metrics().add("remote_write")
        self.comments.append({"id": len(self.comments) + 1, "body": body,
                              "issue_url": f"https://api.github.com/repos/owner/repo/issues/{issue}"})
        if self.lose_answer:
            raise KeyboardInterrupt
        return self.comments[-1]


class DeliveryRunTests(unittest.TestCase):
    """`delivery run` uses the separate commands, stops for other roles, and continues (REQ-RUN-001 to REQ-RUN-004)."""

    HEAD = "b" * 40
    SUITE = """import datetime, json, pathlib, sys
state = json.loads(pathlib.Path("state.json").read_text())
runs = pathlib.Path("runs.txt"); runs.write_text(runs.read_text() + "x" if runs.exists() else "x")
print("suite output")
head = state.get("head", "b" * 40)
value = {"schema": "PASES_TEST_RESULTS_V1", "head_sha40": head, "command": state.get("command", [sys.executable, *sys.argv]),
         "environment": state.get("environment", "here"), "exit_status": state.get("claimed", state["status"]),
         "observed_at": state.get("time", datetime.datetime.now(datetime.timezone.utc).isoformat()),
         "results": {state.get("name", "t.one"): state.get("one", "PASS"), "t.two": "PASS"}}
if state.get("write", True):
    pathlib.Path(sys.argv[sys.argv.index("--output") + 1]).write_text(json.dumps(value))
sys.exit(state["status"])
"""
    MATRIX = """| [REQ-AA-001](../../spec.md#req-aa-001) | [ORA-AA-001](tests.md#a) | [TST-AA-001](tests.md#b) |
| [REQ-AA-002](../../spec.md#req-aa-002) | [ORA-AA-002](tests.md#a) | [TST-AA-002](tests.md#b) |
| [REQ-ZZ-001](../../other.md#req-zz-001) | [ORA-ZZ-001](tests.md#a) | [TST-ZZ-001](tests.md#b) |
"""
    TESTS = """# Tests

### 1.1 TST-AA-001 One

Do one.

#### 1.1.1 ORA-AA-001 Result

The first
result.

### 1.2 TST-AA-002 Two

Do two.

#### 1.2.1 ORA-AA-002 Result

The second result.
"""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        (self.root / "docs/testing").mkdir(parents=True)
        self.files = {
            "spec.md": "### 1 REQ-AA-001 One\n\n### 2 REQ-AA-002 Two\n", "docs/testing/traceability.md": self.MATRIX,
            "docs/testing/tests.md": self.TESTS, "suite.py": self.SUITE, "check.py": "print('checked')\n",
            "docs/testing/test-map.json": json.dumps({"schema": "PASES_TEST_MAP_V1", "manual": {}, "migrating": ["TST-AA-002"],
                                                     "mapped": {"TST-AA-001": ["t.one"]}})}
        for name, text in self.files.items():
            (self.root / name).write_text(text, encoding="utf-8")
        self.suite(status=0)
        self.pointer = ADCPointer(501, "a" * 64, 1234, "approved")
        self.contract = SimpleNamespace(
            requirement_ids=("REQ-AA-001",), sha256="a" * 64, issue_number=29,
            section=lambda name: {"reviewer_checklist": "- [ ] The result is correct.\n"}.get(name, ""))
        self.verified = SimpleNamespace(pointer=self.pointer, contract=self.contract)
        self.github, self.phase, self.calls = RunGitHub(), "execution", []
        self.binding = ExecutionBinding("owner/repo", 29, 501, "a" * 64, "main", "c" * 40, "pases/verification",
                                        str(self.root), "c" * 40)
        self.pr_binding = PRBinding("owner/repo", 29, 501, "a" * 64, "c" * 40, "pases/verification", 83, self.HEAD)
        self.open, self.refuse = {}, None
        self.profile = SimpleNamespace(required_checks=(("test", 1),), final_delivery_review_mode="solo_owner")
        self.open_check = ("BLOCKED", "a check is queued")
        self.local_head, self.clean = self.HEAD, True
        check = verification.GateResult
        for target, value in (
                ("operation_client", lambda github: self.github), ("_read_only_github", lambda github: github),
                ("shared_read_client", lambda github: github),
                ("shared_read_pass", lambda *_args, **_options: contextlib.nullcontext()),
                ("verify_adc", lambda *_args: self.verified),
                ("_approved_issue_adc", lambda *_args: ({}, self.verified)),
                ("_require_current_adopted_generation", lambda *_args: None),
                ("_read_execution_identity", lambda *_args: self.binding),
                ("approved_path_scope", lambda *_args: {"status": "PASS", "blockers": []}),
                ("pr_binding_path", lambda *_args, **_options: self.root),
                ("read_pr_binding", lambda _path: self.pr_binding),
                ("_current_base_evidence_for_pr", lambda *_args: None),
                ("_unaccepted_dependencies", lambda *_args: ()),
                ("_read_json", self.read_json),
                ("required_check_fork_status", lambda *_args, **_options: False),
                ("evaluate_required_checks", lambda *_args, subject, **_options: check(
                    "PASS" if self.github.checks else self.open_check[0], () if self.github.checks else (self.open_check[1],),
                    subject, "9" * 64).validate()),
                ("load_profile", self.load_profile),
                ("next_conditions", self.conditions), ("head_sha40", lambda _root: self.local_head),
                ("worktree_clean", lambda _root: self.clean),
                ("_advance_issue_with_adc_session", self.advance), ("_delivery_readiness", self.readiness)):
            patcher = patch.object(cli, target, side_effect=value)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch("p_ases.record_refs.head_sha40", side_effect=lambda _root: self.local_head)
        patcher.start()
        self.addCleanup(patcher.stop)

    def read_json(self, path, label, **options):
        if label == "project Required Check configuration":
            return {"branch": {"required_checks": [{"name": "test", "trusted_app_id": 1}]}}
        return REAL_READ_JSON(path, label, **options)

    def load_profile(self, _root):
        if isinstance(self.profile, Exception):
            raise self.profile
        return self.profile

    def suite(self, **state):
        (self.root / "state.json").write_text(json.dumps(state), encoding="utf-8")

    def suite_runs(self):
        path = self.root / "runs.txt"
        return len(path.read_text()) if path.exists() else 0

    def conditions(self, state, *, until):
        self.assertEqual("closes", until)
        state.values.update(phase=cli.Phase(self.phase), adc=self.verified, pr={
            **FakePullRequestGitHub().pull_request(83), "number": 83, "head": {"sha": self.HEAD},
            "body": self.github.summary})
        rows = [{"condition": name, "status": "SATISFIED", "reason": "", "next_step": ""} for name in delivery_run.REQUIRED]
        rows.append({"condition": "git-hooks", "status": "MISSING", "reason": "no hooks", "next_step": ""})
        for row in rows:
            row.update(self.open.get(row["condition"], {}))
        return {"status": self.open.get("status", "INCOMPLETE"), "conditions": rows}

    def counted_gate(self, *_args, **_options):
        """Count requests of each kind, and stop like a waiting check."""
        for name, amount in (("remote_rest", 1), ("remote_graphql", 2), ("remote_write", 3)):
            current_metrics().add(name, amount)
        print(json.dumps({"status": "BLOCKED", "reasons": ["counted"], "evidence_refs": []}))
        return 2

    def advance(self, args, _repository, _github):
        self.calls.append(("advance", args.target, str(args.root)))
        if self.refuse == "advance":
            print(json.dumps({"status": "BLOCKED", "reasons": ["the scope is open"]}))
            return 2
        self.phase = args.target
        print(json.dumps({"status": "ADVANCED"}))
        return 0

    def readiness(self, args, *_rest):
        self.assertEqual("verification", self.phase)
        self.calls.append(("readiness", args.pr, args.head, *(str(getattr(args, name)) for name in (
            "plan", "verification", "acceptance", "self_audit", "independent_review"))))
        if self.refuse == "readiness":
            print(json.dumps({"status": "BLOCKED", "reasons": ["a label blocks"]}))
            return 2
        print(json.dumps({"status": "PASS", "reasons": [], "evidence_refs": ["readiness.json"]}))
        return 0

    def run_cli(self, *args):
        output, self.errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(self.errors):
            code = cli.main([*map(str, args), "--repo", "owner/repo", "--root", str(self.root)])
        return code, json.loads(output.getvalue())

    def form(self, *options, output="plan-input.json", environment="here"):
        return self.run_cli("verification", "plan-form", 29, self.root / output, "--environment", environment,
                            "--test-command", "python suite.py --output results.json", *options)

    OPTIONS = ("--environment", "here", "--artifact-type", "feature_e2e")

    def go(self, *options, default=OPTIONS):
        code, result = self.run_cli("delivery", "run", 29, *default, *options)
        return code, result["status"], {row["step"]: row for row in result["steps"]}

    def prepare(self):
        self.assertEqual(0, self.form("--check", "e2e_verification=python check.py")[0])
        return "--plan-input", self.root / "plan-input.json"

    def fill_audit(self, status="PASS"):
        path, = (self.root / ".p_ases/runs/29").glob("*/self-audit.json")
        value = json.loads(path.read_text(encoding="utf-8"))
        for item in value["items"]:
            item.update(status=status, evidence_refs=["spec.md"])
        path.write_text(json.dumps(value), encoding="utf-8")
        newer = path.stat().st_mtime_ns + 10**9
        os.utime(path, ns=(newer, newer))
        return path

    def review(self, verdict="PASS", name="review.json"):
        plan, = (path for path in (self.root / ".p_ases/plans/29").glob("*.json") if len(path.stem) == 64)
        path = self.root / name
        if not path.exists():
            code, result = self.run_cli("audit", "review-form", 29, 83, self.HEAD, plan, path)
            self.assertEqual(0, code, result)
        value = json.loads(path.read_text(encoding="utf-8"))
        value.update(context_id="reviewer", session_description="A complete review.", verdict=verdict)
        for item in value["review_units"]:
            item.update(status=verdict, evidence_refs=[
                f"spec.md#sha256={hashlib.sha256((self.root / 'spec.md').read_bytes()).hexdigest()}"])
        path.write_text(json.dumps(value), encoding="utf-8")
        return "--independent-review", path, "--output-sha256", hashlib.sha256(path.read_bytes()).hexdigest()

    def files_below(self, folder=".p_ases"):
        return {path.relative_to(self.root).as_posix(): path.read_bytes()
                for path in (self.root / folder).rglob("*") if path.is_file()}

    def test_the_plan_form_comes_from_the_matrix(self):
        code, result = self.form("--check", "e2e_verification=python3 check.py 'two words'",
                                 "--manual-check", "manual_verification=Look at it.")
        self.assertEqual((0, 4), (code, result["entries"]), result)
        value = json.loads((self.root / "plan-input.json").read_text(encoding="utf-8"))
        suite = [sys.executable, "suite.py", "--output", "results.json"]
        self.assertEqual([
            ("REQ-AA-001", "ORA-AA-001", "TST-AA-001", "here", suite, "", ["test_results"]),
            ("REQ-AA-002", "ORA-AA-002", "TST-AA-002", "here", suite, "", ["unit_suite"]),
            ("REQ-AA-001", "ORA-AA-001", "TST-AA-001", "here-e2e_verification",
             [sys.executable, "check.py", "two words"], "", ["e2e_verification"]),
            ("REQ-AA-001", "ORA-AA-001", "TST-AA-001", "here-manual_verification", [], "Look at it.",
             ["manual_verification"])],
            [tuple(row[name] for name in ("req_id", "oracle_id", "test_id", "target", "command", "manual_procedure",
                                          "evidence_required")) for row in value["entries"]])
        self.assertEqual({"ORA-AA-001": "The first result.", "ORA-AA-002": "The second result."},
                         {row["oracle_id"]: row["expected_behavior"] for row in value["oracles"]})
        self.assertEqual([("oracle", "docs/testing/traceability.md"), ("specification", "spec.md"),
                          ("test_specification", "docs/testing/tests.md"), ("test_map", "docs/testing/test-map.json")],
                         [(row["kind"], row["name"]) for row in value["sources"]])
        code, result = self.run_cli("verification", "plan", 29, self.root / "plan-input.json")
        self.assertEqual(0, code, result)

    def test_a_manual_item_of_the_map_gets_its_procedure(self):
        (self.root / "docs/testing/test-map.json").write_text(json.dumps({
            "schema": "PASES_TEST_MAP_V1", "manual": {"TST-AA-002": "a person looks"}, "migrating": [],
            "mapped": {"TST-AA-001": ["t.one"]}}), encoding="utf-8")
        # A code block belongs to the procedure, and a comment does not.
        tests = self.root / "docs/testing/tests.md"
        tests.write_text(self.TESTS.replace("Do two.\n", "Do two.\n\n```\n### make it\n```\n\n<!--\n### no\n-->\n"), encoding="utf-8")
        with patch("p_ases.plan_form.shutil.which", return_value=sys.executable):
            self.assertEqual(0, self.form("--check", "e2e_verification=tool --x")[0])
        entry = json.loads((self.root / "plan-input.json").read_text(encoding="utf-8"))["entries"][-1]
        self.assertEqual([sys.executable, "--x"], entry["command"])
        self.assertEqual(0, self.run_cli("verification", "plan", 29, self.root / "plan-input.json")[0])
        entry = json.loads((self.root / "plan-input.json").read_text(encoding="utf-8"))["entries"][1]
        self.assertEqual(([], "Do two. ``` ### make it ```", ["manual_verification"]),
                         (entry["command"], entry["manual_procedure"], entry["evidence_required"]))

    def test_an_incomplete_matrix_or_option_gives_no_form(self):
        matrix = self.root / "docs/testing/traceability.md"
        for text, reason in ((self.MATRIX.replace("REQ-AA-002", "REQ-AB-002"), "links REQ-AA-002 to no Oracle"),
                             (self.MATRIX.replace("[ORA-AA-001](tests.md#a)", "none"), "links REQ-AA-001 to no Oracle"),
                             (self.MATRIX.replace("[ORA-AA-001]", "[ORA-AB-001]"), "no text under the heading of ORA-AB-001")):
            matrix.write_text(text, encoding="utf-8")
            code, result = self.form()
            self.assertEqual(2, code)
            self.assertIn(reason, result["reasons"][0])
        matrix.write_text(self.MATRIX, encoding="utf-8")
        tests = self.root / "docs/testing/tests.md"
        tests.write_text(self.TESTS.replace("The first\nresult.\n", ""), encoding="utf-8")
        self.assertIn("no text under the heading of ORA-AA-001", self.form()[1]["reasons"][0])
        tests.write_text(self.TESTS, encoding="utf-8")
        for options, reason in (
                (("--check", "e2e_verification=no-such-program-here a"), "was not found"),
                (("--check", "e2e_verification=./check.sh"), "was not found"),
                (("--check", "e2e_verification=python a.py", "--manual-check", "e2e_verification=Look."), "only once")):
            self.assertIn(reason, self.form(*options)[1]["reasons"][0])
        code, result = self.form("--check", "e2e_verification=python 'check.py")
        self.assertIn("cannot be split into words", result["reasons"][0])
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            self.form("--check", "no kind")
        self.assertFalse((self.root / "plan-input.json").exists())

    def test_one_command_repeats_until_readiness(self):
        code, status, steps = self.go()
        self.assertEqual((2, "STOPPED", "NEEDED"), (code, status, steps["plan"]["status"]))
        self.assertIn("verification plan-form 29", steps["plan"]["next_step"])
        code, status, steps = self.go(*self.prepare())
        self.assertEqual({"state": "DONE", "plan": "DONE", "evidence": "DONE", "verification": "DONE",
                          "acceptance": "DONE", "self-audit": "NEEDED", "independent-review": "NEEDED"},
                         {name: row["status"] for name, row in steps.items()}, steps)
        self.assertEqual((2, "STOPPED", 2, 1), (code, status, len(self.github.comments), self.suite_runs()))
        self.assertEqual((2, 3), (steps["evidence"]["commands_run"], steps["evidence"]["records_added"]))
        self.assertEqual({"checklist:01": "The result is correct."}, steps["self-audit"]["checklist"])
        self.assertEqual((["issue-comment:1"], ["issue-comment:2"]), (steps["verification"]["writes"], steps["acceptance"]["writes"]))
        self.assertGreater(steps["evidence"]["seconds"], 0)
        self.assertGreater(steps["verification"]["github_requests"], 1)
        self.assertIn("audit review-form 29", steps["independent-review"]["next_step"])
        self.assertIn('evidence: run ["', self.errors.getvalue())
        with patch.object(cli, "_verification_gate", side_effect=self.counted_gate):
            self.assertEqual(6, self.go()[2]["verification"]["github_requests"])
        code, status, steps = self.go()
        self.assertEqual(("NEEDED", {"checklist:01": "The result is correct."}),
                         (steps["self-audit"]["status"], steps["self-audit"]["checklist"]))
        self.assertFalse([name for name, row in steps.items() if "writes" in row])
        self.fill_audit()
        code, status, steps = self.go()
        self.assertEqual(("DONE", "NEEDED"), (steps["self-audit"]["status"], steps["independent-review"]["status"]), steps)
        self.assertEqual([], self.calls)
        code, status, steps = self.go(*self.review())
        self.assertEqual((0, "READY"), (code, status), steps)
        self.assertEqual(("DONE", "DONE", "DONE"), tuple(steps[name]["status"] for name in (
            "independent-review", "phase", "readiness")))
        self.assertEqual(["advance", "readiness"], [row[0] for row in self.calls])
        self.assertEqual(("verification", str(self.root)), self.calls[0][1:])
        before = self.files_below()
        code, status, steps = self.go()
        self.assertEqual((0, "READY"), (code, status))
        self.assertEqual({"REUSED"}, {steps[name]["status"] for name in (
            "plan", "evidence", "self-audit", "independent-review", "phase")})
        self.assertEqual((2, 1, before), (len(self.github.comments), self.suite_runs(), self.files_below()))
        self.assertEqual(self.calls[1], self.calls[2])

    def test_the_results_equal_those_of_the_separate_commands(self):
        option = self.prepare()
        self.go(*option)
        form = self.fill_audit()
        self.go()
        folders = [f".p_ases/{name}" for name in ("plans", "verification", "acceptance", "audits")]
        together = {folder: self.files_below(folder) for folder in folders}
        bodies = [row["body"] for row in self.github.comments]
        audit_input = form.read_bytes()
        for folder in folders:
            shutil.rmtree(self.root / folder)
        self.github.comments.clear()
        subject = (29, 83, self.HEAD)
        plan = self.run_cli("verification", "plan", 29, option[1])[1]["plan_path"]
        result = self.run_cli("verification", "final", *subject, plan)[1]["evidence_refs"][-2]
        observations = self.root / "observations.json"
        self.run_cli("acceptance", "prepare", *subject, plan, "feature_e2e", observations)
        accepted = self.run_cli("acceptance", "validate", *subject, plan, "feature_e2e", observations, result)[1]
        self.run_cli("acceptance", "publish", 29, accepted["evidence_refs"][0])
        (self.root / "audit.json").write_bytes(audit_input)
        self.run_cli("audit", "self", *subject, plan, self.root / "audit.json")
        self.assertEqual(together, {folder: self.files_below(folder) for folder in folders})
        self.assertEqual(bodies, [row["body"] for row in self.github.comments])

    def test_a_failed_command_stops_before_the_gates_and_runs_again(self):
        option = self.prepare()
        for state, reason, records in (
                ({"status": 1}, "exit status 1", 3), ({"status": 0, "one": "FAIL"}, "mapped test failed: TST-AA-001", 3),
                ({"status": 0, "one": "SKIPPED"}, "mapped test was skipped", 3),
                ({"status": 0, "head": "e" * 40}, "another commit", 3),
                ({"status": 0, "command": ["other"]}, "another command", 3),
                ({"status": 0, "claimed": 1}, "another exit status", 3),
                ({"status": 0, "environment": "there"}, "another environment", 3),
                ({"status": 0, "time": "2020-01-01T00:00:00+00:00"}, "older than this run", 3),
                ({"status": 3, "write": False}, "older than this run", 3)):
            with self.subTest(state=state):
                self.suite(**state)
                code, status, steps = self.go(*option)
                self.assertEqual((2, "STOPPED"), (code, status))
                self.assertIn(reason, steps["evidence"]["reason"])
                self.assertEqual("BLOCKED", steps["evidence"]["status"])
                self.assertNotIn("verification", steps)
                self.assertEqual([], self.github.comments)
        runs = self.suite_runs()
        self.suite(status=0)
        code, status, steps = self.go()
        self.assertEqual(("DONE", runs + 1), (steps["evidence"]["status"], self.suite_runs()), steps)
        self.assertRegex(steps["evidence"]["reason"], r"; records of this HEAD that do not pass and stay saved: [1-9]")
        self.assertRegex(self.go()[2]["evidence"]["reason"], r"records of this HEAD that do not pass and stay saved: [1-9]")
        self.assertTrue(any(b'"outcome":"FAIL"' in data.replace(b" ", b"") for data in self.files_below(".p_ases/evidence").values()))

    def test_a_missing_result_file_or_a_changed_checkout_records_nothing(self):
        option = self.prepare()
        self.suite(status=2, write=False)
        self.assertIn("wrote no test results", self.go(*option)[2]["evidence"]["reason"])
        self.clean = False
        runs = self.suite_runs()
        self.assertIn("not the clean HEAD", self.go()[2]["evidence"]["reason"])
        self.assertEqual(runs, self.suite_runs())
        self.clean = True
        real = delivery_run.run_command

        def dirty(*arguments):
            result = real(*arguments)
            self.clean = False
            return result

        self.suite(status=0)
        with patch.object(delivery_run, "run_command", side_effect=dirty):
            self.assertIn("changed while the command ran", self.go()[2]["evidence"]["reason"])
        self.assertEqual({}, {name: data for name, data in self.files_below(".p_ases/evidence").items() if "results" in name})
        (self.root / "suite.py").write_text("import pathlib; print('made'); pathlib.Path('results.json').write_text('no')")
        self.clean = True
        reason = self.go()[2]["evidence"]["reason"]
        self.assertIn("not valid JSON", reason)
        self.assertEqual("made", (self.root / reason.rpartition(" ")[2]).read_text(encoding="utf-8").strip())

    def test_a_result_file_that_was_not_written_again_is_old(self):
        # A file that was not written again is old, also when it names a later time.
        option = self.prepare()
        self.suite(status=1, time="2100-01-01T00:00:00+00:00")
        self.go(*option)
        self.suite(status=0, write=False)
        self.assertIn("older than this run", self.go()[2]["evidence"]["reason"])

    def test_one_run_of_a_command_is_recorded_for_each_of_its_entries(self):
        option = self.prepare()
        self.suite(status=0, one="SKIPPED")
        self.go(*option)
        self.suite(status=1)
        steps = self.go()[2]
        self.assertEqual("BLOCKED", steps["evidence"]["status"])
        rows = [json.loads(data) for data in self.files_below(".p_ases/evidence").values() if b'"unit_suite"' in data]
        self.assertEqual(["PASS", "FAIL"], [row["outcome"] for row in sorted(rows, key=lambda row: row["observed_at"])])

    def test_a_pull_request_that_moves_while_records_are_saved_stops(self):
        option = self.prepare()
        real = cli._store_observation

        def moved(*arguments):
            result = real(*arguments)
            if arguments[3]["evidence_type"] == "e2e_verification":  # The last record of this run.
                self.github.head = "e" * 40
            return result

        with patch.object(cli, "_store_observation", side_effect=moved):
            code, status, steps = self.go(*option)
        self.assertEqual((2, "BLOCKED"), (code, steps["evidence"]["status"]))
        self.assertNotIn("verification", steps)

    def test_an_earlier_failure_is_named_when_a_later_command_gives_no_result(self):
        option = self.prepare()
        self.suite(status=1)
        real = delivery_run.run_command

        def second_stops(rows, *arguments):
            if "check.py" in rows[0].entry.command:
                raise delivery_run.DeliveryRunError("no result")
            return real(rows, *arguments)

        with patch.object(delivery_run, "run_command", side_effect=second_stops):
            reason = self.go(*option)[2]["evidence"]["reason"]
        self.assertRegex(reason, "exit status 1; .*; no result; records of this HEAD that do not pass and stay saved: 2$")
        self.suite(status=1, x=1)
        self.assertRegex(self.go()[2]["evidence"]["reason"], "records of this HEAD that do not pass and stay saved: 4$")

    def test_a_failed_command_names_its_environment_when_the_option_is_missing(self):
        option = self.prepare()
        self.suite(status=1)
        self.go(*option)
        for options in ((), ("--dry-run",)):
            row = self.go(*options, default=("--artifact-type", "feature_e2e"))[2]["evidence"]
            self.assertEqual("BLOCKED", row["status"])
            self.assertIn("give --environment NAME when this machine is it: here", row["next_step"])

    def test_only_the_named_environment_of_a_command_runs_here(self):
        self.form("--check", "e2e_verification=python check.py")
        path = self.root / "plan-input.json"
        value = json.loads(path.read_text(encoding="utf-8"))
        checks = [row for row in value["entries"] if row["evidence_required"] == ["e2e_verification"]]
        value["entries"] += [{**row, "environment": "there", "target": "there"} for row in checks]
        value["tests"] += [{**row, "target": "there"} for row in value["tests"] if row["target"] == checks[0]["target"]]
        path.write_text(json.dumps(value), encoding="utf-8")
        self.suite(status=1)
        self.go("--plan-input", path)
        self.suite(status=0)
        row = self.go()[2]["evidence"]
        self.assertEqual(("NEEDED", ["there"]), (row["status"], [item["environment"] for item in row["by_hand"]]))
        self.assertRegex(row["reason"], "need a person or another environment; records of this HEAD that do not pass and stay saved: 2$")
        saved = [json.loads(data) for data in self.files_below(".p_ases/evidence").values() if b'"runner_source"' in data]
        self.assertEqual({"here"}, {item["environment"] for item in saved})

    def test_each_record_starts_with_new_reads(self):
        option = self.prepare()
        seen = []
        real = cli.verify_adc
        with patch.object(cli, "shared_read_pass", side_effect=lambda client, **_options: (
                seen.append("pass"), contextlib.nullcontext())[1]), \
                patch.object(cli, "verify_adc", side_effect=lambda *values: (seen.append("read"), real(*values))[1]), \
                patch.object(delivery_run, "run_command", side_effect=lambda *values, real=delivery_run.run_command: (
                    seen.append("command"), real(*values))[1]):
            self.go(*option)
        after = [seen[index + 1:index + 3] for index, name in enumerate(seen) if name == "command"]
        self.assertEqual([["pass", "read"]] * 2, after)

    def test_the_run_reads_github_less_often_than_the_separate_commands(self):
        kinds = ("e2e_verification", "integration_suite", "static_analysis", "security_check")
        self.form(*(word for kind in kinds for word in ("--check", f"{kind}=python check.py")))
        option = "--plan-input", self.root / "plan-input.json"
        before = self.github.reads
        self.go(*option)
        together = self.github.reads - before
        records = [json.loads(data) for name, data in self.files_below(".p_ases/evidence").items() if b'"runner_source"' in data]
        plan, = (path for path in (self.root / ".p_ases/plans/29").glob("*.json") if len(path.stem) == 64)
        self.github.comments.clear()
        before, subject = self.github.reads, (29, 83, self.HEAD)
        self.run_cli("verification", "plan", 29, option[1])
        for index, row in enumerate(records):
            form = self.root / f"row-{index}.json"
            form.write_text(json.dumps({name: row[name] for name in (
                "command", "entry_key", "environment", "evidence_type", "exit_status", "manual_procedure", "observed_at",
                "outcome", "output_sha256", "runner_source")}), encoding="utf-8")
            results = ("--test-results", self.root / "results.json") if row["evidence_type"] == "test_results" else ()
            self.assertEqual(0, self.run_cli("verification", "collect", *subject, plan, form, *results)[0])
        result = self.run_cli("verification", "final", *subject, plan)[1]["evidence_refs"][-2]
        self.run_cli("acceptance", "prepare", *subject, plan, "feature_e2e", self.root / "observations.json")
        accepted = self.run_cli("acceptance", "validate", *subject, plan, "feature_e2e", self.root / "observations.json", result)[1]
        self.run_cli("acceptance", "publish", 29, accepted["evidence_refs"][0])
        separate = self.github.reads - before
        self.assertEqual(6, len(records))
        self.assertLess(together, separate)

    def test_a_waiting_check_saves_nothing_and_hides_no_review(self):
        self.github.checks = False
        code, status, steps = self.go(*self.prepare())
        self.assertEqual((2, "BLOCKED", "a check is queued"), (code, steps["verification"]["status"], steps["verification"]["reason"]))
        self.assertEqual((["NEEDED", "NEEDED"], []), ([steps[name]["status"] for name in ("self-audit", "independent-review")],
                                                      self.github.comments))
        self.assertEqual({}, self.files_below(".p_ases/verification"))
        self.github.checks = True
        code, status, steps = self.go()
        self.assertEqual(("REUSED", "DONE", 1), (steps["evidence"]["status"], steps["verification"]["status"], self.suite_runs()))

    def test_an_interrupted_publication_is_not_repeated(self):
        self.github.lose_answer = True
        option = self.prepare()
        with self.assertRaises(KeyboardInterrupt):
            self.go(*option)
        self.assertEqual(1, len(self.github.comments))
        self.github.lose_answer = False
        self.go()
        self.go()
        self.assertEqual((2, 1), (len(self.github.comments), self.suite_runs()))

    def test_evidence_of_another_head_contract_or_plan_is_not_used(self):
        self.go(*self.prepare())
        self.fill_audit()
        self.go(*self.review())
        self.HEAD = self.local_head = self.github.head = "d" * 40
        self.pr_binding = replace(self.pr_binding, pr_head_sha40=self.HEAD)
        self.suite(status=0, head=self.HEAD)
        self.phase = "execution"
        steps = self.go()[2]
        self.assertEqual(("REUSED", "DONE", "NEEDED", "NEEDED", 2), (*(steps[name]["status"] for name in (
            "plan", "evidence", "self-audit", "independent-review")), self.suite_runs()), steps)
        (self.root / "spec.md").write_text(self.files["spec.md"] + "\nChanged.\n", encoding="utf-8")
        steps = self.go()[2]
        self.assertEqual(("NEEDED", ["state", "plan"]), (steps["plan"]["status"], list(steps)))
        self.prepare_again = self.form("--check", "e2e_verification=python check.py", output="second.json")
        steps = self.go("--plan-input", self.root / "second.json")[2]
        self.assertEqual(("DONE", "DONE", "NEEDED", 3), (*(steps[name]["status"] for name in (
            "plan", "evidence", "self-audit")), self.suite_runs()), steps)
        self.pointer = ADCPointer(502, "e" * 64, 1234, "approved")
        self.verified.pointer, self.contract.sha256 = self.pointer, "e" * 64
        self.binding = replace(self.binding, adc_comment_id=502, adc_sha256="e" * 64)
        self.pr_binding = replace(self.pr_binding, adc_comment_id=502, adc_sha256="e" * 64)
        self.assertEqual("NEEDED", self.go()[2]["plan"]["status"])

    def test_a_review_that_passes_before_the_checks_opens_nothing(self):
        self.github.checks = False
        self.go(*self.prepare())
        self.fill_audit()
        code, status, steps = self.go(*self.review())
        # The review is saved while a check is open, and nothing after the gates starts.
        self.assertEqual(("DONE", "DONE", "BLOCKED", 2, "STOPPED"), (
            steps["independent-review"]["status"], steps["self-audit"]["status"], steps["verification"]["status"], code, status))
        self.assertEqual(([], []), (self.calls, [name for name in ("acceptance", "phase", "readiness") if name in steps]))
        code, status, steps = self.go()
        self.assertEqual(("REUSED", "STOPPED", []), (steps["independent-review"]["status"], status, self.calls))
        # A failed check is the same for the steps, also when the review is read for the first time.
        self.open_check = ("FAIL", "a check failed")
        for option in ((), self.review(name="later.json")):
            code, status, steps = self.go(*option)
            self.assertEqual((2, "STOPPED", "BLOCKED", "a check failed", []), (
                code, status, steps["verification"]["status"], steps["verification"]["reason"], self.calls))
            self.assertIn(steps["independent-review"]["status"], ("REUSED", "DONE"))
            self.assertEqual([], [name for name in ("acceptance", "phase", "readiness") if name in steps])
        self.github.checks = True
        code, status, steps = self.go()
        self.assertEqual((0, "READY", "REUSED", 1), (code, status, steps["independent-review"]["status"], self.suite_runs()))
        # On a new HEAD, neither the passing check nor the passing review of the old HEAD counts.
        self.HEAD = self.local_head = self.github.head = "d" * 40
        self.pr_binding = replace(self.pr_binding, pr_head_sha40=self.HEAD)
        self.suite(status=0, head=self.HEAD)
        self.phase, self.github.checks, self.calls = "execution", False, []
        code, status, steps = self.go()
        self.assertEqual(("DONE", "BLOCKED", "NEEDED", "STOPPED", [], 2), (
            *(steps[name]["status"] for name in ("evidence", "verification", "independent-review")), status, self.calls,
            self.suite_runs()))

    def check_tests(self, names="t.one", output="plan-input.json"):
        return self.form("--check-tests", f"e2e_verification={names}", output=output)

    def test_named_tests_of_the_one_run_give_evidence_of_another_kind(self):
        code, result = self.check_tests(" t.one , t.one")
        self.assertEqual((0, 3), (code, result["entries"]), result)
        entries = json.loads((self.root / "plan-input.json").read_text(encoding="utf-8"))["entries"]
        entry = entries[-1]
        self.assertEqual(("REQ-AA-001", "TST-AA-001", "here-e2e_verification", ["e2e_verification"], entries[0]["command"],
                          "These tests in the run of all tests show the result: t.one"),
                         tuple(entry[name] for name in ("req_id", "test_id", "target", "evidence_required", "command", "acceptance")))
        option = ("--plan-input", self.root / "plan-input.json")
        code, status, steps = self.go(*option)
        self.assertEqual((1, 3, "DONE", 1), (steps["evidence"]["commands_run"], steps["evidence"]["records_added"],
                                             steps["acceptance"]["status"], self.suite_runs()), steps)
        self.fill_audit()
        self.assertEqual("READY", self.go(*self.review())[1])
        self.assertEqual(1, self.suite_runs())

    def test_each_item_with_a_named_test_has_its_entry(self):
        (self.root / "docs/testing/traceability.md").write_text(self.MATRIX.replace(
            "[TST-AA-001](tests.md#b)", "[TST-AA-001](tests.md#b), [TST-AA-002](tests.md#b)"), encoding="utf-8")
        (self.root / "docs/testing/test-map.json").write_text(json.dumps({
            "schema": "PASES_TEST_MAP_V1", "manual": {}, "migrating": [],
            "mapped": {"TST-AA-001": ["t.one"], "TST-AA-002": ["t.two"]}}), encoding="utf-8")
        self.assertEqual(0, self.check_tests("t.two,t.one")[0])
        entries = json.loads((self.root / "plan-input.json").read_text(encoding="utf-8"))["entries"]
        self.assertEqual([("TST-AA-001", "t.one"), ("TST-AA-002", "t.two")], [
            (row["test_id"], row["acceptance"].rpartition(": ")[2]) for row in entries
            if row["evidence_required"] == ["e2e_verification"]])
        code, status, steps = self.go("--plan-input", self.root / "plan-input.json")
        self.assertEqual((1, "DONE", 1), (steps["evidence"]["commands_run"], steps["acceptance"]["status"], self.suite_runs()))

    def test_two_oracles_of_one_test_item_give_a_plan(self):
        (self.root / "docs/testing/traceability.md").write_text(self.MATRIX.replace(
            "[ORA-AA-001](tests.md#a)", "[ORA-AA-001](tests.md#a), [ORA-AA-002](tests.md#a)"), encoding="utf-8")
        self.assertEqual(0, self.check_tests()[0])
        value = json.loads((self.root / "plan-input.json").read_text(encoding="utf-8"))
        self.assertEqual((5, 3), (len(value["entries"]), len(value["tests"])))
        code, status, steps = self.go("--plan-input", self.root / "plan-input.json")
        self.assertEqual(("DONE", "DONE", 1), (steps["plan"]["status"], steps["acceptance"]["status"], self.suite_runs()), steps)

    def test_a_named_test_that_does_not_pass_gives_no_evidence(self):
        self.check_tests()
        option = ("--plan-input", self.root / "plan-input.json")
        for state, reason in (({"status": 0, "one": "SKIPPED"}, "mapped test was skipped"),
                              ({"status": 0, "name": "t.other"}, "mapped test was not executed"),
                              ({"status": 1, "one": "FAIL"}, "exit status 1"),
                              ({"status": 0, "head": "d" * 40}, "another commit")):
            with self.subTest(state=state):
                self.suite(**state)
                code, status, steps = self.go(*option)
                self.assertEqual((2, "BLOCKED", "STOPPED"), (code, steps["evidence"]["status"], status))
                self.assertIn(reason, steps["evidence"]["reason"])
                self.assertEqual([], [name for name in ("verification", "acceptance", "readiness") if name in steps])
                # Verification alone also refuses, although the record of the other kind can be PASS.
                code, result = self.run_cli("verification", "validate", 29, "auto")
                self.assertEqual(2, code)
                self.assertNotEqual("PASS", result["status"])
                option = ()

    def test_only_a_mapped_test_of_each_requirement_gives_evidence(self):
        for names, reason in (("t.two", "names no mapped test of REQ-AA-001"), ("t.one,t.two", "does not give to a requirement"),
                              ("t.one,", "does not give to a requirement")):
            code, result = self.check_tests(names)
            self.assertEqual(2, code)
            self.assertIn(reason, result["reasons"][0])
        self.assertIn("only once", self.form("--check-tests", "e2e_verification=t.one", "--check",
                                             "e2e_verification=python check.py")[1]["reasons"][0])
        self.contract.requirement_ids = ("REQ-AA-001", "REQ-AA-002")
        self.assertIn("names no mapped test of REQ-AA-002", self.check_tests()[1]["reasons"][0])
        self.contract.requirement_ids = ("REQ-AA-001",)
        (self.root / "docs/testing/test-map.json").unlink()
        self.assertIn("names no mapped test of REQ-AA-001", self.check_tests()[1]["reasons"][0])
        self.assertFalse((self.root / "plan-input.json").exists())

    def test_a_wrong_or_long_approval_summary_stops_before_the_first_command(self):
        plan = self.prepare()
        cases = {"exactly one approval summary": "Closes #29\n",
                 "may contain only lists": APPROVAL_SUMMARY + "text\n",
                 "contains " + "a1" * 20: APPROVAL_SUMMARY.replace("One limit", "HEAD " + "a1" * 20),
                 "at most 1,900": APPROVAL_SUMMARY.replace("One limit", "長" * 1_800)}
        for phase in ("execution", "verification"):
            for reason, summary in cases.items():
                with self.subTest(reason, phase=phase):
                    self.phase, self.github.summary, before = phase, summary, self.files_below()
                    for options, expected in ((plan, (2, "STOPPED")), ((*plan, "--dry-run"), (0, "PREVIEW"))):
                        code, status, steps = self.go(*options)
                        self.assertEqual(expected, (code, status))
                        self.assertEqual(["state", "approval-request"], list(steps))
                        row = steps["approval-request"]
                        self.assertEqual("NEEDED", row["status"])
                        self.assertIn(reason, row["reason"])
                        self.assertIn("gh pr edit", row["next_step"])
                        self.assertNotIn("verification-rework", row["next_step"])
                    self.assertEqual((0, [], [], before), (
                        self.suite_runs(), self.github.comments, self.calls, self.files_below()))
        self.phase = "execution"
        self.profile.final_delivery_review_mode = "external_reviewer"
        self.assertNotIn("approval-request", self.go(*plan)[2])
        self.assertEqual(1, self.suite_runs())
        self.profile = cli.ProfileError("no profile")
        row = self.go(*plan)[2]["approval-request"]
        self.assertEqual(("BLOCKED", "no profile"), (row["status"], row["reason"]))

    def test_another_plan_input_is_refused(self):
        self.go(*self.prepare())
        self.form(output="other.json")
        code, status, steps = self.go("--plan-input", self.root / "other.json")
        self.assertEqual((2, "BLOCKED"), (code, steps["plan"]["status"]))
        self.assertEqual(2, len(self.files_below(".p_ases/plans")))
        self.assertEqual("REUSED", self.go("--plan-input", self.root / "plan-input.json")[2]["plan"]["status"])

    def test_a_person_adds_the_evidence_that_no_command_gives(self):
        self.form("--check", "e2e_verification=python check.py", "--manual-check", "manual_verification=Look at it.")
        option = ("--plan-input", self.root / "plan-input.json")
        code, status, steps = self.go(*option, default=("--artifact-type", "feature_e2e"))
        self.assertEqual(("NEEDED", 4, 0), (steps["evidence"]["status"], len(steps["evidence"]["by_hand"]), self.suite_runs()))
        self.assertIn("--environment NAME", steps["evidence"]["next_step"])
        code, status, steps = self.go()
        row, = steps["evidence"]["by_hand"]
        self.assertEqual(("Look at it.", 1), (row["procedure"], self.suite_runs()))
        self.assertNotIn("independent-review", steps)
        steps = self.go("--independent-review", self.root / "r.json", "--output-sha256", "0" * 64)[2]
        self.assertIn("was not read", steps["independent-review"]["reason"])
        form = self.root / row["form"]
        value = json.loads(form.read_text(encoding="utf-8"))
        value.update(observed_at="2026-10-11T00:00:00Z", outcome="PASS")
        form.write_text(json.dumps(value), encoding="utf-8")
        self.assertEqual("NEEDED", self.go()[2]["evidence"]["status"])
        self.assertEqual("PASS", json.loads(form.read_text(encoding="utf-8"))["outcome"])
        plan, = (path for path in (self.root / ".p_ases/plans/29").glob("*.json") if len(path.stem) == 64)
        code, result = self.run_cli("verification", "collect", 29, 83, self.HEAD, plan, form, "--output-file", self.root / "spec.md")
        self.assertEqual(0, code, result)
        self.assertEqual("REUSED", self.go()[2]["evidence"]["status"])
        value.update(observed_at="2026-10-12T00:00:00Z", outcome="FAIL")
        form.write_text(json.dumps(value), encoding="utf-8")
        self.run_cli("verification", "collect", 29, 83, self.HEAD, plan, form, "--output-file", self.root / "spec.md")
        for options in ((), ("--dry-run",)):
            code, status, steps = self.go(*options)
            self.assertEqual((2, "STOPPED", "BLOCKED"), (code, status, steps["evidence"]["status"]))
            self.assertRegex(steps["evidence"]["reason"], "records of this HEAD that do not pass and stay saved: 1$")
            self.assertIn("repeat the observation", steps["evidence"]["next_step"])
            self.assertEqual(bool(options), "self-audit" in steps)
        row = self.go()[2]["evidence"]
        self.assertIn("the newest record does not pass", row["reason"])
        self.assertIn("correct the cause", row["next_step"])

    def test_a_preview_writes_nothing(self):
        option = self.prepare()
        before = self.files_below("")
        code, status, steps = self.go("--dry-run", *option)
        self.assertEqual((0, "PREVIEW", "WOULD_RUN", before), (code, status, steps["plan"]["status"], self.files_below("")))
        self.run_cli("verification", "plan", 29, option[1])
        before = self.files_below("")
        code, status, steps = self.go("--dry-run")
        self.assertEqual((0, "PREVIEW"), (code, status))
        self.assertEqual([([sys.executable, "suite.py", "--output", "results.json"], 2), ([sys.executable, "check.py"], 1)],
                         [(row["command"], row["records"]) for row in steps["evidence"]["commands"]])
        self.assertEqual({"evidence": "WOULD_RUN", "verification": "WOULD_RUN", "acceptance": "WOULD_RUN",
                          "self-audit": "NEEDED", "independent-review": "NEEDED", "phase": "WOULD_RUN", "readiness": "WOULD_RUN"},
                         {name: row["status"] for name, row in steps.items() if name not in {"state", "plan"}})
        self.assertEqual((before, [], [], ""), (self.files_below(""), self.github.comments, self.calls, self.errors.getvalue()))
        self.go()
        self.fill_audit()
        review = self.review()
        before, comments = self.files_below(""), len(self.github.comments)
        code, status, steps = self.go("--dry-run", *review)
        self.assertEqual(("WOULD_RUN", "WOULD_RUN"), (steps["self-audit"]["status"], steps["independent-review"]["status"]))
        self.assertEqual((before, comments, []), (self.files_below(""), len(self.github.comments), self.calls))
        code, status, steps = self.go("--dry-run", "--independent-review", self.root / "none.json", "--output-sha256", "0" * 64)
        self.assertEqual((2, "BLOCKED"), (code, steps["independent-review"]["status"]))

    def test_an_open_condition_or_a_started_user_review_stops_first(self):
        option = self.prepare()
        self.open = {"closes": {"status": "MISSING", "reason": "no Closes line", "next_step": "add it"},
                     "binding": {"status": "UNKNOWN", "reason": "not readable", "next_step": ""}}
        code, status, steps = self.go(*option)
        self.assertEqual((2, "STOPPED", {"closes", "binding"}), (code, status, set(steps)))
        self.assertEqual("add it", steps["closes"]["next_step"])
        for name in ("issue", "adc", "binding", "phase-execution", "traceability-and-scope", "pull-request", "pr-binding", "closes"):
            self.open = {name: {"status": "MISSING"}}
            self.assertEqual([name], list(self.go(*option)[2]))
            self.open = {name: {"condition": "renamed"}}
            self.assertEqual([name], list(self.go(*option)[2]))
        self.phase, self.open = "verification", {"traceability-and-scope": {"status": "MISSING", "next_step": "correct it"}}
        self.assertIn("run `issue verification-rework`; correct it", self.go(*option)[2]["traceability-and-scope"]["next_step"])
        self.open = {}
        self.phase = "user-review"
        for change in ({}, {"status": "MERGED"}, {"status": "CLOSED"}):
            self.open = change
            code, status, steps = self.go(*option)
            self.assertEqual((0, "NOTHING_TO_DO", ["state"]), (code, status, list(steps)))
            self.phase = "execution"
        self.open, self.phase = {}, "verification"
        session = self.root / ".p_ases/user-review/29/x/session.json"
        session.parent.mkdir(parents=True)
        session.write_text("e" * 40, encoding="utf-8")
        self.assertEqual("STOPPED", self.go(*option)[1])
        session.write_text(self.HEAD, encoding="utf-8")
        self.assertEqual("NOTHING_TO_DO", self.go()[1])

    def test_a_review_or_an_audit_that_does_not_pass_stops_before_the_phase(self):
        self.go(*self.prepare())
        self.fill_audit("FAIL")
        code, status, steps = self.go(*self.review("FAIL"))
        self.assertEqual((2, "BLOCKED", "BLOCKED", []), (code, steps["self-audit"]["status"],
                                                        steps["independent-review"]["status"], self.calls))
        self.fill_audit("PASS")
        code, status, steps = self.go()
        self.assertEqual(("DONE", "BLOCKED"), (steps["self-audit"]["status"], steps["independent-review"]["status"]))
        self.assertIn("the verdict FAIL", steps["independent-review"]["reason"])
        arguments = self.review("PASS", "second.json")
        code, status, steps = self.go(*arguments[:3], "0" * 64)
        self.assertEqual(("BLOCKED", []), (steps["independent-review"]["status"], self.calls))
        code, result = self.run_cli("delivery", "run", 29, *arguments[:2])
        self.assertEqual(2, code)
        self.assertIn("together", result["reasons"][0])
        for name, calls in (("advance", ["advance"]), ("readiness", ["advance", "readiness"])):
            self.refuse, self.calls = name, []
            code, status, steps = self.go(*arguments)
            self.assertEqual((2, "STOPPED", "BLOCKED", calls), (
                code, status, list(steps.values())[-1]["status"], [row[0] for row in self.calls]))
        self.assertIn("verification-rework", steps["readiness"]["next_step"])
        self.refuse = None
        self.assertEqual("READY", self.go(*arguments)[1])
        (self.root / "spec.md").write_text(self.files["spec.md"], encoding="utf-8")
        form, = (self.root / ".p_ases/runs/29").glob("*/self-audit.json")
        form.write_text("{}", encoding="utf-8")
        row = self.go()[2]["self-audit"]
        self.assertEqual("BLOCKED", row["status"])
        # After the phase change, a correction needs its record before the first edit.
        self.assertIn("run `issue verification-rework`", row["next_step"])
        self.phase = "execution"
        self.assertNotIn("verification-rework", self.go()[2]["self-audit"]["next_step"])

    def test_only_the_newest_passing_record_of_the_exact_subject_counts(self):
        seen = []
        real = delivery_run.open_evidence
        self.go(*self.prepare())
        with patch.object(delivery_run, "open_evidence", side_effect=lambda *values: seen.append(values) or real(*values)):
            self.go()
        plan, subject, records, results = seen[0]
        self.assertEqual(([], 0), real(plan, subject, records, results))
        total = len(records)
        other = [replace(row, subject=replace(subject, plan_sha256="f" * 64)) for row in records]
        self.assertEqual((total, 0), (len(real(plan, subject, other, results)[0]), real(plan, subject, other, results)[1]))
        row = next(row for row in records if row.evidence_type == "e2e_verification")
        for moment, expected in (("2000-01-01T00:00:00Z", (0, 1)), ("2100-01-01T00:00:00Z", (1, 1))):
            failed = replace(row, outcome="FAIL", exit_status=1, observed_at=moment)
            missing, refused = real(plan, subject, [*records, failed], results)
            self.assertEqual(expected, (len(missing), refused))
        # Without the stored results of its tests, a saved PASS proves nothing, so the command runs again.
        for path in self.root.glob(".p_ases/**/*.json"):
            if b"PASES_TEST_RESULTS_V1" in path.read_bytes():
                path.unlink()
        self.assertEqual(("DONE", 2), (self.go()[2]["evidence"]["status"], self.suite_runs()))

    def test_a_newer_form_and_another_plan_replace_a_saved_audit(self):
        self.go(*self.prepare())
        self.fill_audit()
        self.assertEqual("DONE", self.go()[2]["self-audit"]["status"])
        self.fill_audit("FAIL")
        self.assertEqual("BLOCKED", self.go()[2]["self-audit"]["status"])
        self.fill_audit("PASS")
        self.assertEqual("DONE", self.go()[2]["self-audit"]["status"])
        # A result of the separate command is newer than the form, so the old form does not replace it.
        form = self.fill_audit("PASS")
        os.utime(form, ns=(1, 1))
        plan, = (path for path in (self.root / ".p_ases/plans/29").glob("*.json") if len(path.stem) == 64)
        failed = self.root / "failed.json"
        failed.write_text(form.read_text(encoding="utf-8").replace('"PASS"', '"FAIL"'), encoding="utf-8")
        self.run_cli("audit", "fill-digests", failed)
        code, result = self.run_cli("audit", "self", 29, 83, self.HEAD, plan, failed)
        self.assertEqual("FAIL", result["status"])
        later = Path(result["path"]).stat().st_mtime_ns + 10**9
        os.utime(result["path"], ns=(later, later))
        row = self.go()[2]["self-audit"]
        self.assertEqual("BLOCKED", row["status"])
        self.assertIn("it is not PASS", row["reason"])
        (self.root / "spec.md").write_text(self.files["spec.md"] + "\nChanged.\n", encoding="utf-8")
        self.form("--check", "e2e_verification=python check.py", output="second.json")
        row = self.go("--plan-input", self.root / "second.json")[2]["self-audit"]
        self.assertEqual("NEEDED", row["status"])
        self.assertIn("another Plan", row["reason"])
        # Also the time of a result that belongs to another Plan protects against an old form.
        _first, second = sorted((self.root / ".p_ases/runs/29").glob("*/self-audit.json"), key=lambda path: path.stat().st_mtime_ns)
        value = json.loads(second.read_text(encoding="utf-8"))
        for item in value["items"]:
            item.update(status="PASS", evidence_refs=["spec.md"])
        second.write_text(json.dumps(value), encoding="utf-8")
        os.utime(second, ns=(1, 1))
        self.assertEqual("NEEDED", self.go()[2]["self-audit"]["status"])

    def test_a_changed_evidence_file_of_an_audit_does_not_count(self):
        self.go(*self.prepare())
        extra = self.root / "extra.txt"
        extra.write_text("one", encoding="utf-8")
        form = self.fill_audit()
        value = json.loads(form.read_text(encoding="utf-8"))
        value["items"][0]["evidence_refs"] = ["extra.txt"]
        form.write_text(json.dumps(value), encoding="utf-8")
        self.assertEqual("DONE", self.go()[2]["self-audit"]["status"])
        form.unlink()
        self.assertEqual("REUSED", self.go()[2]["self-audit"]["status"])
        extra.write_text("two", encoding="utf-8")
        row = self.go()[2]["self-audit"]
        self.assertEqual("NEEDED", row["status"])
        self.assertIn("changed", row["reason"])
        extra.write_text("one", encoding="utf-8")
        arguments = self.review()
        value = json.loads(arguments[1].read_text(encoding="utf-8"))
        value["review_units"][0]["evidence_refs"] = [f"extra.txt#sha256={hashlib.sha256(b'one').hexdigest()}"]
        arguments[1].write_text(json.dumps(value), encoding="utf-8")
        self.go(*arguments[:3], hashlib.sha256(arguments[1].read_bytes()).hexdigest())
        self.assertEqual("REUSED", self.go()[2]["independent-review"]["status"])
        extra.write_text("two", encoding="utf-8")
        row = self.go()[2]["independent-review"]
        self.assertEqual("NEEDED", row["status"])
        self.assertIn("changed", row["reason"])

    def test_the_artifact_type_is_a_decision_of_the_work(self):
        code, status, steps = self.go(*self.prepare(), default=("--environment", "here"))
        self.assertEqual(("NEEDED", 1), (steps["acceptance"]["status"], len(self.github.comments)))
        code, status, steps = self.go(default=("--artifact-type", "feature_gui"))
        self.assertEqual("NEEDED", steps["acceptance"]["status"])
        self.assertIn("gui_verification", steps["acceptance"]["reason"])

    def test_a_termination_request_ends_the_run_and_restores_the_handler(self):
        option = self.prepare()
        numbers = [getattr(signal, name) for name in ("SIGTERM", "SIGHUP") if hasattr(signal, name)]  # Windows has no SIGHUP.
        for number in numbers:
            def harmless(*_args):
                """Without the handler of the run, the signal must not end this test process."""

            self.addCleanup(signal.signal, number, signal.signal(number, harmless))
            with patch.object(delivery_run, "run_process", side_effect=lambda *_args, **_options: signal.raise_signal(number)):
                with self.subTest(number), self.assertRaises(SystemExit):
                    self.go(*option)
                self.assertIs(harmless, signal.getsignal(number))
            # `nohup` ignores the signal, and the run must not change that.
            signal.signal(number, signal.SIG_IGN)
            with self.subTest(number, ignored=True), delivery_run._stoppable():
                signal.raise_signal(number)
            self.assertIs(signal.SIG_IGN, signal.getsignal(number))

    def test_a_command_without_a_result_is_named_with_its_output(self):
        option = self.prepare()
        stopped = delivery_run.run_process((sys.executable, "-c", "print('part')"), cwd=self.root, timeout_seconds=60)
        stopped = replace(stopped, status="timed_out", exit_status=None, reason="process exceeded its time limit")
        with patch.object(delivery_run, "run_process", return_value=stopped) as process:
            reason = self.go(*option)[2]["evidence"]["reason"]
        self.assertEqual((600, 4 * 1024 * 1024), (process.call_args.kwargs["timeout_seconds"], process.call_args.kwargs["max_output_bytes"]))
        self.assertIn("record it with `verification collect`", reason)
        self.assertIn("gave no result: process exceeded its time limit", reason)
        self.assertEqual("part", (self.root / reason.partition("its output is in ")[2].partition(";")[0]).read_text(encoding="utf-8").strip())
        self.assertEqual({}, self.files_below(".p_ases/evidence"))
        with patch.object(delivery_run, "run_process", return_value=replace(stopped, output_truncated=True)):
            reason = self.go()[2]["evidence"]["reason"]
        self.assertIn("the output was cut", (self.root / reason.partition("its output is in ")[2].partition(";")[0]).read_text())

    def test_a_command_for_test_results_names_its_file(self):
        self.assertEqual(Path("r/a.json"), delivery_run.results_file(("x", "--output=a.json"), Path("r")))
        for command in (("x",), ("x", "--output"), ("x", "--output=")):
            with self.assertRaisesRegex(ValueError, "--output PATH"):
                delivery_run.results_file(command, Path("r"))


if __name__ == "__main__":
    unittest.main()
