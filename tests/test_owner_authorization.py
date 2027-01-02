from __future__ import annotations

import ast
import contextlib
import json
import hashlib
import io
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))
sys.path.insert(0, str(ROOT / "tests"))

from p_ases.owner_authorization import (
    BOOTSTRAP_REWORK, BOOTSTRAP_REWORK_ADDITIONAL_POST_V5_FEEDBACK,
    BOOTSTRAP_REWORK_PATHS, BOOTSTRAP_REWORK_RECOVERY,
    BOOTSTRAP_REWORK_TARGETS,
    OwnerAuthorizationError, PLAN_SCHEMA, _approval_scope_sha256, _canonical, _validate_plan,
    authorize_chat_confirmed_plan, authorize_operator_reported_plan, authorize_plan,
    capture_direct_chat_confirmation, create_authorization_plan, resume_authorization, _decision_body_v4,
    issue63_deferred_merge_details, read_authorization_plan, recovery_scope_sha256,
    recovery_subject_sha256, rework_scope_sha256,
    write_authorization_plan,
)
from p_ases import approval_order, cli
from p_ases.adc import PROPOSAL_HEADER, find_proposal, propose_adc
from p_ases.approval_order import ApprovalOrderError
from p_ases.approval_request import (
    EFFECTS, REPLY, ApprovalRequestError, REQUEST_LIMIT, check_length, contract_request,
    longest_contract_request, longest_review_request, other_request, read_summary, request_length, review_request,
    title_space,
)
from p_ases import owner_authorization as owner_module
from p_ases.owner_consent import SCHEMA_V4, parse_owner_decision
from p_ases.admin_auth import AdminAuthError
from p_ases.github import GitHub, GitHubError
from p_ases.adc import ADCPointer, ADCError
from p_ases.cli import (
    _json,
    _create_merge_attempt, _merge_readback, _perform_authorized_merge,
    _owner_authorization_plan_command, _owner_authorization_resume_command,
    _publish_owner_approved_adc, _publish_owner_approved_ordinary_adc,
)
from p_ases.consumer_activation import ConsumerActivationError, verify_setup_pr_ready_to_merge
from p_ases.phase_evidence import PhaseEvidenceError, require_unstarted_issue
from p_ases.ruleset_management import RulesetManagementError
from p_ases.verification_reads import shared_remote_branch_sha
from test_owner_recovery import shared_client


REPOSITORY = "puchinya/ai-agent-workflow"
REPOSITORY_ID = 1401910271
OWNER_ID = 3744776
SUBJECT_SHA = "a" * 64
PLAN_HEAD = "b" * 40
OWNER_PLAN_COMMANDS = {
    "ADC_APPROVE", "ADC_SUPERSEDE", "ADC_POINTER_REPAIR", "RULESET_PLAN_APPLY", "USER_REVIEW",
    "USER_REVIEW_REWORK", "USER_REVIEW_REWORK_RECOVERY", "PR_MERGE", "ISSUE_CLOSE", "OWNER_RECOVERY",
    "OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE", "EXECUTION_ADOPTION",
}


def issue71_user_review_plan() -> dict[str, object]:
    payload: dict[str, object] = {
        "schema": owner_module.PLAN_SCHEMA,
        "repository": REPOSITORY,
        "repository_id": REPOSITORY_ID,
        "owner_id": OWNER_ID,
        "issue_number": 71,
        "operation": "USER_REVIEW",
        "subject_sha256": "1" * 64,
        "pr_number": 75,
        "pr_head_sha40": PLAN_HEAD,
        "target_issue_number": None,
        "source_head_sha40": "2" * 40,
        "details": {
            "review_session_sha256": "3" * 64,
            "readiness_sha256": "4" * 64,
            "adc_sha256": "5" * 64,
            "pr_head_sha40": PLAN_HEAD,
            "feedback_sha256": "6" * 64,
            "project_profile_sha256": owner_module.canonical_project_profile_sha256((ROOT / ".agent" / "project.json").read_bytes()),
            "verifier_user_id": 9881,
        },
    }
    payload["approval_scope_sha256"] = owner_module._approval_scope_sha256(payload)
    payload["plan_sha256"] = hashlib.sha256(owner_module._canonical(payload)).hexdigest()
    return owner_module._validate_plan(payload)


def adoption_plan_payload() -> dict[str, object]:
    checks = [
        {"app_id": 15368, "check_run_id": 700 + index, "conclusion": "success",
         "head_sha40": PLAN_HEAD, "name": name}
        for index, name in enumerate(("Linux Python 3.10", "Linux Python 3.14", "Windows Python 3.14",
                                      "macOS Python 3.14", "pull-request-metadata"), start=1)
    ]
    checks.sort(key=lambda item: item["name"])
    value: dict[str, object] = {
        "schema": "PASES_EXECUTION_ADOPTION_PLAN_V1", "repository": REPOSITORY,
        "repository_id": REPOSITORY_ID, "owner_id": OWNER_ID, "issue_number": 63,
        "issue_kind": "single", "issue_phase": "requirements",
        "issue_labels": ["kind:single", "phase:requirements"],
        "adc_comment_id": 6248703643,
        "adc_sha256": "b83620dc5d977c3f96c7ad792fded202b70a78f0c97d637bfcc64d8ef8e89306",
        "phase_intent_comment_id": 501,
        "phase_applied_comment_id": 502, "phase_applied_payload_sha256": "d" * 64,
        "pr_number": 64, "pr_id": 864,
        "pr_url": f"https://github.com/{REPOSITORY}/pull/64",
        "pr_title_sha256": "5" * 64, "pr_body_sha256": "6" * 64,
        "pr_author_user_id": OWNER_ID, "selected_base_ref": "main", "selected_base_sha40": "a" * 40,
        "branch_ref": "codex/issue-63-adoption", "observed_start_head_sha40": PLAN_HEAD,
        "attachment_id": "e" * 64, "adoption_id": "f" * 64,
        "historical_binding_provenance": "UNVERIFIED", "ci_check_runs": checks,
        "ci_evidence_sha256": hashlib.sha256(json.dumps(
            checks, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest(),
    }
    value["plan_sha256"] = hashlib.sha256(json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()
    return value


class TTY:
    def isatty(self):
        return True


CONTRACT_SUMMARY = """## Approval summary

### What changes

- 承認の依頼が読みやすくなります。

### What stays the same

- なし

### What to know

- なし
"""


class FakeGitHub:
    repo = REPOSITORY

    def __init__(self, *, actor_id: int = OWNER_ID):
        self.actor_id = actor_id
        self.comments: dict[int, list[dict[str, object]]] = {63: [], 57: []}
        self.writes: list[tuple[int, str]] = []
        self.prs: dict[int, dict[str, object]] = {}
        self.issue_states: dict[int, str] = {}

    def repository_metadata(self):
        return {"id": REPOSITORY_ID, "full_name": REPOSITORY,
                "owner": {"id": OWNER_ID, "login": "puchinya", "type": "User"}}

    def issue(self, number: int):
        return {"number": number, "state": self.issue_states.get(number, "open"), "pull_request": None,
                "repository_url": f"https://api.github.com/repos/{REPOSITORY}",
                "sub_issues_summary": {"total": 0}, "labels": ([{"name": "kind:single"}] if number not in {57, 63} else [])}

    def authenticated_user(self):
        return {"id": self.actor_id, "login": "puchinya", "type": "User"}

    def verify_read_only_scope(self):
        return None

    def pull_request(self, number: int):
        return self.prs[number]

    def issue_comments(self, number: int):
        return list(self.comments.get(number, []))

    def issue_comment(self, number: int, comment_id: int):
        for row in self.comments.get(number, []):
            if row["id"] == comment_id:
                return row
        return None

    def create_issue_comment(self, number: int, body: str):
        comments = self.comments.setdefault(number, [])
        comment_id = 100 + len(comments)
        row = {
            "id": comment_id, "body": body,
            "created_at": "2026-10-17T15:00:00Z", "updated_at": "2026-10-17T15:00:00Z",
            "user": {"id": self.actor_id, "login": "puchinya", "type": "User"},
            "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/{comment_id}",
            "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/{number}",
            "html_url": f"https://github.com/{REPOSITORY}/issues/{number}#issuecomment-{comment_id}",
        }
        comments.append(row)
        self.writes.append((number, body))
        return row


def owner_recovery_plan() -> dict[str, object]:
    payload: dict[str, object] = {
        "schema": owner_module.PLAN_SCHEMA,
        "repository": REPOSITORY, "repository_id": REPOSITORY_ID, "owner_id": OWNER_ID,
        "issue_number": 71, "operation": "OWNER_RECOVERY", "subject_sha256": "7" * 64,
        "pr_number": 75, "pr_head_sha40": PLAN_HEAD,
        "target_issue_number": 71, "source_head_sha40": "2" * 40,
        "details": {"scope_sha256": "8" * 64},
    }
    payload["approval_scope_sha256"] = owner_module._approval_scope_sha256(payload)
    payload["plan_sha256"] = hashlib.sha256(owner_module._canonical(payload)).hexdigest()
    return owner_module._validate_plan(payload)


class FakeMergeGitHub:
    repo = REPOSITORY

    def __init__(self, *, lose_response: bool = False):
        self.calls = 0
        self.lose_response = lose_response
        self.pr = {
            "number": 64, "state": "open", "merged": False,
            "head": {"sha": "d" * 40, "repo": {"full_name": REPOSITORY}},
            "base": {"repo": {"full_name": REPOSITORY}},
            "title": "Implement deferred delivery", "body": "Implementation delivery.\n\nRefs #63",
        }
        self.issue_state = "open"
        self.commit_rows = [{"sha": "a" * 40, "commit": {"message": "Implement deferred delivery"}}]
        self.closing_issues: list[dict[str, object]] = []
        self.cross_references: list[dict[str, object]] = []

    def pull_request(self, number: int):
        self.assert_number(number)
        return self.pr

    def issue(self, number: int):
        return {"number": number, "state": self.issue_state,
                "repository_url": f"https://api.github.com/repos/{REPOSITORY}", "pull_request": None}

    def pull_request_commits(self, number: int):
        self.assert_number(number)
        return self.commit_rows

    def pull_request_closing_issues(self, number: int):
        self.assert_number(number)
        return self.closing_issues

    def issue_pull_request_cross_references(self, issue_number: int):
        if issue_number != 63:
            raise AssertionError("wrong Issue number")
        return self.cross_references

    def commit_details(self, sha: str):
        if sha != "e" * 40:
            raise AssertionError("wrong merge commit")
        return {"message": "Merge PR #64 at dddddddddddd\n\nImplementation delivered."}

    def assert_number(self, number: int):
        if number != 64:
            raise AssertionError("wrong PR number")

    def merge_pull_request(self, number: int, expected_head_sha40: str, **kwargs):
        self.assert_number(number)
        if expected_head_sha40 != "d" * 40:
            raise AssertionError("wrong expected HEAD")
        if kwargs != {
                "commit_title": "Merge PR #64 at dddddddddddd",
                "commit_message": "Implementation delivered. Issue #63 remains open pending verified Consumer Activation V2."}:
            raise AssertionError("unsafe or unbound merge message")
        self.calls += 1
        if self.lose_response:
            raise GitHubError("lost merge response")
        self.pr.update({
            "state": "closed", "merged": True, "merge_commit_sha": "e" * 40,
            "merged_by": {"id": OWNER_ID, "type": "User"},
        })


class OwnerAuthorizationTests(unittest.TestCase):
    def test_adc_approve_resume_only_publishes_before_any_transaction(self):
        plan = {"operation": "ADC_APPROVE", "target_issue_number": 82}
        decision = {"status": "AUTHORIZED", "evidence_type": "PASES_OWNER_DECISION_V4",
                    "evidence_channel": "operator_reported_cli_v1"}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "adc.md"
            source.write_bytes(b"exact candidate")
            args = SimpleNamespace(plan=root / "plan.json", subject_file=source)
            github = FakeGitHub()
            for comments, expected_status in (([], 0), ([{"body": "<!-- PASES_ADC_PUBLISH_V1"}], 2)):
                with self.subTest(comments=comments), \
                        patch("p_ases.cli.read_authorization_plan", return_value=plan), \
                        patch("p_ases.cli.resume_authorization", return_value=decision), \
                        patch("p_ases.cli.verify_adc", side_effect=ADCError("Issue has no Agent Development Contract pointer")), \
                        patch.object(github, "issue_comments", return_value=comments), \
                        patch("p_ases.cli._publish_owner_approved_ordinary_adc", return_value={"status": "PUBLISHED"}) as publish, \
                        patch("p_ases.cli._json"):
                    self.assertEqual(_owner_authorization_resume_command(args, REPOSITORY, root, github), expected_status)
                    self.assertEqual(publish.call_count, int(expected_status == 0))

    def test_consumer_exception_merge_uses_exact_message_for_legacy_number(self):
        github = Mock()
        github.repo = "example/consumer"
        head, base = "a" * 40, "b" * 40
        details = {"schema": "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1", "pr_base_ref": "main",
                   "pr_base_sha40": base, "merge_commit_title": "Exact title",
                   "merge_commit_message": "Exact message"}
        plan = {"repository": github.repo, "target_issue_number": 57, "pr_number": 72,
                "pr_head_sha40": head, "source_head_sha40": head, "plan_sha256": "c" * 64,
                "details": details}
        github.pull_request.return_value = {"state": "open", "merged": False, "head": {"sha": head},
                                            "base": {"ref": "main", "sha": base}}
        decision = {"status": "AUTHORIZED", "operation": "PR_MERGE",
                    "evidence_type": "PASES_OWNER_DECISION_V4", "evidence_channel": "operator_reported_cli_v1",
                    "chat_signature": False, "owner_decision_comment_id": 99}
        with tempfile.TemporaryDirectory() as directory, \
                patch("p_ases.cli._owner_merge_gate", return_value={}), \
                patch("p_ases.cli.temporary_admin_client", side_effect=AssertionError("setup route")), \
                patch("p_ases.owner_recovery.exception_merge_details", return_value=details), \
                patch("p_ases.cli._create_merge_attempt"), \
                patch("p_ases.cli._merge_readback", return_value={"merged": True}):
            result = _perform_authorized_merge(SimpleNamespace(), Path(directory), github, plan, decision)
        self.assertEqual(result["status"], "MERGED_AWAITING_ISSUE_CLOSE")
        github.merge_pull_request.assert_called_once_with(
            72, head, commit_title="Exact title", commit_message="Exact message",
        )

    def test_exception_decision_uses_the_recorded_approval_channel_only(self):
        plan = {
            "operation": "OWNER_EXCEPTION_CONTINUE", "repository": REPOSITORY,
            "issue_number": 71, "target_issue_number": 71,
            "subject_sha256": "a" * 64, "plan_sha256": "b" * 64,
            "approval_scope_sha256": "c" * 64,
            "pr_number": 75, "pr_head_sha40": PLAN_HEAD,
        }
        decision = parse_owner_decision(_decision_body_v4(plan, 700))
        self.assertEqual(
            (decision.operation, decision.schema, decision.evidence_channel, decision.pr_number,
             decision.predecessor_comment_id),
            ("OWNER_EXCEPTION_CONTINUE", SCHEMA_V4, "operator_reported_cli_v1", 75, 700))
        for operation in ("OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE"):
            with self.subTest(operation=operation), self.assertRaisesRegex(OwnerAuthorizationError, "channel"):
                _decision_body_v4(plan | {"operation": operation}, 700,
                                  evidence_channel="operator_reported_chat_v1")
        recovery = _decision_body_v4(plan | {"operation": "OWNER_RECOVERY"}, 700,
                                     evidence_channel="operator_reported_chat_v1")
        self.assertEqual(parse_owner_decision(recovery).evidence_channel, "operator_reported_chat_v1")

    def test_bootstrap_path_allowlist_contains_only_canonical_and_generated_mirrors(self):
        self.assertIn("runtime/p_ases/cli.py", BOOTSTRAP_REWORK_PATHS)
        self.assertIn("dist/openai/runtime/p_ases/cli.py", BOOTSTRAP_REWORK_PATHS)
        self.assertIn("dist/claude/README.md", BOOTSTRAP_REWORK_PATHS)
        self.assertIn("dist/antigravity/skills/work-execution/SKILL.md", BOOTSTRAP_REWORK_PATHS)
        self.assertNotIn("dist/openai/tests/test_p_ases_cli.py", BOOTSTRAP_REWORK_PATHS)

    def test_bootstrap_rework_plan_binds_prior_decision_and_remediation_event_digest(self):
        details = {
            **BOOTSTRAP_REWORK,
            "adc_sha256": BOOTSTRAP_REWORK["session_adc_sha256"],
            "pr_head_sha40": BOOTSTRAP_REWORK["session_pr_head_sha40"],
            "session_adc_comment_id": 7249507024,
            "session_pr_head_sha40": BOOTSTRAP_REWORK["session_pr_head_sha40"],
            "source_head_sha40": "e" * 40,
            "prior_review_decision_comment_id": 7250847719,
            "remediation_targets": list(BOOTSTRAP_REWORK_TARGETS),
            "remediation_feedback_sha256": "f" * 64,
            "remediation_scope_sha256": "",
            "bootstrap": True,
        }
        details["remediation_scope_sha256"] = rework_scope_sha256(81, 82, details)
        plan = {
            "schema": PLAN_SCHEMA, "repository": REPOSITORY,
            "repository_id": REPOSITORY_ID, "owner_id": OWNER_ID,
            "issue_number": 81, "operation": "USER_REVIEW_REWORK",
            "subject_sha256": "a" * 64, "pr_number": 82,
            "pr_head_sha40": BOOTSTRAP_REWORK["session_pr_head_sha40"],
            "target_issue_number": 81, "source_head_sha40": "e" * 40,
            "details": details,
        }
        plan["approval_scope_sha256"] = _approval_scope_sha256(plan)
        plan["plan_sha256"] = hashlib.sha256(_canonical(plan)).hexdigest()
        self.assertEqual(_validate_plan(plan), plan)

        changed_prior = dict(details, prior_review_decision_comment_id=7250847720)
        changed_remediation = dict(details, remediation_feedback_sha256="0" * 64)
        self.assertNotEqual(rework_scope_sha256(81, 82, details),
                            rework_scope_sha256(81, 82, changed_prior))
        self.assertNotEqual(rework_scope_sha256(81, 82, details),
                            rework_scope_sha256(81, 82, changed_remediation))

    def test_bootstrap_recovery_plan_is_fixed_and_binds_original_v5_and_source_paths(self):
        details = {
            **BOOTSTRAP_REWORK_RECOVERY,
            "original_v5_body_sha256": "1" * 64,
            "original_v5_owner_id": OWNER_ID,
            "original_v5_created_at": "2026-11-29T01:00:00Z",
            "original_v5_updated_at": "2026-11-29T01:00:00Z",
            "source_head_sha40": "e" * 40,
            "source_paths": ["runtime/p_ases/cli.py"],
            "source_paths_sha256": hashlib.sha256(_canonical(["runtime/p_ases/cli.py"])).hexdigest(),
            "additional_post_v5_feedback_event": BOOTSTRAP_REWORK_ADDITIONAL_POST_V5_FEEDBACK,
            "recovery_scope_sha256": "",
        }
        details["recovery_scope_sha256"] = recovery_scope_sha256(81, 82, details)
        plan = {
            "schema": PLAN_SCHEMA, "repository": REPOSITORY,
            "repository_id": REPOSITORY_ID, "owner_id": OWNER_ID,
            "issue_number": 81, "operation": "USER_REVIEW_REWORK_RECOVERY",
            "subject_sha256": recovery_subject_sha256(details), "pr_number": 82,
            "pr_head_sha40": BOOTSTRAP_REWORK_RECOVERY["remote_pr_head_sha40"],
            "target_issue_number": 81, "source_head_sha40": "e" * 40,
            "details": details,
        }
        plan["approval_scope_sha256"] = _approval_scope_sha256(plan)
        plan["plan_sha256"] = hashlib.sha256(_canonical(plan)).hexdigest()
        self.assertEqual(_validate_plan(plan), plan)

        for bad_details in (
            dict(details, original_v5_comment_id=7253466550),
            dict(details, current_adc_comment_id=7251801078),
            dict(details, additional_post_v5_feedback_event={
                **BOOTSTRAP_REWORK_ADDITIONAL_POST_V5_FEEDBACK, "body_sha256": "0" * 64,
            }),
            dict(details, source_paths=["runtime/other.py"]),
        ):
            bad = {**plan, "details": bad_details,
                   "subject_sha256": recovery_subject_sha256(bad_details)}
            bad["recovery_scope_sha256"] = recovery_scope_sha256(81, 82, bad_details)
            bad["approval_scope_sha256"] = _approval_scope_sha256(bad)
            bad.pop("plan_sha256")
            bad["plan_sha256"] = hashlib.sha256(_canonical(bad)).hexdigest()
            with self.subTest(details=bad_details), self.assertRaises(OwnerAuthorizationError):
                _validate_plan(bad)

    def test_operator_reported_recovery_plan_dispatches_exact_recovery_writer(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            original_plan = {"plan_sha256": "f" * 64}
            session = object()
            readiness = object()
            original_v5 = object()
            details = {"original_plan_sha256": original_plan["plan_sha256"]}
            plan = {
                "repository": REPOSITORY,
                "operation": "USER_REVIEW_REWORK_RECOVERY", "issue_number": 81,
                "target_issue_number": 81, "pr_number": 82,
                "pr_head_sha40": "c" * 40, "source_head_sha40": "d" * 40,
                "subject_sha256": "a" * 64, "plan_sha256": "b" * 64,
                "approval_scope_sha256": "e" * 64, "details": details,
            }
            context = {
                "details": details, "subject_sha256": plan["subject_sha256"],
                "pr_number": plan["pr_number"], "pr_head_sha40": plan["pr_head_sha40"],
                "source_head_sha40": plan["source_head_sha40"],
                "original_plan": original_plan, "session": session,
                "readiness": readiness, "original_v5": original_v5,
            }
            decision = SimpleNamespace(comment_id=950)
            with patch("p_ases.owner_authorization._validate_plan", return_value=plan), \
                    patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=plan["source_head_sha40"]), \
                    patch("p_ases.owner_authorization.create_authorization_plan", return_value=plan), \
                    patch("p_ases.user_review_relay.publish_operator_reported_user_review_rework_recovery",
                          return_value=decision) as publish:
                result = authorize_operator_reported_plan(
                    github, root, plan, approval_check=lambda _plan: None, source_validator=lambda: context,
                )

            self.assertEqual(result["status"], "RECOVERY_AUTHORIZED")
            self.assertEqual(result["owner_decision_comment_id"], decision.comment_id)
            self.assertEqual(result["evidence_type"], "PASES_USER_REVIEW_REWORK_RECOVERY_V1")
            self.assertEqual(result["evidence_channel"], "operator_reported_cli_v1")
            publish.assert_called_once_with(
                github, plan=plan, original_plan=original_plan, session=session,
                readiness=readiness, verifier_id=OWNER_ID, original_v5=original_v5,
            )
            self.assertEqual(github.writes, [])

    def make_plan(self, root: Path, github: FakeGitHub, directory: Path) -> Path:
        with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD):
            plan = create_authorization_plan(
                github, root, operation="ADC_SUPERSEDE", subject_sha256=SUBJECT_SHA,
                details={"predecessor_comment_id": 41, "predecessor_sha256": "9" * 64,
                         "predecessor_byte_length": 1234, "predecessor_state": "approved"},
            )
        path = directory / "owner-plan.json"
        write_authorization_plan(path, plan)
        self.assertEqual(read_authorization_plan(path), plan)
        return path

    def test_adc_pointer_repair_plan_and_v4_decision_bind_anchor_and_damage(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            anchor = ADCPointer(410, "9" * 64, 1234, "approved")
            observation = {
                "schema": "PASES_ADC_POINTER_REPAIR_OBSERVATION_V1",
                "anchor_comment_id": anchor.comment_id,
                "anchor_sha256": anchor.sha256,
                "anchor_byte_length": anchor.byte_length,
                "anchor_state": anchor.state,
                "anchor_record_comment_id": 420,
                "anchor_record_sha256": "8" * 64,
                "damaged_records": [{"comment_id": 430, "body_sha256": "7" * 64}],
                "journal_observation_sha256": "6" * 64,
                "observed_comment_count": 12,
                "observed_last_comment_id": 430,
            }
            details = {
                "predecessor_comment_id": anchor.comment_id,
                "predecessor_sha256": anchor.sha256,
                "predecessor_byte_length": anchor.byte_length,
                "predecessor_state": anchor.state,
                "pointer_repair": observation,
            }
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD), \
                    patch("p_ases.adc.inspect_adc_pointer_repair", return_value=(anchor, observation)):
                plan = create_authorization_plan(
                    github, root, operation="ADC_POINTER_REPAIR", subject_sha256=SUBJECT_SHA,
                    issue_number=71, target_issue_number=71, details=details,
                )
            decision_body = _decision_body_v4(plan, None, evidence_channel="operator_reported_cli_v1")
            decision = parse_owner_decision(decision_body)
            self.assertEqual(decision.operation, "ADC_POINTER_REPAIR")
            self.assertEqual(decision.operation_plan_sha256, SUBJECT_SHA)
            self.assertEqual(decision.plan_sha256, plan["plan_sha256"])
            self.assertEqual(decision.approval_scope_sha256, plan["approval_scope_sha256"])

            changed = dict(plan)
            changed["details"] = {**details, "pointer_repair": {
                **observation, "damaged_records": [
                    {"comment_id": 430, "body_sha256": "7" * 64},
                    {"comment_id": 430, "body_sha256": "5" * 64},
                ],
            }}
            changed.pop("plan_sha256")
            changed["approval_scope_sha256"] = _approval_scope_sha256(changed)
            changed["plan_sha256"] = hashlib.sha256(_canonical(changed)).hexdigest()
            with self.assertRaisesRegex(OwnerAuthorizationError, "duplicated or unordered"):
                _validate_plan(changed)

    def test_adc_plan_preview_rejects_draft_candidate_before_plan_creation(self):
        args = SimpleNamespace(
            operation="ADC_SUPERSEDE", subject_file=ROOT / "docs/contracts/issue-63-successor-adc-draft.md",
            ruleset_plan=None, pr=None, head=None, target_issue=63, output=ROOT / "plan.json",
        )
        predecessor = SimpleNamespace(pointer=SimpleNamespace(
            state="approved", comment_id=6244160653,
            sha256="f1cab9b9edca34d4e80c486642059881b62abd5d95b993999a52494494bafac8",
            byte_length=2048,
        ))
        with patch("p_ases.cli.verify_adc", return_value=predecessor), \
                patch("p_ases.cli.create_authorization_plan") as create_plan:
            with self.assertRaisesRegex(OwnerAuthorizationError, "not approval-ready"):
                _owner_authorization_plan_command(args, REPOSITORY, ROOT, FakeGitHub())
        create_plan.assert_not_called()

    def test_chat_grant_is_exact_and_publishes_only_v3_with_scope(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            candidate = b"final ADC bytes selected by the exact plan"
            subject_sha256 = hashlib.sha256(candidate).hexdigest()
            github.comments[63].append({
                "id": 99, "body": "Contract prose mentions `PASES_OWNER_DECISION_V1`.",
                "user": {"id": OWNER_ID, "login": "puchinya", "type": "User"},
            })
            details = {"predecessor_comment_id": 41, "predecessor_sha256": "9" * 64,
                       "predecessor_byte_length": 1234, "predecessor_state": "approved"}
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD):
                plan = create_authorization_plan(
                    github, root, operation="ADC_SUPERSEDE", subject_sha256=subject_sha256,
                    details=details,
                )
                grant = capture_direct_chat_confirmation(
                    plan, response="Markdown全文を確認して承認する", user_role="user", same_conversation=True,
                )
                with patch("p_ases.owner_authorization._validate_adc_authorization_subject") as preflight:
                    result = authorize_chat_confirmed_plan(
                        github, root, plan, grant, subject_bytes=candidate,
                        source_validator=lambda: None,
                    )
            preflight.assert_called_once_with(github, plan, candidate)
            self.assertEqual(result["evidence_type"], "PASES_OWNER_DECISION_V3")
            self.assertEqual(result["evidence_channel"], "chat_confirmed_gh_v1")
            self.assertFalse(result["chat_signature"])
            self.assertEqual(len(github.writes), 1)
            body = github.writes[0][1]
            self.assertIn("PASES_OWNER_DECISION_V3", body)
            self.assertIn(plan["approval_scope_sha256"], body)

    def test_owner_recovery_chat_approval_publishes_exact_v4_and_never_reposts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            github.prs[75] = {
                "number": 75, "state": "open", "draft": False,
                "head": {"sha": PLAN_HEAD, "repo": {"full_name": REPOSITORY}},
                "base": {"sha": "c" * 40, "ref": "main", "repo": {"full_name": REPOSITORY}},
            }
            plan = owner_recovery_plan()
            grant = capture_direct_chat_confirmation(
                plan, response="このSHAを承認する", user_role="user", same_conversation=True,
            )
            source = lambda: plan["details"]
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                 patch("p_ases.owner_authorization.head_sha40", return_value=plan["source_head_sha40"]), \
                 patch("p_ases.owner_authorization.create_authorization_plan", return_value=plan):
                result = authorize_chat_confirmed_plan(
                    github, root, plan, grant, source_validator=source,
                )
                with self.assertRaisesRegex(OwnerAuthorizationError, "already has a decision"):
                    authorize_chat_confirmed_plan(
                        github, root, plan, grant, source_validator=source,
                    )
            self.assertEqual(result["evidence_type"], SCHEMA_V4)
            self.assertEqual(result["evidence_channel"], "operator_reported_chat_v1")
            self.assertFalse(result["chat_signature"])
            self.assertEqual(len(github.writes), 1)
            self.assertEqual(github.writes[0][0], 71)
            decision = parse_owner_decision(github.writes[0][1])
            self.assertEqual(decision.operation, "OWNER_RECOVERY")
            self.assertEqual(decision.schema, SCHEMA_V4)
            self.assertEqual(decision.evidence_channel, "operator_reported_chat_v1")
            self.assertEqual(decision.plan_sha256, plan["plan_sha256"])
            self.assertEqual(decision.approval_scope_sha256, plan["approval_scope_sha256"])

    def test_owner_recovery_operator_reported_cli_path_publishes_v4(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            github.prs[75] = {
                "number": 75, "state": "open", "draft": False,
                "head": {"sha": PLAN_HEAD, "repo": {"full_name": REPOSITORY}},
                "base": {"sha": "c" * 40, "ref": "main", "repo": {"full_name": REPOSITORY}},
            }
            plan = owner_recovery_plan()
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                 patch("p_ases.owner_authorization.head_sha40", return_value=plan["source_head_sha40"]), \
                 patch("p_ases.owner_authorization.create_authorization_plan", return_value=plan):
                result = authorize_operator_reported_plan(
                    github, root, plan, approval_check=lambda _plan: None, source_validator=lambda: plan["details"],
                )
            self.assertEqual(result["operation"], "OWNER_RECOVERY")
            self.assertEqual(result["evidence_type"], SCHEMA_V4)
            self.assertEqual(result["evidence_channel"], "operator_reported_cli_v1")
            self.assertEqual(len(github.writes), 1)
            self.assertEqual(parse_owner_decision(github.writes[0][1]).evidence_channel,
                             "operator_reported_cli_v1")

    def test_execution_adoption_requires_direct_chat_grant_and_publishes_exact_v3_scope(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            adoption = adoption_plan_payload()
            github.prs[64] = {
                "number": 64, "state": "open", "draft": False,
                "body": "Implementation delivery.\n\nRefs #63",
                "head": {"sha": PLAN_HEAD, "repo": {"full_name": REPOSITORY}},
                "base": {"repo": {"full_name": REPOSITORY}},
            }
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD):
                plan = create_authorization_plan(
                    github, root, operation="EXECUTION_ADOPTION", subject_sha256=adoption["plan_sha256"],
                    target_issue_number=63, pr_number=64, pr_head_sha40=PLAN_HEAD,
                    details={"adoption_plan": adoption},
                )
                with self.assertRaisesRegex(OwnerAuthorizationError, "typed direct-chat grant"):
                    authorize_chat_confirmed_plan(
                        github, root, plan, None, source_validator=lambda: adoption,
                    )
                grant = capture_direct_chat_confirmation(
                    plan, response="承認する", user_role="user", same_conversation=True,
                )
                result = authorize_chat_confirmed_plan(
                    github, root, plan, grant, source_validator=lambda: adoption,
                )
            self.assertEqual(result["operation"], "EXECUTION_ADOPTION")
            self.assertEqual(result["evidence_channel"], "chat_confirmed_gh_v1")
            self.assertEqual(len(github.writes), 1)
            self.assertIn("PASES_OWNER_DECISION_V3", github.writes[0][1])
            self.assertEqual(github.comments[63][0]["user"]["id"], OWNER_ID)

    def test_tty_v2_authorization_cannot_authorize_execution_adoption(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            adoption = adoption_plan_payload()
            github.prs[64] = {
                "number": 64, "state": "open", "draft": False,
                "body": "Implementation delivery.\n\nRefs #63",
                "head": {"sha": PLAN_HEAD, "repo": {"full_name": REPOSITORY}},
                "base": {"repo": {"full_name": REPOSITORY}},
            }
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD):
                plan = create_authorization_plan(
                    github, root, operation="EXECUTION_ADOPTION", subject_sha256=adoption["plan_sha256"],
                    target_issue_number=63, pr_number=64, pr_head_sha40=PLAN_HEAD,
                    details={"adoption_plan": adoption},
                )
            plan_path = root / "owner-plan.json"
            write_authorization_plan(plan_path, plan)
            with patch("p_ases.owner_authorization._check_owner_local_tty"):
                with self.assertRaisesRegex(OwnerAuthorizationError, "V2 cannot authorize"):
                    authorize_plan(github, root, plan_path)
            self.assertEqual(github.writes, [])

    def test_resume_reports_v3_scope_and_channel_after_readback(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            candidate = b"resume final ADC bytes"
            details = {"predecessor_comment_id": 41, "predecessor_sha256": "9" * 64,
                       "predecessor_byte_length": 1234, "predecessor_state": "approved"}
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD):
                plan = create_authorization_plan(
                    github, root, operation="ADC_SUPERSEDE",
                    subject_sha256=hashlib.sha256(candidate).hexdigest(), details=details,
                )
            path = root / "owner-plan.json"
            write_authorization_plan(path, plan)
            grant = capture_direct_chat_confirmation(
                plan, response="承認する", user_role="user", same_conversation=True,
            )
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD), \
                    patch("p_ases.adc.verify_adc", return_value=SimpleNamespace(pointer=SimpleNamespace(
                        state="approved", comment_id=41, sha256="9" * 64, byte_length=1234))):
                with patch("p_ases.owner_authorization._validate_adc_authorization_subject"):
                    authorize_chat_confirmed_plan(
                        github, root, plan, grant, subject_bytes=candidate,
                        source_validator=lambda: None,
                    )
                resumed = resume_authorization(github, path)
            self.assertEqual(resumed["status"], "AUTHORIZED")
            self.assertEqual(resumed["evidence_type"], "PASES_OWNER_DECISION_V3")
            self.assertEqual(resumed["evidence_channel"], "chat_confirmed_gh_v1")
            self.assertEqual(resumed["approval_scope_sha256"], plan["approval_scope_sha256"])

    def test_legacy_issue63_target_null_adc_resume_keeps_v3_read_path(self):
        plan = {
            "plan_sha256": "a" * 64, "subject_sha256": "b" * 64,
            "approval_scope_sha256": "c" * 64, "operation": "ADC_SUPERSEDE",
            "issue_number": 63, "target_issue_number": None,
            "pr_number": None, "pr_head_sha40": None,
        }
        verified = SimpleNamespace(
            comment_id=901,
            decision=SimpleNamespace(
                schema="PASES_OWNER_DECISION_V3", evidence_channel="chat_confirmed_gh_v1",
                approval_scope_sha256=plan["approval_scope_sha256"],
            ),
        )
        with patch("p_ases.owner_authorization.read_authorization_plan", return_value=plan), \
                patch("p_ases.owner_authorization.read_verified_owner_decision", return_value=verified) as read:
            result = resume_authorization(SimpleNamespace(repo=REPOSITORY), Path("legacy-plan.json"))
        self.assertEqual(result["status"], "AUTHORIZED")
        self.assertEqual(result["evidence_type"], "PASES_OWNER_DECISION_V3")
        self.assertEqual(result["evidence_channel"], "chat_confirmed_gh_v1")
        self.assertIsNone(read.call_args.kwargs["expected_schema"])
        self.assertFalse(read.call_args.kwargs["allow_closed_pr_merge_recovery"])

    def test_merge_resume_keeps_special_and_open_legacy_routes_and_scopes_closed_v4(self):
        from p_ases.owner_consent import SCHEMA_V4

        def run(target: int, issue_state: str, schema: str, channel: str):
            plan = {
                "plan_sha256": "a" * 64, "subject_sha256": "b" * 64,
                "approval_scope_sha256": "c" * 64, "operation": "PR_MERGE",
                "issue_number": target, "target_issue_number": target,
                "pr_number": 900 + target, "pr_head_sha40": "d" * 40,
                "source_head_sha40": "e" * 40,
            }
            intent = {
                "schema": "PASES_PR_MERGE_ATTEMPT_V1", "plan_sha256": plan["plan_sha256"],
                "owner_decision_comment_id": 777, "target_issue_number": target,
                "pr_number": plan["pr_number"], "head_sha40": plan["pr_head_sha40"],
                "merge_method": "merge", "source_head_sha40": plan["source_head_sha40"],
            }
            verified = SimpleNamespace(
                comment_id=777,
                decision=SimpleNamespace(
                    schema=schema, evidence_channel=channel,
                    approval_scope_sha256=plan["approval_scope_sha256"],
                ),
            )
            github = SimpleNamespace(repo=REPOSITORY, issue=lambda _number: {"state": issue_state})
            with patch("p_ases.owner_authorization.read_authorization_plan", return_value=plan), \
                    patch("p_ases.owner_authorization.read_verified_owner_decision", return_value=verified) as read:
                result = resume_authorization(github, Path("merge-plan.json"), merge_attempt_intent=intent)
            self.assertEqual(result["status"], "AUTHORIZED")
            self.assertEqual(result["evidence_type"], schema)
            return read.call_args.kwargs

        for target in (57, 63, 82):
            with self.subTest(target=target):
                kwargs = run(target, "open", "PASES_OWNER_DECISION_V3", "chat_confirmed_gh_v1")
                self.assertIsNone(kwargs["expected_schema"])
                self.assertFalse(kwargs["allow_closed_pr_merge_recovery"])

        kwargs = run(82, "closed", SCHEMA_V4, "operator_reported_cli_v1")
        self.assertEqual(kwargs["expected_schema"], SCHEMA_V4)
        self.assertTrue(kwargs["allow_closed_pr_merge_recovery"])
        kwargs = run(63, "closed", "PASES_OWNER_DECISION_V3", "chat_confirmed_gh_v1")
        self.assertIsNone(kwargs["expected_schema"])
        self.assertFalse(kwargs["allow_closed_pr_merge_recovery"])

    def test_operator_reported_ordinary_adc_decision_is_v4_and_read_only_resumable(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            details = {"publish_state": "approved"}
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD), \
                    patch("p_ases.owner_authorization._validate_ordinary_adc_authorization_subject"):
                plan = create_authorization_plan(
                    github, root, operation="ADC_APPROVE", subject_sha256=SUBJECT_SHA,
                    issue_number=82, target_issue_number=82, details=details,
                )
                path = root / "owner-plan.json"
                write_authorization_plan(path, plan)
                source_checks = []
                result = authorize_operator_reported_plan(
                    github, root, plan, approval_check=lambda _plan: None,
                    source_validator=lambda: source_checks.append("checked"),
                    subject_bytes=b"exact approval-ready adc bytes",
                )
                resumed = resume_authorization(github, path)
            self.assertEqual(result["evidence_type"], "PASES_OWNER_DECISION_V4")
            self.assertEqual(result["evidence_channel"], "operator_reported_cli_v1")
            self.assertEqual(source_checks, ["checked", "checked"])
            self.assertEqual(len(github.writes), 1)
            body = github.comments[82][0]["body"]
            self.assertIn("PASES_OWNER_DECISION_V4", body)
            self.assertEqual(resumed["status"], "AUTHORIZED")
            self.assertEqual(resumed["approval_scope_sha256"], plan["approval_scope_sha256"])

    def test_foreign_owner_decision_marker_blocks_operator_reported_write_before_post(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            details = {"publish_state": "approved"}
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD), \
                    patch("p_ases.owner_authorization._validate_ordinary_adc_authorization_subject"):
                plan = create_authorization_plan(
                    github, root, operation="ADC_APPROVE", subject_sha256=SUBJECT_SHA,
                    issue_number=82, target_issue_number=82, details=details,
                )
                github.comments[82] = [{
                    "id": 99,
                    "body": _decision_body_v4(plan, None),
                    "created_at": "2026-10-17T15:00:00Z",
                    "updated_at": "2026-10-17T15:00:00Z",
                    "user": {"id": OWNER_ID + 1, "login": "external-user", "type": "User"},
                    "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/99",
                    "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/82",
                    "html_url": f"https://github.com/{REPOSITORY}/issues/82#issuecomment-99",
                }]

                with self.assertRaisesRegex(OwnerAuthorizationError, "not the configured owner"):
                    authorize_operator_reported_plan(
                        github, root, plan, approval_check=lambda _plan: None, source_validator=lambda: None,
                        subject_bytes=b"exact approval-ready adc bytes",
                    )

            self.assertEqual(github.writes, [])

    def test_pr_merge_resume_reads_closed_issue_only_with_exact_attempt_and_merged_pr(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            pr_number = 82
            pr_head = "c" * 40
            pr_body = "Implementation delivery.\n\nCloses #82"
            pr_title = "Fix standard-host owner authorization"
            merge_details = {
                "target_issue_number": 82,
                "association_mode": "auto_close",
                "pr_body_sha256": hashlib.sha256(pr_body.encode()).hexdigest(),
                "pr_title_sha256": hashlib.sha256(pr_title.encode()).hexdigest(),
                "pr_commits_sha256": "1" * 64,
                "closing_issue_numbers": [82],
                "pr_base_ref": "main",
                "pr_base_sha40": "2" * 40,
                "merge_method": "merge",
                "final_delivery_sha256": "3" * 64,
                "final_delivery_subject_sha256": "4" * 64,
            }
            github.prs[pr_number] = {
                "number": pr_number, "state": "open", "merged": False, "draft": False,
                "head": {"sha": pr_head, "repo": {"full_name": REPOSITORY}},
                "base": {"ref": "main", "sha": "2" * 40,
                         "repo": {"full_name": REPOSITORY}},
                "title": pr_title, "body": pr_body,
            }
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD), \
                    patch("p_ases.owner_authorization._check_identity"), \
                    patch("p_ases.owner_authorization.ordinary_merge_details", return_value=merge_details):
                plan = create_authorization_plan(
                    github, root, operation="PR_MERGE", subject_sha256=SUBJECT_SHA,
                    issue_number=82, target_issue_number=82,
                    pr_number=pr_number, pr_head_sha40=pr_head, details=merge_details,
                )
            plan_path = root / "owner-plan.json"
            write_authorization_plan(plan_path, plan)
            decision_comment = github.create_issue_comment(82, _decision_body_v4(plan, None))
            github.issue_states[82] = "closed"
            github.prs[pr_number] = {
                **github.prs[pr_number], "state": "closed", "merged": True,
                "merge_commit_sha": "5" * 40,
                "merged_by": {"id": OWNER_ID, "type": "User"},
            }
            intent = {
                "schema": "PASES_PR_MERGE_ATTEMPT_V1",
                "plan_sha256": plan["plan_sha256"],
                "owner_decision_comment_id": decision_comment["id"],
                "target_issue_number": 82,
                "pr_number": pr_number,
                "head_sha40": pr_head,
                "merge_method": "merge",
                "source_head_sha40": PLAN_HEAD,
            }
            merge_attempt_path = root / ".p_ases" / "owner-authorization" / "merge-attempts" / f"{plan['plan_sha256']}.json"
            _create_merge_attempt(merge_attempt_path, intent, root=root)

            output = []
            args = SimpleNamespace(plan=plan_path, session=None, readiness=None)
            with patch("p_ases.cli._json", side_effect=output.append):
                status = _owner_authorization_resume_command(args, REPOSITORY, root, github)

            self.assertEqual(status, 0)
            self.assertEqual(output[0]["status"], "AUTHORIZED")
            self.assertEqual(output[0]["merge_status"], "MERGED_READBACK")
            self.assertEqual(output[0]["merge_readback"]["issue_state"], "closed")
            self.assertEqual(github.writes, [(82, decision_comment["body"])])

            for invalid_pr in (
                {**github.prs[pr_number], "head": {"sha": "e" * 40,
                    "repo": {"full_name": REPOSITORY}}},
                {**github.prs[pr_number], "merged_by": {"id": OWNER_ID + 1, "type": "User"}},
            ):
                with self.subTest(invalid_pr=invalid_pr):
                    github.prs[pr_number] = invalid_pr
                    output.clear()
                    with patch("p_ases.cli._json", side_effect=output.append):
                        status = _owner_authorization_resume_command(args, REPOSITORY, root, github)
                    self.assertEqual(status, 2)
                    self.assertEqual(output[0]["status"], "NOT_FOUND_OR_BLOCKED")
                    self.assertEqual(github.writes, [(82, decision_comment["body"])])

            merge_attempt_path.unlink()
            external_intent = root.parent / "external-merge-attempt.json"
            external_intent.write_bytes(json.dumps(
                intent, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
            ).encode() + b"\n")
            merge_attempt_path.symlink_to(external_intent)
            with self.assertRaisesRegex(OwnerAuthorizationError, "not a regular file"):
                _owner_authorization_resume_command(args, REPOSITORY, root, github)
            self.assertEqual(github.writes, [(82, decision_comment["body"])])

    def test_pr_merge_resume_does_not_accept_closed_issue_without_attempt_intent(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            github.issue_states[82] = "closed"
            plan = {
                "schema": "PASES_OWNER_AUTHORIZATION_PLAN_V2", "repository": REPOSITORY,
                "repository_id": REPOSITORY_ID, "owner_id": OWNER_ID, "issue_number": 82,
                "operation": "PR_MERGE", "subject_sha256": SUBJECT_SHA, "pr_number": 82,
                "pr_head_sha40": "c" * 40, "target_issue_number": 82,
                "source_head_sha40": PLAN_HEAD,
                "details": {
                    "target_issue_number": 82, "association_mode": "auto_close",
                    "pr_body_sha256": "1" * 64, "pr_title_sha256": "2" * 64,
                    "pr_commits_sha256": "3" * 64, "closing_issue_numbers": [82],
                    "pr_base_ref": "main", "pr_base_sha40": "4" * 40,
                    "merge_method": "merge", "final_delivery_sha256": "5" * 64,
                    "final_delivery_subject_sha256": "6" * 64,
                },
            }
            from p_ases.owner_authorization import _approval_scope_sha256, _canonical
            plan["approval_scope_sha256"] = _approval_scope_sha256(plan)
            plan["plan_sha256"] = hashlib.sha256(_canonical(plan)).hexdigest()
            plan_path = root / "owner-plan.json"
            write_authorization_plan(plan_path, plan)

            output = []
            args = SimpleNamespace(plan=plan_path, session=None, readiness=None)
            with patch("p_ases.cli._json", side_effect=output.append):
                status = _owner_authorization_resume_command(args, REPOSITORY, root, github)

            self.assertEqual(status, 2)
            self.assertEqual(output[0]["status"], "NOT_FOUND_OR_BLOCKED")

    def test_operator_reported_second_source_check_blocks_before_owner_decision_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD), \
                    patch("p_ases.owner_authorization._validate_ordinary_adc_authorization_subject"):
                plan = create_authorization_plan(
                    github, root, operation="ADC_APPROVE", subject_sha256=SUBJECT_SHA,
                    issue_number=82, target_issue_number=82, details={"publish_state": "approved"},
                )
                calls = 0

                def stale_second_read():
                    nonlocal calls
                    calls += 1
                    if calls == 2:
                        raise OwnerAuthorizationError("source changed before decision write")
                    return None

                with self.assertRaisesRegex(OwnerAuthorizationError, "source changed"):
                    authorize_operator_reported_plan(
                        github, root, plan, approval_check=lambda _plan: None, source_validator=stale_second_read,
                        subject_bytes=b"exact approval-ready adc bytes",
                    )
            self.assertEqual(github.writes, [])

    def test_legacy_v2_v3_paths_do_not_write_new_ordinary_adc_approve_operations(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD):
                plan = create_authorization_plan(
                    github, root, operation="ADC_APPROVE", subject_sha256=SUBJECT_SHA,
                    issue_number=82, target_issue_number=82, details={"publish_state": "approved"},
                )
                path = root / "owner-plan.json"
                write_authorization_plan(path, plan)
                grant = capture_direct_chat_confirmation(
                    plan, response="承認する", user_role="user", same_conversation=True,
                )
                with self.assertRaisesRegex(OwnerAuthorizationError, "requires the ordinary-Issue V4"):
                    authorize_plan(github, root, path, stdin=TTY())
                with self.assertRaisesRegex(OwnerAuthorizationError, "require the standard-host V4"):
                    authorize_chat_confirmed_plan(github, root, plan, grant)
            self.assertEqual(github.writes, [])

    def test_chat_grant_rejects_vague_response_and_untrusted_provenance(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD):
                plan = create_authorization_plan(
                    github, root, operation="ADC_SUPERSEDE", subject_sha256=SUBJECT_SHA,
                    details={"predecessor_comment_id": 41, "predecessor_sha256": "9" * 64,
                             "predecessor_byte_length": 1234, "predecessor_state": "approved"},
                )
                with self.assertRaisesRegex(OwnerAuthorizationError, "CHAT_CONFIRMATION_REQUIRED"):
                    capture_direct_chat_confirmation(
                        plan, response="続けて", user_role="user", same_conversation=True,
                    )
                with self.assertRaisesRegex(OwnerAuthorizationError, "CHAT_PROVENANCE_UNAVAILABLE"):
                    capture_direct_chat_confirmation(
                        plan, response="承認する", user_role="assistant", same_conversation=True,
                    )
            self.assertEqual(github.writes, [])

    def test_adc_chat_grant_requires_subject_bytes_and_live_source_revalidation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            details = {"predecessor_comment_id": 41, "predecessor_sha256": "9" * 64,
                       "predecessor_byte_length": 1234, "predecessor_state": "approved"}
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD):
                plan = create_authorization_plan(
                    github, root, operation="ADC_SUPERSEDE", subject_sha256=SUBJECT_SHA,
                    details=details,
                )
                grant = capture_direct_chat_confirmation(
                    plan, response="承認する", user_role="user", same_conversation=True,
                )
                with self.assertRaisesRegex(OwnerAuthorizationError, "exact approval-ready ADC bytes"):
                    authorize_chat_confirmed_plan(
                        github, root, plan, grant, source_validator=lambda: None,
                    )
            self.assertEqual(github.writes, [])

    def test_adc_chat_commit_rejects_draft_header_before_decision_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            candidate = (ROOT / "docs/contracts/issue-63-successor-adc-draft.md").read_bytes()
            predecessor = SimpleNamespace(pointer=SimpleNamespace(
                state="approved", comment_id=6244160653,
                sha256="f1cab9b9edca34d4e80c486642059881b62abd5d95b993999a52494494bafac8",
                byte_length=2048,
            ))
            details = {"predecessor_comment_id": predecessor.pointer.comment_id,
                       "predecessor_sha256": predecessor.pointer.sha256,
                       "predecessor_byte_length": predecessor.pointer.byte_length,
                       "predecessor_state": "approved"}
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD):
                plan = create_authorization_plan(
                    github, root, operation="ADC_SUPERSEDE",
                    subject_sha256=hashlib.sha256(candidate).hexdigest(), details=details,
                )
                grant = capture_direct_chat_confirmation(
                    plan, response="承認する", user_role="user", same_conversation=True,
                )
                with patch("p_ases.adc.verify_adc", return_value=predecessor):
                    with self.assertRaisesRegex(OwnerAuthorizationError, "approval-ready preflight failed"):
                        authorize_chat_confirmed_plan(
                            github, root, plan, grant, subject_bytes=candidate,
                            source_validator=lambda: None,
                        )
            self.assertEqual(github.writes, [])

    def test_non_tty_cloud_and_shared_token_are_zero_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = self.make_plan(root, FakeGitHub(), root)
            github = FakeGitHub()
            with patch.dict(os.environ, {}, clear=True):
                with self.assertRaisesRegex(OwnerAuthorizationError, "AUTH_TRANSPORT_UNAVAILABLE"):
                    authorize_plan(github, root, path, stdin=object())
                self.assertEqual(github.writes, [])
            with patch.dict(os.environ, {"CODEX_ENVIRONMENT_ID": "cloud-test"}, clear=True):
                with self.assertRaisesRegex(OwnerAuthorizationError, "AUTH_TRANSPORT_UNAVAILABLE"):
                    authorize_plan(github, root, path, stdin=TTY())
                self.assertEqual(github.writes, [])
            with patch.dict(os.environ, {"GH_TOKEN": "shared"}, clear=True):
                with self.assertRaisesRegex(OwnerAuthorizationError, "AUTH_TRANSPORT_UNAVAILABLE"):
                    authorize_plan(github, root, path, stdin=TTY())
                self.assertEqual(github.writes, [])

    def test_activation_setup_merge_plan_targets_issue_without_closing_it(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            head = "c" * 40
            payload = {"activation_issue_number": 57, "schema": "PASES_CONSUMER_ACTIVATION_SETUP_V2"}
            body = "<!-- PASES_CONSUMER_ACTIVATION_SETUP_V2\n" + json.dumps(
                payload, sort_keys=True, separators=(",", ":"),
            ) + "\n-->"
            github.prs[72] = {
                "number": 72, "state": "open", "draft": False, "body": body,
                "head": {"sha": head, "repo": {"full_name": REPOSITORY}},
                "base": {"repo": {"full_name": REPOSITORY}},
            }
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD):
                plan = create_authorization_plan(
                    github, root, operation="PR_MERGE", subject_sha256=SUBJECT_SHA,
                    target_issue_number=57, pr_number=72, pr_head_sha40=head,
                    details={"target_issue_number": 57},
                )
            self.assertEqual(plan["target_issue_number"], 57)

    def test_activation_setup_merge_plan_rejects_unbound_pr(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            github.prs[72] = {
                "number": 72, "state": "open", "draft": False, "body": "Closes #57",
                "head": {"sha": "c" * 40, "repo": {"full_name": REPOSITORY}},
                "base": {"repo": {"full_name": REPOSITORY}},
            }
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD):
                with self.assertRaisesRegex(OwnerAuthorizationError, "Activation Setup PR"):
                    create_authorization_plan(
                        github, root, operation="PR_MERGE", subject_sha256=SUBJECT_SHA,
                        target_issue_number=57, pr_number=72, pr_head_sha40="c" * 40,
                        details={"target_issue_number": 57},
                    )

    def test_merge_attempt_is_at_most_once_and_recovers_by_readback(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeMergeGitHub()
            details = issue63_deferred_merge_details(
                github, pr_number=64, pr_head_sha40="d" * 40,
            )
            plan = {"repository": REPOSITORY, "owner_id": OWNER_ID, "plan_sha256": "f" * 64, "source_head_sha40": PLAN_HEAD,
                    "target_issue_number": 63, "pr_number": 64, "pr_head_sha40": "d" * 40,
                    "details": details}
            decision = {"status": "AUTHORIZED", "operation": "PR_MERGE",
                        "evidence_type": "PASES_OWNER_DECISION_V3",
                        "evidence_channel": "chat_confirmed_gh_v1", "chat_signature": False,
                        "owner_decision_comment_id": 123}
            with patch("p_ases.cli._owner_merge_gate", return_value={"status": "READY"}):
                first = _perform_authorized_merge(object(), root, github, plan, decision)
                second = _perform_authorized_merge(object(), root, github, plan, decision)
            self.assertEqual(first["status"], "MERGED_AWAITING_ISSUE_COMPLETION")
            self.assertEqual(second["status"], "MERGED_AWAITING_ISSUE_COMPLETION")
            self.assertEqual(first["issue_state"], "open")
            self.assertEqual(github.calls, 1)

    def test_ordinary_merge_uses_bound_head_without_deferred_close_metadata(self):
        head = "d" * 40
        details = {
            "target_issue_number": 93, "association_mode": "auto_close",
            "pr_base_ref": "main", "pr_base_sha40": "a" * 40, "merge_method": "merge",
            "final_delivery_sha256": "b" * 64,
            "final_delivery_subject_sha256": hashlib.sha256(
                owner_module._canonical({"issue_number": 93})).hexdigest(),
        }
        plan = {"repository": REPOSITORY, "owner_id": OWNER_ID, "plan_sha256": "f" * 64,
                "source_head_sha40": PLAN_HEAD, "target_issue_number": 93, "pr_number": 94,
                "pr_head_sha40": head, "details": details}
        decision = {"status": "AUTHORIZED", "operation": "PR_MERGE",
                    "evidence_type": "PASES_OWNER_DECISION_V4",
                    "evidence_channel": "operator_reported_cli_v1", "chat_signature": False,
                    "owner_decision_comment_id": 123}
        github = SimpleNamespace(
            pull_request=Mock(return_value={"state": "open", "merged": False,
                                            "head": {"sha": head},
                                            "base": {"ref": "main", "sha": "a" * 40}}),
            merge_pull_request=Mock(),
        )
        gate = {"final_delivery_sha256": "b" * 64, "subject": {"issue_number": 93}}
        with tempfile.TemporaryDirectory() as temporary, \
                patch("p_ases.cli._owner_merge_gate", return_value=gate), \
                patch("p_ases.cli.ordinary_merge_details", return_value=details), \
                patch("p_ases.cli._merge_readback", return_value={"issue_state": "closed"}):
            first = _perform_authorized_merge(object(), Path(temporary), github, plan, decision)
            second = _perform_authorized_merge(object(), Path(temporary), github, plan, decision)
        self.assertEqual(first["status"], "MERGED")
        self.assertEqual(second["status"], "MERGED_READBACK")
        github.merge_pull_request.assert_called_once_with(94, head)

    def test_issue63_merge_preflight_rejects_auto_close_tokens_and_incomplete_metadata(self):
        cases = (
            ("commit", lambda github: github.commit_rows[0]["commit"].update({"message": "Fixes #63"}),
             "commit message contains an auto-close"),
            ("closing issue", lambda github: github.closing_issues.append(
                {"number": 63, "repository": REPOSITORY}), "will auto-close"),
            ("manual cross-reference", lambda github: github.cross_references.append(
                {"pr_number": 64, "repository": REPOSITORY, "will_close_target": True}),
             "auto-closing PR link"),
            ("incomplete GraphQL", lambda github: setattr(github, "issue_pull_request_cross_references",
                lambda _number: (_ for _ in ()).throw(GitHubError("incomplete timeline"))),
             "metadata could not be read completely"),
        )
        for name, mutate, message in cases:
            with self.subTest(name=name):
                github = FakeMergeGitHub()
                mutate(github)
                with self.assertRaisesRegex(OwnerAuthorizationError, message):
                    issue63_deferred_merge_details(github, pr_number=64, pr_head_sha40="d" * 40)

    def test_issue63_merge_preflight_rejects_github_closing_keyword_variants_in_commit_messages(self):
        for message in ("Fixes: #63", "Closes: #63", "Resolves puchinya/ai-agent-workflow#63"):
            with self.subTest(message=message):
                github = FakeMergeGitHub()
                github.commit_rows[0]["commit"]["message"] = message
                self.assertEqual(github.closing_issues, [])
                with self.assertRaisesRegex(OwnerAuthorizationError, "commit message contains an auto-close"):
                    issue63_deferred_merge_details(github, pr_number=64, pr_head_sha40="d" * 40)

    def test_github_closing_keyword_variants_block_before_any_merge_write(self):
        for message in ("Fixes: #63", "Closes: #63", "Resolves puchinya/ai-agent-workflow#63"):
            with self.subTest(message=message), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                github = FakeMergeGitHub()
                details = issue63_deferred_merge_details(
                    github, pr_number=64, pr_head_sha40="d" * 40,
                )
                github.commit_rows[0]["commit"]["message"] = message
                plan = {"repository": REPOSITORY, "owner_id": OWNER_ID, "plan_sha256": "a" * 64, "source_head_sha40": PLAN_HEAD,
                        "target_issue_number": 63, "pr_number": 64, "pr_head_sha40": "d" * 40,
                        "details": details}
                decision = {"status": "AUTHORIZED", "operation": "PR_MERGE",
                            "evidence_type": "PASES_OWNER_DECISION_V3",
                            "evidence_channel": "chat_confirmed_gh_v1", "chat_signature": False,
                            "owner_decision_comment_id": 123}
                self.assertEqual(github.closing_issues, [])
                with patch("p_ases.cli._owner_merge_gate", return_value={"status": "READY"}):
                    with self.assertRaisesRegex(OwnerAuthorizationError,
                                                "commit message contains an auto-close"):
                        _perform_authorized_merge(object(), root, github, plan, decision)
                self.assertEqual(github.calls, 0)

    def test_issue63_merged_readback_rejects_new_closing_keyword_variants(self):
        github = FakeMergeGitHub()
        details = issue63_deferred_merge_details(
            github, pr_number=64, pr_head_sha40="d" * 40,
        )
        github.pr.update({"state": "closed", "merged": True, "merge_commit_sha": "e" * 40,
                          "merged_by": {"id": OWNER_ID, "type": "User"}})
        github.commit_details = lambda _sha: {"message": "Resolves: #63"}
        plan = {"repository": REPOSITORY, "owner_id": OWNER_ID, "target_issue_number": 63, "pr_number": 64, "pr_head_sha40": "d" * 40,
                "details": details}
        with self.assertRaisesRegex(OwnerAuthorizationError, "merged PR commit message contains"):
            _merge_readback(github, plan)

    def test_issue63_merge_preflight_checks_pr_title_body_and_planned_merge_message(self):
        github = FakeMergeGitHub()
        github.pr["title"] = "Resolves: #63"
        with self.assertRaisesRegex(OwnerAuthorizationError, "PR title .* auto-close reference"):
            issue63_deferred_merge_details(github, pr_number=64, pr_head_sha40="d" * 40)

        github = FakeMergeGitHub()
        github.pr["body"] += "\n\nCloses: #63"
        with self.assertRaisesRegex(OwnerAuthorizationError,
                                    "Issue #63 deferred-close association is invalid"):
            issue63_deferred_merge_details(github, pr_number=64, pr_head_sha40="d" * 40)

        github = FakeMergeGitHub()
        with patch("p_ases.owner_authorization.ISSUE63_MERGE_COMMIT_MESSAGE",
                   "Resolves puchinya/ai-agent-workflow#63"):
            with self.assertRaisesRegex(OwnerAuthorizationError, "planned merge metadata contains an auto-close"):
                issue63_deferred_merge_details(github, pr_number=64, pr_head_sha40="d" * 40)

    def test_issue63_refs_only_pr_remains_safe_without_github_closing_references(self):
        github = FakeMergeGitHub()
        details = issue63_deferred_merge_details(github, pr_number=64, pr_head_sha40="d" * 40)
        self.assertEqual(github.pr["body"], "Implementation delivery.\n\nRefs #63")
        self.assertEqual(github.closing_issues, [])
        self.assertEqual(details["association_mode"], "deferred_close")
        self.assertEqual(details["closing_issue_numbers"], [])
        self.assertIs(details["issue_auto_close_link"], False)

    def test_issue63_merge_preflight_requires_the_existing_pr64(self):
        with self.assertRaisesRegex(OwnerAuthorizationError, "bound only to PR #64"):
            issue63_deferred_merge_details(FakeMergeGitHub(), pr_number=65, pr_head_sha40="d" * 40)

    def test_issue63_merge_authorization_plan_rejects_other_pr_number(self):
        with self.assertRaisesRegex(OwnerAuthorizationError, "existing PR #64"):
            create_authorization_plan(
                FakeGitHub(), Path("."), operation="PR_MERGE", subject_sha256=SUBJECT_SHA,
                target_issue_number=63, pr_number=65, pr_head_sha40="d" * 40,
            )

    def test_ordinary_user_review_plan_checks_pr_identity_without_merge_association(self):
        github = FakeGitHub()
        github.prs[90] = {
            "number": 90, "state": "open", "merged": False, "draft": False,
            "head": {"sha": "d" * 40, "repo": {"full_name": REPOSITORY}},
            "base": {"repo": {"full_name": REPOSITORY}},
        }
        details = {
            "review_session_sha256": "1" * 64, "readiness_sha256": "2" * 64,
            "adc_sha256": "3" * 64, "pr_head_sha40": "d" * 40,
            "feedback_sha256": "4" * 64,
        }
        with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD), \
                    patch("p_ases.owner_authorization.ReadOnlyGitHub", return_value=github), \
                    patch("p_ases.owner_authorization._validate_user_review_subject"):
            plan = create_authorization_plan(
                github, Path("."), operation="USER_REVIEW", subject_sha256="5" * 64,
                issue_number=82, target_issue_number=82, pr_number=90,
                pr_head_sha40="d" * 40, details=details,
            )
        self.assertEqual(plan["issue_number"], 82)
        self.assertEqual(plan["target_issue_number"], 82)

    def test_adc_local_commit_dispatches_exact_publication_then_phase_rebaseline(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "successor.md"
            source.write_bytes(b"exact successor bytes\n")
            contract = SimpleNamespace(sha256=hashlib.sha256(source.read_bytes()).hexdigest())
            previous = SimpleNamespace(pointer=SimpleNamespace(
                state="approved", comment_id=12, sha256="b" * 64, byte_length=1200))
            published_pointer = SimpleNamespace(state="approved", comment_id=13,
                                                 sha256=contract.sha256)
            published = SimpleNamespace(pointer=published_pointer,
                                        contract=SimpleNamespace(content=source.read_bytes()))
            verified_decision = SimpleNamespace(
                comment_id=123,
                decision=SimpleNamespace(schema="PASES_OWNER_DECISION_V3",
                                         evidence_channel="chat_confirmed_gh_v1"),
            )
            plan = {"owner_id": OWNER_ID, "repository_id": REPOSITORY_ID, "issue_number": 63, "subject_sha256": contract.sha256, "plan_sha256": "a" * 64,
                    "approval_scope_sha256": "d" * 64,
                    "details": {"predecessor_comment_id": 12, "predecessor_sha256": "b" * 64,
                                "predecessor_byte_length": 1200, "predecessor_state": "approved"}}
            decision = {"owner_decision_comment_id": 123}
            args = SimpleNamespace(subject_file=source)
            with patch("p_ases.cli.parse_adc", return_value=contract), \
                    patch("p_ases.cli.validate_approval_ready_adc", return_value=contract) as preflight, \
                    patch("p_ases.cli.read_verified_owner_decision", return_value=verified_decision), \
                    patch("p_ases.cli.verify_adc", side_effect=[previous, published]), \
                    patch("p_ases.cli.publish_adc", return_value=published_pointer) as publish, \
                    patch("p_ases.cli.restart_issue_phase", side_effect=AssertionError(
                        "ADC publication must not advance a Phase")) as rebaseline:
                result = _publish_owner_approved_adc(args, REPOSITORY, FakeGitHub(), plan, decision)
            self.assertEqual(result["status"], "PUBLISHED")
            self.assertNotIn("phase_rebaseline", result)
            self.assertEqual(publish.call_args.kwargs["state"], "approved")
            self.assertIs(publish.call_args.kwargs["expected_current"], previous.pointer)
            preflight.assert_called_once_with(
                source.read_bytes(), REPOSITORY, 63,
                current_pointer=previous.pointer, check_current_pointer=True,
            )
            rebaseline.assert_not_called()

    def test_ordinary_issue_v3_adc_repair_publication_uses_the_exact_observation(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "successor.md"
            source.write_bytes(b"exact ordinary successor bytes\n")
            contract = SimpleNamespace(sha256=hashlib.sha256(source.read_bytes()).hexdigest())
            previous_pointer = SimpleNamespace(
                state="approved", comment_id=212, sha256="b" * 64, byte_length=1200,
            )
            repair = {
                "schema": "PASES_ADC_SUPERSEDE_REPAIR_OBSERVATION_V1",
                "status": "MISSING", "pointer_record_comment_id": 213,
                "pointer_record_body_sha256": "c" * 64,
                "adc_comment_created_at": None, "adc_comment_updated_at": None,
                "adc_comment_author_id": None, "adc_comment_body_sha256": None,
                "adc_comment_byte_length": None,
            }
            published_pointer = SimpleNamespace(
                state="approved", comment_id=214, sha256=contract.sha256,
            )
            published = SimpleNamespace(
                pointer=published_pointer,
                contract=SimpleNamespace(content=source.read_bytes()),
            )
            verified_decision = SimpleNamespace(
                comment_id=123,
                decision=SimpleNamespace(schema="PASES_OWNER_DECISION_V3",
                                         evidence_channel="chat_confirmed_gh_v1"),
            )
            plan = {
                "owner_id": OWNER_ID, "repository_id": REPOSITORY_ID,
                "issue_number": 128, "subject_sha256": contract.sha256,
                "plan_sha256": "a" * 64, "approval_scope_sha256": "d" * 64,
                "details": {
                    "predecessor_comment_id": previous_pointer.comment_id,
                    "predecessor_sha256": previous_pointer.sha256,
                    "predecessor_byte_length": previous_pointer.byte_length,
                    "predecessor_state": "approved", "predecessor_repair": repair,
                },
            }
            decision = {"owner_decision_comment_id": 123}
            args = SimpleNamespace(subject_file=source)
            with patch("p_ases.cli.parse_adc", return_value=contract), \
                    patch("p_ases.cli.read_verified_owner_decision", return_value=verified_decision), \
                    patch("p_ases.cli.inspect_adc_supersede_repair",
                          return_value=(previous_pointer, repair)) as inspect, \
                    patch("p_ases.cli.validate_approval_ready_adc", return_value=contract) as validate, \
                    patch("p_ases.cli.publish_adc", return_value=published_pointer) as publish, \
                    patch("p_ases.cli.verify_adc", return_value=published):
                result = _publish_owner_approved_adc(args, REPOSITORY, FakeGitHub(), plan, decision)
            self.assertEqual(result["status"], "PUBLISHED")
            inspect.assert_called_once()
            validate.assert_called_once_with(
                source.read_bytes(), REPOSITORY, 128,
                current_pointer=previous_pointer, check_current_pointer=True,
            )
            self.assertIs(publish.call_args.kwargs["expected_current"], previous_pointer)
            self.assertEqual(publish.call_args.kwargs["repair_predecessor"], repair)

    def test_ordinary_adc_approve_uses_v4_and_existing_pointer_writer(self):
        class ConsumerGitHub(FakeGitHub):
            repo = "example/consumer"

            def repository_metadata(self):
                return {"id": 123, "full_name": self.repo, "owner": {"id": 456, "type": "User"}}

        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "candidate.md"
            source.write_bytes(b"exact approved ordinary ADC bytes\n")
            subject_sha256 = hashlib.sha256(source.read_bytes()).hexdigest()
            contract = SimpleNamespace(sha256=subject_sha256)
            pointer = SimpleNamespace(state="approved", comment_id=222, sha256=subject_sha256,
                                      byte_length=len(source.read_bytes()))
            published = SimpleNamespace(pointer=pointer,
                                        contract=SimpleNamespace(content=source.read_bytes()))
            verified_decision = SimpleNamespace(
                comment_id=111,
                decision=SimpleNamespace(schema="PASES_OWNER_DECISION_V4",
                                         evidence_channel="operator_reported_cli_v1"),
            )
            plan = {
                "operation": "ADC_APPROVE", "issue_number": 82, "target_issue_number": 82,
                "repository": "example/consumer", "repository_id": 123, "owner_id": 456,
                "subject_sha256": subject_sha256, "plan_sha256": "a" * 64,
                "approval_scope_sha256": "d" * 64, "details": {"publish_state": "approved"},
            }
            decision = {
                "owner_decision_comment_id": 111, "evidence_type": "PASES_OWNER_DECISION_V4",
                "evidence_channel": "operator_reported_cli_v1",
            }
            args = SimpleNamespace(subject_file=source)
            with patch("p_ases.cli.parse_adc", return_value=contract), \
                    patch("p_ases.cli.read_verified_owner_decision", return_value=verified_decision) as read_decision, \
                    patch("p_ases.cli.verify_adc", side_effect=[ADCError(
                        "Issue has no Agent Development Contract pointer"), published]), \
                    patch("p_ases.cli.publish_adc", return_value=pointer) as publish:
                result = _publish_owner_approved_ordinary_adc(
                    args, "example/consumer", ConsumerGitHub(), plan, decision, subject_bytes=source.read_bytes(),
                )
            self.assertEqual(result["status"], "PUBLISHED")
            self.assertEqual(result["operation"], "ADC_APPROVE")
            self.assertEqual(result["adc_sha256"], subject_sha256)
            self.assertEqual(read_decision.call_args.kwargs["expected_schema"], "PASES_OWNER_DECISION_V4")
            self.assertIsNone(publish.call_args.kwargs["expected_current"])
            self.assertFalse(publish.call_args.kwargs["supersede"])
            self.assertTrue(publish.call_args.kwargs["explicitly_approved"])

    def test_ordinary_adc_supersede_binds_exact_predecessor_before_publication(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "successor.md"
            source.write_bytes(b"exact successor ADC bytes\n")
            subject_sha256 = hashlib.sha256(source.read_bytes()).hexdigest()
            contract = SimpleNamespace(sha256=subject_sha256)
            previous_pointer = SimpleNamespace(
                state="approved", comment_id=221, sha256="b" * 64, byte_length=1200,
            )
            previous = SimpleNamespace(pointer=previous_pointer)
            published_pointer = SimpleNamespace(
                state="approved", comment_id=222, sha256=subject_sha256,
            )
            published = SimpleNamespace(
                pointer=published_pointer, contract=SimpleNamespace(content=source.read_bytes()),
            )
            verified_decision = SimpleNamespace(
                comment_id=111,
                decision=SimpleNamespace(schema="PASES_OWNER_DECISION_V4",
                                         evidence_channel="operator_reported_cli_v1"),
            )
            predecessor = {
                "predecessor_comment_id": previous_pointer.comment_id,
                "predecessor_sha256": previous_pointer.sha256,
                "predecessor_byte_length": previous_pointer.byte_length,
                "predecessor_state": previous_pointer.state,
            }
            plan = {
                "operation": "ADC_SUPERSEDE", "issue_number": 82, "target_issue_number": 82,
                "repository": REPOSITORY, "repository_id": REPOSITORY_ID, "owner_id": OWNER_ID,
                "subject_sha256": subject_sha256, "plan_sha256": "a" * 64,
                "approval_scope_sha256": "d" * 64, "details": predecessor,
            }
            decision = {
                "owner_decision_comment_id": 111, "evidence_type": "PASES_OWNER_DECISION_V4",
                "evidence_channel": "operator_reported_cli_v1",
            }
            args = SimpleNamespace(subject_file=source)
            with patch("p_ases.cli.parse_adc", return_value=contract), \
                    patch("p_ases.cli.read_verified_owner_decision", return_value=verified_decision), \
                    patch("p_ases.cli.verify_adc", side_effect=[previous, published]), \
                    patch("p_ases.cli.publish_adc", return_value=published_pointer) as publish:
                result = _publish_owner_approved_ordinary_adc(
                    args, REPOSITORY, FakeGitHub(), plan, decision, subject_bytes=source.read_bytes(),
                )
            self.assertEqual(result["status"], "PUBLISHED")
            self.assertEqual(result["operation"], "ADC_SUPERSEDE")
            self.assertIs(publish.call_args.kwargs["expected_current"], previous_pointer)
            self.assertTrue(publish.call_args.kwargs["supersede"])

    def test_adc_supersede_repair_plan_accepts_ordinary_issues_and_excludes_special_targets(self):
        repair = {
            "schema": "PASES_ADC_SUPERSEDE_REPAIR_OBSERVATION_V1",
            "status": "BODY_MISMATCH",
            "pointer_record_comment_id": 222,
            "pointer_record_body_sha256": "c" * 64,
            "adc_comment_created_at": "2026-12-01T00:00:00Z",
            "adc_comment_updated_at": "2026-12-02T00:00:00Z",
            "adc_comment_author_id": 3744776,
            "adc_comment_body_sha256": "d" * 64,
            "adc_comment_byte_length": 123,
        }
        details = {
            "predecessor_comment_id": 221,
            "predecessor_sha256": "b" * 64,
            "predecessor_byte_length": 1200,
            "predecessor_state": "approved",
            "predecessor_repair": repair,
        }
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD):
                for issue_number in (71, 128):
                    plan = create_authorization_plan(
                        github, root, operation="ADC_SUPERSEDE", subject_sha256=SUBJECT_SHA,
                        issue_number=issue_number, target_issue_number=issue_number, details=details,
                    )
                    self.assertEqual(owner_module._validate_plan(plan), plan)
                for issue_number in (26, 57, 63):
                    with self.subTest(issue=issue_number), self.assertRaises(OwnerAuthorizationError):
                        create_authorization_plan(
                            github, root, operation="ADC_SUPERSEDE", subject_sha256=SUBJECT_SHA,
                            issue_number=issue_number, target_issue_number=issue_number, details=details,
                        )

    def test_issue71_adc_supersede_plan_command_records_exact_repair_observation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "successor.md"
            source.write_bytes(CONTRACT_SUMMARY.encode("utf-8"))
            (root / ".gitignore").write_text(".p_ases/\n", encoding="utf-8")
            for command in (
                ["git", "init", "-b", "issues/71"],
                ["git", "add", "."],
                ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "commit", "-m", "owner plan fixture"],
            ):
                subprocess.run(command, cwd=root, check=True, capture_output=True)
            source_head = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=root, check=True,
                capture_output=True, text=True,
            ).stdout.strip()
            output = root / "owner-plan.json"
            subject_sha256 = hashlib.sha256(source.read_bytes()).hexdigest()
            preflight = {
                "schema": "PASES_ADC_SCOPE_PREFLIGHT_V1",
                "status": "PASS",
                "candidate_sha256": subject_sha256,
                "source_head_sha40": source_head,
                "report_sha256": "e" * 64,
            }
            pointer = SimpleNamespace(
                state="approved", comment_id=221, sha256="b" * 64, byte_length=1200,
            )
            repair = {
                "schema": "PASES_ADC_SUPERSEDE_REPAIR_OBSERVATION_V1",
                "status": "MISSING", "pointer_record_comment_id": 222,
                "pointer_record_body_sha256": "c" * 64,
                "adc_comment_created_at": None, "adc_comment_updated_at": None,
                "adc_comment_author_id": None, "adc_comment_body_sha256": None,
                "adc_comment_byte_length": None,
            }
            args = SimpleNamespace(
                operation="ADC_SUPERSEDE", target_issue=71, subject_file=source,
                ruleset_plan=None, output=output, pr=None, head=None,
            )
            github = FakeGitHub()
            shown = github.create_issue_comment(71, PROPOSAL_HEADER + CONTRACT_SUMMARY)["id"]
            with patch("p_ases.cli.parse_adc", return_value=SimpleNamespace(sha256=subject_sha256)), \
                    patch("p_ases.cli.verify_adc", side_effect=ADCError("pointer body mismatch")), \
                    patch("p_ases.cli.inspect_adc_supersede_repair", return_value=(pointer, repair)) as inspect, \
                    patch("p_ases.cli.validate_approval_ready_adc"), \
                    patch("p_ases.cli.candidate_preflight", return_value=preflight) as preflight_call, \
                    patch("p_ases.cli.write_authorization_plan") as write_plan:
                result = _owner_authorization_plan_command(args, REPOSITORY, root, github)
            plan = write_plan.call_args.args[1]
            self.assertEqual(result, 0)
            self.assertEqual(plan["target_issue_number"], 71)
            self.assertEqual(shown, plan["details"]["proposal_comment_id"])
            self.assertEqual(plan["details"]["predecessor_repair"], repair)
            self.assertEqual(plan["details"]["preflight_source_head_sha40"], source_head)
            preflight_call.assert_called_once_with(root, source.read_bytes(), REPOSITORY, 71)
            inspect.assert_called_once_with(github, 71)

            args.target_issue, args.attach_contract = 128, True
            with patch("p_ases.cli.parse_adc", return_value=SimpleNamespace(sha256=subject_sha256)), \
                    patch("p_ases.cli.verify_adc", side_effect=ADCError("pointer body mismatch")), \
                    patch("p_ases.cli.inspect_adc_supersede_repair", return_value=(pointer, repair)) as other_inspect, \
                    patch("p_ases.cli.validate_approval_ready_adc"), \
                    patch("p_ases.cli.candidate_preflight", return_value=preflight) as other_preflight, \
                    patch("p_ases.cli.write_authorization_plan") as other_write_plan:
                result = _owner_authorization_plan_command(args, REPOSITORY, root, github)
            other_plan = other_write_plan.call_args.args[1]
            self.assertEqual(result, 0)
            self.assertEqual(other_plan["target_issue_number"], 128)
            self.assertNotIn("proposal_comment_id", other_plan["details"])
            self.assertEqual(other_plan["details"]["predecessor_repair"], repair)
            self.assertEqual(other_plan["details"]["preflight_source_head_sha40"], source_head)
            other_preflight.assert_called_once_with(root, source.read_bytes(), REPOSITORY, 128)
            other_inspect.assert_called_once_with(github, 128)

    def test_issue71_adc_supersede_publication_rechecks_exact_repair_observation(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "successor.md"
            source.write_bytes(b"exact repair successor ADC bytes\n")
            subject_sha256 = hashlib.sha256(source.read_bytes()).hexdigest()
            contract = SimpleNamespace(sha256=subject_sha256)
            previous_pointer = SimpleNamespace(
                state="approved", comment_id=221, sha256="b" * 64, byte_length=1200,
            )
            repair = {
                "schema": "PASES_ADC_SUPERSEDE_REPAIR_OBSERVATION_V1",
                "status": "MISSING",
                "pointer_record_comment_id": 222,
                "pointer_record_body_sha256": "c" * 64,
                "adc_comment_created_at": None,
                "adc_comment_updated_at": None,
                "adc_comment_author_id": None,
                "adc_comment_body_sha256": None,
                "adc_comment_byte_length": None,
            }
            predecessor = {
                "predecessor_comment_id": previous_pointer.comment_id,
                "predecessor_sha256": previous_pointer.sha256,
                "predecessor_byte_length": previous_pointer.byte_length,
                "predecessor_state": previous_pointer.state,
                "predecessor_repair": repair,
            }
            published_pointer = SimpleNamespace(
                state="approved", comment_id=223, sha256=subject_sha256,
            )
            published = SimpleNamespace(
                pointer=published_pointer, contract=SimpleNamespace(content=source.read_bytes()),
            )
            verified_decision = SimpleNamespace(
                comment_id=111,
                decision=SimpleNamespace(schema="PASES_OWNER_DECISION_V4",
                                         evidence_channel="operator_reported_cli_v1"),
            )
            plan = {
                "operation": "ADC_SUPERSEDE", "issue_number": 128, "target_issue_number": 128,
                "repository": REPOSITORY, "repository_id": REPOSITORY_ID, "owner_id": OWNER_ID,
                "subject_sha256": subject_sha256, "plan_sha256": "a" * 64,
                "approval_scope_sha256": "d" * 64, "details": predecessor,
            }
            decision = {
                "owner_decision_comment_id": 111, "evidence_type": "PASES_OWNER_DECISION_V4",
                "evidence_channel": "operator_reported_cli_v1",
            }
            args = SimpleNamespace(subject_file=source)
            with patch("p_ases.cli.parse_adc", return_value=contract), \
                    patch("p_ases.cli.read_verified_owner_decision", return_value=verified_decision), \
                    patch("p_ases.cli.inspect_adc_supersede_repair",
                          return_value=(previous_pointer, repair)), \
                    patch("p_ases.cli.publish_adc", return_value=published_pointer) as publish, \
                    patch("p_ases.cli.verify_adc", return_value=published):
                result = _publish_owner_approved_ordinary_adc(
                    args, REPOSITORY, FakeGitHub(), plan, decision, subject_bytes=source.read_bytes(),
                )
            self.assertEqual(result["status"], "PUBLISHED")
            self.assertIs(publish.call_args.kwargs["expected_current"], previous_pointer)
            self.assertEqual(publish.call_args.kwargs["repair_predecessor"], repair)

            drifted = {**repair, "pointer_record_body_sha256": "e" * 64}
            with patch("p_ases.cli.parse_adc", return_value=contract), \
                    patch("p_ases.cli.read_verified_owner_decision", return_value=verified_decision), \
                    patch("p_ases.cli.inspect_adc_supersede_repair",
                          return_value=(previous_pointer, drifted)), \
                    patch("p_ases.cli.publish_adc") as rejected_publish:
                with self.assertRaisesRegex(OwnerAuthorizationError, "observation differs"):
                    _publish_owner_approved_ordinary_adc(
                        args, REPOSITORY, FakeGitHub(), plan, decision,
                        subject_bytes=source.read_bytes(),
                    )
            rejected_publish.assert_not_called()

    def test_lost_merge_response_never_retries_while_pr_remains_open(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeMergeGitHub(lose_response=True)
            details = issue63_deferred_merge_details(
                github, pr_number=64, pr_head_sha40="d" * 40,
            )
            plan = {"plan_sha256": "a" * 64, "source_head_sha40": PLAN_HEAD,
                    "repository": REPOSITORY,
                    "target_issue_number": 63, "pr_number": 64, "pr_head_sha40": "d" * 40,
                    "details": details}
            decision = {"status": "AUTHORIZED", "operation": "PR_MERGE",
                        "evidence_type": "PASES_OWNER_DECISION_V3",
                        "evidence_channel": "chat_confirmed_gh_v1", "chat_signature": False,
                        "owner_decision_comment_id": 123}
            with patch("p_ases.cli._owner_merge_gate", return_value={"status": "READY"}):
                with self.assertRaisesRegex(OwnerAuthorizationError, "no retry was attempted"):
                    _perform_authorized_merge(object(), root, github, plan, decision)
                with self.assertRaisesRegex(OwnerAuthorizationError, "read-only recovery only"):
                    _perform_authorized_merge(object(), root, github, plan, decision)
            self.assertEqual(github.calls, 1)

    def test_merge_attempt_claim_is_exclusive_for_concurrent_invocations(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / ".p_ases" / "owner-authorization" / "merge-attempts" / ("a" * 64 + ".json")
            payload = {"plan_sha256": "a" * 64, "pr_number": 64, "head_sha40": "d" * 40}
            _create_merge_attempt(path, payload, root=root)
            with self.assertRaisesRegex(OwnerAuthorizationError, "another invocation"):
                _create_merge_attempt(path, payload, root=root)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), payload)

    def test_setup_pr_preflight_requires_policy_checks_and_independent_review(self):
        class SetupGitHub:
            repo = REPOSITORY

            def __init__(self):
                now = datetime.now(timezone.utc)
                self.created = (now - timedelta(minutes=2)).isoformat().replace("+00:00", "Z")
                self.completed = (now - timedelta(minutes=1)).isoformat().replace("+00:00", "Z")
                self.head = "1" * 40
                self.base = "2" * 40
                self.payload = {"activation_issue_number": 57, "schema": "PASES_CONSUMER_ACTIVATION_SETUP_V2",
                                "adc_comment_id": 17, "adc_sha256": "a" * 64, "adc_state": "approved",
                                "activation_profile_sha256": hashlib.sha256(b"profile").hexdigest(),
                                "predecessor_record_id": None,
                                "required_checks": [{"context": "ci", "integration_id": 15368}],
                                "review_mode": "solo_owner", "ruleset_id": 4,
                                "ruleset_applied_record_id": 18, "branch_policy_sha256": "c" * 64,
                                "setup_branch": "pases/consumer-activation-57-v2", "schema": "PASES_CONSUMER_ACTIVATION_SETUP_V2"}
                self.pr = {
                    "number": 72, "state": "open", "merged": False, "draft": False, "mergeable": True,
                    "body": "setup", "user": {"id": OWNER_ID, "type": "User"},
                    "head": {"sha": self.head, "ref": self.payload["setup_branch"],
                             "repo": {"id": REPOSITORY_ID, "full_name": REPOSITORY}},
                    "base": {"sha": self.base, "ref": "main",
                             "repo": {"id": REPOSITORY_ID, "full_name": REPOSITORY}},
                }

            def repository_metadata(self):
                return {"id": REPOSITORY_ID, "full_name": REPOSITORY,
                        "default_branch": "main", "owner": {"id": OWNER_ID, "type": "User"}}

            def pull_request(self, number):
                self.assert_number(number)
                return self.pr

            def assert_number(self, number):
                if number != 72:
                    raise AssertionError("wrong PR number")

            def pull_request_files(self, number):
                self.assert_number(number)
                return [{"filename": ".agent/project.json"}]

            def branch(self, _name):
                return {"commit": {"sha": self.base}}

            def issue(self, number):
                if number != 57:
                    raise AssertionError("wrong Activation Issue")
                return {"number": 57, "state": "open", "pull_request": None,
                        "body": "<!-- PASES_CONSUMER_ACTIVATION_ISSUE_V1 -->",
                        "repository_url": f"https://api.github.com/repos/{REPOSITORY}"}

            def regular_content_at_ref(self, _path, _ref):
                return b"profile"

            def check_runs_for_ref(self, sha):
                return [{"id": 7, "name": "ci", "head_sha": sha,
                         "created_at": self.created, "completed_at": self.completed,
                         "status": "completed", "conclusion": "success", "app": {"id": 15368}}]

            def pull_review_decision(self, number):
                self.assert_number(number)
                return {"state": "OPEN", "headRefOid": self.head, "reviewDecision": "APPROVED"}

            def pull_reviews(self, number):
                self.assert_number(number)
                return [{"id": 19, "state": "APPROVED", "commit_id": self.head,
                         "user": {"id": OWNER_ID + 1, "type": "User"}}]

            def pull_review_threads(self, number):
                self.assert_number(number)
                return []

        github = SetupGitHub()
        admin = SimpleNamespace(repo=REPOSITORY)
        verified_adc = SimpleNamespace(pointer=SimpleNamespace(
            comment_id=17, sha256="a" * 64, state="approved",
        ), contract=SimpleNamespace(content=b"adc"))
        policy_read = Mock(return_value={
            "ruleset_id": 4, "applied_record_id": 18, "effective_policy_sha256": "c" * 64,
        })
        with patch("p_ases.consumer_activation._decode", side_effect=lambda *_a, **_k: github.payload), \
                patch("p_ases.consumer_activation._check_setup_pr", return_value=github.pr), \
                patch("p_ases.consumer_activation.read_consumer_activation_history", return_value=[]), \
                patch("p_ases.consumer_activation.verify_adc_generation",
                      side_effect=AssertionError("current setup preflight traversed ADC history")), \
                patch("p_ases.consumer_activation.verify_adc", return_value=verified_adc), \
                patch("p_ases.consumer_activation._validate_profile_bytes",
                      return_value=({"final_delivery": {"review_mode": "solo_owner"}}, (("ci", 15368),))), \
                patch("p_ases.consumer_activation.require_local_activation_execution"), \
                patch("p_ases.consumer_activation.require_isolated_device_admin_client"), \
                patch("p_ases.consumer_activation.read_verified_managed_policy", policy_read):
            result = verify_setup_pr_ready_to_merge(github, 72, policy_github=admin)
        self.assertEqual(result["status"], "READY")
        self.assertEqual(result["reviewer_ids"], [OWNER_ID + 1])
        self.assertEqual(policy_read.call_count, 2)
        self.assertTrue(all(call.args[0] is admin for call in policy_read.call_args_list))

        with patch("p_ases.consumer_activation.require_local_activation_execution"), \
                self.assertRaisesRegex(ConsumerActivationError, "ADMIN_DEVICE_AUTH_REQUIRED"):
            verify_setup_pr_ready_to_merge(github, 72)

        for name, policy_result, message in (
            ("403", RulesetManagementError("403 Resource not accessible by integration"), "403"),
            ("stale", {"ruleset_id": 4, "applied_record_id": 18,
                        "effective_policy_sha256": "d" * 64}, "policy binding is stale"),
        ):
            with self.subTest(policy_failure=name), \
                    patch("p_ases.consumer_activation._decode", side_effect=lambda *_a, **_k: github.payload), \
                    patch("p_ases.consumer_activation._check_setup_pr", return_value=github.pr), \
                    patch("p_ases.consumer_activation.read_consumer_activation_history", return_value=[]), \
                    patch("p_ases.consumer_activation.verify_adc_generation",
                      side_effect=AssertionError("current setup preflight traversed ADC history")), \
                    patch("p_ases.consumer_activation.verify_adc", return_value=verified_adc), \
                    patch("p_ases.consumer_activation._validate_profile_bytes",
                          return_value=({"final_delivery": {"review_mode": "solo_owner"}}, (("ci", 15368),))), \
                    patch("p_ases.consumer_activation.require_local_activation_execution"), \
                    patch("p_ases.consumer_activation.require_isolated_device_admin_client"), \
                    patch("p_ases.consumer_activation.read_verified_managed_policy",
                          side_effect=policy_result if isinstance(policy_result, Exception) else None,
                          return_value=None if isinstance(policy_result, Exception) else policy_result):
                with self.assertRaisesRegex(ConsumerActivationError, message):
                    verify_setup_pr_ready_to_merge(github, 72, policy_github=admin)

        github.pull_reviews = lambda _number: []
        with patch("p_ases.consumer_activation._decode", side_effect=lambda *_a, **_k: github.payload), \
                patch("p_ases.consumer_activation._check_setup_pr", return_value=github.pr), \
                patch("p_ases.consumer_activation.read_consumer_activation_history", return_value=[]), \
                patch("p_ases.consumer_activation.verify_adc_generation",
                      side_effect=AssertionError("current setup preflight traversed ADC history")), \
                patch("p_ases.consumer_activation.verify_adc", return_value=verified_adc), \
                patch("p_ases.consumer_activation._validate_profile_bytes",
                      return_value=({"final_delivery": {"review_mode": "solo_owner"}}, (("ci", 15368),))), \
                patch("p_ases.consumer_activation.require_local_activation_execution"), \
                patch("p_ases.consumer_activation.require_isolated_device_admin_client"), \
                patch("p_ases.consumer_activation.read_verified_managed_policy", return_value={
                    "ruleset_id": 4, "applied_record_id": 18, "effective_policy_sha256": "c" * 64,
                }):
            with self.assertRaisesRegex(ValueError, "independent human approval"):
                verify_setup_pr_ready_to_merge(github, 72, policy_github=admin)

    def test_setup_pr_merge_uses_admin_only_for_policy_and_ordinary_client_for_merge(self):
        head = "c" * 40
        ordinary = SimpleNamespace(
            repo=REPOSITORY,
            pull_request=Mock(return_value={"state": "open", "merged": False,
                                            "head": {"sha": head}}),
            merge_pull_request=Mock(),
        )
        admin = SimpleNamespace(repo=REPOSITORY)
        plan = {"plan_sha256": "f" * 64, "source_head_sha40": PLAN_HEAD,
                "repository": REPOSITORY,
                "target_issue_number": 57, "pr_number": 72, "pr_head_sha40": head,
                "details": {"target_issue_number": 57}}
        decision = {"status": "AUTHORIZED", "operation": "PR_MERGE",
                    "evidence_type": "PASES_OWNER_DECISION_V3",
                    "evidence_channel": "chat_confirmed_gh_v1", "chat_signature": False,
                    "owner_decision_comment_id": 123}
        with tempfile.TemporaryDirectory() as temporary, \
                patch("p_ases.cli.temporary_admin_client", return_value=contextlib.nullcontext(admin)) as open_admin, \
                patch("p_ases.cli.verify_setup_pr_ready_to_merge", return_value={"status": "READY"}) as verify, \
                patch("p_ases.cli._merge_readback", return_value={
                    "pr_number": 72, "head_sha40": head, "merge_commit_sha40": "e" * 40,
                    "merged_by_id": OWNER_ID,
                }):
            result = _perform_authorized_merge(object(), Path(temporary), ordinary, plan, decision)
        self.assertEqual(result["status"], "MERGED")
        open_admin.assert_called_once_with(REPOSITORY)
        verify.assert_called_once_with(ordinary, 72, policy_github=admin)
        ordinary.merge_pull_request.assert_called_once_with(72, head)

    def test_setup_pr_policy_failures_block_before_merge_api_call(self):
        head = "c" * 40
        plan = {"plan_sha256": "e" * 64, "source_head_sha40": PLAN_HEAD,
                "repository": REPOSITORY,
                "target_issue_number": 57, "pr_number": 72, "pr_head_sha40": head,
                "details": {"target_issue_number": 57}}
        decision = {"status": "AUTHORIZED", "operation": "PR_MERGE",
                    "evidence_type": "PASES_OWNER_DECISION_V3",
                    "evidence_channel": "chat_confirmed_gh_v1", "chat_signature": False,
                    "owner_decision_comment_id": 123}
        cases = (
            ("missing device session", AdminAuthError("ADMIN_DEVICE_LOGIN_UNAVAILABLE"), None,
             OwnerAuthorizationError, "isolated device Admin policy read"),
            ("policy 403", None, ConsumerActivationError("Activation effective policy is not VERIFIED: 403"),
             ConsumerActivationError, "403"),
            ("stale effective policy", None, ConsumerActivationError("policy binding is stale"),
             ConsumerActivationError, "stale"),
        )
        for name, admin_error, policy_error, expected_error, message in cases:
            with self.subTest(blocker=name), tempfile.TemporaryDirectory() as temporary:
                ordinary = SimpleNamespace(
                    repo=REPOSITORY,
                    pull_request=Mock(return_value={"state": "open", "merged": False,
                                                    "head": {"sha": head}}),
                    merge_pull_request=Mock(),
                )
                admin = SimpleNamespace(repo=REPOSITORY)
                context = (contextlib.nullcontext(admin) if admin_error is None else None)
                with patch("p_ases.cli.temporary_admin_client",
                           side_effect=admin_error if admin_error is not None else None,
                           return_value=context), \
                        patch("p_ases.cli.verify_setup_pr_ready_to_merge",
                              side_effect=policy_error if policy_error is not None else None,
                              return_value={"status": "READY"}):
                    with self.assertRaisesRegex(expected_error, message):
                        _perform_authorized_merge(object(), Path(temporary), ordinary, plan, decision)
                ordinary.merge_pull_request.assert_not_called()

    def test_authenticated_wrong_owner_is_zero_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = self.make_plan(root, FakeGitHub(), root)
            github = FakeGitHub(actor_id=OWNER_ID + 1)
            with patch.dict(os.environ, {}, clear=True), \
                    patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD), \
                    self.assertRaisesRegex(OwnerAuthorizationError, "not the configured owner"):
                authorize_plan(github, root, path, stdin=TTY(), input_fn=lambda _prompt: "")
            self.assertEqual(github.writes, [])

    def test_owner_local_commit_appends_v2_once_and_retries_by_readback(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            path = self.make_plan(root, github, root)
            plan = read_authorization_plan(path)
            typed = lambda _prompt: plan["plan_sha256"]
            with patch.dict(os.environ, {}, clear=True), \
                    patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD), \
                    patch("p_ases.owner_authorization._validate_adc_authorization_subject") as preflight:
                first = authorize_plan(
                    github, root, path, stdin=TTY(), input_fn=typed,
                    subject_bytes=b"exact planned bytes", source_validator=lambda: None,
                )
                second = authorize_plan(
                    github, root, path, stdin=TTY(), input_fn=typed,
                    subject_bytes=b"exact planned bytes", source_validator=lambda: None,
                )
            self.assertEqual(preflight.call_count, 2)
            self.assertEqual(first["status"], "AUTHORIZED")
            self.assertEqual(first["evidence_type"], "PASES_OWNER_DECISION_V2")
            self.assertFalse(first["chat_signature"])
            self.assertEqual(second["owner_decision_comment_id"], first["owner_decision_comment_id"])
            self.assertEqual(len(github.writes), 1)
            body = github.writes[0][1]
            self.assertTrue(body.startswith("<!-- PASES_OWNER_DECISION_V2\n"))
            payload = json.loads(body.split("\n", 1)[1].removesuffix("\n-->"))
            self.assertEqual(payload["evidence_channel"], "owner_local_tty_v1")
            self.assertEqual(payload["plan_sha256"], plan["plan_sha256"])
            self.assertEqual(payload["subject_sha256"], SUBJECT_SHA)

    def test_ruleset_commit_writes_v2_and_existing_exact_two_line_issue_57_approval(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD):
                plan = create_authorization_plan(
                    github, root, operation="RULESET_PLAN_APPLY", subject_sha256="c" * 64,
                    target_issue_number=57, details={"activation_issue_number": 57},
                )
            path = root / "ruleset-owner-plan.json"
            write_authorization_plan(path, plan)
            with patch.dict(os.environ, {}, clear=True), \
                    patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD):
                result = authorize_plan(
                    github, root, path, stdin=TTY(), input_fn=lambda _prompt: plan["plan_sha256"],
                )
            self.assertEqual(result["operation"], "RULESET_PLAN_APPLY")
            self.assertEqual(result["ruleset_approval_comment_id"], 100)
            self.assertEqual(len(github.comments[63]), 1)
            self.assertEqual(len(github.comments[57]), 1)
            expected = ("PASES-RULESET-APPROVE: " + "c" * 64 + "\n"
                        "PASES-REPOSITORY: " + REPOSITORY)
            self.assertEqual(github.comments[57][0]["body"], expected)
            decision = json.loads(github.comments[63][0]["body"].split("\n", 1)[1].removesuffix("\n-->"))
            self.assertEqual(decision["operation_plan_sha256"], "c" * 64)

    def test_typed_plan_mismatch_and_stale_live_issue_are_zero_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = self.make_plan(root, FakeGitHub(), root)
            github = FakeGitHub()
            with patch.dict(os.environ, {}, clear=True), patch(
                    "p_ases.owner_authorization.worktree_clean", return_value=True), patch(
                    "p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD):
                with self.assertRaisesRegex(OwnerAuthorizationError, "typed plan SHA"):
                    authorize_plan(github, root, path, stdin=TTY(), input_fn=lambda _prompt: "f" * 64)
            self.assertEqual(github.writes, [])

            stale = FakeGitHub()
            original_issue = stale.issue
            stale.issue = lambda number: {**original_issue(number), "state": "closed"}
            with patch.dict(os.environ, {}, clear=True):
                with self.assertRaises(OwnerAuthorizationError):
                    authorize_plan(stale, root, path, stdin=TTY(), input_fn=lambda _prompt: "")
            self.assertEqual(stale.writes, [])

    def test_consumer_merge_details_require_its_verified_identity(self):
        repository, head, full = "example/consumer", "d" * 40, {"full_name": "example/consumer"}

        class ConsumerMergeGitHub:
            repo = repository
            body = "Closes #57"

            def repository_metadata(self):
                return {"id": 123, "full_name": repository, "default_branch": "main",
                        "owner": {"id": 456, "type": "User"}}

            def pull_request(self, number):
                return {"number": number, "state": "open", "merged": False, "draft": False,
                        "head": {"sha": head, "repo": full}, "title": "Consumer change", "body": self.body,
                        "base": {"ref": "main", "sha": "b" * 40, "repo": full}}

            def pull_request_commits(self, _number):
                return [{"sha": head, "commit": {"message": "Add helper"}}]

            def pull_request_closing_issues(self, _number):
                return [{"number": 57, "repository": repository}] if "Closes" in self.body else []

            def issue_pull_request_cross_references(self, _number):
                return []

        github = ConsumerMergeGitHub()
        cases = (("Closes #57", owner_module.ordinary_merge_details, "auto_close"),
                 ("Refs #57", owner_module.deferred_merge_details, "deferred_close"))
        for github.body, read, association in cases:
            with self.subTest(association=association):
                with patch("p_ases.phase_evidence._check_activation") as activation:
                    details = read(github, issue_number=57, pr_number=9, pr_head_sha40=head)
                self.assertEqual((details["association_mode"], details["target_issue_number"]), (association, 57))
                activation.assert_called_once_with(github, 57)
                with patch("p_ases.phase_evidence._check_activation", side_effect=ValueError("no gate")), \
                        self.assertRaisesRegex(ValueError, "no gate"):
                    read(github, issue_number=57, pr_number=9, pr_head_sha40=head)

    def test_adc_supersede_plan_supports_arbitrary_issue_without_legacy_owner_carrier(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = FakeGitHub()
            github.comments[128] = []
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=PLAN_HEAD):
                plan = create_authorization_plan(
                    github, root, operation="ADC_SUPERSEDE", subject_sha256=SUBJECT_SHA,
                    issue_number=128,
                    details={"predecessor_comment_id": 123,
                             "predecessor_sha256": "b" * 64,
                             "predecessor_byte_length": 400,
                             "predecessor_state": "approved"},
                )
            self.assertEqual(plan["issue_number"], 128)
            self.assertEqual(owner_module._validate_plan(plan), plan)
            history = owner_module._read_history(github, 128)
            self.assertEqual(history, ())
            self.assertEqual(github.writes, [])

    def test_issue71_user_review_plan_binds_profile_and_pr75(self):
        plan = issue71_user_review_plan()
        self.assertEqual((plan["issue_number"], plan["pr_number"]), (71, 75))
        self.assertEqual(owner_module._validate_plan(plan), plan)

        altered = dict(plan)
        altered["details"] = {**plan["details"], "project_profile_sha256": "0" * 63}
        unsigned = {key: value for key, value in altered.items()
                    if key not in {"approval_scope_sha256", "plan_sha256"}}
        altered["approval_scope_sha256"] = owner_module._approval_scope_sha256(unsigned)
        unsigned["approval_scope_sha256"] = altered["approval_scope_sha256"]
        altered["plan_sha256"] = hashlib.sha256(owner_module._canonical(unsigned)).hexdigest()
        with self.assertRaisesRegex(OwnerAuthorizationError, "User Review authorization plan details are invalid"):
            owner_module._validate_plan(altered)

    def test_user_review_subject_is_generic_and_uses_only_current_adc(self):
        issue_number, pr_number = 128, 257
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / ".agent").mkdir()
            (root / ".agent" / "project.json").write_bytes(
                (ROOT / ".agent" / "project.json").read_bytes()
            )
            reads = []
            reader = SimpleNamespace(repo=REPOSITORY)
            reader.repository_metadata = lambda: {"id": REPOSITORY_ID}
            def issue(number):
                reads.append(number)
                return {"number": issue_number, "state": "open", "pull_request": None,
                        "repository_url": f"https://api.github.com/repos/{REPOSITORY}",
                        "sub_issues_summary": {"total": 0}, "labels": [{"name": "phase:user-review"}]}
            reader.issue = issue
            reader.pull_request = lambda number: {
                "number": pr_number, "state": "open", "draft": False, "merged": False,
                "merged_at": None, "body": f"Closes #{issue_number}",
                "head": {"sha": PLAN_HEAD, "repo": {"id": REPOSITORY_ID}},
                "base": {"repo": {"id": REPOSITORY_ID}},
                "user": {"id": OWNER_ID, "type": "User"},
            }
            reader.authenticated_user = lambda: {"id": 9881, "type": "User"}
            current = SimpleNamespace(
                pointer=SimpleNamespace(state="approved"),
                contract=SimpleNamespace(sha256="5" * 64),
            )
            details = {
                "review_session_sha256": "1" * 64,
                "readiness_sha256": "2" * 64,
                "adc_sha256": "5" * 64,
                "pr_head_sha40": PLAN_HEAD,
                "feedback_sha256": "3" * 64,
                "project_profile_sha256": owner_module.canonical_project_profile_sha256(
                    (root / ".agent" / "project.json").read_bytes()
                ),
                "verifier_user_id": 9881,
            }
            with patch("p_ases.adc.verify_adc", return_value=current), patch(
                    "p_ases.owner_authorization.load_profile",
                    return_value=SimpleNamespace(final_delivery_review_mode="solo_owner")):
                owner_module._validate_user_review_subject(
                    reader, root, issue_number=issue_number, pr_number=pr_number,
                    pr_head_sha40=PLAN_HEAD, details=details,
                )
                self.assertEqual(reads, [issue_number])
                with self.assertRaisesRegex(OwnerAuthorizationError, "approved current ADC"):
                    owner_module._validate_user_review_subject(
                        reader, root, issue_number=issue_number, pr_number=pr_number,
                        pr_head_sha40=PLAN_HEAD,
                        details={**details, "adc_sha256": "a" * 64},
                    )
                with self.assertRaisesRegex(OwnerAuthorizationError, "independent verifier"):
                    owner_module._validate_user_review_subject(
                        reader, root, issue_number=issue_number, pr_number=pr_number,
                        pr_head_sha40=PLAN_HEAD,
                        details={**details, "verifier_user_id": 9999},
                    )
                reader.issue = lambda number: {**issue(number), "sub_issues_summary": None}
                with self.assertRaisesRegex(OwnerAuthorizationError, "kind is undecided"):
                    owner_module._validate_user_review_subject(
                        reader, root, issue_number=issue_number, pr_number=pr_number,
                        pr_head_sha40=PLAN_HEAD, details=details,
                    )
            self.assertEqual(reads, [issue_number] * 3)

    def test_issue71_v3_confirmation_publishes_only_to_issue71(self):
        plan = issue71_user_review_plan()
        grant = capture_direct_chat_confirmation(
            plan, response="承認する", user_role="user", same_conversation=True,
        )
        with self.assertRaisesRegex(OwnerAuthorizationError, "CHAT_PROVENANCE_UNAVAILABLE"):
            capture_direct_chat_confirmation(
                plan, response="承認する", user_role="user", same_conversation=False,
            )
        session = SimpleNamespace(
            sha256=plan["details"]["review_session_sha256"],
            subject=SimpleNamespace(readiness_sha256=plan["details"]["readiness_sha256"]),
        )
        context = {
            "session": session,
            "subject_sha256": plan["subject_sha256"],
            "details": plan["details"],
        }

        class ChatGitHub:
            repo = REPOSITORY

            def __init__(self):
                self.issue_reads: list[int] = []

            def authenticated_user(self):
                return {"type": "User", "id": OWNER_ID, "login": "puchinya"}

            def issue(self, number):
                self.issue_reads.append(number)
                raise AssertionError("Issue #71 V3 chat path must not read an owner-decision carrier Issue")

        github = ChatGitHub()
        with tempfile.TemporaryDirectory() as temporary, \
                patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                patch("p_ases.owner_authorization.head_sha40", return_value=plan["source_head_sha40"]), \
                patch("p_ases.owner_authorization.create_authorization_plan", return_value=plan), \
                patch("p_ases.user_review_relay.publish_chat_confirmed_user_review_decision",
                      return_value=SimpleNamespace(comment_id=808, evidence_type="PASES_USER_REVIEW_DECISION_V3",
                                                   evidence_channel="chat_confirmed_gh_v1")) as publish:
            result = authorize_chat_confirmed_plan(
                github, Path(temporary), plan, grant, user_review_context=context,
                source_validator=lambda: context,
            )
        self.assertEqual(result["operation"], "USER_REVIEW")
        self.assertEqual(result["owner_decision_comment_id"], 808)
        self.assertEqual(github.issue_reads, [])
        self.assertEqual(publish.call_args.kwargs["issue_number"], 71)

    def test_issue71_user_review_cannot_use_owner_local_v2(self):
        plan = issue71_user_review_plan()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "plan.json"
            write_authorization_plan(path, plan)
            with patch("p_ases.owner_authorization._check_owner_local_tty"):
                with self.assertRaisesRegex(OwnerAuthorizationError, "owner-local V2 is disabled"):
                    authorize_plan(FakeGitHub(), Path(temporary), path)

class ReviewPlanPreflightTests(unittest.TestCase):
    def test_ordinary_review_requires_explicit_target_before_publication(self):
        with self.assertRaisesRegex(OwnerAuthorizationError, "exact target Issue"):
            create_authorization_plan(
                FakeGitHub(), Path("."), operation="USER_REVIEW", subject_sha256="1" * 64,
                issue_number=82, target_issue_number=None, pr_number=90,
                pr_head_sha40="d" * 40, details={},
            )

    def test_cli_review_plan_passes_session_issue_as_target(self):
        args = SimpleNamespace(operation="USER_REVIEW", target_issue=None, subject_file=None,
                               ruleset_plan=None, session=Path("session.json"), output=Path("plan.json"))
        session = SimpleNamespace(subject=SimpleNamespace(
            verification_subject=SimpleNamespace(issue_number=82)))
        context = {"subject_sha256": "1" * 64, "pr_number": 90,
                   "pr_head_sha40": "d" * 40, "details": {}}
        with patch("p_ases.cli.read_review_session", return_value=session), \
                patch("p_ases.cli._user_review_owner_context", return_value=context), \
                patch("p_ases.cli.create_authorization_plan", return_value={"issue_number": 82,
                      "plan_sha256": "2" * 64}) as create, \
                patch("p_ases.cli._request_text", return_value=("text", None)), \
                patch("p_ases.cli._approval_request", return_value={"presentation": "text"}) as request, \
                patch("p_ases.cli.write_authorization_plan"):
            _owner_authorization_plan_command(args, REPOSITORY, ROOT, FakeGitHub())
        request.assert_called_once()
        self.assertEqual(create.call_args.kwargs["target_issue_number"], 82)

    def test_cli_merge_preflight_receives_repository(self):
        args = SimpleNamespace(operation="PR_MERGE", target_issue=82, subject_file=None,
                               ruleset_plan=None, pr=90, head="d" * 40, output=Path("plan.json"))
        with patch("p_ases.cli._owner_merge_gate", return_value={
                "final_delivery_sha256": "1" * 64, "subject": {"issue": 82}}) as gate, \
                patch.object(FakeGitHub, "pull_request", return_value={"body": "Closes #82"}), \
                patch("p_ases.cli.ordinary_merge_details", return_value={}), \
                patch("p_ases.cli.create_authorization_plan", return_value={
                    "issue_number": 82, "plan_sha256": "2" * 64}), \
                patch("p_ases.cli._request_text", return_value=("text", None)), \
                patch("p_ases.cli._approval_request", return_value={"presentation": "text"}) as request, \
                patch("p_ases.cli.write_authorization_plan"):
            _owner_authorization_plan_command(args, REPOSITORY, ROOT, FakeGitHub())
        request.assert_called_once()
        self.assertEqual(gate.call_args.args[3]["repository"], REPOSITORY)


class _SharedReads:
    def setUp(self):
        super().setUp()
        targets = [(f"{__name__}.{name}", shared_client(globals()[name]))
                   for name in ("FakeGitHub", "FakeMergeGitHub")]
        targets.append(("p_ases.verification_reads._shareable", lambda github: hasattr(github, "raw_calls")))
        for target, value in targets:
            patcher = patch(target, value)
            patcher.start()
            self.addCleanup(patcher.stop)


class SharedReadOwnerAuthorizationTests(_SharedReads, OwnerAuthorizationTests):
    """Every authorization keeps its verdict and writes when its reads are shared."""


class CommandReadOwnerAuthorizationTests(SharedReadOwnerAuthorizationTests):
    """The same authorizations inside one command keep their verdicts and writes."""

    def setUp(self):
        super().setUp()
        from p_ases.verification_reads import command_reads

        command = command_reads("tests")
        command.__enter__()
        self.addCleanup(command.__exit__, None, None, None)


class SharedReadReviewPlanPreflightTests(_SharedReads, ReviewPlanPreflightTests):
    pass


class OwnerDecisionPublicationReadTests(unittest.TestCase):
    """Publication runs over an exact client whose transport counts every call."""

    BASE = f"repos/{REPOSITORY}"
    ISSUE = f"{BASE}/issues/71"
    PULL = f"{BASE}/pulls/75"
    COMMENTS = f"{ISSUE}/comments?per_page=100&page=1"
    ROUNDS = 6

    def setUp(self):
        self.plan = owner_recovery_plan()
        self.fake = FakeGitHub()
        self.calls: list[tuple[str, str]] = []
        self.before_call = lambda index, endpoint: None
        self.state = {"labels": ["kind:single"], "head": PLAN_HEAD, "owner": OWNER_ID,
                      "actor": OWNER_ID, "body": "contract", "branch": "1" * 40}
        self.expected = dict(self.state)
        self.github = GitHub(REPOSITORY)
        self.github.request = self.request
        patches = [
            patch.object(owner_module, "worktree_clean", return_value=True),
            patch.object(owner_module, "head_sha40", return_value="2" * 40),
            patch.object(owner_module, "create_authorization_plan", side_effect=self.recreate),
            patch.object(owner_module, "_read_history", return_value=()),
            patch.object(owner_module, "_read_back_decision", side_effect=self.read_back),
            patch("p_ases.git.remote_branch_sha", side_effect=self.branch),
        ]
        for item in patches:
            item.start()
            self.addCleanup(item.stop)

    def request(self, method, endpoint, payload=None):
        self.before_call(len(self.calls), endpoint)
        self.calls.append((method, endpoint))
        if method == "POST":
            return self.fake.create_issue_comment(71, payload["body"])
        if endpoint == "user":
            return {"id": self.state["actor"], "login": "puchinya", "type": "User"}
        if endpoint == self.BASE:
            return {"id": REPOSITORY_ID, "full_name": REPOSITORY,
                    "owner": {"id": self.state["owner"], "type": "User"}}
        if endpoint == self.ISSUE:
            return {"number": 71, "state": "open", "body": self.state["body"], "sub_issues_summary": {"total": 0},
                    "labels": [{"name": name} for name in self.state["labels"]]}
        if endpoint == self.PULL:
            return {"number": 75, "state": "open", "head": {"sha": self.state["head"]}}
        raise AssertionError(endpoint)

    def branch(self, _root, ref, _remote="origin"):
        self.before_call(len(self.calls), ref)
        self.calls.append(("LS-REMOTE", ref))
        return self.state["branch"]

    def subject(self):
        """Read one subject as several independent verifiers do."""
        observed = {}
        for _round in range(self.ROUNDS):
            issue = self.github.request("GET", self.ISSUE)
            observed.update(
                body=issue["body"], labels=[row["name"] for row in issue["labels"]],
                owner=self.github.request("GET", self.BASE)["owner"]["id"],
                head=self.github.request("GET", self.PULL)["head"]["sha"],
                branch=shared_remote_branch_sha(ROOT, "work"),
            )
        return observed

    def source(self):
        observed = self.subject()
        if any(observed[key] != self.expected[key] for key in observed):
            raise OwnerAuthorizationError("live subject changed")
        return self.plan["details"]

    def recreate(self, *_args, **_kwargs):
        self.source()
        return self.plan

    def read_back(self, _github, **_expected):
        body = self.fake.writes[-1][1]
        return SimpleNamespace(comment_id=100, decision=parse_owner_decision(body))

    def publish(self):
        return owner_module.authorize_operator_reported_plan(
            self.github, ROOT, self.plan, approval_check=lambda _plan: None, source_validator=self.source)

    def run_unshared(self, action):
        with patch.object(owner_module, "verification_read_pass",
                          lambda *_args, **_kwargs: contextlib.nullcontext()):
            return action()

    def test_shared_reads_keep_the_decision_and_halve_the_requests(self):
        shared = self.publish()
        shared_calls, shared_body = list(self.calls), self.fake.writes[-1][1]
        self.calls.clear()
        self.fake.__init__()
        unshared = self.run_unshared(self.publish)
        self.assertEqual(unshared, shared)
        self.assertEqual(self.fake.writes[-1][1], shared_body)
        writes = [call for call in self.calls if call[0] == "POST"]
        self.assertEqual(writes, [call for call in shared_calls if call[0] == "POST"])
        self.assertLessEqual(len(shared_calls) * 2, len(self.calls))
        self.assertLess(sum(call[0] == "LS-REMOTE" for call in shared_calls),
                        sum(call[0] == "LS-REMOTE" for call in self.calls))

    def test_every_change_before_the_last_closing_read_prevents_the_post(self):
        self.publish()
        post = next(index for index, call in enumerate(self.calls) if call[0] == "POST")
        clean = [endpoint for _method, endpoint in self.calls[:post]]
        changes = {"labels": (self.ISSUE, ["kind:single", "x"]), "body": (self.ISSUE, "other"),
                   "owner": (self.BASE, 5), "head": (self.PULL, "9" * 40), "branch": ("work", "8" * 40)}
        for name, (changed_endpoint, value) in changes.items():
            # Closing reads run in parallel, so a change is tied to one read of
            # its own endpoint and not to a position among all reads.
            for nth in range(1, clean.count(changed_endpoint) + 1):
                with self.subTest(change=name, before_read=nth):
                    self.calls.clear()
                    self.fake.__init__()
                    self.state = dict(self.expected)

                    def change(_index, endpoint, name=name, value=value, nth=nth,
                               changed_endpoint=changed_endpoint):
                        previous = sum(call[1] == changed_endpoint for call in self.calls)
                        if endpoint == changed_endpoint and previous == nth - 1:
                            self.state[name] = value

                    self.before_call = change
                    with self.assertRaises((OwnerAuthorizationError, GitHubError)):
                        self.publish()
                    self.assertEqual([], self.fake.writes)
                    self.assertNotIn("POST", {method for method, _endpoint in self.calls})

    def test_a_write_or_failed_closing_read_inside_the_last_pass_never_posts(self):
        self.source_original = self.source

        def writing_source():
            self.github.create_issue_comment(71, "unexpected")

        self.source = writing_source
        with self.assertRaisesRegex(GitHubError, "does not permit GitHub writes"):
            self.publish()
        self.assertEqual([], self.fake.writes)
        self.source = self.source_original
        self.calls.clear()
        self.publish()
        total = sum(call[1] == self.PULL for call in self.calls)
        self.calls.clear()
        self.fake.__init__()

        def fail_last(_index, endpoint):
            if endpoint == self.PULL and sum(call[1] == self.PULL for call in self.calls) == total - 1:
                raise GitHubError("GitHub API GET failed", status_code=502)

        self.before_call = fail_last
        with self.assertRaisesRegex(GitHubError, "cannot be re-read"):
            self.publish()
        self.assertEqual([], self.fake.writes)


class ApprovalOrderTests(unittest.TestCase):
    """REQ-GRD-001: only the order plan, presentation, approval permits a write."""

    APPROVE = "この計画を承認する"

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        head = patch("p_ases.approval_order.head_sha40", return_value="2" * 40)
        self.head = head.start()
        self.addCleanup(head.stop)

    def plan(self, seed: str = "a", *, operation: str = "ADC_APPROVE", issue: int = 101, register: bool = True):
        plan = {
            "repository": REPOSITORY, "issue_number": issue, "operation": operation,
            "subject_sha256": "1" * 64, "source_head_sha40": "2" * 40, "pr_number": None, "pr_head_sha40": None, "details": {},
            "plan_sha256": hashlib.sha256(f"plan {seed}".encode()).hexdigest(),
            "approval_scope_sha256": hashlib.sha256(f"scope {seed}".encode()).hexdigest(),
        }
        if register:
            approval_order.register_plan(self.root, plan, self.text(plan))
        return plan

    @staticmethod
    def text(plan) -> str:
        """A request text. Like the real one, it names the Issue, has its own number, and shows no SHA."""
        number = int(plan["plan_sha256"][:6], 16)
        return f"## #{plan['issue_number']} {plan['operation']}\n\n- 内容\n\n依頼の番号：{number}\n\n{REPLY}"

    def event(self, name: str, *, session: str = "one", cwd: Path | None = None, **fields):
        return approval_order.handle_event({
            "session_id": session, "cwd": str(cwd or self.root), "hook_event_name": name, **fields})

    def answer(self, text: str, **fields):
        return self.event("Stop", last_assistant_message=text, **{"stop_hook_active": False, **fields})

    def present(self, plan, **fields):
        return self.answer("計画です。\n" + self.text(plan), **fields)

    def reply(self, text: str, **fields):
        return self.event("UserPromptSubmit", prompt=text, **fields)

    def files(self) -> str:
        return "\n".join(path.read_text(encoding="utf-8")
                         for path in sorted(self.root.rglob("*")) if path.is_file())

    def approved(self, plan) -> bool:
        try:
            approval_order.require_recorded_approval(self.root, plan)
        except ApprovalOrderError as exc:
            self.assertRegex(str(exc), "APPROVAL_ORDER_(MISSING|INVALID|ENDED)|damaged")
            return False
        return True

    def test_every_operation_has_an_effect_in_its_request(self):
        self.assertLessEqual(OWNER_PLAN_COMMANDS, set(EFFECTS))

    def test_a_changed_request_text_is_no_presentation(self):
        plan = self.plan()
        text = self.text(plan)
        for changed in (text.replace("内容", "別の内容"), text.removesuffix(REPLY), plan["plan_sha256"], ""):
            with self.subTest(changed[:20]):
                self.answer(changed)
                self.reply(self.APPROVE)
                self.assertFalse(self.approved(plan))
        # A host may change only the line ends and the spaces before them.
        self.answer("説明です。\r\n\r\n" + text.replace("\n", "  \r\n"))
        self.reply(self.APPROVE)
        self.assertTrue(self.approved(plan))

    def test_an_active_plan_with_a_new_request_text_needs_a_new_approval(self):
        plan = self.plan()
        self.present(plan)
        self.reply(self.APPROVE)
        approval_order.register_plan(self.root, plan, self.text(plan) + "追加")
        self.assertFalse(self.approved(plan))

    def merge_plans(self, **values):
        """A User Review plan whose request names the merge, and the later plan of this merge."""
        state = {"pr_title_sha256": "4" * 64, "pr_base_sha40": "5" * 40}
        subject = {"pr_number": 7, "pr_head_sha40": "3" * 40}
        review = {**self.plan("review", operation="USER_REVIEW", register=False), **subject,
                  "details": {"merge_scope_sha256": approval_order.merge_scope_sha256(state)}}
        merge = {**self.plan("merge", operation="PR_MERGE", register=False), **subject,
                 "details": {**state, "final_delivery_sha256": "6" * 64}, **values}
        return review, merge

    def approve(self, plan):
        approval_order.register_plan(self.root, plan, self.text(plan))
        self.present(plan)
        self.reply(self.APPROVE)

    def test_the_approved_user_review_permits_its_exact_merge(self):
        review, merge = self.merge_plans()
        approval_order.register_plan(self.root, review, self.text(review))
        approval_order.register_plan(self.root, merge, self.text(merge))
        self.assertFalse(self.approved(merge))
        self.assertEqual([], approval_order.merge_reviews(self.root, 101, 7, "3" * 40))
        self.approve(review)
        self.assertTrue(self.approved(merge))
        self.assertEqual(1, len(approval_order.merge_reviews(self.root, 101, 7, "3" * 40)))
        for subject in ((102, 7, "3" * 40), (101, 8, "3" * 40), (101, 7, "9" * 40)):
            self.assertEqual([], approval_order.merge_reviews(self.root, *subject))
        # A newer merge plan replaces this one, and only the newer one may be used.
        newer = {**merge, "plan_sha256": "b" * 64}
        approval_order.register_plan(self.root, newer, self.text(newer))
        self.assertTrue(self.approved(newer))
        self.assertFalse(self.approved(merge))
        approval_order.register_plan(self.root, merge, self.text(merge))
        self.assertTrue(self.approved(merge))
        self.reply("差し戻す")
        self.assertEqual([], approval_order.merge_reviews(self.root, 101, 7, "3" * 40))
        self.assertFalse(self.approved(merge))

    def test_a_rejection_of_the_merge_stops_it_and_every_later_plan_of_it(self):
        terminal = io.StringIO()
        ways = {
            "host event": lambda merge: (self.present(merge, session="two"), self.reply("差し戻す", session="two")),
            "terminal": lambda merge: approval_order.confirm_in_terminal(
                self.root, merge, stdin=io.StringIO("差し戻す\n"), stdout=terminal),
        }
        for name, reject in ways.items():
            with self.subTest(name):
                self.root = self.root / name.replace(" ", "-")
                self.root.mkdir()
                review, merge = self.merge_plans()
                self.approve(review)
                approval_order.register_plan(self.root, merge, self.text(merge))
                self.assertTrue(self.approved(merge))
                reject(merge)
                self.assertFalse(self.approved(merge))
                again = {**merge, "plan_sha256": "a" * 64}
                approval_order.register_plan(self.root, again, self.text(again))
                self.assertFalse(self.approved(again))

    def test_a_rejection_withdraws_every_approval_of_the_conversation(self):
        review, merge = self.merge_plans()
        self.approve(review)
        contract = self.plan("contract", issue=102)
        self.present(contract)
        self.reply(self.APPROVE)
        approval_order.register_plan(self.root, merge, self.text(merge))
        self.assertTrue(self.approved(merge) and self.approved(contract))
        other = self.plan("other", issue=103)
        self.present(other, session="two")
        self.reply(self.APPROVE, session="two")
        self.reply("差し戻す", session="two")
        self.assertFalse(self.approved(other))
        self.assertTrue(self.approved(merge) and self.approved(contract))
        self.reply("差し戻す")
        self.assertFalse(self.approved(merge) or self.approved(contract))

    def test_a_damaged_record_never_keeps_an_approval_after_a_rejection(self):
        def old_form(path):
            record = {**json.loads(path.read_text(encoding="utf-8")), "schema": "PASES_APPROVAL_ORDER_PLAN_V1"}
            path.write_text(json.dumps({**record, "record_sha256": approval_order._record_digest(record)}),
                            encoding="utf-8")

        damages = {
            "damaged plan": ("plan", lambda path: path.write_text("{}", encoding="utf-8")),
            "older form": ("plan", old_form),
            "damaged session": ("session", lambda path: path.write_text("{}", encoding="utf-8")),
        }
        for name, (kind, damage) in damages.items():
            # Each contract is damaged once, so the result does not depend on the order of the withdrawals.
            for seed in ("a", "b", "c", "d"):
                with self.subTest(name, seed=seed):
                    self.root = self.root / f"{kind}-{name[:5].strip()}-{seed}"
                    self.root.mkdir()
                    review, merge = self.merge_plans()
                    self.approve(review)
                    contracts = [self.plan(seed + str(index), issue=102 + index) for index in range(3)]
                    for contract in contracts:
                        self.present(contract)
                        self.reply(self.APPROVE)
                    approval_order.register_plan(self.root, merge, self.text(merge))
                    self.assertTrue(self.approved(merge))
                    damage(next(self.root.rglob(f"plan-{contracts[1]['plan_sha256']}.json" if kind == "plan"
                                                else "session-*.json")))
                    with contextlib.suppress(ApprovalOrderError):
                        self.reply("差し戻す")
                    for plan in (review, merge, *contracts):
                        self.assertFalse(self.approved(plan))

    def test_a_rejection_of_an_unreadable_merge_ends_the_review(self):
        review, merge = self.merge_plans()
        self.approve(review)
        approval_order.register_plan(self.root, merge, self.text(merge))
        self.present(merge, session="two")
        next(self.root.rglob(f"plan-{merge['plan_sha256']}.json")).write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(ApprovalOrderError, "the rejection is recorded"):
            self.reply("差し戻す", session="two")
        approval_order.register_plan(self.root, merge, self.text(merge))
        self.assertFalse(self.approved(merge))

    def test_a_merge_can_be_approved_after_the_approval_of_the_review_was_damaged(self):
        review, merge = self.merge_plans()
        self.approve(review)
        next(self.root.rglob(f"approval-{review['plan_sha256']}.json")).write_text("{}", encoding="utf-8")
        self.assertEqual([], approval_order.merge_reviews(self.root, 101, 7, "3" * 40))
        approval_order.register_plan(self.root, merge, self.text(merge))
        self.assertFalse(self.approved(merge))
        self.present(merge)
        self.reply(self.APPROVE)
        self.assertTrue(self.approved(merge))

    def test_two_plans_never_share_one_request_text(self):
        first, second = self.plan("first"), self.plan("second", register=False)
        self.assertEqual((1, 2), tuple(approval_order.request_number(self.root, plan) for plan in (first, second)))
        with self.assertRaisesRegex(ApprovalOrderError, "must differ"):
            approval_order.register_plan(self.root, second, self.text(first) + "  \r\n")
        # The refused plan changed nothing.
        self.present(first)
        self.reply(self.APPROVE)
        self.assertTrue(self.approved(first))
        approval_order.register_plan(self.root, second, self.text(second))
        self.assertEqual((1, 2), tuple(approval_order.request_number(self.root, plan) for plan in (first, second)))
        self.assertEqual(1, approval_order.request_number(self.root, self.plan("third", issue=102, register=False)))
        # The operations of one Issue share the numbers, so the names of their attached files differ.
        self.assertEqual(3, approval_order.request_number(
            self.root, self.plan("change", operation="ADC_SUPERSEDE", register=False)))
        # A reply to the old text approves no newer plan.
        self.present(first)
        self.reply(self.APPROVE)
        self.assertFalse(self.approved(first) or self.approved(second))

    def test_a_review_plan_may_bind_only_a_digest_as_its_merge(self):
        def check(**values):
            plan = issue71_user_review_plan()
            plan.pop("plan_sha256"), plan.pop("approval_scope_sha256")
            plan["details"] = {**plan["details"], **values}
            plan["approval_scope_sha256"] = owner_module._approval_scope_sha256(plan)
            plan["plan_sha256"] = hashlib.sha256(owner_module._canonical(plan)).hexdigest()
            return owner_module._validate_plan(plan)

        plan = check(merge_scope_sha256="9" * 64)
        self.assertEqual({"pr_number": 75, "pr_head_sha40": PLAN_HEAD, "merge_scope_sha256": "9" * 64},
                         approval_order.merge_scope(plan))
        self.assertIsNone(approval_order.merge_scope(check()))
        for values in ({"merge_scope_sha256": "9" * 40}, {"merge_scope_sha256": None}, {"proposal_comment_id": 1}):
            with self.subTest(values), self.assertRaises(OwnerAuthorizationError):
                check(**values)

    def test_every_other_merge_still_needs_its_own_approval(self):
        details = self.merge_plans()[1]["details"]
        cases = {
            "another HEAD": {"pr_head_sha40": "9" * 40}, "another PR": {"pr_number": 8},
            "another Issue": {"issue_number": 102}, "another repository": {"repository": "other/repository"},
            "moved base": {"details": {**details, "pr_base_sha40": "9" * 40}},
            "changed title": {"details": {**details, "pr_title_sha256": "9" * 64}},
            "exception": {"details": {**details, "schema": "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1"}},
            "another operation": {"operation": "ISSUE_CLOSE"},
        }
        for name, values in cases.items():
            with self.subTest(name):
                self.root = self.root / name.replace(" ", "-")
                self.root.mkdir()
                review, merge = self.merge_plans(**values)
                self.approve(review)
                approval_order.register_plan(self.root, merge, self.text(merge))
                self.assertFalse(self.approved(merge))
        with self.subTest("an earlier review that did not name the merge"):
            self.root = self.root / "earlier"
            self.root.mkdir()
            review, merge = self.merge_plans()
            review["details"] = {}
            self.approve(review)
            approval_order.register_plan(self.root, merge, self.text(merge))
            self.assertFalse(self.approved(merge))
        with self.subTest("an exception merge with an equal digest"):
            self.root = self.root / "equal"
            self.root.mkdir()
            review, merge = self.merge_plans(details=cases["exception"]["details"])
            review["details"] = {"merge_scope_sha256": approval_order.merge_scope_sha256(merge["details"])}
            self.approve(review)
            approval_order.register_plan(self.root, merge, self.text(merge))
            self.assertFalse(self.approved(merge))
        with self.subTest("a damaged approval"):
            self.root = self.root / "damaged"
            self.root.mkdir()
            review, merge = self.merge_plans()
            self.approve(review)
            approval_order.register_plan(self.root, merge, self.text(merge))
            self.assertTrue(self.approved(merge))
            next(self.root.rglob(f"approval-{review['plan_sha256']}.json")).write_text("{}", encoding="utf-8")
            self.assertFalse(self.approved(merge))

    def test_the_correct_order_is_accepted_and_stores_no_message_text(self):
        plan = self.plan()
        self.assertFalse(self.approved(plan))
        self.assertIsNone(self.present(plan))
        self.assertFalse(self.approved(plan))
        self.assertIsNone(self.reply(f"  {self.APPROVE}\n"))
        self.assertTrue(self.approved(plan))
        self.assertTrue(approval_order.hooks_observed(self.root))
        stored = self.files()
        self.assertNotIn("計画です", stored)
        self.assertNotIn(self.APPROVE, json.loads(json.dumps(stored)))
        self.assertNotIn('"one"', stored)
        # The next answers and messages do not withdraw an approval.
        self.answer("公開しました。")
        self.reply("ありがとう")
        self.assertTrue(self.approved(plan))

    def test_every_other_order_is_rejected(self):
        def other_answer(plan):
            self.present(plan), self.answer("別の話です。", stop_hook_active=True), self.reply(self.APPROVE)

        cases = {
            "reply before the presentation": lambda plan: (self.reply(self.APPROVE), self.present(plan)),
            "no presentation": lambda plan: (self.answer("承認しますか？"), self.reply(self.APPROVE)),
            "another answer in between": other_answer,
            "another message in between": lambda plan: (
                self.present(plan), self.reply("質問があります"), self.reply(self.APPROVE)),
            "subagent report": lambda plan: (
                self.present(plan), self.reply(f"<task-notification>{self.APPROVE}</task-notification>")),
            "longer text": lambda plan: (self.present(plan), self.reply(f"たぶん{self.APPROVE}")),
            "pasted text": lambda plan: (self.present(plan), self.reply(f"{self.APPROVE}\n{self.APPROVE}")),
            "question": lambda plan: (self.present(plan), self.reply("続けて")),
            "empty reply": lambda plan: (self.present(plan), self.reply("")),
            "missing reply": lambda plan: (self.present(plan), self.event("UserPromptSubmit")),
            "plan SHA only": lambda plan: (self.answer(plan["plan_sha256"]), self.reply(self.APPROVE)),
            "scope SHA only": lambda plan: (self.answer(plan["approval_scope_sha256"]), self.reply(self.APPROVE)),
            "missing answer text": lambda plan: (self.event("Stop"), self.reply(self.APPROVE)),
            "another session": lambda plan: (self.present(plan), self.reply(self.APPROVE, session="two")),
            "another plan": lambda plan: (
                self.present(self.plan("other", issue=102)), self.reply(self.APPROVE)),
            "two plans in one answer": lambda plan: (
                self.answer(self.text(plan)
                            + self.text(self.plan("other", issue=102))),
                self.reply(self.APPROVE)),
            "rejection, then approval": lambda plan: (
                self.present(plan), self.reply("差し戻す"), self.reply(self.APPROVE)),
            "approval, then rejection": lambda plan: (
                self.present(plan), self.reply(self.APPROVE), self.reply("差し戻す")),
            "approval, answer, then rejection": lambda plan: (
                self.present(plan), self.reply(self.APPROVE), self.answer("実行します。"), self.reply("却下")),
            "rejected plan presented again": lambda plan: (
                self.present(plan), self.reply("差し戻す"), self.present(plan), self.reply(self.APPROVE)),
            "replaced by a newer plan": lambda plan: (
                self.present(plan), self.reply(self.APPROVE), self.plan("newer")),
        }
        for index, (name, action) in enumerate(cases.items()):
            with self.subTest(name):
                self.root = self.root / str(index)
                self.root.mkdir()
                plan = self.plan(name)
                action(plan)
                self.assertFalse(self.approved(plan))

    def test_an_interrupted_presentation_is_requested_once(self):
        plan = self.plan()
        self.assertIsNone(self.answer("まだ示していません。"))
        self.present(plan)
        self.reply("subagent report")
        blocked = self.answer("報告を確認しました。")
        self.assertEqual("block", blocked["decision"])
        self.assertIn(self.text(plan), blocked["reason"])
        self.assertNotIn(approval_order.normalized_reply(blocked["reason"]), approval_order.APPROVAL_PHRASES)
        self.assertIsNone(self.answer("報告を確認しました。", stop_hook_active=True))
        self.assertIsNone(self.present(plan, stop_hook_active=True))
        self.reply(self.APPROVE)
        self.assertTrue(self.approved(plan))
        self.assertIsNone(self.answer("実行しました。"))

    def test_two_plans_in_one_answer_are_returned_to_the_agent(self):
        first, second = self.plan("first"), self.plan("second", issue=102)
        both = self.text(first) + self.text(second)
        self.assertIn("exactly one plan", self.answer(both)["reason"])

    def test_a_plan_stops_waiting_when_it_cannot_be_used(self):
        for name, action in {
            "rejected": lambda: self.reply("差し戻す"),
            "replaced": lambda: self.plan("newer"),
            "source changed": lambda: setattr(self.head, "return_value", "9" * 40),
            "approved": lambda: self.reply(self.APPROVE),
        }.items():
            with self.subTest(name):
                self.head.return_value = "2" * 40
                self.root = self.root / name
                self.root.mkdir()
                self.present(self.plan(name))
                action()
                self.assertIsNone(self.answer("次の作業をします。"))

    def test_damaged_or_foreign_records_never_approve(self):
        def change(path, **values):
            record = json.loads(path.read_text(encoding="utf-8"))
            record.update(values)
            path.write_text(json.dumps(record), encoding="utf-8")

        def resign(path, **values):
            record = json.loads(path.read_text(encoding="utf-8"))
            record.update(values)
            record["record_sha256"] = approval_order._record_digest(record)
            path.write_text(json.dumps(record), encoding="utf-8")

        cases = {
            "damaged JSON": lambda path: path.write_text("{", encoding="utf-8"),
            "changed value": lambda path: change(path, approved_at="2020-01-01T00:00:00.000000Z"),
            "unknown field": lambda path: resign(path, extra=1),
            "wrong time order": lambda path: resign(path, approved_at="2020-01-01T00:00:00.000000Z"),
            "invalid time": lambda path: resign(path, approved_at="now"),
            "unknown channel": lambda path: resign(path, channel="file"),
            "unknown channel without a session": lambda path: resign(path, channel="file", session_sha256=None),
            "missing session": lambda path: resign(path, session_sha256=None),
            "other scope": lambda path: resign(path, approval_scope_sha256="0" * 64),
            "other Issue": lambda path: resign(path, issue_number=7),
            "deleted": lambda path: path.unlink(),
        }
        for name, action in cases.items():
            with self.subTest(name):
                self.root = self.root / name.replace(" ", "-")
                self.root.mkdir()
                plan = self.plan(name)
                self.present(plan)
                self.reply(self.APPROVE)
                self.assertTrue(self.approved(plan))
                action(next(self.root.rglob(f"approval-{plan['plan_sha256']}.json")))
                with self.assertRaises(ApprovalOrderError):
                    approval_order.require_recorded_approval(self.root, plan)
        with self.subTest("deleted plan registration"):
            self.root = self.root / "no-registration"
            self.root.mkdir()
            plan = self.plan("no registration")
            self.present(plan)
            self.reply(self.APPROVE)
            self.assertTrue(self.approved(plan))
            next(self.root.rglob("plan-*.json")).unlink()
            with self.assertRaisesRegex(ApprovalOrderError, "not registered"):
                approval_order.require_recorded_approval(self.root, plan)
        with self.subTest("damaged plan registration"):
            self.root = self.root / "registration"
            self.root.mkdir()
            plan = self.plan("registration")
            path = next(self.root.rglob("plan-*.json"))
            path.write_text("{}", encoding="utf-8")
            self.present(plan)
            self.reply(self.APPROVE)
            self.assertFalse(self.approved(plan))
        with self.subTest("damaged session"):
            self.root = self.root / "session"
            self.root.mkdir()
            plan = self.plan("session")
            self.present(plan)
            next(self.root.rglob("session-*.json")).write_text("{}", encoding="utf-8")
            self.reply(self.APPROVE)
            self.assertFalse(self.approved(plan))

    def test_registering_an_ended_plan_again_needs_a_new_approval(self):
        plan = self.plan()
        self.present(plan)
        self.reply(self.APPROVE)
        approval_order.register_plan(self.root, plan, self.text(plan))
        self.assertTrue(self.approved(plan))
        self.reply("差し戻す")
        approval_order.register_plan(self.root, plan, self.text(plan))
        self.assertFalse(self.approved(plan))
        self.present(plan)
        self.reply(self.APPROVE)
        self.assertTrue(self.approved(plan))

    def test_events_without_a_registered_plan_write_nothing(self):
        for cwd in (self.root, self.root / "missing", Path("relative")):
            self.assertIsNone(self.event("Stop", cwd=cwd, last_assistant_message="x", stop_hook_active=False))
            self.assertIsNone(self.event("UserPromptSubmit", cwd=cwd, prompt=self.APPROVE))
        self.assertEqual([], list(self.root.rglob("*")))

    def test_events_find_the_checkout_from_a_subfolder_but_not_from_another_checkout(self):
        plan = self.plan()
        inner, other = self.root / "docs" / "deep", self.root / "other"
        inner.mkdir(parents=True)
        (other / ".git").mkdir(parents=True)
        self.present(plan, cwd=other)
        self.reply(self.APPROVE, cwd=other)
        self.assertFalse(self.approved(plan))
        self.present(plan, cwd=inner)
        self.reply(self.APPROVE, cwd=inner)
        self.assertTrue(self.approved(plan))

    def test_the_hook_program_reports_a_failure_without_blocking(self):
        plan = self.plan()
        program = ("import sys; sys.path.insert(0, sys.argv.pop(1)); "
                   "from p_ases.approval_order import hook_main; raise SystemExit(hook_main())")

        def run(data: bytes):
            return subprocess.run([sys.executable, "-I", "-c", program, str(ROOT / "runtime")], input=data,
                                  cwd=self.root, capture_output=True, check=False)

        def event(name, **fields):
            return run(json.dumps({"session_id": "one", "cwd": str(self.root), "hook_event_name": name,
                                   **fields}, ensure_ascii=False).encode("utf-8"))

        for data in (b"", b"[]", b"{", b"\xff"):
            result = run(data)
            self.assertEqual((1, b""), (result.returncode, result.stdout))
            self.assertIn(b"was not recorded", result.stderr)
        self.assertEqual(1, event("PreToolUse").returncode)
        self.assertEqual(1, event("PreToolUse", tool_name="Bash").returncode)
        shown = event("Stop", stop_hook_active=False, last_assistant_message=self.text(plan))
        self.assertEqual((0, b""), (shown.returncode, shown.stdout), shown.stderr)
        replied = event("UserPromptSubmit", prompt=self.APPROVE)
        self.assertEqual((0, b""), (replied.returncode, replied.stdout), replied.stderr)
        self.assertTrue(self.approved(plan))

    def ask(self, plan, *, tool: str = "call-1", value: dict | None = None, **fields):
        value = approval_order.approval_question(self.text(plan)) if value is None else value
        return self.event("PreToolUse", tool_name="AskUserQuestion", tool_use_id=tool, tool_input=value, **fields)

    def select(self, plan, label, *, tool: str = "call-1", value: dict | None = None, response=None, **fields):
        value = approval_order.approval_question(self.text(plan)) if value is None else value
        answers = {value["questions"][0]["question"]: label}
        return self.event("PostToolUse", tool_name="AskUserQuestion", tool_use_id=tool,
                          tool_input={**value, "answers": answers},
                          tool_response={**value, "answers": answers} if response is None else response, **fields)

    def assertRefused(self, answer):
        decision = answer["hookSpecificOutput"]
        self.assertEqual(("PreToolUse", "deny"), (decision["hookEventName"], decision["permissionDecision"]))
        self.assertIn("approval_question", decision["permissionDecisionReason"])

    def assertUnrecorded(self, answer):
        context = answer["hookSpecificOutput"]
        self.assertEqual("PostToolUse", context["hookEventName"])
        self.assertIn("not recorded as an approval", context["additionalContext"])

    def test_a_selected_approval_without_a_record_returns_a_reason(self):
        plan = self.plan()
        value = approval_order.approval_question(self.text(plan))
        answers = {"answers": {self.text(plan): self.APPROVE}}
        remark = {"annotations": {self.text(plan): {"notes": "まだ待って"}}}
        for tool_input, response in (
                ({**value, "response": "待って"}, answers), ({**value, **remark}, answers), (value, {**answers, **remark}),
                ({**value, "answers": {self.text(plan): "あとで"}}, answers), (answers, answers)):
            with self.subTest(tool_input=tool_input, response=response):
                self.ask(plan)
                self.assertUnrecorded(self.event("PostToolUse", tool_name="AskUserQuestion", tool_use_id="call-1",
                                                 tool_input=tool_input, tool_response=response))
                self.assertFalse(self.approved(plan))
        self.ask(plan)
        self.assertUnrecorded(self.select(plan, [self.APPROVE]))
        self.assertFalse(self.approved(plan))
        # A rejection next to the approval is recorded, so no reason is needed.
        for tool in ("call-1", "call-2"):
            self.ask(plan)
            self.assertIsNone(self.event(
                "PostToolUse", tool_name="AskUserQuestion", tool_use_id=tool, tool_input=value,
                tool_response={**answers, "response": "差し戻す"}))
            self.assertRefused(self.ask(plan))
            approval_order.register_plan(self.root, plan, self.text(plan))
        # A typed phrase in a dialog for another approval is not about a plan.
        release = {"questions": [{"question": "release しますか？", "options": [{"label": "release を承認する"}]}]}
        self.assertIsNone(self.select(plan, "承認する", tool="call-3", value=release))
        # The hook before the dialog failed, so no dialog is recorded.
        self.assertUnrecorded(self.select(plan, self.APPROVE))
        self.ask(plan)
        self.assertIsNone(self.select(plan, "あとで"))

    def test_a_rejection_in_the_first_of_two_dialogs_counts(self):
        earlier, first, second = self.plan("e", issue=100), self.plan(), self.plan("b", issue=102)
        self.ask(earlier)
        self.select(earlier, self.APPROVE)
        self.ask(first, tool="call-1")
        self.ask(second, tool="call-2")
        self.assertIsNone(self.select(first, "差し戻す", tool="call-1"))
        self.assertFalse(self.approved(earlier))
        self.assertRefused(self.ask(first))
        # It also counts when the plan of the first dialog is damaged or was replaced.
        for number, change in enumerate(("damaged", "replaced")):
            with self.subTest(change):
                before, old = self.plan(f"before{number}", issue=110 + number), self.plan(f"old{number}", issue=120 + number)
                self.ask(before)
                self.select(before, self.APPROVE)
                self.assertTrue(self.approved(before))
                self.ask(old, tool="call-1")
                self.ask(self.plan(f"other{number}", issue=130 + number), tool="call-2")
                record = approval_order._path(self.root, "plan", old["plan_sha256"])
                if change == "damaged":
                    record.write_text("{", encoding="utf-8")
                else:
                    self.plan(f"new{number}", issue=120 + number)
                self.select(old, "差し戻す", tool="call-1")
                self.assertFalse(self.approved(before))
                record.unlink()
        # A rejection in a dialog of another question changes nothing.
        third = self.plan("c", issue=103)
        self.ask(third)
        value = {"questions": [{"question": "色は？", "options": [{"label": "青"}]}]}
        self.select(third, "差し戻す", tool="call-9", value=value)
        self.select(third, self.APPROVE)
        self.assertTrue(self.approved(third))

    def test_a_hook_that_runs_twice_reports_no_missing_record(self):
        plan = self.plan()
        for _run in range(2):
            self.assertIsNone(self.ask(plan))
        for _run in range(2):
            self.assertIsNone(self.select(plan, self.APPROVE))
            self.assertTrue(self.approved(plan))

    def test_a_dialog_that_is_not_recorded_returns_a_reason_after_an_earlier_approval(self):
        # Another session gave the approval.
        plan = self.plan()
        self.ask(plan, session="two")
        self.select(plan, self.APPROVE, session="two")
        self.assertUnrecorded(self.select(plan, self.APPROVE))
        # The owner added a remark.
        self.ask(plan)
        self.select(plan, self.APPROVE)
        answers = {"answers": {self.text(plan): self.APPROVE}}
        self.assertUnrecorded(self.event(
            "PostToolUse", tool_name="AskUserQuestion", tool_use_id="call-2",
            tool_input=approval_order.approval_question(self.text(plan)), tool_response={**answers, "response": "待って"}))
        # The owner rejected the approved plan while its dialog was open again.
        self.ask(plan, tool="call-3")
        self.reply("差し戻す")
        self.assertUnrecorded(self.select(plan, self.APPROVE, tool="call-3"))
        self.assertFalse(self.approved(plan))
        # A damaged approval is no approval.
        other = self.plan("b", issue=102)
        self.ask(other)
        self.select(other, self.APPROVE)
        approval_order._path(self.root, "approval", other["plan_sha256"]).write_text("{", encoding="utf-8")
        self.assertUnrecorded(self.select(other, self.APPROVE))

    def test_a_damaged_plan_returns_a_reason_only_for_a_selected_approval(self):
        plan = self.plan()
        for failure in ("damaged", "not written"):
            for label in (self.APPROVE, "差し戻す"):
                with self.subTest(failure=failure, label=label), contextlib.redirect_stderr(io.StringIO()) as errors:
                    approval_order.register_plan(self.root, plan, self.text(plan))
                    self.ask(plan)
                    if failure == "damaged":
                        approval_order._path(self.root, "plan", plan["plan_sha256"]).write_text("{", encoding="utf-8")
                        broken = contextlib.nullcontext()
                    else:
                        broken = patch("p_ases.approval_order._save_session", side_effect=OSError("disk"))
                    with broken:
                        if label == self.APPROVE:
                            self.assertUnrecorded(self.select(plan, label))
                            self.assertIn("approval order was not recorded", errors.getvalue())
                        else:
                            self.assertRaises((ApprovalOrderError, OSError), self.select, plan, label)
                    self.assertFalse(self.approved(plan))

    def test_an_approval_phrase_as_a_button_opens_when_no_plan_waits(self):
        value = {"questions": [{"question": "色は？", "options": [{"label": "承認する"}]}]}
        plan = self.plan()
        self.assertIn("no plan output", self.ask(plan, value=value)["hookSpecificOutput"]["permissionDecisionReason"])
        self.ask(plan)
        self.select(plan, self.APPROVE)
        self.assertIsNone(self.ask(plan, value=value))
        approval_order._end_plan(self.root, plan["plan_sha256"], "rejected")
        self.assertIsNone(self.ask(plan, value=value))

    def test_a_dialog_without_an_answer_cannot_repeat_the_hold(self):
        plan = self.plan()
        self.assertEqual("block", self.stop(self.text(plan))["decision"])
        for response in (None, {"answers": {}}, {"answers": {self.text(plan): " "}}):
            self.assertIsNone(self.ask(plan))
            if response is not None:
                self.event("PostToolUse", tool_name="AskUserQuestion", tool_use_id="call-1",
                           tool_input=approval_order.approval_question(self.text(plan)), tool_response=response)
            self.assertIsNone(self.stop("できませんでした。", active=True))

    def test_a_message_ends_the_hold_when_nothing_else_is_recorded(self):
        plan = self.plan()
        self.head.return_value = "9" * 40
        self.assertEqual("block", self.stop(self.text(plan))["decision"])
        self.assertIsNone(self.stop("終わりました。"))
        self.reply("続けて")
        self.assertEqual("block", self.stop(self.text(plan))["decision"])

    def test_a_missing_approval_names_the_dialog(self):
        with self.assertRaisesRegex(ApprovalOrderError, "APPROVAL_ORDER_MISSING.*`approval_question`"):
            approval_order.require_recorded_approval(self.root, self.plan())

    def test_the_button_of_the_exact_dialog_approves_the_plan(self):
        for number, typed in enumerate((self.APPROVE, " 承認する\n")):
            with self.subTest(typed):
                plan, other = self.plan(f"a{number}", issue=201 + number), self.plan(f"b{number}", issue=301 + number)
                self.assertIsNone(self.ask(plan))
                self.assertFalse(self.approved(plan))
                self.assertIsNone(self.select(plan, typed))
                self.assertTrue(self.approved(plan))
                self.assertFalse(self.approved(other))
                record = approval_order.require_recorded_approval(self.root, plan)
                self.assertEqual("host_question", record["channel"])
                self.assertLessEqual(record["presented_at"], record["approved_at"])
                self.assertEqual(hashlib.sha256(self.text(plan).encode()).hexdigest(), record["presentation_sha256"])
        self.assertNotIn("承認する\n\"", self.files())

    def test_a_host_may_change_line_ends_and_leave_out_a_false_value(self):
        plan = self.plan()
        value = approval_order.approval_question(self.text(plan).replace("\n", " \r\n"))
        value["questions"][0].pop("multiSelect")
        self.assertIsNone(self.ask(plan, value=value))
        self.select(plan, self.APPROVE, value=value)
        self.assertTrue(self.approved(plan))

    def test_every_other_answer_of_the_dialog_approves_nothing(self):
        plan = self.plan()
        question = self.text(plan)
        responses = ({}, None, [], {"answers": None}, {"answers": {}}, {"answers": {"別の質問": self.APPROVE}},
                     {"answers": {question: None}}, {"answers": {question: [self.APPROVE]}},
                     {"answers": {question: self.APPROVE, "別の質問": self.APPROVE}},
                     {"answers": {question: self.APPROVE}, "response": "やっぱり待って"},
                     {"answers": {question: self.APPROVE}, "annotations": {question: {"notes": "まだ待って"}}})
        for response in (*responses, *({"answers": {question: text}} for text in (
                "", "少し直して", self.APPROVE + "。でも待って", "この計画を承認する, 差し戻す"))):
            with self.subTest(response):
                self.ask(plan)
                self.event("PostToolUse", tool_name="AskUserQuestion", tool_use_id="call-1",
                           tool_input=approval_order.approval_question(question), tool_response=response)
                self.assertFalse(self.approved(plan))
                # The dialog ended, so the same identifier approves nothing later.
                self.select(plan, self.APPROVE)
                self.assertFalse(self.approved(plan))

    def test_only_the_recorded_dialog_of_the_session_counts(self):
        plan, other = self.plan(), self.plan("b", issue=102)
        self.select(plan, self.APPROVE)
        self.ask(plan)
        self.select(plan, self.APPROVE, tool="call-2")
        self.select(plan, self.APPROVE, session="two")
        self.select(other, self.APPROVE, tool="call-3")
        self.assertFalse(self.approved(plan) or self.approved(other))
        self.select(other, self.APPROVE)
        self.assertFalse(self.approved(plan) or self.approved(other))
        # A dialog that stayed open past the end of the answer is not valid either.
        self.ask(plan)
        self.answer("終わりました。")
        self.select(plan, self.APPROVE)
        self.assertFalse(self.approved(plan))

    def test_a_dialog_that_changed_after_its_check_approves_nothing(self):
        plan = self.plan()
        value = approval_order.approval_question(self.text(plan))
        value["questions"][0]["options"][0]["description"] = "何も起きません"
        self.ask(plan)
        self.select(plan, self.APPROVE, value=value)
        self.assertFalse(self.approved(plan))

    def test_a_replaced_plan_is_not_approved_by_its_open_dialog(self):
        plan = self.plan()
        self.ask(plan)
        newer = self.plan("newer")
        self.select(plan, self.APPROVE)
        self.assertFalse(self.approved(plan) or self.approved(newer))

    def test_a_dialog_that_differs_from_the_exact_input_does_not_open(self):
        plan, other = self.plan(), self.plan("b", issue=102)
        exact = approval_order.approval_question(self.text(plan))

        def changed(edit):
            value = json.loads(json.dumps(exact))
            edit(value, value["questions"][0])
            return value

        variants = {
            "own question": changed(lambda _value, row: row.update(question="承認しますか？")),
            "added text": changed(lambda _value, row: row.update(question=row["question"] + "\n急いでください")),
            "shorter text": changed(lambda _value, row: row.update(question=row["question"][5:])),
            "other button": changed(lambda _value, row: row["options"][1].update(label="あとで")),
            "other buttons": changed(lambda _value, row: row.update(options=[{"label": "はい"}, {"label": "いいえ"}])),
            "other description": changed(lambda _value, row: row["options"][0].update(description="何も起きません")),
            "one button": changed(lambda _value, row: row["options"].pop()),
            "several answers": changed(lambda _value, row: row.update(multiSelect=True)),
            "preview": changed(lambda _value, row: row["options"][0].update(preview="別の内容")),
            "second question": changed(lambda value, _row: value["questions"].append(
                {"question": "色は？", "options": [{"label": "青"}]})),
            "second plan": changed(lambda value, _row: value["questions"].extend(
                approval_order.approval_question(self.text(other))["questions"])),
            "written answer": changed(lambda value, row: value.update(answers={row["question"]: self.APPROVE})),
            "other header": changed(lambda _value, row: row.update(header="確認")),
            "similar button": changed(lambda _value, row: row["options"][0].update(label=self.APPROVE + "（推奨）")),
            "spaces at the button": changed(lambda _value, row: (row.update(question="承認しますか？"),
                                                                row["options"][0].update(label=f" {self.APPROVE} "))),
            "own similar button": {"questions": [{"question": "承認？", "options": [{"label": self.APPROVE + "（推奨）"}]}]},
            "own approval button": {"questions": [{"question": "#101 を承認しますか？", "options": [{"label": "承認する"}]}]},
            "additional field": changed(lambda value, _row: value.update(metadata={})),
        }
        for name, value in variants.items():
            with self.subTest(name):
                self.assertRefused(self.ask(plan, value=value))
                self.select(plan, self.APPROVE, value=value)
                self.assertFalse(self.approved(plan))
        for tool in (None, "", 1):
            self.assertRefused(self.ask(plan, tool=tool))
        approval_order.register_plan(self.root, self.plan("c", register=False), self.text(self.plan("c", register=False)))
        self.assertRefused(self.ask(plan))

    def test_dialogs_for_other_questions_stay_as_they_are(self):
        plan = self.plan()
        self.present(plan)
        before = self.files()
        for value in ({"questions": [{"question": "色は？", "options": [{"label": "青"}, {"label": "release を承認する"}]}]},
                      {"questions": []}, {"questions": ["x"]}, {}, None, {"questions": [{"options": [1, {"label": 2}]}]}):
            with self.subTest(value):
                self.assertIsNone(self.event("PreToolUse", tool_name="AskUserQuestion", tool_use_id="x", tool_input=value))
                self.assertIsNone(self.event("PostToolUse", tool_name="AskUserQuestion", tool_use_id="x",
                                             tool_input=value, tool_response={"answers": {"色は？": "release を承認する"}}))
        self.assertEqual(before, self.files())
        self.assertFalse(self.approved(plan))

    def test_the_rejection_button_has_the_effect_of_a_rejection_message(self):
        plan, earlier = self.plan(), self.plan("b", issue=102)
        self.ask(earlier)
        self.select(earlier, self.APPROVE)
        self.ask(plan)
        self.select(plan, "差し戻す")
        self.assertFalse(self.approved(plan) or self.approved(earlier))
        self.assertRefused(self.ask(plan))

    def test_a_message_during_the_dialog_ends_it_only_when_it_rejects(self):
        plan = self.plan()
        self.ask(plan)
        self.reply("<task-notification>完了</task-notification>")
        self.reply(self.APPROVE)
        self.assertFalse(self.approved(plan))
        self.select(plan, self.APPROVE)
        self.assertTrue(self.approved(plan))
        second = self.plan("second", issue=102)
        self.ask(second)
        self.reply("差し戻す")
        self.assertRefused(self.ask(second))

    def test_a_rejection_message_ends_the_open_dialog_at_every_source_head(self):
        for number, when in enumerate(("same", "moved")):
            with self.subTest(when):
                self.head.return_value = "2" * 40
                plan = self.plan(when, issue=110 + number)
                self.ask(plan)
                self.head.return_value = "2" * 40 if when == "same" else "9" * 40
                self.reply("差し戻す")
                session = next(approval_order._folder(self.root).glob("session-*.json"))
                self.assertIsNone(json.loads(session.read_text(encoding="utf-8"))["asked"])
                self.select(plan, self.APPROVE)
                self.assertFalse(self.approved(plan))
                self.head.return_value = "2" * 40
                self.assertRefused(self.ask(plan))
                # The same plan can be registered again. The old dialog still approves nothing.
                approval_order.register_plan(self.root, plan, self.text(plan))
                self.select(plan, self.APPROVE)
                self.assertFalse(approval_order._path(self.root, "approval", plan["plan_sha256"]).exists())

    def test_a_rejection_during_the_dialog_withdraws_an_approval_of_another_session(self):
        plan = self.plan()
        self.ask(plan, session="two")
        self.select(plan, self.APPROVE, session="two")
        self.assertTrue(self.approved(plan))
        self.ask(plan)
        self.reply("差し戻す")
        self.assertFalse(self.approved(plan))

    def test_a_dialog_from_before_a_new_registration_writes_no_approval(self):
        plan = self.plan()
        self.ask(plan)
        approval_order._end_plan(self.root, plan["plan_sha256"], "replaced")
        approval_order.register_plan(self.root, plan, self.text(plan))
        self.select(plan, self.APPROVE)
        self.assertFalse(approval_order._path(self.root, "approval", plan["plan_sha256"]).exists())
        self.ask(plan)
        self.select(plan, self.APPROVE)
        self.assertTrue(self.approved(plan))

    def test_a_rejection_in_the_dialog_counts_in_every_state(self):
        def damaged(plan):
            approval_order._path(self.root, "plan", plan["plan_sha256"]).write_text("{", encoding="utf-8")

        def registered_again(plan):
            approval_order.register_plan(self.root, plan, self.text(plan) + "追加")

        for number, change in enumerate((None, damaged, registered_again)):
            for button, response in enumerate((None, {"answers": {}, "response": "差し戻す"},
                                               {"answers": {"x": "差し戻す"}, "annotations": {"x": {"notes": "理由"}}})):
                with self.subTest(change=number, response=response):
                    index = 10 * number + button
                    earlier = self.plan(f"e{index}", issue=400 + index)
                    self.ask(earlier)
                    self.select(earlier, self.APPROVE)
                    self.assertTrue(self.approved(earlier))
                    plan = self.plan(f"p{index}", issue=500 + index)
                    self.ask(plan)
                    if change is not None:
                        change(plan)
                    try:
                        if response is None:
                            self.select(plan, "差し戻す")
                        else:
                            self.event("PostToolUse", tool_name="AskUserQuestion", tool_use_id="call-1",
                                       tool_input=approval_order.approval_question(self.text(plan)),
                                       tool_response=response)
                    except ApprovalOrderError:
                        self.assertIs(damaged, change)
                    self.assertFalse(self.approved(earlier))
                    if change is damaged:
                        approval_order._path(self.root, "plan", plan["plan_sha256"]).unlink()

    def test_the_dialog_replaces_an_earlier_presentation_as_text(self):
        plan = self.plan()
        self.present(plan)
        self.ask(plan)
        self.reply(self.APPROVE)
        self.assertFalse(self.approved(plan))

    def test_a_plan_of_another_source_head_gets_no_dialog(self):
        plan = self.plan()
        self.head.return_value = "9" * 40
        self.assertIn("Create the plan again", self.ask(plan)["hookSpecificOutput"]["permissionDecisionReason"])
        self.assertIn("Create the plan again", self.stop(self.text(plan))["reason"])
        self.assertIsNone(self.stop("終わりました。"))

    def stop(self, text, active=False, dialog=True):
        return approval_order.handle_event({
            "hook_event_name": "Stop", "session_id": "one", "cwd": str(self.root),
            "last_assistant_message": text, "stop_hook_active": active}, dialog=dialog)

    def test_the_answer_is_held_back_again_after_each_dialog_and_message(self):
        plan, other = self.plan(), self.plan("b", issue=102)
        two = self.stop(self.text(plan) + "\n" + self.text(other))["reason"]
        self.assertIn("approval_question", two)
        self.assertNotIn("end the answer", two)
        self.ask(plan)
        self.select(plan, "リスクは何ですか？")
        # The host still reports that it continues after a held answer.
        self.assertEqual("block", self.stop("リスクはありません。", active=True)["decision"])
        self.assertIsNone(self.stop("リスクはありません。", active=True))
        self.reply("わかりました。")
        self.assertEqual("block", self.stop("次に進みます。")["decision"])
        self.ask(plan)
        self.select(plan, "あとで決める")
        self.assertIn("asked to wait or to stop and has sent no message since", self.stop("お待ちします。")["reason"])
        self.assertIsNone(self.stop("お待ちします。", active=True))

    def test_a_host_with_the_dialog_holds_back_a_request_without_buttons(self):
        plan = self.plan()
        stop = self.stop
        self.assertIsNone(stop("まだ何も頼んでいません。"))
        held = stop(self.text(plan))
        self.assertEqual("block", held["decision"])
        value = json.loads(next(line for line in held["reason"].splitlines() if line.startswith("{")))
        self.assertEqual(approval_order.approval_question(self.text(plan)), value)
        self.assertIsNone(self.ask(plan, value=value))
        self.select(plan, "リスクは？")
        # The owner asked a question. The next answer must offer the buttons again, but only once.
        self.assertEqual("block", stop("質問への答えです。")["decision"])
        self.assertIsNone(stop("質問への答えです。", active=True))
        # A session without the tool ends with the text, and the message of the owner still counts.
        self.assertIsNone(stop(self.text(plan), active=True))
        self.reply(self.APPROVE)
        self.assertTrue(self.approved(plan))
        self.assertIsNone(stop(self.text(plan)))

    def test_a_session_record_of_the_older_schema_counts_as_empty(self):
        plan = self.plan()
        self.ask(plan)
        path = next(approval_order._folder(self.root).glob("session-*.json"))
        old = {key: value for key, value in json.loads(path.read_text(encoding="utf-8")).items()
               if key != "record_sha256"}
        v1 = {**{key: value for key, value in old.items() if key not in ("asked", "held")},
              "schema": "PASES_APPROVAL_ORDER_SESSION_V1"}
        for record in (v1, {**old, "asked": {"plan_sha256": plan["plan_sha256"]}}, {**old, "asked": "x"}):
            approval_order.write_record(self.root, path, record)
            self.assertUnrecorded(self.select(plan, self.APPROVE))
            self.assertFalse(self.approved(plan))
        self.ask(plan)
        self.select(plan, self.APPROVE)
        self.assertTrue(self.approved(plan))

    def test_the_hook_program_of_the_package_records_a_button(self):
        # The program runs in its own process, so the source HEAD must be a real one.
        git = ["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        subprocess.run([*git, "commit", "-q", "--allow-empty", "--no-gpg-sign", "-m", "start"], check=True)
        head = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
        plan = {**self.plan(register=False), "source_head_sha40": head}
        approval_order.register_plan(self.root, plan, self.text(plan))
        hooks = json.loads((ROOT / "adapters/claude/hooks.json").read_text(encoding="utf-8"))["hooks"]
        value = approval_order.approval_question(self.text(plan))

        def event(name, hooks=hooks, **fields):
            (entry,) = hooks[name]
            _python, *arguments = shlex.split(entry["hooks"][0]["command"])
            arguments = [str(ROOT / "runtime") if item.endswith("_ROOT}/runtime") else item for item in arguments]
            result = subprocess.run([sys.executable, *arguments], cwd=self.root, capture_output=True, check=False,
                                    input=json.dumps({"session_id": "one", "cwd": str(self.root),
                                                      "hook_event_name": name, **fields}).encode("utf-8"))
            self.assertEqual((0, b""), (result.returncode, result.stderr))
            return json.loads(result.stdout) if result.stdout else None

        codex = json.loads((ROOT / "adapters/openai/hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertIsNone(event("Stop", codex, stop_hook_active=False, last_assistant_message=self.text(plan)))
        dialog = {"tool_name": "AskUserQuestion", "tool_use_id": "call-1"}
        self.assertRefused(event("PreToolUse", **dialog, tool_input={**value, "answers": {}}))
        self.assertIsNone(event("PreToolUse", **dialog, tool_input=value))
        held = event("Stop", stop_hook_active=False, last_assistant_message=self.text(plan))
        self.assertIn("AskUserQuestion", held["reason"])
        self.assertIsNone(event("PreToolUse", **dialog, tool_input=value))
        answer = {**value, "answers": {value["questions"][0]["question"]: self.APPROVE}}
        self.assertIsNone(event("PostToolUse", **dialog, tool_input=answer, tool_response=answer))
        self.assertTrue(self.approved(plan))

    def test_the_terminal_records_only_a_typed_approval(self):
        plan = self.plan()
        for typed, expected in (("\n", False), ("", False), ("違います\n", False), (self.APPROVE + "\n", True)):
            screen = io.StringIO()
            self.assertIs(expected, approval_order.confirm_in_terminal(
                self.root, plan, stdin=io.StringIO(typed), stdout=screen))
            self.assertIn(self.text(plan), screen.getvalue())
            self.assertIs(expected, self.approved(plan))
        with self.assertRaisesRegex(ApprovalOrderError, "not registered"):
            approval_order.confirm_in_terminal(self.root, self.plan("unknown", register=False),
                                               stdin=io.StringIO(self.APPROVE), stdout=io.StringIO())
        self.plan("newer")
        with self.assertRaisesRegex(ApprovalOrderError, "replaced"):
            approval_order.confirm_in_terminal(self.root, plan, stdin=io.StringIO(self.APPROVE),
                                               stdout=io.StringIO())

    def test_a_rejection_in_the_terminal_ends_the_plan_like_a_host_event(self):
        plan = self.plan()
        self.present(plan)
        self.reply(self.APPROVE)
        self.assertTrue(self.approved(plan))
        self.assertFalse(approval_order.confirm_in_terminal(
            self.root, plan, stdin=io.StringIO("差し戻す\n"), stdout=io.StringIO()))
        with self.assertRaisesRegex(ApprovalOrderError, "rejected"):
            approval_order.require_recorded_approval(self.root, plan)
        waiting = self.plan("waiting")
        self.present(waiting)
        self.assertIsNotNone(self.answer("別の話です。"))
        approval_order.confirm_in_terminal(
            self.root, waiting, stdin=io.StringIO("差し戻す\n"), stdout=io.StringIO())
        self.assertIsNone(self.answer("別の話です。"))

    def test_the_presentation_can_be_read_from_an_output_without_japanese_letters(self):
        text = self.text(self.plan())
        for encoding in ("cp1252", "ascii", "utf-8"):
            with self.subTest(encoding):
                raw = io.BytesIO()
                stream = io.TextIOWrapper(raw, encoding=encoding, write_through=True)
                with contextlib.redirect_stdout(stream):
                    _json({"presentation": text})
                self.assertEqual({"presentation": text}, json.loads(raw.getvalue().decode(encoding)))

    def test_the_writer_checks_the_order_before_any_github_access(self):
        plan = {"repository": REPOSITORY, "operation": "USER_REVIEW", "target_issue_number": 101,
                "issue_number": 101}
        github = SimpleNamespace(repo=REPOSITORY)
        with patch("p_ases.owner_authorization._validate_plan", return_value=plan), \
                patch("p_ases.owner_authorization.worktree_clean", side_effect=AssertionError("too late")):
            with self.assertRaisesRegex(ApprovalOrderError, "stopped"):
                authorize_operator_reported_plan(
                    github, ROOT, plan, approval_check=Mock(side_effect=ApprovalOrderError("stopped")))
            with self.assertRaises(TypeError):
                authorize_operator_reported_plan(github, ROOT, plan)


SUMMARY = """# 本文

## Approval summary

### What changes

- 依頼が読みやすくなります。
- 取り込みの承認は
  1回で済みます。

### What stays the same

- 契約の承認は残ります。

### What to know

- なし

## Requirements
"""


class ApprovalSummaryTests(unittest.TestCase):
    def test_the_three_lists_are_read_in_both_languages(self):
        expected = (("依頼が読みやすくなります。", "取り込みの承認は1回で済みます。"), ("契約の承認は残ります。",), ("なし",))
        japanese = SUMMARY
        for english, name in (("Approval summary", "承認の要約"), ("What changes", "何が変わるか"),
                              ("What stays the same", "変わらないこと"), ("What to know", "知っておくこと")):
            japanese = japanese.replace(english, name)
        for text in (SUMMARY, SUMMARY.replace("\n", "\r\n"), japanese):
            summary = read_summary(text, "the contract")
            self.assertEqual(expected, (summary.changes, summary.unchanged, summary.notes))

    def test_an_incomplete_summary_is_refused(self):
        cases = {
            "no text": None, "no section": "# 本文\n", "two sections": SUMMARY + SUMMARY,
            "in a fence": "```\n" + SUMMARY + "```\n",
            "missing part": SUMMARY.replace("### What to know\n\n- なし\n", ""),
            "empty part": SUMMARY.replace("- 契約の承認は残ります。\n", ""),
            "repeated part": SUMMARY.replace("### What to know", "### What changes"),
            "unknown part": SUMMARY.replace("### What to know", "### Other"),
            "prose": SUMMARY.replace("- なし", "なし"),
            "nested list": SUMMARY.replace("- なし", "- なし\n  - 詳細"),
            "no change": SUMMARY.replace("- 依頼が読みやすくなります。\n- 取り込みの承認は\n  1回で済みます。", "- なし"),
            "commit SHA": SUMMARY.replace("- なし", "- HEAD " + "a" * 40),
            "digest": SUMMARY.replace("- なし", "- " + "a" * 64),
            "upper case SHA": SUMMARY.replace("- なし", "- HEAD " + "A" * 40),
            "short SHA": SUMMARY.replace("- なし", "- HEAD 2f6e7bb"),
            "comment ID": SUMMARY.replace("- なし", "- comment #7253466549"),
            "operation": SUMMARY.replace("- なし", "- ADC_APPROVE を実行"),
        }
        for name, text in cases.items():
            with self.subTest(name), self.assertRaises(ApprovalRequestError):
                read_summary(text, "the contract")


    def test_normal_words_numbers_and_joined_lines_are_kept(self):
        text = SUMMARY.replace("- なし", "- The list shows\n  new items.\n- 1,732 件、2027 年、feedback、#130、CODE_REVIEW")
        self.assertEqual(("The list shows new items.", "1,732 件、2027 年、feedback、#130、CODE_REVIEW"),
                         read_summary(text, "the contract").notes)


class ApprovalTextTests(unittest.TestCase):
    summary = read_summary(SUMMARY, "the contract")

    def check(self, text: str, *parts: str) -> None:
        for part in (*parts, "承認すると", REPLY):
            self.assertIn(part, text)
        self.assertTrue(text.endswith(REPLY))
        self.assertNotRegex(text, r"[0-9a-f]{40}")
        for operation in EFFECTS:
            self.assertNotIn(operation, text)

    def test_the_contract_request_shows_the_summary_and_the_complete_text(self):
        for operation in ("ADC_APPROVE", "ADC_SUPERSEDE"):
            self.check(contract_request(operation, issue=130, title="[P-ASES][P1] 読める依頼\n", link="https://x/1",
                                        summary=self.summary, file_name="adc.md", number=2),
                       "「読める依頼」（#130）", "依頼が読みやすくなります。", "契約の承認は残ります。", "](https://x/1)", "依頼の番号**：2")
        text = contract_request("ADC_APPROVE", issue=130, title=None, link=None, summary=self.summary,
                                file_name="adc.md", number=1)
        self.check(text, "添付の `adc.md`")
        self.assertNotIn("](", text)

    def test_the_review_request_names_the_merge_the_checks_and_what_is_left(self):
        values = {"issue": 130, "title": "依頼", "pr": 131, "pr_url": "https://x/131", "base": "main",
                  "summary": self.summary, "checks": 12, "ci": ["ubuntu", "windows"],
                  "number": 1}
        text = review_request(**values, review_limited=False, explained=[])[0]
        self.check(text, "[PR #131](https://x/131)", "12件すべて合格", "ubuntu、windows", "直せる指摘は残っていません",
                   "main に取り込み", "Issue #130 を閉じます", "改めて求めません", "**知っておくこと**\n- なし")
        text = review_request(**values, review_limited=True, explained=["R-01（重大度 D）"])[0]
        self.check(text, "確認できていません", "直せない指摘が残っています：R-01（重大度 D）")
        self.assertNotIn("- なし", text)

    REVIEW = {"issue": 130, "title": "依頼", "pr": 131, "pr_url": "https://x/131", "base": "main", "ci": ["ubuntu"]}

    def sized(self, length):
        """Return a summary whose longest request for a review has exactly this length."""
        def build(count):
            return read_summary(SUMMARY.replace("- なし", "- " + "長" * count), "the contract")
        return build(1 + length - request_length(longest_review_request(**self.REVIEW, summary=build(1))))

    def test_the_limit_counts_utf16_units_and_names_both_numbers(self):
        self.assertEqual(4, request_length("長a😀"))
        check_length("a" * (REQUEST_LIMIT - 2) + "😀", "the contract")
        with self.assertRaisesRegex(ApprovalRequestError, "the contract has 1,901 characters.*at most 1,900.*shorten"):
            check_length("a" * (REQUEST_LIMIT - 1) + "😀", "the contract")
        text = longest_review_request(**self.REVIEW, summary=self.sized(REQUEST_LIMIT))
        self.assertEqual(text, check_length(text, "the pull request"))
        with self.assertRaises(ApprovalRequestError):
            check_length(longest_review_request(**self.REVIEW, summary=self.sized(REQUEST_LIMIT + 1)), "the pull request")

    def test_no_real_request_is_longer_than_the_early_one(self):
        for title in (None, "[x] 読める依頼", "題" * 400):
            early = request_length(longest_contract_request(
                repository=REPOSITORY, issue=130, title=title, summary=self.summary))
            for operation in ("ADC_APPROVE", "ADC_SUPERSEDE"):
                for number in (1, 99_999):
                    for link in (None, f"https://github.com/{REPOSITORY}/issues/130#issuecomment-999999999999"):
                        with self.subTest(operation, number=number, link=link):
                            self.assertLessEqual(request_length(contract_request(
                                operation, issue=130, title=title, summary=self.summary, link=link,
                                file_name=f"contract-130-request-{number}.md", number=number)), early)
        values = {"repository": REPOSITORY, "issue": 130, "summary": read_summary(
            SUMMARY.replace("- なし", "- " + "長" * 1_400), "the contract")}
        space = title_space(**values)
        self.assertLess(space, 256)
        self.assertEqual(REQUEST_LIMIT, request_length(longest_contract_request(**values, title="題" * space)))
        summary = self.sized(REQUEST_LIMIT)
        for limited in (True, False):
            for explained in ([], ["短い"], ["短い"] * 999, ["長" * 300] * 3):
                with self.subTest(limited=limited, explained=len(explained)):
                    text, complete = review_request(**self.REVIEW, summary=summary, checks=99_999, number=99_999,
                                                    review_limited=limited, explained=explained)
                    self.assertLessEqual(request_length(text), REQUEST_LIMIT)
                    if not complete:
                        self.assertIn(f"直せない指摘が{len(explained)}件残っています。説明の全文は、この依頼の前に会話で", text)

    def test_every_other_operation_has_a_readable_request(self):
        for operation in EFFECTS:
            self.check(other_request(operation, issue=7, title="作業", pr=8, number=1,
                                     facts=["理由 " + "a" * 64, "comment #7253466549 2f6e7bb\n次の行", "長" * 400]),
                       "「作業」（#7、PR #8）", "- 理由 （識別子）", "- comment #（識別子） （識別子） 次の行",
                       "長…", EFFECTS[operation])
        self.assertNotIn("知っておくこと", other_request("ISSUE_CLOSE", issue=7, title="作業", pr=None, number=1))
        self.assertIn("含みません", EFFECTS["USER_REVIEW"])


class ApprovalRequestGitHub:
    repo = REPOSITORY

    def __init__(self):
        self.comments: list[dict] = []
        self.writes, self.fail, self.state, self.change = 0, False, "open", str
        self.body = SUMMARY

    def repository_metadata(self):
        return {"id": 1, "full_name": REPOSITORY, "owner": {"id": 5, "login": "puchinya", "type": "User"}}

    def authenticated_user(self):
        return {"id": 5, "login": "puchinya", "type": "User"}

    def issue(self, number):
        return {"number": number, "title": "[x] 読める依頼", "state": self.state, "labels": [],
                "repository_url": f"https://api.github.com/repos/{REPOSITORY}"}

    def pull_request(self, number):
        return {"number": number, "body": self.body, "base": {"ref": "main"}}

    def collaborator_permission(self, login):
        return {"permission": "none", "user": {"id": 6, "login": login, "type": "User"}}

    def issue_comments(self, number):
        return list(self.comments)

    def create_issue_comment(self, number, body):
        self.writes += 1
        row = {"id": 900 + self.writes, "body": self.change(body), "user": {"id": 5, "login": "puchinya", "type": "User"}}
        self.comments.append(row)
        if self.fail:
            raise GitHubError("timeout")
        return row


class ApprovalProposalTests(unittest.TestCase):
    data = SUMMARY.encode("utf-8")

    def setUp(self):
        self.github = ApprovalRequestGitHub()
        for target in ("p_ases.adc.parse_adc", "p_ases.adc._require_current_publisher"):
            patcher = patch(target)
            patcher.start()
            self.addCleanup(patcher.stop)

    def propose(self):
        return propose_adc(self.github, 130, self.data)

    def test_the_same_contract_is_shown_once_with_a_link(self):
        link = (901, f"https://github.com/{REPOSITORY}/issues/130#issuecomment-901")
        self.assertIsNone(find_proposal(self.github, 130, self.data))
        self.assertEqual(link, self.propose())
        self.assertEqual(link, self.propose())
        self.assertEqual(1, self.github.writes)
        body = self.github.comments[0]["body"]
        self.assertTrue(body.startswith("> **承認前の契約案です。**"))
        self.assertEqual(self.data, body.removeprefix(PROPOSAL_HEADER).encode("utf-8"))

    def test_a_proposal_does_not_start_the_phases_of_an_issue_without_a_label(self):
        self.propose()
        require_unstarted_issue(self.github, 130, "a" * 40)
        self.github.comments.append({"id": 950, "body": "<!-- PASES_UNKNOWN_V1 -->\n"})
        with self.assertRaisesRegex(PhaseEvidenceError, "already left requirements"):
            require_unstarted_issue(self.github, 130, "a" * 40)

    def test_only_an_unchanged_comment_of_the_owner_counts(self):
        self.propose()
        row = self.github.comments[0]
        for change in ({"body": row["body"] + "x"}, {"user": {"id": 6, "login": "other", "type": "User"}}):
            with self.subTest(change=list(change)):
                self.github.comments = [{**row, **change}]
                self.assertIsNone(find_proposal(self.github, 130, self.data))

    def test_an_unconfirmed_write_is_read_back_and_not_repeated(self):
        self.github.fail = True
        self.assertEqual(901, self.propose()[0])
        self.github.comments, self.github.change = [], lambda body: body + "x"
        with self.assertRaisesRegex(ADCError, "no retry"):
            self.propose()
        self.github.fail = False
        with self.assertRaisesRegex(ADCError, "differs"):
            self.propose()
        self.assertEqual(3, self.github.writes)

    def test_a_closed_issue_is_refused_before_the_write(self):
        self.github.state = "closed"
        with self.assertRaisesRegex(ADCError, "open Issue"):
            self.propose()
        self.assertEqual(0, self.github.writes)

    def test_a_person_without_the_permission_to_publish_writes_nothing(self):
        with patch("p_ases.adc._require_current_publisher", side_effect=ADCError("no permission")) as check:
            with self.assertRaisesRegex(ADCError, "no permission"):
                self.propose()
        check.assert_called_once()
        self.assertEqual(0, self.github.writes)

    def test_the_command_checks_the_summary_before_the_write(self):
        with tempfile.TemporaryDirectory() as folder, patch("p_ases.cli.GitHub", return_value=self.github), \
                patch("p_ases.cli.validate_approval_ready_adc"):
            path = Path(folder) / "adc.md"
            for text, status in (("# x\n", 2), (SUMMARY.replace("- なし", "- " + "長" * 1_600), 2), (SUMMARY, 0)):
                path.write_bytes(text.encode("utf-8"))
                with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(status, cli.main(["adc", "propose", "130", str(path), "--repo", REPOSITORY]))
                self.assertEqual(0 if status else 1, self.github.writes)
        value = json.loads(output.getvalue())
        self.assertEqual((901, False), (value["comment_id"], value["approved"]))


class ApprovalRequestTests(unittest.TestCase):
    """The commands take the request from the subject and the records."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.github = ApprovalRequestGitHub()
        self.path = self.root / "adc.md"
        self.path.write_bytes(SUMMARY.encode("utf-8"))

    def plan(self, operation, **values):
        return {"repository": REPOSITORY, "operation": operation, "issue_number": 130, "target_issue_number": 130,
                "pr_number": None, "pr_head_sha40": None, "details": {}, "plan_sha256": "1" * 64,
                "approval_scope_sha256": "2" * 64, "source_head_sha40": "3" * 40, **values}

    def text(self, plan):
        return cli._request_text(SimpleNamespace(subject_file=self.path), REPOSITORY, self.root, self.github, plan)

    def test_a_contract_request_has_a_link_or_names_the_file_to_attach(self):
        text, attachment, _details = self.text(self.plan("ADC_APPROVE", details={"proposal_comment_id": 901}))
        self.assertIn(f"(https://github.com/{REPOSITORY}/issues/130#issuecomment-901)", text)
        self.assertIsNone(attachment)
        text, attachment, _details = self.text(self.plan("ADC_APPROVE"))
        self.assertIn("添付の `contract-130-request-1.md`", text)
        # The saved file has the bytes of this plan, also when the working file changes later.
        output = cli._approval_request(self.root, self.plan("ADC_APPROVE"), text, attachment)
        self.path.write_bytes(b"later")
        self.assertEqual(SUMMARY.encode("utf-8"), Path(output["attachment"]).read_bytes())
        self.assertEqual("contract-130-request-1.md", Path(output["attachment"]).name)
        self.path.write_bytes(SUMMARY.encode("utf-8"))
        self.assertIn("contract-130-request-2.md", self.text(self.plan("ADC_APPROVE", plan_sha256="5" * 64))[0])

    def test_a_contract_request_that_is_too_long_leaves_no_plan(self):
        self.path.write_bytes(SUMMARY.replace("- なし", "- " + "長" * 1_700).encode("utf-8"))
        args = SimpleNamespace(operation="ADC_APPROVE", target_issue=130, subject_file=self.path,
                               output=self.root / "plan.json")
        plan = self.plan("ADC_APPROVE", details={"proposal_comment_id": 901})
        with patch("p_ases.cli.shared_read_pass"), patch(
                "p_ases.cli._build_owner_authorization_plan", return_value=(plan, None, "1" * 64, 130, None, None)), \
                self.assertRaisesRegex(ApprovalRequestError, "the contract has 1,9[0-9]{2}|the contract has 2,[0-9]{3}"):
            cli._owner_authorization_plan_command(args, REPOSITORY, self.root, self.github)
        self.assertEqual([self.path], list(self.root.iterdir()))

    def test_no_contract_plan_exists_without_the_link_or_the_choice_to_attach(self):
        raw = self.path.read_bytes()
        args = SimpleNamespace(operation="ADC_APPROVE", target_issue=130, subject_file=self.path, ruleset_plan=None,
                               attach_contract=False)

        def build():
            with patch("p_ases.cli.parse_adc", return_value=SimpleNamespace(sha256=hashlib.sha256(raw).hexdigest())), \
                    patch("p_ases.cli.verify_adc", side_effect=ADCError(
                        "Issue has no Agent Development Contract pointer")), \
                    patch("p_ases.cli.validate_approval_ready_adc"), \
                    patch("p_ases.cli.candidate_preflight", return_value={"status": "PASS", "source_head_sha40": "3" * 40}), \
                    patch("p_ases.cli.bind_adc_candidate_preflight", side_effect=lambda details, _report: details), \
                    patch("p_ases.cli.create_authorization_plan", side_effect=lambda *_args, **values: {
                        **values, "source_head_sha40": "3" * 40}):
                return cli._build_owner_authorization_plan(args, REPOSITORY, self.root, self.github)[0]["details"]

        with self.assertRaisesRegex(OwnerAuthorizationError, "adc propose 130"):
            build()
        self.github.create_issue_comment(130, PROPOSAL_HEADER + SUMMARY)
        self.assertEqual(901, build()["proposal_comment_id"])
        args.attach_contract = True
        self.assertNotIn("proposal_comment_id", build())
        self.path.write_bytes(b"# x\n")
        raw = b"# x\n"
        with self.assertRaises(ApprovalRequestError):
            build()

    def test_the_plan_of_a_pointer_repair_accepts_an_older_contract_without_a_summary(self):
        self.path.write_bytes(b"# x\n")
        args = SimpleNamespace(operation="ADC_POINTER_REPAIR", target_issue=130, subject_file=self.path, ruleset_plan=None)
        pointer = SimpleNamespace(comment_id=7, sha256="a" * 64, byte_length=4, state="approved")
        with patch("p_ases.cli.parse_adc", return_value=SimpleNamespace(sha256=hashlib.sha256(b"# x\n").hexdigest())), \
                patch("p_ases.cli.inspect_adc_pointer_repair", return_value=(pointer, {"schema": "seen"})), \
                patch("p_ases.cli.validate_approval_ready_adc"), \
                patch("p_ases.cli.candidate_preflight", return_value={"status": "PASS", "source_head_sha40": "3" * 40}), \
                patch("p_ases.cli.bind_adc_candidate_preflight", side_effect=lambda details, _report: details), \
                patch("p_ases.cli.create_authorization_plan", side_effect=lambda *_args, **values: {
                    **values, "source_head_sha40": "3" * 40}):
            details = cli._build_owner_authorization_plan(args, REPOSITORY, self.root, self.github)[0]["details"]
        self.assertEqual((7, {"schema": "seen"}), (details["predecessor_comment_id"], details["pointer_repair"]))
        text = self.text(self.plan("ADC_POINTER_REPAIR", details=details))[0]
        self.assertIn(EFFECTS["ADC_POINTER_REPAIR"], text)

    def test_the_contract_is_not_recorded_after_its_comment_changed(self):
        raw = self.path.read_bytes()
        plan = self.plan("ADC_APPROVE", subject_sha256=hashlib.sha256(raw).hexdigest(),
                         details={"proposal_comment_id": 901})
        args = SimpleNamespace(subject_file=self.path)
        self.github.create_issue_comment(130, PROPOSAL_HEADER + SUMMARY)
        with patch("p_ases.cli.parse_adc", return_value=SimpleNamespace(issue_number=130)), \
                patch("p_ases.cli._validate_ordinary_adc_authorization_subject"), \
                patch("p_ases.cli._verify_adc_candidate_preflight_binding") as last:
            cli._validate_owner_authorization_source(args, plan, REPOSITORY, self.github)
            last.assert_called_once()
            for comments in ([], [{**self.github.comments[0], "body": "別の文"}], [{**self.github.comments[0], "id": 7}]):
                self.github.comments = comments
                with self.assertRaisesRegex(OwnerAuthorizationError, "changed after the request"):
                    cli._validate_owner_authorization_source(args, plan, REPOSITORY, self.github)
            last.assert_called_once()

    def review_text(self, review):
        records = SimpleNamespace(value=lambda name: self.path)
        with patch("p_ases.cli._record_search", return_value=records), \
                patch("p_ases.cli.read_independent_review", return_value=review), \
                patch("p_ases.cli.read_plan", return_value=SimpleNamespace(entries=(1, 2, 3))), \
                patch("p_ases.cli.load_profile", return_value=SimpleNamespace(required_checks=(("linux", 1),))):
            return self.text(self.plan("USER_REVIEW", pr_number=131, details={"merge_scope_sha256": "4" * 64}))

    def test_the_review_request_reads_the_checks_from_the_records(self):
        finding = SimpleNamespace(finding_id="R-01", severity="D", resolved=False,
                                  description="名前が長い\nCannot be fixed in this work: 外部の規則")
        solved = SimpleNamespace(finding_id="R-02", severity="C", resolved=True, description="直した指摘")
        review = SimpleNamespace(findings=(finding, solved), reviewer_id=None)
        text, attachment, details = self.review_text(review)
        for part in ("3件すべて合格", "linux", "名前が長い Cannot be fixed in this work: 外部の規則（重大度 D）", "main に取り込み"):
            self.assertIn(part, text)
        self.assertNotIn("直した指摘", text)
        self.assertIsNone(attachment)
        self.assertEqual([], details)
        self.assertNotIn("request_details", cli._approval_request(self.root, self.plan("USER_REVIEW"), text, None, details))

    def test_long_descriptions_are_given_complete_beside_the_request(self):
        long = "識別 " + "a" * 64 + "\n" + "長" * 900 + "\nCannot be fixed in this work: 外部の規則"
        rows = [SimpleNamespace(finding_id=f"R-0{n}", severity="D", resolved=n == 9, description=f"{n}{long}")
                for n in (1, 2, 3, 4, 5, 6, 9)]
        text, _attachment, details = self.review_text(SimpleNamespace(findings=rows, reviewer_id=None))
        self.assertLessEqual(request_length(text), REQUEST_LIMIT)
        self.assertIn("直せない指摘が6件残っています", text)
        output = cli._approval_request(self.root, self.plan("USER_REVIEW"), text, None, details)
        self.assertEqual([{"finding_id": row.finding_id, "severity": "D", "description": row.description}
                          for row in rows[:6]], output["request_details"])

    def test_the_other_requests_show_the_facts_of_their_plan(self):
        cases = {
            "OWNER_EXCEPTION_CONTINUE": ({"reason": "急ぐため", "gates": {"ci": {}}, "residual_risks": ["未確認"]},
                                         ("急ぐため", "ci", "未確認")),
            "OWNER_RECOVERY": ({"blockers": ["記録がない"], "target_phase": "execution"}, ("記録がない", "execution")),
            "USER_REVIEW_REWORK": ({"remediation_targets": ["a", "b"]}, ("2件",)),
            "PR_MERGE": ({"schema": "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1", "unmet_gates": {"ci": {}},
                          "residual_risks": ["未確認"]}, ("ci", "未確認")),
        }
        for operation, (details, parts) in cases.items():
            text = self.text(self.plan(operation, details=details))[0]
            for part in parts:
                self.assertIn(part, text)
        merge = {"pr_number": 131, "details": {"pr_base_ref": "main", "association_mode": "auto_close"}}
        text = self.text(self.plan("PR_MERGE", **merge))[0]
        for part in ("使える承認が、手元の記録にありません", "PR #131 を main に取り込み、Issue #130 を閉じます。"):
            self.assertIn(part, text)
        text = self.text(self.plan("PR_MERGE", pr_number=131, details={
            "schema": "PASES_CONSUMER_ACTIVATION_SKIP_MERGE_SCOPE_V1", "pr_base_ref": "main"}))[0]
        for part in ("導入設定だけを変える PR", "PR #131 を main に取り込みます。Issue は閉じません。"):
            self.assertIn(part, text)
        self.assertNotIn("User Review", text)

    def test_a_review_that_began_without_a_summary_asks_only_for_the_result(self):
        self.assertTrue(cli._names_the_merge(self.github, 131))
        self.github.body = "Closes #130"
        self.assertFalse(cli._names_the_merge(self.github, 131))
        text = self.text(self.plan("USER_REVIEW", pr_number=131))[0]
        for part in ("要約がありません", "main への取り込みは含みません", "別にお願いします"):
            self.assertIn(part, text)

    def test_a_permitted_merge_returns_no_text_to_present(self):
        state = {"pr_base_sha40": "5" * 40}
        subject = {"pr_number": 131, "pr_head_sha40": "6" * 40}
        review = self.plan("USER_REVIEW", **subject, plan_sha256="7" * 64,
                           details={"merge_scope_sha256": approval_order.merge_scope_sha256(state)})
        merge = self.plan("PR_MERGE", **subject, details={**state, "final_delivery_sha256": "8" * 64})
        self.assertEqual((True, "依頼"), tuple(cli._approval_request(self.root, merge, "依頼")[key] for key in (
            "approval_required", "presentation")))
        self.assertEqual((True, "審査"), tuple(cli._approval_request(self.root, review, "審査")[key] for key in (
            "approval_required", "presentation")))
        with patch("p_ases.approval_order.head_sha40", return_value="3" * 40):
            approval_order.record_answer(self.root, "one", "審査")
            approval_order.record_reply(self.root, "one", "承認する")
        self.assertEqual((False, None), tuple(cli._approval_request(self.root, merge, "依頼")[key] for key in (
            "approval_required", "presentation")))
        self.assertIsNone(cli._approval_request(self.root, merge, "依頼")["approval_question"])
        self.assertIn("ボタンが出ないときは、どちらかの文だけを送ってください。", REPLY)
        self.assertEqual(approval_order.approval_question("別の依頼"),
                         cli._approval_request(self.root, self.plan("ADC_APPROVE"), "別の依頼")["approval_question"])
        self.assertNotIn("記録にありません", self.text(merge)[0])

    def merge_case(self):
        """An open pull request, an approved User Review that named its merge, and the later merge plan."""
        head, base = "6" * 40, "5" * 40
        repo = {"full_name": REPOSITORY}
        pull = {"number": 131, "state": "open", "draft": False, "merged": False, "title": "読める依頼",
                "body": SUMMARY + "\nCloses #130\n", "head": {"sha": head, "repo": repo},
                "base": {"ref": "main", "sha": base, "repo": repo}}
        github = Mock(repo=REPOSITORY)
        github.pull_request.side_effect = lambda _number: pull
        github.repository_metadata.return_value = {"default_branch": "main"}
        github.pull_request_commits.return_value = [{"sha": head, "commit": {"message": "Write the request"}}]
        github.pull_request_closing_issues.return_value = [{"number": 130, "repository": REPOSITORY}]
        github.issue_pull_request_cross_references.return_value = []
        subject = {"pr_number": 131, "pr_head_sha40": head}
        identity = {"issue_number": 130, **subject}
        review = self.plan("USER_REVIEW", **subject, plan_sha256="7" * 64, details={
            "merge_scope_sha256": approval_order.merge_scope_sha256(
                owner_module.ordinary_merge_details(github, **identity))})
        gate = {"final_delivery_sha256": "8" * 64, "subject": {"issue_number": 130}, "status": "READY"}
        final = {"final_delivery_sha256": "8" * 64, "final_delivery_subject_sha256": hashlib.sha256(
            _canonical(gate["subject"])).hexdigest()}
        details = owner_module.ordinary_merge_details(github, **identity, **final)
        merge = self.plan("PR_MERGE", **subject, owner_id=OWNER_ID, details=details,
                          subject_sha256=owner_module.pr_merge_subject_sha256({
                              "repository": REPOSITORY, "target_issue_number": 130, **subject, "details": details}))
        cli._approval_request(self.root, review, "審査")
        with patch("p_ases.approval_order.head_sha40", return_value="3" * 40):
            approval_order.record_answer(self.root, "one", "審査")
            approval_order.record_reply(self.root, "one", "承認する")
        return github, pull, gate, merge

    def commit(self, github, gate, merge):
        """Run the real command. Only the record on GitHub and the Final Delivery gate are replaced."""
        def record(_github, _root, plan, *, approval_check, source_validator, **_values):
            approval_check(plan)
            source_validator()
            return {"status": "AUTHORIZED", "operation": "PR_MERGE", "evidence_type": "PASES_OWNER_DECISION_V4",
                    "evidence_channel": "operator_reported_cli_v1", "chat_signature": False,
                    "owner_decision_comment_id": 1}

        args = SimpleNamespace(plan=self.root / "plan.json", subject_file=None, root=self.root)
        with patch("p_ases.cli.read_authorization_plan", return_value=merge), \
                patch("p_ases.cli.authorize_operator_reported_plan", side_effect=record), \
                patch("p_ases.cli._owner_merge_gate", side_effect=gate if callable(gate) else lambda *_a, **_k: gate), \
                patch("p_ases.cli._merge_readback", return_value={"issue_state": "closed"}), \
                patch("p_ases.cli._json"):
            return cli._owner_authorization_commit_command(args, REPOSITORY, self.root, github)

    def test_one_approval_reaches_the_merge(self):
        github, _pull, gate, merge = self.merge_case()
        self.assertFalse(cli._approval_request(self.root, merge, "取り込み")["approval_required"])
        self.assertEqual(0, self.commit(github, gate, merge))
        github.merge_pull_request.assert_called_once_with(131, "6" * 40)
        self.commit(github, gate, merge)
        github.merge_pull_request.assert_called_once()

    def test_every_change_after_the_approval_stops_the_merge(self):
        def failed(*_args, **_values):
            raise OwnerAuthorizationError("Final Delivery gates are not PASS")

        def moved_gate(gate):
            return {**gate, "final_delivery_sha256": "9" * 64}

        changes = {
            "HEAD": lambda _github, pull: pull["head"].update(sha="9" * 40),
            "base": lambda _github, pull: pull["base"].update(sha="9" * 40),
            "title": lambda _github, pull: pull.update(title="別の題名"),
            "text": lambda _github, pull: pull.update(body=pull["body"] + "追加\n"),
            "draft": lambda _github, pull: pull.update(draft=True),
            "commits": lambda github, _pull: github.pull_request_commits.return_value.append(
                {"sha": "9" * 40, "commit": {"message": "Later"}}),
            "withdrawal": lambda _github, _pull: approval_order.record_reply(self.root, "one", "差し戻す"),
            "check or finding": None, "other gate result": None,
        }
        for name, change in changes.items():
            with self.subTest(name):
                self.root = self.root / name.replace(" ", "-")
                self.root.mkdir()
                github, pull, gate, merge = self.merge_case()
                cli._approval_request(self.root, merge, "取り込み")
                if change is not None:
                    change(github, pull)
                with self.assertRaises((OwnerAuthorizationError, ApprovalOrderError)):
                    self.commit(github, {"check or finding": failed, "other gate result": moved_gate(gate)}.get(
                        name, gate), merge)
                github.merge_pull_request.assert_not_called()

    def test_pr_ensure_names_each_difference_and_a_wrong_summary_apart(self):
        profile = SimpleNamespace(required_checks=(("linux", 1),), final_delivery_review_mode="solo_owner")
        issue = {**self.github.issue(130), "labels": [{"name": "phase:execution"}]}
        pull = {**self.github.pull_request(131), "title": "Work", "head": {"sha": "6" * 40}}

        def result(title, wanted, **live):
            with patch("p_ases.cli.load_profile", return_value=profile):
                return cli._pr_text_result(SimpleNamespace(issue=130, title=title), REPOSITORY, self.root, issue,
                                           {**pull, **live}, wanted)

        for title, body in (("Work", SUMMARY), (" Work ", "\r\n" + SUMMARY.replace("\n", "\r\n") + "\r\n")):
            self.assertEqual(("PR_READY", []), result(title, body))
        for title, body, names in (("Other", SUMMARY, "the title of pull request 131 differs"),
                                   ("Work", SUMMARY + "x", "the body of pull request 131 differs"),
                                   ("Other", SUMMARY + "x", "the title and the body of pull request 131 differ ")):
            with self.subTest(names):
                status, (reason,) = result(title, body)
                self.assertEqual("PR_TEXT_NEEDS_CHANGE", status)
                self.assertIn(names, reason)
        status, (difference, summary) = result("Other", "Closes #130", body="Closes #130")
        self.assertEqual("PR_TEXT_NEEDS_CHANGE", status)
        self.assertIn("the title of pull request 131 differs", difference)
        self.assertIn("exactly one approval summary", summary)
        self.assertEqual(0, self.github.writes)

    def test_a_review_cannot_start_without_a_request_that_can_be_written(self):
        profile = SimpleNamespace(required_checks=(("linux", 1),), final_delivery_review_mode="solo_owner")
        with patch("p_ases.cli.ordinary_merge_details") as details, patch("p_ases.cli.load_profile", return_value=profile):
            cli._require_review_request(self.github, REPOSITORY, 130, 131, "6" * 40, root=self.root)
            details.assert_called_once()
            self.github.body = "Closes #130"
            with self.assertRaisesRegex(ApprovalRequestError, "the pull request needs exactly one"):
                cli._require_review_request(self.github, REPOSITORY, 130, 131, "6" * 40, root=self.root)
            self.github.body = SUMMARY.replace("- なし", "- " + "長" * 1_700)
            with self.assertRaisesRegex(ApprovalRequestError, "at most 1,900"):
                cli._require_review_request(self.github, REPOSITORY, 130, 131, "6" * 40, root=self.root)
            details.assert_called_once()
            details.side_effect = OwnerAuthorizationError("moved")
            self.github.body = SUMMARY
            with self.assertRaisesRegex(OwnerAuthorizationError, "moved"):
                cli._require_review_request(self.github, REPOSITORY, 130, 131, "6" * 40, root=self.root)


class GitBoundaryTests(unittest.TestCase):
    """Only git.py starts a Git command."""

    DIRECT = {"admin_auth.py", "git.py", "github.py", "implementation_scope.py", "process.py"}
    THROUGH_PROCESS = {"delivery_run.py", "gate_policy.py"}

    @staticmethod
    def program_starts(source):
        """Tell how a module can start a program: directly, through process.py, or not at all."""
        found = set()
        for node in ast.walk(ast.parse(source)):
            imported = ([item.name for item in node.names] if isinstance(node, ast.Import)
                        else [node.module or "", *(item.name for item in node.names)]
                        if isinstance(node, ast.ImportFrom) else [])
            names = imported + ([node.attr] if isinstance(node, ast.Attribute) else [])
            if isinstance(node, ast.Call):  # For example, importlib.import_module("subprocess").
                names += [item.value for item in node.args if isinstance(item, ast.Constant)
                          and item.value in {"subprocess", "pty"}]
            if isinstance(node, ast.ImportFrom) and node.module == "process" or "run_process" in names:
                found.add("process")
            if any(re.fullmatch(r"subprocess|_posixsubprocess|pty|system|popen|startfile|create_subprocess_\w+"
                                r"|exec[lv]\w*|spawn[lv]\w*|posix_spawn\w*", name) for name in names):
                found.add("direct")
        return found

    @staticmethod
    def git_words(source):
        """Find each string, also a part of an f-string, that is or starts with a Git program."""
        return [node.value for node in ast.walk(ast.parse(source))
                if isinstance(node, ast.Constant) and isinstance(node.value, str)
                and re.match(r"\s*(\S*[/\\])?git(\.exe)?(\s|$)", node.value)]

    def test_only_the_git_module_starts_a_git_command(self):
        runtime = ROOT / "runtime/p_ases"
        sources = {path.relative_to(runtime).as_posix(): path.read_text(encoding="utf-8")
                   for path in sorted(runtime.rglob("*.py"))}
        starts = {name: self.program_starts(source) for name, source in sources.items()}
        self.assertEqual({name for name, kinds in starts.items() if "direct" in kinds}, self.DIRECT)
        self.assertEqual({name for name, kinds in starts.items() if "process" in kinds}, self.THROUGH_PROCESS)
        commands = {name: words for name in (self.DIRECT | self.THROUGH_PROCESS) - {"git.py"}
                    if (words := self.git_words(sources[name]))}
        # The verification runner gets this one fixed command as data.
        self.assertEqual(commands, {"gate_policy.py": ["git"]})
        self.assertEqual(sources["gate_policy.py"].count('("git", "diff", "--check")'), 1)
        for added in ("import subprocess", "from subprocess import run as r", "from os import system",
                      'os.system("git status")', 'os.execvp("git", words)', "asyncio.create_subprocess_exec(program)",
                      'importlib.import_module("subprocess")', "from .process import run_process",
                      "from . import process\nprocess.run_process(words)"):
            with self.subTest(added=added):
                self.assertTrue(self.program_starts(sources["current_base.py"] + "\n" + added + "\n"))
        for added in ('G = "git"\nsubprocess.run([G, "show"])', 'subprocess.run(["env", "git", "show"])',
                      'os.system(f"git show {ref}")', 'subprocess.run("git show".split())',
                      'subprocess.run([shutil.which("git"), "show"])', 'subprocess.run([*["git"], "show"])',
                      'subprocess.run(["/usr/bin/git", "log"])', 'subprocess.run(["C:\\\\bin\\\\git.exe"])'):
            with self.subTest(added=added):
                self.assertTrue(self.git_words(sources["process.py"] + "\n" + added + "\n"))

    def test_the_target_profile_comes_from_the_exact_commit(self):
        from p_ases import current_base

        self.assertFalse(hasattr(current_base, "github_profile_bytes"))
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)

            def git(*words):
                return subprocess.run(
                    ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                     "-c", "core.autocrlf=false", *words],
                    cwd=root, check=True, capture_output=True, text=True).stdout.strip()

            git("init", "-b", "main")
            git("commit", "--allow-empty", "-m", "no profile")
            empty = git("rev-parse", "HEAD")
            (root / ".agent").mkdir()
            (root / ".agent/project.json").write_bytes(b'{"name":"\xe3\x81\x82"}\r\n')
            git("add", ".agent/project.json")
            git("commit", "-m", "profile")
            commit = git("rev-parse", "HEAD")
            (root / ".agent/project.json").write_bytes(b"changed later")
            self.assertEqual(current_base.activation_profile_bytes_at_commit(root, commit),
                             b'{"name":"\xe3\x81\x82"}\r\n')
            with self.assertRaises(current_base.GitError):
                current_base.activation_profile_bytes_at_commit(root, empty)


if __name__ == "__main__":
    unittest.main()
