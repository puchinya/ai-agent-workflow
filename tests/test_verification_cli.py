from __future__ import annotations

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases import cli, test_evidence
from p_ases.adc import ADCPointer
from p_ases.evidence_store import EvidenceRecord, VerificationSubject, evidence_path, write_evidence
from p_ases.execution import ExecutionBinding, write_binding
from p_ases.checkpoint import PRBinding, write_pr_binding
from p_ases.verification import VerificationResult, write_verification_result
from p_ases.work import execution_binding_path, _pr_binding_version_path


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
        self.assertGreater(len(items), 200)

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


if __name__ == "__main__":
    unittest.main()
