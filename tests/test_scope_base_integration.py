from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.adc_preflight import ADCPreflightError, _scope_paths_with_base_integrations
from p_ases.checkpoint import PRBinding, write_pr_binding
try:
    from p_ases.checkpoint import InitialPRBaseProof
except ImportError:
    InitialPRBaseProof = None
from p_ases.execution import ExecutionBinding, binding_digest, write_binding
from p_ases.git import head_sha40, run_git
from p_ases.work import execution_binding_path, _pr_binding_version_path


class BaseIntegrationScopeTests(unittest.TestCase):
    def fixture(self, root: Path):
        run_git(root, "init", "--quiet", "--initial-branch=release/next")
        run_git(root, "config", "user.name", "Test")
        run_git(root, "config", "user.email", "test@example.invalid")
        (root / ".gitignore").write_text(".p_ases/\n")
        (root / "shared.txt").write_text("original\n")
        run_git(root, "add", ".")
        run_git(root, "commit", "--quiet", "-m", "base")
        frozen = head_sha40(root)
        run_git(root, "switch", "--quiet", "-c", "feature/work")
        (root / "feature.txt").write_text("issue work\n")
        run_git(root, "add", ".")
        run_git(root, "commit", "--quiet", "-m", "issue work")
        initial = head_sha40(root)
        run_git(root, "switch", "--quiet", "release/next")
        (root / "upstream.txt").write_text("upstream\n")
        (root / "shared.txt").write_text("upstream change\n")
        run_git(root, "add", ".")
        run_git(root, "commit", "--quiet", "-m", "base advance")
        advanced = head_sha40(root)
        run_git(root, "switch", "--quiet", "feature/work")
        run_git(root, "merge", "--quiet", "--no-ff", "--no-edit", "release/next")
        binding = ExecutionBinding("octo/repo", 1, 100, "a" * 64, "release/next", frozen,
                                   "feature/work", str(root.resolve()), frozen).validate()
        write_binding(execution_binding_path(root, 1), binding)
        if InitialPRBaseProof is not None:
            proof = InitialPRBaseProof(binding_digest(binding), initial, advanced)
            pr = PRBinding("octo/repo", 1, 100, "a" * 64, frozen, "feature/work", 2, initial,
                           current_base_sha40=advanced, initial_base_proof=proof)
            write_pr_binding(_pr_binding_version_path(root, 1, 1), pr)
        else:
            # Exercise the V7 proof shape on V6 until that schema is available.
            proof = SimpleNamespace(current_base_sha40=advanced, initial_head_sha40=initial)
            pr = SimpleNamespace(initial_base_proof=proof, main_integration_sha256=None,
                                 branch_ref="feature/work", repository="octo/repo",
                                 current_base_sha40=advanced, pr_number=2)
            history = patch("p_ases.work.read_pr_binding_history", return_value=[(None, pr)])
            history.start()
            self.addCleanup(history.stop)
        pull = {"number": 2, "state": "open", "draft": False, "body": "Refs #1\n",
                "base": {"ref": "release/next", "sha": advanced, "repo": {"full_name": "octo/repo"}},
                "head": {"ref": "feature/work", "sha": head_sha40(root),
                         "repo": {"full_name": "octo/repo"}}}
        github = SimpleNamespace(pull_request=lambda _number: pull)
        return binding, github, pull, frozen, advanced

    def test_v6_without_proof_keeps_frozen_scope(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binding, github, _pull, frozen, _advanced = self.fixture(root)
            legacy = PRBinding("octo/repo", 1, 100, "a" * 64, frozen, "feature/work", 2, frozen)
            with patch("p_ases.work.read_pr_binding_history", return_value=[(None, legacy)]):
                paths, edges = _scope_paths_with_base_integrations(root, binding, github, frozen, head_sha40(root))
            self.assertEqual(paths, {"feature.txt", "shared.txt", "upstream.txt"})
            self.assertEqual(edges, [])

    def test_bound_base_paths_are_inherited_and_issue_edits_are_audited(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binding, github, pull, frozen, _advanced = self.fixture(root)
            paths, edges = _scope_paths_with_base_integrations(root, binding, github, frozen, head_sha40(root))
            self.assertEqual(paths, {"feature.txt"})
            self.assertEqual(edges[0]["inherited_paths"], ["shared.txt", "upstream.txt"])
            (root / "shared.txt").write_text("issue changes the inherited file\n")
            run_git(root, "add", ".")
            run_git(root, "commit", "--quiet", "-m", "issue edit after integration")
            pull["head"]["sha"] = head_sha40(root)
            paths, _edges = _scope_paths_with_base_integrations(root, binding, github, frozen, head_sha40(root))
            self.assertEqual(paths, {"feature.txt", "shared.txt"})
            (root / "shared.txt").write_text("original\n")
            run_git(root, "add", ".")
            run_git(root, "commit", "--quiet", "-m", "restore frozen version")
            pull["head"]["sha"] = head_sha40(root)
            paths, _edges = _scope_paths_with_base_integrations(root, binding, github, frozen, head_sha40(root))
            self.assertIn("shared.txt", paths)

    def test_unproven_merge_and_changed_base_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binding, github, pull, frozen, _advanced = self.fixture(root)
            pull["base"]["sha"] = "b" * 40
            with self.assertRaisesRegex(ADCPreflightError, "mismatched"):
                _scope_paths_with_base_integrations(root, binding, github, frozen, head_sha40(root))
            pull["base"]["sha"] = _advanced
            run_git(root, "switch", "--quiet", "-c", "unrelated", frozen)
            (root / "unapproved.txt").write_text("unapproved\n")
            run_git(root, "add", ".")
            run_git(root, "commit", "--quiet", "-m", "unapproved")
            run_git(root, "switch", "--quiet", "feature/work")
            run_git(root, "merge", "--quiet", "--no-ff", "--no-edit", "unrelated")
            pull["head"]["sha"] = head_sha40(root)
            with self.assertRaisesRegex(ADCPreflightError, "merge lacks verified"):
                _scope_paths_with_base_integrations(root, binding, github, frozen, head_sha40(root))


if __name__ == "__main__":
    unittest.main()
