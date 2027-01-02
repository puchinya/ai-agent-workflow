from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases import cli
from p_ases.execution import binding_digest
from p_ases.git import head_sha40, run_git
from p_ases.adc import ADCError
from p_ases.checkpoint import PRBinding, write_pr_binding
from p_ases.github import GitHubError
from p_ases.execution import write_binding
from p_ases.work import (WorkError, bind_work, ensure_pull_request, execution_binding_path,
                         _pr_binding_version_path,
                         closing_issue_references, parse_issue_association, read_pr_binding_history)


BODY = "Review implementation and evidence.\n\nCloses #30\n"


class FakeGitHub:
    repo = "owner/repo"

    def __init__(self, root: Path, base_sha: str):
        self.root, self.base_sha = root, base_sha
        self.pull = None
        self.create_count = 0
        self.lose_create_response = False

    def pull_requests_for_refs(self, *, base_ref, head_ref):
        if self.pull is None:
            return []
        return [self.pull]

    def create_pull_request(self, *, title, body, head_ref, base_ref):
        self.create_count += 1
        self.pull = self._pull(body=body, head_ref=head_ref, base_ref=base_ref)
        if self.lose_create_response:
            raise GitHubError("simulated POST response timeout")
        return {"number": self.pull["number"]}

    def pull_request(self, number):
        if self.pull is None or self.pull["number"] != number:
            raise GitHubError("PR not found")
        return self.pull

    def _pull(self, *, body, head_ref, base_ref, number=73, draft=False, state="open", issue_close=30):
        repository = {"full_name": self.repo}
        return {
            "number": number, "state": state, "draft": draft, "body": body,
            "base": {"ref": base_ref, "sha": self.base_sha, "repo": repository},
            "head": {"ref": head_ref, "sha": head_sha40(self.root), "repo": repository},
            "closing_issue": issue_close,
        }


SUMMARY = """
## Approval summary

### What changes

- One result.

### What stays the same

- One limit.

### What to know

- なし
"""


class PREnsureTests(unittest.TestCase):
    def test_issue_association_parser_keeps_auto_close_default_and_explicit_deferred_mode(self):
        self.assertEqual(parse_issue_association("Summary\n\nCloses #41\n", 41), "auto_close")
        self.assertEqual(parse_issue_association("Summary\n\nRefs #63\n", 63), "deferred_close")
        for body, number in (
            ("Closes #41\n\nRefs #41\n", 41),
            ("Closes #41\nCloses #42\n", 41),
            ("Refs #63\nRefs #64\n", 63),
            ("Refs #64\n", 63),
            ("Fixes #41\n", 41),
        ):
            with self.subTest(body=body), self.assertRaises(WorkError):
                parse_issue_association(body, number)

    def test_github_closing_keyword_parser_handles_colons_and_repository_qualified_refs(self):
        for keyword in ("close", "closes", "closed", "fix", "fixes", "fixed",
                        "resolve", "resolves", "resolved"):
            text = f"{keyword.upper()}: #63"
            with self.subTest(text=text):
                self.assertEqual(closing_issue_references(text), (63,))
                self.assertEqual(closing_issue_references(text, "puchinya/ai-agent-workflow"), (63,))
        for text in ("Resolves puchinya/ai-agent-workflow#63",
                     "FIXED: PUCHINYA/AI-AGENT-WORKFLOW#63"):
            with self.subTest(text=text):
                self.assertEqual(closing_issue_references(text), (63,))
                self.assertEqual(closing_issue_references(text, "puchinya/ai-agent-workflow"), (63,))
        self.assertEqual(
            closing_issue_references("Resolves another-owner/another-repo#63", "puchinya/ai-agent-workflow"),
            (),
        )
        self.assertEqual(
            closing_issue_references("Closes puchinya/ai-agent-workflow#63", "PUCHINYA/AI-AGENT-WORKFLOW"),
            (63,),
        )
        with self.assertRaises(WorkError):
            closing_issue_references("Closes puchinya/ai-agent-workflow#63", "not-a-repository")

    def test_pr_ensure_preserves_exact_requested_association_mode(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo, base, binding = self._bound_repo(root)
            github = FakeGitHub(repo, base)
            issue_63_binding = replace(binding, issue_number=63)
            github.pull = github._pull(body="Review implementation.\n\nRefs #63\n",
                                       head_ref="pases/work", base_ref="main", number=64)
            with self.assertRaisesRegex(WorkError, "association mode differs"):
                ensure_pull_request(repo, github, repository="owner/repo", issue_number=63,
                                    binding=issue_63_binding, branch_ref="pases/work", base_ref="main",
                                    title="Issue #63 work", body="Closes #63\n")
            result = ensure_pull_request(repo, github, repository="owner/repo", issue_number=63,
                                         binding=issue_63_binding, branch_ref="pases/work", base_ref="main",
                                         title="Issue #63 work", body="Review implementation.\n\nRefs #63\n")
            self.assertEqual(result.pull_request["body"], "Review implementation.\n\nRefs #63\n")

    def test_unbound_issue_reuses_exact_pr_independently_of_issue_number(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo, base, binding = self._bound_repo(root)
            github = FakeGitHub(repo, base)
            other_binding = replace(binding, issue_number=63)
            created = ensure_pull_request(
                repo, github, repository="owner/repo", issue_number=63,
                binding=other_binding, branch_ref="pases/work", base_ref="main",
                title="Issue work", body="Review implementation.\n\nRefs #63\n",
            )
            self.assertEqual(created.pull_request["number"], 73)
            self.assertEqual(github.create_count, 1)
            repeated = ensure_pull_request(
                repo, github, repository="owner/repo", issue_number=63,
                binding=other_binding, branch_ref="pases/work", base_ref="main",
                title="Issue work", body="Review implementation.\n\nRefs #63\n",
            )
            self.assertTrue(repeated.reused)
            self.assertEqual(github.create_count, 1)

    def _ensure(self, repo, github, title, body, *, phase="execution", mode="solo_owner"):
        """Run the command, and return its exit code and its result."""
        path = repo / ".p_ases" / "pr-body.md"
        path.write_bytes(body.encode("utf-8"))
        issue = {"number": 30, "state": "open", "title": "Work", "labels": [{"name": "kind:single"}, {"name": f"phase:{phase}"}]}
        verified = SimpleNamespace(pointer="pointer")
        profile = {"side_effect": mode} if isinstance(mode, Exception) else {"return_value": SimpleNamespace(
            required_checks=(("test", 1),), final_delivery_review_mode=mode)}
        args = argparse.Namespace(issue=30, branch_ref="pases/work", base_ref="main", title=title, body_file=path)
        with patch("p_ases.cli._approved_issue_adc", return_value=(issue, verified)), \
                patch("p_ases.cli.load_profile", **profile), contextlib.redirect_stdout(io.StringIO()) as output:
            code = cli._pr_ensure(args, "owner/repo", repo, github)
        return code, json.loads(output.getvalue())

    def test_a_different_title_or_body_is_reported_and_never_written(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo, base, _binding = self._bound_repo(Path(temporary))
            repo, github, text = repo.resolve(), FakeGitHub(repo, base), BODY + SUMMARY
            code, first = self._ensure(repo, github, "Work", text)
            self.assertEqual((0, "PR_READY", []), (code, first["status"], first["reasons"]))
            live = {**github.pull, "title": "Work"}
            for wanted in (text, text.replace("\n", "\r\n"), "\n" + text + "\n\n"):
                github.pull = dict(live)
                code, same = self._ensure(repo, github, "Work", wanted)
                self.assertEqual((0, {**first, "reused": True}), (code, same))
            cases = (("Other", text, "the title of", "--title TITLE", "--body-file"),
                     ("Work", text + "- more\n", "the body of", "--body-file FILE", "--title"),
                     ("Other", text + "- more\n", "the title and the body of", "--title TITLE", None))
            for title, body, name, option, absent in cases:
                with self.subTest(name):
                    github.pull = dict(live)
                    code, result = self._ensure(repo, github, title, body)
                    self.assertEqual((2, "PR_TEXT_NEEDS_CHANGE"), (code, result["status"]))
                    self.assertEqual({**first, "reused": True}, {**result, "status": "PR_READY", "reasons": []})
                    reason, = result["reasons"]
                    for part in (name, option, "gh pr edit 73"):
                        self.assertIn(part, reason)
                    if absent:
                        self.assertNotIn(absent, reason)
                    self.assertEqual((live, 1), (github.pull, github.create_count))
            # The binding of a new HEAD is saved, also when the text differs.
            (repo / "next.txt").write_text("next\n", encoding="utf-8")
            run_git(repo, "add", "next.txt")
            run_git(repo, "commit", "--quiet", "-m", "next")
            run_git(repo, "push", "--quiet", "origin", "pases/work")
            github.pull = {**github._pull(body=text, head_ref="pases/work", base_ref="main"), "title": "Work"}
            self.assertEqual(2, self._ensure(repo, github, "Other", text)[0])
            self.assertEqual(head_sha40(repo), read_pr_binding_history(repo, 30)[-1][1].pr_head_sha40)

    def test_after_the_start_of_user_review_no_change_of_the_pull_request_is_proposed(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo, base, _binding = self._bound_repo(Path(temporary))
            repo, github = repo.resolve(), FakeGitHub(repo, base)
            github.pull = {**github._pull(body=BODY, head_ref="pases/work", base_ref="main"), "title": "Work"}
            before = dict(github.pull)
            session = repo / ".p_ases/user-review/30/one/session.json"
            session.parent.mkdir(parents=True)
            for phase, head, started in (("user-review", None, True), ("verification", head_sha40(repo), True),
                                         ("verification", "e" * 40, False), ("execution", head_sha40(repo), False)):
                with self.subTest(phase, head=head):
                    session.write_text(str(head), encoding="utf-8")
                    # The live text has no approval summary. It cannot change any more after the start.
                    code, same = self._ensure(repo, github, "Work", BODY, phase=phase)
                    self.assertEqual((0, []) if started else (2, 1), (
                        code, same["reasons"] if started else len(same["reasons"])))
                    code, result = self._ensure(repo, github, "Other", BODY, phase=phase)
                    self.assertEqual((2, 1 if started else 2), (code, len(result["reasons"])))
                    self.assertEqual(started, "USER_REVIEW_REWORK" in result["reasons"][0])
                    self.assertEqual(not started, "gh pr edit" in "".join(result["reasons"]))
                    self.assertEqual((before, 0), (github.pull, github.create_count))

    def test_a_wrong_or_long_approval_summary_is_reported_for_a_new_and_an_existing_pull_request(self):
        for name, text in (("exactly one approval summary", BODY),
                           ("contains " + "a1" * 20, BODY + SUMMARY.replace("One limit", "HEAD " + "a1" * 20)),
                           ("at most 1,900", BODY + SUMMARY.replace("One limit", "長" * 1_800))):
            with self.subTest(name), tempfile.TemporaryDirectory() as temporary:
                repo, base, _binding = self._bound_repo(Path(temporary))
                repo, github = repo.resolve(), FakeGitHub(repo, base)
                for reused in (False, True):
                    code, result = self._ensure(repo, github, "Work", text)
                    self.assertEqual((2, "PR_TEXT_NEEDS_CHANGE", reused), (code, result["status"], result["reused"]))
                    reason, = result["reasons"]
                    self.assertIn(name, reason)
                    self.assertIn("gh pr edit 73 --body-file FILE", reason)
                    github.pull["title"] = "Work"
                code, result = self._ensure(repo, github, "Work", text, mode="external_reviewer")
                self.assertEqual((0, "PR_READY", []), (code, result["status"], result["reasons"]))
                code, result = self._ensure(repo, github, "Work", text, mode=cli.ProfileError("no profile"))
                self.assertEqual((0, "PR_READY", 1), (code, result["status"], len(result["reasons"])))
                self.assertIn("was not checked, because the project profile cannot be read: no profile", result["reasons"][0])

    def _bound_repo(self, root: Path):
        repo, bare = root / "repo", root / "remote.git"
        repo.mkdir()
        run_git(repo, "init", "--quiet", "--initial-branch=main")
        run_git(repo, "config", "user.email", "test@example.invalid")
        run_git(repo, "config", "user.name", "P-ASES tests")
        (repo / ".gitignore").write_text(".p_ases/\n", encoding="utf-8")
        (repo / "source.txt").write_text("baseline\n", encoding="utf-8")
        run_git(repo, "add", ".gitignore", "source.txt")
        run_git(repo, "commit", "--quiet", "-m", "baseline")
        base = head_sha40(repo)
        run_git(root, "init", "--quiet", "--bare", str(bare))
        run_git(repo, "remote", "add", "origin", str(bare))
        run_git(repo, "push", "--quiet", "--set-upstream", "origin", "main")
        run_git(repo, "switch", "--quiet", "--create", "pases/work")
        (repo / "change.txt").write_text("implementation\n", encoding="utf-8")
        run_git(repo, "add", "change.txt")
        run_git(repo, "commit", "--quiet", "-m", "implementation")
        run_git(repo, "push", "--quiet", "--set-upstream", "origin", "pases/work")
        binding = bind_work(repo, repository="owner/repo", issue_number=30, adc_comment_id=123,
                            adc_sha256="a" * 64, base_ref="main", branch_ref="pases/work",
                            expected_base_sha40=base)
        return repo, base, binding.binding

    def _advance_main(self, repo):
        run_git(repo, "switch", "--quiet", "main")
        path = repo / "upstream.txt"
        path.write_text(path.read_text() + "next\n" if path.exists() else "next\n", encoding="utf-8")
        run_git(repo, "add", "upstream.txt")
        run_git(repo, "commit", "--quiet", "-m", "advance main")
        advanced = head_sha40(repo)
        run_git(repo, "push", "--quiet", "origin", "main")
        run_git(repo, "switch", "--quiet", "pases/work")
        return advanced

    def test_initial_pr_on_advanced_base_preserves_frozen_binding(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo, base, binding = self._bound_repo(Path(temporary))
            advanced = self._advance_main(repo)
            github = FakeGitHub(repo, advanced)
            github.lose_create_response = True
            result = ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                         binding=binding, branch_ref="pases/work", base_ref="main",
                                         title="Issue work", body=BODY)
            self.assertEqual(result.binding.base_sha40, base)
            self.assertEqual(result.binding.current_base_sha40, advanced)
            self.assertEqual(result.binding.payload()["schema"], "PASES_PR_BINDING_V7")
            self.assertEqual(result.binding.initial_base_proof.execution_binding_sha256, binding_digest(binding))
            self.assertEqual(read_pr_binding_history(repo, 30)[0][1], result.binding)
            (repo / "followup.txt").write_text("followup\n", encoding="utf-8")
            run_git(repo, "add", "followup.txt")
            run_git(repo, "commit", "--quiet", "-m", "followup")
            run_git(repo, "push", "--quiet", "origin", "pases/work")
            github.pull["head"]["sha"] = head_sha40(repo)
            successor = replace(binding, adc_comment_id=124, adc_sha256="b" * 64)
            write_binding(execution_binding_path(repo, 30), successor)
            with patch("p_ases.work.verify_adc", return_value=SimpleNamespace(
                    pointer=SimpleNamespace(comment_id=124, sha256="b" * 64, state="approved"))):
                updated = ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                              binding=successor, branch_ref="pases/work", base_ref="main",
                                              title="Issue work", body=BODY)
            self.assertEqual(updated.binding.initial_base_proof, result.binding.initial_base_proof)
            self.assertEqual(len(read_pr_binding_history(repo, 30)), 2)
            self.assertEqual(github.create_count, 1)

    def test_initial_pr_rejects_a_second_base_advance(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo, _base, binding = self._bound_repo(Path(temporary))
            github = FakeGitHub(repo, self._advance_main(repo))
            ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                binding=binding, branch_ref="pases/work", base_ref="main",
                                title="Issue work", body=BODY)
            github.base_sha = self._advance_main(repo)
            with self.assertRaisesRegex(WorkError, "changed again"):
                ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                    binding=binding, branch_ref="pases/work", base_ref="main",
                                    title="Issue work", body=BODY)
            self.assertEqual(github.create_count, 1)

    def test_initial_pr_rejects_divergent_base_before_creation(self):
        with tempfile.TemporaryDirectory() as temporary:
            repo, _base, binding = self._bound_repo(Path(temporary))
            run_git(repo, "switch", "--quiet", "--orphan", "unrelated")
            (repo / "other.txt").write_text("other\n", encoding="utf-8")
            run_git(repo, "add", "other.txt")
            run_git(repo, "commit", "--quiet", "-m", "unrelated")
            unrelated = head_sha40(repo)
            run_git(repo, "push", "--quiet", "--force", "origin", "HEAD:refs/heads/main")
            run_git(repo, "switch", "--quiet", "pases/work")
            github = FakeGitHub(repo, unrelated)
            with self.assertRaisesRegex(WorkError, "does not descend"):
                ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                    binding=binding, branch_ref="pases/work", base_ref="main",
                                    title="Issue work", body=BODY)
            self.assertEqual(github.create_count, 0)

    def test_lost_create_response_recovers_exact_pr_and_retry_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo, base, binding = self._bound_repo(root)
            github = FakeGitHub(repo, base)
            github.lose_create_response = True
            result = ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                         binding=binding, branch_ref="pases/work", base_ref="main",
                                         title="Issue #30 work", body=BODY)
            self.assertTrue(result.reused)
            self.assertEqual(github.create_count, 1)
            self.assertEqual(result.binding.pr_head_sha40, head_sha40(repo))
            retry = ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                        binding=binding, branch_ref="pases/work", base_ref="main",
                                        title="Issue #30 work", body=BODY)
            self.assertTrue(retry.reused)
            self.assertEqual(github.create_count, 1)
            self.assertEqual(retry.binding, result.binding)
            self.assertEqual(retry.checkpoint_sha256, result.checkpoint_sha256)

    def test_new_pr_head_creates_a_new_immutable_binding_version(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo, base, binding = self._bound_repo(root)
            github = FakeGitHub(repo, base)
            first = ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                        binding=binding, branch_ref="pases/work", base_ref="main",
                                        title="Issue #30 work", body=BODY)
            history = read_pr_binding_history(repo, 30)
            self.assertEqual(len(history), 1)
            first_path, first_binding = history[0]
            first_bytes = first_path.read_bytes()

            (repo / "follow-up.txt").write_text("follow-up fix\n", encoding="utf-8")
            run_git(repo, "add", "follow-up.txt")
            run_git(repo, "commit", "--quiet", "-m", "follow-up fix")
            run_git(repo, "push", "--quiet", "origin", "pases/work")
            github.pull = github._pull(body=BODY, head_ref="pases/work", base_ref="main")

            updated = ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                          binding=binding, branch_ref="pases/work", base_ref="main",
                                          title="Issue #30 work", body=BODY)
            history = read_pr_binding_history(repo, 30)
            self.assertEqual([item[1].pr_head_sha40 for item in history],
                             [first_binding.pr_head_sha40, head_sha40(repo)])
            self.assertEqual(first_path.read_bytes(), first_bytes)
            self.assertNotEqual(updated.binding, first.binding)
            self.assertEqual(history[1][0].name, "pr-binding-000002.json")

            retry = ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                        binding=binding, branch_ref="pases/work", base_ref="main",
                                        title="Issue #30 work", body=BODY)
            self.assertEqual(retry.binding, updated.binding)
            self.assertEqual(retry.checkpoint_sha256, updated.checkpoint_sha256)

    def test_draft_closed_mismatched_and_duplicate_candidates_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo, base, binding = self._bound_repo(root)
            github = FakeGitHub(repo, base)
            github.pull = github._pull(body=BODY, head_ref="pases/work", base_ref="main", draft=True)
            with self.assertRaises(WorkError):
                ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                    binding=binding, branch_ref="pases/work", base_ref="main",
                                    title="Issue work", body=BODY)
            github.pull = None
            github.create_count = 0
            with self.assertRaises(WorkError):
                ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                    binding=binding, branch_ref="pases/work", base_ref="main",
                                    title="Issue work", body="Closes #26\n\nCloses #30\n")
            github.pull = github._pull(body=BODY, head_ref="wrong/branch", base_ref="main")
            with self.assertRaises(WorkError):
                ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                    binding=binding, branch_ref="pases/work", base_ref="main",
                                    title="Issue work", body=BODY)
            github.pull = None

            def duplicate(*, base_ref, head_ref):
                return [github._pull(body=BODY, head_ref=head_ref, base_ref=base_ref),
                        dict(github._pull(body=BODY, head_ref=head_ref, base_ref=base_ref), number=74)]
            github.pull_requests_for_refs = duplicate
            with self.assertRaises(WorkError):
                ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                    binding=binding, branch_ref="pases/work", base_ref="main",
                                    title="Issue work", body=BODY)
            self.assertEqual(github.create_count, 0)

    def test_approved_adc_successor_appends_same_pr_generation_and_preserves_v1_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo, base, binding = self._bound_repo(root)
            github = FakeGitHub(repo, base)
            first = ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                        binding=binding, branch_ref="pases/work", base_ref="main",
                                        title="Issue #30 work", body=BODY)
            first_path = read_pr_binding_history(repo, 30)[0][0]
            first_bytes = first_path.read_bytes()

            successor = replace(binding, adc_comment_id=124, adc_sha256="b" * 64)
            write_binding(execution_binding_path(repo, 30), successor)
            (repo / "successor.txt").write_text("same PR, new approved ADC\n", encoding="utf-8")
            run_git(repo, "add", "successor.txt")
            run_git(repo, "commit", "--quiet", "-m", "continue under successor ADC")
            run_git(repo, "push", "--quiet", "origin", "pases/work")
            github.pull = github._pull(body=BODY, head_ref="pases/work", base_ref="main")
            current_adc = SimpleNamespace(pointer=SimpleNamespace(
                comment_id=124, sha256="b" * 64, state="approved",
            ))
            with patch("p_ases.work.verify_adc", return_value=current_adc) as verify:
                updated = ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                              binding=successor, branch_ref="pases/work", base_ref="main",
                                              title="Issue #30 work", body=BODY)
                rows = read_pr_binding_history(repo, 30, github=github)
            self.assertEqual(updated.pull_request["number"], first.pull_request["number"])
            self.assertEqual([row[1].adc_comment_id for row in rows], [123, 124])
            self.assertEqual(first_path.read_bytes(), first_bytes)
            self.assertEqual(rows[1][0].name, "pr-binding-000002.json")
            self.assertGreaterEqual(verify.call_count, 1)
            self.assertTrue(all(call.args[1] == 30 for call in verify.call_args_list))

    def test_pr_binding_history_accepts_multiple_historical_adc_edges_in_current_chain(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo, base, _binding = self._bound_repo(root)
            current_head = head_sha40(repo)
            state = repo / ".p_ases" / "state" / "63"
            state.mkdir(parents=True)
            first = PRBinding(
                "owner/repo", 63, 123, "a" * 64, base, "pases/work", 73, current_head,
            ).validate()
            second = replace(first, adc_comment_id=124, adc_sha256="b" * 64).validate()
            third = replace(second, adc_comment_id=125, adc_sha256="c" * 64).validate()
            for version, binding in enumerate((first, second, third), start=1):
                write_pr_binding(_pr_binding_version_path(repo, 63, version), binding)

            # Historical PRBinding validation is local: no ADC history API is called.
            with patch("p_ases.work.verify_adc", side_effect=AssertionError(
                    "historical ADC lookup is forbidden")):
                rows = read_pr_binding_history(repo, 63)

            self.assertEqual([row[1].adc_comment_id for row in rows], [123, 124, 125])

    def test_pr_binding_adc_backward_or_digest_rewrite_blocks_without_history_reads(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo, base, binding = self._bound_repo(root)
            github = FakeGitHub(repo, base)
            ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                binding=binding, branch_ref="pases/work", base_ref="main",
                                title="Issue #30 work", body=BODY)
            original_path, original = read_pr_binding_history(repo, 30)[0]
            before = original_path.read_bytes()
            for invalid in (
                replace(original, adc_comment_id=122, adc_sha256="b" * 64),
                replace(original, adc_comment_id=123, adc_sha256="b" * 64),
            ):
                with patch("p_ases.work.verify_adc", side_effect=AssertionError(
                        "invalid local ADC ordering must fail before GitHub requests")):
                    with self.assertRaisesRegex(WorkError, "increase monotonically"):
                        from p_ases.work import _verify_pr_binding_successor
                        _verify_pr_binding_successor(github, 30, original, invalid)
            self.assertEqual(original_path.read_bytes(), before)

    def test_pr_binding_successor_rejects_wrong_or_unapproved_current_adc(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repo, base, binding = self._bound_repo(root)
            github = FakeGitHub(repo, base)
            ensure_pull_request(repo, github, repository="owner/repo", issue_number=30,
                                binding=binding, branch_ref="pases/work", base_ref="main",
                                title="Issue #30 work", body=BODY)
            successor = replace(binding, adc_comment_id=124, adc_sha256="b" * 64)
            write_binding(execution_binding_path(repo, 30), successor)
            for pointer in (
                SimpleNamespace(comment_id=124, sha256="b" * 64, state="draft"),
                SimpleNamespace(comment_id=125, sha256="c" * 64, state="approved"),
            ):
                with patch("p_ases.work.verify_adc", return_value=SimpleNamespace(
                        pointer=pointer)):
                    with self.assertRaisesRegex(WorkError, "current approved ADC"):
                        ensure_pull_request(
                            repo, github, repository="owner/repo", issue_number=30,
                            binding=successor, branch_ref="pases/work", base_ref="main",
                            title="Issue #30 work", body=BODY,
                        )
            self.assertEqual(len(read_pr_binding_history(repo, 30)), 1)


if __name__ == "__main__":
    unittest.main()
