from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

import test_adc_intake
from p_ases import commit_guard
from p_ases.adc_preflight import approved_path_scope
from p_ases.approval_order import _record_digest
from p_ases.commit_guard import CommitGuardError
from p_ases.git import GitError, verify_remote_repository


class GitRemoteIdentityTests(unittest.TestCase):
    def test_all_fetch_and_push_urls_must_resolve_to_the_pinned_repository(self):
        def run_git(_root: Path, *args: str) -> str:
            if args == ("remote", "get-url", "--all", "origin"):
                return "git@github.com:puchinya/ai-agent-workflow.git\nhttps://github.com/puchinya/ai-agent-workflow.git"
            if args == ("remote", "get-url", "--push", "--all", "origin"):
                return "https://github.com/puchinya/ai-agent-workflow.git"
            raise AssertionError(args)

        with patch("p_ases.git.run_git", side_effect=run_git):
            verify_remote_repository(Path("/tmp/repo"), "puchinya/ai-agent-workflow")

    def test_foreign_push_url_is_rejected_without_disclosing_remote_url(self):
        def run_git(_root: Path, *args: str) -> str:
            if args == ("remote", "get-url", "--all", "origin"):
                return "https://github.com/puchinya/ai-agent-workflow.git"
            if args == ("remote", "get-url", "--push", "--all", "origin"):
                return "https://user:secret@github.com/attacker/other.git"
            raise AssertionError(args)

        with patch("p_ases.git.run_git", side_effect=run_git):
            with self.assertRaisesRegex(GitError, "pinned GitHub repository") as caught:
                verify_remote_repository(Path("/tmp/repo"), "puchinya/ai-agent-workflow")
        self.assertNotIn("secret", str(caught.exception))

    def test_missing_remote_url_fails_closed(self):
        with patch("p_ases.git.run_git", return_value=""):
            with self.assertRaisesRegex(GitError, "no configured"):
                verify_remote_repository(Path("/tmp/repo"), "puchinya/ai-agent-workflow")


class ScopeGuardTests(unittest.TestCase):
    """REQ-GRD-002 with real Git repositories, real hooks, and a local remote."""

    BRANCH = "feature/scoped"
    MODULE = "runtime/p_ases/feature.py"

    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temporary.cleanup)
        cls.folder = Path(temporary.name).resolve()
        cls.root, cls.remote = cls.folder / "work", cls.folder / "remote.git"
        cls.root.mkdir()
        fixture = test_adc_intake.ScopeRecordCurrentHeadTests()
        cls.github, cls.verified, cls.binding, _digest, cls.initial = fixture._new_context(cls.root)
        with (cls.root / ".git/info/exclude").open("a", encoding="utf-8") as stream:
            stream.write(".p_ases/\n")
        with (cls.root / ".git/config").open("a", encoding="utf-8") as stream:
            stream.write("[user]\n\tname = Test\n\temail = test@example.invalid\n[gc]\n\tauto = 0\n"
                         f'[remote "origin"]\n\turl = {cls.remote.as_posix()}\n')
        for arguments in (["init", "-q", "--bare", str(cls.remote)], ["checkout", "-q", "-b", cls.BRANCH]):
            subprocess.run(["git", *arguments], cwd=cls.root, check=True, capture_output=True)
        shutil.copytree(cls.root, cls.folder / "work-template")
        shutil.copytree(cls.remote, cls.folder / "remote-template")

    def setUp(self):
        # The binding names the absolute worktree, so every test restores the same path.
        for path, template in ((self.root, "work-template"), (self.remote, "remote-template")):
            for item in path.rglob("*"):  # Git objects are read-only, and Windows keeps such files.
                if item.is_file() and not item.is_symlink():
                    item.chmod(0o600)
            shutil.rmtree(path)
            shutil.copytree(self.folder / template, path)

    def git(self, *arguments: str, cwd: Path | None = None, ok: bool = True, env=None):
        result = subprocess.run(["git", *arguments], cwd=cwd or self.root, capture_output=True, text=True,
                                encoding="utf-8", env={**os.environ, **(env or {})}, check=False)
        if ok:
            self.assertEqual(0, result.returncode, result.stderr)
        return result

    def head(self) -> str:
        return self.git("rev-parse", "HEAD").stdout.strip()

    def snapshot(self) -> Path:
        return commit_guard.refresh_snapshot(self.github, self.root, self.verified, self.binding)

    def ready(self) -> None:
        self.snapshot()
        self.assertEqual("INSTALLED", commit_guard.install_guard(self.root)["status"])

    def write(self, path: str, text: str = "value = 1\n") -> None:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        self.git("add", "-A", "--", path)

    def commit(self, *options: str, ok: bool):
        before = self.head()
        result = self.git("commit", "-m", "change", *options, ok=False)
        self.assertEqual(ok, result.returncode == 0, result.stderr)
        self.assertEqual(ok, self.head() != before)
        return result.stderr

    def push(self, *refs: str, ok: bool, options: tuple[str, ...] = ()):
        def state():
            return self.git("for-each-ref", "--format=%(refname) %(objectname)", cwd=self.remote).stdout

        before = state()
        result = self.git("push", *options, "origin", *(refs or (self.BRANCH,)), ok=False)
        self.assertEqual(ok, result.returncode == 0, result.stderr)
        if not ok:
            self.assertEqual(before, state())
        return result.stderr

    def test_commits_and_pushes_inside_the_scope_pass(self):
        self.ready()
        self.write(self.MODULE, "VALUE = 2\n")
        self.commit(ok=True)
        self.push(ok=True)

    def test_every_change_outside_the_scope_stops_the_commit(self):
        self.write("tests/unapproved.py")
        self.git("commit", "-m", "base", "--no-verify")
        cases = {
            "added": lambda: self.write("tests/extra.py"),
            "read-only": lambda: self.write("docs/specs/product.md", "changed\n"),
            "protected adapter": lambda: self.write("runtime/p_ases/github.py"),
            "deleted": lambda: self.git("rm", "tests/unapproved.py"),
            "rename into the scope": lambda: (
                self.git("rm", "--cached", self.MODULE),
                self.git("mv", "-f", "tests/unapproved.py", self.MODULE)),
            "rename out of the scope": lambda: self.git("mv", self.MODULE, "runtime/p_ases/moved.py"),
            "mixed": lambda: (self.write(self.MODULE, "VALUE = 3\n"), self.write("other.txt")),
            "space before the name": lambda: (self.git("rm", "--cached", self.MODULE), self.write(" " + self.MODULE)),
            "submodule that the configuration ignores": lambda: (
                self.git("config", "diff.ignoreSubmodules", "all"),
                self.git("update-index", "--add", "--cacheinfo", f"160000,{self.head()},runtime/p_ases/nested")),
            "name with other characters": lambda: self.write("runtime/p_ases/\u8a66\u9a13.py"),
        }
        if os.name != "nt":  # Windows has no such name.
            cases["space after the name"] = lambda: self.write(self.MODULE + " ")
        self.ready()
        for name, change in cases.items():
            with self.subTest(name):
                change()
                error = self.commit(ok=False)
                self.assertIn("P-ASES stopped this commit: paths outside the approved edit scope of Issue #1", error)
                self.assertIn("issue scope-record prepare 1", error)
                if name == "rename out of the scope":
                    self.assertIn("  - runtime/p_ases/moved.py\n", error)
                self.git("reset", "--hard")
                self.git("clean", "-fd")
        self.write(self.MODULE, "VALUE = 4\n")
        self.git("commit", "-m", "approved")
        (self.root / "docs/design/system.md").write_text("changed\n", encoding="utf-8")
        self.commit("-a", ok=False)

    def test_a_skipped_commit_check_is_found_by_the_push(self):
        self.ready()
        self.write("tests/extra.py")
        self.commit("--no-verify", ok=True)
        self.write(self.MODULE, "VALUE = 2\n")
        self.commit(ok=True)
        for refs in ((), (f"{self.BRANCH}:other",), (f"HEAD:refs/heads/{self.BRANCH}",), ("HEAD:refs/heads/x",),
                     (f"{self.head()}:refs/heads/{self.BRANCH}",), ("--all",)):
            with self.subTest(refs=refs):
                self.assertIn("  - tests/extra.py", self.push(*refs, ok=False))
        # The corrected content is accepted, although the first commit stays in the history.
        self.git("rm", "tests/extra.py")
        self.commit("--no-verify", ok=True)
        self.push(ok=True)
        self.push(f":{self.BRANCH}", ok=True)
        self.git("tag", "v1")
        self.push("v1", ok=True)

    def test_a_push_without_the_start_commit_stops(self):
        self.ready()
        self.git("checkout", "--orphan", "fresh")
        self.git("commit", "--no-verify", "-m", "fresh")
        self.assertIn("does not descend", self.push(f"fresh:{self.BRANCH}", ok=False))

    def test_an_unbound_branch_is_never_stopped(self):
        self.ready()
        self.git("checkout", "-b", "personal")
        self.write("anything.txt")
        self.commit(ok=True)
        self.push("personal", ok=True)
        self.git("checkout", "--detach")
        self.write("detached.txt")
        self.commit(ok=True)
        shutil.rmtree(self.root / ".p_ases")
        self.git("checkout", self.BRANCH)
        self.write("other.txt")
        self.commit(ok=True)
        self.push(ok=True)

    def test_a_missing_damaged_or_old_snapshot_stops_with_the_refresh_command(self):
        self.ready()
        path = self.root / ".p_ases/state/1/scope-guard.json"
        original = path.read_text(encoding="utf-8")

        def changed(sign: bool = True, **values):
            record = {**json.loads(original), **values}
            if sign:
                record["record_sha256"] = _record_digest(record)
            path.write_text(json.dumps(record), encoding="utf-8")

        identity = self.root / ".p_ases/state/1/execution-binding.json"
        binding = identity.read_bytes()
        cases = {
            "missing": path.unlink,
            "damaged": lambda: path.write_text("{", encoding="utf-8"),
            "not signed": lambda: changed(False, record_edit_paths=["tests/extra.py"]),
            "other Issue": lambda: changed(issue_number=2),
            "other ADC text": lambda: changed(adc_text="text"),
            "other ADC identity": lambda: changed(adc_sha256="0" * 64),
            "newer binding": lambda: identity.write_bytes(binding + b"\n"),
            "new identity file": lambda: (identity.parent / "execution-epoch.json").write_text(
                json.dumps({"branch_ref": self.BRANCH}), encoding="utf-8"),
        }
        self.write(self.MODULE, "VALUE = 2\n")
        for name, action in cases.items():
            with self.subTest(name):
                action()
                for error in (self.commit(ok=False), self.push(ok=False)):
                    self.assertIn(f"python -m p_ases work bind 1 --base-ref main --base-sha {self.initial} "
                                  f"--branch-ref {self.BRANCH} --root .", error)
                path.write_text(original, encoding="utf-8")
                identity.write_bytes(binding)
                (identity.parent / "execution-epoch.json").unlink(missing_ok=True)
        with self.subTest("damaged binding"):
            identity.write_text("{", encoding="utf-8")
            self.assertIn("identity is damaged", self.commit(ok=False))
            identity.write_bytes(binding)
        self.commit(ok=True)

    def test_a_new_scope_needs_a_new_snapshot(self):
        self.ready()
        path = "runtime/p_ases/helper.py"
        self.write(path)
        self.commit(ok=False)
        entries = [{"requirement": "REQ-01", "artifact_role": "runtime-module", "path": path,
                    "classification": "edit", "reason": "Add the mapped helper."}]
        from p_ases.implementation_scope import EMPTY_CHAIN_SHA256, ScopeRecordHistory
        pending = ScopeRecordHistory(EMPTY_CHAIN_SHA256, (), (), (), (), (7,), (), (7, {"entries": entries}))
        commit_guard.refresh_snapshot(self.github, self.root, self.verified, self.binding, pending)
        self.commit(ok=True)
        self.write("runtime/p_ases/second.py")
        self.commit(ok=False)
        # Git shows a rename as the new path only, so both checks must also see the old path.
        self.git("reset", "--hard", "HEAD~1")
        self.git("mv", "docs/design/system.md", path)
        self.assertIn("  - docs/design/system.md", self.commit(ok=False))
        self.commit("--no-verify", ok=True)
        self.assertIn("  - docs/design/system.md", self.push(ok=False))

    def test_the_check_and_the_audit_give_the_same_result(self):
        self.ready()
        self.assertEqual([], self._audit())
        for path in (self.MODULE, "tests/extra.py", "docs/specs/product.md", "runtime/p_ases/github.py",
                     "docs/status/new.md", "README.md"):
            self.write(path, f"content of {path}\n")
            self.git("commit", "--no-verify", "-m", path)
            expected = self._audit()
            lines = [f"refs/heads/{self.BRANCH} {self.head()} refs/heads/{self.BRANCH} {'0' * 40}\n"]
            try:
                self.assertEqual(1, commit_guard.check_push(self.root, lines))
                found = []
            except CommitGuardError as exc:
                found = [line[4:] for line in str(exc).splitlines() if line.startswith("  - ")]
            self.assertEqual(expected, found)
        self.assertEqual(5, len(expected))

    def _audit(self) -> list[str]:
        report = approved_path_scope(self.root, self.verified, self.binding, self.github)
        self.assertEqual("BLOCKED" if report["outside_paths"] else "PASS", report["status"], report["blockers"])
        return report["outside_paths"]

    def test_only_a_passing_audit_reports_its_scope(self):
        seen = []
        approved_path_scope(self.root, self.verified, self.binding, self.github, observer=seen.append)
        self.assertEqual(1, len(seen))
        commit_guard.write_snapshot(self.root, self.verified, self.binding, seen[0])
        self.assertEqual(self.verified.contract.sha256, commit_guard.read_snapshot(self.root, 1)[0]["adc_sha256"])
        self.write("tests/extra.py")
        self.git("commit", "-m", "outside")
        approved_path_scope(self.root, self.verified, self.binding, self.github, observer=seen.append)
        self.assertEqual(1, len(seen))

    def test_installation_keeps_foreign_hooks_and_removal_keeps_everything_else(self):
        hooks = self.root / ".git/hooks"
        hooks.mkdir(exist_ok=True)
        foreign = hooks / "pre-push"
        foreign.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        before = {path.name: path.read_bytes() for path in hooks.iterdir()}
        with self.assertRaisesRegex(CommitGuardError, "existing hooks: pre-push"):
            commit_guard.install_guard(self.root)
        self.assertEqual("INCOMPLETE", commit_guard.uninstall_guard(self.root)["status"])
        self.assertEqual(before, {path.name: path.read_bytes() for path in hooks.iterdir()})
        foreign.unlink()
        self.git("config", "core.hooksPath", "own-hooks")
        self.assertEqual("UNSUPPORTED_HOOKS_PATH", commit_guard.guard_status(self.root)["status"])
        with self.assertRaisesRegex(CommitGuardError, "core.hooksPath"):
            commit_guard.install_guard(self.root)
        self.assertFalse((self.root / "own-hooks").exists())
        self.assertFalse((hooks / "pre-commit").exists())
        self.git("config", "--unset", "core.hooksPath")
        self.assertEqual("NOT_INSTALLED", commit_guard.guard_status(self.root)["status"])
        self.assertEqual("INSTALLED", commit_guard.install_guard(self.root)["status"])
        self.assertEqual("INSTALLED", commit_guard.install_guard(self.root)["status"])
        with (hooks / "pre-commit").open("a", encoding="utf-8") as stream:
            stream.write("# edited\n")
        self.assertEqual({"pre-commit": "CHANGED", "pre-push": "INSTALLED"},
                         commit_guard.guard_status(self.root)["hooks"])
        (hooks / "commit-msg").write_text("#!/bin/sh\n", encoding="utf-8")
        self.assertEqual("NOT_INSTALLED", commit_guard.uninstall_guard(self.root)["status"])
        self.assertTrue((hooks / "commit-msg").is_file())
        self.assertFalse((hooks / "pre-commit").exists())

    def test_a_missing_runtime_stops_only_a_bound_branch(self):
        self.ready()
        runtime = self.folder / "old 'runtime'"
        for name in commit_guard.HOOKS:
            (self.root / ".git/hooks" / name).write_text(
                commit_guard._hook_text(name, sys.executable, str(runtime)), encoding="utf-8")
        self.assertEqual("RUNTIME_MISSING", commit_guard.guard_status(self.root)["hooks"]["pre-commit"])
        self.write(self.MODULE, "VALUE = 2\n")
        self.assertIn("the runtime of the scope guard does not exist", self.commit(ok=False))
        self.push(ok=False)
        self.git("checkout", "-b", "personal")
        self.commit(ok=True)
        self.push("personal", ok=True)

    def test_an_unknown_hook_input_stops(self):
        error = io.StringIO()
        with patch("sys.stderr", error), patch("pathlib.Path.cwd", return_value=self.root):
            self.assertEqual(1, commit_guard.hook_main(["post-commit"]))
            self.assertEqual(1, commit_guard.hook_main(["pre-push"], io.StringIO("one two\n")))
            self.assertEqual(0, commit_guard.hook_main(["pre-push"], io.StringIO("\n")))
        self.assertIn("P-ASES stopped this push", error.getvalue())


if __name__ == "__main__":
    unittest.main()
