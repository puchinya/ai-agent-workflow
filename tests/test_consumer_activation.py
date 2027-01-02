from __future__ import annotations

import copy
import hashlib
import json
import sys
import tempfile
import unittest
from contextlib import contextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.adc import ADCError, parse_adc, publish_adc, verify_adc  # noqa: E402
from p_ases import consumer_activation  # noqa: E402
from p_ases.consumer_activation import (  # noqa: E402
    APPROVAL_MARKER, ISSUE_MARKER, RECORD_MARKER, ConsumerActivationError, ConsumerActivationRecord,
    RequiredCheckEvidence, _default_activation_adc, _default_profile, _validate_merged_setup,
    activation_checkpoint_path, activation_profile,
    read_activation_checkpoint,
    read_consumer_activation_history, read_consumer_activation_record,
    setup_consumer_activation,
    verify_and_record_activation,
)
from p_ases.github import GitHubError  # noqa: E402
from p_ases.checkpoint import PRBinding, write_pr_binding  # noqa: E402
from p_ases.execution import ExecutionBinding, write_binding  # noqa: E402
from p_ases.gate_policy import (  # noqa: E402
    PASES_POLICY, choose_gate_for_new_issue, pin_gate_selection, read_gate_selection,
)
from p_ases.git import (  # noqa: E402
    GitError, activation_profile_bytes_at_commit, changed_paths_between, commit_and_push_one_path,
    fetch_remote_branch_exact, head_sha40, remote_branch_sha, run_git, worktree_clean,
)
from p_ases.work import execution_binding_path  # noqa: E402
from p_ases.phase_evidence import _check_activation  # noqa: E402
from p_ases.local_execution import LocalExecutionError  # noqa: E402
from p_ases.admin_auth import AdminAuthError  # noqa: E402
from p_ases.cli import main  # noqa: E402
from p_ases.ruleset_management import (  # noqa: E402
    APPLIED_MARKER, RulesetManagementError, _canonical as ruleset_canonical,
)


@contextmanager
def allow_v2_admin_access():
    """Supply the explicit local/device boundary only to V2-focused tests."""
    with patch("p_ases.consumer_activation.require_local_activation_execution"), \
            patch("p_ases.consumer_activation.require_isolated_device_admin_client"):
        yield


REPO = "owner/consumer"
REPOSITORY_ID = 9001
ISSUE = 71
PR = 81
MERGE_SHA = "a" * 40
HEAD_SHA = "b" * 40
MAIN_SHA = "c" * 40
APP_ID = 15368
MERGED_AT = "2026-10-14T12:00:00Z"
USER = {"id": 42, "login": "repo-admin", "type": "User"}


def comment_row(comment_id: int, body: str, *, author: dict | None = None,
                timestamp: str = "2026-10-14T12:01:00Z", issue_number: int = ISSUE) -> dict:
    return {
        "id": comment_id, "body": body, "created_at": timestamp,
        "updated_at": timestamp,
        "issue_url": f"https://api.github.com/repos/{REPO}/issues/{issue_number}",
        "html_url": f"https://github.com/{REPO}/issues/{issue_number}#issuecomment-{comment_id}",
        "url": f"https://api.github.com/repos/{REPO}/issues/comments/{comment_id}",
        "user": copy.deepcopy(author or USER),
    }


class FakeGitHub:
    repo = REPO

    def __init__(self):
        self.comments: list[dict] = []
        self.other_comments: dict[int, list[dict]] = {}
        self.issue_row = {
            "number": ISSUE, "state": "open", "pull_request": None,
            "repository_url": f"https://api.github.com/repos/{REPO}",
            "body": f"{ISSUE_MARKER}\n\nActivation policy and history.",
        }
        self.main_sha = MAIN_SHA
        self.comment_time = "2026-10-14T12:01:00Z"
        self.duplicate_issue = False
        self.issue_comment_list_calls = 0
        self.mutate_on_list_call: int | None = None
        self.mutate_marker = APPROVAL_MARKER
        self.fail_record_once = False
        self.fail_create_pr_once = False
        self.check_runs_reads = 0
        self.workflow_job_reads = 0
        self.workflow_jobs: dict[int, dict] = {}
        self.permission = "admin"
        self.ordinary_created_at = "2026-10-14T12:02:00Z"
        self.issue_created_at_by_number: dict[int, str] = {}
        self.head_sha = HEAD_SHA
        self.checks = [{"id": 1, "name": "ci", "head_sha": self.head_sha,
                        "created_at": "2026-10-14T11:59:00Z",
                        "started_at": "2026-10-14T11:59:01Z",
                        "completed_at": "2026-10-14T11:59:02Z",
                        "status": "completed", "conclusion": "success", "app": {"id": APP_ID}}]
        self.profile_bytes = json.dumps({
            "schema_version": 2, "initialized": True, "project_name": "consumer",
            "components": [], "branch": {"prefix": "feature", "max_slug_length": 48,
                                             "cleanup_on_switch": [],
                                             "required_checks": [{"name": "ci", "trusted_app_id": APP_ID}]},
            "workspace": {"isolation": "auto"},
            "milestones": {"mode": "optional", "version_source": None},
            "hooks": {"branch_switch": [], "verify_quick": [], "verify_final": []},
            "activation": {"issue_number": ISSUE},
        }).encode()
        self.pr = None
        self.prs: dict[int, dict] = {}
        self.next_pr_number = PR
        self.profile_by_commit = {MERGE_SHA: self.profile_bytes}
        self.setup_root: Path | None = None

    def repository_metadata(self):
        return {"default_branch": "main", "id": REPOSITORY_ID, "full_name": REPO,
                "owner": {"id": USER["id"], "login": REPO.split("/")[0], "type": "User"}}

    def branch(self, branch):
        sha = self.main_sha if branch == "main" else self.head_sha
        return {"name": branch, "commit": {"sha": sha}}

    def compare_commits(self, _base, _head):
        return {"status": "ahead"}

    def compare_commits(self, base, head):
        return {"status": "identical" if base == head else "ahead"}

    def authenticated_user(self):
        return copy.deepcopy(USER)

    def collaborator_permission(self, login):
        return {"permission": self.permission, "user": copy.deepcopy(USER)}

    def issues(self):
        if self.issue_row is None:
            return []
        rows = [copy.deepcopy(self.issue_row)]
        if self.duplicate_issue:
            duplicate = copy.deepcopy(self.issue_row)
            duplicate["number"] += 1
            rows.append(duplicate)
        return rows

    def create_issue(self, title, body):
        self.issue_row = {
            "number": ISSUE, "state": "open", "pull_request": None,
            "repository_url": f"https://api.github.com/repos/{REPO}", "body": body,
        }
        return {"number": ISSUE}

    def issue(self, number):
        if number == ISSUE:
            return copy.deepcopy(self.issue_row)
        return {"number": number, "state": "open", "pull_request": None,
                "repository_url": f"https://api.github.com/repos/{REPO}",
                "created_at": self.issue_created_at_by_number.get(number, self.ordinary_created_at)}

    def issue_comments(self, number):
        self.issue_comment_list_calls += 1
        selected_comments = self.comments if number == ISSUE else self.other_comments.get(number, [])
        if number == ISSUE and self.mutate_on_list_call == self.issue_comment_list_calls:
            target_id = next(row["id"] for row in self.comments
                             if row["body"].startswith(self.mutate_marker))
            target = next(row for row in self.comments if row["id"] == target_id)
            target["body"] += "\nmutated"
            self.mutate_on_list_call = None
        return copy.deepcopy(selected_comments)

    def issue_comment(self, number, comment_id):
        selected_comments = self.comments if number == ISSUE else self.other_comments.get(number, [])
        matches = [row for row in selected_comments if row["id"] == comment_id]
        if len(matches) != 1:
            raise GitHubError("comment missing or duplicated")
        return copy.deepcopy(matches[0])

    def create_issue_comment(self, number, body):
        if body.startswith(RECORD_MARKER) and self.fail_record_once:
            self.fail_record_once = False
            raise GitHubError("simulated lost record publication")
        selected_comments = self.comments if number == ISSUE else self.other_comments.setdefault(number, [])
        comment_id = max((row["id"] for row in selected_comments), default=0) + 1
        selected_comments.append(comment_row(comment_id, body, timestamp=self.comment_time, issue_number=number))
        return {"id": comment_id}

    def pull_requests_for_refs(self, **kwargs):
        return [copy.deepcopy(row) for row in self.prs.values()
                if row.get("base", {}).get("ref") == kwargs["base_ref"]
                and row.get("head", {}).get("ref") == kwargs["head_ref"]]

    def create_pull_request(self, *, title, body, head_ref, base_ref):
        if self.fail_create_pr_once:
            self.fail_create_pr_once = False
            raise GitHubError("simulated transient PR creation failure")
        adc = verify_adc(self, ISSUE)
        number = self.next_pr_number
        self.next_pr_number += 1
        head_sha = head_sha40(self.setup_root) if self.setup_root is not None else self.head_sha
        self.pr = {
            "number": number, "id": 800 + number, "state": "open", "merged": False, "draft": False,
            "html_url": f"https://github.com/{REPO}/pull/{PR}", "body": body,
            "base": {"ref": base_ref, "sha": MAIN_SHA, "repo": {"full_name": REPO, "id": REPOSITORY_ID}},
            "head": {"ref": head_ref, "sha": head_sha, "repo": {"full_name": REPO, "id": REPOSITORY_ID}},
        }
        self.pr["html_url"] = f"https://github.com/{REPO}/pull/{number}"
        self.prs[number] = self.pr
        self.proposed_adc = adc
        return {"number": number}

    def pull_request(self, number):
        if number not in self.prs:
            raise GitHubError("wrong PR")
        return copy.deepcopy(self.prs[number])

    def pull_request_files(self, number):
        return [{"filename": ".agent/project.json", "status": "modified"}]

    def regular_content_at_ref(self, path, ref):
        if path != ".agent/project.json" or ref not in self.profile_by_commit:
            raise GitHubError("wrong merged profile subject")
        return self.profile_by_commit[ref]

    def check_runs_for_ref(self, sha):
        self.check_runs_reads += 1
        return copy.deepcopy([row for row in self.checks if row["head_sha"] == sha])

    def check_run(self, check_run_id):
        matches = [row for row in self.checks if row["id"] == check_run_id]
        if len(matches) != 1:
            raise GitHubError("Check Run is missing or duplicated")
        return copy.deepcopy(matches[0])

    def workflow_job_for_check_run(self, check_run):
        self.workflow_job_reads += 1
        job = self.workflow_jobs.get(check_run.get("id"))
        if not isinstance(job, dict):
            raise GitHubError("Actions job is missing")
        if any(job.get(field) != check_run.get(field) for field in
               ("name", "head_sha", "status", "conclusion", "started_at", "completed_at")):
            raise GitHubError("Actions job does not match Check Run")
        return copy.deepcopy(job)


def setup_fake(github: FakeGitHub, *, merge: bool = True) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        profile_path = root / ".agent" / "project.json"
        profile_path.parent.mkdir(parents=True)
        setup_profile = json.loads(github.profile_bytes)
        if github.issue_row is None:
            setup_profile.pop("activation", None)
        profile_path.write_text(json.dumps(setup_profile, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        with patch("p_ases.consumer_activation.worktree_clean", return_value=True), \
                patch("p_ases.consumer_activation.discover_repository", return_value=REPO), \
                patch("p_ases.consumer_activation.current_branch", return_value="main"), \
                patch("p_ases.consumer_activation.head_sha40", return_value=MAIN_SHA), \
                patch("p_ases.consumer_activation.remote_branch_exists", return_value=False), \
                patch("p_ases.consumer_activation.branch_exists", return_value=False), \
                patch("p_ases.consumer_activation._ensure_setup_branch",
                      side_effect=lambda *_args: (github.head_sha, False)), \
                patch("p_ases.consumer_activation.switch_branch"):
            result = setup_consumer_activation(root, github)
    if result["status"] != "SETUP_PENDING" or result["pr"] != PR:
        raise AssertionError(result)
    if merge:
        github.pr.update({"state": "closed", "merged": True, "merged_at": MERGED_AT,
                          "merged_by": copy.deepcopy(USER), "merge_commit_sha": MERGE_SHA})
        github.prs[github.pr["number"]] = github.pr
        github.profile_by_commit[MERGE_SHA] = github.profile_bytes


def local_consumer_checkout(parent: Path) -> tuple[Path, str]:
    root = parent / "consumer"
    root.mkdir()
    run_git(root, "init", "--quiet", "--initial-branch=main")
    run_git(root, "config", "user.email", "test@example.invalid")
    run_git(root, "config", "user.name", "P-ASES tests")
    project = root / ".agent" / "project.json"
    project.parent.mkdir()
    profile = _default_profile(REPO)
    profile["branch"]["required_checks"] = [{"name": "ci", "trusted_app_id": APP_ID}]
    project.write_text(json.dumps(profile, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    run_git(root, "add", "--", ".agent/project.json")
    run_git(root, "commit", "--quiet", "-m", "baseline")
    base = head_sha40(root)
    bare = parent / "github.com" / "owner" / "consumer.git"
    bare.parent.mkdir(parents=True)
    run_git(parent, "init", "--quiet", "--bare", str(bare))
    # Keep the fake local remote's path GitHub-shaped on Windows too, where
    # native paths otherwise use backslashes and fail discover_repository().
    run_git(root, "remote", "add", "origin", bare.as_posix())
    run_git(root, "push", "--quiet", "--set-upstream", "origin", "main")
    return root, base


def clone_main_only(parent: Path, remote: Path) -> Path:
    root = parent / "consumer-independent-checkout"
    run_git(parent, "clone", "--quiet", "--single-branch", "--branch", "main",
            remote.as_posix(), str(root))
    run_git(root, "config", "user.email", "test@example.invalid")
    run_git(root, "config", "user.name", "P-ASES tests")
    return root


def watch_activation_writes(github: FakeGitHub):
    return {
        name: unittest.mock.Mock(wraps=getattr(github, name))
        for name in ("create_issue", "create_issue_comment", "create_pull_request")
    }


PRODUCTION = {"REPO": "puchinya/ai-agent-workflow", "REPOSITORY_ID": 1401910271,
              "USER": {"id": 3744776, "login": "puchinya", "type": "User"}}


@contextmanager
def fixture_identity(**values):
    """Use another repository, repository ID, or owner for every row of these fixtures."""
    with patch.multiple(sys.modules[__name__], **values) if values else nullcontext(), \
            patch.object(FakeGitHub, "repo", values.get("REPO", REPO)):
        yield


class SuccessorActivation:
    """A V1 Activation and then a V2 or V3 one, made by the real setup and record functions.

    Only the login, the local Git state, and the Ruleset reads are replaced.
    """

    def __init__(self, root: Path, version: int):
        self.root, self.version, self.logins = root, version, 0
        self.github = github = FakeGitHub()
        setup_fake(github)
        verify_and_record_activation(github, PR)
        revised = github.proposed_adc.contract.content.replace(
            b"Every Gate Selection stays bound", b"Each Gate Selection stays bound")
        publish_adc(github, ISSUE, revised, state="draft", supersede=True, explicitly_approved=False)
        github.comment_time = "2026-10-14T13:01:00Z"
        github.head_sha = "d" * 40
        github.checks.append({**github.checks[0], "id": 2, "head_sha": github.head_sha})
        profile = _default_profile(REPO)
        profile.update(branch={**profile["branch"], "required_checks": [{"name": "ci", "trusted_app_id": APP_ID}]},
                       final_delivery={"review_mode": "solo_owner"}, activation={"issue_number": ISSUE})
        self.profile_path = root / ".agent" / "project.json"
        self.profile_path.parent.mkdir(parents=True)
        self.move_main("1" * 40, (json.dumps(profile, sort_keys=True, indent=2) + "\n").encode())
        list_rows = github.pull_requests_for_refs
        # A list row of GitHub does not have the field `merged`.
        github.pull_requests_for_refs = lambda **refs: [
            {key: value for key, value in row.items() if key != "merged"} for row in list_rows(**refs)]
        create = github.create_issue_comment
        self.fail_marker = None

        def create_comment(number, body):
            if self.fail_marker and body.startswith(self.fail_marker):
                self.fail_marker = None
                raise GitHubError("simulated lost comment")
            return create(number, body)

        github.create_issue_comment = create_comment
        github.pull_reviews = lambda _number: [{
            "id": 5, "user": copy.deepcopy(USER), "state": "APPROVED", "commit_id": github.head_sha,
            "submitted_at": "2026-10-14T12:59:30Z"}]
        github.pull_review_threads = lambda _number: []

        def denied():
            raise GitHubError("policy unavailable", status_code=403)

        github.repository_rulesets = denied
        self.policy_errors: list[Exception] = []
        self.plan = {"blockers": [], "diff": {"operation": "noop"}, "plan_sha256": "d" * 64,
                     "policy_proof": {"status": "VERIFIED"}}
        self.login_error: Exception | None = None
        self.login_repository: str | None = None
        if version == 2:
            self.apply_policy("c" * 64)

    def apply_policy(self, digest: str) -> None:
        """Append the owner approval and the applied record of one Ruleset policy."""
        comments = self.github.comments
        predecessor = getattr(self, "policy", {}).get("applied_record_id")
        approval_id = max(row["id"] for row in comments) + 1
        plan_sha = digest[::-1].replace("c", "d")
        payload = {
            "actor_id": USER["id"], "actor_login": USER["login"], "approval_comment_id": approval_id,
            "effective_policy_sha256": digest, "plan_sha256": plan_sha,
            "predecessor_comment_id": predecessor, "repository": REPO, "repository_id": REPOSITORY_ID,
            "ruleset_body_sha256": "e" * 64, "ruleset_id": 123, "schema": "PASES_RULESET_APPLIED_V1",
        }
        comments.extend([
            comment_row(approval_id, f"PASES-RULESET-APPROVE: {plan_sha}\nPASES-REPOSITORY: {REPO}",
                        timestamp="2026-10-14T12:58:00Z"),
            comment_row(approval_id + 1, APPLIED_MARKER + ruleset_canonical(payload).decode() + "\n-->",
                        timestamp="2026-10-14T12:58:01Z")])
        self.policy = {"ruleset_id": 123, "effective_policy_sha256": digest, "applied_record_id": approval_id + 1}

    def move_main(self, sha: str, profile: bytes | None = None) -> None:
        if profile is not None:
            self.profile_path.write_bytes(profile)
        self.github.main_sha = sha
        self.github.profile_by_commit[sha] = self.profile_path.read_bytes()

    def read_policy(self, *_args):
        if self.policy_errors:
            raise self.policy_errors.pop(0)
        return dict(self.policy)

    @contextmanager
    def login(self, _repository):
        self.logins += 1
        if self.login_error is not None:
            raise self.login_error
        self.admin = SimpleNamespace(repo=self.login_repository or REPO,
                                     collaborator_permission=self.github.collaborator_permission)
        yield self.admin

    @contextmanager
    def boundaries(self):
        target = "p_ases.consumer_activation."

        def prepare(_root, _ref, _base, content):
            self.prepared = content
            return self.github.head_sha, False

        with allow_v2_admin_access(), \
                patch(target + "worktree_clean", return_value=True), \
                patch(target + "discover_repository", return_value=REPO), \
                patch(target + "current_branch", return_value="main"), \
                patch(target + "head_sha40", side_effect=lambda _root: self.github.main_sha), \
                patch(target + "_ensure_setup_branch", side_effect=prepare), \
                patch(target + "switch_branch"), patch(target + "write_ruleset_plan"), \
                patch(target + "build_ruleset_plan", side_effect=lambda *_args, **_values: dict(self.plan)), \
                patch(target + "read_verified_managed_policy", side_effect=self.read_policy), \
                patch("p_ases.cli.discover_repository", return_value=REPO), \
                patch("p_ases.cli.GitHub", return_value=self.github), \
                patch("p_ases.cli.temporary_admin_client", side_effect=self.login):
            yield

    def command(self, *words: str) -> dict:
        """Run one delivery command from its entry and return its JSON result."""
        with self.boundaries(), patch("p_ases.cli._json") as emit:
            self.exit_code = main(["delivery", *words, "--repo", REPO, "--root", str(self.root)])
        return emit.call_args.args[0]

    def setup(self, *options: str) -> dict:
        return self.command("consumer-activation-setup", *(["--skip-ruleset"] if self.version == 3 else []), *options)

    def prepare_pr(self) -> int:
        if self.version == 3:
            self.login_error = AdminAuthError("ADMIN_DEVICE_LOGIN_UNAVAILABLE")
            offer = self.command("consumer-activation-setup")
            assert offer["status"] == "RULESET_SKIP_DECISION_REQUIRED", offer
        result = self.setup()
        assert result["status"] == "SETUP_PENDING", result
        return result["pr"]

    def merge(self, number: int, merge_sha: str = "e" * 40) -> None:
        self.github.prs[number].update({
            "state": "closed", "merged": True, "merged_at": "2026-10-14T13:00:00Z",
            "merged_by": copy.deepcopy(USER), "merge_commit_sha": merge_sha,
            "user": {"id": 43, "type": "User", "login": "author"}})
        self.move_main(merge_sha, self.prepared)

    def activate(self) -> int:
        """Finish the second Activation with the verify command, and return its record comment ID."""
        number = self.prepare_pr()
        self.merge(number)
        self.login_error = None
        result = self.command("consumer-activation-verify", str(number))
        assert result["status"] == "ACTIVATED", result
        return result["activation_comment_id"]

    @property
    def checkpoint(self) -> Path:
        return activation_checkpoint_path(self.root, ISSUE)

    def checkpoint_pr(self) -> int | None:
        return read_activation_checkpoint(self.checkpoint).setup_pr_number

    def records(self) -> int:
        markers = (RECORD_MARKER, consumer_activation.RECORD_MARKER_V2, consumer_activation.RECORD_MARKER_V3)
        return sum(row["body"].startswith(markers) for row in self.github.comments)

    def writes(self) -> tuple[int, int]:
        return len(self.github.prs), self.records()


class ConsumerActivationTests(unittest.TestCase):
    def test_ruleset_skip_requires_current_failure_and_records_no_policy_claim(self):
        github = FakeGitHub()
        profile = _default_profile(REPO)
        profile["branch"]["required_checks"] = [{"name": "ci", "trusted_app_id": APP_ID},
                                               {"name": "build", "trusted_app_id": APP_ID}]
        github.checks.append({**github.checks[0], "id": 2, "name": "build"})
        profile["final_delivery"] = {"review_mode": "solo_owner"}
        profile["activation"] = {"issue_number": ISSUE}
        blocked = {"blockers": ["CURRENT_BRANCH_POLICY_READBACK_INCOMPLETE"],
                   "diff": {"operation": "blocked"}, "plan_sha256": "d" * 64}
        setup_bytes = {}
        with tempfile.TemporaryDirectory() as tmp, allow_v2_admin_access(), \
                patch("p_ases.consumer_activation.worktree_clean", return_value=True), \
                patch("p_ases.consumer_activation.discover_repository", return_value=REPO), \
                patch("p_ases.consumer_activation.current_branch", return_value="main"), \
                patch("p_ases.consumer_activation.head_sha40", return_value=MAIN_SHA), \
                patch("p_ases.consumer_activation._ensure_setup_branch",
                      side_effect=lambda _root, _ref, _base, content:
                      (setup_bytes.setdefault("profile", content) and (HEAD_SHA, False))), \
                patch("p_ases.consumer_activation.switch_branch"), \
                patch("p_ases.consumer_activation.build_ruleset_plan", return_value=blocked) as plan, \
                patch("p_ases.consumer_activation._ruleset_access_unavailable", return_value=True) as access, \
                patch("p_ases.consumer_activation.read_verified_managed_policy",
                      side_effect=AssertionError("skip must not claim verified policy")):
            root = Path(tmp)
            path = root / ".agent" / "project.json"
            path.parent.mkdir()
            path.write_text(json.dumps(profile, sort_keys=True, indent=2) + "\n", encoding="utf-8")
            first = setup_consumer_activation(root, github, policy_github=github)
            self.assertEqual(first["status"], "RULESET_SKIP_DECISION_REQUIRED")
            self.assertEqual(github.prs, {})
            access.return_value = False
            with self.assertRaisesRegex(ConsumerActivationError, "no longer confirmed"):
                setup_consumer_activation(root, github, skip_ruleset=True)
            self.assertEqual(github.prs, {})
            access.return_value = True
            result = setup_consumer_activation(root, github, skip_ruleset=True)
            self.assertEqual(result["status"], "SETUP_PENDING")
            self.assertEqual(result["ruleset_status"], "SKIPPED")
            self.assertTrue(github.pr["body"].startswith(consumer_activation.SETUP_MARKER_V3))
            with self.assertRaisesRegex(ConsumerActivationError, "merged setup PR"):
                verify_and_record_activation(github, PR)
            github.pr.update({"state": "closed", "merged": True, "merged_at": MERGED_AT,
                              "merged_by": copy.deepcopy(USER), "merge_commit_sha": MERGE_SHA,
                              "user": {"id": 43, "type": "User", "login": "author"}})
            github.profile_by_commit[MERGE_SHA] = setup_bytes["profile"]
            review = {"id": 5, "user": copy.deepcopy(USER), "state": "APPROVED", "commit_id": HEAD_SHA,
                      "submitted_at": "2026-10-14T11:59:30Z"}
            github.pull_reviews = lambda _number: []
            github.pull_review_threads = lambda _number: []
            with self.assertRaisesRegex(ConsumerActivationError, "independent approval"):
                verify_and_record_activation(github, PR)
            github.pull_reviews = lambda _number: [review]
            github.checks[0]["conclusion"] = "failure"
            with self.assertRaisesRegex(ConsumerActivationError, "did not pass"):
                verify_and_record_activation(github, PR)
            github.checks[0]["conclusion"] = "success"
            github.pull_reviews = lambda _number: [review, {**review, "id": 6,
                "state": "CHANGES_REQUESTED", "submitted_at": "2026-10-14T11:59:40Z"}]
            with self.assertRaisesRegex(ConsumerActivationError, "independent approval"):
                verify_and_record_activation(github, PR)
            github.pull_reviews = lambda _number: [review]
            record, record_id = verify_and_record_activation(github, PR, root=root)
            self.assertEqual(record.schema_version, 3)
            self.assertEqual(record.ruleset_skip_reason, consumer_activation.RULESET_SKIP_REASON)
            self.assertIsNone(record.ruleset_id)
            self.assertEqual(record.activated_at, github.comment_time)
            self.assertEqual(read_activation_checkpoint(activation_checkpoint_path(root, ISSUE)).policy_status,
                             "SKIPPED")
            self.assertEqual(read_consumer_activation_record(github, REPO, ISSUE), (record, record_id))
            self.assertTrue(any(row["body"].startswith(consumer_activation.RECORD_MARKER_V3)
                                for row in github.comments))
            damaged = record.payload()
            damaged["ruleset_id"] = 123
            with self.assertRaises(ConsumerActivationError):
                ConsumerActivationRecord.from_payload(damaged)
            path.write_bytes(setup_bytes["profile"])
            reused = setup_consumer_activation(root, github, skip_ruleset=True)
            self.assertEqual(reused["status"], "ACTIVE")
            self.assertTrue(reused["reused"])

    def test_ruleset_skip_rejects_missing_checkpoint_and_unrelated_blockers(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ConsumerActivationError, "checkpoint"):
                consumer_activation._setup_skipped_ruleset(
                    Path(tmp), FakeGitHub(), default_branch="main", repository_id=9001,
                    owner_id=USER["id"], issue_number=ISSUE, adc=None, history=[],
                    profile_content=b"{}", checks=(("ci", APP_ID),),
                )
        blocked = {"status": "BLOCKED", "stage": "POLICY_PLAN", "blockers": ["IDENTITY_MISMATCH"]}
        self.assertEqual(consumer_activation._offer_ruleset_skip(blocked), blocked)
        self.assertEqual(consumer_activation._offer_ruleset_skip(
            {"status": "PENDING_APPROVAL", "stage": "AWAIT_OWNER_POLICY_DECISION"})["status"], "PENDING_APPROVAL")

    def test_ruleset_access_probe_only_offers_skip_for_http_403(self):
        github = FakeGitHub()
        github.repository_rulesets = lambda: []
        github.effective_branch_rules = lambda _branch: []
        github.branch_protection = lambda _branch: {}
        self.assertFalse(consumer_activation._ruleset_access_unavailable(github, "main"))
        def denied():
            raise GitHubError("policy unavailable", status_code=403)
        github.repository_rulesets = denied
        self.assertTrue(consumer_activation._ruleset_access_unavailable(github, "main"))
        def failed():
            raise GitHubError("server failure", status_code=500)
        github.repository_rulesets = failed
        with self.assertRaisesRegex(ConsumerActivationError, "probe failed"):
            consumer_activation._ruleset_access_unavailable(github, "main")

    def test_ruleset_write_denial_requires_exact_unchanged_plan(self):
        github = FakeGitHub()
        def denied(*_args):
            raise GitHubError("write denied", status_code=403)
        github.create_repository_ruleset = denied
        github.update_repository_ruleset = lambda *_args: {}
        with consumer_activation.observe_ruleset_write_denials(github) as denials:
            with self.assertRaises(GitHubError):
                github.create_repository_ruleset({})
            github.update_repository_ruleset(1, {})
        self.assertEqual(denials, ["create_repository_ruleset"])
        self.assertIs(github.create_repository_ruleset, denied)
        binding = {"activation_issue_number": ISSUE, "adc_comment_id": 10, "adc_sha256": "a" * 64,
                   "predecessor_record_id": None, "base_sha40": MAIN_SHA,
                   "setup_branch": "pases/consumer-activation-71-test", "setup_commit_sha40": HEAD_SHA}
        plan = {"activation_binding": binding, "plan_sha256": "d" * 64}
        checkpoint = consumer_activation.ActivationCheckpoint(
            repository=REPO, repository_id=9001, owner_id=USER["id"], activation_issue_number=ISSUE,
            adc_comment_id=10, adc_sha256="a" * 64, predecessor_record_id=None, default_branch="main",
            default_branch_sha40=MAIN_SHA, review_mode="solo_owner", required_checks=(("ci", APP_ID),),
            stage="AWAIT_OWNER_POLICY_DECISION", status="PENDING_APPROVAL",
            setup_branch=binding["setup_branch"], setup_commit_sha40=HEAD_SHA, plan_sha256="d" * 64,
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = activation_checkpoint_path(root, ISSUE)
            consumer_activation.write_activation_checkpoint(path, checkpoint, root=root)
            with patch("p_ases.consumer_activation.build_ruleset_plan", return_value={"plan_sha256": "e" * 64}):
                with self.assertRaisesRegex(ConsumerActivationError, "changed"):
                    consumer_activation.record_ruleset_write_denial(root, github, plan, denials)
            with patch("p_ases.consumer_activation.build_ruleset_plan", return_value=plan):
                offer = consumer_activation.record_ruleset_write_denial(root, github, plan, denials)
            self.assertEqual(offer["status"], "RULESET_SKIP_DECISION_REQUIRED")
            self.assertEqual(offer["required_setting_inventory"]["repository_ruleset"], "BLOCKED")
            self.assertEqual(read_activation_checkpoint(path).policy_status, "WRITE_DENIED")
            self.assertIsNone(consumer_activation.record_ruleset_write_denial(root, github, plan, []))

    def test_skipped_setup_merge_gate_still_requires_checks_and_review(self):
        repository = REPO
        branch = consumer_activation._setup_branch(ISSUE, "a" * 64, None, version=3)
        expected = {"schema": "PASES_CONSUMER_ACTIVATION_SETUP_V3", "activation_issue_number": ISSUE,
                    "activation_profile_sha256": hashlib.sha256(b"profile").hexdigest(),
                    "adc_comment_id": 10, "adc_sha256": "a" * 64, "adc_state": "approved",
                    "predecessor_record_id": None, "review_mode": "solo_owner", "setup_branch": branch,
                    "ruleset_skip_reason": consumer_activation.RULESET_SKIP_REASON,
                    "required_checks": [{"context": "ci", "integration_id": APP_ID}]}
        github = FakeGitHub()
        github.repo = repository
        github.repository_metadata = lambda: {"id": 9001, "full_name": repository, "default_branch": "main",
                                               "owner": {"id": 3744776, "type": "User"}}
        github.pull_request = lambda _n: {"number": PR, "state": "open", "draft": False, "mergeable": True,
            "body": consumer_activation._body(consumer_activation.SETUP_MARKER_V3, expected),
            "title": "Activation setup",
            "base": {"ref": "main", "sha": MAIN_SHA, "repo": {"id": 9001, "full_name": repository}},
            "head": {"ref": branch, "sha": HEAD_SHA, "repo": {"id": 9001, "full_name": repository}},
            "user": {"id": 43, "type": "User"}}
        github.issue = lambda _n: {"number": ISSUE, "state": "open", "body": ISSUE_MARKER,
                                    "repository_url": f"https://api.github.com/repos/{repository}"}
        github.branch = lambda _n: {"commit": {"sha": MAIN_SHA}}
        github.regular_content_at_ref = lambda *_args: b"profile"
        github.pull_review_decision = lambda _n: {"state": "OPEN", "headRefOid": HEAD_SHA,
                                                  "reviewDecision": "APPROVED"}
        github.pull_reviews = lambda _n: [{"id": 8, "state": "APPROVED", "commit_id": HEAD_SHA,
                                           "user": {"id": 42, "type": "User"}}]
        github.pull_review_threads = lambda _n: []
        from types import SimpleNamespace
        adc = SimpleNamespace(pointer=SimpleNamespace(comment_id=10, sha256="a" * 64, state="approved"))
        with patch("p_ases.consumer_activation._check_setup_pr"), \
                patch("p_ases.consumer_activation.read_consumer_activation_history", return_value=[]), \
                patch("p_ases.consumer_activation.verify_adc", return_value=adc), \
                patch("p_ases.consumer_activation._validate_profile_bytes",
                      return_value=({"final_delivery": {"review_mode": "solo_owner"}}, (("ci", APP_ID),))), \
                patch("p_ases.consumer_activation.read_verified_managed_policy",
                      side_effect=AssertionError("skipped policy must not be read")):
            result = consumer_activation.verify_setup_pr_ready_to_merge(github, PR)
            self.assertIsNone(result["ruleset_id"])
            details = consumer_activation.skipped_setup_merge_details(
                github, issue_number=ISSUE, pr_number=PR, pr_head_sha40=HEAD_SHA)
            self.assertEqual(details["pr_base_sha40"], MAIN_SHA)
            self.assertEqual(details["target_issue_number"], ISSUE)
            with self.assertRaisesRegex(ConsumerActivationError, "identity differs"):
                consumer_activation.skipped_setup_merge_details(
                    github, issue_number=ISSUE, pr_number=PR, pr_head_sha40="d" * 40)
            original_pr = github.pull_request
            with patch.object(github, "pull_request", side_effect=lambda n: {**original_pr(n), "title": "Fixes #2"}):
                with self.assertRaisesRegex(ConsumerActivationError, "leave its Issue open"):
                    consumer_activation.skipped_setup_merge_details(
                        github, issue_number=ISSUE, pr_number=PR, pr_head_sha40=HEAD_SHA)
            from p_ases import owner_authorization
            subject = hashlib.sha256(owner_authorization._canonical({
                "repository": repository, "target_issue_number": ISSUE, "pr_number": PR,
                "pr_head_sha40": HEAD_SHA, "details": details,
            })).hexdigest()
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value=MAIN_SHA):
                plan = owner_authorization.create_authorization_plan(
                    github, ROOT, operation="PR_MERGE", subject_sha256=subject, issue_number=ISSUE,
                    target_issue_number=ISSUE, pr_number=PR, pr_head_sha40=HEAD_SHA, details=details)
                self.assertEqual(plan["repository"], repository)
                self.assertEqual(plan["repository_id"], 9001)
                with self.assertRaises(ValueError):
                    owner_authorization.create_authorization_plan(
                        github, ROOT, operation="PR_MERGE", subject_sha256="0" * 64, issue_number=ISSUE,
                        target_issue_number=ISSUE, pr_number=PR, pr_head_sha40=HEAD_SHA, details=details)
            with patch.object(github, "pull_request", side_effect=lambda n: {
                    **original_pr(n), "state": "closed", "merged": True, "merge_commit_sha": MERGE_SHA,
                    "merged_by": {"id": 3744776, "type": "User"}}):
                merged_details = consumer_activation.skipped_setup_merge_details(
                    github, issue_number=ISSUE, pr_number=PR, pr_head_sha40=HEAD_SHA,
                    merged=True, frozen_base_sha40=MAIN_SHA)
                self.assertEqual(merged_details, details)
                from p_ases.cli import _merge_readback
                with patch.object(github, "commit_details", create=True, return_value={"message": "Merge approved setup"}):
                    readback = _merge_readback(github, plan)
                self.assertEqual(readback["issue_state"], "open")
            github.pull_reviews = lambda _n: []
            with self.assertRaisesRegex(ConsumerActivationError, "independent human approval"):
                consumer_activation.verify_setup_pr_ready_to_merge(github, PR)
            with patch.object(github, "pull_request", side_effect=lambda n: {
                    **original_pr(n), "user": {"id": 3744776, "type": "User"}}), \
                    patch.object(github, "pull_review_decision", return_value={
                        "state": "OPEN", "headRefOid": HEAD_SHA, "reviewDecision": "REVIEW_REQUIRED"}):
                waived = consumer_activation.verify_setup_pr_ready_to_merge(
                    github, PR, solo_owner_review=True)
                self.assertEqual(waived["reviewer_ids"], [])
                self.assertEqual(waived["review_authority"], "EXACT_OWNER_PR_MERGE_V1")
                scoped = consumer_activation.skipped_setup_merge_details(
                    github, issue_number=ISSUE, pr_number=PR, pr_head_sha40=HEAD_SHA, solo_owner_review=True)
                self.assertEqual(scoped["review_authority"], "EXACT_OWNER_PR_MERGE_V1")
                self.assertNotEqual(scoped, details)
                github.pull_reviews = lambda _n: [{"state": "CHANGES_REQUESTED"}]
                with self.assertRaisesRegex(ConsumerActivationError, "requested changes"):
                    consumer_activation.verify_setup_pr_ready_to_merge(github, PR, solo_owner_review=True)
                github.pull_reviews = lambda _n: []
            with self.assertRaisesRegex(ConsumerActivationError, "repository owner"):
                consumer_activation.verify_setup_pr_ready_to_merge(github, PR, solo_owner_review=True)
            github.checks[0]["conclusion"] = "failure"
            with self.assertRaisesRegex(ConsumerActivationError, "not currently successful"):
                consumer_activation.verify_setup_pr_ready_to_merge(github, PR)

    def test_solo_owner_setup_requires_exact_premerge_owner_decision(self):
        from types import SimpleNamespace
        owner = {"id": 42, "type": "User"}
        pr = {"user": owner, "merged_by": owner, "merge_commit_sha": MERGE_SHA, "body": "setup"}
        github = SimpleNamespace(
            repo=REPO, repository_metadata=lambda: {"id": 123, "owner": owner},
            commit_details=lambda _: {"parents": [{"sha": MAIN_SHA}, {"sha": HEAD_SHA}]},
            issue_comments=lambda _: [{"id": 9, "body": "<!-- PASES_OWNER_DECISION_V4"}],
            pull_reviews=lambda _: [], pull_review_threads=lambda _: [],
        )
        decision = SimpleNamespace(operation="PR_MERGE", subject_sha256="",
                                   pr_number=PR, pr_head_sha40=HEAD_SHA,
                                   plan_sha256="d" * 64, approval_scope_sha256="e" * 64)
        details = {"review_authority": "EXACT_OWNER_PR_MERGE_V1"}
        subject = hashlib.sha256(consumer_activation._canonical({
            "repository": REPO, "target_issue_number": ISSUE, "pr_number": PR,
            "pr_head_sha40": HEAD_SHA, "details": details,
        })).hexdigest()
        decision.subject_sha256 = subject
        verified = SimpleNamespace(comment_id=9, created_at="2026-10-14T11:59:00Z")
        with patch("p_ases.consumer_activation._decode", return_value={"activation_issue_number": ISSUE}), \
                patch("p_ases.consumer_activation.skipped_setup_merge_details", return_value=details), \
                patch("p_ases.owner_consent.parse_owner_decision", return_value=decision), \
                patch("p_ases.owner_consent.read_verified_owner_decision", return_value=verified) as read:
            consumer_activation._verify_solo_owner_setup_review(github, PR, pr, HEAD_SHA, MERGED_AT)
            self.assertEqual(read.call_args.kwargs["subject_sha256"], subject)
            self.assertEqual(read.call_args.kwargs["expected_pr_head_sha40"], HEAD_SHA)
            verified.created_at = "2026-10-14T12:01:00Z"
            with self.assertRaisesRegex(ConsumerActivationError, "before merge"):
                consumer_activation._verify_solo_owner_setup_review(github, PR, pr, HEAD_SHA, MERGED_AT)
            verified.created_at = "2026-10-14T11:59:00Z"
            github.pull_review_threads = lambda _: [{"isResolved": False}]
            with self.assertRaisesRegex(ConsumerActivationError, "unresolved"):
                consumer_activation._verify_solo_owner_setup_review(github, PR, pr, HEAD_SHA, MERGED_AT)
            github.pull_review_threads = lambda _: []
            github.pull_reviews = lambda _: [{"state": "CHANGES_REQUESTED"}]
            with self.assertRaisesRegex(ConsumerActivationError, "requested changes"):
                consumer_activation._verify_solo_owner_setup_review(github, PR, pr, HEAD_SHA, MERGED_AT)
            github.issue_comments = lambda _: []
            with self.assertRaisesRegex(ConsumerActivationError, "missing or ambiguous"):
                consumer_activation._verify_solo_owner_setup_review(github, PR, pr, HEAD_SHA, MERGED_AT)

    def test_unavailable_admin_can_prepare_skip_only_after_live_policy_denial(self):
        github = FakeGitHub()
        profile = _default_profile(REPO)
        profile["branch"]["required_checks"] = [{"name": "ci", "trusted_app_id": APP_ID}]
        profile["final_delivery"] = {"review_mode": "solo_owner"}
        profile["activation"] = {"issue_number": ISSUE}
        def denied():
            raise GitHubError("policy unavailable", status_code=403)
        github.repository_rulesets = denied
        with tempfile.TemporaryDirectory() as tmp, \
                patch("p_ases.consumer_activation.worktree_clean", return_value=True), \
                patch("p_ases.consumer_activation.discover_repository", return_value=REPO), \
                patch("p_ases.consumer_activation.current_branch", return_value="main"), \
                patch("p_ases.consumer_activation.head_sha40", return_value=MAIN_SHA), \
                patch("p_ases.consumer_activation._ensure_setup_branch", return_value=(HEAD_SHA, False)), \
                patch("p_ases.consumer_activation.build_ruleset_plan",
                      side_effect=AssertionError("no admin policy plan")), \
                patch("p_ases.consumer_activation.require_local_activation_execution",
                      side_effect=AssertionError("skip must not require Admin device")):
            root = Path(tmp)
            path = root / ".agent" / "project.json"
            path.parent.mkdir()
            path.write_text(json.dumps(profile, sort_keys=True, indent=2) + "\n", encoding="utf-8")
            result = setup_consumer_activation(root, github, probe_ruleset=True)
            self.assertEqual(result["status"], "RULESET_SKIP_DECISION_REQUIRED")
            self.assertEqual(github.prs, {})
            github.repository_rulesets = lambda: []
            github.effective_branch_rules = lambda _branch: []
            github.branch_protection = lambda _branch: {}
            with self.assertRaisesRegex(ConsumerActivationError, "no longer confirmed"):
                setup_consumer_activation(root, github, skip_ruleset=True)
            github.repository_rulesets = denied
            result = setup_consumer_activation(root, github, skip_ruleset=True)
            self.assertEqual(result["status"], "SETUP_PENDING")

    def test_v2_setup_requires_local_device_admin_before_github_writes(self):
        github = FakeGitHub()
        profile = _default_profile(REPO)
        profile["final_delivery"] = {"review_mode": "solo_owner"}
        with tempfile.TemporaryDirectory() as tmp:
            profile_path = Path(tmp) / ".agent" / "project.json"
            profile_path.parent.mkdir()
            profile_path.write_text(json.dumps(profile), encoding="utf-8")
            writes = watch_activation_writes(github)
            for name, spy in writes.items():
                setattr(github, name, spy)
            with patch("p_ases.consumer_activation.worktree_clean", return_value=True), \
                    patch("p_ases.consumer_activation.discover_repository", return_value=REPO), \
                    patch("p_ases.consumer_activation.require_local_activation_execution",
                          side_effect=LocalExecutionError("ADMIN_DEVICE_AUTH_REQUIRED")):
                with self.assertRaisesRegex(ConsumerActivationError, "ADMIN_DEVICE_AUTH_REQUIRED"):
                    setup_consumer_activation(Path(tmp), github)
        for spy in writes.values():
            spy.assert_not_called()

    def test_activation_setup_rejects_feature_worktree_before_writes_and_preserves_issue63_state(self):
        with tempfile.TemporaryDirectory() as temporary:
            root, base = local_consumer_checkout(Path(temporary))
            branch = "codex/issue-63-feature"
            run_git(root, "switch", "--quiet", "--create", branch)
            run_git(root, "commit", "--allow-empty", "--quiet", "-m", "PR #64 feature work")
            feature_head = head_sha40(root)

            exclude = root / ".git" / "info" / "exclude"
            exclude.write_text(exclude.read_text(encoding="utf-8") + "\n/.p_ases/\n", encoding="utf-8")
            execution_path = execution_binding_path(root, 63)
            execution = ExecutionBinding(
                repository=REPO, issue_number=63, adc_comment_id=6236636013,
                adc_sha256="a" * 64, base_ref="main", base_sha=base,
                branch_ref=branch, work_directory=str(root.resolve()), initial_head_sha=base,
            )
            write_binding(execution_path, execution)
            pr_binding_path = execution_path.with_name("pr-binding-000001.json")
            write_pr_binding(pr_binding_path, PRBinding(
                repository=REPO, issue_number=63, adc_comment_id=6236636013,
                adc_sha256="a" * 64, base_sha40=base, branch_ref=branch,
                pr_number=64, pr_head_sha40=feature_head,
            ))
            execution_bytes = execution_path.read_bytes()
            pr_binding_bytes = pr_binding_path.read_bytes()
            self.assertTrue(worktree_clean(root))

            github = FakeGitHub()
            github.main_sha = base
            github.other_comments[63] = [comment_row(700, "existing Issue #63 receipt", issue_number=63)]
            issue63_history = copy.deepcopy(github.other_comments[63])
            issue_before = copy.deepcopy(github.issue_row)
            writes = watch_activation_writes(github)
            for name, spy in writes.items():
                setattr(github, name, spy)

            with self.assertRaisesRegex(ConsumerActivationError, "default branch"):
                setup_consumer_activation(root, github)

            self.assertEqual(run_git(root, "symbolic-ref", "--short", "HEAD"), branch)
            self.assertEqual(head_sha40(root), feature_head)
            self.assertEqual(execution_path.read_bytes(), execution_bytes)
            self.assertEqual(pr_binding_path.read_bytes(), pr_binding_bytes)
            self.assertEqual(github.other_comments[63], issue63_history)
            self.assertEqual(github.issue_row, issue_before)
            self.assertTrue(worktree_clean(root))
            for spy in writes.values():
                spy.assert_not_called()

    def test_activation_setup_rejects_dirty_worktree_before_github_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root, base = local_consumer_checkout(Path(temporary))
            dirty_path = root / "untracked.txt"
            dirty_path.write_text("local work in progress\n", encoding="utf-8")
            github = FakeGitHub()
            github.main_sha = base
            writes = watch_activation_writes(github)
            for name, spy in writes.items():
                setattr(github, name, spy)

            with self.assertRaisesRegex(ConsumerActivationError, "clean repository worktree"):
                setup_consumer_activation(root, github)

            self.assertEqual(run_git(root, "symbolic-ref", "--short", "HEAD"), "main")
            self.assertEqual(head_sha40(root), base)
            self.assertEqual(dirty_path.read_text(encoding="utf-8"), "local work in progress\n")
            for spy in writes.values():
                spy.assert_not_called()

    def test_activation_setup_rejects_detached_and_stale_default_worktrees_without_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            parent = Path(temporary)
            root, base = local_consumer_checkout(parent)
            github = FakeGitHub()
            github.main_sha = base
            writes = watch_activation_writes(github)
            for name, spy in writes.items():
                setattr(github, name, spy)

            run_git(root, "checkout", "--quiet", "--detach", base)
            with self.assertRaises(ConsumerActivationError):
                setup_consumer_activation(root, github)
            self.assertEqual(head_sha40(root), base)
            for spy in writes.values():
                spy.assert_not_called()

            stale_parent = parent / "stale"
            stale_parent.mkdir()
            stale_root, stale_base = local_consumer_checkout(stale_parent)
            stale_github = FakeGitHub()
            stale_github.main_sha = "d" * 40
            stale_writes = watch_activation_writes(stale_github)
            for name, spy in stale_writes.items():
                setattr(stale_github, name, spy)
            self.assertEqual(remote_branch_sha(stale_root, "main"), stale_base)
            with self.assertRaisesRegex(ConsumerActivationError, "match GitHub default-branch HEAD"):
                setup_consumer_activation(stale_root, stale_github)
            self.assertEqual(run_git(stale_root, "symbolic-ref", "--short", "HEAD"), "main")
            self.assertEqual(head_sha40(stale_root), stale_base)
            for spy in stale_writes.values():
                spy.assert_not_called()

    def test_solo_owner_empty_ruleset_persists_exact_plan_and_waits_before_setup_pr(self):
        github = FakeGitHub()
        profile = _default_profile(REPO)
        profile["branch"]["required_checks"] = [{"name": "ci", "trusted_app_id": APP_ID}]
        profile["final_delivery"] = {"review_mode": "solo_owner"}
        profile["activation"] = {"issue_number": ISSUE}
        builder = unittest.mock.Mock(return_value={
            "blockers": [], "diff": {"operation": "create"}, "plan_sha256": "d" * 64,
            "policy_proof": {"status": "NOT_CONFIGURED"},
        })
        with allow_v2_admin_access(), tempfile.TemporaryDirectory() as tmp, \
                patch("p_ases.consumer_activation.worktree_clean", return_value=True), \
                patch("p_ases.consumer_activation.discover_repository", return_value=REPO), \
                patch("p_ases.consumer_activation.current_branch", return_value="main"), \
                patch("p_ases.consumer_activation.head_sha40", return_value=MAIN_SHA), \
                patch("p_ases.consumer_activation._ensure_setup_branch", return_value=(HEAD_SHA, False)), \
                patch("p_ases.consumer_activation.switch_branch"), \
                patch("p_ases.consumer_activation.build_ruleset_plan", builder), \
                patch("p_ases.consumer_activation.write_ruleset_plan") as write_plan, \
                patch("p_ases.consumer_activation.read_verified_managed_policy") as read_policy:
            profile_path = Path(tmp) / ".agent" / "project.json"
            profile_path.parent.mkdir()
            profile_path.write_text(json.dumps(profile, sort_keys=True, indent=2) + "\n", encoding="utf-8")
            result = setup_consumer_activation(Path(tmp), github, policy_github=github)
            checkpoint = read_activation_checkpoint(activation_checkpoint_path(Path(tmp), ISSUE))
        self.assertEqual(result["status"], "PENDING_APPROVAL")
        self.assertEqual(result["stage"], "AWAIT_OWNER_POLICY_DECISION")
        self.assertEqual(result["operation"], "CREATE")
        self.assertEqual(result["required_setting_inventory"]["repository_ruleset"], "NEEDS_APPLY")
        self.assertEqual(github.prs, {})
        self.assertEqual(checkpoint.plan_sha256, "d" * 64)
        self.assertEqual(checkpoint.stage, "AWAIT_OWNER_POLICY_DECISION")
        self.assertEqual(checkpoint.setup_commit_sha40, HEAD_SHA)
        self.assertEqual(builder.call_args.kwargs["profile_ref"], HEAD_SHA)
        binding = builder.call_args.kwargs["activation_binding"]
        self.assertEqual(binding["setup_commit_sha40"], HEAD_SHA)
        self.assertEqual(binding["activation_issue_number"], ISSUE)
        write_plan.assert_called_once()
        read_policy.assert_not_called()

    def test_solo_owner_policy_read_403_persists_owner_admin_continuation(self):
        github = FakeGitHub()
        profile = _default_profile(REPO)
        profile["branch"]["required_checks"] = [{"name": "ci", "trusted_app_id": APP_ID}]
        profile["final_delivery"] = {"review_mode": "solo_owner"}
        profile["activation"] = {"issue_number": ISSUE}
        plan = {"blockers": ["CURRENT_BRANCH_POLICY_READBACK_INCOMPLETE",
                              "REPOSITORY_RULESET_INVENTORY_UNAVAILABLE"],
                "diff": {"operation": "blocked"}, "plan_sha256": "d" * 64,
                "policy_proof": {"status": "UNAVAILABLE"}}
        with allow_v2_admin_access(), tempfile.TemporaryDirectory() as tmp, \
                patch("p_ases.consumer_activation.worktree_clean", return_value=True), \
                patch("p_ases.consumer_activation.discover_repository", return_value=REPO), \
                patch("p_ases.consumer_activation.current_branch", return_value="main"), \
                patch("p_ases.consumer_activation.head_sha40", return_value=MAIN_SHA), \
                patch("p_ases.consumer_activation._ensure_setup_branch", return_value=(HEAD_SHA, False)), \
                patch("p_ases.consumer_activation.switch_branch"), \
                patch("p_ases.consumer_activation.build_ruleset_plan", return_value=plan), \
                patch("p_ases.consumer_activation.write_ruleset_plan") as write_plan:
            profile_path = Path(tmp) / ".agent" / "project.json"
            profile_path.parent.mkdir()
            profile_path.write_text(json.dumps(profile, sort_keys=True, indent=2) + "\n", encoding="utf-8")
            result = setup_consumer_activation(Path(tmp), github, policy_github=github)
            checkpoint = read_activation_checkpoint(activation_checkpoint_path(Path(tmp), ISSUE))
        self.assertEqual(result["status"], "RULESET_SKIP_DECISION_REQUIRED")
        self.assertEqual(result["stage"], "POLICY_PLAN")
        self.assertEqual(checkpoint.status, "ADMIN_AUTH_REQUIRED")
        self.assertIn("--skip-ruleset", result["next_permitted_step"])
        self.assertEqual(github.prs, {})
        write_plan.assert_not_called()

    def test_solo_owner_noop_policy_is_double_read_before_setup_pr_creation(self):
        github = FakeGitHub()
        profile = _default_profile(REPO)
        profile["branch"]["required_checks"] = [{"name": "ci", "trusted_app_id": APP_ID}]
        profile["final_delivery"] = {"review_mode": "solo_owner"}
        profile["activation"] = {"issue_number": ISSUE}
        policy = {"ruleset_id": 123, "effective_policy_sha256": "c" * 64,
                  "applied_record_id": 456}
        with allow_v2_admin_access(), tempfile.TemporaryDirectory() as tmp, \
                patch("p_ases.consumer_activation.worktree_clean", return_value=True), \
                patch("p_ases.consumer_activation.discover_repository", return_value=REPO), \
                patch("p_ases.consumer_activation.current_branch", return_value="main"), \
                patch("p_ases.consumer_activation.head_sha40", return_value=MAIN_SHA), \
                patch("p_ases.consumer_activation._ensure_setup_branch", return_value=(HEAD_SHA, False)), \
                patch("p_ases.consumer_activation.switch_branch"), \
                patch("p_ases.consumer_activation.build_ruleset_plan", return_value={
                    "blockers": [], "diff": {"operation": "noop"}, "plan_sha256": "e" * 64,
                    "policy_proof": {"status": "VERIFIED"},
                }), \
                patch("p_ases.consumer_activation.write_ruleset_plan"), \
                patch("p_ases.consumer_activation.read_verified_managed_policy",
                      return_value=policy) as read_policy:
            profile_path = Path(tmp) / ".agent" / "project.json"
            profile_path.parent.mkdir()
            profile_path.write_text(json.dumps(profile, sort_keys=True, indent=2) + "\n", encoding="utf-8")
            result = setup_consumer_activation(Path(tmp), github, policy_github=github)
            checkpoint = read_activation_checkpoint(activation_checkpoint_path(Path(tmp), ISSUE))
        self.assertEqual(result["status"], "SETUP_PENDING")
        self.assertEqual(result["stage"], "SETUP_PR_REVIEW_AND_MERGE")
        self.assertEqual(len(github.prs), 1)
        self.assertEqual(github.pr["head"]["sha"], HEAD_SHA)
        self.assertEqual(read_policy.call_count, 2)
        payload = github.pr["body"]
        self.assertIn('"ruleset_id":123', payload)
        self.assertIn('"ruleset_applied_record_id":456', payload)
        self.assertEqual(checkpoint.status, "SETUP_PENDING")
        self.assertEqual(checkpoint.policy_status, "VERIFIED")

    def test_changed_policy_creates_a_new_policy_bound_setup_generation(self):
        github = FakeGitHub()
        profile = _default_profile(REPO)
        profile["branch"]["required_checks"] = [{"name": "ci", "trusted_app_id": APP_ID}]
        profile["final_delivery"] = {"review_mode": "solo_owner"}
        profile["activation"] = {"issue_number": ISSUE}
        old_policy = {"ruleset_id": 123, "effective_policy_sha256": "c" * 64,
                      "applied_record_id": 456}
        new_policy = {"ruleset_id": 123, "effective_policy_sha256": "d" * 64,
                      "applied_record_id": 457}

        def plan_builder(_root, _github, *, activation_binding, **_kwargs):
            return {"blockers": [], "diff": {"operation": "noop"},
                    "plan_sha256": "f" * 64 if "-g" in activation_binding["setup_branch"] else "e" * 64,
                    "policy_proof": {"status": "VERIFIED"}}

        with allow_v2_admin_access(), tempfile.TemporaryDirectory() as tmp, \
                patch("p_ases.consumer_activation.worktree_clean", return_value=True), \
                patch("p_ases.consumer_activation.discover_repository", return_value=REPO), \
                patch("p_ases.consumer_activation.current_branch", return_value="main"), \
                patch("p_ases.consumer_activation.head_sha40", return_value=MAIN_SHA), \
                patch("p_ases.consumer_activation._ensure_setup_branch", return_value=(HEAD_SHA, False)), \
                patch("p_ases.consumer_activation.switch_branch"), \
                patch("p_ases.consumer_activation.build_ruleset_plan", side_effect=plan_builder) as builder, \
                patch("p_ases.consumer_activation.write_ruleset_plan"), \
                patch("p_ases.consumer_activation.read_verified_managed_policy",
                      side_effect=[old_policy, old_policy, new_policy, new_policy, new_policy, new_policy]):
            profile_path = Path(tmp) / ".agent" / "project.json"
            profile_path.parent.mkdir()
            profile_path.write_text(json.dumps(profile, sort_keys=True, indent=2) + "\n", encoding="utf-8")
            first = setup_consumer_activation(Path(tmp), github, policy_github=github)
            old_pr = copy.deepcopy(github.prs[first["pr"]])
            second = setup_consumer_activation(Path(tmp), github, policy_github=github)
            checkpoint = read_activation_checkpoint(activation_checkpoint_path(Path(tmp), ISSUE))

        self.assertEqual(first["status"], "SETUP_PENDING")
        self.assertEqual(second["status"], "SETUP_PENDING")
        self.assertNotEqual(first["setup_branch"], second["setup_branch"])
        self.assertEqual(github.prs[first["pr"]], old_pr)
        self.assertEqual(github.prs[second["pr"]]["head"]["ref"], second["setup_branch"])
        payload = github.prs[second["pr"]]["body"]
        self.assertIn('"branch_policy_sha256":"dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"',
                      payload)
        self.assertIn('"ruleset_applied_record_id":457', payload)
        self.assertEqual(checkpoint.setup_pr_number, second["pr"])
        self.assertEqual(checkpoint.effective_policy_sha256, new_policy["effective_policy_sha256"])
        self.assertEqual(builder.call_count, 3)
        self.assertEqual(builder.call_args_list[0].kwargs["activation_binding"]["setup_branch"],
                         builder.call_args_list[1].kwargs["activation_binding"]["setup_branch"])
        self.assertNotEqual(builder.call_args_list[1].kwargs["activation_binding"]["setup_branch"],
                            builder.call_args_list[2].kwargs["activation_binding"]["setup_branch"])

    def test_external_reviewer_inventory_is_explicit_and_missing_checks_do_not_create_pr(self):
        github = FakeGitHub()
        profile = _default_profile(REPO)
        profile["activation"] = {"issue_number": ISSUE}
        with tempfile.TemporaryDirectory() as tmp, \
                patch("p_ases.consumer_activation.worktree_clean", return_value=True), \
                patch("p_ases.consumer_activation.discover_repository", return_value=REPO), \
                patch("p_ases.consumer_activation.current_branch", return_value="main"), \
                patch("p_ases.consumer_activation.head_sha40", return_value=MAIN_SHA):
            profile_path = Path(tmp) / ".agent" / "project.json"
            profile_path.parent.mkdir()
            profile_path.write_text(json.dumps(profile, sort_keys=True, indent=2) + "\n", encoding="utf-8")
            missing = setup_consumer_activation(Path(tmp), github)
        self.assertEqual(missing["status"], "INPUT_REQUIRED")
        self.assertEqual(missing["required_setting_inventory"]["required_checks"], "BLOCKED")
        self.assertEqual(missing["required_setting_inventory"]["repository_ruleset"], "UNSUPPORTED")
        self.assertEqual(github.prs, {})

        profile["branch"]["required_checks"] = [{"name": "ci", "trusted_app_id": APP_ID}]
        with tempfile.TemporaryDirectory() as tmp, \
                patch("p_ases.consumer_activation.worktree_clean", return_value=True), \
                patch("p_ases.consumer_activation.discover_repository", return_value=REPO), \
                patch("p_ases.consumer_activation.current_branch", return_value="main"), \
                patch("p_ases.consumer_activation.head_sha40", return_value=MAIN_SHA), \
                patch("p_ases.consumer_activation._ensure_setup_branch", return_value=(HEAD_SHA, False)), \
                patch("p_ases.consumer_activation.switch_branch"):
            profile_path = Path(tmp) / ".agent" / "project.json"
            profile_path.parent.mkdir()
            profile_path.write_text(json.dumps(profile, sort_keys=True, indent=2) + "\n", encoding="utf-8")
            configured = setup_consumer_activation(Path(tmp), github)
        self.assertEqual(configured["status"], "SETUP_PENDING")
        inventory = configured["required_setting_inventory"]
        self.assertEqual(inventory["review_mode"], "VERIFIED")
        self.assertEqual(inventory["required_checks"], "VERIFIED")
        self.assertEqual(inventory["repository_ruleset"], "UNSUPPORTED")
        self.assertEqual(inventory["effective_default_branch_policy"], "UNSUPPORTED")

    def test_empty_consumer_creates_issue_proposed_adc_profile_pr_then_admin_merge_activates(self):
        github = FakeGitHub()
        self.assertEqual(parse_adc(_default_activation_adc(REPO, ISSUE), REPO, ISSUE).requirement_ids,
                         ("REQ-01", "REQ-02", "REQ-03"))
        setup_fake(github)
        self.assertFalse(any(row["body"].startswith(APPROVAL_MARKER) for row in github.comments))
        self.assertFalse(any(row["body"].startswith(RECORD_MARKER) for row in github.comments))
        record, record_id = verify_and_record_activation(github, PR)
        self.assertEqual(record.activation_issue_number, ISSUE)
        self.assertEqual(record.setup_pr_number, PR)
        self.assertEqual(record.activated_at, MERGED_AT)
        self.assertEqual(read_consumer_activation_record(github, REPO, ISSUE), (record, record_id))
        github.main_sha = "d" * 40
        self.assertEqual(read_consumer_activation_record(github, REPO, ISSUE), (record, record_id))

    def test_setup_commits_only_written_profile_and_resumes_after_transient_pr_api_failure(self):
        with tempfile.TemporaryDirectory() as temporary:
            root, base = local_consumer_checkout(Path(temporary))
            github = FakeGitHub()
            github.main_sha = base
            github.setup_root = root
            github.fail_create_pr_once = True
            self.assertEqual(run_git(root, "symbolic-ref", "--short", "HEAD"), "main")
            self.assertTrue(worktree_clean(root))
            self.assertEqual(remote_branch_sha(root, "main"), base)
            self.assertEqual(github.main_sha, base)
            with self.assertRaisesRegex(ConsumerActivationError, "PR creation failed"):
                setup_consumer_activation(root, github)
            self.assertEqual(run_git(root, "symbolic-ref", "--short", "HEAD"), "main")
            self.assertTrue(worktree_clean(root))
            branch_ref = "pases/consumer-activation-71-"
            remote_rows = run_git(root, "ls-remote", "--heads", "origin").splitlines()
            pushed = [row.split() for row in remote_rows if row.split()[1].startswith(f"refs/heads/{branch_ref}")]
            self.assertEqual(len(pushed), 1)
            commit_sha = pushed[0][0]
            self.assertEqual(changed_paths_between(root, base, commit_sha), (".agent/project.json",))
            self.assertEqual(activation_profile_bytes_at_commit(root, commit_sha),
                             (json.dumps({**_default_profile(REPO),
                                          "branch": {**_default_profile(REPO)["branch"],
                                                     "required_checks": [{"name": "ci", "trusted_app_id": APP_ID}]},
                                          "activation": {"issue_number": ISSUE}},
                                         sort_keys=True, indent=2) + "\n").encode())

            result = setup_consumer_activation(root, github)
            self.assertEqual(result["status"], "SETUP_PENDING")
            self.assertTrue(result["reused"])
            self.assertEqual(result["pr"], PR)
            self.assertEqual(github.pr["head"]["sha"], commit_sha)
            self.assertEqual(remote_branch_sha(root, result["setup_branch"]), commit_sha)
            self.assertEqual(remote_branch_sha(root, "main"), base)
            self.assertEqual(run_git(root, "symbolic-ref", "--short", "HEAD"), "main")
            self.assertTrue(worktree_clean(root))

    def test_setup_resumes_remote_only_branch_from_independent_main_only_checkout(self):
        with tempfile.TemporaryDirectory() as temporary:
            parent = Path(temporary)
            root_a, base = local_consumer_checkout(parent)
            bare = parent / "github.com" / "owner" / "consumer.git"
            root_b = clone_main_only(parent, bare)
            self.assertEqual(run_git(root_b, "for-each-ref", "--format=%(refname:short)",
                                     "refs/remotes/origin"), "origin/main")

            github = FakeGitHub()
            github.main_sha = base
            github.setup_root = root_a
            github.fail_create_pr_once = True
            with self.assertRaisesRegex(ConsumerActivationError, "PR creation failed"):
                setup_consumer_activation(root_a, github)
            self.assertTrue(worktree_clean(root_a))

            branch_rows = run_git(root_b, "ls-remote", "--heads", "origin").splitlines()
            setup_rows = [row.split() for row in branch_rows
                          if row.split()[1].startswith("refs/heads/pases/consumer-activation-71-")]
            self.assertEqual(len(setup_rows), 1)
            branch_ref = setup_rows[0][1].removeprefix("refs/heads/")
            self.assertEqual(run_git(root_b, "for-each-ref", "--format=%(refname:short)",
                                     "refs/heads"), "main")
            self.assertEqual(run_git(root_b, "for-each-ref", "--format=%(refname:short)",
                                     "refs/remotes/origin"), "origin/main")
            observed_sha = remote_branch_sha(root_b, branch_ref)
            github.setup_root = root_b
            result = setup_consumer_activation(root_b, github)
            self.assertEqual(result["status"], "SETUP_PENDING")
            self.assertTrue(result["reused"])
            self.assertEqual(github.pr["head"]["sha"], observed_sha)
            self.assertEqual(head_sha40(root_b), base)
            self.assertEqual(run_git(root_b, "symbolic-ref", "--short", "HEAD"), "main")
            self.assertTrue(worktree_clean(root_b))

    def test_remote_branch_fetch_rejects_sha_change_since_ls_remote_observation(self):
        with tempfile.TemporaryDirectory() as temporary:
            parent = Path(temporary)
            root_a, _base = local_consumer_checkout(parent)
            bare = parent / "github.com" / "owner" / "consumer.git"
            root_b = clone_main_only(parent, bare)
            branch_ref = "pases/fetch-race"
            run_git(root_a, "switch", "--quiet", "--create", branch_ref)
            project = root_a / ".agent" / "project.json"
            project.write_text(project.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            run_git(root_a, "add", "--", ".agent/project.json")
            run_git(root_a, "commit", "--quiet", "-m", "initial setup subject")
            observed_sha = head_sha40(root_a)
            run_git(root_a, "push", "--quiet", "origin", f"HEAD:refs/heads/{branch_ref}")
            self.assertEqual(fetch_remote_branch_exact(root_b, branch_ref, observed_sha), observed_sha)

            run_git(root_a, "commit", "--allow-empty", "--quiet", "-m", "remote branch advanced")
            run_git(root_a, "push", "--quiet", "origin", f"HEAD:refs/heads/{branch_ref}")
            with self.assertRaisesRegex(GitError, "differs from its observed SHA"):
                fetch_remote_branch_exact(root_b, branch_ref, observed_sha)
            self.assertEqual(run_git(root_b, "for-each-ref", "--format=%(refname:short)",
                                     "refs/heads"), "main")

    def test_git_setup_commit_rejects_any_other_staged_modified_or_untracked_path(self):
        with tempfile.TemporaryDirectory() as temporary:
            root, base = local_consumer_checkout(Path(temporary))
            run_git(root, "switch", "--quiet", "--create", "pases/activation-test", base)
            project = root / ".agent" / "project.json"
            project.write_text(json.dumps({**_default_profile(REPO),
                                          "activation": {"issue_number": ISSUE}}, sort_keys=True, indent=2)
                              + "\n", encoding="utf-8")
            (root / "unrelated.txt").write_text("unrelated\n", encoding="utf-8")
            with self.assertRaisesRegex(GitError, "only its intended project.json"):
                commit_and_push_one_path(root, "pases/activation-test", ".agent/project.json", "setup")
            self.assertEqual(run_git(root, "diff", "--cached", "--name-only"), "")
            self.assertEqual(run_git(root, "symbolic-ref", "--short", "HEAD"), "pases/activation-test")

    def test_setup_creates_issue_when_missing_and_duplicate_markers_block(self):
        github = FakeGitHub()
        github.issue_row = None
        setup_fake(github, merge=False)
        self.assertIn(ISSUE_MARKER, github.issue_row["body"])
        self.assertFalse(any(row["body"].startswith(APPROVAL_MARKER) for row in github.comments))
        self.assertFalse(any(row["body"].startswith(RECORD_MARKER) for row in github.comments))

        duplicate = FakeGitHub()
        duplicate.duplicate_issue = True
        with tempfile.TemporaryDirectory() as tmp, \
                patch("p_ases.consumer_activation.worktree_clean", return_value=True), \
                patch("p_ases.consumer_activation.discover_repository", return_value=REPO), \
                patch("p_ases.consumer_activation.current_branch", return_value="main"), \
                patch("p_ases.consumer_activation.head_sha40", return_value=MAIN_SHA):
            with self.assertRaisesRegex(ConsumerActivationError, "multiple marked"):
                setup_consumer_activation(Path(tmp), duplicate)
        self.assertEqual(duplicate.comments, [])

    def test_merge_is_required_and_authenticated_verifier_must_match_merger(self):
        github = FakeGitHub()
        setup_fake(github, merge=False)
        with self.assertRaisesRegex(ConsumerActivationError, "merged setup PR"):
            verify_and_record_activation(github, PR)
        self.assertFalse(any(row["body"].startswith(APPROVAL_MARKER) for row in github.comments))

        github = FakeGitHub()
        setup_fake(github)
        github.authenticated_user = lambda: {"id": 43, "login": "different-admin", "type": "User"}
        with self.assertRaisesRegex(ConsumerActivationError, "authenticated human"):
            verify_and_record_activation(github, PR)
        self.assertFalse(any(row["body"].startswith(APPROVAL_MARKER) for row in github.comments))
        github.authenticated_user = lambda: copy.deepcopy(USER)
        record, record_id = verify_and_record_activation(github, PR)
        self.assertEqual(read_consumer_activation_record(github, REPO, ISSUE), (record, record_id))

    def test_non_admin_bad_check_and_wrong_app_fail_before_activation_comments(self):
        github = FakeGitHub()
        setup_fake(github)
        github.permission = "write"
        with self.assertRaisesRegex(ConsumerActivationError, "current repository admin"):
            verify_and_record_activation(github, PR)
        self.assertFalse(any(row["body"].startswith(APPROVAL_MARKER) for row in github.comments))

        github = FakeGitHub()
        setup_fake(github)
        github.checks[0]["conclusion"] = "failure"
        with self.assertRaisesRegex(ConsumerActivationError, "did not pass"):
            verify_and_record_activation(github, PR)

        github = FakeGitHub()
        setup_fake(github)
        failed_rerun = copy.deepcopy(github.checks[0])
        failed_rerun.update({"id": 2, "created_at": "2026-10-14T11:59:03Z",
                             "started_at": "2026-10-14T11:59:04Z",
                             "completed_at": "2026-10-14T11:59:05Z", "conclusion": "failure"})
        github.checks.append(failed_rerun)
        with self.assertRaisesRegex(ConsumerActivationError, "did not pass"):
            verify_and_record_activation(github, PR)

        github = FakeGitHub()
        setup_fake(github)
        github.checks[0]["app"]["id"] += 1
        with self.assertRaisesRegex(ConsumerActivationError, "did not pass"):
            verify_and_record_activation(github, PR)

    def test_check_run_creation_time_uses_the_exact_linked_actions_job(self):
        github = FakeGitHub()
        setup_fake(github)
        check = github.checks[0]
        check.pop("created_at")
        job_created_at = "2026-10-14T11:58:59Z"
        github.workflow_jobs[check["id"]] = {
            "id": check["id"], "run_id": 3001, "run_attempt": 1,
            "name": check["name"], "head_sha": check["head_sha"],
            "check_run_url": f"https://api.github.com/repos/{REPO}/check-runs/{check['id']}",
            "created_at": job_created_at, "started_at": check["started_at"],
            "completed_at": check["completed_at"], "status": check["status"],
            "conclusion": check["conclusion"],
        }

        record, record_id = verify_and_record_activation(github, PR)

        self.assertEqual(record.required_check_runs[0].created_at, job_created_at)
        self.assertGreaterEqual(github.workflow_job_reads, 2)
        self.assertEqual(read_consumer_activation_record(github, REPO, ISSUE), (record, record_id))

    def test_check_evidence_is_equal_with_combined_reads_and_reads_each_job_once(self):
        from test_github_pr import GitHubServer
        from p_ases.consumer_activation import _required_check_evidence
        from p_ases.github import GitHub
        from p_ases.verification_reads import command_reads, verification_read_pass

        server = GitHubServer()
        head, checks = server.pulls[9]["head_sha"], (("check 509", 15368), ("check 529", 15368))
        merged_at = server.TIME.format(30)

        def evidence(github):
            with verification_read_pass(github):
                found = _required_check_evidence(github, head, checks, None, merged_at)
                self.assertEqual(found, _required_check_evidence(github, head, checks, found, merged_at))
                return found

        with patch("p_ases.github.subprocess.run", side_effect=server.run):
            plain = evidence(GitHub("owner/repo"))
            server.calls.clear()
            with command_reads("tests"):
                github = GitHub("owner/repo")
                for _index in range(3):
                    self.assertEqual(plain, evidence(github))
                    github.create_issue_comment(7, "a write between the checks")
                self.assertEqual(2, sum("/actions/jobs/" in name for _kind, name in server.calls))
                self.assertFalse([name for _kind, name in server.calls if "/check-runs" in name])
                server.pulls[9]["runs"][0]["completed_at"] = server.TIME.format(5)
                with self.assertRaisesRegex(ConsumerActivationError, "could not be verified"):
                    evidence(github)

    def test_post_merge_success_cannot_rescue_failed_or_pending_check_at_merge(self):
        for merge_run in (
            {"status": "completed", "conclusion": "failure",
             "completed_at": "2026-10-14T11:59:05Z"},
            {"status": "in_progress", "conclusion": None, "completed_at": None},
        ):
            with self.subTest(status=merge_run["status"]):
                github = FakeGitHub()
                setup_fake(github)
                at_merge = copy.deepcopy(github.checks[0])
                at_merge.update({"id": 2, "created_at": "2026-10-14T11:59:03Z",
                                 "started_at": "2026-10-14T11:59:04Z", **merge_run})
                after_merge = copy.deepcopy(github.checks[0])
                after_merge.update({"id": 3, "created_at": "2026-10-14T12:05:00Z",
                                    "started_at": "2026-10-14T12:05:01Z",
                                    "completed_at": "2026-10-14T12:05:02Z"})
                github.checks.extend((at_merge, after_merge))
                github.issue_created_at_by_number[72] = "2026-10-14T12:02:00Z"
                self.assertGreater(github.issue_created_at_by_number[72], MERGED_AT)
                with self.assertRaisesRegex(ConsumerActivationError, "latest Check Run at merge did not pass"):
                    verify_and_record_activation(github, PR)
                self.assertFalse(any(row["body"].startswith(APPROVAL_MARKER) for row in github.comments))
                self.assertIsNone(choose_gate_for_new_issue(
                    github, REPO, 72, "2026-10-14T12:06:00Z", activation_issue_number=ISSUE,
                ))

    def test_check_run_timestamp_ties_use_run_id_for_deterministic_selection(self):
        github = FakeGitHub()
        setup_fake(github)
        tied = copy.deepcopy(github.checks[0])
        tied.update({"id": 2, "completed_at": "2026-10-14T11:59:03Z"})
        github.checks = [tied, github.checks[0]]
        record, _record_id = verify_and_record_activation(github, PR)
        self.assertEqual([item.check_run_id for item in record.required_check_runs], [2])
        self.assertLessEqual(record.required_check_runs[0].completed_at, MERGED_AT)

    def test_partial_approval_retry_is_idempotent(self):
        github = FakeGitHub()
        setup_fake(github)
        github.fail_record_once = True
        with self.assertRaisesRegex(ConsumerActivationError, "publication failed"):
            verify_and_record_activation(github, PR)
        self.assertEqual(sum(row["body"].startswith(APPROVAL_MARKER) for row in github.comments), 1)
        record, _ = verify_and_record_activation(github, PR)
        self.assertEqual(sum(row["body"].startswith(RECORD_MARKER) for row in github.comments), 1)

    def test_issued_activation_pins_check_run_identity_across_later_reruns(self):
        github = FakeGitHub()
        setup_fake(github)
        record, record_id = verify_and_record_activation(github, PR)
        self.assertEqual([item.check_run_id for item in record.required_check_runs], [1])
        self.assertLess(record.required_check_runs[0].completed_at, record.merged_at)
        reads_before = github.check_runs_reads
        rerun = copy.deepcopy(github.checks[0])
        rerun.update({"id": 2, "created_at": "2026-10-14T12:04:00Z",
                      "started_at": "2026-10-14T12:04:01Z",
                      "completed_at": "2026-10-14T12:04:02Z"})
        github.checks.append(rerun)
        self.assertEqual(read_consumer_activation_record(github, REPO, ISSUE), (record, record_id))
        self.assertEqual(github.check_runs_reads, reads_before)
        self.assertEqual(verify_and_record_activation(github, PR), (record, record_id))
        self.assertEqual(github.check_runs_reads, reads_before)

    def test_stale_adc_deletion_and_mid_read_mutation_fail_closed(self):
        github = FakeGitHub()
        setup_fake(github)
        proposed = github.proposed_adc.contract.content.replace(
            b"Every Gate Selection stays bound to the exact Activation record that authorized it.",
            b"Every Gate Selection stays bound to the exact approved Activation record.",
        )
        publish_adc(github, ISSUE, proposed, state="draft", supersede=True)
        with self.assertRaisesRegex(ConsumerActivationError, "stale or superseded"):
            verify_and_record_activation(github, PR)

        github = FakeGitHub()
        setup_fake(github)
        proposal_id = github.proposed_adc.pointer.comment_id
        github.comments = [row for row in github.comments if row["id"] != proposal_id]
        with self.assertRaisesRegex(ConsumerActivationError, "Activation ADC is missing"):
            verify_and_record_activation(github, PR)

        github = FakeGitHub()
        setup_fake(github)
        _record, _record_id = verify_and_record_activation(github, PR)
        github.issue_comment_list_calls = 0
        github.mutate_marker = RECORD_MARKER
        github.mutate_on_list_call = 2
        with self.assertRaisesRegex(ConsumerActivationError, "changed during direct/list/direct"):
            read_consumer_activation_record(github, REPO, ISSUE)

    def test_edited_duplicate_and_wrong_author_history_fail_closed(self):
        github = FakeGitHub()
        setup_fake(github)
        record, comment_id = verify_and_record_activation(github, PR)
        record_row = next(row for row in github.comments if row["id"] == comment_id)
        record_row["updated_at"] = "2026-10-14T12:03:00Z"
        with self.assertRaisesRegex(ConsumerActivationError, "edited"):
            read_consumer_activation_record(github, REPO, ISSUE)

        github = FakeGitHub()
        setup_fake(github)
        _record, _record_id = verify_and_record_activation(github, PR)
        duplicate = copy.deepcopy(next(row for row in github.comments if row["body"].startswith(RECORD_MARKER)))
        duplicate["id"] += 100
        github.comments.append(duplicate)
        with self.assertRaisesRegex(ConsumerActivationError, "history"):
            read_consumer_activation_record(github, REPO, ISSUE)

        github = FakeGitHub()
        setup_fake(github)
        _record, _record_id = verify_and_record_activation(github, PR)
        approval = next(row for row in github.comments if row["body"].startswith(APPROVAL_MARKER))
        approval["user"] = {"id": 777, "login": "other-user", "type": "User"}
        with self.assertRaisesRegex(ConsumerActivationError, "author"):
            read_consumer_activation_record(github, REPO, ISSUE)

    def test_consumer_issue_27_uses_consumer_activation_not_fixed_bootstrap(self):
        github = FakeGitHub()
        setup_fake(github)
        record, _ = verify_and_record_activation(github, PR)
        selected = choose_gate_for_new_issue(
            github, REPO, 27, "2026-10-14T12:03:00Z", activation_issue_number=ISSUE,
        )
        self.assertIsNotNone(selected)
        self.assertEqual(selected.policy_version, PASES_POLICY)
        self.assertEqual(selected.activation_issue_number, ISSUE)
        self.assertEqual(selected.activation_comment_id, read_consumer_activation_record(github, REPO, ISSUE)[1])
        github.ordinary_created_at = "2026-10-14T12:00:30Z"
        between_merge_and_record = choose_gate_for_new_issue(
            github, REPO, 27, "2026-10-14T12:03:00Z", activation_issue_number=ISSUE,
        )
        self.assertIsNotNone(between_merge_and_record)
        self.assertEqual(between_merge_and_record.activation_comment_id,
                         read_consumer_activation_record(github, REPO, ISSUE)[1])
        github.ordinary_created_at = record.activated_at
        self.assertIsNone(choose_gate_for_new_issue(
            github, REPO, 27, "2026-10-14T12:03:00Z", activation_issue_number=ISSUE,
        ))

    def test_successor_activation_appends_chain_and_old_selection_keeps_old_record(self):
        github = FakeGitHub()
        setup_fake(github)
        first, first_id = verify_and_record_activation(github, PR)
        selected_before = choose_gate_for_new_issue(
            github, REPO, 28, "2026-10-14T12:03:00Z", activation_issue_number=ISSUE,
        )
        self.assertIsNotNone(selected_before)
        self.assertEqual(selected_before.activation_comment_id, first_id)
        pinned_id, pinned_body = pin_gate_selection(github, selected_before)
        self.assertEqual(read_gate_selection(github, 28), (pinned_id, selected_before, pinned_body))
        github.issue_created_at_by_number[29] = "2026-10-14T12:30:00Z"

        revised = github.proposed_adc.contract.content.replace(
            b"Every Gate Selection stays bound to the exact Activation record that authorized it.",
            b"Every Gate Selection stays bound to the exact successor Activation record that authorized it.",
        )
        publish_adc(github, ISSUE, revised, state="draft", supersede=True, explicitly_approved=False)
        github.comment_time = "2026-10-14T13:01:00Z"
        github.head_sha = "d" * 40
        github.checks.append({"id": 2, "name": "ci", "head_sha": github.head_sha,
                             "created_at": "2026-10-14T12:59:00Z",
                             "started_at": "2026-10-14T12:59:01Z",
                             "completed_at": "2026-10-14T12:59:02Z",
                             "status": "completed", "conclusion": "success", "app": {"id": APP_ID}})
        v2_profile = _default_profile(REPO)
        v2_profile["branch"]["required_checks"] = [{"name": "ci", "trusted_app_id": APP_ID}]
        v2_profile["final_delivery"] = {"review_mode": "solo_owner"}
        v2_profile["activation"] = {"issue_number": ISSUE}
        plan_sha = "d" * 64
        policy_digest = "c" * 64
        approval_id = max(row["id"] for row in github.comments) + 1
        applied_id = approval_id + 1
        approval_body = (f"PASES-RULESET-APPROVE: {plan_sha}\n"
                         f"PASES-REPOSITORY: {REPO}")
        applied_payload = {
            "actor_id": USER["id"], "actor_login": USER["login"], "approval_comment_id": approval_id,
            "effective_policy_sha256": policy_digest, "plan_sha256": plan_sha,
            "predecessor_comment_id": None, "repository": REPO, "repository_id": 9001,
            "ruleset_body_sha256": "e" * 64, "ruleset_id": 123,
            "schema": "PASES_RULESET_APPLIED_V1",
        }
        github.comments.extend([
            comment_row(approval_id, approval_body, timestamp="2026-10-14T12:58:00Z"),
            comment_row(applied_id, APPLIED_MARKER + ruleset_canonical(applied_payload).decode("utf-8")
                        + "\n-->", timestamp="2026-10-14T12:58:01Z"),
        ])
        policy_evidence = {"ruleset_id": 123, "effective_policy_sha256": policy_digest,
                           "applied_record_id": applied_id}
        setup_bytes: dict[str, bytes] = {}
        class AdminPolicyReader:
            repo = REPO

            def collaborator_permission(self, login):
                return github.collaborator_permission(login)

        admin = AdminPolicyReader()
        with tempfile.TemporaryDirectory() as tmp, \
                allow_v2_admin_access(), \
                patch("p_ases.consumer_activation.worktree_clean", return_value=True), \
                patch("p_ases.consumer_activation.discover_repository", return_value=REPO), \
                patch("p_ases.consumer_activation.current_branch", return_value="main"), \
                patch("p_ases.consumer_activation.head_sha40", return_value=MAIN_SHA), \
                patch("p_ases.consumer_activation.remote_branch_exists", return_value=False), \
                patch("p_ases.consumer_activation.branch_exists", return_value=False), \
                patch("p_ases.consumer_activation._ensure_setup_branch",
                      side_effect=lambda _root, _ref, _head, content:
                      (setup_bytes.setdefault("profile", content) and (github.head_sha, False))), \
                patch("p_ases.consumer_activation.switch_branch"), \
                patch("p_ases.consumer_activation.build_ruleset_plan", return_value={
                    "blockers": [], "diff": {"operation": "noop"}, "plan_sha256": "d" * 64,
                    "policy_proof": {"status": "VERIFIED"},
                }), \
                patch("p_ases.consumer_activation.write_ruleset_plan"), \
                patch("p_ases.consumer_activation.read_verified_managed_policy",
                      return_value=policy_evidence):
            profile_path = Path(tmp) / ".agent" / "project.json"
            profile_path.parent.mkdir()
            profile_path.write_text(json.dumps(v2_profile, sort_keys=True, indent=2) + "\n", encoding="utf-8")
            result = setup_consumer_activation(Path(tmp), github, policy_github=admin)
        second_pr = result["pr"]
        self.assertNotEqual(second_pr, PR)
        second_merge = "e" * 40
        second = github.prs[second_pr]
        second.update({"state": "closed", "merged": True, "merged_at": "2026-10-14T13:00:00Z",
                       "merged_by": copy.deepcopy(USER), "merge_commit_sha": second_merge})
        github.profile_by_commit[second_merge] = setup_bytes["profile"]
        github.main_sha = "f" * 40
        writes = watch_activation_writes(github)
        for name, spy in writes.items():
            setattr(github, name, spy)
        with allow_v2_admin_access(), self.assertRaisesRegex(
                ConsumerActivationError, "ADMIN_DEVICE_AUTH_REQUIRED"):
            verify_and_record_activation(github, second_pr)
        for spy in writes.values():
            spy.assert_not_called()
        with allow_v2_admin_access(), patch(
                "p_ases.consumer_activation.read_verified_managed_policy",
                return_value=policy_evidence) as policy_reads:
            successor, successor_id = verify_and_record_activation(
                github, second_pr, policy_github=admin,
            )
        self.assertEqual(policy_reads.call_count, 2)
        self.assertTrue(all(call.args[0] is admin for call in policy_reads.call_args_list))
        writes["create_issue_comment"].assert_called()
        self.assertEqual(successor.predecessor_record_id, first_id)
        self.assertGreater(successor_id, first_id)
        with patch("p_ases.consumer_activation.verify_adc_generation",
                   side_effect=AssertionError("Activation history traversed ADC generations")):
            history = read_consumer_activation_record(github, REPO, ISSUE)
            self.assertEqual(history, (successor, successor_id))
            self.assertEqual(read_consumer_activation_history(github, REPO, ISSUE),
                             [(first, first_id), (successor, successor_id)])
        github.issue_created_at_by_number[28] = "2026-10-14T12:02:00Z"
        reselected = choose_gate_for_new_issue(
            github, REPO, 28, "2026-10-14T13:03:00Z", activation_issue_number=ISSUE,
        )
        self.assertEqual(reselected, selected_before)
        self.assertEqual(choose_gate_for_new_issue(
            github, REPO, 28, "2026-10-14T13:03:00Z", activation_issue_number=None,
        ), selected_before)
        self.assertEqual(pin_gate_selection(github, reselected), (pinned_id, pinned_body))
        self.assertEqual(read_gate_selection(github, 28), (pinned_id, selected_before, pinned_body))
        between_successors = choose_gate_for_new_issue(
            github, REPO, 29, "2026-10-14T13:03:00Z", activation_issue_number=ISSUE,
        )
        self.assertEqual(between_successors.activation_comment_id, first_id)
        github.issue_created_at_by_number[30] = "2026-10-14T13:02:00Z"
        later_selection = choose_gate_for_new_issue(
            github, REPO, 30, "2026-10-14T13:03:00Z", activation_issue_number=ISSUE,
        )
        self.assertEqual(later_selection.activation_comment_id, successor_id)
        _gate_comment_id, _gate_body = pin_gate_selection(github, later_selection)
        with patch("p_ases.ruleset_management.require_local_activation_execution",
                   side_effect=AssertionError("historical Gate Selection read requested a local Admin session")), \
                patch("p_ases.ruleset_management.require_isolated_device_admin_client",
                      side_effect=AssertionError("historical Gate Selection read requested an Admin client")):
            _check_activation(github, 30)

        successor_comment = next(row for row in github.comments if row["id"] == successor_id)
        successor_comment["body"] += "\ncorrupt successor payload"
        successor_comment["id"] = "invalid successor comment ID"
        self.assertEqual(read_consumer_activation_history(
            github, REPO, ISSUE, through_record_id=first_id,
        ), [(first, first_id)])
        self.assertEqual(choose_gate_for_new_issue(
            github, REPO, 28, "2026-10-14T13:04:00Z", activation_issue_number=ISSUE,
        ), selected_before)
        with self.assertRaisesRegex(ConsumerActivationError, "canonical|history|schema"):
            read_consumer_activation_history(github, REPO, ISSUE)

    def test_current_activation_setup_adc_mismatch_blocks_without_history_reads(self):
        from types import SimpleNamespace

        issue_number = 57
        expected = {
            "schema": "PASES_CONSUMER_ACTIVATION_SETUP_V1",
            "activation_issue_number": issue_number,
            "activation_profile_sha256": hashlib.sha256(
                consumer_activation._canonical(activation_profile(issue_number))).hexdigest(),
            "adc_comment_id": 100, "adc_sha256": "a" * 64, "adc_state": "approved",
        }
        main_sha = "9" * 40
        pr = {
            "number": PR, "id": PR + 1000, "state": "closed", "merged": True, "draft": False,
            "body": "setup body", "base": {"ref": "main", "repo": {"full_name": REPO}},
            "head": {"sha": HEAD_SHA, "repo": {"full_name": REPO}}, "merged_by": copy.deepcopy(USER),
            "merge_commit_sha": MERGE_SHA, "merged_at": MERGED_AT,
        }
        class CurrentGitHub:
            repo = REPO
            def pull_request(self, number): return copy.deepcopy(pr)
            def repository_metadata(self): return {"default_branch": "main", "id": 123}
            def branch(self, ref): return {"commit": {"sha": main_sha}}
            def compare_commits(self, base, head): return {"status": "identical"}
            def pull_request_files(self, number): return [{"filename": ".agent/project.json"}]
            def regular_content_at_ref(self, path, ref): return b"{}"
            def issue(self, number):
                return {"number": number, "pull_request": None, "body": ISSUE_MARKER,
                        "repository_url": f"https://api.github.com/repos/{REPO}"}
        current = SimpleNamespace(pointer=SimpleNamespace(
            state="approved", comment_id=101, sha256="b" * 64, byte_length=1234,
        ), contract=SimpleNamespace(content=b"current ADC"))
        with patch.object(consumer_activation, "_decode", return_value=expected),                 patch.object(consumer_activation, "_repositories_match", return_value=True),                 patch.object(consumer_activation, "_validate_profile_bytes",
                             return_value=(activation_profile(issue_number), ())),                 patch.object(consumer_activation, "_required_check_evidence", return_value=()),                 patch.object(consumer_activation, "verify_adc", return_value=current) as current_read,                 patch.object(consumer_activation, "verify_adc_generation",
                             side_effect=AssertionError("current check traversed ADC history")):
            with self.assertRaisesRegex(ConsumerActivationError, "stale or superseded"):
                _validate_merged_setup(CurrentGitHub(), PR, expected,
                                       require_current_adc=True, require_current_admin=False)
        current_read.assert_called_once_with(unittest.mock.ANY, issue_number)

    def test_setup_pr_preflight_checks_current_adc_without_history_traversal(self):
        from types import SimpleNamespace

        base_sha = "a" * 40
        head_sha = "b" * 40
        expected = {
            "activation_issue_number": 57,
            "schema": "PASES_CONSUMER_ACTIVATION_SETUP_V2",
            "predecessor_record_id": None,
            "setup_branch": "pases/consumer-activation-57-current",
            "adc_comment_id": 100,
            "adc_sha256": "a" * 64,
            "adc_state": "approved",
        }
        pr = {
            "number": PR, "state": "open", "merged": False, "draft": False, "mergeable": True,
            "body": consumer_activation.SETUP_MARKER_V2 + "setup", "base": {"ref": "main", "sha": base_sha},
            "head": {"ref": expected["setup_branch"], "sha": head_sha},
            "user": {"id": USER["id"]},
        }
        activation_repo = "puchinya/ai-agent-workflow"
        class CurrentGitHub:
            repo = activation_repo
            def repository_metadata(self):
                return {"id": 1401910271, "full_name": activation_repo,
                        "owner": {"id": 3744776, "type": "User"}, "default_branch": "main"}
            def pull_request(self, number):
                return copy.deepcopy(pr)
            def branch(self, ref):
                return {"commit": {"sha": base_sha}}
            def issue(self, number):
                return {"number": number, "state": "open", "pull_request": None,
                        "body": ISSUE_MARKER,
                        "repository_url": f"https://api.github.com/repos/{activation_repo}"}

        current = SimpleNamespace(pointer=SimpleNamespace(
            state="approved", comment_id=101, sha256="b" * 64,
        ))
        policy_reader = SimpleNamespace(repo=activation_repo)
        with patch("p_ases.consumer_activation.require_local_activation_execution"), \
                patch("p_ases.consumer_activation.require_isolated_device_admin_client"), \
                patch("p_ases.consumer_activation._decode", return_value=expected), \
                patch("p_ases.consumer_activation._check_setup_pr", return_value=pr), \
                patch("p_ases.consumer_activation.read_consumer_activation_history", return_value=[]), \
                patch("p_ases.consumer_activation.verify_adc", return_value=current) as current_read, \
                patch("p_ases.consumer_activation.verify_adc_generation", create=True,
                      side_effect=AssertionError("current setup preflight traversed ADC history")):
            with self.assertRaisesRegex(
                    ConsumerActivationError, "Activation ADC changed after this Setup PR was created"):
                consumer_activation.verify_setup_pr_ready_to_merge(
                    CurrentGitHub(), PR, policy_github=policy_reader,
                )
        current_read.assert_called_once_with(unittest.mock.ANY, 57)

    def test_v2_activation_uses_record_comment_created_at_as_effective_time(self):
        v1 = ConsumerActivationRecord(
            repository=REPO, activation_issue_number=ISSUE, proposed_adc_comment_id=100,
            proposed_adc_sha256="a" * 64, proposed_adc_state="approved", adc_comment_id=100,
            adc_sha256="a" * 64, activation_profile_sha256="b" * 64, setup_pr_number=PR,
            setup_pr_id=PR + 1000, merge_commit_sha40=MERGE_SHA, merged_at=MERGED_AT,
            merger_id=USER["id"], merger_login=USER["login"], merger_type="User",
            approval_comment_id=101, predecessor_record_id=None,
            required_check_runs=(sample_check_evidence(),),
        )
        v2 = ConsumerActivationRecord(
            **{**v1.__dict__, "record_created_at": "2026-10-14T12:05:00Z", "schema_version": 2,
               "review_mode": "solo_owner", "ruleset_id": 123, "branch_policy_sha256": "c" * 64,
               "ruleset_applied_record_id": 456,
               "setup_branch": "pases/consumer-activation-71-aabb-initial-v2-bcccccccc"},
        )
        self.assertEqual(v1.activated_at, MERGED_AT)
        self.assertEqual(v2.activated_at, "2026-10-14T12:05:00Z")
        self.assertEqual(v2.payload()["schema"], "PASES_CONSUMER_ACTIVATION_V2")
        self.assertEqual(v2.payload()["ruleset_applied_record_id"], 456)

SETTINGS = {"activation_profile", "review_mode", "repository_ruleset", "effective_default_branch_policy",
            "required_checks"}
STATES = {"VERIFIED", "NEEDS_APPLY", "UNSUPPORTED", "BLOCKED", "SKIPPED"}


class ScenarioTestCase(unittest.TestCase):
    @contextmanager
    def scenario(self, version):
        with self.subTest(version=version), tempfile.TemporaryDirectory() as tmp:
            yield SuccessorActivation(Path(tmp).resolve(), version)


class MergedSetupTests(ScenarioTestCase):
    """Setup after the merge of its pull request (TST-F01-208)."""

    @contextmanager
    def merged(self, version):
        with self.scenario(version) as scenario:
            scenario.pr = scenario.prepare_pr()
            scenario.merge(scenario.pr)
            scenario.before = scenario.checkpoint.read_bytes()
            self.assertEqual(scenario.writes(), (2, 1))
            yield scenario

    def assert_kept(self, scenario, result):
        """No pull request and no record were added, and the pull request can still be found."""
        self.assertEqual(result["status"], "BLOCKED")
        self.assertEqual(scenario.exit_code, 2)
        self.assertEqual(scenario.writes(), (2, 1))
        if scenario.version == 2:
            self.assertEqual(scenario.checkpoint_pr(), scenario.pr)
        else:
            self.assertEqual(scenario.checkpoint.read_bytes(), scenario.before)

    def assert_recorded(self, scenario, result):
        self.assertEqual((result["status"], scenario.exit_code), ("ACTIVE", 0), result)
        self.assertEqual(scenario.writes(), (2, 2))

    def test_setup_records_the_merged_pull_request_and_adds_nothing_later(self):
        for version in (2, 3):
            with self.merged(version) as scenario:
                scenario.move_main("2" * 40)
                result = scenario.setup()
                self.assert_recorded(scenario, result)
                self.assertEqual(result["pr"], scenario.pr)
                self.assertEqual(read_activation_checkpoint(scenario.checkpoint).status, "ACTIVE")
                scenario.move_main("3" * 40)
                again = scenario.setup()
                self.assert_recorded(scenario, again)
                self.assertEqual(again["activation_comment_id"], result["activation_comment_id"])

    def test_setup_continues_after_each_early_stop(self):
        for version in (2, 3):
            approval = (consumer_activation.APPROVAL_MARKER_V2, consumer_activation.APPROVAL_MARKER_V3)[version - 2]
            record = (consumer_activation.RECORD_MARKER_V2, consumer_activation.RECORD_MARKER_V3)[version - 2]
            for marker in (approval, record):
                with self.subTest(marker=marker), self.merged(version) as scenario:
                    scenario.fail_marker = marker
                    self.assert_kept(scenario, scenario.setup())
                    self.assertEqual(verify_adc(scenario.github, ISSUE).pointer.state, "approved")
                    self.assertEqual(sum(row["body"].startswith(approval) for row in scenario.github.comments),
                                     int(marker == record))
                    self.assert_recorded(scenario, scenario.setup())
            with self.subTest(stop="old checkpoint"), self.merged(version) as scenario:
                self.assert_recorded(scenario, scenario.setup())
                scenario.checkpoint.write_bytes(scenario.before)
                self.assert_recorded(scenario, scenario.setup())
                scenario.checkpoint.unlink()
                self.assert_recorded(scenario, scenario.setup())

    def test_a_failed_check_stops_without_a_write_and_keeps_the_pull_request(self):
        def read_error(scenario):
            original, scenario.github.pull_request_files = scenario.github.pull_request_files, None

            def failed(number):
                if number != scenario.pr:
                    return original(number)
                scenario.github.pull_request_files = original
                raise GitHubError("temporary read error", status_code=502)

            scenario.github.pull_request_files = failed

        def failed_check(scenario):
            scenario.github.checks[-1]["conclusion"] = "failure"

        def changed_profile(scenario):
            scenario.move_main("2" * 40, scenario.prepared + b"\n")

        def changed_policy(scenario):
            scenario.policy["effective_policy_sha256"] = "9" * 64

        def unreadable_policy(scenario):
            scenario.policy_errors = [RulesetManagementError("read failed")]

        for version in (2, 3):
            cases = [(read_error, True), (failed_check, False), (changed_profile, False)]
            if version == 2:
                cases += [(changed_policy, False), (unreadable_policy, True)]
            for change, temporary in cases:
                with self.subTest(change=change.__name__), self.merged(version) as scenario:
                    change(scenario)
                    result = scenario.setup()
                    self.assert_kept(scenario, result)
                    self.assertEqual(result["pr"], scenario.pr)
                    self.assertIn("--new-setup-pr" if version == 2 else "revise", result["next_permitted_step"])
                    if temporary:
                        self.assert_recorded(scenario, scenario.setup())
                    else:
                        self.assert_kept(scenario, scenario.setup())

    def test_a_stop_while_the_pull_request_is_open_keeps_its_number(self):
        def blocked_plan(scenario):
            scenario.plan = {**scenario.plan, "blockers": ["IDENTITY_MISMATCH"]}

        def unreadable_policy(scenario):
            scenario.policy_errors = [RulesetManagementError("read failed")]

        def no_login(scenario):
            scenario.login_error = AdminAuthError("no login")

        for change in (blocked_plan, unreadable_policy, no_login):
            for command in ("consumer-activation-setup", "consumer-activation-verify"):
                with self.subTest(change=change.__name__, command=command), self.scenario(2) as scenario:
                    number, plan = scenario.prepare_pr(), scenario.plan
                    change(scenario)
                    self.assertNotEqual(scenario.setup()["status"], "SETUP_PENDING")
                    self.assertEqual(scenario.checkpoint_pr(), number)
                    scenario.plan, scenario.policy_errors, scenario.login_error = plan, [], None
                    scenario.merge(number)
                    scenario.move_main("2" * 40)
                    words = [str(number)] if command == "consumer-activation-verify" else []
                    result = scenario.command(command, *words)
                    self.assertEqual(scenario.exit_code, 0, result)
                    self.assertEqual(scenario.writes(), (2, 2))
                    self.assertEqual(read_activation_checkpoint(scenario.checkpoint).status, "ACTIVE")

    def test_a_skip_after_an_open_v2_pull_request_records_the_v3_one(self):
        with self.scenario(2) as scenario:
            old = scenario.prepare_pr()
            scenario.version = 3
            number = scenario.prepare_pr()
            self.assertNotEqual(number, old)
            self.assertEqual(scenario.checkpoint_pr(), old)
            scenario.merge(number)
            scenario.login_error = None
            result = scenario.command("consumer-activation-verify", str(number))
            self.assertEqual((result["status"], scenario.exit_code), ("ACTIVATED", 0), result)
            self.assertEqual(scenario.checkpoint_pr(), number)

    def test_a_repeated_verify_keeps_the_checkpoint_of_a_newer_setup(self):
        with self.merged(2) as scenario:
            scenario.setup()
            scenario.move_main("2" * 40)
            scenario.apply_policy("9" * 64)
            newer = scenario.setup()["pr"]
            before = scenario.checkpoint.read_bytes()
            again = scenario.command("consumer-activation-verify", str(scenario.pr))
            self.assertEqual(again["status"], "ACTIVATED")
            self.assertEqual(scenario.checkpoint.read_bytes(), before)
            scenario.merge(newer, "3" * 40)
            result = scenario.setup()
            self.assertEqual((result["status"], result["pr"], scenario.writes()), ("ACTIVE", newer, (3, 3)))
        with self.merged(3) as scenario:
            scenario.setup()
            other = consumer_activation.replace(
                read_activation_checkpoint(scenario.checkpoint), predecessor_record_id=999, setup_pr_number=None)
            consumer_activation.write_activation_checkpoint(scenario.checkpoint, other, root=scenario.root)
            before = scenario.checkpoint.read_bytes()
            again = scenario.command("consumer-activation-verify", str(scenario.pr))
            self.assertEqual(again["status"], "ACTIVATED")
            self.assertEqual(scenario.checkpoint.read_bytes(), before)

    def test_the_older_of_two_open_pull_requests_can_be_recorded(self):
        with self.scenario(2) as scenario:
            older = scenario.prepare_pr()
            scenario.move_main("2" * 40)
            newer = scenario.prepare_pr()
            self.assertNotEqual(newer, older)
            scenario.merge(older)
            result = scenario.command("consumer-activation-verify", str(older))
            self.assertEqual(result["status"], "ACTIVATED", result)
            self.assertEqual(scenario.checkpoint_pr(), older)
            self.assertEqual(scenario.setup()["status"], "ACTIVE")
            self.assertEqual(scenario.writes(), (3, 2))

    def test_a_damaged_checkpoint_stops_only_when_it_is_needed(self):
        for text in ("{bad", "[]", "{}"):
            for options in ((), ("--new-setup-pr",)):
                with self.subTest(text=text, options=options), self.merged(2) as scenario:
                    scenario.checkpoint.write_text(text, encoding="utf-8", newline="\n")
                    result = scenario.setup(*options)
                    self.assertEqual((result["status"], scenario.writes()), ("BLOCKED", (2, 1)))
                    self.assertIn(str(scenario.checkpoint), result["reasons"][0])
                    self.assertIn("consumer-activation-verify", result["reasons"][0])
                    self.assertEqual(scenario.checkpoint.read_text(encoding="utf-8"), text)
            with self.subTest(text=text, recorded=True), self.merged(2) as scenario:
                scenario.setup()
                scenario.checkpoint.write_text(text, encoding="utf-8", newline="\n")
                scenario.login_error = AdminAuthError("no login")
                self.assertEqual(scenario.setup()["status"], "ADMIN_AUTH_REQUIRED")
                scenario.login_error = None
                self.assert_recorded(scenario, scenario.setup())
                self.assertEqual(scenario.checkpoint_pr(), scenario.pr)
                scenario.checkpoint.write_text(text, encoding="utf-8", newline="\n")
                scenario.apply_policy("9" * 64)
                result = scenario.setup()
                self.assertEqual((result["status"], scenario.writes()), ("BLOCKED", (2, 2)))
                self.assertIn(str(scenario.checkpoint), result["reasons"][0])

    def test_a_checkpoint_of_another_contract_stays_unchanged(self):
        with self.merged(3) as scenario:
            other = consumer_activation.replace(read_activation_checkpoint(scenario.checkpoint), adc_sha256="0" * 64)
            consumer_activation.write_activation_checkpoint(scenario.checkpoint, other, root=scenario.root)
            before = scenario.checkpoint.read_bytes()
            self.assert_recorded(scenario, scenario.setup())
            self.assertEqual(scenario.checkpoint.read_bytes(), before)

    def test_two_different_policy_reads_of_a_recorded_v2_stop_setup(self):
        with self.merged(2) as scenario:
            scenario.setup()
            read, reads = scenario.read_policy, []

            def changing(*args):
                reads.append(1)
                return {**read(*args), "extra": len(reads)}

            scenario.read_policy = changing
            result = scenario.setup()
            self.assertEqual((result["status"], scenario.writes()), ("BLOCKED", (2, 2)))
            self.assertIn("changed during Activation readback", result["reasons"][0])

    def test_the_refused_options_open_no_login(self):
        with self.scenario(3) as scenario:
            scenario.login_error = None
            with patch("p_ases.cli.activation_skip_requires_admin", return_value=True):
                result = scenario.setup("--new-setup-pr")
            self.assertEqual((result["status"], scenario.logins), ("BLOCKED", 0))

    def test_another_unfinished_approval_stops_setup(self):
        for version in (2, 3):
            with self.merged(version) as scenario:
                scenario.fail_marker = (consumer_activation.RECORD_MARKER_V2,
                                        consumer_activation.RECORD_MARKER_V3)[version - 2]
                self.assert_kept(scenario, scenario.setup())
                row = next(row for row in reversed(scenario.github.comments) if "_APPROVAL_V" in row["body"])
                row["body"] = row["body"].replace(f'"setup_pr_number":{scenario.pr}', '"setup_pr_number":999')
                result = scenario.setup()
                self.assert_kept(scenario, result)
                self.assertIn("orphan approval", result["reasons"][0])

    def test_new_setup_pr_starts_a_new_generation(self):
        with self.merged(2) as scenario:
            scenario.apply_policy("9" * 64)
            self.assert_kept(scenario, scenario.setup())
            scenario.plan = {**scenario.plan, "diff": {"operation": "update"}}
            self.assertEqual(scenario.setup("--new-setup-pr")["status"], "PENDING_APPROVAL")
            self.assertIsNone(scenario.checkpoint_pr())
            scenario.plan = {**scenario.plan, "diff": {"operation": "noop"}}
            result = scenario.setup()
            self.assertEqual(result["status"], "SETUP_PENDING")
            self.assertNotEqual(result["pr"], scenario.pr)
            self.assertEqual(scenario.writes(), (3, 1))
            self.assertEqual(scenario.checkpoint_pr(), result["pr"])

    def test_new_setup_pr_is_refused_without_a_pull_request_to_give_up(self):
        with self.scenario(2) as scenario:
            self.assertEqual(scenario.setup("--new-setup-pr")["status"], "BLOCKED")
            self.assertFalse(scenario.checkpoint.exists())
            scenario.prepare_pr()
            before = scenario.checkpoint.read_bytes()
            self.assertEqual(scenario.setup("--new-setup-pr")["status"], "BLOCKED")
            self.assertEqual(scenario.checkpoint.read_bytes(), before)
        for version in (2, 3):
            with self.merged(version) as scenario:
                result = scenario.command("consumer-activation-setup", "--skip-ruleset", "--new-setup-pr")
                self.assertEqual((result["status"], scenario.writes()), ("BLOCKED", (2, 1)))
                self.assertEqual(scenario.checkpoint.read_bytes(), scenario.before)
        with self.merged(2) as scenario:
            scenario.fail_marker = consumer_activation.RECORD_MARKER_V2
            self.assertNotIn("--new-setup-pr", scenario.setup()["next_permitted_step"])
            comments = len(scenario.github.comments)
            result = scenario.setup("--new-setup-pr")
            self.assert_kept(scenario, result)
            self.assertIn("restore the state", result["reasons"][0])
            self.assertEqual(len(scenario.github.comments), comments)
            self.assert_recorded(scenario, scenario.setup())

    def test_a_changed_contract_or_predecessor_does_not_continue_the_old_pull_request(self):
        for version in (2, 3):
            with self.merged(version) as scenario:
                revised = verify_adc(scenario.github, ISSUE).contract.content.replace(
                    b"Each Gate Selection stays bound", b"All Gate Selections stay bound")
                publish_adc(scenario.github, ISSUE, revised, state="draft", supersede=True, explicitly_approved=False)
                scenario.move_main("2" * 40)
                number = scenario.prepare_pr()
                self.assertNotEqual(number, scenario.pr)
                self.assertEqual(scenario.writes(), (3, 1))
        with self.merged(2) as scenario:
            checkpoint = read_activation_checkpoint(scenario.checkpoint)
            for change in ({"predecessor_record_id": 999}, {"owner_id": 1}, {"repository_id": 1},
                           {"adc_sha256": "0" * 64}, {"repository": "owner/other"}):
                with self.subTest(change=change):
                    consumer_activation.write_activation_checkpoint(
                        scenario.checkpoint, consumer_activation.replace(checkpoint, **change), root=scenario.root)
                    with scenario.boundaries():
                        found = consumer_activation._merged_v2_setup_pr(
                            scenario.root, scenario.github, repository_id=REPOSITORY_ID, owner_id=USER["id"],
                            issue_number=ISSUE, adc=verify_adc(scenario.github, ISSUE),
                            history=read_consumer_activation_history(scenario.github, REPO, ISSUE))
                    self.assertIsNone(found)

    def test_an_open_or_closed_pull_request_keeps_its_present_result(self):
        for version in (2, 3):
            with self.scenario(version) as scenario:
                number = scenario.prepare_pr()
                again = scenario.setup()
                self.assertEqual((again["status"], again["pr"]), ("SETUP_PENDING", number))
                scenario.github.prs[number].update(state="closed", merged=False)
                self.assertEqual(scenario.setup()["status"], "BLOCKED")
                self.assertEqual(scenario.writes(), (2, 1))

    def test_a_failed_login_keeps_the_checkpoint_and_offers_no_skip(self):
        for recorded in (False, True):
            for denied in (False, True):
                for options in ((), ("--new-setup-pr",)):
                    with self.subTest(recorded=recorded, denied=denied, options=options), \
                            self.merged(2) as scenario:
                        if recorded:
                            scenario.setup()
                            scenario.move_main("2" * 40)
                        if not denied:
                            scenario.github.repository_rulesets = lambda: []
                            scenario.github.effective_branch_rules = lambda _branch: []
                            scenario.github.branch_protection = lambda _branch: {}
                        before, writes = scenario.checkpoint.read_bytes(), scenario.writes()
                        scenario.login_error = AdminAuthError("ADMIN_DEVICE_LOGIN_UNAVAILABLE")
                        result = scenario.setup(*options)
                        self.assertEqual((result["status"], result["pr"]), ("ADMIN_AUTH_REQUIRED", scenario.pr))
                        self.assertNotIn("question", result)
                        self.assertNotIn("skip", json.dumps(result))
                        self.assertEqual((scenario.checkpoint.read_bytes(), scenario.writes()), (before, writes))

    def test_a_recorded_v2_needs_a_complete_policy_read_before_a_new_setup(self):
        with self.merged(2) as scenario:
            scenario.setup()
            scenario.move_main("2" * 40)
            for plan in ({}, {"blockers": ["MANAGED_RULESET_DETAIL_UNAVAILABLE"]}):
                with self.subTest(plan=plan):
                    readable, scenario.plan = scenario.plan, {**scenario.plan, **plan}
                    scenario.policy_errors = [RulesetManagementError("read failed")]
                    result = scenario.setup()
                    self.assertEqual((result["status"], scenario.writes()), ("BLOCKED", (2, 2)))
                    scenario.plan = readable
                    self.assert_recorded(scenario, scenario.setup())
            scenario.apply_policy("9" * 64)
            result = scenario.setup()
            self.assertEqual(result["status"], "SETUP_PENDING")
            self.assertEqual(scenario.writes(), (3, 2))

    def test_a_v3_record_is_effective_when_its_comment_was_created(self):
        with self.merged(3) as scenario:
            scenario.github.comment_time = "2026-10-14T13:10:00Z"
            comment_id = scenario.setup()["activation_comment_id"]
            github = scenario.github
            (first, first_id), (record, record_id) = read_consumer_activation_history(github, REPO, ISSUE)
            self.assertEqual((record_id, record.schema_version, record.activated_at),
                             (comment_id, 3, "2026-10-14T13:10:00Z"))
            self.assertEqual(record.merged_at, "2026-10-14T13:00:00Z")
            github.issue_created_at_by_number.update({40: "2026-10-14T13:05:00Z", 41: "2026-10-14T13:11:00Z"})
            for number, expected in ((40, first_id), (41, record_id)):
                selection = choose_gate_for_new_issue(
                    github, REPO, number, "2026-10-14T13:20:00Z", activation_issue_number=ISSUE)
                self.assertEqual(selection.activation_comment_id, expected)


class SettingInventoryTests(ScenarioTestCase):
    """The setting inventory of every Activation result (TST-F01-209)."""

    def check(self, result, status, policy=None):
        self.assertEqual(result["status"], status, result)
        inventory = result["required_setting_inventory"]
        self.assertEqual(set(inventory), SETTINGS)
        self.assertLessEqual(set(inventory.values()), STATES)
        if policy is not None:
            self.assertEqual({inventory["repository_ruleset"], inventory["effective_default_branch_policy"]}, {policy})
        return inventory

    def test_every_result_of_setup_has_the_inventory(self):
        with self.scenario(2) as scenario:
            scenario.plan = {**scenario.plan, "diff": {"operation": "update"}}
            self.check(scenario.setup(), "PENDING_APPROVAL", "NEEDS_APPLY")
            scenario.plan = {**scenario.plan, "blockers": ["IDENTITY_MISMATCH"]}
            self.check(scenario.setup(), "BLOCKED", "BLOCKED")
            scenario.plan = {**scenario.plan, "blockers": [], "diff": {"operation": "noop"}}
            scenario.pr = scenario.prepare_pr()
            self.check(scenario.setup(), "SETUP_PENDING", "VERIFIED")
            scenario.merge(scenario.pr)
            scenario.github.checks[-1]["conclusion"] = "failure"
            inventory = self.check(scenario.setup(), "BLOCKED", "BLOCKED")
            self.assertEqual(inventory["required_checks"], "BLOCKED")
            scenario.github.checks[-1]["conclusion"] = "success"
            error, scenario.login_error = scenario.login_error, AdminAuthError("no login")
            self.check(scenario.setup(), "ADMIN_AUTH_REQUIRED", "BLOCKED")
            scenario.login_error = error
            self.check(scenario.setup(), "ACTIVE", "VERIFIED")
            self.check(scenario.setup(), "ACTIVE", "VERIFIED")
            self.check(scenario.command("consumer-activation-verify", str(scenario.pr)), "ACTIVATED", "VERIFIED")
        with self.scenario(3) as scenario:
            scenario.login_error = AdminAuthError("no login")
            self.check(scenario.command("consumer-activation-setup"), "RULESET_SKIP_DECISION_REQUIRED", "BLOCKED")
            scenario.pr = scenario.prepare_pr()
            self.check(scenario.setup(), "SETUP_PENDING", "SKIPPED")
            scenario.merge(scenario.pr)
            self.check(scenario.setup(), "ACTIVE", "SKIPPED")
            self.check(scenario.setup(), "ACTIVE", "SKIPPED")
            self.check(scenario.command("consumer-activation-verify", str(scenario.pr)), "ACTIVATED", "SKIPPED")

    def test_a_failed_login_and_an_invalid_profile_have_the_inventory(self):
        with self.scenario(2) as scenario:
            scenario.github.repository_rulesets = lambda: []
            scenario.github.effective_branch_rules = lambda _branch: []
            scenario.github.branch_protection = lambda _branch: {}
            scenario.login_error = AdminAuthError("no login")
            result = scenario.setup()
            self.check(result, "ADMIN_AUTH_REQUIRED", "BLOCKED")
            self.assertNotIn("pr", result)
        with self.scenario(3) as scenario:
            scenario.login_error = AdminAuthError("no login")
            with patch("p_ases.cli.activation_skip_requires_admin", return_value=True):
                self.check(scenario.setup(), "BLOCKED", "BLOCKED")
            scenario.profile_path.write_text("{}", encoding="utf-8", newline="\n")
            for options in (("--skip-ruleset",), ()):
                inventory = self.check(scenario.command("consumer-activation-setup", *options), "BLOCKED", "BLOCKED")
                self.assertNotIn("VERIFIED", inventory.values())


def sample_check_evidence():
    return RequiredCheckEvidence(
        1, "ci", APP_ID, HEAD_SHA, "2026-10-14T11:59:00Z", "2026-10-14T11:59:01Z",
        "2026-10-14T11:59:02Z", "completed", "success",
    )


if __name__ == "__main__":
    unittest.main()
