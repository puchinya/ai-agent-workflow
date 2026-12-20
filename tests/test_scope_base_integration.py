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
    def fixture(self, root: Path, *, merge: bool = True, resolve: bool = False):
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
        if merge and resolve:
            run_git(root, "merge", "--quiet", "--no-ff", "--no-commit", "release/next")
            (root / "shared.txt").write_text("issue merge resolution\n")
            run_git(root, "add", ".")
            run_git(root, "commit", "--quiet", "-m", "resolve merge")
        elif merge:
            run_git(root, "merge", "--quiet", "--no-ff", "--no-edit", "release/next")
        binding = ExecutionBinding("octo/repo", 1, 100, "a" * 64, "release/next", frozen,
                                   "feature/work", str(root.resolve()), frozen).validate()
        write_binding(execution_binding_path(root, 1), binding)
        pull = {"number": 2, "state": "open", "draft": False, "body": "Refs #1\n",
                "base": {"ref": "release/next", "sha": advanced if merge else frozen,
                         "repo": {"full_name": "octo/repo"}},
                "head": {"ref": "feature/work", "sha": head_sha40(root),
                         "repo": {"full_name": "octo/repo"}}}
        github = SimpleNamespace(pull_request=lambda _number: pull)
        return binding, github, pull, frozen, advanced, initial

    def bind(self, root, frozen, head, **kwargs):
        pr = PRBinding("octo/repo", 1, 100, "a" * 64, frozen, "feature/work", 2, head,
                       **kwargs).validate()
        write_pr_binding(_pr_binding_version_path(root, 1, 1), pr)
        return pr

    def test_frozen_scope_without_pr_and_live_drift_without_proof(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binding, github, pull, frozen, advanced, initial = self.fixture(root, merge=False)
            paths, edges = _scope_paths_with_base_integrations(root, binding, github, frozen, initial)
            self.assertEqual(paths, {"feature.txt"})
            self.assertEqual(edges, [])
            self.bind(root, frozen, initial)
            self.assertEqual(_scope_paths_with_base_integrations(root, binding, github, frozen, initial)[0],
                             {"feature.txt"})
            pull["base"]["sha"] = advanced
            with self.assertRaisesRegex(ADCPreflightError, "mismatched"):
                _scope_paths_with_base_integrations(root, binding, github, frozen, initial)

    def test_unproven_merge_is_rejected_even_without_proof(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binding, github, pull, frozen, advanced, initial = self.fixture(root)
            self.bind(root, frozen, initial)
            pull["base"]["sha"] = frozen
            with self.assertRaisesRegex(ADCPreflightError, "merge lacks verified"):
                _scope_paths_with_base_integrations(root, binding, github, frozen, head_sha40(root))

    def test_v6_canonical_receipt_and_git_history(self):
        from p_ases.current_epoch import ActiveExecutionEpoch
        from p_ases.main_integration import MainIntegrationEvidence, _path_digest, _path_set, _tree_sha40

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binding, github, pull, frozen, advanced, initial = self.fixture(root, resolve=True)
            merged = head_sha40(root)
            origin = {
                "schema": "PASES_ISSUE_EXECUTION_EPOCH_V3", "repository": "octo/repo",
                "issue_number": 1, "issue_id": 7, "adc_comment_id": 100, "adc_sha256": "a" * 64,
                "base_ref": "release/next", "base_sha40": frozen, "branch_ref": "feature/work",
                "epoch_id": "6" * 64, "historical_binding_provenance": "UNVERIFIED", "sha256": "1" * 64,
            }
            epoch = ActiveExecutionEpoch(origin, 100, "a" * 64, 901, "7" * 64).validate()
            prior = self.bind(root, frozen, initial, execution_epoch_sha256=epoch.sha256)
            upstream = _path_set(root, frozen, advanced)
            integrated = _path_set(root, initial, merged)
            proof = MainIntegrationEvidence(
                repository_full_name="octo/repo", repository_id=7, issue_number=1,
                execution_epoch_id=epoch.epoch_id, execution_epoch_sha256=epoch.sha256,
                base_ref="release/next", frozen_base_sha40=frozen, old_effective_base_sha40=frozen,
                new_effective_base_sha40=advanced, pr_number=2, pr_database_id=8, branch_ref="feature/work",
                prior_pr_binding_sha256=prior.sha256, prior_pr_binding_head_sha40=initial,
                merge_pre_head_sha40=initial, merge_head_sha40=merged, merge_tree_sha40=_tree_sha40(root, merged),
                ordered_merge_parents_sha40=(initial, advanced), upstream_paths=upstream,
                upstream_paths_count=len(upstream), upstream_paths_sha256=_path_digest(upstream),
                integrated_result_paths=integrated, integrated_result_paths_count=len(integrated),
                integrated_result_paths_sha256=_path_digest(integrated), adc_comment_id=100,
                adc_sha256="a" * 64, marker_sha256="b" * 64, comment_id=901, operation_id="c" * 64,
            ).validate()
            successor = PRBinding(
                "octo/repo", 1, 100, "a" * 64, frozen, "feature/work", 2, merged,
                current_base_sha40=advanced, execution_epoch_sha256=epoch.sha256,
                main_integration_sha256=proof.sha256, main_integration_comment_id=901,
            ).validate()
            write_pr_binding(_pr_binding_version_path(root, 1, 2), successor)
            row = {
                "id": 901, "body": proof.to_comment(), "created_at": "2026-12-04T00:00:00Z",
                "updated_at": "2026-12-04T00:00:00Z", "user": {"id": 7, "login": "owner", "type": "User"},
                "issue_url": "https://api.github.com/repos/octo/repo/issues/1",
                "html_url": "https://github.com/octo/repo/issues/1#issuecomment-901",
                "url": "https://api.github.com/repos/octo/repo/issues/comments/901",
            }
            github.repo = "octo/repo"
            github.issue = lambda _number: {"comments": 1, "state": "open", "body": "contract"}
            github.issue_comments = lambda _number: [row]
            github.issue_comment = lambda _number, _id: row
            with patch("p_ases.current_epoch.read_current_epoch", return_value=epoch), \
                 patch("p_ases.main_integration.resolve_main_integration", return_value=proof):
                paths, edges = _scope_paths_with_base_integrations(root, epoch, github, frozen, merged)
                self.assertEqual(paths, {"feature.txt", "shared.txt"})
                self.assertEqual(edges[0]["inherited_paths"], ["upstream.txt"])
                for content in ("issue edit\n", "original\n"):
                    (root / "shared.txt").write_text(content)
                    run_git(root, "add", ".")
                    run_git(root, "commit", "--quiet", "-m", "issue edit")
                    pull["head"]["sha"] = head_sha40(root)
                    paths, _ = _scope_paths_with_base_integrations(root, epoch, github, frozen, head_sha40(root))
                    self.assertIn("shared.txt", paths)
                row["body"] = proof.to_comment().replace("c" * 64, "d" * 64)
                with self.assertRaisesRegex(ADCPreflightError, "evidence"):
                    _scope_paths_with_base_integrations(root, epoch, github, frozen, head_sha40(root))

    @unittest.skipIf(InitialPRBaseProof is None, "V7 initial-base schema is unavailable on V6")
    def test_v7_initial_base_is_used_once_and_edits_are_audited(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binding, github, pull, frozen, advanced, _initial = self.fixture(root)
            initial = head_sha40(root)
            proof = InitialPRBaseProof(binding_digest(binding), initial, advanced)
            self.bind(root, frozen, initial, current_base_sha40=advanced, initial_base_proof=proof)
            paths, edges = _scope_paths_with_base_integrations(root, binding, github, frozen, initial)
            self.assertEqual(paths, {"feature.txt"})
            self.assertEqual(edges[0]["inherited_paths"], ["shared.txt", "upstream.txt"])
            for content in ("issue edit\n", "original\n"):
                (root / "shared.txt").write_text(content)
                run_git(root, "add", ".")
                run_git(root, "commit", "--quiet", "-m", "issue edit")
                pull["head"]["sha"] = head_sha40(root)
                paths, _ = _scope_paths_with_base_integrations(root, binding, github, frozen, head_sha40(root))
                self.assertIn("shared.txt", paths)
            parent = head_sha40(root)
            tree = run_git(root, "rev-parse", "HEAD^{tree}").strip()
            duplicate = run_git(root, "commit-tree", tree, "-p", parent, "-p", advanced,
                                "-m", "duplicate base").strip()
            run_git(root, "reset", "--hard", duplicate)
            pull["head"]["sha"] = duplicate
            with self.assertRaisesRegex(ADCPreflightError, "merge lacks verified"):
                _scope_paths_with_base_integrations(root, binding, github, frozen, duplicate)

    @unittest.skipIf(InitialPRBaseProof is None, "V7 initial-base schema is unavailable on V6")
    def test_v7_merge_after_initial_pr_binding(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binding, github, pull, frozen, advanced, initial = self.fixture(root)
            proof = InitialPRBaseProof(binding_digest(binding), initial, advanced)
            self.bind(root, frozen, initial, current_base_sha40=advanced, initial_base_proof=proof)
            paths, edges = _scope_paths_with_base_integrations(root, binding, github, frozen, head_sha40(root))
            self.assertEqual(paths, {"feature.txt"})
            self.assertEqual(edges[0]["inherited_paths"], ["shared.txt", "upstream.txt"])

    @unittest.skipIf(InitialPRBaseProof is None, "V7 initial-base schema is unavailable on V6")
    def test_v7_binding_head_must_remain_ancestor(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binding, github, pull, frozen, advanced, initial = self.fixture(root)
            bound_head = head_sha40(root)
            proof = InitialPRBaseProof(binding_digest(binding), bound_head, advanced)
            self.bind(root, frozen, bound_head, current_base_sha40=advanced, initial_base_proof=proof)
            run_git(root, "reset", "--hard", initial)
            pull["head"]["sha"] = initial
            with self.assertRaisesRegex(ADCPreflightError, "forward HEAD"):
                _scope_paths_with_base_integrations(root, binding, github, frozen, initial)


if __name__ == "__main__":
    unittest.main()
