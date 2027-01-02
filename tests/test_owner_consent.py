from __future__ import annotations

import json
import hashlib
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.owner_consent import (  # noqa: E402
    OwnerDecisionError,
    parse_owner_decision,
    read_verified_owner_decision,
    verify_owner_decision_history,
    verify_owner_decision_history_tail,
    owner_identity, verified_exception_owner, validate_with_plan_owner,
)


REPOSITORY = "puchinya/ai-agent-workflow"
OWNER_ID = 3744776
SUBJECT_SHA = "a" * 64


def decision_body(**overrides: object) -> str:
    payload = {
        "evidence_channel": "delegated_github_relay",
        "issue_number": 63,
        "operation": "ADC_SUPERSEDE",
        "owner_id": OWNER_ID,
        "pr_head_sha40": None,
        "pr_number": None,
        "predecessor_comment_id": None,
        "repository": REPOSITORY,
        "schema": "PASES_OWNER_DECISION_V1",
        "subject_sha256": SUBJECT_SHA,
    }
    payload.update(overrides)
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return f"<!-- PASES_OWNER_DECISION_V1\n{canonical}\n-->"


def owner_local_decision_body(**overrides: object) -> str:
    payload = json.loads(decision_body().removeprefix("<!-- PASES_OWNER_DECISION_V1\n").removesuffix("\n-->"))
    payload.update({
        "schema": "PASES_OWNER_DECISION_V2",
        "evidence_channel": "owner_local_tty_v1",
        "plan_sha256": "f" * 64,
        "operation_plan_sha256": None,
    })
    payload.update(overrides)
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return f"<!-- PASES_OWNER_DECISION_V2\n{canonical}\n-->"


def chat_confirmed_decision_body(**overrides: object) -> str:
    payload = json.loads(decision_body().removeprefix("<!-- PASES_OWNER_DECISION_V1\n").removesuffix("\n-->"))
    payload.update({
        "schema": "PASES_OWNER_DECISION_V3",
        "evidence_channel": "chat_confirmed_gh_v1",
        "plan_sha256": "e" * 64,
        "operation_plan_sha256": None,
        "approval_scope_sha256": "d" * 64,
    })
    payload.update(overrides)
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return f"<!-- PASES_OWNER_DECISION_V3\n{canonical}\n-->"


def operator_reported_decision_body(**overrides: object) -> str:
    payload = json.loads(decision_body().removeprefix("<!-- PASES_OWNER_DECISION_V1\n").removesuffix("\n-->"))
    payload.update({
        "schema": "PASES_OWNER_DECISION_V4",
        "issue_number": 82,
        "operation": "ADC_APPROVE",
        "evidence_channel": "operator_reported_cli_v1",
        "plan_sha256": "f" * 64,
        "operation_plan_sha256": SUBJECT_SHA,
        "approval_scope_sha256": "d" * 64,
    })
    payload.update(overrides)
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return f"<!-- PASES_OWNER_DECISION_V4\n{canonical}\n-->"


class OwnerDecisionRecordTests(unittest.TestCase):
    def test_consumer_ordinary_operations_require_live_activation_and_owner(self):
        class Consumer:
            repo = "example/consumer"

            def repository_metadata(self):
                return {"id": 123, "full_name": self.repo, "owner": {"id": 456, "type": "User"}}

        @verified_exception_owner
        def inspect_owner(github, *, operation, issue_number, details=None):
            return owner_identity()

        consumer = Consumer()
        for operation, details in (("ADC_APPROVE", None), ("ADC_SUPERSEDE", None),
                                   ("ADC_POINTER_REPAIR", None), ("USER_REVIEW", None),
                                   ("PR_MERGE", {"final_delivery_sha256": "a" * 64})):
            with self.subTest(operation=operation):
                with patch("p_ases.phase_evidence._check_activation") as activation:
                    identity = inspect_owner(consumer, operation=operation, issue_number=3, details=details)
                    self.assertEqual((identity.repository, identity.repository_id, identity.owner_id),
                                     (consumer.repo, 123, 456))
                    activation.assert_called_once_with(consumer, 3)
                with patch("p_ases.phase_evidence._check_activation", side_effect=ValueError("no gate")):
                    with self.assertRaisesRegex(ValueError, "no gate"):
                        inspect_owner(consumer, operation=operation, issue_number=3, details=details)
        self.assertEqual(owner_identity().repository, REPOSITORY)

    def test_consumer_exception_identity_requires_live_owner_and_gate_selection(self):
        class Consumer:
            repo = "example/consumer"

            def repository_metadata(self):
                return {"id": 123, "full_name": self.repo, "owner": {"id": 456, "type": "User"}}

        @verified_exception_owner
        def inspect_owner(github, *, operation, issue_number):
            from p_ases.owner_authorization import _check_identity
            with patch.object(github, "issue", return_value={
                "number": issue_number, "state": "open", "pull_request": None,
                "repository_url": f"https://api.github.com/repos/{github.repo}",
                "sub_issues_summary": {"total": 0}, "labels": [],
            }, create=True):
                _check_identity(github, issue_number, issue_number, None, None)
            return owner_identity()

        consumer = Consumer()
        with patch("p_ases.phase_evidence._check_activation") as activation:
            identity = inspect_owner(consumer, operation="OWNER_EXCEPTION_CONTINUE", issue_number=57)
            self.assertEqual((identity.repository, identity.repository_id, identity.owner_id),
                             (consumer.repo, 123, 456))
            activation.assert_called_once_with(consumer, 57)
        self.assertEqual(owner_identity().repository, REPOSITORY)
        with patch("p_ases.phase_evidence._check_activation", side_effect=ValueError("no gate")):
            with self.assertRaisesRegex(ValueError, "no gate"):
                inspect_owner(consumer, operation="OWNER_EXCEPTION_CONTINUE", issue_number=63)
        with self.assertRaisesRegex(OwnerDecisionError, "limited"):
            inspect_owner(consumer, operation="PR_MERGE", issue_number=57)

    def test_consumer_plan_identity_cannot_override_live_owner(self):
        class Consumer:
            repo = "example/consumer"

            def repository_metadata(self):
                return {"id": 123, "full_name": self.repo, "owner": {"id": 456, "type": "User"}}

        @verified_exception_owner
        def inspect_plan(github, plan):
            return owner_identity()

        plan = {"repository": "example/consumer", "repository_id": 123, "owner_id": 999,
                "operation": "OWNER_EXCEPTION_CONTINUE", "target_issue_number": 63}
        with self.assertRaisesRegex(OwnerDecisionError, "differs"):
            inspect_plan(Consumer(), plan)
        with patch("p_ases.phase_evidence._check_activation"):
            plan["owner_id"] = 456
            self.assertEqual(inspect_plan(Consumer(), plan).owner_id, 456)

    def test_consumer_v4_decision_can_use_production_reserved_numbers(self):
        from p_ases.adc import is_ordinary_issue_target

        for number in (26, 57, 63):
            body = operator_reported_decision_body(repository="example/consumer", issue_number=number)
            self.assertEqual(parse_owner_decision(body).issue_number, number)
            issue = {"sub_issues_summary": {"total": 0}, "labels": [{"name": "kind:single"}]}
            self.assertTrue(is_ordinary_issue_target(issue, number, repository="example/consumer"))
            self.assertFalse(is_ordinary_issue_target(issue, number, repository=REPOSITORY))
        with self.assertRaises(OwnerDecisionError):
            parse_owner_decision(operator_reported_decision_body(issue_number=57))

    def test_canonical_record_binds_exact_operation_and_subject(self):
        body = decision_body()
        record = parse_owner_decision(body)
        self.assertEqual(record.operation, "ADC_SUPERSEDE")
        self.assertEqual(record.repository, REPOSITORY)
        self.assertEqual(record.issue_number, 63)
        self.assertEqual(record.subject_sha256, SUBJECT_SHA)
        self.assertEqual(record.evidence_channel, "delegated_github_relay")
        self.assertNotIn("host_attestation", body)

    def test_v2_is_owner_local_and_cross_version_replay_is_rejected(self):
        local_body = owner_local_decision_body()
        local = parse_owner_decision(local_body)
        self.assertEqual(local.schema, "PASES_OWNER_DECISION_V2")
        self.assertEqual(local.evidence_channel, "owner_local_tty_v1")
        self.assertEqual(local.plan_sha256, "f" * 64)
        self.assertNotEqual(local.schema, "PASES_OWNER_DECISION_V1")
        v1 = {"id": 100, "body": decision_body(), "user": {"id": OWNER_ID, "type": "User"}}
        v2 = {"id": 101, "body": owner_local_decision_body(predecessor_comment_id=100),
              "user": {"id": OWNER_ID, "type": "User"}}
        with self.assertRaises(OwnerDecisionError):
            verify_owner_decision_history(
                [v1, v2], REPOSITORY, 63, OWNER_ID, "ADC_SUPERSEDE", SUBJECT_SHA,
            )

    def test_v3_records_operator_reported_chat_without_claiming_chat_signature(self):
        record = parse_owner_decision(chat_confirmed_decision_body())
        self.assertEqual(record.schema, "PASES_OWNER_DECISION_V3")
        self.assertEqual(record.evidence_channel, "chat_confirmed_gh_v1")
        self.assertEqual(record.approval_scope_sha256, "d" * 64)
        self.assertNotIn("chat_signature", record.as_dict())
        with self.assertRaises(OwnerDecisionError):
            parse_owner_decision(chat_confirmed_decision_body(evidence_channel="owner_local_tty_v1"))
        with self.assertRaises(OwnerDecisionError):
            parse_owner_decision(chat_confirmed_decision_body(approval_scope_sha256="invalid"))

    def test_v4_is_limited_to_ordinary_issue_owner_operations(self):
        record = parse_owner_decision(operator_reported_decision_body())
        self.assertEqual(record.schema, "PASES_OWNER_DECISION_V4")
        self.assertEqual(record.issue_number, 82)
        self.assertEqual(record.operation, "ADC_APPROVE")
        self.assertEqual(record.operation_plan_sha256, SUBJECT_SHA)
        self.assertEqual(record.evidence_channel, "operator_reported_cli_v1")
        self.assertEqual(parse_owner_decision(
            operator_reported_decision_body()
        ).as_dict(), json.loads(operator_reported_decision_body().split("\n", 1)[1].removesuffix("\n-->")))
        with self.assertRaisesRegex(OwnerDecisionError, "cannot reinterpret #57 or #63"):
            parse_owner_decision(operator_reported_decision_body(issue_number=63))
        with self.assertRaisesRegex(OwnerDecisionError, "Activation or adoption"):
            parse_owner_decision(operator_reported_decision_body(operation="RULESET_PLAN_APPLY"))
        with self.assertRaises(OwnerDecisionError):
            parse_owner_decision(operator_reported_decision_body(evidence_channel="chat_confirmed_gh_v1"))

    def test_a_chat_only_exception_is_readable_but_gives_no_authority(self):
        class Comments:
            repo = REPOSITORY

            def __init__(self, body):
                self.row = {
                    "id": 700, "body": body, "created_at": "2026-12-04T00:00:00Z",
                    "updated_at": "2026-12-04T00:00:00Z",
                    "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/700",
                    "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/82",
                    "html_url": f"https://github.com/{REPOSITORY}/issues/82#issuecomment-700",
                    "user": {"id": OWNER_ID, "login": "puchinya", "type": "User"},
                }

            def repository_metadata(self):
                return {"id": 1, "full_name": REPOSITORY, "owner": {"id": OWNER_ID, "type": "User"}}

            def issue(self, number):
                return {"number": number, "state": "open", "pull_request": None, "labels": [],
                        "sub_issues_summary": {"total": 0},
                        "repository_url": f"https://api.github.com/repos/{REPOSITORY}"}

            def issue_comments(self, _number):
                return [dict(self.row)]

            def issue_comment(self, _number, _comment_id):
                return dict(self.row)

        for operation in ("OWNER_RECOVERY", "OWNER_EXCEPTION_CONTINUE", "OWNER_EXCEPTION_COMPLETE"):
            for channel in ("operator_reported_cli_v1", "operator_reported_chat_v1"):
                with self.subTest(operation=operation, channel=channel):
                    body = operator_reported_decision_body(
                        operation=operation, evidence_channel=channel, operation_plan_sha256=None,
                        pr_number=83, pr_head_sha40="b" * 40)
                    github = Comments(body)
                    self.assertEqual(parse_owner_decision(body).evidence_channel, channel)
                    history = verify_owner_decision_history_tail([github.row], REPOSITORY, 82, OWNER_ID)
                    self.assertEqual([record.operation for _id, record in history], [operation])

                    def read():
                        return read_verified_owner_decision(
                            github, issue_number=82, owner_id=OWNER_ID, operation=operation,
                            subject_sha256=SUBJECT_SHA, expected_pr_number=83, expected_pr_head_sha40="b" * 40)

                    if channel == "operator_reported_chat_v1" and operation != "OWNER_RECOVERY":
                        with self.assertRaisesRegex(OwnerDecisionError, "chat-only approval"):
                            read()
                    else:
                        self.assertEqual(read().comment_id, 700)

    def test_rejects_noncanonical_json_unknown_fields_and_wrong_channel(self):
        with self.assertRaises(OwnerDecisionError):
            parse_owner_decision(decision_body(extra="not allowed"))
        with self.assertRaises(OwnerDecisionError):
            parse_owner_decision(decision_body(evidence_channel="host_attested"))
        with self.assertRaises(OwnerDecisionError):
            parse_owner_decision(decision_body().replace('"issue_number":63', '"issue_number": 63'))
        with self.assertRaises(OwnerDecisionError):
            parse_owner_decision(decision_body(operation="USER_REVIEW"))
        with self.assertRaises(OwnerDecisionError):
            parse_owner_decision(decision_body(operation="PHASE_REBASE"))

    def test_history_rejects_wrong_owner_operation_subject_and_replay(self):
        comments = [
            {"id": 101, "body": decision_body(), "user": {"id": OWNER_ID, "type": "User"}},
        ]
        scope = {
            "repository": REPOSITORY,
            "issue_number": 63,
            "owner_id": OWNER_ID,
            "operation": "ADC_SUPERSEDE",
            "subject_sha256": SUBJECT_SHA,
        }
        verify_owner_decision_history(comments, **scope)
        with self.assertRaises(OwnerDecisionError):
            verify_owner_decision_history(comments, **{**scope, "owner_id": OWNER_ID + 1})
        with self.assertRaises(OwnerDecisionError):
            verify_owner_decision_history(comments, **{**scope, "operation": "PHASE_REBASE"})
        with self.assertRaises(OwnerDecisionError):
            verify_owner_decision_history(comments, **{**scope, "subject_sha256": "b" * 64})
        duplicate = comments + [{**comments[0], "id": 102}]
        with self.assertRaises(OwnerDecisionError):
            verify_owner_decision_history(duplicate, **scope)

    def test_history_ignores_prose_mentions_but_rejects_unknown_carrier_prefix(self):
        prose = {
            "id": 100, "body": "Contract text references `PASES_OWNER_DECISION_V1` as a schema name.",
            "user": {"id": OWNER_ID, "type": "User"},
        }
        self.assertEqual(verify_owner_decision_history_tail([prose], REPOSITORY, 63, OWNER_ID), ())
        unknown_carrier = {
            "id": 101, "body": "<!-- PASES_OWNER_DECISION_V99\n{}\n-->",
            "user": {"id": OWNER_ID, "type": "User"},
        }
        with self.assertRaisesRegex(OwnerDecisionError, "unknown or malformed"):
            verify_owner_decision_history_tail([unknown_carrier], REPOSITORY, 63, OWNER_ID)

    def test_read_verified_owner_decision_checks_exact_github_origin_and_direct_list_direct(self):
        payload = parse_owner_decision(decision_body(operation="ADC_SUPERSEDE")).as_dict()
        comment = {
            "id": 101, "body": decision_body(operation="ADC_SUPERSEDE"),
            "created_at": "2026-10-17T09:01:00Z", "updated_at": "2026-10-17T09:01:00Z",
            "user": {"id": OWNER_ID, "login": "puchinya", "type": "User"},
            "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/101",
            "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/63",
            "html_url": f"https://github.com/{REPOSITORY}/issues/63#issuecomment-101",
        }
        prose = {
            "id": 100, "body": "Contract text discusses `PASES_OWNER_DECISION_V1`.",
            "user": {"id": OWNER_ID, "login": "puchinya", "type": "User"},
        }

        class FakeGitHub:
            repo = REPOSITORY

            def __init__(self, listed, *, direct=None, owner_id=OWNER_ID):
                self.listed = list(listed)
                self.direct = (direct if isinstance(direct, dict)
                               else {row["id"]: row for row in (direct or listed)})
                self.owner_id = owner_id
                self.calls = []

            def repository_metadata(self):
                return {"id": 1401910271, "full_name": REPOSITORY,
                        "owner": {"id": self.owner_id, "login": "puchinya", "type": "User"}}

            def issue(self, number):
                self.calls.append(("issue", number))
                return {"number": number, "state": "open", "pull_request": None,
                        "repository_url": f"https://api.github.com/repos/{REPOSITORY}", "body": ""}

            def issue_comments(self, number):
                self.calls.append(("list", number))
                return self.listed

            def issue_comment(self, number, comment_id):
                self.calls.append(("direct", number, comment_id))
                return self.direct.get(comment_id)

        verified = read_verified_owner_decision(
            FakeGitHub([prose, comment]), issue_number=63, owner_id=OWNER_ID,
            operation="ADC_SUPERSEDE", subject_sha256=SUBJECT_SHA,
        )
        self.assertEqual(verified.comment_id, 101)
        self.assertEqual(verified.decision.as_dict(), payload)
        self.assertEqual(verified.body_sha256, hashlib.sha256(comment["body"].encode()).hexdigest())
        self.assertEqual(verified.created_at, comment["created_at"])

        invalid_rows = (
            {**comment, "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/62"},
            {**comment, "url": f"https://api.github.com/repos/other/repo/issues/comments/101"},
            {**comment, "html_url": f"https://github.com/{REPOSITORY}/issues/62#issuecomment-101"},
            {**comment, "user": {**comment["user"], "id": OWNER_ID + 1}},
            {**comment, "updated_at": "2026-10-17T09:02:00Z"},
        )
        for invalid in invalid_rows:
            with self.subTest(invalid=invalid), self.assertRaises(OwnerDecisionError):
                read_verified_owner_decision(
                    FakeGitHub([invalid]), issue_number=63, owner_id=OWNER_ID,
                    operation="ADC_SUPERSEDE", subject_sha256=SUBJECT_SHA,
                )
        with self.assertRaises(OwnerDecisionError):
            read_verified_owner_decision(
                FakeGitHub([comment], direct={101: {**comment, "body": "different"}}),
                issue_number=63, owner_id=OWNER_ID, operation="ADC_SUPERSEDE", subject_sha256=SUBJECT_SHA,
            )
        with self.assertRaises(OwnerDecisionError):
            read_verified_owner_decision(
                FakeGitHub([comment], owner_id=OWNER_ID + 1), issue_number=63, owner_id=OWNER_ID,
                operation="ADC_SUPERSEDE", subject_sha256=SUBJECT_SHA,
            )

    def test_verified_owner_decision_binds_exact_pr_and_rejects_unknown_marker(self):
        body = decision_body(operation="PR_MERGE", pr_number=64, pr_head_sha40="d" * 40)
        row = {
            "id": 201, "body": body,
            "created_at": "2026-10-17T09:01:00Z", "updated_at": "2026-10-17T09:01:00Z",
            "user": {"id": OWNER_ID, "login": "puchinya", "type": "User"},
            "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/201",
            "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/63",
            "html_url": f"https://github.com/{REPOSITORY}/issues/63#issuecomment-201",
        }

        class FakeGitHub:
            repo = REPOSITORY
            def repository_metadata(self):
                return {"full_name": REPOSITORY, "owner": {"id": OWNER_ID, "type": "User"}}
            def issue(self, number):
                return {"number": number, "state": "open", "repository_url": f"https://api.github.com/repos/{REPOSITORY}"}
            def issue_comments(self, _number):
                return [row]
            def issue_comment(self, _number, _comment_id):
                return row

        with self.assertRaises(OwnerDecisionError):
            read_verified_owner_decision(
                FakeGitHub(), issue_number=63, owner_id=OWNER_ID, operation="PR_MERGE",
                subject_sha256=SUBJECT_SHA, expected_pr_number=64, expected_pr_head_sha40="e" * 40,
            )
        self.assertEqual(read_verified_owner_decision(
            FakeGitHub(), issue_number=63, owner_id=OWNER_ID, operation="PR_MERGE",
            subject_sha256=SUBJECT_SHA, expected_pr_number=64, expected_pr_head_sha40="d" * 40,
        ).comment_id, 201)
        with self.assertRaises(OwnerDecisionError):
            read_verified_owner_decision(
                FakeGitHub(), issue_number=63, owner_id=OWNER_ID, operation="RULESET_PLAN_APPLY",
                subject_sha256=SUBJECT_SHA,
            )
        malformed = {**row, "body": "<!-- PASES_OWNER_DECISION_V2\n{}\n-->"}
        FakeGitHub.issue_comments = lambda self, _number: [malformed]
        FakeGitHub.issue_comment = lambda self, _number, _id: malformed
        with self.assertRaises(OwnerDecisionError):
            read_verified_owner_decision(
                FakeGitHub(), issue_number=63, owner_id=OWNER_ID, operation="PR_MERGE",
                subject_sha256=SUBJECT_SHA, expected_pr_number=64, expected_pr_head_sha40="d" * 40,
            )

    def test_closed_issue_close_recovery_requires_exact_owner_merged_pr(self):
        head = "d" * 40
        body = operator_reported_decision_body(
            issue_number=82, operation="ISSUE_CLOSE", pr_number=83, pr_head_sha40=head,
            subject_sha256=SUBJECT_SHA,
        )
        row = {
            "id": 301, "body": body,
            "created_at": "2026-12-12T00:00:00Z", "updated_at": "2026-12-12T00:00:00Z",
            "user": {"id": OWNER_ID, "login": "puchinya", "type": "User"},
            "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/301",
            "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/82",
            "html_url": f"https://github.com/{REPOSITORY}/issues/82#issuecomment-301",
        }

        class FakeGitHub:
            repo = REPOSITORY
            children = 0

            def repository_metadata(self):
                return {"id": 1401910271, "full_name": REPOSITORY,
                        "owner": {"id": OWNER_ID, "login": "puchinya", "type": "User"}}

            def issue(self, number):
                return {"number": number, "state": "closed", "closed_at": "2026-12-12T00:01:00Z",
                        "pull_request": None, "sub_issues_summary": {"total": self.children}, "labels": [],
                        "repository_url": f"https://api.github.com/repos/{REPOSITORY}"}

            def pull_request(self, number):
                return {"number": number, "state": "closed", "merged": True,
                        "head": {"sha": head, "repo": {"full_name": REPOSITORY}},
                        "base": {"repo": {"full_name": REPOSITORY}},
                        "merged_by": {"id": OWNER_ID, "type": "User"},
                        "merge_commit_sha": "e" * 40}

            def issue_comments(self, number):
                return [row]

            def issue_comment(self, number, comment_id):
                return row if comment_id == row["id"] else None

        github = FakeGitHub()
        with self.assertRaisesRegex(OwnerDecisionError, "authorized state"):
            read_verified_owner_decision(
                github, issue_number=82, owner_id=OWNER_ID, operation="ISSUE_CLOSE",
                subject_sha256=SUBJECT_SHA, expected_pr_number=83, expected_pr_head_sha40=head,
                expected_schema="PASES_OWNER_DECISION_V4",
            )
        verified = read_verified_owner_decision(
            github, issue_number=82, owner_id=OWNER_ID, operation="ISSUE_CLOSE",
            subject_sha256=SUBJECT_SHA, expected_pr_number=83, expected_pr_head_sha40=head,
            expected_schema="PASES_OWNER_DECISION_V4", allow_closed_issue_close_recovery=True,
        )
        self.assertEqual(verified.comment_id, 301)
        for children, reason in ((2, "ordinary single or child Issue"), (None, "kind is undecided")):
            github.children = children
            with self.subTest(children=children), self.assertRaisesRegex(OwnerDecisionError, reason):
                read_verified_owner_decision(
                    github, issue_number=82, owner_id=OWNER_ID, operation="ISSUE_CLOSE",
                    subject_sha256=SUBJECT_SHA, expected_pr_number=83, expected_pr_head_sha40=head,
                    expected_schema="PASES_OWNER_DECISION_V4", allow_closed_issue_close_recovery=True,
                )


if __name__ == "__main__":
    unittest.main()
