from __future__ import annotations

import copy
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases import owner_authorization as owner
from p_ases.delivery import PRReadback, evaluate_readiness
from p_ases.evidence_store import VerificationSubject


class FakeDeferredGitHub:
    repo = "puchinya/ai-agent-workflow"
    issue_number = 91
    pr_number = 120
    head = "b" * 40
    merge_sha = "9" * 40

    def __init__(self):
        self.issue_row = {
            "number": self.issue_number, "state": "open", "closed_at": None,
            "repository_url": f"https://api.github.com/repos/{self.repo}",
            "pull_request": None,
        }
        self.pr_row = {
            "number": self.pr_number, "title": "Implement deferred work",
            "body": "Implementation complete.\n\nRefs #91",
            "state": "closed", "merged": True, "merged_at": "2026-10-14T13:00:00Z",
            "merge_commit_sha": self.merge_sha, "head": {"sha": self.head},
        }

    def pull_request(self, number):
        assert number == self.pr_number
        return copy.deepcopy(self.pr_row)

    def issue(self, number):
        assert number == self.issue_number
        return copy.deepcopy(self.issue_row)

    def issues_all(self):
        return [copy.deepcopy(self.issue_row)]

    def repository_metadata(self):
        return {"default_branch": "main"}

    def branch(self, name):
        assert name == "main"
        return {"commit": {"sha": "f" * 40}}

    def compare_commits(self, before, after):
        assert before == self.merge_sha and after == "f" * 40
        return {"status": "ahead"}

    def commit_details(self, sha):
        assert sha == self.merge_sha
        return {"message": "Merge implementation of deferred work"}

    def pull_request_commits(self, number):
        assert number == self.pr_number
        return [{"sha": self.head, "commit": {"message": "Implement work"}}]

    def pull_request_closing_issues(self, number):
        assert number == self.pr_number
        return []

    def issue_pull_request_cross_references(self, issue_number):
        assert issue_number == self.issue_number
        return []


class GenericDeferredDeliveryTests(unittest.TestCase):
    def test_premerge_exact_deferred_metadata_blocks_auto_close_tokens(self):
        github = FakeDeferredGitHub()
        github.pr_row["state"] = "open"
        github.pr_row["merged"] = False
        details = owner.deferred_merge_details(
            github, issue_number=91, pr_number=120, pr_head_sha40=github.head,
        )
        self.assertEqual(details["target_issue_number"], 91)
        self.assertEqual(details["merge_commit_message"], owner.merge_commit_message(91))
        github.pr_row["body"] = "Closes #91"
        with self.assertRaises(owner.OwnerAuthorizationError):
            owner.deferred_merge_details(
                github, issue_number=91, pr_number=120, pr_head_sha40=github.head,
            )

    def test_readiness_never_demands_the_auto_close_check_for_a_deferred_close(self):
        reason = "a merge plan for this exact PR is not verified"
        for close_on_merge in (False, True):
            subject = VerificationSubject("octo/repo", 91, 120, 5, "a" * 64, "c" * 64, "b" * 40).validate()
            pr = PRReadback(
                repository="octo/repo", issue_number=91, pr_number=120, state="open", draft=False,
                base_ref="main", base_sha40="2" * 40, head_ref="work", head_sha40="b" * 40,
                head_repository="octo/repo", closing_issue_number=91, close_on_merge=close_on_merge,
            )
            result = evaluate_readiness(
                subject=subject, pr=pr, pr_binding=None, work_context=None, verification=None, acceptance=None,
                self_audit=None, required_item_ids=(), independent_review=None, required_checks_sha256=None,
            )
            self.assertEqual(close_on_merge, reason in result.reasons)

    def test_generic_pr_merge_plan_is_exactly_bound_to_issue_and_head(self):
        github = FakeDeferredGitHub()
        github.pr_row.update({"state": "open", "merged": False, "draft": False})
        github.pr_row["body"] = "Implementation complete.\n\nCloses #91"
        github.pr_row["head"]["repo"] = {"full_name": github.repo}
        github.pr_row["base"] = {
            "ref": "main", "sha": "2" * 40, "repo": {"full_name": github.repo},
        }
        github.pull_request_closing_issues = lambda number: [
            {"number": 91, "repository": github.repo}
        ] if number == github.pr_number else []
        details = owner.ordinary_merge_details(
            github, issue_number=91, pr_number=120, pr_head_sha40=github.head,
            final_delivery_sha256="e" * 64,
            final_delivery_subject_sha256="f" * 64,
        )
        with tempfile.TemporaryDirectory() as temp, \
                patch.object(owner, "worktree_clean", return_value=True), \
                patch.object(owner, "head_sha40", return_value="c" * 40), \
                patch.object(owner, "_check_identity") as identity:
            plan = owner.create_authorization_plan(
                github, Path(temp), operation="PR_MERGE",
                subject_sha256="d" * 64, issue_number=91,
                target_issue_number=91, pr_number=120, pr_head_sha40=github.head,
                details=details,
            )
            self.assertEqual(owner._validate_plan(plan), plan)
            self.assertEqual(identity.call_args.args[1:3], (91, 91))
            with self.assertRaisesRegex(owner.OwnerAuthorizationError, "invalid exact subject"):
                owner.create_authorization_plan(
                    github, Path(temp), operation="PR_MERGE",
                    subject_sha256="d" * 64, issue_number=63,
                    target_issue_number=91, pr_number=120, pr_head_sha40=github.head,
                    details=details,
                )
            mismatched = copy.deepcopy(plan)
            mismatched["issue_number"] = 63
            mismatched["approval_scope_sha256"] = owner._approval_scope_sha256(mismatched)
            mismatched_without_digest = {key: value for key, value in mismatched.items()
                                         if key != "plan_sha256"}
            mismatched["plan_sha256"] = hashlib.sha256(
                owner._canonical(mismatched_without_digest)).hexdigest()
            with self.assertRaisesRegex(owner.OwnerAuthorizationError, "digest or subject is invalid"):
                owner._validate_plan(mismatched)
            broken = copy.deepcopy(plan)
            broken["details"]["merge_commit_message"] = "Closes #91"
            with self.assertRaises(owner.OwnerAuthorizationError):
                owner._validate_plan(broken)


if __name__ == "__main__":
    unittest.main()
