from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases import cli, owner_authorization as owner
from p_ases.github import GitHubError
from p_ases.owner_consent import OwnerDecisionError
from p_ases.ruleset_management import RulesetManagementError


def ruleset_plan(activation_issue=91):
    return {
        "repository": "owner/project",
        "repository_id": 12345,
        "owner_id": 7654,
        "activation_issue_number": activation_issue,
        "plan_sha256": "a" * 64,
        "diff": {"operation": "update"},
    }


class FakeGithub:
    """One Activation Issue with exact comments. Every read returns the same bytes."""

    repo = "owner/project"

    def __init__(self, bodies, *, issue_number=91):
        self.issue_number = issue_number
        self.comment_reads = 0
        self.rows = [{
            "id": comment_id, "body": body, "created_at": "2026-12-01T00:00:00Z",
            "updated_at": "2026-12-01T00:00:00Z",
            "issue_url": f"https://api.github.com/repos/{self.repo}/issues/{issue_number}",
            "html_url": f"https://github.com/{self.repo}/issues/{issue_number}#issuecomment-{comment_id}",
            "url": f"https://api.github.com/repos/{self.repo}/issues/comments/{comment_id}",
            "user": {"id": 7654, "login": "owner", "type": "User"},
        } for comment_id, body in bodies]

    def repository_metadata(self):
        return {"id": 12345, "full_name": self.repo,
                "owner": {"id": 7654, "type": "User"}}

    def issue(self, number):
        return {"number": number, "state": "open", "pull_request": None, "labels": [],
                "repository_url": f"https://api.github.com/repos/{self.repo}"}

    def issue_comments(self, number):
        assert number == self.issue_number
        self.comment_reads += 1
        return [dict(row) for row in self.rows]

    def issue_comment(self, number, comment_id):
        self.comment_reads += 1
        for row in self.rows:
            if row["id"] == comment_id:
                return dict(row)
        raise GitHubError("not found", status_code=404)


def decision_body(schema="V3", *, plan_sha256="a" * 64, issue_number=91, predecessor=None):
    channel = {"V1": "delegated_github_relay", "V2": "owner_local_tty_v1", "V3": "chat_confirmed_gh_v1"}[schema]
    payload = {"evidence_channel": channel, "issue_number": issue_number, "operation": "RULESET_PLAN_APPLY",
               "owner_id": 7654, "pr_head_sha40": None, "pr_number": None, "predecessor_comment_id": predecessor,
               "repository": "owner/project", "schema": f"PASES_OWNER_DECISION_{schema}",
               "subject_sha256": plan_sha256}
    if schema != "V1":
        payload |= {"plan_sha256": "f" * 64, "operation_plan_sha256": plan_sha256}
    if schema == "V3":
        payload["approval_scope_sha256"] = "e" * 64
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return f"<!-- PASES_OWNER_DECISION_{schema}\n{text}\n-->"


def approval_body(plan_sha256="a" * 64):
    return f"PASES-RULESET-APPROVE: {plan_sha256}\nPASES-REPOSITORY: owner/project"


class RulesetAuthorityTests(unittest.TestCase):
    """The two approvals of a Ruleset write are separate comments on one Activation Issue."""

    def github(self, decision=None, approval=None, **options):
        return FakeGithub([(712, decision or decision_body()), (713, approval or approval_body())], **options)

    def read(self, github, decision_id=712, approval_id=713, plan=None):
        with patch.object(cli, "read_ruleset_plan", return_value=plan or ruleset_plan()):
            return cli._ruleset_operation_plan(github, Path("plan.json"), decision_id, approval_id)

    def test_the_two_exact_comments_authorize_the_plan(self):
        plan, comment_id = self.read(self.github())
        self.assertEqual((plan["plan_sha256"], comment_id), ("a" * 64, 712))

    def test_a_missing_comment_id_stays_pending_without_a_comment_read(self):
        for ids in ((None, None), (712, None), (None, 713)):
            with self.subTest(ids=ids):
                github = self.github()
                with self.assertRaisesRegex(OwnerDecisionError, "missing exact owner operation/subject"):
                    self.read(github, *ids)
                self.assertEqual(github.comment_reads, 0)

    def test_an_issue_without_a_decision_for_the_plan_stays_pending(self):
        for name, github, ids in (
                ("decision for another plan", self.github(decision_body(plan_sha256="b" * 64)), (712, 713)),
                ("no decision", FakeGithub([(713, approval_body())]), (713, 713))):
            with self.subTest(case=name), \
                    self.assertRaisesRegex(OwnerDecisionError, "missing exact owner operation/subject"):
                self.read(github, *ids)

    def test_every_other_difference_is_blocked(self):
        edited = self.github()
        edited.rows[0]["updated_at"] = "2026-12-02T00:00:00Z"
        edited_approval = self.github()
        edited_approval.rows[1]["updated_at"] = "2026-12-02T00:00:00Z"
        repeated = self.github()
        repeated.rows.append({**repeated.rows[0], "id": 714, "body": decision_body(predecessor=712)})
        elsewhere = self.github()
        for row in elsewhere.rows:
            row["issue_url"] = "https://api.github.com/repos/owner/project/issues/63"
        other_repository = self.github()
        other_repository.rows[0]["issue_url"] = "https://api.github.com/repos/other/repo/issues/91"
        cases = (
            ("exchanged IDs", self.github(), (713, 712)), ("decision twice", self.github(), (712, 712)),
            ("approval twice", self.github(), (713, 713)), ("unknown decision", self.github(), (999, 713)),
            ("unknown approval", self.github(), (712, 999)),
            ("V1", self.github(decision_body("V1")), (712, 713)),
            ("V2", self.github(decision_body("V2")), (712, 713)),
            ("another plan", self.github(approval=approval_body("b" * 64)), (712, 713)),
            ("another text", self.github(approval=approval_body() + "\nplease"), (712, 713)),
            ("edited decision", edited, (712, 713)), ("edited approval", edited_approval, (712, 713)),
            ("repeated decision", repeated, (712, 713)), ("another Issue", elsewhere, (712, 713)),
            ("another repository", other_repository, (712, 713)),
        )
        for name, github, ids in cases:
            with self.subTest(case=name):
                with self.assertRaises((OwnerDecisionError, RulesetManagementError)) as raised:
                    self.read(github, *ids)
                self.assertNotIn("missing exact owner operation/subject", str(raised.exception))

    def test_a_plan_of_another_owner_is_refused(self):
        changed = ruleset_plan() | {"owner_id": 999}
        with self.assertRaisesRegex(cli.CLIError, "repository and owner"):
            self.read(self.github(), plan=changed)

    def test_noop_uses_exact_plan_and_live_owner_without_decision(self):
        github = self.github()
        plan = ruleset_plan() | {"diff": {"operation": "noop"}}
        actual, decision = self.read(github, None, None, plan=plan)
        self.assertIs(actual, plan)
        self.assertIsNone(decision)
        self.assertEqual(github.comment_reads, 0)


class RulesetOwnerPlanTests(unittest.TestCase):
    def test_generic_activation_issue_has_exact_plan_bound_owner_decision(self):
        with tempfile.TemporaryDirectory() as temporary, \
                patch.object(owner, "worktree_clean", return_value=True), \
                patch.object(owner, "head_sha40", return_value="f" * 40), \
                patch.object(owner, "_check_identity") as identity:
            result = owner.create_authorization_plan(
                FakeGithub([]), Path(temporary), operation="RULESET_PLAN_APPLY",
                subject_sha256="a" * 64, issue_number=91,
                target_issue_number=91, details={"activation_issue_number": 91},
            )
            self.assertEqual(result["issue_number"], 91)
            self.assertEqual(result["target_issue_number"], 91)
            self.assertEqual(owner._validate_plan(result), result)
            self.assertEqual(identity.call_args.args[1:3], (91, 91))
            bad = dict(result)
            bad["issue_number"] = 63
            with self.assertRaises(owner.OwnerAuthorizationError):
                owner._validate_plan(bad)


if __name__ == "__main__":
    unittest.main()
