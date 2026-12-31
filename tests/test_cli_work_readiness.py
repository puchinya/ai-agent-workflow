from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.cli import _parser, main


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


if __name__ == "__main__":
    unittest.main()
