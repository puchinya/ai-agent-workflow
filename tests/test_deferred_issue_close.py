from __future__ import annotations

import copy
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

import test_consumer_activation as fixtures
from p_ases.adc import publish_adc, verify_adc
from p_ases.admin_auth import AdminAuthError
from p_ases.local_execution import LocalExecutionError
from p_ases.cli import _delivery_finalize
from p_ases.gate_policy import choose_gate_for_new_issue, pin_gate_selection
from p_ases.github import GitHubError
from p_ases.ruleset_management import RulesetManagementError

REPOSITORY = "puchinya/ai-agent-workflow"
MERGE_SHA = "9" * 40
PR_HEAD = "8" * 40
V2_INTENT_FIELDS = {
    "schema", "repository", "issue_number", "pr_number", "pr_merge_sha40", "activation_record_id",
    "activation_record_sha256", "activated_at", "ruleset_id", "effective_policy_sha256",
    "default_branch", "default_branch_sha40",
}
EXCEPTION_SENTENCE = "Implementation delivered. Issue #7 remains open pending verified Consumer Activation V2."


class DeferredDelivery(fixtures.SuccessorActivation):
    """An Issue with a merged Refs pull request, before or after the second Activation."""

    def __init__(self, root: Path, version: int, issue: int = 91, *, activate: bool = True, gate: bool = True):
        super().__init__(root, version)
        github, self.issue, self.pr = self.github, issue, issue + 30
        self.close_calls, self.close_error, self.close_applies = 0, None, True
        self.before_close = self.branch = None
        self.clean, self.local_sha = True, None
        self.policy_readers, self.environment_checks, self.environment_error = [], [], None
        self.row = {
            "number": issue, "state": "open", "closed_at": None, "pull_request": None, "body": "", "labels": [],
            "created_at": "2026-10-14T12:02:00Z", "sub_issues_summary": {"total": 0},
            "repository_url": f"https://api.github.com/repos/{fixtures.REPO}"}
        github.prs[self.pr] = {
            "number": self.pr, "state": "closed", "merged": True, "merged_at": "2026-10-14T12:30:00Z",
            "merge_commit_sha": MERGE_SHA, "title": "Implement the work", "head": {"sha": PR_HEAD},
            "body": f"Work.\n\nRefs #{issue}"}
        self.merge_message = "Merge the work"
        read_issue = github.issue

        def read(number):
            if number != issue:
                return read_issue(number)
            return {**copy.deepcopy(self.row), "comments": self.row.get(
                "comments", len(github.other_comments.get(issue, [])))}

        github.issue = read
        github.issues_all = lambda: [read(issue)]
        github.commit_details = lambda sha: {"message": self.merge_message if sha == MERGE_SHA else "other"}
        github.pull_request_commits = lambda _number: [{"sha": PR_HEAD, "commit": {"message": "Work"}}]
        github.pull_request_closing_issues = lambda _number: []
        github.issue_pull_request_cross_references = lambda _number: []
        github.close_issue = self.close
        if gate:
            pin_gate_selection(github, choose_gate_for_new_issue(
                github, fixtures.REPO, issue, "2026-10-14T12:03:00Z", activation_issue_number=fixtures.ISSUE))
        if activate:
            self.activate()
        self.logins = 0
        self.policy_readers.clear()
        self.environment_checks.clear()

    def close(self, number):
        assert number == self.issue
        self.close_calls += 1
        if self.close_applies:
            self.row.update(state="closed", closed_at="2026-10-14T14:00:00Z")
        if self.close_error:
            raise self.close_error
        return self.github.issue(number)

    def add_comment(self, body):
        return self.github.create_issue_comment(self.issue, body)["id"]

    def read_policy(self, *args):
        self.policy_readers.append(args[0])
        return super().read_policy(*args)

    def check_environment(self, name, *args):
        self.environment_checks.append((name, *args))
        if self.environment_error == name:
            raise LocalExecutionError(f"{name} failed")

    @contextlib.contextmanager
    def boundaries(self):
        with super().boundaries(), \
                patch("p_ases.cli.worktree_clean", side_effect=lambda _root: self.clean), \
                patch("p_ases.cli.current_branch", side_effect=lambda _root: self.branch or "main"), \
                patch("p_ases.cli.head_sha40", side_effect=lambda _root: self.local_sha or self.github.main_sha), \
                patch("p_ases.cli.require_local_activation_execution",
                      side_effect=lambda: self.check_environment("terminal")), \
                patch("p_ases.cli.require_isolated_device_admin_client",
                      side_effect=lambda client: self.check_environment("client", client)), \
                patch("p_ases.cli.read_verified_managed_policy", side_effect=self.read_policy):
            yield

    def finalize(self):
        return self.command("finalize", str(self.issue), str(self.pr))

    @property
    def intent(self) -> Path:
        return self.root / ".p_ases" / "delivery" / "deferred-close" / str(self.issue) / f"{MERGE_SHA}.json"


def exception_record(kind="INTENT", operation="OWNER_EXCEPTION_COMPLETE", pr=121, prefix="<!-- PASES_OWNER_EXCEPTION_"):
    payload = json.dumps({"operation": operation, "pr_number": pr}, sort_keys=True, separators=(",", ":"))
    return f"{prefix}{kind}_V1\n{payload}\n-->"


class NormalAutoCloseGitHub:
    repo = REPOSITORY

    def __init__(self):
        self.close_calls = 0

    def pull_request(self, number):
        if number != 42:
            raise AssertionError("wrong PR")
        return {
            "number": 42, "state": "closed", "merged": True,
            "merged_at": "2026-10-17T10:00:00Z", "merge_commit_sha": "e" * 40,
            "body": "Routine change.\n\nCloses #41",
        }

    def issue(self, number):
        if number != 41:
            raise AssertionError("wrong Issue")
        return {"number": 41, "state": "closed", "closed_at": "2026-10-17T10:01:00Z"}

    def repository_metadata(self):
        return {"default_branch": "main"}

    def branch(self, branch):
        if branch != "main":
            raise AssertionError("wrong branch")
        return {"commit": {"sha": "f" * 40}}

    def compare_commits(self, base, head):
        if (base, head) != ("e" * 40, "f" * 40):
            raise AssertionError("wrong merge/main comparison")
        return {"status": "identical"}


class DeferredIssueCloseTests(unittest.TestCase):
    """Close of an Issue after its Activation, from the command line entry (TST-F01-207)."""

    @contextlib.contextmanager
    def delivery(self, version, *args, production=None, **options):
        # The administrator login exists only for the configured repository, so V2 uses it.
        production = version == 2 if production is None else production
        with self.subTest(version=version, production=production), tempfile.TemporaryDirectory() as tmp, \
                fixtures.fixture_identity(**(fixtures.PRODUCTION if production else {})):
            yield DeferredDelivery(Path(tmp).resolve(), version, *args, **options)

    def assert_blocked(self, delivery, reason=None, *, logins=0):
        result = delivery.finalize()
        self.assertEqual((result["status"], delivery.exit_code), ("BLOCKED", 2), result)
        self.assertEqual((delivery.close_calls, delivery.logins), (0, logins), result)
        if reason is not None:
            self.assertRegex(" | ".join(result["reasons"]), reason)
        return result

    def test_normal_closes_association_still_finalizes_from_github_auto_close(self):
        output = io.StringIO()
        github = NormalAutoCloseGitHub()
        with contextlib.redirect_stdout(output):
            status = _delivery_finalize(SimpleNamespace(issue=41, pr=42), REPOSITORY, Path("."), github)
        result = json.loads(output.getvalue())
        self.assertEqual(status, 0)
        self.assertEqual(result["status"], "FINALIZED")
        self.assertEqual(result["issue_state"], "closed")
        self.assertEqual(github.close_calls, 0)

    def test_v2_closes_any_issue_once_with_one_login(self):
        for issue in (91, 205):
            with self.delivery(2, issue) as delivery:
                result = delivery.finalize()
                self.assertEqual((result["status"], delivery.exit_code), ("FINALIZED", 0), result)
                self.assertEqual((delivery.close_calls, delivery.logins), (1, 1))
                self.assertEqual(delivery.policy_readers, [delivery.admin] * 2)
                self.assertIsNot(delivery.admin, delivery.github)
                self.assertEqual(delivery.environment_checks, [("terminal",), ("client", delivery.admin)])
                self.assertEqual(result["activation_v2"]["ruleset_id"], 123)
                self.assertIsNone(result["activation_v3"])
                intent = json.loads(delivery.intent.read_bytes())
                self.assertEqual(intent["schema"], "PASES_DEFERRED_ISSUE_CLOSE_INTENT_V1")
                self.assertEqual(set(intent), V2_INTENT_FIELDS)
                self.assertEqual((intent["issue_number"], intent["pr_number"]), (issue, issue + 30))
                delivery.move_main("7" * 40)
                self.assertEqual(delivery.finalize()["status"], "FINALIZED")
                self.assertEqual(delivery.close_calls, 1)

    def test_v3_closes_without_a_login_and_names_the_skipped_ruleset(self):
        for production in (False, True):
            for issue in (91, 205):
                with self.delivery(3, issue, production=production) as delivery:
                    result = delivery.finalize()
                    self.assertEqual((result["status"], delivery.exit_code), ("FINALIZED", 0), result)
                    self.assertEqual((delivery.close_calls, delivery.logins), (1, 0))
                    self.assertEqual((delivery.policy_readers, delivery.environment_checks), ([], []))
                    self.assertIsNone(result["activation_v2"])
                    self.assertIn("was not verified", result["note"])
                    intent = json.loads(delivery.intent.read_bytes())
                    self.assertEqual(intent["schema"], "PASES_DEFERRED_ISSUE_CLOSE_INTENT_V2")
                    for value in (result["activation_v3"], intent):
                        self.assertEqual((value["ruleset_status"], value["ruleset_skip_reason"]),
                                         ("SKIPPED", "POLICY_ACCESS_UNAVAILABLE"))
                        self.assertFalse({"ruleset_id", "effective_policy_sha256", "ruleset_applied_record_id"}
                                         & set(value))
                    delivery.move_main("7" * 40)
                    self.assertEqual(delivery.finalize()["status"], "FINALIZED")
                    self.assertEqual(delivery.close_calls, 1)

    def test_each_changed_condition_blocks_before_the_login(self):
        def old_activation(delivery):
            delivery.github.prs[delivery.pr]["merged_at"] = "2026-10-14T13:01:00Z"

        def older_activation(delivery):
            delivery.github.prs[delivery.pr]["merged_at"] = "2026-10-14T13:02:00Z"

        def closed_issue(delivery):
            delivery.row.update(state="closed", closed_at="2026-10-14T13:30:00Z")

        def open_issue_with_intent(delivery):
            delivery.intent.parent.mkdir(parents=True)
            delivery.intent.write_text("{}", encoding="utf-8", newline="\n")

        def old_issue(delivery):
            delivery.row["created_at"] = "2026-10-14T11:00:00Z"

        def dirty_worktree(delivery):
            delivery.clean = False

        def other_branch(delivery):
            delivery.branch = "feature/x"

        def old_checkout(delivery):
            delivery.local_sha = "6" * 40

        def changed_profile(delivery):
            delivery.move_main("7" * 40, delivery.profile_path.read_bytes() + b"\n")

        def other_review_mode(delivery):
            profile = json.loads(delivery.profile_path.read_bytes())
            profile["final_delivery"] = {"review_mode": "external_reviewer"}
            delivery.profile_path.write_text(json.dumps(profile), encoding="utf-8", newline="\n")

        def changed_contract(delivery):
            content = verify_adc(delivery.github, fixtures.ISSUE).contract.content.replace(
                b"Each Gate Selection stays bound", b"All Gate Selections stay bound")
            publish_adc(delivery.github, fixtures.ISSUE, content, state="draft", supersede=True,
                        explicitly_approved=False)

        cases = {
            old_activation: "after the deferred-close PR merge", older_activation: "after the deferred-close PR merge",
            closed_issue: "closed before", open_issue_with_intent: "remains open", old_issue: "Gate Selection",
            dirty_worktree: "clean local default worktree", other_branch: "clean local default worktree",
            old_checkout: "clean local default worktree", changed_profile: "main profile differs",
            other_review_mode: "not the configured", changed_contract: "ADC differs",
        }
        for version in (2, 3):
            for change, reason in cases.items():
                with self.subTest(change=change.__name__), self.delivery(version) as delivery:
                    change(delivery)
                    self.assert_blocked(delivery, reason)

    def test_an_issue_without_a_gate_selection_stays_open_in_each_repository(self):
        for version, production in ((2, True), (3, True), (3, False)):
            with self.delivery(version, production=production, gate=False) as delivery:
                self.assert_blocked(delivery, "gate|Gate Selection")
                delivery.row["created_at"] = "2026-10-14T11:00:00Z"
                self.assert_blocked(delivery, "gate|Gate Selection")

    def test_v3_needs_the_owner_and_the_recorded_required_checks(self):
        users = ({"id": 43, "login": "other", "type": "User"}, {**fixtures.USER, "type": "Bot"})
        for user in users:
            with self.subTest(user=user), self.delivery(3) as delivery:
                delivery.github.authenticated_user = lambda user=user: dict(user)
                self.assert_blocked(delivery, "human repository owner")
        with self.delivery(3) as delivery:
            delivery.github.repository_metadata = lambda original=delivery.github.repository_metadata: {
                **original(), "owner": {"id": fixtures.USER["id"], "type": "Organization"}}
            self.assert_blocked(delivery)
        with self.delivery(3) as delivery:
            profile = json.loads(delivery.profile_path.read_bytes())
            profile["branch"]["required_checks"][0]["name"] = "other"
            delivery.profile_path.write_text(json.dumps(profile), encoding="utf-8", newline="\n")
            self.assert_blocked(delivery, "Required Checks differ")

    def test_v2_stops_when_the_policy_or_the_login_fails(self):
        def changed(delivery):
            delivery.policy["effective_policy_sha256"] = "9" * 64

        def unreadable(delivery):
            delivery.policy_errors = [RulesetManagementError("HTTP 403")]

        def no_login(delivery):
            delivery.login_error = AdminAuthError("ADMIN_DEVICE_LOGIN_UNAVAILABLE")

        def moved_main(delivery):
            read = delivery.read_policy

            def move(*args):
                delivery.move_main("7" * 40)
                return read(*args)

            delivery.read_policy = move

        def changed_record(delivery):
            delivery.policy["applied_record_id"] += 1

        def changed_between_reads(delivery):
            read = delivery.read_policy

            def second(*args):
                value = read(*args)
                return {**value, "extra": 1} if len(delivery.policy_readers) == 2 else value

            delivery.read_policy = second

        def other_repository(delivery):
            delivery.login_repository = "owner/other"

        def wrong_client(delivery):
            delivery.environment_error = "client"

        for change, reason in ((changed, "does not match"), (changed_record, "does not match"),
                               (changed_between_reads, "does not match"), (unreadable, "HTTP 403"),
                               (no_login, "LOGIN_UNAVAILABLE"), (other_repository, "different repository"),
                               (wrong_client, "client failed"), (moved_main, "main changed")):
            with self.subTest(change=change.__name__), self.delivery(2) as delivery:
                change(delivery)
                self.assert_blocked(delivery, reason, logins=1)
                self.assertFalse(delivery.intent.exists())

    def test_v2_needs_the_local_terminal_before_the_login(self):
        with self.delivery(2) as delivery:
            delivery.environment_error = "terminal"
            self.assert_blocked(delivery, "terminal failed")

    def test_an_issue_that_closes_during_the_proof_gets_no_request(self):
        for version in (2, 3):
            with self.delivery(version) as delivery:
                def closes(*args, **options):
                    delivery.row.update(state="closed", closed_at="2026-10-14T13:30:00Z")
                    return verify_adc(*args, **options)

                # The proof reads the ADC after the first read of the Issue state.
                with patch("p_ases.cli.verify_adc", side_effect=closes):
                    self.assert_blocked(delivery, "not open immediately before", logins=int(version == 2))
                self.assertFalse(delivery.intent.exists())

    def test_an_activation_that_changes_directly_before_the_close_blocks(self):
        from p_ases import cli

        for version in (2, 3):
            with self.delivery(version) as delivery:
                reads, real = [], cli.read_consumer_activation_history

                def changed(*args, **options):
                    reads.append(1)
                    history = real(*args, **options)
                    return history if len(reads) == 1 else history[:-1]

                with patch("p_ases.cli.read_consumer_activation_history", side_effect=changed):
                    self.assert_blocked(delivery, "latest Activation changed", logins=int(version == 2))
                self.assertEqual(len(reads), 2)
                self.assertFalse(delivery.intent.exists())

    def test_every_exception_record_of_this_pull_request_blocks(self):
        payload = '{"operation":"OWNER_EXCEPTION_COMPLETE","pr_number":121}'
        blocking = {
            "intent": [exception_record()],
            "applied": [exception_record(), exception_record("APPLIED")],
            "other marker form": [exception_record(prefix="  <!-- pases_Owner-Exception ")],
            "unreadable": ["<!-- PASES_OWNER_EXCEPTION_INTENT_V1\nnot json\n-->"],
            "one line": [f"<!-- PASES_OWNER_EXCEPTION_INTENT_V1 {payload} -->"],
            "duplicate key": ['<!-- PASES_OWNER_EXCEPTION_INTENT_V1\n{"operation":"OWNER_EXCEPTION_CONTINUE",'
                              '"operation":"OWNER_EXCEPTION_COMPLETE","pr_number":5}\n-->'],
            "unknown family": [exception_record("OTHER", pr=5)],
            "unknown operation": [exception_record(operation="OTHER", pr=5)],
            "no number": [exception_record(pr=None)],
            "text number": [exception_record(pr="121")],
            "false number": [exception_record(operation="OWNER_EXCEPTION_CONTINUE", pr=True)],
        }
        for version in (2, 3):
            for name, bodies in blocking.items():
                with self.subTest(record=name), self.delivery(version) as delivery:
                    for body in bodies:
                        delivery.add_comment(body)
                    result = self.assert_blocked(delivery, "exception")
                    self.assertRegex(result["reasons"][-1], "owner decides .* closes it on GitHub")
            with self.subTest(record="merge message"), self.delivery(version) as delivery:
                delivery.merge_message = f"Merge PR\n\n{EXCEPTION_SENTENCE}"
                self.assert_blocked(delivery, "message of an exception merge")
            with self.subTest(record="incomplete list"), self.delivery(version) as delivery:
                delivery.row["comments"] = 99
                self.assert_blocked(delivery, "cannot be read completely")

    def test_other_exception_records_do_not_block(self):
        for version in (2, 3):
            with self.delivery(version) as delivery:
                for pr in (None, delivery.pr, 5):
                    delivery.add_comment(exception_record(operation="OWNER_EXCEPTION_CONTINUE", pr=pr))
                delivery.add_comment(exception_record(pr=5))
                delivery.add_comment(f"A person wrote: {exception_record()}")
                self.assertEqual(delivery.finalize()["status"], "FINALIZED")

    def test_the_next_step_of_an_exception_follows_the_state(self):
        for version in (2, 3):
            with self.delivery(version) as delivery:
                delivery.add_comment(exception_record())
                with patch("p_ases.owner_recovery.exception_close_details", return_value=({}, "a" * 64)) as usable:
                    result = self.assert_blocked(delivery)
                self.assertRegex(result["reasons"][-1], "ISSUE_CLOSE procedure to close .*owner-authorize-plan "
                                 "ISSUE_CLOSE.*owner-authorize-commit.*exception-close-apply --approval-comment-id")
                self.assertEqual(usable.call_args.kwargs, {
                    "issue_number": delivery.issue, "pr_number": delivery.pr, "pr_head_sha40": PR_HEAD})
                result = self.assert_blocked(delivery, "ISSUE_CLOSE procedure is not available: .+")
                self.assertIn("owner decides", result["reasons"][-1])
                delivery.row.update(state="closed", closed_at="2026-10-14T13:30:00Z")
                result = self.assert_blocked(delivery)
                self.assertEqual(result["reasons"][1:], [f"Issue #{delivery.issue} is already closed"])

    def test_parent_undecided_and_activation_issues_stay_open(self):
        for version in (2, 3):
            for change, reason in (({"sub_issues_summary": {"total": 2}}, "parent Issue"),
                                   ({"sub_issues_summary": None}, "decided Issue kind"),
                                   ({"labels": [{"name": "kind:parent"}]}, "decided Issue kind")):
                with self.subTest(change=change), self.delivery(version, activate=False) as delivery:
                    delivery.activate()
                    delivery.logins = 0
                    delivery.row.update(change)
                    # Another repository already refuses an Issue without a decided kind at its owner check.
                    self.assert_blocked(delivery, f"{reason}|kind")
            with self.subTest(issue="activation"), self.delivery(version) as delivery:
                profile = json.loads(delivery.profile_path.read_bytes())
                profile["activation"] = {"issue_number": delivery.issue}
                delivery.profile_path.write_text(json.dumps(profile), encoding="utf-8", newline="\n")
                self.assert_blocked(delivery, "is the Activation Issue")

    def test_v1_and_no_record_wait_only_for_an_open_issue_without_an_intent(self):
        for no_record in (False, True):
            with self.subTest(no_record=no_record), self.delivery(2, activate=False) as delivery:
                empty = patch("p_ases.cli.read_consumer_activation_history", return_value=[])
                with empty if no_record else contextlib.nullcontext():
                    result = delivery.finalize()
                    self.assertEqual(result["status"], "MERGED_AWAITING_ISSUE_COMPLETION")
                    self.assertEqual((result["issue_state"], result["reasons"]), ("open", []))
                    delivery.intent.parent.mkdir(parents=True)
                    delivery.intent.write_text("{}", encoding="utf-8", newline="\n")
                    self.assert_blocked(delivery)
                    delivery.row.update(state="closed", closed_at="2026-10-14T13:30:00Z")
                    self.assert_blocked(delivery, "without a current verified Activation")
                    delivery.intent.unlink()
                    self.assert_blocked(delivery, "closed before")

    def test_only_main_may_differ_from_the_intent_after_the_close(self):
        for version in (2, 3):
            with self.delivery(version) as delivery:
                delivery.finalize()
                saved = json.loads(delivery.intent.read_bytes())
                for field in saved:
                    with self.subTest(field=field):
                        changed = {**saved, field: "5" * 40}
                        delivery.intent.write_text(json.dumps(changed), encoding="utf-8", newline="\n")
                        expected = "FINALIZED" if field == "default_branch_sha40" else "BLOCKED"
                        self.assertEqual(delivery.finalize()["status"], expected)
                for changed in ({**saved, "extra": 1}, {**saved, "default_branch_sha40": None}):
                    delivery.intent.write_text(json.dumps(changed), encoding="utf-8", newline="\n")
                    self.assertEqual(delivery.finalize()["status"], "BLOCKED")
                for text in ("[]", "null", "1", '"x"'):
                    delivery.intent.write_text(text, encoding="utf-8", newline="\n")
                    result = delivery.finalize()
                    self.assertEqual(result["status"], "BLOCKED")
                    self.assertNotIn("TypeError", " ".join(result["reasons"]))
                delivery.intent.write_text(json.dumps(saved), encoding="utf-8", newline="\n")
                delivery.row["closed_at"] = None
                self.assertIn("no close time", delivery.finalize()["reasons"][0])
                self.assertEqual(delivery.close_calls, 1)

    def test_a_lost_response_of_the_close_is_read_back_and_never_repeated(self):
        for version in (2, 3):
            for applied in (True, False):
                with self.subTest(applied=applied), self.delivery(version) as delivery:
                    delivery.close_error, delivery.close_applies = GitHubError("lost response"), applied
                    expected = "FINALIZED" if applied else "BLOCKED"
                    for _attempt in range(2):
                        self.assertEqual(delivery.finalize()["status"], expected)
                    self.assertEqual(delivery.close_calls, 1)


if __name__ == "__main__":
    unittest.main()
