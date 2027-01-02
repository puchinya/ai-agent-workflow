from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path, PureWindowsPath
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.adc import ADCError  # noqa: E402
from p_ases.cli import _parser, main  # noqa: E402
from p_ases.execution import ExecutionBinding, write_binding  # noqa: E402
from p_ases.github import GitHubError  # noqa: E402
from p_ases.work import execution_binding_path  # noqa: E402


class ProjectContextCLITests(unittest.TestCase):
    def profile(self):
        return {
            "schema_version": 2, "initialized": True, "project_name": "p-ases-test",
            "components": [],
            "branch": {"prefix": "pases", "max_slug_length": 48,
                       "cleanup_on_switch": [], "required_checks": [{"name": "ci", "trusted_app_id": 15368}]},
            "workspace": {"isolation": "auto"},
            "milestones": {"mode": "required", "version_source": {
                "type": "python-attr", "path": "runtime/p_ases/__init__.py", "field": "__version__"}},
            "hooks": {"branch_switch": [], "verify_quick": [], "verify_final": []},
        }

    def verified_adc(self, digest="a" * 64, comment_id=99):
        return SimpleNamespace(
            contract=SimpleNamespace(repository="owner/repo"),
            pointer=SimpleNamespace(state="approved", comment_id=comment_id, sha256=digest),
        )

    def run_json(self, argv):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = main(argv)
        return result, json.loads(output.getvalue())

    def test_help_lists_exactly_twelve_namespaces_and_legacy_flat_cli_is_not_parsed(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            with self.assertRaises(SystemExit) as raised:
                _parser().parse_args(["--help"])
        self.assertEqual(raised.exception.code, 0)
        help_text = stdout.getvalue()
        for namespace in ("project", "context", "adc", "issue", "docs", "work", "pr",
                          "verification", "acceptance", "audit", "user-review", "delivery"):
            self.assertIn(namespace, help_text)
        self.assertNotIn("agent-context", help_text)
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
            _parser().parse_args(["agent-context", "32"])
        self.assertEqual(raised.exception.code, 2)

    def test_project_status_reads_valid_profile_without_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / ".agent/project.json"
            config.parent.mkdir()
            config.write_text(json.dumps(self.profile()), encoding="utf-8")
            before = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            status, result = self.run_json(["project", "status", "--root", str(root)])
            after = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
            self.assertEqual(status, 0)
            self.assertEqual(result["status"], "READY")
            self.assertEqual(result["project_name"], "p-ases-test")
            self.assertEqual(before, after)

    def test_project_status_accepts_only_the_activation_issue_locator(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            profile = self.profile() | {"activation": {"issue_number": 123}}
            config = root / ".agent/project.json"
            config.parent.mkdir()
            config.write_text(json.dumps(profile), encoding="utf-8")
            status, result = self.run_json(["project", "status", "--root", str(root)])
            self.assertEqual(status, 0)
            self.assertEqual(result["status"], "READY")
            profile["activation"]["adc_sha256"] = "a" * 64
            config.write_text(json.dumps(profile), encoding="utf-8")
            status, result = self.run_json(["project", "status", "--root", str(root)])
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "UNAVAILABLE")

    def test_gate_policy_rejects_malformed_profile_before_github_issue_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / ".agent/project.json"
            config.parent.mkdir()
            invalid = self.profile() | {"activation": {"issue_number": 123, "unexpected": True}}
            config.write_text(json.dumps(invalid), encoding="utf-8")
            github = Mock()
            with patch("p_ases.cli.GitHub", return_value=github):
                status, result = self.run_json(["delivery", "gate-policy", "456", "--root", str(root),
                                                "--repo", "owner/repo"])
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "UNDETERMINED")
            github.issue.assert_not_called()

    def test_project_status_reports_missing_and_invalid_profile_without_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            status, result = self.run_json(["project", "status", "--root", str(root)])
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "UNAVAILABLE")
            self.assertEqual(list(root.iterdir()), [])
            config = root / ".agent/project.json"
            config.parent.mkdir()
            config.write_text("{invalid", encoding="utf-8")
            original = config.read_bytes()
            status, result = self.run_json(["project", "status", "--root", str(root)])
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "UNAVAILABLE")
            self.assertEqual(config.read_bytes(), original)

    def test_context_show_reports_unbound_and_does_not_create_work_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            github = SimpleNamespace(issue=lambda number: {"number": number, "state": "open"})
            with patch("p_ases.cli.GitHub", return_value=github), \
                 patch("p_ases.cli.verify_adc", return_value=self.verified_adc()):
                status, result = self.run_json(["context", "show", "32", "--root", str(root),
                                                "--repo", "owner/repo"])
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "NOT_BOUND")
            self.assertEqual(result["binding_status"], "NOT_BOUND")
            self.assertFalse((root / ".p_ases").exists())

    def test_context_show_returns_existing_frozen_binding_without_resolving_a_new_base(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            digest = "a" * 64
            binding = ExecutionBinding("owner/repo", 32, 99, digest, "main", "b" * 40,
                                       "pases/issue-32", str(root), "b" * 40)
            write_binding(execution_binding_path(root, 32), binding)
            github = SimpleNamespace(issue=lambda number: {"number": number, "state": "open"})
            with patch("p_ases.cli.GitHub", return_value=github), \
                 patch("p_ases.cli.verify_adc", return_value=self.verified_adc(digest)), \
                 patch("p_ases.cli.remote_branch_sha", side_effect=AssertionError("must not re-resolve base")):
                status, result = self.run_json(["context", "show", "32", "--root", str(root),
                                                "--repo", "owner/repo"])
            self.assertEqual(status, 0)
            self.assertEqual(result["status"], "BOUND")
            self.assertEqual(result["frozen_context"]["base_sha"], "b" * 40)
            self.assertEqual(result["frozen_context"]["base_ref"], "main")

    def test_context_show_marks_stale_adc_binding_closed_issue_and_missing_issue(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            binding = ExecutionBinding("owner/repo", 32, 99, "c" * 64, "main", "b" * 40,
                                       "pases/issue-32", str(root), "b" * 40)
            write_binding(execution_binding_path(root, 32), binding)
            github = SimpleNamespace(issue=lambda number: {"number": number, "state": "open"})
            with patch("p_ases.cli.GitHub", return_value=github), \
                 patch("p_ases.cli.verify_adc", return_value=self.verified_adc("a" * 64)):
                status, result = self.run_json(["context", "show", "32", "--root", str(root),
                                                "--repo", "owner/repo"])
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "STALE_BINDING")

            closed = SimpleNamespace(issue=lambda number: {"number": number, "state": "closed"})
            with patch("p_ases.cli.GitHub", return_value=closed), \
                 patch("p_ases.cli.verify_adc", side_effect=AssertionError("closed Issue needs no ADC read")):
                status, result = self.run_json(["context", "show", "32", "--root", str(root),
                                                "--repo", "owner/repo"])
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "ISSUE_CLOSED")

            missing = SimpleNamespace(issue=lambda number: (_ for _ in ()).throw(GitHubError("not found")))
            with patch("p_ases.cli.GitHub", return_value=missing):
                status, result = self.run_json(["context", "show", "32", "--root", str(root),
                                                "--repo", "owner/repo"])
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "ISSUE_UNAVAILABLE")

    def test_context_show_unverified_adc_is_explicit_and_does_not_claim_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            github = SimpleNamespace(issue=lambda number: {"number": number, "state": "open"})
            with patch("p_ases.cli.GitHub", return_value=github), \
                 patch("p_ases.cli.verify_adc", side_effect=ADCError("pointer mismatch")):
                status, result = self.run_json(["context", "show", "32", "--root", str(root),
                                                "--repo", "owner/repo"])
            self.assertEqual(status, 2)
            self.assertEqual(result["status"], "ADC_UNAVAILABLE")
            self.assertEqual(result["binding_status"], "NOT_EVALUATED")
            self.assertFalse((root / ".p_ases").exists())

    def show(self, root, *, adc=None, epoch=None, identity=None):
        """Run the command and return its exit code, its result, and the exact output."""
        github = SimpleNamespace(issue=lambda number: {"number": number, "state": "open"})
        output = io.StringIO()
        with patch("p_ases.cli.GitHub", return_value=github), \
                patch("p_ases.cli.verify_adc", **(adc or {"return_value": self.verified_adc()})), \
                patch("p_ases.cli.read_current_epoch", **(epoch or {})), \
                patch("p_ases.cli.read_execution_identity", **(identity or {})), \
                contextlib.redirect_stdout(output):
            status = main(["context", "show", "32", "--root", str(root), "--repo", "owner/repo"])
        text = output.getvalue()
        return status, json.loads(text), text

    def bind(self, root, *, digest="a" * 64, work_directory=None):
        write_binding(execution_binding_path(root, 32), ExecutionBinding(
            "owner/repo", 32, 99, digest, "main", "b" * 40, "pases/issue-32",
            str(work_directory or root), "b" * 40))

    def test_no_state_of_the_context_shows_a_workspace_path(self):
        frozen = {"base_ref": "main", "base_sha": "b" * 40, "branch_ref": "pases/issue-32"}
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            elsewhere = home / "elsewhere"
            cases = (
                ("BOUND", 0, {}, frozen | {"initial_head_sha": "b" * 40}),
                ("STALE_BINDING", 2, {"digest": "d" * 64},
                 frozen | {"workspace_matches": True, "initial_head_sha": "b" * 40}),
                ("STALE_BINDING", 2, {"digest": "d" * 64, "work_directory": elsewhere},
                 frozen | {"workspace_matches": False, "initial_head_sha": "b" * 40}),
                ("NOT_BOUND_HERE", 2, {"work_directory": elsewhere}, None),
            )
            for number, (name, expected, options, context) in enumerate(cases):
                with self.subTest(state=name, options=sorted(options)):
                    root = home / str(number)
                    root.mkdir()
                    self.bind(root, **options)
                    before = execution_binding_path(root, 32).read_bytes()
                    status, result, text = self.show(root)
                    self.assertEqual((status, result["status"]), (expected, name))
                    self.assertEqual(result.get("frozen_context"), context)
                    self.assertNotIn(json.dumps(str(home))[1:-1], text)
                    self.assertEqual(execution_binding_path(root, 32).read_bytes(), before)

    def test_an_epoch_shows_no_path_of_its_local_attachment(self):
        from p_ases.cli import current_epoch_paths
        from p_ases.execution import AdoptedExecutionEpoch
        from p_ases.execution_adoption import adoption_path

        epoch = SimpleNamespace(
            adc_comment_id=99, adc_sha256="a" * 64, sha256="e" * 64, epoch_id="epoch-1",
            historical_binding_provenance=None, base_ref="main", base_sha40="b" * 40,
            branch_ref="pases/issue-32")
        adopted = Mock(spec=AdoptedExecutionEpoch)
        for name, value in {"repository": "owner/repo", "issue_number": 32, "sha256": "e" * 64, "adoption_id": "adoption-1",
                            "selected_base_ref": "main", "selected_base_sha40": "b" * 40,
                            "branch_ref": "pases/issue-32", "observed_start_head_sha40": "c" * 40}.items():
            setattr(adopted, name, value)
        cases = (("ACTIVE_EPOCH", lambda root: current_epoch_paths(root, 32)[1],
                  {"epoch": {"return_value": epoch}}, {"base_ref", "base_sha", "branch_ref"}),
                 ("ADOPTED", lambda root: adoption_path(root, 32),
                  {"identity": {"return_value": adopted}},
                  {"base_ref", "base_sha", "branch_ref", "observed_start_head_sha40"}))
        for name, local_file, options, fields in cases:
            with self.subTest(state=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                path = local_file(root)
                path.parent.mkdir(parents=True)
                path.write_text("{}", encoding="utf-8")
                status, result, text = self.show(root, **options)
                self.assertEqual((status, result["status"]), (0, name))
                self.assertEqual(set(result["frozen_context"]), fields)
                self.assertNotIn(json.dumps(str(root))[1:-1], text)

    def test_the_reason_of_a_failure_hides_the_root(self):
        from p_ases.cli import current_epoch_paths

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            failure = OSError(2, "No such file", str(root / "x" / "epoch.json"))
            status, result, text = self.show(root, adc={"side_effect": ADCError(f"cannot read {root}/adc.md")})
            self.assertEqual((status, result["status"]), (2, "ADC_UNAVAILABLE"))
            self.assertEqual(result["reason"], "cannot read <workspace>/adc.md")
            path = current_epoch_paths(root, 32)[0]
            path.parent.mkdir(parents=True)
            path.write_text("{}", encoding="utf-8")
            status, result, text = self.show(root, epoch={"side_effect": failure})
            self.assertEqual((status, result["status"]), (2, "EPOCH_INVALID"))
            self.assertIn("No such file", result["reason"])
            self.assertIn("<workspace>", result["reason"])
            self.assertNotIn(json.dumps(str(root))[1:-1], text)

    def test_an_unexpected_file_error_hides_the_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            failure = PermissionError(13, "Permission denied", str(root / ".p_ases" / "epoch.json"))
            for target in ("current_epoch_paths", "path_has_symlink"):
                output, errors = io.StringIO(), io.StringIO()
                github = SimpleNamespace(issue=lambda number: {"number": number, "state": "open"})
                with self.subTest(target=target), patch("p_ases.cli.GitHub", return_value=github), \
                        patch("p_ases.cli.verify_adc", return_value=self.verified_adc()), \
                        patch(f"p_ases.cli.{target}", side_effect=failure), \
                        contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
                    status = main(["context", "show", "32", "--root", str(root), "--repo", "owner/repo"])
                self.assertEqual((status, output.getvalue()), (2, ""))
                self.assertIn("Permission denied", errors.getvalue())
                self.assertIn("<workspace>", errors.getvalue())
                self.assertNotIn(root.name, errors.getvalue())

    def test_the_hidden_root_includes_the_windows_forms(self):
        from p_ases.cli import _without_workspace_path

        root = PureWindowsPath("C:\\work\\repo")
        for text, expected in (
                ("cannot read C:\\work\\repo\\a.json", "cannot read <workspace>\\a.json"),
                ("[Errno 2] No such file: 'C:\\\\work\\\\repo\\\\a.json'",
                 "[Errno 2] No such file: '<workspace>\\\\a.json'"),
                ("cannot read C:/work/repo/a.json", "cannot read <workspace>/a.json"),
                ("the ADC pointer differs", "the ADC pointer differs")):
            with self.subTest(text=text):
                self.assertEqual(_without_workspace_path(text, root), expected)


if __name__ == "__main__":
    unittest.main()
