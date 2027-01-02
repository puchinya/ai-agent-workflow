from __future__ import annotations

import copy
import hashlib
import inspect
import json
import contextlib
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.owner_authorization import (
    PLAN_SCHEMA, OwnerAuthorizationError, _approval_scope_sha256, _canonical, _validate_plan,
)
from p_ases.owner_consent import OWNER_ID, REPOSITORY_ID, OwnerDecisionError
from p_ases.adc import ADCError, publish_adc, verify_adc
from p_ases.current_epoch import (
    ATTACHMENT_SCHEMA, ORIGIN_APPLIED, ORIGIN_INTENT, ORIGIN_SCHEMA,
    epoch_paths, read_current_epoch,
)
from p_ases.owner_recovery import (
    APPLIED_SCHEMA, EXCEPTION_APPLIED_SCHEMA, EXCEPTION_INTENT_SCHEMA, INTENT_SCHEMA,
    OwnerRecoveryError, _payload, _record_body, _sha, _snapshot,
    _operation_lock, _read_state, _state_path, _write_state, apply_recovery, build_recovery_details,
    _phase_after, apply_exception, build_exception_details, diagnose_recovery, validate_exception_plan,
    exception_merge_details, validate_recovery_details, validate_recovery_plan,
)
from p_ases.github import GitHubError
from p_ases.phase_evidence import Phase
from test_adc_intake import FakeGitHub as ADCFakeGitHub, adc_bytes


REPOSITORY = "puchinya/ai-agent-workflow"
ISSUE = 71
PR = 75
HEAD = "a" * 40
EPOCH_ID = "b" * 64
EPOCH_SHA = "c" * 64
ADC_SHA = "d" * 64
BRANCH = "pases/issue-71-local-activation-v2-phase-rebaseline-epoch-3"
LABELS_BEFORE = ["enhancement", "kind:single", "phase:execution"]
LABELS_AFTER = ["enhancement", "kind:single", "phase:requirements"]


def snapshot(labels: list[str] | None = None) -> dict:
    labels = LABELS_BEFORE if labels is None else labels
    return {
        "repository": REPOSITORY, "repository_id": REPOSITORY_ID,
        "owner_id": OWNER_ID, "issue_number": ISSUE, "issue_id": 6135294757,
        "issue_state": "open", "issue_labels": labels,
        "phase": next(label.removeprefix("phase:") for label in labels if label.startswith("phase:")),
        "pr": {
            "pr_database_id": 5315430905, "pr_number": PR, "pr_state": "open",
            "pr_draft": False, "pr_head_sha40": HEAD, "pr_base_ref": "main",
            "pr_base_sha40": "e" * 40, "pr_association": "deferred_close",
        },
        "branch_ref": BRANCH, "local_head_sha40": HEAD, "remote_head_sha40": HEAD,
        "epoch": {"status": "ACTIVE_EPOCH", "id": EPOCH_ID, "sha256": EPOCH_SHA,
                  "adc_comment_id": 700, "adc_sha256": ADC_SHA,
                  "base_ref": "main", "base_sha40": "f" * 40,
                  "historical_binding_provenance": "UNVERIFIED",
                  "active_phase_record_comment_id": 701,
                  "active_phase_record_sha256": "1" * 64},
        "adc": {"status": "approved", "comment_id": 702, "sha256": ADC_SHA,
                "byte_length": 1000},
        "frozen_base_sha40": "f" * 40,
    }


def make_plan(root: Path, *, target_phase: str = "requirements", facts: dict | None = None) -> dict:
    facts = snapshot() if facts is None else facts
    with patch("p_ases.owner_recovery._snapshot", return_value=facts):
        details, subject, scope = build_recovery_details(
            SimpleNamespace(repo=REPOSITORY), root, issue_number=ISSUE, pr_number=PR,
            target_phase=target_phase, allowed_paths=["runtime/p_ases/owner_recovery.py"],
            blockers=["latest review identified a recovery prerequisite"],
            expires_at="2099-01-01T00:00:00Z",
            now=datetime(2026, 12, 4, tzinfo=timezone.utc),
        )
    details["scope_sha256"] = scope
    plan = {
        "schema": PLAN_SCHEMA, "repository": REPOSITORY, "repository_id": REPOSITORY_ID,
        "owner_id": OWNER_ID, "issue_number": ISSUE, "operation": "OWNER_RECOVERY",
        "subject_sha256": subject, "pr_number": PR, "pr_head_sha40": HEAD,
        "target_issue_number": ISSUE, "source_head_sha40": HEAD, "details": details,
    }
    plan["approval_scope_sha256"] = _approval_scope_sha256(plan)
    plan["plan_sha256"] = hashlib.sha256(_canonical(plan)).hexdigest()
    return _validate_plan(plan)


def make_exception_plan(root: Path, *, operation: str = "OWNER_EXCEPTION_CONTINUE",
                        facts: dict | None = None, target_phase: str | None = "verification",
                        pr_disposition: str = "no_merge") -> dict:
    facts = snapshot() if facts is None else facts
    gate_observations = {"verification": {"status": "missing", "provenance": "test oracle"}}
    with patch("p_ases.owner_recovery._snapshot", return_value=facts), \
            patch("p_ases.owner_recovery._exception_gate_observations", return_value=gate_observations):
        details, subject, _scope = build_exception_details(
            SimpleNamespace(repo=REPOSITORY), root, operation=operation, issue_number=ISSUE, pr_number=PR,
            gates=["verification"], reason="the authorized re-entry is needed",
            residual_risks=["verification remains missing"],
            allowed_paths=["runtime/p_ases/owner_recovery.py"],
            expires_at="2099-01-01T00:00:00Z", target_phase=target_phase,
            pr_disposition=(pr_disposition if operation == "OWNER_EXCEPTION_COMPLETE" else None),
            follow_up=("run the ordinary gates on the current HEAD" if operation == "OWNER_EXCEPTION_COMPLETE" else None),
            now=datetime(2026, 12, 4, tzinfo=timezone.utc),
        )
    payload = {
        "schema": PLAN_SCHEMA, "repository": REPOSITORY, "repository_id": REPOSITORY_ID,
        "owner_id": OWNER_ID, "issue_number": ISSUE, "operation": operation,
        "subject_sha256": subject, "pr_number": PR, "pr_head_sha40": HEAD,
        "target_issue_number": ISSUE, "source_head_sha40": HEAD, "details": details,
    }
    payload["approval_scope_sha256"] = _approval_scope_sha256(payload)
    payload["plan_sha256"] = hashlib.sha256(_canonical(payload)).hexdigest()
    return validate_exception_plan(_validate_plan(payload))


def _reseal_plan(plan: dict, *, target_phase: str | None = None,
                 allowed_paths: list | None = None) -> dict:
    checked = dict(plan)
    details = dict(checked["details"])
    if target_phase is not None:
        details["target_phase"] = target_phase
        details["labels_after"] = list(_phase_after(
            tuple(details["labels_before"]), Phase(target_phase),
        ))
    if allowed_paths is not None:
        details["allowed_paths"] = allowed_paths
    scope_body = dict(details)
    scope_body.pop("scope_sha256")
    details["scope_sha256"] = _sha(_payload(scope_body))
    checked["details"] = details
    checked["subject_sha256"] = _sha(_payload({
        "schema": "PASES_OWNER_RECOVERY_SUBJECT_V1", "repository": checked["repository"],
        "issue_number": checked["target_issue_number"], "pr_number": checked["pr_number"],
        "pr_head_sha40": checked["pr_head_sha40"], "scope_sha256": details["scope_sha256"],
    }))
    checked.pop("approval_scope_sha256", None)
    checked["approval_scope_sha256"] = _approval_scope_sha256(checked)
    checked.pop("plan_sha256", None)
    checked["plan_sha256"] = hashlib.sha256(_canonical(checked)).hexdigest()
    return checked


class FakeGitHub:
    repo = REPOSITORY

    def __init__(self) -> None:
        self.label_writes: list[tuple[int, list[str]]] = []
        self.comment_writes: list[str] = []

    def replace_issue_labels(self, number: int, labels: list[str]) -> None:
        self.label_writes.append((number, labels))

    def issue(self, number: int) -> dict:
        return {"number": number, "labels": [{"name": name} for name in LABELS_AFTER]}

    def create_issue_comment(self, number: int, body: str) -> None:
        self.comment_writes.append(body)


class LiveEpochGitHub:
    """Small mutable GitHub surface for Recovery writer/epoch-reader integration."""

    repo = REPOSITORY

    def __init__(self) -> None:
        self.labels = list(LABELS_BEFORE)
        self.label_writes: list[tuple[int, list[str]]] = []
        self.comments: list[dict] = []
        self.direct_comment_reads: list[int] = []
        self.pr = {
            "id": 5315430905, "number": PR, "state": "open", "draft": False,
            "head": {"ref": BRANCH, "sha": HEAD, "repo": {"full_name": REPOSITORY}},
            "base": {"ref": "main", "sha": "e" * 40, "repo": {"full_name": REPOSITORY}},
            "body": "Implementation delivery.\n\nRefs #71",
        }

    def repository_metadata(self) -> dict:
        return {"id": REPOSITORY_ID, "full_name": REPOSITORY,
                "owner": {"id": OWNER_ID, "login": "puchinya", "type": "User"}}

    def authenticated_user(self) -> dict:
        return {"id": OWNER_ID, "login": "puchinya", "type": "User"}

    def issue(self, number: int) -> dict:
        return {"number": number, "id": 6135294757, "state": "open", "pull_request": None,
                "repository_url": f"https://api.github.com/repos/{REPOSITORY}",
                "comments": len(self.comments),
                "sub_issues_summary": {"total": 0},
                "labels": [{"name": label} for label in self.labels]}

    def pull_request(self, number: int) -> dict:
        assert number == PR
        return self.pr

    def branch(self, branch: str) -> dict:
        assert branch == BRANCH
        return {"name": branch, "commit": {"sha": HEAD}}

    def issue_comments(self, number: int) -> list[dict]:
        assert number == ISSUE
        return list(self.comments)

    def issue_comment(self, number: int, comment_id: int) -> dict | None:
        assert number == ISSUE
        self.direct_comment_reads.append(comment_id)
        row = next((row for row in self.comments if row["id"] == comment_id), None)
        if row is None:
            return None
        # GitHub renders the author's avatar URL differently in direct and list responses.
        return {**row, "user": {**row["user"], "avatar_url": "https://avatars.example/direct"}}

    def issue_comment_pages_newest(self, number: int, total_comments: int):
        assert number == ISSUE and total_comments == len(self.comments)
        if self.comments:
            yield sorted(self.comments, key=lambda row: row["id"])

    def create_issue_comment(self, number: int, body: str) -> dict:
        assert number == ISSUE
        schema = body.splitlines()[0].removeprefix("<!-- ")
        payload = json.loads(body.splitlines()[1])
        timestamp = (payload.get("applied_at")
                     if schema in {APPLIED_SCHEMA, EXCEPTION_APPLIED_SCHEMA}
                     else payload.get("created_at") or "2026-12-04T00:00:00Z")
        if schema in {EXCEPTION_INTENT_SCHEMA, EXCEPTION_APPLIED_SCHEMA}:
            # The server clock is independent of every time written in the body.
            timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        comment_id = max((row["id"] for row in self.comments), default=699) + 1
        row = {
            "id": comment_id, "body": body, "created_at": timestamp, "updated_at": timestamp,
            "user": {"id": OWNER_ID, "login": "puchinya", "type": "User"},
            "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/{comment_id}",
            "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/{ISSUE}",
            "html_url": f"https://github.com/{REPOSITORY}/issues/{ISSUE}#issuecomment-{comment_id}",
        }
        self.comments.append(row)
        return row

    def replace_issue_labels(self, number: int, labels: list[str]) -> None:
        assert number == ISSUE
        self.label_writes.append((number, list(labels)))
        self.labels = list(labels)


def shared_client(fake: type) -> type:
    """Route each public method of a fake through one request boundary."""
    writes = ("create_", "replace_", "merge_", "close_")

    def route(name: str):
        def method(self, *args, **kwargs):
            key = f"{name} {args!r} {sorted(kwargs.items())!r}"
            self.raw_calls[key] = (name, args, kwargs)
            if name.startswith(writes):
                return self.request("POST", key, {"arguments": True})
            return self.request("GET", key)
        return method

    def request(self, method, endpoint, payload=None):
        name, args, kwargs = self.raw_calls[endpoint]
        self.raw_log.append((method, endpoint))
        if method != "GET":
            # The real transport starts a process, and that start is what a command observes.
            sys.audit("subprocess.Popen", "gh", ["gh", "api", "--method", method, "synthetic"], None, None)
        value = getattr(fake, name)(self, *args, **kwargs)
        return copy.deepcopy(list(value) if inspect.isgenerator(value) else value)

    def __init__(self, *args, **kwargs):
        self.raw_calls, self.raw_log = {}, []
        fake.__init__(self, *args, **kwargs)

    def _graphql(self, _query, _variables):
        raise GitHubError("the synthetic methods have no GraphQL form")

    methods = {name: route(name) for name, value in vars(fake).items()
               if inspect.isfunction(value) and not name.startswith("_")}
    return type(f"Shared{fake.__name__}", (fake,), {**methods, "request": request, "__init__": __init__,
                                                   "_graphql": getattr(fake, "_graphql", _graphql),
                                                   "_admin_config_dir": None})


def install_live_epoch(root: Path, github: LiveEpochGitHub) -> SimpleNamespace:
    """Write one exact immutable epoch origin and its two append-only carriers."""
    epoch_id = EPOCH_ID
    intent_payload = {
        "schema": ORIGIN_INTENT, "repository": REPOSITORY, "issue_number": ISSUE,
        "epoch_id": epoch_id, "adc_comment_id": 702, "adc_sha256": ADC_SHA,
        "base_ref": "main", "base_sha40": "f" * 40, "branch_ref": BRANCH,
    }
    def origin_carrier(schema: str, payload: dict, comment_id: int) -> dict:
        body = f"<!-- {schema}\n" + json.dumps(payload, sort_keys=True, ensure_ascii=True,
                                                 separators=(",", ":")) + "\n-->"
        return {
            "id": comment_id, "body": body,
            "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/{ISSUE}",
            "created_at": "2026-11-18T12:00:00Z", "updated_at": "2026-11-18T12:00:00Z",
            "user": {"id": OWNER_ID, "login": "puchinya", "type": "User"},
        }
    origin_intent = origin_carrier(ORIGIN_INTENT, intent_payload, 700)
    intent_sha = hashlib.sha256(origin_intent["body"].encode()).hexdigest()
    applied_payload = {**intent_payload, "schema": ORIGIN_APPLIED,
                       "intent_comment_id": 700, "intent_body_sha256": intent_sha}
    origin_applied = origin_carrier(ORIGIN_APPLIED, applied_payload, 701)
    adc_comment = {
        "id": 702, "body": "Approved current ADC", "created_at": "2026-11-18T12:10:00Z",
        "updated_at": "2026-11-18T12:10:00Z",
        "user": {"id": OWNER_ID, "login": "puchinya", "type": "User"},
        "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/702",
        "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/{ISSUE}",
        "html_url": f"https://github.com/{REPOSITORY}/issues/{ISSUE}#issuecomment-702",
    }
    github.comments = [origin_intent, origin_applied, adc_comment]
    origin = {
        "schema": ORIGIN_SCHEMA, "repository": REPOSITORY, "issue_number": ISSUE,
        "issue_id": 6135294757, "adc_comment_id": 702, "adc_sha256": ADC_SHA,
        "base_ref": "main", "base_sha40": "f" * 40, "branch_ref": BRANCH,
        "epoch_id": epoch_id, "intent_comment_id": 700, "intent_body_sha256": intent_sha,
        "applied_comment_id": 701,
        "applied_body_sha256": hashlib.sha256(origin_applied["body"].encode()).hexdigest(),
        "predecessor_epoch_id": "9" * 64, "predecessor_epoch_sha256": "8" * 64,
        "historical_binding_provenance": "UNVERIFIED", "historical_binding_sha256": "7" * 64,
    }
    origin["sha256"] = hashlib.sha256(_canonical(origin).rstrip(b"\n")).hexdigest()
    attachment = {
        "schema": ATTACHMENT_SCHEMA, "repository": REPOSITORY, "issue_number": ISSUE,
        "adc_comment_id": 702, "adc_sha256": ADC_SHA, "base_ref": "main",
        "base_sha40": "f" * 40, "branch_ref": BRANCH, "epoch_id": epoch_id,
        "epoch_sha256": origin["sha256"], "intent_comment_id": 700,
        "intent_body_sha256": intent_sha, "applied_comment_id": 701,
        "applied_body_sha256": origin["applied_body_sha256"], "work_directory": str(root.resolve()),
    }
    epoch_path, attachment_path = epoch_paths(root, ISSUE)
    epoch_path.parent.mkdir(parents=True, exist_ok=True)
    epoch_path.write_bytes(_canonical(origin) + b"\n")
    attachment_path.write_bytes(_canonical(attachment) + b"\n")
    return SimpleNamespace(
        pointer=SimpleNamespace(comment_id=702, sha256=ADC_SHA, byte_length=1000, state="approved"),
        contract=SimpleNamespace(sha256=ADC_SHA),
    )


class OwnerRecoveryTests(unittest.TestCase):
    def test_consumer_exception_plan_preserves_its_own_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            plan = make_exception_plan(Path(directory))
        plan = dict(plan, repository="example/consumer", repository_id=123, owner_id=456,
                    issue_number=57, target_issue_number=57)
        details = dict(plan["details"])
        details["facts"] = dict(details["facts"], repository=plan["repository"], repository_id=123,
                                owner_id=456, issue_number=57)
        details.pop("scope_sha256")
        details["scope_sha256"] = _sha(_payload(details))
        plan["details"] = details
        plan["subject_sha256"] = _sha(_payload({
            "schema": "PASES_OWNER_EXCEPTION_SUBJECT_V1", "repository": plan["repository"],
            "issue_number": 57, "pr_number": PR, "pr_head_sha40": HEAD,
            "operation": plan["operation"], "scope_sha256": details["scope_sha256"],
        }))
        plan.pop("approval_scope_sha256")
        plan["approval_scope_sha256"] = _approval_scope_sha256(plan)
        plan.pop("plan_sha256")
        plan["plan_sha256"] = hashlib.sha256(_canonical(plan)).hexdigest()
        self.assertEqual(_validate_plan(plan)["owner_id"], 456)

    def test_diagnostic_keeps_independent_probes_when_adc_and_gate_evidence_are_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            github = LiveEpochGitHub()
            result = diagnose_recovery(github, root, issue_number=ISSUE)

        self.assertEqual(result["schema"], "PASES_RECOVERY_DIAGNOSTIC_V1")
        self.assertEqual(result["status"], "DIAGNOSED")
        self.assertEqual(result["quality_status"], "NOT_RUN")
        self.assertEqual(result["mutation"], "NONE")
        self.assertEqual(result["components"]["issue"]["status"], "verified")
        self.assertEqual(result["components"]["adc"]["status"], "invalid")
        self.assertEqual(result["components"]["binding"]["status"], "missing")
        self.assertEqual(result["components"]["active_epoch"]["status"], "missing")
        for name in ("verification", "acceptance", "independent_review", "readiness"):
            self.assertEqual(result["components"][name]["status"], "missing")
        self.assertEqual(github.label_writes, [])
        self.assertEqual(github.comments, [])

    def test_diagnostic_reports_corrupt_gate_without_suppressing_other_probes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            corrupt = root / ".p_ases" / "verification" / str(ISSUE) / ("a" * 64) / "broken.json"
            corrupt.parent.mkdir(parents=True)
            corrupt.write_text("{not-json", encoding="utf-8")
            github = LiveEpochGitHub()
            result = diagnose_recovery(github, root, issue_number=ISSUE)

        self.assertEqual(result["components"]["verification"]["status"], "invalid")
        self.assertEqual(result["components"]["acceptance"]["status"], "missing")
        self.assertEqual(result["components"]["issue"]["status"], "verified")
        self.assertEqual(github.label_writes, [])
        self.assertEqual(github.comments, [])

    def test_quality_observations_use_current_real_records_and_frozen_plan(self):
        from p_ases.owner_recovery import _diagnose_gate_files, _quality_gate_observation
        from p_ases.verification import VerificationResult, read_verification_result
        from p_ases.audits import IndependentReview, read_independent_review
        from test_verification_plan import plan, subject

        from dataclasses import replace
        frozen = plan()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            sources = []
            for kind, name, _digest in frozen.source_digests:
                source = root / name
                source.parent.mkdir(parents=True, exist_ok=True)
                source.write_bytes(kind.encode("utf-8"))
                sources.append((kind, name, hashlib.sha256(source.read_bytes()).hexdigest()))
            frozen = replace(frozen, source_digests=tuple(sources))
            current = subject(frozen)
            stale = subject(frozen, head="f" * 40)
            components = {
                "adc": {"status": "verified", "state": "approved",
                        "provenance": {"comment_id": current.adc_comment_id}, "sha256": current.adc_sha256},
                "pr": {"status": "verified", "pr_number": current.pr_number, "head_sha40": current.pr_head_sha40},
            }
            plan_path = root / ".p_ases" / "plans" / str(current.issue_number) / f"{frozen.sha256}.json"
            plan_path.parent.mkdir(parents=True)
            plan_path.write_bytes(frozen.to_bytes())
            area = root / ".p_ases" / "verification" / str(current.issue_number)
            for record in (VerificationResult("PASS", stale, (), "1"*64, "2"*64, ("3"*64,), ()),
                           VerificationResult("FAIL", current, (), None, None, (), ("failed check",))):
                path = area / record.subject.sha256 / f"{record.sha256}.json"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(record.to_bytes())
            diagnostic = _diagnose_gate_files(root, current.issue_number, "verification", read_verification_result)
            observation = _quality_gate_observation(root, current.repository, current.issue_number,
                                                    current.pr_number, components, diagnostic)
            self.assertEqual(observation["status"], "unmet")
            self.assertEqual(observation["verdict"], "FAIL")
            self.assertEqual(len(observation["records"]), 2)
            passing = VerificationResult("PASS", current, (), "1"*64, "2"*64, ("3"*64,), ())
            path = area / current.sha256 / f"{passing.sha256}.json"
            path.write_bytes(passing.to_bytes())
            diagnostic = _diagnose_gate_files(root, current.issue_number, "verification", read_verification_result)
            observation = _quality_gate_observation(root, current.repository, current.issue_number,
                                                    current.pr_number, components, diagnostic)
            self.assertEqual(observation["status"], "verified")
            self.assertEqual(observation["verdict"], "PASS")
            review = IndependentReview(current, "reviewer", "implementer", "context", "a"*64, (), "CONCERNS")
            path = root / ".p_ases" / "audits" / str(current.issue_number) / current.sha256 / "independent-review.json"
            path.parent.mkdir(parents=True)
            path.write_bytes(review.to_bytes())
            diagnostic = _diagnose_gate_files(root, current.issue_number, "audits", read_independent_review,
                                              filename_prefix="independent-")
            observation = _quality_gate_observation(root, current.repository, current.issue_number,
                                                    current.pr_number, components, diagnostic)
            self.assertEqual(observation["verdict"], "CONCERNS")
            self.assertEqual(observation["status"], "unmet")

    def test_pre_pr_v1_binding_blocks_exception_before_any_write(self):
        from p_ases.execution import ExecutionBinding, read_binding, write_binding
        from p_ases.owner_recovery import plan_exception
        from p_ases.work import execution_binding_path

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            github = LiveEpochGitHub()
            binding = ExecutionBinding(
                REPOSITORY, ISSUE, 702, ADC_SHA, "main", "f" * 40, BRANCH,
                str(root.resolve()), "f" * 40,
            ).validate()
            path = execution_binding_path(root, ISSUE)
            write_binding(path, binding)
            self.assertEqual(read_binding(path), binding)
            adc = SimpleNamespace(pointer=SimpleNamespace(state="approved", comment_id=702,
                                                           sha256=ADC_SHA, byte_length=1000),
                                  contract=SimpleNamespace(sha256=ADC_SHA))
            with (
                patch("p_ases.owner_recovery.verify_remote_repository"),
                patch("p_ases.owner_recovery.current_branch", return_value=BRANCH),
                patch("p_ases.owner_recovery.head_sha40", return_value=HEAD),
                patch("p_ases.owner_recovery.remote_branch_sha",
                      side_effect=lambda _root, ref: HEAD if ref == BRANCH else "e" * 40),
                patch.object(github, "pull_requests_all", return_value=[], create=True),
                patch.object(github, "branch", side_effect=lambda ref: {
                    "commit": {"sha": HEAD if ref == BRANCH else "e" * 40}}),
                patch("p_ases.owner_recovery.verify_adc", return_value=adc),
            ):
                with self.assertRaisesRegex(OwnerRecoveryError, "BLOCKED: no verified active execution epoch"):
                    plan_exception(
                        github, root, operation="OWNER_EXCEPTION_CONTINUE", issue_number=ISSUE,
                        pr_number=None, pre_pr_base_ref="main", gates=["verification"],
                        reason="resume before PR", residual_risks=["verification missing"],
                        allowed_paths=[], expires_at="2099-01-01T00:00:00Z",
                        target_phase="verification", output=root / "plan.json",
                    )
            self.assertEqual(github.label_writes, [])
            self.assertEqual(github.comments, [])
            self.assertFalse((root / "plan.json").exists())
            self.assertEqual(read_binding(path), binding)

    def test_pre_pr_exception_is_readable_as_active_epoch(self):
        from p_ases.owner_authorization import _decision_body_v4
        from p_ases.owner_recovery import plan_exception

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            github = LiveEpochGitHub()
            adc = install_live_epoch(root, github)
            with contextlib.ExitStack() as stack:
                for item in (
                    patch("p_ases.owner_recovery.verify_remote_repository"),
                    patch("p_ases.owner_recovery.current_branch", return_value=BRANCH),
                    patch("p_ases.owner_recovery.head_sha40", return_value=HEAD),
                    patch("p_ases.owner_recovery.remote_branch_sha",
                          side_effect=lambda _root, ref: HEAD if ref == BRANCH else "f"*40),
                    patch.object(github, "pull_requests_all", return_value=[], create=True),
                    patch.object(github, "branch", side_effect=lambda ref: {
                        "commit": {"sha": HEAD if ref == BRANCH else "f"*40}}),
                    patch("p_ases.owner_recovery.verify_adc", return_value=adc),
                    patch("p_ases.current_epoch.verify_adc", return_value=adc),
                    patch("p_ases.current_epoch.current_branch", return_value=BRANCH),
                    patch("p_ases.current_epoch.head_sha40", return_value=HEAD),
                    patch("p_ases.current_epoch.is_ancestor", return_value=True),
                    patch("p_ases.owner_recovery._exception_gate_observations",
                          return_value={"verification": {"status": "missing", "provenance": "fixture"}}),
                    patch("p_ases.owner_authorization.worktree_clean", return_value=True),
                    patch("p_ases.owner_authorization.head_sha40", return_value=HEAD),
                    patch("p_ases.owner_recovery.worktree_clean", return_value=True),
                ):
                    stack.enter_context(item)
                plan = plan_exception(
                    github, root, operation="OWNER_EXCEPTION_CONTINUE", issue_number=ISSUE, pr_number=None,
                    pre_pr_base_ref="main", gates=["verification"], reason="resume before PR",
                    residual_risks=["verification missing"], allowed_paths=[], expires_at="2099-01-01T00:00:00Z",
                    target_phase="verification", output=root / "plan.json",
                )
                decision = github.create_issue_comment(ISSUE, _decision_body_v4(plan, None))
                result = apply_exception(github, root, plan, approval_comment_id=decision["id"])
                active = read_current_epoch(github, root, ISSUE)
                self.assertEqual(active.applied_comment_id, result["applied_comment_id"])
                self.assertEqual(apply_exception(github, root, plan, approval_comment_id=decision["id"])["status"], "NOOP")
                self.assertEqual(len(github.label_writes), 1)
                self.assertLess(decision["id"], result["intent_comment_id"])
                from p_ases.work import ensure_epoch_pull_request, read_pr_binding_history
                from p_ases.phase_evidence import _verify_frozen_binding

                def create_pr(*, title, body, head_ref, base_ref):
                    github.pr.update(title=title, body=body)
                    github.pr["base"].update(ref=base_ref, sha="f" * 40, repo={"full_name": REPOSITORY})
                    github.pr["head"].update(ref=head_ref, repo={"full_name": REPOSITORY})
                    return {"number": PR}

                for item in (
                    patch("p_ases.work.worktree_clean", return_value=True),
                    patch("p_ases.work.current_branch", return_value=BRANCH),
                    patch("p_ases.work.head_sha40", return_value=HEAD),
                    patch("p_ases.work.remote_branch_sha",
                          side_effect=lambda _root, ref: HEAD if ref == BRANCH else "f" * 40),
                    patch("p_ases.work.is_ancestor", return_value=True),
                    patch("p_ases.phase_evidence.is_ancestor", return_value=True),
                    patch.object(github, "pull_requests_for_refs", return_value=[], create=True),
                    patch.object(github, "create_pull_request", side_effect=create_pr, create=True),
                ):
                    stack.enter_context(item)
                ensured = ensure_epoch_pull_request(
                    root, github, repository=REPOSITORY, issue_number=ISSUE, execution_epoch=active,
                    branch_ref=BRANCH, base_ref="main", title="Issue work", body=f"Refs #{ISSUE}\n",
                )
                self.assertEqual(read_pr_binding_history(root, ISSUE, github=github)[-1][1], ensured.binding)
                _verify_frozen_binding(github, root, ISSUE, adc, BRANCH, HEAD)

    def test_exception_plan_is_exact_and_keeps_quality_status_separate(self):
        with tempfile.TemporaryDirectory() as directory:
            plan = make_exception_plan(Path(directory))
        details = plan["details"]
        self.assertEqual(plan["operation"], "OWNER_EXCEPTION_CONTINUE")
        self.assertEqual(details["target_phase"], "verification")
        self.assertEqual(details["gates"]["verification"]["status"], "missing")
        self.assertEqual(details["exception_status"], "EXCEPTION_CONTINUED")
        self.assertEqual(details["quality_status"], "NOT_RUN")
        self.assertEqual(details["max_uses"], 1)
        self.assertEqual(details["facts"]["local_head_sha40"], plan["pr_head_sha40"])
        self.assertEqual(details["facts"]["adc"]["status"], "approved")

    def test_exception_plan_accepts_passing_gate_but_rejects_backward_phase(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            facts = snapshot()
            with patch("p_ases.owner_recovery._snapshot", return_value=facts), \
                    patch("p_ases.owner_recovery._exception_gate_observations",
                          return_value={"verification": {"status": "verified", "provenance": "test"}}):
                details, _, _ = build_exception_details(
                    SimpleNamespace(repo=REPOSITORY), root, operation="OWNER_EXCEPTION_CONTINUE",
                    issue_number=ISSUE, pr_number=PR, gates=["verification"],
                    reason="plan", residual_risks=["risk"], allowed_paths=[],
                    expires_at="2099-01-01T00:00:00Z", target_phase="verification",
                )
                self.assertEqual(details["gates"]["verification"]["status"], "verified")
                self.assertEqual(details["quality_status"], "NOT_RUN")
            with patch("p_ases.owner_recovery._snapshot", return_value=facts), \
                    patch("p_ases.owner_recovery._exception_gate_observations",
                          return_value={"verification": {"status": "missing", "provenance": "test"}}):
                with self.assertRaisesRegex(OwnerRecoveryError, "current or a later"):
                    build_exception_details(
                        SimpleNamespace(repo=REPOSITORY), root, operation="OWNER_EXCEPTION_CONTINUE",
                        issue_number=ISSUE, pr_number=PR, gates=["verification"],
                        reason="skip", residual_risks=["risk"], allowed_paths=[],
                        expires_at="2099-01-01T00:00:00Z", target_phase="requirements",
                    )

    def test_exception_plan_can_observe_no_gates(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch("p_ases.owner_recovery._snapshot", return_value=snapshot()):
            details, _, _ = build_exception_details(
                SimpleNamespace(repo=REPOSITORY), Path(directory), operation="OWNER_EXCEPTION_CONTINUE",
                issue_number=ISSUE, pr_number=PR, gates=[], reason="plan",
                residual_risks=["risk"], allowed_paths=[], expires_at="2099-01-01T00:00:00Z",
                target_phase="verification",
            )
            self.assertEqual(details["gates"], {})
            self.assertEqual(details["quality_status"], "NOT_RUN")

    def test_exception_path_scope_checks_each_commit_including_reverted_paths(self):
        from p_ases.current_epoch import CurrentEpochError, _verify_exception_paths

        start, first, end = "a" * 40, "b" * 40, "c" * 40
        with patch("p_ases.current_epoch.head_sha40", return_value=end), \
                patch("p_ases.current_epoch.is_ancestor", return_value=True), \
                patch("p_ases.current_epoch.run_git", return_value=f"{first}\n{end}"), \
                patch("p_ases.current_epoch.commit_parents_sha40", side_effect=[(start,), (first,)]), \
                patch("p_ases.current_epoch._exception_commit_paths", side_effect=[{"outside.py"}, set()]):
            with self.assertRaisesRegex(CurrentEpochError, "outside.py"):
                _verify_exception_paths(Path("."), start, ["allowed.py"])
        with patch("p_ases.current_epoch.head_sha40", return_value=end), \
                patch("p_ases.current_epoch.is_ancestor", return_value=True), \
                patch("p_ases.current_epoch.run_git", return_value=first), \
                patch("p_ases.current_epoch.commit_parents_sha40", return_value=(start, "d" * 40)):
            with self.assertRaisesRegex(CurrentEpochError, "merge"):
                _verify_exception_paths(Path("."), start, ["allowed.py"])

    def test_later_completion_does_not_remove_continuation_path_scope(self):
        from p_ases.current_epoch import _verify_latest_exception_paths

        records = [(10, {"exception_status": "EXCEPTION_CONTINUED", "pr_head_sha40": HEAD,
                         "allowed_paths": ["allowed.py"]}, "a"),
                   (20, {"exception_status": "EXCEPTION_COMPLETED"}, "b")]
        with patch("p_ases.current_epoch._verify_exception_paths") as verify:
            _verify_latest_exception_paths(Path("."), records)
            verify.assert_called_once_with(Path("."), HEAD, ["allowed.py"])

    def test_exception_scope_checks_both_sides_of_a_rename(self):
        from p_ases.current_epoch import CurrentEpochError, _exception_commit_paths, _verify_exception_paths
        from p_ases.git import head_sha40, run_git

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            run_git(root, "init")
            run_git(root, "config", "user.name", "Test")
            run_git(root, "config", "user.email", "test@example.invalid")
            (root / "outside.py").write_text("unchanged content\n", encoding="utf-8")
            run_git(root, "add", "outside.py")
            run_git(root, "commit", "-m", "initial")
            start = head_sha40(root)
            (root / "outside.py").rename(root / "allowed.py")
            run_git(root, "add", "-A")
            run_git(root, "commit", "-m", "rename")
            end = head_sha40(root)
            self.assertEqual(_exception_commit_paths(root, start, end), {"outside.py", "allowed.py"})
            with self.assertRaisesRegex(CurrentEpochError, "outside.py"):
                _verify_exception_paths(root, start, ["allowed.py"])

    def test_exception_completion_records_disposition_without_phase_transition(self):
        with tempfile.TemporaryDirectory() as directory:
            plan = make_exception_plan(
                Path(directory), operation="OWNER_EXCEPTION_COMPLETE", target_phase=None,
            )
        details = plan["details"]
        self.assertEqual(details["exception_status"], "EXCEPTION_COMPLETED")
        self.assertIsNone(details["target_phase"])
        self.assertEqual(details["labels_after"], details["labels_before"])
        self.assertEqual(details["pr_disposition"], "no_merge")
        self.assertEqual(details["quality_status"], "NOT_RUN")

    def test_exception_completion_requires_explicit_merge_or_no_merge_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            plan = make_exception_plan(
                Path(directory), operation="OWNER_EXCEPTION_COMPLETE", target_phase=None,
                pr_disposition="merge",
            )
        self.assertEqual(plan["details"]["pr_disposition"], "merge")
        with tempfile.TemporaryDirectory() as directory:
            facts = snapshot()
            with patch("p_ases.owner_recovery._snapshot", return_value=facts), \
                    patch("p_ases.owner_recovery._exception_gate_observations",
                          return_value={"verification": {"status": "missing", "provenance": "test"}}):
                with self.assertRaisesRegex(OwnerRecoveryError, "select merge/no_merge"):
                    build_exception_details(
                        SimpleNamespace(repo=REPOSITORY), Path(directory), operation="OWNER_EXCEPTION_COMPLETE",
                        issue_number=ISSUE, pr_number=PR, gates=["verification"],
                        reason="complete without an ambiguous merge choice", residual_risks=["risk"],
                        allowed_paths=[], expires_at="2099-01-01T00:00:00Z", target_phase=None,
                        pr_disposition="maybe", follow_up="track in the next Issue",
                    )

    def test_exception_merge_scope_requires_a_paired_owner_completion_receipt(self):
        github = LiveEpochGitHub()
        created_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        operation_id = "f" * 64
        intent = {
            "schema": EXCEPTION_INTENT_SCHEMA, "operation": "OWNER_EXCEPTION_COMPLETE",
            "operation_id": operation_id, "plan_sha256": "a" * 64,
            "scope_sha256": "b" * 64, "approval_scope_sha256": "c" * 64,
            "repository": REPOSITORY, "repository_id": REPOSITORY_ID,
            "issue_number": ISSUE, "issue_id": 6135294757,
            "pr_number": PR, "pr_database_id": 5315430905,
            "pr_base_ref": "main", "pr_base_sha40": "e" * 40,
            "pr_association": "deferred_close", "pr_head_sha40": HEAD,
            "branch_ref": BRANCH, "active_epoch_id": EPOCH_ID,
            "active_epoch_sha256": EPOCH_SHA, "adc_comment_id": 702,
            "adc_sha256": ADC_SHA, "from_phase": "execution", "to_phase": None,
            "labels_before": LABELS_BEFORE, "labels_after": LABELS_BEFORE,
            "gates": {"verification": {"status": "missing", "provenance": "independent test"},
                      "acceptance": {"status": "verified", "provenance": "independent test"}},
            "reason": "complete with a recorded exception",
            "residual_risks": ["検証の結果がまだない。"],
            "allowed_paths": ["runtime/p_ases/owner_recovery.py"],
            "pr_disposition": "merge", "follow_up": "次の Issue で検証を続ける。",
            "expires_at": "2099-01-01T00:00:00Z", "exception_status": "EXCEPTION_COMPLETED",
            "prohibited_operations": ["PR_MERGE", "RULESET_PLAN_APPLY", "ADMIN_AUTH",
                                      "SETUP_PR_MERGE", "ACTIVATION_V2", "ISSUE_CLOSE",
                                      "RELEASE", "TAG_PUSH"],
            "owner_decision_comment_id": 800, "quality_status": "NOT_RUN", "created_at": created_at,
        }
        intent_body = _record_body(EXCEPTION_INTENT_SCHEMA, intent)
        intent_comment = github.create_issue_comment(ISSUE, intent_body)
        applied = {
            **{key: value for key, value in intent.items()
               if key not in {"schema", "created_at", "quality_status"}},
            "schema": EXCEPTION_APPLIED_SCHEMA,
            "intent_comment_id": intent_comment["id"],
            "intent_body_sha256": _sha(intent_body.encode("utf-8")),
            "exception_status": "EXCEPTION_COMPLETED", "quality_status": "NOT_RUN",
            "created_at": created_at, "applied_at": created_at,
        }
        applied_body = _record_body(EXCEPTION_APPLIED_SCHEMA, applied)
        applied_comment = github.create_issue_comment(ISSUE, applied_body)
        deferred = {
            "target_issue_number": ISSUE, "association_mode": "deferred_close",
            "pr_body_sha256": "1" * 64, "pr_title_sha256": "2" * 64,
            "pr_commits_sha256": "3" * 64, "closing_issue_numbers": [],
            "issue_auto_close_link": False, "merge_commit_title": f"Merge PR #{PR} at {HEAD[:12]}",
            "merge_commit_message": "Implementation delivered. Issue remains open.",
        }
        with patch("p_ases.current_epoch._verify_exception_owner_decision"), \
                patch("p_ases.owner_authorization.deferred_merge_details", return_value=deferred):
            details = exception_merge_details(
                github, issue_number=ISSUE, pr_number=PR, pr_head_sha40=HEAD,
                completion_comment_id=applied_comment["id"],
            )
        self.assertEqual(details["schema"], "PASES_OWNER_EXCEPTION_MERGE_SCOPE_V1")
        self.assertEqual(details["exception_applied_comment_id"], applied_comment["id"])
        self.assertEqual(details["unmet_gates"], {"verification": intent["gates"]["verification"]})
        self.assertEqual(details["residual_risks"], intent["residual_risks"])
        self.assertFalse(details["closing_issue_numbers"])
        # Planning and both later checks must hash non-ASCII exception text identically.
        from p_ases.cli import _owner_authorization_plan_command, _validate_owner_authorization_source
        with tempfile.TemporaryDirectory() as directory, \
                patch("p_ases.owner_recovery.exception_merge_details", return_value=details), \
                patch("p_ases.cli._owner_merge_gate", return_value={}), patch("p_ases.cli._json"), \
                patch("p_ases.owner_authorization._check_identity"), \
                patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                patch("p_ases.owner_authorization.head_sha40", return_value=HEAD):
            root = Path(directory)
            args = SimpleNamespace(
                operation="PR_MERGE", pr=PR, head=HEAD, target_issue=ISSUE, subject_file=None,
                ruleset_plan=None, exception_completion_id=applied_comment["id"], output=root / "merge.json",
            )
            with patch.object(github, "pull_request", return_value={"body": f"Refs #{ISSUE}"}):
                self.assertEqual(0, _owner_authorization_plan_command(args, REPOSITORY, root, github))
            planned = json.loads(args.output.read_text(encoding="utf-8"))
            self.assertEqual(details, _validate_owner_authorization_source(args, planned, REPOSITORY, github))
        plan = {"schema": PLAN_SCHEMA, "repository": REPOSITORY, "repository_id": REPOSITORY_ID,
                "owner_id": OWNER_ID, "issue_number": ISSUE, "target_issue_number": ISSUE,
                "operation": "PR_MERGE", "subject_sha256": "1" * 64,
                "pr_number": PR, "pr_head_sha40": HEAD, "source_head_sha40": HEAD, "details": details}
        plan["approval_scope_sha256"] = _approval_scope_sha256(plan)
        plan["plan_sha256"] = hashlib.sha256(_canonical(plan)).hexdigest()
        self.assertEqual(_validate_plan(plan)["details"]["unmet_gates"], details["unmet_gates"])

        intent["pr_disposition"] = "no_merge"
        no_merge_body = _record_body(EXCEPTION_INTENT_SCHEMA, intent)
        self.assertNotEqual(no_merge_body, intent_body)

    def test_both_chat_entries_refuse_an_exception_without_a_github_request(self):
        from p_ases.cli import execute_chat_confirmed_authorization
        from p_ases.owner_authorization import (
            OwnerAuthorizationError, authorize_chat_confirmed_plan, capture_direct_chat_confirmation,
            write_authorization_plan,
        )

        for operation, target in (("OWNER_EXCEPTION_CONTINUE", "verification"), ("OWNER_EXCEPTION_COMPLETE", None)):
            with self.subTest(operation=operation), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                plan = make_exception_plan(root, operation=operation, target_phase=target)
                grant = capture_direct_chat_confirmation(
                    plan, response="承認する", user_role="user", same_conversation=True)
                path = root / "plan.json"
                write_authorization_plan(path, plan)
                for repository in (REPOSITORY, "owner/consumer"):
                    github = Mock(spec=["repo"], repo=repository)  # Any request raises AttributeError.
                    with self.assertRaisesRegex(OwnerAuthorizationError, "chat-only approval"):
                        authorize_chat_confirmed_plan(
                            github, root, plan, grant, source_validator=lambda: plan["details"])
                    with self.assertRaisesRegex(OwnerAuthorizationError, "chat-only approval"):
                        execute_chat_confirmed_authorization(
                            SimpleNamespace(plan=path, subject_file=None), repository, root, github, grant)

    def chat_exception(self, github, plan):
        """Add the chat-only decision that an earlier runtime wrote."""
        from p_ases.owner_authorization import _decision_body_v4

        body = _decision_body_v4(plan, None)
        self.assertIn("operator_reported_cli_v1", body)
        return github.create_issue_comment(ISSUE, body.replace("operator_reported_cli_v1", "operator_reported_chat_v1"))

    def test_a_chat_only_exception_decision_is_history_and_not_an_authority(self):
        from p_ases.owner_authorization import _decision_body_v4
        from p_ases.owner_consent import (
            OwnerDecisionError, read_verified_owner_decision, verify_owner_decision_history_tail,
        )

        def read(plan):
            return read_verified_owner_decision(
                github, issue_number=ISSUE, owner_id=OWNER_ID, operation=plan["operation"],
                subject_sha256=plan["subject_sha256"], expected_pr_number=PR, expected_pr_head_sha40=HEAD,
                expected_plan_sha256=plan["plan_sha256"], repository_id=REPOSITORY_ID,
                expected_approval_scope_sha256=plan["approval_scope_sha256"],
                expected_schema="PASES_OWNER_DECISION_V4")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            github = LiveEpochGitHub()
            plan = make_exception_plan(root)
            row = self.chat_exception(github, plan)
            with self.assertRaisesRegex(OwnerDecisionError, "chat-only approval"):
                read(plan)
            # An application stops before a comment or a label changes.
            before = [dict(item) for item in github.comments]
            with patch("p_ases.owner_recovery._snapshot", return_value=dict(plan["details"]["facts"])), \
                    patch("p_ases.owner_recovery._exception_gate_observations",
                          return_value=plan["details"]["gates"]), \
                    patch("p_ases.owner_recovery.worktree_clean", return_value=True), \
                    self.assertRaisesRegex(OwnerRecoveryError, "chat-only approval"):
                apply_exception(github, root, plan, approval_comment_id=row["id"])
            self.assertEqual((github.comments, github.label_writes), (before, []))
            # The history stays readable, and a new plan with an ordinary approval is accepted.
            renewed = make_exception_plan(root, operation="OWNER_EXCEPTION_COMPLETE", target_phase=None)
            new_row = github.create_issue_comment(ISSUE, _decision_body_v4(renewed, row["id"]))
            history = verify_owner_decision_history_tail(github.comments, REPOSITORY, ISSUE, OWNER_ID)
            self.assertEqual([item.evidence_channel for _id, item in history],
                             ["operator_reported_chat_v1", "operator_reported_cli_v1"])
            self.assertEqual(read(renewed).comment_id, new_row["id"])

    def test_exception_apply_is_write_once_and_exact_retry_is_noop(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            github = LiveEpochGitHub()
            plan = make_exception_plan(root)
            facts = plan["details"]["facts"]

            def live_snapshot(*_args, **_kwargs):
                result = dict(facts)
                labels = list(github.labels)
                result["issue_labels"] = labels
                result["phase"] = next(label.removeprefix("phase:")
                                        for label in labels if label.startswith("phase:"))
                applied = [row for row in github.comments
                           if row["body"].startswith(f"<!-- {EXCEPTION_APPLIED_SCHEMA}\n")]
                if applied:
                    result["epoch"] = {**facts["epoch"], "active_phase_record_comment_id": applied[-1]["id"],
                                       "active_phase_record_sha256": _sha(applied[-1]["body"].encode("utf-8"))}
                return result

            patches = (
                patch("p_ases.owner_recovery._snapshot", side_effect=live_snapshot),
                patch("p_ases.owner_recovery._exception_gate_observations",
                      return_value=plan["details"]["gates"]),
                patch("p_ases.owner_recovery.worktree_clean", return_value=True),
                patch("p_ases.owner_recovery.read_verified_owner_decision",
                      return_value=SimpleNamespace(comment_id=900)),
            )
            with contextlib.ExitStack() as stack:
                for item in patches:
                    stack.enter_context(item)
                first = apply_exception(github, root, plan, approval_comment_id=900)
                second = apply_exception(github, root, plan, approval_comment_id=900)

        self.assertEqual(first["status"], "EXCEPTION_CONTINUED")
        self.assertEqual(first["quality_status"], "NOT_RUN")
        self.assertEqual(second["status"], "NOOP")
        self.assertEqual(len(github.label_writes), 1)
        self.assertEqual(github.labels, plan["details"]["labels_after"])
        self.assertEqual(sum(row["body"].startswith("<!-- PASES_OWNER_EXCEPTION_")
                             for row in github.comments), 2)

    def test_exception_applied_is_the_new_active_epoch_without_quality_pass(self):
        self.check_applied_exception("operator_reported_cli_v1")

    def test_an_applied_chat_only_exception_stays_valid_history(self):
        self.check_applied_exception("operator_reported_chat_v1")

    def check_applied_exception(self, channel):
        from p_ases.owner_authorization import _decision_body_v4
        from p_ases.owner_consent import read_verified_owner_decision

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            github = LiveEpochGitHub()
            adc = install_live_epoch(root, github)
            live_patches = (
                patch("p_ases.owner_recovery.verify_remote_repository"),
                patch("p_ases.owner_recovery.current_branch", return_value=BRANCH),
                patch("p_ases.owner_recovery.head_sha40", return_value=HEAD),
                patch("p_ases.owner_recovery.remote_branch_sha", return_value=HEAD),
                patch("p_ases.owner_recovery.verify_adc", return_value=adc),
                patch("p_ases.current_epoch.current_branch", return_value=BRANCH),
                patch("p_ases.current_epoch.head_sha40", return_value=HEAD),
                patch("p_ases.current_epoch.is_ancestor", return_value=True),
                patch("p_ases.current_epoch.verify_adc", return_value=adc),
            )
            with contextlib.ExitStack() as stack:
                for item in live_patches:
                    stack.enter_context(item)
                facts = _snapshot(github, root, ISSUE, PR)
                plan = make_exception_plan(root, facts=facts)
                owner_body = _decision_body_v4(plan, None)
                decision_row = github.create_issue_comment(
                    ISSUE, owner_body.replace("operator_reported_cli_v1", channel))
                stack.enter_context(patch("p_ases.owner_recovery.worktree_clean", return_value=True))
                stack.enter_context(patch(
                    "p_ases.owner_recovery._exception_gate_observations",
                    return_value=plan["details"]["gates"],
                ))
                stack.enter_context(patch(
                    "p_ases.owner_recovery.read_verified_owner_decision",
                    return_value=SimpleNamespace(comment_id=decision_row["id"]),
                ))
                from p_ases.owner_recovery import _set_stage

                def crash_after_label_write(path, state, stage, *, root):
                    if stage == "labels-readback":
                        raise RuntimeError("simulated crash after label write")
                    return _set_stage(path, state, stage, root=root)

                with patch("p_ases.owner_recovery._set_stage", side_effect=crash_after_label_write):
                    with self.assertRaisesRegex(RuntimeError, "simulated crash"):
                        apply_exception(github, root, plan, approval_comment_id=decision_row["id"])
                if channel == "operator_reported_chat_v1":
                    # The Intent exists and the Applied record does not. This decision cannot continue it.
                    self.assertTrue(github.comments[-1]["body"].startswith(f"<!-- {EXCEPTION_INTENT_SCHEMA}\n"))
                    before = ([dict(item) for item in github.comments], list(github.label_writes))
                    with patch("p_ases.owner_recovery.read_verified_owner_decision", read_verified_owner_decision), \
                            self.assertRaisesRegex(OwnerRecoveryError, "chat-only approval"):
                        apply_exception(github, root, plan, approval_comment_id=decision_row["id"])
                    self.assertEqual((github.comments, github.label_writes), before)
                result = apply_exception(github, root, plan, approval_comment_id=decision_row["id"])
                retry = apply_exception(github, root, plan, approval_comment_id=decision_row["id"])
                active = read_current_epoch(github, root, ISSUE)
                self.assertEqual(retry["status"], "NOOP")
                # The real reader decides whether the same decision authorizes the command again.
                written = len(github.comments)
                with patch("p_ases.owner_recovery.read_verified_owner_decision", read_verified_owner_decision):
                    if channel == "operator_reported_chat_v1":
                        with self.assertRaisesRegex(OwnerRecoveryError, "chat-only approval"):
                            apply_exception(github, root, plan, approval_comment_id=decision_row["id"])
                    else:
                        self.assertEqual(
                            apply_exception(github, root, plan, approval_comment_id=decision_row["id"])["status"],
                            "NOOP")
                self.assertEqual((len(github.comments), len(github.label_writes)), (written, 1))
                self.assertEqual(len(github.label_writes), 1)
                # The Owner may approve long after planning. The records carry their own
                # publication time, and a resumed operation keeps its first Intent.
                records = [(row, json.loads(row["body"].splitlines()[1])) for row in github.comments
                           if row["body"].startswith("<!-- PASES_OWNER_EXCEPTION")]
                self.assertEqual([EXCEPTION_INTENT_SCHEMA, EXCEPTION_APPLIED_SCHEMA],
                                 [payload["schema"] for _row, payload in records])
                self.assertEqual("2026-12-04T00:00:00Z", plan["details"]["created_at"])
                self.assertNotEqual(plan["details"]["created_at"], records[0][1]["created_at"])
                self.assertEqual(records[0][1]["created_at"], records[1][1]["created_at"])
                from p_ases.current_epoch import CurrentEpochError
                advanced_head = "9" * 40
                github.pr["head"]["sha"] = advanced_head
                binding = SimpleNamespace(repository=REPOSITORY, issue_number=ISSUE, pr_number=PR,
                                          branch_ref=BRANCH, current_base_sha40=None,
                                          base_sha40="e"*40, pr_head_sha40=HEAD)
                with patch("p_ases.current_epoch.head_sha40", return_value=advanced_head), \
                        patch.object(github, "branch", return_value={"commit": {"sha": advanced_head}}), \
                        patch("p_ases.current_epoch.run_git", return_value=advanced_head), \
                        patch("p_ases.current_epoch.commit_parents_sha40", return_value=(HEAD,)), \
                        patch("p_ases.current_epoch._exception_commit_paths",
                              return_value={"runtime/p_ases/owner_recovery.py"}), \
                        patch("p_ases.work._read_pr_binding_history", return_value=[(root, binding)]):
                    advanced = read_current_epoch(github, root, ISSUE)
                    self.assertEqual(advanced.applied_comment_id, result["applied_comment_id"])
                    github.pr["base"]["sha"] = "8"*40
                    with self.assertRaisesRegex(CurrentEpochError, "verified PRBinding proof"):
                        read_current_epoch(github, root, ISSUE)
                    binding.current_base_sha40 = "8"*40
                    self.assertEqual(read_current_epoch(github, root, ISSUE).applied_comment_id,
                                     result["applied_comment_id"])
                    github.pr["base"]["sha"] = "e"*40
                    with patch("p_ases.current_epoch.is_ancestor",
                               side_effect=lambda _root, old, _new: old != HEAD):
                        from p_ases.current_epoch import CurrentEpochError
                        with self.assertRaisesRegex(CurrentEpochError, "not an ancestor"):
                            read_current_epoch(github, root, ISSUE)
                github.pr["head"]["sha"] = HEAD

        self.assertEqual(result["status"], "EXCEPTION_CONTINUED")
        self.assertEqual(result["quality_status"], "NOT_RUN")
        self.assertEqual(active.epoch_id, EPOCH_ID)
        self.assertEqual(active.applied_comment_id, result["applied_comment_id"])
        self.assertEqual(github.labels, plan["details"]["labels_after"])
        self.assertEqual(sum(row["body"].startswith(f"<!-- {EXCEPTION_INTENT_SCHEMA}\n")
                             for row in github.comments), 1)
        self.assertEqual(sum(row["body"].startswith(f"<!-- {EXCEPTION_APPLIED_SCHEMA}\n")
                             for row in github.comments), 1)

    def test_adc_pointer_body_mismatch_is_detected_by_real_adc_reader(self):
        payload = adc_bytes(repository=REPOSITORY, issue=ISSUE)
        github = ADCFakeGitHub(REPOSITORY, ISSUE)
        pointer = publish_adc(
            github, ISSUE, payload, state="approved", explicitly_approved=True,
        )
        github.comments[pointer.comment_id]["body"] = payload.decode("utf-8") + "\nmutated"

        with self.assertRaisesRegex(ADCError, "pointer SHA-256 or byte length does not match"):
            verify_adc(github, ISSUE)

    def test_operation_lock_rejects_a_concurrent_apply_for_the_same_operation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            operation_id = "a" * 64
            with _operation_lock(root, ISSUE, operation_id):
                with self.assertRaisesRegex(OwnerRecoveryError, "already running"):
                    with _operation_lock(root, ISSUE, operation_id):
                        self.fail("a second writer acquired the same Recovery operation lock")

    def test_state_and_operation_lock_work_without_fchmod(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            operation_id = "a" * 64
            path = _state_path(root, ISSUE, operation_id)
            state = {
                "schema": "PASES_OWNER_RECOVERY_LOCAL_STATE_V1",
                "operation_id": operation_id,
                "plan_sha256": "b" * 64,
                "stage": "ready",
            }
            with patch("p_ases.owner_recovery.os.fchmod", None, create=True):
                _write_state(path, state, root=root)
                self.assertEqual(_read_state(path, operation_id, root=root), state)
                with _operation_lock(root, ISSUE, operation_id):
                    self.assertTrue(path.with_suffix(".lock").is_file())

    def test_local_state_rejects_symlinked_ancestor_before_read_or_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            outside = Path(temporary) / "outside"
            (root / ".p_ases" / "state").mkdir(parents=True)
            outside.mkdir()
            (root / ".p_ases" / "state" / str(ISSUE)).symlink_to(
                outside, target_is_directory=True,
            )
            path = _state_path(root, ISSUE, "a" * 64)
            state = {
                "schema": "PASES_OWNER_RECOVERY_LOCAL_STATE_V1",
                "operation_id": "a" * 64,
                "plan_sha256": "b" * 64,
                "stage": "ready",
            }
            with self.assertRaisesRegex(OwnerRecoveryError, "cannot contain a symlink"):
                _write_state(path, state, root=root)
            with self.assertRaisesRegex(OwnerRecoveryError, "cannot contain a symlink"):
                _read_state(path, "a" * 64, root=root)
            self.assertFalse((outside / "owner-recovery").exists())

    def test_snapshot_reads_remote_branch_ref_without_remote_prefix(self):
        root = Path(".")
        issue = {
            "number": ISSUE, "state": "open", "pull_request": None,
            "repository_url": f"https://api.github.com/repos/{REPOSITORY}",
            "id": 6135294757,
            "sub_issues_summary": {"total": 0},
            "labels": [{"name": "enhancement"}, {"name": "phase:execution"}],
        }
        pr = {
            "id": 5315430905, "number": PR, "state": "open", "draft": False,
            "head": {"ref": BRANCH, "sha": HEAD, "repo": {"full_name": REPOSITORY}},
            "base": {"ref": "main", "sha": "e" * 40, "repo": {"full_name": REPOSITORY}},
            "body": "Refs #71",
        }
        github = SimpleNamespace(
            repo=REPOSITORY,
            repository_metadata=lambda: {
                "full_name": REPOSITORY, "id": REPOSITORY_ID,
                "owner": {"type": "User", "id": OWNER_ID},
            },
            issue=lambda _number: issue,
            pull_request=lambda _number: pr,
        )
        with patch("p_ases.owner_recovery.verify_remote_repository"), \
             patch("p_ases.owner_recovery.current_branch", return_value=BRANCH), \
             patch("p_ases.owner_recovery.head_sha40", return_value=HEAD), \
             patch("p_ases.owner_recovery.remote_branch_sha", return_value=HEAD) as remote_ref, \
             patch("p_ases.owner_recovery.verify_adc",
                   side_effect=ADCError("current ADC pointer/body SHA mismatch")), \
             patch("p_ases.owner_recovery.read_current_epoch", side_effect=ValueError("not read in this test")):
            result = _snapshot(github, root, ISSUE, PR)
            for children in (2, None):
                issue["sub_issues_summary"] = {"total": children}
                with self.subTest(children=children), self.assertRaisesRegex(
                        OwnerRecoveryError, "ordinary single or child|kind is undecided"):
                    _snapshot(github, root, ISSUE, PR)
        remote_ref.assert_called_once_with(root, BRANCH)
        self.assertEqual(result["remote_head_sha40"], HEAD)
        self.assertEqual(result["adc"], {
            "status": "UNAVAILABLE", "reason": "current ADC pointer/body SHA mismatch",
        })
        self.assertEqual(result["epoch"]["status"], "UNAVAILABLE")

    def test_adc_pointer_body_mismatch_plan_is_readable_but_apply_fails_before_any_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = LiveEpochGitHub()
            github.labels = ["enhancement", "kind:single", "phase:verification"]
            install_live_epoch(root, github)
            adc_error = ADCError("ADC pointer SHA-256 or byte length does not match the named comment")
            with patch("p_ases.owner_recovery.verify_remote_repository"), \
                 patch("p_ases.owner_recovery.current_branch", return_value=BRANCH), \
                 patch("p_ases.owner_recovery.head_sha40", return_value=HEAD), \
                 patch("p_ases.owner_recovery.remote_branch_sha", return_value=HEAD), \
                 patch("p_ases.owner_recovery.verify_adc", side_effect=adc_error), \
                 patch("p_ases.current_epoch.verify_adc", side_effect=adc_error):
                unavailable = _snapshot(github, root, ISSUE, PR)
            plan = make_plan(root, target_phase="execution", facts=unavailable)
            self.assertEqual(plan["details"]["facts"]["adc"]["status"], "UNAVAILABLE")
            self.assertEqual(plan["details"]["facts"]["epoch"]["status"], "UNAVAILABLE")
            self.assertEqual(plan["details"]["facts"]["phase"], "verification")
            self.assertEqual(plan["details"]["target_phase"], "execution")
            before_comments = list(github.comments)

            with patch("p_ases.owner_recovery.verify_remote_repository"), \
                 patch("p_ases.owner_recovery.current_branch", return_value=BRANCH), \
                 patch("p_ases.owner_recovery.head_sha40", return_value=HEAD), \
                 patch("p_ases.owner_recovery.remote_branch_sha", return_value=HEAD), \
                 patch("p_ases.owner_recovery.verify_adc", side_effect=adc_error), \
                 patch("p_ases.owner_recovery.worktree_clean", return_value=True), \
                 patch("p_ases.owner_recovery.read_verified_owner_decision",
                       return_value=SimpleNamespace(comment_id=900)), \
                 patch("p_ases.current_epoch.verify_adc", side_effect=adc_error):
                with self.assertRaisesRegex(OwnerRecoveryError, "active execution epoch is unavailable"):
                    apply_recovery(github, root, plan, approval_comment_id=900)

            self.assertEqual(github.comments, before_comments)
            self.assertEqual(github.label_writes, [])
            recovery_directory = root / ".p_ases" / "state" / str(ISSUE) / "owner-recovery"
            self.assertFalse(any(path.suffix == ".json" for path in recovery_directory.glob("*")))

    @staticmethod
    def operation_id(plan: dict) -> str:
        details = plan["details"]
        return _sha(_payload({
            "schema": "PASES_OWNER_RECOVERY_OPERATION_V1",
            "plan_sha256": plan["plan_sha256"],
            "scope_sha256": details["scope_sha256"],
            "issue_number": plan["target_issue_number"],
            "operation": details["operation"],
        }))

    @staticmethod
    def intent_record(plan: dict, operation_id: str) -> tuple[int, str, dict, dict]:
        facts = plan["details"]["facts"]
        payload = {
            "operation_id": operation_id,
            "plan_sha256": plan["plan_sha256"],
            "scope_sha256": plan["details"]["scope_sha256"],
            "approval_scope_sha256": plan["approval_scope_sha256"],
            "repository": plan["repository"], "repository_id": plan["repository_id"],
            "issue_number": plan["target_issue_number"], "issue_id": facts["issue_id"],
            "pr_number": plan["pr_number"], "pr_database_id": facts["pr"]["pr_database_id"],
            "pr_base_ref": facts["pr"]["pr_base_ref"],
            "pr_base_sha40": facts["pr"]["pr_base_sha40"],
            "pr_association": facts["pr"]["pr_association"],
            "pr_head_sha40": plan["pr_head_sha40"], "branch_ref": facts["branch_ref"],
            "active_epoch_id": facts["epoch"]["id"],
            "active_epoch_sha256": facts["epoch"]["sha256"],
            "adc_comment_id": facts["adc"]["comment_id"], "adc_sha256": facts["adc"]["sha256"],
            "from_phase": facts["phase"], "to_phase": plan["details"]["target_phase"],
            "labels_before": plan["details"]["labels_before"],
            "labels_after": plan["details"]["labels_after"],
            "allowed_paths": plan["details"]["allowed_paths"],
            "blockers": plan["details"]["blockers"],
            "owner_decision_comment_id": 900, "quality_status": "NOT_RUN",
            "created_at": "2026-12-04T00:00:00Z",
        }
        body = "<!-- PASES_OWNER_RECOVERY_INTENT_V1\\n{}\\n-->"
        return 901, INTENT_SCHEMA, payload, {"body": body}

    def test_plan_is_exact_and_separates_recovery_authority_from_quality(self):
        facts = snapshot()
        root = Path(".")
        with patch("p_ases.owner_recovery._snapshot", return_value=facts):
            details, subject, scope = build_recovery_details(
                SimpleNamespace(repo=REPOSITORY), root, issue_number=ISSUE, pr_number=PR,
                target_phase="requirements", allowed_paths=["runtime/p_ases/owner_recovery.py"],
                blockers=["a verified recovery blocker"], expires_at="2099-01-01T00:00:00Z",
                now=datetime(2026, 12, 4, tzinfo=timezone.utc),
            )
            details["scope_sha256"] = scope
            checked = validate_recovery_details(SimpleNamespace(repo=REPOSITORY), root, details)
        self.assertEqual(checked["scope_sha256"], scope)
        self.assertEqual(details["quality_status"], "NOT_RUN")
        self.assertEqual(subject, hashlib.sha256(json.dumps({
            "schema": "PASES_OWNER_RECOVERY_SUBJECT_V1", "repository": REPOSITORY,
            "issue_number": ISSUE, "pr_number": PR, "pr_head_sha40": HEAD,
            "scope_sha256": scope,
        }, sort_keys=True, ensure_ascii=True, separators=(",", ":")).encode()).hexdigest())

    def test_plan_digest_and_phase_path_scope_fail_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            plan = make_plan(Path(temporary))
            validate_recovery_plan(plan)
            altered = dict(plan)
            altered["details"] = dict(plan["details"], target_phase="user-review")
            with self.assertRaises(OwnerRecoveryError):
                validate_recovery_plan(altered)
            with patch("p_ases.owner_recovery._snapshot", return_value=snapshot()):
                with self.assertRaises(OwnerRecoveryError):
                    build_recovery_details(
                        SimpleNamespace(repo=REPOSITORY), Path(temporary), issue_number=ISSUE, pr_number=PR,
                        target_phase="closed", allowed_paths=[], blockers=["blocked"],
                        expires_at="2099-01-01T00:00:00Z",
                    )
                with self.assertRaises(OwnerRecoveryError):
                    build_recovery_details(
                        SimpleNamespace(repo=REPOSITORY), Path(temporary), issue_number=ISSUE, pr_number=PR,
                        target_phase="requirements",
                        allowed_paths=["z.py", "a.py"], blockers=["blocked"],
                        expires_at="2099-01-01T00:00:00Z",
                    )
                for invalid_path in ("C:/outside.py", "C:outside.py"):
                    with self.subTest(invalid_path=invalid_path), self.assertRaises(OwnerRecoveryError):
                        build_recovery_details(
                            SimpleNamespace(repo=REPOSITORY), Path(temporary), issue_number=ISSUE, pr_number=PR,
                            target_phase="requirements", allowed_paths=[invalid_path],
                            blockers=["blocked"], expires_at="2099-01-01T00:00:00Z",
                        )
                with self.assertRaises(OwnerRecoveryError):
                    build_recovery_details(
                        SimpleNamespace(repo=REPOSITORY), Path(temporary), issue_number=ISSUE, pr_number=PR,
                        target_phase="requirements", allowed_paths=[],
                        blockers=["blocked"], expires_at="2099-01-01T00:00:00Z",
                        max_uses=True,
                    )

    def test_recovery_authorization_and_apply_reject_invalid_targets_and_paths_before_writes(self):
        invalid_scopes = (
            {"target_phase": "closed"},
            {"target_phase": "execution"},
            {"allowed_paths": ["../outside.py"]},
            {"allowed_paths": ["/outside.py"]},
            {"allowed_paths": ["runtime\\owner_recovery.py"]},
            {"allowed_paths": ["runtime/./owner_recovery.py"]},
            {"allowed_paths": ["runtime/../owner_recovery.py"]},
            {"allowed_paths": ["C:/outside.py"]},
            {"allowed_paths": ["C:outside.py"]},
            {"allowed_paths": ["runtime/owner_recovery.py", 7]},
            {"allowed_paths": ["z.py", "a.py"]},
            {"allowed_paths": ["runtime/owner_recovery.py", "runtime/owner_recovery.py"]},
        )
        for invalid_scope in invalid_scopes:
            with self.subTest(invalid_scope=invalid_scope), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                plan = _reseal_plan(make_plan(root), **invalid_scope)
                github = FakeGitHub()
                details = plan["details"]
                with patch("p_ases.owner_recovery._snapshot",
                           side_effect=AssertionError("invalid scope must fail before live reads")):
                    with self.assertRaises(OwnerRecoveryError):
                        validate_recovery_details(github, root, details)
                with self.assertRaises(OwnerRecoveryError):
                    validate_recovery_plan(plan)
                with patch("p_ases.owner_recovery.read_verified_owner_decision") as decision:
                    with self.assertRaises(OwnerRecoveryError):
                        apply_recovery(github, root, plan, approval_comment_id=900)
                decision.assert_not_called()
                self.assertEqual(github.comment_writes, [])
                self.assertEqual(github.label_writes, [])


    def test_missing_exact_owner_decision_blocks_before_any_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan = make_plan(root)
            github = FakeGitHub()
            with patch("p_ases.owner_recovery.worktree_clean", return_value=True), \
                 patch("p_ases.owner_recovery.read_verified_owner_decision",
                       side_effect=OwnerDecisionError("no exact decision")):
                with self.assertRaisesRegex(OwnerRecoveryError, "exact OWNER_RECOVERY decision"):
                    apply_recovery(github, root, plan, approval_comment_id=900)
            self.assertEqual(github.label_writes, [])
            operation_id = self.operation_id(plan)
            self.assertFalse(_state_path(root, ISSUE, operation_id).with_suffix(".lock").exists())

    def test_live_subject_drift_blocks_before_comment_or_label_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan = make_plan(root)
            github = FakeGitHub()
            epoch = SimpleNamespace(epoch_id=EPOCH_ID, sha256=EPOCH_SHA)
            drifted = snapshot()
            drifted["local_head_sha40"] = "9" * 40
            with patch("p_ases.owner_recovery.worktree_clean", return_value=True), \
                 patch("p_ases.owner_recovery.read_verified_owner_decision",
                       return_value=SimpleNamespace(comment_id=900)), \
                 patch("p_ases.owner_recovery.read_current_epoch", return_value=epoch), \
                 patch("p_ases.owner_recovery._read_operation_records", return_value=([], 10)), \
                 patch("p_ases.owner_recovery._snapshot", return_value=drifted), \
                 patch("p_ases.owner_recovery._post_once") as post:
                with self.assertRaisesRegex(OwnerRecoveryError, "scope drifted at local_head_sha40"):
                    apply_recovery(github, root, plan, approval_comment_id=900)
            self.assertEqual(post.call_count, 0)
            self.assertEqual(github.comment_writes, [])
            self.assertEqual(github.label_writes, [])

    def test_label_attempt_state_prevents_retry_after_ambiguous_put(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan = make_plan(root)
            operation_id = self.operation_id(plan)
            _write_state(_state_path(root, ISSUE, operation_id), {
                "schema": "PASES_OWNER_RECOVERY_LOCAL_STATE_V1",
                "operation_id": operation_id,
                "plan_sha256": plan["plan_sha256"],
                "stage": "labels-attempted",
            }, root=root)
            github = FakeGitHub()
            intent = self.intent_record(plan, operation_id)
            epoch = SimpleNamespace(epoch_id=EPOCH_ID, sha256=EPOCH_SHA)
            with patch("p_ases.owner_recovery.worktree_clean", return_value=True), \
                 patch("p_ases.owner_recovery.read_verified_owner_decision",
                       return_value=SimpleNamespace(comment_id=900)), \
                 patch("p_ases.owner_recovery.read_current_epoch", return_value=epoch), \
                 patch("p_ases.owner_recovery._read_operation_records", return_value=([intent], 10)), \
                 patch("p_ases.owner_recovery._current_snapshot_matches",
                       return_value=(snapshot(), epoch)), \
                 patch("p_ases.owner_recovery._snapshot", return_value=snapshot()), \
                 patch("p_ases.owner_recovery._post_once") as post:
                with self.assertRaisesRegex(OwnerRecoveryError, "label write was already attempted"):
                    apply_recovery(github, root, plan, approval_comment_id=900)
            self.assertEqual(post.call_count, 0)
            self.assertEqual(github.label_writes, [])
            self.assertEqual(github.comment_writes, [])

    def test_after_labels_partial_state_resumes_with_applied_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan = make_plan(root)
            operation_id = self.operation_id(plan)
            _write_state(_state_path(root, ISSUE, operation_id), {
                "schema": "PASES_OWNER_RECOVERY_LOCAL_STATE_V1",
                "operation_id": operation_id,
                "plan_sha256": plan["plan_sha256"],
                "stage": "labels-attempted",
            }, root=root)
            github = FakeGitHub()
            intent = self.intent_record(plan, operation_id)
            epoch = SimpleNamespace(epoch_id=EPOCH_ID, sha256=EPOCH_SHA)
            final_epoch = SimpleNamespace(epoch_id=EPOCH_ID, sha256=EPOCH_SHA,
                                          applied_comment_id=902, applied_body_sha256="f" * 64)
            after = snapshot(LABELS_AFTER)
            final_snapshot = snapshot(LABELS_AFTER)
            final_snapshot["epoch"]["active_phase_record_comment_id"] = 902
            final_snapshot["epoch"]["active_phase_record_sha256"] = "f" * 64
            with patch("p_ases.owner_recovery.worktree_clean", return_value=True), \
                 patch("p_ases.owner_recovery.read_verified_owner_decision",
                       return_value=SimpleNamespace(comment_id=900)), \
                 patch("p_ases.owner_recovery.read_current_epoch",
                       side_effect=[epoch, epoch, final_epoch]), \
                 patch("p_ases.owner_recovery._read_operation_records",
                       side_effect=[([intent], 10), ([intent], 10)]), \
                 patch("p_ases.owner_recovery._current_snapshot_matches",
                       return_value=(after, epoch)) as current_check, \
                 patch("p_ases.owner_recovery._snapshot", side_effect=[after, final_snapshot]), \
                 patch("p_ases.owner_recovery._post_once",
                       return_value=(902, "f" * 64)) as post:
                result = apply_recovery(github, root, plan, approval_comment_id=900)
            self.assertEqual(result["status"], "RECOVERY_AUTHORIZED")
            self.assertEqual(result["quality_status"], "NOT_RUN")
            self.assertEqual(current_check.call_args.kwargs["allow_after_labels"], True)
            self.assertEqual(post.call_count, 1)
            self.assertEqual(post.call_args.args[2], APPLIED_SCHEMA)
            self.assertEqual(github.label_writes, [])
            self.assertEqual(github.comment_writes, [])

    def test_completed_recovery_is_a_read_only_noop(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan = make_plan(root)
            operation_id = self.operation_id(plan)
            intent = self.intent_record(plan, operation_id)
            intent_body = "exact intent body"
            intent = (intent[0], intent[1], intent[2], {"body": intent_body})
            intent_payload = dict(intent[2])
            intent_payload["operation_id"] = operation_id
            applied_body = "exact applied body"
            applied_payload = {
                "operation_id": operation_id,
                "intent_comment_id": intent[0],
                "intent_body_sha256": _sha(intent_body.encode("utf-8")),
            }
            applied = (902, APPLIED_SCHEMA, applied_payload, {"body": applied_body})
            facts_after = snapshot(LABELS_AFTER)
            github = FakeGitHub()
            epoch = SimpleNamespace(epoch_id=EPOCH_ID, sha256=EPOCH_SHA)
            with patch("p_ases.owner_recovery.worktree_clean", return_value=True), \
                 patch("p_ases.owner_recovery.read_verified_owner_decision",
                       return_value=SimpleNamespace(comment_id=900)), \
                 patch("p_ases.owner_recovery.read_current_epoch", return_value=epoch), \
                 patch("p_ases.owner_recovery._read_operation_records",
                       return_value=([intent, applied], 10)), \
                 patch("p_ases.owner_recovery._snapshot", return_value=facts_after), \
                 patch("p_ases.owner_recovery._post_once") as post:
                result = apply_recovery(github, root, plan, approval_comment_id=900)
            self.assertEqual(result["status"], "NOOP")
            self.assertEqual(result["quality_status"], "NOT_RUN")
            self.assertEqual(post.call_count, 0)
            self.assertEqual(github.comment_writes, [])
            self.assertEqual(github.label_writes, [])

    def test_exact_owner_recovery_applies_one_transition_and_reports_not_run(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan = make_plan(root)
            github = FakeGitHub()
            epoch = SimpleNamespace(epoch_id=EPOCH_ID, sha256=EPOCH_SHA)
            before = snapshot()
            after = snapshot(LABELS_AFTER)
            final_epoch = SimpleNamespace(epoch_id=EPOCH_ID, sha256=EPOCH_SHA,
                                          applied_comment_id=902, applied_body_sha256="3" * 64)
            final_snapshot = snapshot(LABELS_AFTER)
            final_snapshot["epoch"]["active_phase_record_comment_id"] = 902
            final_snapshot["epoch"]["active_phase_record_sha256"] = "3" * 64
            with patch("p_ases.owner_recovery.worktree_clean", return_value=True), \
                 patch("p_ases.owner_recovery.read_verified_owner_decision",
                       return_value=SimpleNamespace(comment_id=900)), \
                 patch("p_ases.owner_recovery.read_current_epoch",
                       side_effect=[epoch, epoch, final_epoch]), \
                 patch("p_ases.owner_recovery._read_operation_records", return_value=([], 10)), \
                 patch("p_ases.owner_recovery._post_once",
                       side_effect=[(901, "2" * 64), (902, "3" * 64)]) as post, \
                 patch("p_ases.owner_recovery._current_snapshot_matches",
                       return_value=(before, epoch)), \
                 patch("p_ases.owner_recovery._snapshot", side_effect=[after, final_snapshot]):
                result = apply_recovery(github, root, plan, approval_comment_id=900)
            self.assertEqual(github.label_writes, [(ISSUE, LABELS_AFTER)])
            self.assertEqual(post.call_count, 2)
            self.assertEqual(result["status"], "RECOVERY_AUTHORIZED")
            self.assertEqual(result["quality_status"], "NOT_RUN")
            self.assertEqual(result["verification_status"], "NOT_RUN")
            self.assertEqual(result["intent_comment_id"], 901)
            self.assertEqual(result["applied_comment_id"], 902)

    def test_final_snapshot_rejects_label_drift_after_applied_readback(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            plan = make_plan(root)
            github = FakeGitHub()
            epoch = SimpleNamespace(epoch_id=EPOCH_ID, sha256=EPOCH_SHA)
            final_epoch = SimpleNamespace(epoch_id=EPOCH_ID, sha256=EPOCH_SHA,
                                          applied_comment_id=902, applied_body_sha256="3" * 64)
            labels_ok = snapshot(LABELS_AFTER)
            labels_drifted = snapshot(LABELS_BEFORE)
            labels_drifted["epoch"]["active_phase_record_comment_id"] = 902
            labels_drifted["epoch"]["active_phase_record_sha256"] = "3" * 64
            with patch("p_ases.owner_recovery.worktree_clean", return_value=True), \
                 patch("p_ases.owner_recovery.read_verified_owner_decision",
                       return_value=SimpleNamespace(comment_id=900)), \
                 patch("p_ases.owner_recovery.read_current_epoch",
                       side_effect=[epoch, epoch, final_epoch]), \
                 patch("p_ases.owner_recovery._read_operation_records", return_value=([], 10)), \
                 patch("p_ases.owner_recovery._post_once",
                       side_effect=[(901, "2" * 64), (902, "3" * 64)]), \
                 patch("p_ases.owner_recovery._current_snapshot_matches",
                       return_value=(snapshot(), epoch)), \
                 patch("p_ases.owner_recovery._snapshot", side_effect=[labels_ok, labels_drifted]):
                with self.assertRaisesRegex(OwnerRecoveryError, "final live subject or complete labels"):
                    apply_recovery(github, root, plan, approval_comment_id=900)
            self.assertEqual(len(github.label_writes), 1)

    def test_live_epoch_reader_allows_exact_partial_resume_and_reads_applied_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github = LiveEpochGitHub()
            adc = install_live_epoch(root, github)
            def live_patches():
                return (
                    patch("p_ases.owner_recovery.verify_remote_repository"),
                    patch("p_ases.owner_recovery.current_branch", return_value=BRANCH),
                    patch("p_ases.owner_recovery.head_sha40", return_value=HEAD),
                    patch("p_ases.owner_recovery.remote_branch_sha", return_value=HEAD),
                    patch("p_ases.owner_recovery.verify_adc", return_value=adc),
                    patch("p_ases.current_epoch.current_branch", return_value=BRANCH),
                    patch("p_ases.current_epoch.head_sha40", return_value=HEAD),
                    patch("p_ases.current_epoch.is_ancestor", return_value=True),
                    patch("p_ases.current_epoch.verify_adc", return_value=adc),
                    patch("p_ases.current_epoch._verify_recovery_owner_decision"),
                    patch("p_ases.owner_recovery.worktree_clean", return_value=True),
                    patch("p_ases.owner_recovery.read_verified_owner_decision",
                          return_value=SimpleNamespace(comment_id=900)),
                )
            patches = live_patches()
            for item in patches:
                item.start()
                self.addCleanup(item.stop)

            initial_facts = _snapshot(github, root, ISSUE, PR)
            with patch("p_ases.owner_recovery._snapshot", return_value=initial_facts):
                details, subject, scope = build_recovery_details(
                    github, root, issue_number=ISSUE, pr_number=PR,
                    target_phase="requirements", allowed_paths=["runtime/p_ases/owner_recovery.py"],
                    blockers=["a reproducible recovery prerequisite remains"],
                    expires_at="2099-01-01T00:00:00Z",
                    now=datetime(2026, 12, 4, tzinfo=timezone.utc),
                )
            details["scope_sha256"] = scope
            plan_payload = {
                "schema": PLAN_SCHEMA, "repository": REPOSITORY,
                "repository_id": REPOSITORY_ID, "owner_id": OWNER_ID,
                "issue_number": ISSUE, "operation": "OWNER_RECOVERY",
                "subject_sha256": subject, "pr_number": PR, "pr_head_sha40": HEAD,
                "target_issue_number": ISSUE, "source_head_sha40": HEAD, "details": details,
            }
            plan_payload["approval_scope_sha256"] = _approval_scope_sha256(plan_payload)
            plan_payload["plan_sha256"] = hashlib.sha256(_canonical(plan_payload)).hexdigest()
            plan = _validate_plan(plan_payload)

            real_snapshot = _snapshot
            snapshots = {"count": 0, "interrupted": False}
            def interrupt_after_label_snapshot(*args, **kwargs):
                result = real_snapshot(*args, **kwargs)
                snapshots["count"] += 1
                if snapshots["count"] == 3 and not snapshots["interrupted"]:
                    snapshots["interrupted"] = True
                    raise OwnerRecoveryError("simulated process interruption after label readback")
                return result

            with patch("p_ases.owner_recovery._snapshot", side_effect=interrupt_after_label_snapshot):
                with self.assertRaisesRegex(OwnerRecoveryError, "simulated process interruption"):
                    apply_recovery(github, root, plan, approval_comment_id=900)
            self.assertEqual(github.labels, LABELS_AFTER)
            recovery_rows = [row for row in github.comments
                             if row["body"].startswith((f"<!-- {INTENT_SCHEMA}\n",
                                                       f"<!-- {APPLIED_SCHEMA}\n"))]
            self.assertEqual(len(recovery_rows), 1)
            self.assertTrue(recovery_rows[0]["body"].startswith(f"<!-- {INTENT_SCHEMA}\n"))
            self.assertEqual(len(github.label_writes), 1)

            result = apply_recovery(github, root, plan, approval_comment_id=900)
            self.assertEqual(result["status"], "RECOVERY_AUTHORIZED")
            self.assertEqual(result["quality_status"], "NOT_RUN")
            self.assertEqual(result["verification_status"], "NOT_RUN")
            self.assertEqual(len(github.label_writes), 1)
            self.assertEqual(len(github.comments), 5)
            active = read_current_epoch(github, root, ISSUE)
            self.assertEqual(active.epoch_id, EPOCH_ID)
            self.assertEqual(active.applied_comment_id, result["applied_comment_id"])
            self.assertNotIn(adc.pointer.comment_id, github.direct_comment_reads)
            self.assertEqual(active.applied_body_sha256,
                             hashlib.sha256(github.issue_comment(ISSUE, active.applied_comment_id)["body"].encode()).hexdigest())



class SharedReadOwnerRecoveryTests(OwnerRecoveryTests):
    """Every owner operation keeps its verdict and writes when its reads are shared."""

    def setUp(self):
        super().setUp()
        for name in ("LiveEpochGitHub", "FakeGitHub"):
            patcher = patch(f"{__name__}.{name}", shared_client(globals()[name]))
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch("p_ases.verification_reads._shareable", lambda github: hasattr(github, "raw_calls"))
        patcher.start()
        self.addCleanup(patcher.stop)


class CommandReadOwnerRecoveryTests(SharedReadOwnerRecoveryTests):
    """The same operations inside one command, where a confirmed value may start the next check."""

    # It changes the pull request between two commands. Inside one command this is
    # a change by another writer, which blocks; CombinedPassTests covers that case.
    test_exception_applied_is_the_new_active_epoch_without_quality_pass = None
    test_an_applied_chat_only_exception_stays_valid_history = None

    def setUp(self):
        super().setUp()
        from p_ases.verification_reads import command_reads

        command = command_reads("tests")
        command.__enter__()
        self.addCleanup(command.__exit__, None, None, None)

    def test_an_exception_checks_each_segment_once_and_keeps_every_write(self):
        """Without a label write, one check stands between the Intent and the Applied record."""
        from p_ases import owner_recovery

        source = inspect.getsource(owner_recovery._apply_exception_unlocked)
        segment = source[source.index('check="owner_recovery.exception_labels"'):source.index("applied_payload = {")]
        without_write = segment[segment.index('_set_stage(state_path, state, "labels-readback"'):]
        without_write = without_write[without_write.index("elif after_labels:"):]
        self.assertNotIn("_exception_snapshot_matches(", without_write)
        self.assertEqual(2, segment.count("_exception_snapshot_matches("))


class AmbiguousRecordWriteTests(unittest.TestCase):
    """An unclear write is reported as unclear, also when its readback pass fails."""

    def test_a_failed_readback_keeps_the_ambiguous_write_message(self):
        import p_ases.owner_recovery as recovery
        from p_ases.verification_reads import VerificationReadError

        for name, reader, arguments in (
                ("_post_once", "_read_operation_records", (ISSUE, "SCHEMA_V1", {}, None, "operation")),
                ("_post_exception_once", "_read_exception_records", (ISSUE, "SCHEMA_V1", {}, "operation"))):
            with self.subTest(name=name):
                writes = []

                def lost(*args):
                    writes.append(args)
                    raise GitHubError("connection lost")

                with patch.object(recovery, "_record_body", return_value="record"), \
                        patch.object(recovery, reader, side_effect=[([], 0), VerificationReadError("changed")]), \
                        self.assertRaisesRegex(OwnerRecoveryError, "is ambiguous; no retry was attempted"):
                    getattr(recovery, name)(SimpleNamespace(create_issue_comment=lost), *arguments)
                self.assertEqual(1, len(writes))


if __name__ == "__main__":
    unittest.main()
