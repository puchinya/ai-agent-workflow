from __future__ import annotations

import base64
import contextlib
import copy
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.adc import ADCPointer, VerifiedADC, parse_adc, publish_adc
from p_ases import cli, implementation_scope, phase_restart, verification_reads
from p_ases.cli import main as cli_main
from p_ases.checkpoint import PRBinding, write_pr_binding
from p_ases.execution import (
    ExecutionBinding, ExecutionError, binding_digest, read_binding, read_binding_history, write_binding,
)
from p_ases.github import GitHub, GitHubError
from p_ases.consumer_activation import ConsumerActivationRecord, RequiredCheckEvidence
from p_ases.gate_policy import GateSelection, PASES_POLICY
from p_ases.issue_graph import (
    ChildPlan,
    IssueGraphError,
    find_existing_child,
    load_split_plan,
    split_issue,
    validate_native_issue_graph,
    validate_parent_integration,
    validate_split,
)
from p_ases.owner_authorization import (
    OwnerAuthorizationError, authorize_operator_reported_plan, create_authorization_plan, ordinary_merge_details,
)
from p_ases.owner_consent import parse_owner_decision
from p_ases.phase_evidence import (
    PhaseDecision, PhaseEvidenceError, ReadyPhaseRefresh, VerifiedOrdinaryIssueContext,
    _ImmutableCommitContentReadCache,
    _artifact_impacts, _check_activation, _collect_payload, _group_phase_decisions, _readback,
    _markdown_anchors, _ready_labels, _receipt_subject, _validate_ready_traceability,
    verify_historical_phase_decision,
    publish_phase_evidence, refresh_ready_phase_evidence,
    reissue_phase_receipts, verify_ordinary_issue_context, verify_phase_evidence,
    verify_ready_preparation,
)
from p_ases.phase_restart import PhaseGeneration
from p_ases.phases import (
    Attention,
    IssueKind,
    Phase,
    PhaseError,
    PhaseState,
    advance,
    parse_attention_labels,
    current_phase,
    parse_phase_labels,
    resolve_issue_kind,
    set_attention,
)
from test_adc_intake import adc_bytes


class ImmutableCommitContentReadCacheTests(unittest.TestCase):
    def test_cache_is_scoped_to_exact_commit_and_path(self):
        class Reader:
            def __init__(self):
                self.calls = []

            def regular_content_at_ref(self, path, ref):
                self.calls.append((path, ref))
                return f"{path}@{ref}".encode()

            def issue(self, issue_number):
                return {"number": issue_number}

        underlying = Reader()
        cached = _ImmutableCommitContentReadCache(underlying)
        first = "a" * 40
        second = "b" * 40

        self.assertEqual(cached.regular_content_at_ref("docs/specs/a.md", first),
                         f"docs/specs/a.md@{first}".encode())
        self.assertEqual(cached.regular_content_at_ref("docs/specs/a.md", first),
                         f"docs/specs/a.md@{first}".encode())
        cached.regular_content_at_ref("docs/specs/b.md", first)
        cached.regular_content_at_ref("docs/specs/a.md", second)
        cached.regular_content_at_ref("docs/specs/a.md", "main")
        cached.regular_content_at_ref("docs/specs/a.md", "main")

        self.assertEqual(underlying.calls, [
            ("docs/specs/a.md", first),
            ("docs/specs/b.md", first),
            ("docs/specs/a.md", second),
            ("docs/specs/a.md", "main"),
            ("docs/specs/a.md", "main"),
        ])
        self.assertEqual(cached.issue(86), {"number": 86})


def child_plan(key: str, requirement_ids: tuple[str, ...], dependencies: tuple[str, ...] = (),
               *, payload: bytes | None = None, body: str | None = None) -> ChildPlan:
    data = payload if payload is not None else adc_bytes(issue=None, child_key=key)
    return ChildPlan(
        key=key,
        title=f"P-ASES: {key}",
        body=body if body is not None else f"Implement {key}.",
        assigned_requirement_ids=requirement_ids,
        referenced_requirement_ids=(),
        dependencies=dependencies,
        acceptance=(f"{key} acceptance passes",),
        adc_bytes=data,
        adc_sha256=hashlib.sha256(data).hexdigest(),
    )


class FakeGitHub:
    repo = "octo/repo"

    def __init__(self) -> None:
        self.records = {
            1: {
                "id": 1001,
                "number": 1,
                "repository_url": "https://api.github.com/repos/octo/repo",
                "state": "open",
                "body": "# Parent issue\n",
                "pull_request": None,
                "labels": [],
                "sub_issues_summary": {"total": 0},
            }
        }
        self.comments: dict[int, dict[str, object]] = {}
        self.next_issue = 2
        self.next_comment = 2001
        self.sub_issue_ids: dict[int, set[int]] = {1: set()}
        self.blocker_ids: dict[int, set[int]] = {}
        self.create_issue_calls = 0
        self.lose_create_issue_response = False
        self.sub_issue_calls = 0
        self.fail_sub_issue_call: int | None = None
        self.label_definitions: dict[str, dict[str, str]] = {}

    def repository_metadata(self) -> dict[str, object]:
        return {
            "full_name": self.repo,
            "owner": {"id": 101, "login": "octo", "type": "User"},
            "default_branch": "main",
        }

    def authenticated_user(self) -> dict[str, object]:
        return {"id": 101, "login": "octo", "type": "User"}

    def issue(self, number: int) -> dict[str, object]:
        return copy.deepcopy(self.records[number])

    def issues(self) -> list[dict[str, object]]:
        return [copy.deepcopy(issue) for issue in self.records.values()]

    def repository_labels(self) -> list[dict[str, str]]:
        return [copy.deepcopy(row) for row in self.label_definitions.values()]

    def create_repository_label(self, name: str, color: str, description: str) -> dict[str, str]:
        if name in self.label_definitions:
            raise GitHubError("label already exists")
        row = {"name": name, "color": color, "description": description}
        self.label_definitions[name] = row
        return copy.deepcopy(row)

    def create_issue(self, title: str, body: str, labels: list[str] | None = None) -> dict[str, object]:
        number = self.next_issue
        self.next_issue += 1
        self.create_issue_calls += 1
        issue = {
            "id": 1000 + number,
            "number": number,
            "title": title,
            "repository_url": "https://api.github.com/repos/octo/repo",
            "state": "open",
            "body": body,
            "pull_request": None,
            "sub_issues_summary": {"total": 0},
            "labels": [{"name": label} for label in (labels or [])],
        }
        self.records[number] = issue
        self.blocker_ids[number] = set()
        if self.lose_create_issue_response:
            self.lose_create_issue_response = False
            raise GitHubError("simulated lost child Issue create response")
        return copy.deepcopy(issue)

    def create_issue_comment(self, number: int, body: str) -> dict[str, object]:
        comment_id = self.next_comment
        self.next_comment += 1
        comment = {
            "id": comment_id,
            "body": body,
            "issue_url": f"https://api.github.com/repos/octo/repo/issues/{number}",
            "user": {"id": 101, "login": "octo", "type": "User"},
            "author_association": "OWNER",
        }
        self.comments[comment_id] = comment
        return copy.deepcopy(comment)

    def issue_comment(self, number: int, comment_id: int) -> dict[str, object]:
        return copy.deepcopy(self.comments[comment_id])

    def issue_comments(self, number: int) -> list[dict[str, object]]:
        suffix = f"/issues/{number}"
        return [copy.deepcopy(comment) for comment in self.comments.values()
                if comment.get("issue_url", "").endswith(suffix)]

    def update_issue(self, number: int, body: str) -> dict[str, object]:
        self.records[number]["body"] = body
        return self.issue(number)

    def sub_issues(self, parent_number: int) -> list[dict[str, object]]:
        return [copy.deepcopy(self.records[number]) for number, issue in self.records.items()
                if issue["id"] in self.sub_issue_ids.setdefault(parent_number, set())]

    def add_sub_issue(self, parent_number: int, child_issue_id: int) -> dict[str, object]:
        self.sub_issue_calls += 1
        if self.sub_issue_calls == self.fail_sub_issue_call:
            self.fail_sub_issue_call = None
            raise GitHubError("simulated native relation API failure")
        self.sub_issue_ids.setdefault(parent_number, set()).add(child_issue_id)
        child = next(issue for issue in self.records.values() if issue["id"] == child_issue_id)
        child["parent_issue_url"] = f"https://api.github.com/repos/octo/repo/issues/{parent_number}"
        return child

    def blocked_by(self, issue_number: int) -> list[dict[str, object]]:
        ids = self.blocker_ids.setdefault(issue_number, set())
        return [copy.deepcopy(issue) for issue in self.records.values() if issue["id"] in ids]

    def add_blocked_by(self, issue_number: int, blocking_issue_id: int) -> dict[str, object]:
        self.blocker_ids.setdefault(issue_number, set()).add(blocking_issue_id)
        return next(issue for issue in self.records.values() if issue["id"] == blocking_issue_id)


class IssueGraphTests(unittest.TestCase):
    def test_split_plan_loads_exact_child_contracts_and_rejects_path_escape(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            core = adc_bytes(issue=None, child_key="core", requirement_id="REQ-01")
            docs = adc_bytes(issue=None, child_key="docs", requirement_id="REQ-02")
            (root / "core.md").write_bytes(core)
            (root / "docs.md").write_bytes(docs)
            plan = {
                "parent_issue": 1,
                "parent_adc_sha256": "a" * 64,
                "requirement_ids": ["REQ-01", "REQ-02"],
                "children": [
                    {"key": "core", "title": "Core", "body": "Core work.",
                     "assigned_requirement_ids": ["REQ-01"], "referenced_requirement_ids": [],
                     "dependencies": [], "acceptance": ["Core passes."], "adc_path": "core.md"},
                    {"key": "docs", "title": "Docs", "body": "Docs work.",
                     "assigned_requirement_ids": ["REQ-02"], "referenced_requirement_ids": [],
                     "dependencies": ["core"], "acceptance": ["Docs pass."], "adc_path": "docs.md"},
                ],
            }
            plan_path = root / "split.json"
            plan_path.write_text(json.dumps(plan), encoding="utf-8")
            parent, parent_sha, requirements, children = load_split_plan(plan_path, "octo/repo")
            self.assertEqual((parent, parent_sha, requirements), (1, "a" * 64, ("REQ-01", "REQ-02")))
            self.assertEqual([child.key for child in children], ["core", "docs"])
            plan["children"][1]["adc_path"] = "../outside.md"
            plan_path.write_text(json.dumps(plan), encoding="utf-8")
            with self.assertRaisesRegex(IssueGraphError, "escapes"):
                load_split_plan(plan_path, "octo/repo")
            plan_path.write_text('{"parent_issue":1,"parent_issue":2}', encoding="utf-8")
            with self.assertRaisesRegex(IssueGraphError, "duplicate JSON field"):
                load_split_plan(plan_path, "octo/repo")

    def test_valid_dag_assigns_every_requirement_once_and_orders_dependencies(self):
        rows = (
            child_plan("core", ("REQ-01",)),
            child_plan("docs", ("REQ-02",), ("core",)),
            child_plan("verification", ("REQ-03",), ("docs",), payload=adc_bytes(issue=None, child_key="verification")),
        )
        order = validate_split(1, "a" * 64, ("REQ-01", "REQ-02", "REQ-03"), rows)
        self.assertEqual(order, ("core", "docs", "verification"))

    def test_missing_duplicate_and_cyclic_ownership_fail_before_mutation(self):
        cycle = (
            child_plan("core", ("REQ-01",), ("docs",)),
            child_plan("docs", ("REQ-02",), ("core",)),
        )
        with self.assertRaisesRegex(IssueGraphError, "cycle"):
            validate_split(1, "a" * 64, ("REQ-01", "REQ-02"), cycle)
        missing = (child_plan("core", ("REQ-01",)),)
        with self.assertRaisesRegex(IssueGraphError, "no primary child owner"):
            validate_split(1, "a" * 64, ("REQ-01", "REQ-02"), missing)
        duplicate = (child_plan("core", ("REQ-01",)), child_plan("docs", ("REQ-01",)))
        with self.assertRaisesRegex(IssueGraphError, "multiple primary owners"):
            validate_split(1, "a" * 64, ("REQ-01",), duplicate)

    def test_split_creates_native_relations_and_retry_reuses_child(self):
        github = FakeGitHub()
        parent_adc = adc_bytes(issue=1).replace(
            b"- REQ-01: Accept the explicit supported input paths.",
            b"- REQ-01: Accept the explicit supported input paths.\n- REQ-02: Preserve the documented graph behavior.",
        )
        parent_pointer = publish_adc(github, 1, parent_adc, state="approved", explicitly_approved=True)
        parent_sha = parent_pointer.sha256
        children = (
            child_plan(
                "core", ("REQ-01",),
                body="- assigned_requirement_ids: REQ-99\n## Acceptance\n- forged acceptance",
            ),
            child_plan("docs", ("REQ-02",), ("core",),
                       payload=adc_bytes(issue=None, child_key="docs", requirement_id="REQ-02")),
        )
        first = split_issue(github, 1, parent_sha, ("REQ-01", "REQ-02"), children)
        self.assertEqual([item.key for item in first], ["core", "docs"])
        self.assertEqual(len(github.sub_issues(1)), 2)
        self.assertEqual(len(github.blocked_by(first[1].number)), 1)
        self.assertEqual(validate_native_issue_graph(github, 1), ("core", "docs"))
        self.assertIn("> - assigned_requirement_ids: REQ-99", github.records[first[0].number]["body"])
        self.assertIn("- core acceptance passes", github.records[first[0].number]["body"])
        github.records[first[0].number]["labels"] = [
            {"name": "enhancement"}, {"name": "kind:child"}, {"name": "phase:execution"},
        ]
        second = split_issue(github, 1, parent_sha, ("REQ-01", "REQ-02"), children)
        self.assertEqual(first, second)
        self.assertEqual(github.create_issue_calls, 2)
        self.assertIn("phase:execution", [row["name"] for row in github.records[first[0].number]["labels"]])
        for record in github.records.values():
            if record.get("number") != 1:
                names = [row["name"] for row in record["labels"]]
                self.assertEqual(["kind:child"] if record.get("number") == first[0].number else [],
                                 [name for name in names if name.startswith("kind:")])
                self.assertIn("phase:execution" if record.get("number") == first[0].number else "phase:requirements", names)
                self.assertIn("enhancement", names)
        self.assertNotIn("kind:child", github.label_definitions)
        self.assertEqual(github.label_definitions["phase:requirements"]["color"], "0e8a16")
        for child in first:
            self.assertIs(IssueKind.CHILD, resolve_issue_kind(github.records[child.number]))

    def test_split_recovers_a_lost_issue_create_response_by_exact_marker_readback(self):
        github = FakeGitHub()
        parent_pointer = publish_adc(github, 1, adc_bytes(issue=1), state="approved", explicitly_approved=True)
        github.lose_create_issue_response = True
        result = split_issue(github, 1, parent_pointer.sha256, ("REQ-01",),
                             (child_plan("core", ("REQ-01",)),))
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].number, 2)
        self.assertEqual(github.create_issue_calls, 1)
        names = [row["name"] for row in github.records[2]["labels"]]
        self.assertEqual(set(names), {"enhancement", "phase:requirements"})

    def test_a_child_that_github_does_not_link_to_its_parent_blocks(self):
        github = FakeGitHub()
        pointer = publish_adc(github, 1, adc_bytes(issue=1), state="approved", explicitly_approved=True)
        link = github.add_sub_issue

        def unlinked(parent_number, child_id):
            child = link(parent_number, child_id)
            child["parent_issue_url"] = None
            child["body"] = "changed"
            return child

        with patch.object(github, "add_sub_issue", side_effect=unlinked), \
                self.assertRaisesRegex(IssueGraphError, "is not a child after its parent link"):
            split_issue(github, 1, pointer.sha256, ("REQ-01",), (child_plan("core", ("REQ-01",)),))

    def test_an_issue_that_cannot_become_a_parent_is_not_split(self):
        parent_url = f"{FakeGitHub().issue(1)['repository_url']}/issues/9"
        for changed in ({"parent_issue_url": parent_url}, {"labels": [{"name": "kind:child"}]},
                        {"labels": [{"name": "kind:single"}]}, {"sub_issues_summary": None},
                        {"body": "<!-- PASES_CHILD_V1 {} -->"}):
            github = FakeGitHub()
            pointer = publish_adc(github, 1, adc_bytes(issue=1), state="approved", explicitly_approved=True)
            github.records[1].update(changed)
            before = sorted(github.records)
            with self.subTest(changed=changed), self.assertRaisesRegex(IssueGraphError, "cannot be split"):
                split_issue(github, 1, pointer.sha256, ("REQ-01",), (child_plan("core", ("REQ-01",)),))
            self.assertEqual(before, sorted(github.records))

    def test_a_reused_child_with_a_contradicting_kind_label_blocks(self):
        for labels in (["kind:single"], ["kind:child", "kind:single"], ["kind:epic"]):
            github = FakeGitHub()
            pointer = publish_adc(github, 1, adc_bytes(issue=1), state="approved", explicitly_approved=True)
            children = (child_plan("core", ("REQ-01",)),)
            split_issue(github, 1, pointer.sha256, ("REQ-01",), children)
            github.records[2]["labels"] = [{"name": name} for name in ("enhancement", "phase:requirements", *labels)]
            with self.subTest(labels=labels), self.assertRaisesRegex(IssueGraphError, "contradicting kind"):
                split_issue(github, 1, pointer.sha256, ("REQ-01",), children)

    def test_split_fails_before_child_creation_when_owned_label_definition_conflicts(self):
        github = FakeGitHub()
        parent_pointer = publish_adc(github, 1, adc_bytes(issue=1), state="approved", explicitly_approved=True)
        github.label_definitions["phase:requirements"] = {
            "name": "phase:requirements", "color": "ffffff", "description": "local override",
        }
        with self.assertRaisesRegex(IssueGraphError, "conflicts"):
            split_issue(github, 1, parent_pointer.sha256, ("REQ-01",),
                        (child_plan("core", ("REQ-01",)),))
        self.assertEqual(github.create_issue_calls, 0)

    def test_partial_native_api_failure_retries_without_duplicate_children_or_adcs(self):
        github = FakeGitHub()
        parent_adc = adc_bytes(issue=1).replace(
            b"- REQ-01: Accept the explicit supported input paths.",
            b"- REQ-01: Accept the explicit supported input paths.\n- REQ-02: Preserve the documented graph behavior.",
        )
        parent_pointer = publish_adc(github, 1, parent_adc, state="approved", explicitly_approved=True)
        children = (
            child_plan("core", ("REQ-01",)),
            child_plan("docs", ("REQ-02",), ("core",),
                       payload=adc_bytes(issue=None, child_key="docs", requirement_id="REQ-02")),
        )
        github.fail_sub_issue_call = 2
        with self.assertRaisesRegex(IssueGraphError, "native Issue relation"):
            split_issue(github, 1, parent_pointer.sha256, ("REQ-01", "REQ-02"), children)
        self.assertEqual(github.create_issue_calls, 2)
        self.assertEqual(len(github.comments), 9)
        retry = split_issue(github, 1, parent_pointer.sha256, ("REQ-01", "REQ-02"), children)
        self.assertEqual([item.key for item in retry], ["core", "docs"])
        self.assertEqual(github.create_issue_calls, 2)
        self.assertEqual(len(github.comments), 9)

    def test_cyclic_split_is_rejected_before_any_child_or_comment_is_created(self):
        github = FakeGitHub()
        parent_adc = adc_bytes(issue=1).replace(
            b"- REQ-01: Accept the explicit supported input paths.",
            b"- REQ-01: Accept the explicit supported input paths.\n- REQ-02: Preserve the documented graph behavior.",
        )
        parent_pointer = publish_adc(github, 1, parent_adc, state="approved", explicitly_approved=True)
        children = (
            child_plan("core", ("REQ-01",), ("docs",)),
            child_plan("docs", ("REQ-02",), ("core",),
                       payload=adc_bytes(issue=None, child_key="docs", requirement_id="REQ-02")),
        )
        with self.assertRaisesRegex(IssueGraphError, "cycle"):
            split_issue(github, 1, parent_pointer.sha256, ("REQ-01", "REQ-02"), children)
        self.assertEqual(github.create_issue_calls, 0)
        self.assertEqual(len(github.comments), 3)

    def test_idempotency_key_detects_conflicting_or_duplicate_existing_children(self):
        marker_issue = {
            "number": 2,
            "body": "<!-- PASES_CHILD_V1 child_key=core parent_issue=1 "
                    + "parent_adc_sha256=" + "a" * 64 + " child_adc_sha256=" + "b" * 64 + " -->",
        }
        found = find_existing_child([marker_issue], "core", 1, "a" * 64, "b" * 64)
        self.assertEqual(found["number"], 2)
        with self.assertRaisesRegex(IssueGraphError, "different ADC"):
            find_existing_child([marker_issue], "core", 1, "a" * 64, "c" * 64)
        fenced = {"number": 3, "body": "```md\n" + marker_issue["body"] + "\n```"}
        self.assertIsNone(find_existing_child([fenced], "core", 1, "a" * 64, "b" * 64))
        duplicated = {"number": 4, "body": marker_issue["body"] + "\n" + marker_issue["body"]}
        with self.assertRaisesRegex(IssueGraphError, "duplicate idempotency markers"):
            find_existing_child([duplicated], "core", 1, "a" * 64, "b" * 64)

    def test_parent_integration_requires_exact_closed_children_merges_and_verification(self):
        sha1, sha2 = "1" * 40, "2" * 40
        rows = [
            {"number": 2, "state": "closed", "merged": True, "merge_sha": sha1},
            {"number": 3, "state": "closed", "merged": True, "merge_sha": sha2},
        ]
        passed = validate_parent_integration(rows, [2, 3], [sha1, sha2], verification_passed=True)
        self.assertTrue(passed.passed)
        blocked = validate_parent_integration(rows[:1], [2, 3], [sha1, sha2], verification_passed=False)
        self.assertFalse(blocked.passed)
        self.assertTrue(any("not closed" in reason for reason in blocked.reasons))


class PhaseTests(unittest.TestCase):
    def test_phase_and_attention_labels_are_separate(self):
        self.assertIs(parse_phase_labels(["enhancement", "phase:execution"]), Phase.EXECUTION)
        self.assertEqual(parse_attention_labels(["phase:execution", "attention:blocked"]),
                         frozenset({Attention.BLOCKED}))
        state = PhaseState(4, IssueKind.CHILD, Phase.EXECUTION)
        waiting = set_attention(state, Attention.WAITING_USER)
        self.assertIs(waiting.phase, Phase.EXECUTION)
        self.assertEqual(waiting.attention, frozenset({Attention.WAITING_USER}))
        self.assertEqual(set_attention(waiting, None).attention, frozenset())
        with self.assertRaisesRegex(PhaseError, "clear the waiting or blocked"):
            advance(waiting, Phase.VERIFICATION)

    def test_optional_specification_and_design_skips_need_independent_reasons(self):
        state = PhaseState(1, IssueKind.CHILD, Phase.REQUIREMENTS)
        with self.assertRaisesRegex(PhaseError, "reason for each phase"):
            advance(state, Phase.READY, skip_reasons={"design": "not needed"})
        ready = advance(state, Phase.READY, skip_reasons={
            "specification": "behavior is unchanged", "design": "no architecture changes",
        })
        self.assertIs(ready.phase, Phase.READY)
        with self.assertRaisesRegex(PhaseError, "match exactly"):
            advance(state, Phase.DESIGN, skip_reasons={
                "specification": "unchanged", "design": "also unchanged",
            })
        with self.assertRaisesRegex(PhaseError, "match exactly"):
            advance(PhaseState(1, IssueKind.CHILD, Phase.EXECUTION), Phase.VERIFICATION,
                    skip_reasons={"specification": "irrelevant"})

    def test_specification_precedes_design_and_review_readiness_gates_user_review(self):
        state = PhaseState(1, IssueKind.CHILD, Phase.REQUIREMENTS)
        with self.assertRaisesRegex(PhaseError, "specification is unchanged"):
            advance(state, Phase.DESIGN)
        state = advance(state, Phase.DESIGN, skip_reasons={"specification": "behavior is unchanged"})
        state = advance(state, Phase.READY)
        state = advance(state, Phase.EXECUTION)
        state = advance(state, Phase.VERIFICATION)
        with self.assertRaisesRegex(PhaseError, "Review Readiness"):
            advance(state, Phase.USER_REVIEW)
        state = advance(state, Phase.USER_REVIEW, readiness_passed=True)
        with self.assertRaisesRegex(PhaseError, "changes_requested"):
            advance(state, Phase.EXECUTION)
        state = advance(state, Phase.EXECUTION, changes_requested=True)
        self.assertIs(state.phase, Phase.EXECUTION)

    def test_new_scope_returns_user_review_to_requirements_explicitly(self):
        state = PhaseState(1, IssueKind.CHILD, Phase.USER_REVIEW)
        with self.assertRaisesRegex(PhaseError, "new-scope decision"):
            advance(state, Phase.REQUIREMENTS)
        state = advance(state, Phase.REQUIREMENTS, new_requirements=True)
        self.assertIs(state.phase, Phase.REQUIREMENTS)

    def test_verification_cannot_backtrack_to_execution_without_rework_decision(self):
        state = PhaseState(1, IssueKind.CHILD, Phase.VERIFICATION)
        with self.assertRaisesRegex(PhaseError, "BLOCKED_PHASE_REWORK_DECISION_REQUIRED"):
            advance(state, Phase.EXECUTION)

    def test_issue_closure_requires_user_approval_and_merge_or_parent_integration(self):
        child = PhaseState(9, IssueKind.CHILD, Phase.USER_REVIEW)
        with self.assertRaisesRegex(PhaseError, "explicit user approval"):
            advance(child, Phase.CLOSED, merged=True)
        with self.assertRaisesRegex(PhaseError, "PR is merged"):
            advance(child, Phase.CLOSED, user_approved=True)
        self.assertIs(advance(child, Phase.CLOSED, user_approved=True, merged=True).phase, Phase.CLOSED)
        parent = PhaseState(8, IssueKind.PARENT, Phase.INTEGRATION)
        with self.assertRaisesRegex(PhaseError, "Integration must pass"):
            advance(parent, Phase.USER_REVIEW)
        parent = advance(parent, Phase.USER_REVIEW, integration_passed=True)
        with self.assertRaisesRegex(PhaseError, "every child"):
            advance(parent, Phase.CLOSED, user_approved=True, all_children_merged=False)
        self.assertIs(advance(parent, Phase.CLOSED, user_approved=True, all_children_merged=True).phase,
                      Phase.CLOSED)

    def test_parent_cannot_enter_ready_before_the_issue_graph_is_validated(self):
        parent = PhaseState(26, IssueKind.PARENT, Phase.REQUIREMENTS)
        with self.assertRaisesRegex(PhaseError, "issue graph"):
            advance(parent, Phase.READY)
        self.assertIs(advance(parent, Phase.READY, issue_graph_validated=True).phase, Phase.READY)

    def test_invalid_phase_or_attention_labels_fail_closed(self):
        with self.assertRaisesRegex(PhaseError, "exactly one"):
            parse_phase_labels(["phase:execution", "phase:user-review"])
        with self.assertRaisesRegex(PhaseError, "unknown phase"):
            parse_phase_labels(["phase:review"])
        with self.assertRaisesRegex(PhaseError, "at most one"):
            parse_attention_labels(["attention:blocked", "attention:waiting-user"])


class PhaseEvidenceSchemaTests(unittest.TestCase):
    def payload(self):
        return {
            "schema": "PASES_PHASE_DECISION_V1",
            "repository": "octo/repo",
            "issue_number": 12,
            "issue_kind": "child",
            "from_phase": "requirements",
            "to_phase": "design",
            "adc_comment_id": 44,
            "adc_sha256": "a" * 64,
            "branch_ref": "issues/12",
            "commit_sha40": "b" * 40,
            "documents": [{"role": "design", "path": "docs/design/workflow-design.md",
                           "sha256": "c" * 64}],
            "skip_reasons": {"specification": "product behavior is unchanged"},
        }

    def test_phase_decision_uses_canonical_json_and_exact_schema(self):
        decision = PhaseDecision(self.payload())
        self.assertEqual(PhaseDecision.from_body(decision.body()), decision)
        self.assertEqual(decision.body().splitlines()[0], "PASES_PHASE_DECISION_V1")
        legacy_body = "PASES_PHASE_DECISION_V1\n" + json.dumps(
            self.payload(), sort_keys=True, separators=(",", ":"), ensure_ascii=True,
        ) + "\n"
        self.assertEqual(decision.body(), legacy_body)
        with self.assertRaisesRegex(PhaseEvidenceError, "format|canonical"):
            PhaseDecision.from_body("PASES_PHASE_DECISION_V1\n" + json.dumps(self.payload(), indent=2) + "\n")
        unknown = self.payload() | {"approved": True}
        with self.assertRaisesRegex(PhaseEvidenceError, "unknown or missing"):
            PhaseDecision(unknown).body()  # Serialization never bypasses model validation below.

    def test_phase_decision_v2_binds_active_restart_generation(self):
        payload = self.payload() | {
            "schema": "PASES_PHASE_DECISION_V2",
            "phase_generation_comment_id": 91,
            "phase_generation_sha256": "d" * 64,
        }
        decision = PhaseDecision(payload)
        self.assertEqual(decision.body().splitlines()[0], "PASES_PHASE_DECISION_V2")
        self.assertEqual(PhaseDecision.from_body(decision.body()), decision)
        for change in (
            {"phase_generation_comment_id": True},
            {"phase_generation_sha256": "not-a-digest"},
            {"phase_generation_comment_id": None},
        ):
            with self.assertRaises(PhaseEvidenceError):
                PhaseDecision(payload | change).body()

    def test_phase_decision_v3_binds_binding_scope_and_nullable_restart_generation(self):
        payload = self.payload() | {
            "schema": "PASES_PHASE_DECISION_V3",
            "phase_generation_comment_id": None,
            "phase_generation_sha256": None,
            "binding_sha256": "d" * 64,
            "scope_record_sha256": "e" * 64,
        }
        decision = PhaseDecision(payload)
        self.assertEqual(decision.body().splitlines()[0], "PASES_PHASE_DECISION_V3")
        self.assertEqual(PhaseDecision.from_body(decision.body()), decision)
        for change in (
            {"phase_generation_comment_id": 91},
            {"binding_sha256": "invalid"},
            {"scope_record_sha256": "invalid"},
        ):
            with self.subTest(change=change), self.assertRaises(PhaseEvidenceError):
                PhaseDecision(payload | change).body()

    def test_phase_restart_accepts_v3_receipt_with_exact_binding_and_comment_cutoff(self):
        applied = phase_restart.RestartRecord(
            91, phase_restart.APPLIED_SCHEMA,
            {"adc_comment_id": 44, "adc_sha256": "a" * 64},
            "exact applied body", 7, "2026-01-01T00:00:00Z",
        )
        binding_sha = "f" * 64
        decision = PhaseDecision(self.payload() | {
            "schema": "PASES_PHASE_DECISION_V3",
            "from_phase": "requirements",
            "to_phase": "specification",
            "phase_generation_comment_id": applied.comment_id,
            "phase_generation_sha256": applied.body_sha256,
            "binding_sha256": binding_sha,
            "scope_record_sha256": "e" * 64,
            "issue_kind": "single",
            "documents": [{"role": "specification", "path": "docs/specs/workflow-spec.md",
                           "sha256": "c" * 64}],
            "skip_reasons": {},
        })
        subject = SimpleNamespace(
            repository="octo/repo", issue_number=12, labels=("kind:single",),
            issue={"number": 12, "sub_issues_summary": {"total": 0}, "labels": []},
            branch_ref="issues/12", head_sha40="f" * 40,
            binding_sha256=binding_sha, verified_adc=SimpleNamespace(),
        )
        history = phase_restart._History((), ((92, decision, decision.body(), 7),))
        with patch("p_ases.phase_restart.is_ancestor", return_value=True), \
                patch("p_ases.phase_restart.verify_historical_phase_decision") as verify:
            result = phase_restart._verified_phase_after_restart(
                SimpleNamespace(repo="octo/repo"), subject, applied, history, Path("."),
            )
        self.assertIs(result, Phase.SPECIFICATION)
        verify.assert_called_once()
        self.assertEqual(verify.call_args.kwargs["comment_id"], 92)
        self.assertEqual(verify.call_args.kwargs["phase_generation"],
                         (applied.comment_id, applied.body_sha256))

    def test_phase_restart_distinguishes_v1_and_v3_receipt_subjects(self):
        legacy = PhaseDecision(self.payload())
        current = PhaseDecision(self.payload() | {
            "schema": "PASES_PHASE_DECISION_V3",
            "phase_generation_comment_id": None,
            "phase_generation_sha256": None,
            "binding_sha256": "d" * 64,
            "scope_record_sha256": "e" * 64,
            "commit_sha40": "c" * 40,
        })
        history = phase_restart._History(
            (), ((80, legacy, legacy.body(), 7), (81, current, current.body(), 7)),
        )
        result = phase_restart._validate_history(
            SimpleNamespace(repo="octo/repo"), {"number": 12, "id": 77}, 66, (), history,
            verified_adc=SimpleNamespace(),
        )
        self.assertEqual(result, [])
        duplicate = phase_restart._History(
            (), ((81, current, current.body(), 7), (82, current, current.body(), 7)),
        )
        with self.assertRaisesRegex(phase_restart.PhaseRestartError, "duplicate transition subject"):
            phase_restart._validate_history(
                SimpleNamespace(repo="octo/repo"), {"number": 12, "id": 77}, 66, (), duplicate,
                verified_adc=SimpleNamespace(),
            )

    def test_phase_decision_groups_separate_head_and_per_edge_scope_digest(self):
        base = self.payload() | {
            "schema": "PASES_PHASE_DECISION_V3",
            "phase_generation_comment_id": None,
            "phase_generation_sha256": None,
            "binding_sha256": "d" * 64,
            "scope_record_sha256": "e" * 64,
        }

        def row(comment_id: int, commit: str, scope: str):
            decision = PhaseDecision({**base, "commit_sha40": commit, "scope_record_sha256": scope})
            return comment_id, decision, decision.body(), 7

        pointer = SimpleNamespace(comment_id=base["adc_comment_id"], state="approved")
        verified = SimpleNamespace(pointer=pointer, contract=SimpleNamespace(sha256=base["adc_sha256"]))
        rows = (row(201, "b" * 40, "e" * 64), row(202, "b" * 40, "f" * 64),
                row(203, "c" * 40, "e" * 64))
        groups = _group_phase_decisions(rows, (verified,))
        self.assertEqual(len(groups), 1)
        current = groups[(base["adc_comment_id"], base["adc_sha256"], None, base["binding_sha256"])]
        self.assertEqual(set(current[(Phase.REQUIREMENTS, Phase.DESIGN)]["b" * 40]),
                         {"e" * 64, "f" * 64})
        self.assertEqual(set(current[(Phase.REQUIREMENTS, Phase.DESIGN)]["c" * 40]), {"e" * 64})
        with self.assertRaisesRegex(PhaseEvidenceError, "duplicates"):
            _group_phase_decisions((rows[0], row(204, "b" * 40, "e" * 64)), (verified,))

    def test_scope_record_digest_filters_unrelated_artifact_roles(self):
        module_record = {
            "basis_head_sha40": "a" * 40, "evidence_head_sha40": "b" * 40,
            "applied_comment_id": 301,
            "entries": ({"requirement": "REQ-F01-202", "artifact_role": "runtime-module",
                          "path": "runtime/p_ases/phase_restart.py", "classification": "edit",
                          "reason": "Track V3 Phase subjects."},),
        }
        guidance_record = {
            "basis_head_sha40": "a" * 40, "evidence_head_sha40": "b" * 40,
            "applied_comment_id": 302,
            "entries": ({"requirement": "REQ-F01-202", "artifact_role": "workflow-guidance",
                          "path": "workflow/skills/delivery-control/SKILL.md", "classification": "edit",
                          "reason": "Clarify receipt lifecycle."},),
        }
        spec_roles = {"specification"}
        design_roles = {"design", "runtime-module"}
        spec_digest = implementation_scope.phase_scope_digest(
            SimpleNamespace(records=(module_record,)), {"REQ-F01-202"},
            {"docs/specs/workflow-spec.md"}, spec_roles,
        )
        self.assertEqual(spec_digest, implementation_scope.phase_scope_digest(
            SimpleNamespace(records=(module_record, guidance_record)), {"REQ-F01-202"},
            {"docs/specs/workflow-spec.md"}, spec_roles,
        ))
        design_digest = implementation_scope.phase_scope_digest(
            SimpleNamespace(records=(module_record,)), {"REQ-F01-202"},
            {"docs/design/runtime-design.md"}, design_roles,
        )
        self.assertEqual(design_digest, implementation_scope.phase_scope_digest(
            SimpleNamespace(records=(module_record, guidance_record)), {"REQ-F01-202"},
            {"docs/design/runtime-design.md"}, design_roles,
        ))
        self.assertNotEqual(design_digest, implementation_scope.phase_scope_digest(
            SimpleNamespace(records=()), {"REQ-F01-202"},
            {"docs/design/runtime-design.md"}, design_roles,
        ))

    def test_ready_phase_scope_digest_binds_auxiliary_artifact_roles(self):
        from test_adc_intake import ADCPreflightTests

        contract = parse_adc(ADCPreflightTests().candidate(), "octo/repo", 1)
        module_record = {
            "basis_head_sha40": "a" * 40, "evidence_head_sha40": "b" * 40,
            "applied_comment_id": 301,
            "entries": ({"requirement": "REQ-01", "artifact_role": "runtime-module",
                         "path": "runtime/p_ases/feature.py", "classification": "edit",
                         "reason": "Track the implementation module."},),
        }
        status_record = {
            "basis_head_sha40": "a" * 40, "evidence_head_sha40": "b" * 40,
            "applied_comment_id": 302,
            "entries": ({"requirement": "REQ-01", "artifact_role": "status",
                         "path": "docs/status/issue.md", "classification": "edit",
                         "reason": "Track the delivery status."},),
        }
        without_status = SimpleNamespace(records=(module_record,))
        with_status = SimpleNamespace(records=(module_record, status_record))

        self.assertEqual(
            implementation_scope.phase_scope_digest_for_edge(
                without_status, contract, "requirements", "specification",
            ),
            implementation_scope.phase_scope_digest_for_edge(
                with_status, contract, "requirements", "specification",
            ),
        )
        self.assertNotEqual(
            implementation_scope.phase_scope_digest_for_edge(without_status, contract, "design", "ready"),
            implementation_scope.phase_scope_digest_for_edge(with_status, contract, "design", "ready"),
        )
        self.assertEqual(
            implementation_scope.phase_scope_digest_for_edge(
                without_status, contract, "design", "ready", legacy=True,
            ),
            implementation_scope.phase_scope_digest_for_edge(
                with_status, contract, "design", "ready", legacy=True,
            ),
        )

    def test_phase_decision_rejects_boolean_numbers_unsafe_paths_and_wrong_skip_edges(self):
        for change in (
            {"issue_number": True},
            {"documents": [{"role": "design", "path": "docs/design/../secret.md", "sha256": "c" * 64}]},
            {"documents": [{"role": "specification", "path": "docs/design/workflow-design.md", "sha256": "c" * 64}]},
            {"skip_reasons": {}},
        ):
            payload = self.payload() | change
            with self.subTest(change=change), self.assertRaises(PhaseEvidenceError):
                PhaseDecision(payload).body()


class PhaseEvidenceReadbackTests(unittest.TestCase):
    def setUp(self):
        self.decision = PhaseDecision(PhaseEvidenceSchemaTests().payload())
        self.base = {
            "id": 88,
            "body": self.decision.body(),
            "created_at": "2026-10-12T10:00:00Z",
            "updated_at": "2026-10-12T10:00:00Z",
            "issue_url": "https://api.github.com/repos/octo/repo/issues/12",
            "html_url": "https://github.com/octo/repo/issues/12#issuecomment-88",
            "url": "https://api.github.com/repos/octo/repo/issues/comments/88",
            "user": {"id": 101, "login": "octo", "type": "User", "avatar_url": "https://a"},
        }

    def test_readback_ignores_volatile_profile_urls_and_login_case(self):
        class Fake:
            repo = "octo/repo"

            def __init__(self, base):
                self.rows = []
                self.base = base
                self.direct_count = 0
                self.list_count = 0

            def authenticated_user(self):
                return {"id": 101, "login": "Octo", "type": "User"}

            def issue_comment(self, _number, _comment_id):
                self.direct_count += 1
                row = copy.deepcopy(self.base)
                row["user"]["avatar_url"] = f"https://profile/{self.direct_count}"
                if self.direct_count == 2:
                    row["user"]["login"] = "OCTO"
                return row

            def issue_comments(self, _number):
                self.list_count += 1
                row = copy.deepcopy(self.base)
                row["user"]["avatar_url"] = "https://profile/list"
                row["user"]["login"] = "oCtO"
                return [row]

        parsed = _readback(Fake(self.base), 12, 88, self.decision.body())
        self.assertEqual(parsed, self.decision)

    def test_readback_rejects_comment_edit_and_duplicate_transition_subject(self):
        class Fake:
            repo = "octo/repo"

            def __init__(self, base, *, edit=False, duplicate=False):
                self.base, self.edit, self.duplicate = base, edit, duplicate
                self.direct_count = 0

            def authenticated_user(self):
                return {"id": 101, "login": "octo", "type": "User"}

            def issue_comment(self, _number, _comment_id):
                self.direct_count += 1
                row = copy.deepcopy(self.base)
                if self.edit and self.direct_count == 2:
                    row["updated_at"] = "2026-10-12T10:01:00Z"
                return row

            def issue_comments(self, _number):
                rows = [copy.deepcopy(self.base)]
                if self.duplicate:
                    duplicate = copy.deepcopy(self.base)
                    duplicate["id"] = 89
                    rows.append(duplicate)
                return rows

        with self.assertRaisesRegex(PhaseEvidenceError, "edited"):
            _readback(Fake(self.base, edit=True), 12, 88, self.decision.body())
        with self.assertRaisesRegex(PhaseEvidenceError, "duplicated or stale"):
            _readback(Fake(self.base, duplicate=True), 12, 88, self.decision.body())

    def test_readback_requires_authenticated_positive_user_identity(self):
        class Fake:
            repo = "octo/repo"

            def __init__(self, user):
                self.user = user

            def authenticated_user(self):
                return {"id": 101, "login": "octo", "type": "User"}

            def issue_comment(self, _number, _comment_id):
                row = copy.deepcopy(self_row)
                row["user"] = copy.deepcopy(self.user)
                return row

            def issue_comments(self, _number):
                row = self.issue_comment(_number, 88)
                return [row]

        self_row = self.base
        for user in (
            {"id": 102, "login": "octo", "type": "User"},
            {"id": True, "login": "octo", "type": "User"},
            {"id": 101, "login": "octo", "type": "Bot"},
        ):
            with self.subTest(user=user), self.assertRaisesRegex(
                    PhaseEvidenceError, "authenticated GitHub user"):
                _readback(Fake(user), 12, 88, self.decision.body())

    def test_readback_requires_two_complete_stable_snapshots_and_exact_issue_urls(self):
        class Fake:
            repo = "octo/repo"

            def __init__(self, *, second_cycle_edit=False, wrong_html_url=False):
                self.list_count = 0
                self.second_cycle_edit = second_cycle_edit
                self.wrong_html_url = wrong_html_url

            def authenticated_user(self):
                return {"id": 101, "login": "octo", "type": "User"}

            def issue_comment(_self, _number, _comment_id):
                row = copy.deepcopy(self.base)
                if _self.wrong_html_url:
                    row["html_url"] = "https://github.com/octo/other/issues/12#issuecomment-88"
                return row

            def issue_comments(_self, _number):
                _self.list_count += 1
                row = copy.deepcopy(self.base)
                if _self.second_cycle_edit and _self.list_count == 2:
                    row["updated_at"] = "2026-10-12T10:01:00Z"
                return [row]

        with self.assertRaisesRegex(PhaseEvidenceError, "edited"):
            _readback(Fake(second_cycle_edit=True), 12, 88, self.decision.body())
        with self.assertRaisesRegex(PhaseEvidenceError, "html_url"):
            _readback(Fake(wrong_html_url=True), 12, 88, self.decision.body())

    def test_receipt_subject_distinguishes_approved_adc_generations(self):
        payload = self.decision.payload
        newer = payload | {"adc_comment_id": payload["adc_comment_id"] + 1,
                           "adc_sha256": "e" * 64}
        self.assertNotEqual(_receipt_subject(payload), _receipt_subject(newer))


class PhaseEvidenceActivationTests(unittest.TestCase):
    def setUp(self):
        self.repo = "puchinya/ai-agent-workflow"
        self.activation = ConsumerActivationRecord(
            repository=self.repo, activation_issue_number=25, proposed_adc_comment_id=300,
            proposed_adc_sha256="c" * 64, proposed_adc_state="draft", adc_comment_id=301,
            adc_sha256="c" * 64, activation_profile_sha256="d" * 64, setup_pr_number=44,
            setup_pr_id=445, merge_commit_sha40="b" * 40, merged_at="2026-10-11T01:29:00Z",
            merger_id=9, merger_login="repo-admin", merger_type="User", approval_comment_id=302,
            predecessor_record_id=None,
            required_check_runs=(RequiredCheckEvidence(
                700, "ci", 15368, "b" * 40, "2026-10-11T01:20:00Z", "2026-10-11T01:21:00Z",
                "2026-10-11T01:22:00Z", "completed", "success",
            ),), record_created_at="2026-10-11T01:30:00Z",
        )
        self.gate = GateSelection(
            self.repo, 40, PASES_POLICY, "2026-10-11T02:00:00Z", 999,
            self.activation.sha256, 25,
        )

        class Fake:
            repo = self.repo

            def issue(_self, _number):
                return {"number": 40, "pull_request": None, "created_at": "2026-10-11T01:45:00Z"}

        self.github = Fake()

    def test_requires_gate_selection_bound_to_exact_activation_and_post_activation_issue(self):
        with patch("p_ases.phase_evidence.read_consumer_activation_history", return_value=[(self.activation, 999)]), \
                patch("p_ases.phase_evidence.read_gate_selection", return_value=(302, self.gate, "body")):
            _check_activation(self.github, 40)

        history_call = patch("p_ases.phase_evidence.read_consumer_activation_history",
                             return_value=[(self.activation, 999)])
        with history_call as read_history, \
                patch("p_ases.phase_evidence.read_gate_selection", return_value=(302, self.gate, "body")):
            _check_activation(self.github, 40)
        read_history.assert_called_once_with(
            self.github, self.repo, 25, through_record_id=999,
        )

        stale_gate = GateSelection(
            self.repo, 40, PASES_POLICY, "2026-10-11T02:00:00Z", 998,
            self.activation.sha256, 25,
        )
        with patch("p_ases.phase_evidence.read_consumer_activation_history", return_value=[(self.activation, 999)]), \
                patch("p_ases.phase_evidence.read_gate_selection", return_value=(302, stale_gate, "body")):
            with self.assertRaisesRegex(PhaseEvidenceError, "Gate Selection"):
                _check_activation(self.github, 40)

    def test_rejects_issue_created_before_activation(self):
        self.github.issue = lambda _number: {
            "number": 40, "pull_request": None, "created_at": "2026-10-11T01:00:00Z",
        }
        with patch("p_ases.phase_evidence.read_consumer_activation_history", return_value=[(self.activation, 999)]), \
                patch("p_ases.phase_evidence.read_gate_selection", return_value=(302, self.gate, "body")):
            with self.assertRaisesRegex(PhaseEvidenceError, "Gate Selection"):
                _check_activation(self.github, 40)


class ReadyTraceabilityTests(unittest.TestCase):
    DECLARED = {
        "specification": ("docs/specs/workflow-spec.md",),
        "design": ("docs/design/workflow-design.md",),
        "test-oracle": ("docs/testing/workflow-tests.md", "docs/testing/traceability.md"),
    }

    def test_ready_requires_linked_design_oracle_test_and_existing_source(self):
        matrix = (ROOT / "docs/testing/traceability.md").read_bytes()

        class Fake:
            def regular_content_at_ref(self, path, _commit):
                local = ROOT / path
                if not local.is_file():
                    raise GitHubError("missing")
                return local.read_bytes()

        _validate_ready_traceability(ROOT, "docs/testing/traceability.md", matrix, Fake(),
                                     "b" * 40, ("REQ-WF-001",), self.DECLARED, {})
        with self.assertRaisesRegex(PhaseEvidenceError, "does not cover"):
            _validate_ready_traceability(ROOT, "docs/testing/traceability.md", matrix, Fake(),
                                         "b" * 40, ("REQ-UNKNOWN-999",), self.DECLARED, {})

    def test_ready_requires_actual_local_links_for_each_traceability_identity(self):
        matrix = (ROOT / "docs/testing/traceability.md").read_bytes().replace(
            b"[DES-WF-001](../design/workflow-design.md#des-wf-001)", b"[DES-WF-001]",
        )

        class Fake:
            def regular_content_at_ref(self, path, _commit):
                local = ROOT / path
                if not local.is_file():
                    raise GitHubError("missing")
                return local.read_bytes()

        with self.assertRaisesRegex(PhaseEvidenceError, "linked design|needs one linked"):
            _validate_ready_traceability(ROOT, "docs/testing/traceability.md", matrix, Fake(),
                                         "b" * 40, ("REQ-WF-001",), self.DECLARED, {})

    def test_ready_rejects_nonexistent_link_targets_and_missing_anchors(self):
        source = (ROOT / "docs/testing/traceability.md").read_bytes()

        class Fake:
            def regular_content_at_ref(self, path, _commit):
                local = ROOT / path
                if not local.is_file():
                    raise GitHubError("missing")
                return local.read_bytes()

        class MissingCommittedDesign(Fake):
            def regular_content_at_ref(self, path, _commit):
                if path == "docs/design/workflow-design.md":
                    raise GitHubError("missing from commit")
                return super().regular_content_at_ref(path, _commit)

        with self.assertRaisesRegex(PhaseEvidenceError, "branch commit"):
            _validate_ready_traceability(ROOT, "docs/testing/traceability.md", source,
                                         MissingCommittedDesign(), "b" * 40,
                                         ("REQ-WF-001",), self.DECLARED, {})
        missing_anchor = source.replace(b"#des-wf-001)", b"#des-wf-999)")
        with self.assertRaisesRegex(PhaseEvidenceError, "anchor #des-wf-999"):
            _validate_ready_traceability(ROOT, "docs/testing/traceability.md", missing_anchor, Fake(),
                                         "b" * 40, ("REQ-WF-001",), self.DECLARED, {})

    def test_markdown_anchor_scan_ignores_examples_and_comments(self):
        anchors = _markdown_anchors(
            b"```html\n<a id=\"fake-anchor\"></a>\n```\n<!-- <a id=\"also-fake\"> -->\n"
            b"<a id=\"real-anchor\"></a>\n## A real heading\n",
        )
        self.assertEqual(anchors, {"real-anchor", "a-real-heading"})


class PhaseEvidenceCollectionTests(unittest.TestCase):
    def make_repository(self, root: Path, *, staged: bool = False) -> tuple[str, VerifiedADC]:
        repository = "puchinya/ai-agent-workflow"
        files = {
            ".gitignore": b".p_ases/\n",
            "docs/specs/product.md": b'<a id="req-01"></a>\n# Product specification\n',
        }
        if not staged:
            files.update({
            "docs/design/system.md": b'<a id="des-wf-001"></a>\n# Technical design\n',
            "docs/testing/oracle.md": b'<a id="ora-wf-001"></a>\n<a id="tst-wf-001"></a>\n# Independent Oracle\n',
            "docs/testing/traceability.md": (
                b"# Traceability\n\n"
                b"| REQ | DES | Oracle | Test | Evidence |\n|---|---|---|---|---|\n"
                b"| [REQ-01](../specs/product.md#req-01) | [DES-WF-001](../design/system.md#des-wf-001) | "
                b"[ORA-WF-001](oracle.md#ora-wf-001) | [TST-WF-001](oracle.md#tst-wf-001) | "
                b"[test source](../../tests/test_dummy.py) |\n"
            ),
            })
        for relative, content in files.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        test_source = root / "tests/test_dummy.py"
        test_source.parent.mkdir(parents=True, exist_ok=True)
        test_source.write_bytes(b"def test_dummy():\n    assert True\n")
        for command in (
            ["git", "init", "-b", "issues/40"],
            ["git", "add", "."],
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "commit", "-m", "phase evidence fixtures"],
        ):
            subprocess.run(command, cwd=root, check=True, capture_output=True)
        commit_sha = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True,
        ).stdout.strip()
        adc = adc_bytes(repository, issue=40).replace(
            b"Runtime and tests are created; product behavior is unchanged.",
            b"- Specification: docs/specs/product.md\n"
            b"- Design: docs/design/system.md\n"
            b"- Testing: docs/testing/oracle.md, docs/testing/traceability.md",
        )
        contract = parse_adc(adc, repository, 40)
        verified = VerifiedADC(contract, ADCPointer(88, contract.sha256, len(adc), "approved"))
        binding = ExecutionBinding(repository, 40, verified.pointer.comment_id, contract.sha256,
                                   "main", commit_sha, "issues/40", str(root.resolve()), commit_sha)
        write_binding(root / ".p_ases/state/40/execution-binding.json", binding)
        return repository, verified

    def commit(self, root: Path, message: str) -> str:
        subprocess.run(["git", "add", "docs", "tests"], cwd=root, check=True, capture_output=True)
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        "commit", "-m", message], cwd=root, check=True, capture_output=True)
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True,
                              capture_output=True, text=True).stdout.strip()

    def fake_github(self, root: Path, repository: str):
        class FakeGitHub:
            repo = repository

            def __init__(self):
                self.phase = Phase.REQUIREMENTS
                self.comments: list[dict[str, object]] = []

            def issue(self, number):
                return {
                    "number": number, "state": "open", "pull_request": None,
                    "comments": len(self.comments),
                    "repository_url": f"https://api.github.com/repos/{repository}",
                    "sub_issues_summary": {"total": 0}, "labels": [{"name": "kind:single"}, {"name": f"phase:{self.phase.value}"}],
                }

            def branch(self, branch):
                sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True,
                                     capture_output=True, text=True).stdout.strip()
                return {"name": branch, "commit": {"sha": sha}}

            def regular_content_at_ref(self, path, ref):
                return subprocess.run(["git", "show", f"{ref}:{path}"], cwd=root,
                                      check=True, capture_output=True).stdout

            def authenticated_user(self):
                return {"id": 101, "login": "tester", "type": "User"}

            def issue_comments(self, _number):
                return copy.deepcopy(self.comments)

            def issue_comment(self, _number, comment_id):
                found = [row for row in self.comments if row["id"] == comment_id]
                if len(found) != 1:
                    raise GitHubError("missing test comment")
                return copy.deepcopy(found[0])

            def create_issue_comment(self, number, body):
                comment_id = 100 + len(self.comments)
                self.comments.append({
                    "id": comment_id, "body": body,
                    "created_at": "2026-10-13T00:00:00Z", "updated_at": "2026-10-13T00:00:00Z",
                    "issue_url": f"https://api.github.com/repos/{repository}/issues/{number}",
                    "html_url": f"https://github.com/{repository}/issues/{number}#issuecomment-{comment_id}",
                    "url": f"https://api.github.com/repos/{repository}/issues/comments/{comment_id}",
                    "user": {"id": 101, "login": "tester", "type": "User"},
                })
                return {"id": comment_id}

        return FakeGitHub()

    def test_historical_v3_ready_receipt_accepts_legacy_scope_digest(self):
        from p_ases.implementation_scope import EMPTY_CHAIN_SHA256, ScopeRecordHistory

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, verified = self.make_repository(root)
            github = self.fake_github(root, repository)
            commit = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=root, check=True,
                capture_output=True, text=True,
            ).stdout.strip()
            binding = read_binding(root / ".p_ases/state/40/execution-binding.json")
            documents = [
                {"role": "design", "path": "docs/design/system.md",
                 "sha256": hashlib.sha256((root / "docs/design/system.md").read_bytes()).hexdigest()},
                {"role": "test-oracle", "path": "docs/testing/traceability.md",
                 "sha256": hashlib.sha256((root / "docs/testing/traceability.md").read_bytes()).hexdigest()},
            ]
            decision = PhaseDecision({
                "schema": "PASES_PHASE_DECISION_V3", "repository": repository,
                "issue_number": 40, "issue_kind": IssueKind.SINGLE.value,
                "from_phase": Phase.DESIGN.value, "to_phase": Phase.READY.value,
                "adc_comment_id": verified.pointer.comment_id,
                "adc_sha256": verified.contract.sha256, "branch_ref": "issues/40",
                "commit_sha40": commit, "documents": documents, "skip_reasons": {},
                "phase_generation_comment_id": None, "phase_generation_sha256": None,
                "binding_sha256": binding_digest(binding), "scope_record_sha256": "f" * 64,
            })
            declared = {
                "specification": [], "design": ["docs/design/system.md"],
                "test-oracle": ["docs/testing/traceability.md"],
                "test": [], "sources": [], "modules": [],
            }
            calls = []

            def digest(*_args, legacy=False, **_kwargs):
                calls.append(legacy)
                return "f" * 64 if legacy else "e" * 64

            with (patch("p_ases.phase_evidence._has_implementation_boundaries", return_value=True),
                  patch("p_ases.implementation_scope.verify_scope_record_history",
                        return_value=ScopeRecordHistory(
                            EMPTY_CHAIN_SHA256, (), (), (), (), (), (),
                        )),
                  patch("p_ases.phase_evidence._scope_digest_for_commit", side_effect=digest),
                  patch("p_ases.phase_evidence._effective_artifact_impacts",
                        return_value=(declared, {})),
                  patch("p_ases.phase_evidence._validate_ready_traceability", return_value={}),
                  patch("p_ases.phase_evidence.is_ancestor", return_value=True)):
                verify_historical_phase_decision(
                    github, root, 40, decision, verified_adc=verified,
                    issue_kind=IssueKind.SINGLE, branch_ref="issues/40", current_sha40=commit,
                    phase_generation=None, comment_id=301,
                )

            self.assertEqual(calls, [False, True])

    def test_ready_refresh_appends_current_head_receipt_and_exact_repeat_is_noop(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, verified = self.make_repository(root)
            github = self.fake_github(root, repository)
            github.phase = Phase.READY
            github.issue_body = "# Issue 40\nStable body.\n"
            baseline_sha = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=root, check=True,
                capture_output=True, text=True,
            ).stdout.strip()
            document_path = "docs/testing/oracle.md"
            document_sha = hashlib.sha256((root / document_path).read_bytes()).hexdigest()
            documents = [{"role": "test-oracle", "path": document_path, "sha256": document_sha}]
            baseline = PhaseDecision({
                "schema": "PASES_PHASE_DECISION_V1",
                "repository": repository,
                "issue_number": 40,
                "issue_kind": IssueKind.SINGLE.value,
                "from_phase": Phase.REQUIREMENTS.value,
                "to_phase": Phase.READY.value,
                "adc_comment_id": verified.pointer.comment_id,
                "adc_sha256": verified.contract.sha256,
                "branch_ref": "issues/40",
                "commit_sha40": baseline_sha,
                "documents": documents,
                "skip_reasons": {"specification": "not required", "design": "not required"},
            })
            github.comments.append({"id": 90, "body": baseline.body()})
            (root / "notes.txt").write_text("unrelated committed work\n", encoding="utf-8")
            subprocess.run(["git", "add", "notes.txt"], cwd=root, check=True, capture_output=True)
            subprocess.run(
                ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "commit", "-m", "unrelated work after ready"],
                cwd=root, check=True, capture_output=True,
            )

            def context_for_head(*_args, **_kwargs):
                commit = subprocess.run(
                    ["git", "rev-parse", "HEAD"], cwd=root, check=True,
                    capture_output=True, text=True,
                ).stdout.strip()
                issue = github.issue(40)
                issue["body"] = github.issue_body
                return VerifiedOrdinaryIssueContext(
                    issue, verified, IssueKind.SINGLE, "issues/40", commit, True,
                )

            def current_decision(_github, _root, _issue_number, context):
                payload = dict(baseline.payload)
                payload["commit_sha40"] = context.commit_sha40
                return Phase.REQUIREMENTS, {"specification": "not required", "design": "not required"}, PhaseDecision(payload)

            with patch("p_ases.phase_evidence.verify_ordinary_issue_context", side_effect=context_for_head), \
                    patch("p_ases.phase_evidence._ready_decision_for_context", side_effect=current_decision), \
                    patch("p_ases.phase_evidence._find_receipt", return_value=(90, baseline)):
                comment_id, record, status = refresh_ready_phase_evidence(github, root, 40)
                self.assertEqual(status, "REFRESHED")
                self.assertEqual(comment_id, 101)
                self.assertIsInstance(record, ReadyPhaseRefresh)
                self.assertEqual(record.payload["predecessor_comment_id"], 90)
                self.assertEqual(record.payload["commit_sha40"], context_for_head().commit_sha40)
                self.assertEqual(github.phase, Phase.READY)

                context = context_for_head()
                ready = verify_ready_preparation(
                    github, root, 40, IssueKind.SINGLE, verified_context=context,
                )
                self.assertEqual(ready.payload["commit_sha40"], context.commit_sha40)
                repeated_id, repeated, repeated_status = refresh_ready_phase_evidence(github, root, 40)
                self.assertEqual((repeated_id, repeated, repeated_status), (comment_id, record, "NOOP"))
                others = [name for name in record.payload["labels"] if not name.startswith("kind:")]
                unlabeled = ReadyPhaseRefresh({**record.payload, "labels": others})
                self.assertEqual(unlabeled, ReadyPhaseRefresh.from_body(unlabeled.body()))
                for kinds in (["kind:child"], ["kind:epic"], ["kind:child", "kind:single"], ["kind:parent"]):
                    with self.subTest(kinds=kinds), self.assertRaisesRegex(PhaseEvidenceError, "ready-phase label set"):
                        ReadyPhaseRefresh({**record.payload, "labels": sorted([*others, *kinds])}).body()
                self.assertEqual(["phase:ready"], _ready_labels(
                    {**github.issue(40), "labels": [{"name": "phase:ready"}]}, IssueKind.SINGLE))
                with self.assertRaisesRegex(PhaseEvidenceError, "exact open ready-phase"):
                    _ready_labels(github.issue(40), IssueKind.CHILD)
                self.assertEqual(len([row for row in github.comments if "PASES_PHASE_READY_REFRESH_V1" in row["body"]]), 1)

                github.issue_body = "# Issue 40\nChanged body.\n"
                with self.assertRaisesRegex(PhaseEvidenceError, "stale or changed"):
                    refresh_ready_phase_evidence(github, root, 40)
                self.assertEqual(len(github.comments), 2)

                github.issue_body = "# Issue 40\nStable body.\n"
                refresh_index = next(index for index, row in enumerate(github.comments) if row["id"] == comment_id)
                github.comments[refresh_index]["body"] += "edited"
                with self.assertRaises(PhaseEvidenceError):
                    refresh_ready_phase_evidence(github, root, 40)
                self.assertEqual(len(github.comments), 2)

    def test_collection_binds_approved_adc_and_artifacts_to_regular_branch_blobs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, verified = self.make_repository(root)
            github = self.fake_github(root, repository)
            commit_sha = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True,
            ).stdout.strip()
            with patch("p_ases.phase_evidence._check_activation"), \
                    patch("p_ases.phase_evidence.verify_adc", return_value=verified):
                decision, _issue, _adc, branch, commit = _collect_payload(
                    github, root, 40, Phase.REQUIREMENTS, Phase.SPECIFICATION, {},
                )
            self.assertEqual((branch, commit), ("issues/40", commit_sha))
            self.assertEqual(decision.payload["adc_sha256"], verified.contract.sha256)
            self.assertEqual([row["path"] for row in decision.payload["documents"]], [
                "docs/specs/product.md",
            ])

    def test_active_restart_generation_uses_v2_phase_decision(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, verified = self.make_repository(root)
            github = self.fake_github(root, repository)
            generation = PhaseGeneration(91, "d" * 64, verified.pointer.comment_id,
                                         verified.contract.sha256, 1, verified.pointer.comment_id,
                                         "e" * 64)
            with patch("p_ases.phase_evidence._check_activation"), \
                    patch("p_ases.phase_evidence.verify_adc", return_value=verified), \
                    patch("p_ases.phase_restart.current_phase_generation", return_value=generation):
                decision, *_ = _collect_payload(
                    github, root, 40, Phase.REQUIREMENTS, Phase.SPECIFICATION, {},
                )
        self.assertEqual(decision.payload["schema"], "PASES_PHASE_DECISION_V2")
        self.assertEqual(decision.payload["phase_generation_comment_id"], 91)
        self.assertEqual(decision.payload["phase_generation_sha256"], "d" * 64)
        self.assertEqual(PhaseDecision.from_body(decision.body()), decision)

    def test_artifact_impact_parser_accepts_canonical_braced_path_list(self):
        with tempfile.TemporaryDirectory() as temporary:
            repository, verified = self.make_repository(Path(temporary))
            original = (
                b"- Specification: docs/specs/product.md\n"
                b"- Design: docs/design/system.md\n"
                b"- Testing: docs/testing/oracle.md, docs/testing/traceability.md"
            )
            compact = (
                b"Canonical: docs/specs/product.md, docs/design/system.md, "
                b"docs/testing/{pases-lifecycle-tests,runtime-tests,traceability}.md; "
                b"runtime/p_ases/phase_evidence.py"
            )
            content = verified.contract.content.replace(original, compact)
            contract = parse_adc(content, repository, 40)
            canonical = VerifiedADC(contract, ADCPointer(88, contract.sha256, len(content), "approved"))
            paths, reasons = _artifact_impacts(canonical)
        self.assertEqual(paths, {
            "specification": ("docs/specs/product.md",),
            "design": ("docs/design/system.md",),
            "test-oracle": (
                "docs/testing/pases-lifecycle-tests.md", "docs/testing/runtime-tests.md",
                "docs/testing/traceability.md",
            ),
        })
        self.assertEqual(reasons, {})

    def test_artifact_impact_parser_accepts_test_oracle_heading(self):
        with tempfile.TemporaryDirectory() as temporary:
            repository, verified = self.make_repository(Path(temporary))
            original = (
                b"- Specification: docs/specs/product.md\n"
                b"- Design: docs/design/system.md\n"
                b"- Testing: docs/testing/oracle.md, docs/testing/traceability.md"
            )
            compatible = original.replace(b"- Testing:", b"- Test Oracles and traceability:")
            content = verified.contract.content.replace(original, compatible)
            contract = parse_adc(content, repository, 40)
            candidate = VerifiedADC(
                contract, ADCPointer(88, contract.sha256, len(content), "approved"),
            )
            paths, reasons = _artifact_impacts(candidate)
        self.assertEqual(paths["test-oracle"], ("docs/testing/oracle.md", "docs/testing/traceability.md"))
        self.assertEqual(reasons, {})

    def test_phase_evidence_accepts_incremental_spec_design_then_ready_documents(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, verified = self.make_repository(root, staged=True)
            github = self.fake_github(root, repository)
            with patch("p_ases.phase_evidence._check_activation"), \
                    patch("p_ases.phase_evidence.verify_adc", return_value=verified):
                specification, *_ = _collect_payload(
                    github, root, 40, Phase.REQUIREMENTS, Phase.SPECIFICATION, {},
                )
                github.comments.append({
                    "id": 100, "body": specification.body(),
                    "created_at": "2026-10-13T00:00:00Z", "updated_at": "2026-10-13T00:00:00Z",
                    "issue_url": "https://api.github.com/repos/puchinya/ai-agent-workflow/issues/40",
                    "html_url": "https://github.com/puchinya/ai-agent-workflow/issues/40#issuecomment-100",
                    "url": "https://api.github.com/repos/puchinya/ai-agent-workflow/issues/comments/100",
                    "user": {"id": 101, "login": "tester", "type": "User"},
                })

                design = root / "docs/design/system.md"
                design.parent.mkdir(parents=True)
                design.write_bytes(b'<a id="des-wf-001"></a>\n# Technical design\n')
                github.phase = Phase.SPECIFICATION
                self.commit(root, "complete design after specification")
                design_decision, *_ = _collect_payload(
                    github, root, 40, Phase.SPECIFICATION, Phase.DESIGN, {},
                )
                github.comments.append({
                    "id": 101, "body": design_decision.body(),
                    "created_at": "2026-10-13T00:01:00Z", "updated_at": "2026-10-13T00:01:00Z",
                    "issue_url": "https://api.github.com/repos/puchinya/ai-agent-workflow/issues/40",
                    "html_url": "https://github.com/puchinya/ai-agent-workflow/issues/40#issuecomment-101",
                    "url": "https://api.github.com/repos/puchinya/ai-agent-workflow/issues/comments/101",
                    "user": {"id": 101, "login": "tester", "type": "User"},
                })

                testing = root / "docs/testing/oracle.md"
                testing.parent.mkdir(parents=True)
                testing.write_bytes(
                    b'<a id="ora-wf-001"></a>\n<a id="tst-wf-001"></a>\n# Oracle\n',
                )
                traceability = root / "docs/testing/traceability.md"
                traceability.write_bytes(
                    b"| REQ | DES | Oracle | Test | Evidence |\n|---|---|---|---|---|\n"
                    b"| [REQ-01](../specs/product.md#req-01) | [DES-WF-001](../design/system.md#des-wf-001) | "
                    b"[ORA-WF-001](oracle.md#ora-wf-001) | [TST-WF-001](oracle.md#tst-wf-001) | "
                    b"[test source](../../tests/test_dummy.py) |\n",
                )
                github.phase = Phase.DESIGN
                self.commit(root, "complete test oracle after design")
                complete_history = copy.deepcopy(github.comments)
                github.comments = [row for row in github.comments if row["id"] != 100]
                with self.assertRaisesRegex(PhaseEvidenceError, "predecessor phase receipt is missing"):
                    _collect_payload(github, root, 40, Phase.DESIGN, Phase.READY, {})
                github.comments = complete_history
                ready, *_ = _collect_payload(github, root, 40, Phase.DESIGN, Phase.READY, {})
                github.create_issue_comment(40, ready.body())
                github.phase = Phase.READY
                self.assertEqual(verify_ready_preparation(
                    github, root, 40, IssueKind.SINGLE,
                ), ready)

                with patch("p_ases.phase_evidence._check_activation"), \
                        patch("p_ases.phase_evidence.verify_adc", return_value=verified):
                    context = verify_ordinary_issue_context(
                        github, root, 40, IssueKind.SINGLE, require_binding=True,
                    )
                self.assertIsInstance(context, VerifiedOrdinaryIssueContext)
                with patch("p_ases.phase_evidence.verify_ordinary_issue_context",
                           side_effect=AssertionError("repeated complete history read")):
                    self.assertEqual(verify_ready_preparation(
                        github, root, 40, IssueKind.SINGLE, verified_context=context,
                    ), ready)

            self.assertEqual({row["path"] for row in specification.payload["documents"]},
                             {"docs/specs/product.md"})
            self.assertEqual({row["path"] for row in design_decision.payload["documents"]},
                             {"docs/specs/product.md", "docs/design/system.md"})
            self.assertEqual({row["path"] for row in ready.payload["documents"]}, {
                "docs/specs/product.md", "docs/design/system.md", "docs/testing/oracle.md",
                "docs/testing/traceability.md",
            })

    def test_changed_specification_blocks_design_until_requirements_and_adc_are_reapproved(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, verified = self.make_repository(root, staged=True)
            github = self.fake_github(root, repository)
            with patch("p_ases.phase_evidence._check_activation"), \
                    patch("p_ases.phase_evidence.verify_adc", return_value=verified):
                specification, *_ = _collect_payload(
                    github, root, 40, Phase.REQUIREMENTS, Phase.SPECIFICATION, {},
                )
                github.create_issue_comment(40, specification.body())
                (root / "docs/specs/product.md").write_bytes(
                    b'<a id="req-01"></a>\n# Revised product specification\n',
                )
                design = root / "docs/design/system.md"
                design.parent.mkdir(parents=True)
                design.write_bytes(b'<a id="des-wf-001"></a>\n# Technical design\n')
                self.commit(root, "change specification after its phase receipt")
                github.phase = Phase.SPECIFICATION
                with self.assertRaisesRegex(PhaseEvidenceError, "previously completed.*changed"):
                    _collect_payload(github, root, 40, Phase.SPECIFICATION, Phase.DESIGN, {})

    def test_new_approved_adc_generation_can_reenter_the_same_phase_transition(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, old_verified = self.make_repository(root)
            github = self.fake_github(root, repository)
            with patch("p_ases.phase_evidence._check_activation"), \
                    patch("p_ases.phase_evidence.verify_adc", return_value=old_verified):
                old_receipt, *_ = _collect_payload(
                    github, root, 40, Phase.REQUIREMENTS, Phase.SPECIFICATION, {},
                )
                github.create_issue_comment(40, old_receipt.body())

                newer_bytes = adc_bytes(repository, issue=40).replace(
                    b"Runtime and tests are created; product behavior is unchanged.",
                    b"- Specification: docs/specs/product.md\n"
                    b"- Design: docs/design/system.md\n"
                    b"- Testing: docs/testing/oracle.md, docs/testing/traceability.md",
                ).replace(b"Add the scoped core modules.", b"Add the revised scoped core modules.")
                newer_contract = parse_adc(newer_bytes, repository, 40)
                newer_verified = VerifiedADC(
                    newer_contract, ADCPointer(89, newer_contract.sha256, len(newer_bytes), "approved"),
                )
                binding_path = root / ".p_ases/state/40/execution-binding.json"
                old_binding = read_binding(binding_path)
                original_pr_binding = PRBinding(
                    repository, 40, old_verified.pointer.comment_id, old_verified.contract.sha256,
                    old_binding.base_sha, old_binding.branch_ref, 64, old_binding.initial_head_sha,
                )
                pr_binding_path = root / ".p_ases/state/40/pr-binding-000001.json"
                write_pr_binding(pr_binding_path, original_pr_binding)
                original_pr_binding_bytes = pr_binding_path.read_bytes()

                context_output: dict[str, object] = {}
                with patch("p_ases.cli.GitHub", return_value=github), \
                        patch("p_ases.cli.verify_adc", return_value=newer_verified), \
                        patch("p_ases.cli._json", side_effect=lambda value: context_output.update(value)):
                    stale_status = cli_main([
                        "context", "show", "40", "--repo", repository, "--root", str(root),
                    ])
                self.assertEqual(stale_status, 2)
                self.assertEqual(context_output["status"], "STALE_BINDING")
                self.assertEqual(context_output["binding_status"], "STALE_ADC")
                stale_context = context_output["frozen_context"]
                self.assertEqual(stale_context["base_sha"], old_binding.base_sha)
                self.assertEqual(stale_context["branch_ref"], old_binding.branch_ref)
                self.assertIs(stale_context["workspace_matches"], True)
                self.assertNotIn("work_directory", stale_context)

                bind_output: dict[str, object] = {}
                with patch("p_ases.cli.GitHub", return_value=github), \
                        patch("p_ases.cli.verify_adc", return_value=newer_verified), \
                        patch("p_ases.cli._json", side_effect=lambda value: bind_output.update(value)):
                    bind_status = cli_main([
                        "work", "bind", "40", "--base-ref", old_binding.base_ref,
                        "--base-sha", old_binding.base_sha, "--branch-ref", old_binding.branch_ref,
                        "--repo", repository, "--root", str(root),
                    ])
                self.assertEqual(bind_status, 0)
                self.assertEqual(bind_output["status"], "BOUND")
                history = read_binding_history(binding_path)
                self.assertEqual(len(history), 2)
                self.assertEqual(history[0], old_binding)
                current_binding = history[-1]
                self.assertEqual(current_binding.adc_comment_id, newer_verified.pointer.comment_id)
                self.assertEqual(current_binding.adc_sha256, newer_verified.contract.sha256)
                self.assertEqual(
                    (current_binding.base_ref, current_binding.base_sha, current_binding.branch_ref,
                     current_binding.work_directory, current_binding.initial_head_sha),
                    (old_binding.base_ref, old_binding.base_sha, old_binding.branch_ref,
                     old_binding.work_directory, old_binding.initial_head_sha),
                )
                self.assertEqual(pr_binding_path.read_bytes(), original_pr_binding_bytes)

                rebound_output: dict[str, object] = {}
                with patch("p_ases.cli.GitHub", return_value=github), \
                        patch("p_ases.cli.verify_adc", return_value=newer_verified), \
                        patch("p_ases.cli._json", side_effect=lambda value: rebound_output.update(value)):
                    rebound_status = cli_main([
                        "context", "show", "40", "--repo", repository, "--root", str(root),
                    ])
                self.assertEqual(rebound_status, 0)
                self.assertEqual(rebound_output["status"], "BOUND")
                self.assertEqual(rebound_output["binding_status"], "BOUND")

                with patch("p_ases.phase_evidence.verify_adc", return_value=newer_verified):
                    new_id, new_receipt = publish_phase_evidence(
                        github, root, 40, Phase.REQUIREMENTS, Phase.SPECIFICATION, {},
                    )
                    self.assertEqual(
                        verify_phase_evidence(
                            github, root, 40, new_id, Phase.REQUIREMENTS, Phase.SPECIFICATION,
                        ),
                        new_receipt,
                    )
                    github.phase = Phase.SPECIFICATION
                    design_id, design_receipt = publish_phase_evidence(
                        github, root, 40, Phase.SPECIFICATION, Phase.DESIGN, {},
                    )
                    self.assertEqual(
                        verify_phase_evidence(
                            github, root, 40, design_id, Phase.SPECIFICATION, Phase.DESIGN,
                        ),
                        design_receipt,
                    )
                    github.phase = Phase.DESIGN
                    ready_id, ready_receipt = publish_phase_evidence(
                        github, root, 40, Phase.DESIGN, Phase.READY, {},
                    )
                    self.assertEqual(
                        verify_phase_evidence(github, root, 40, ready_id, Phase.DESIGN, Phase.READY),
                        ready_receipt,
                    )

            self.assertEqual(old_receipt.payload["adc_comment_id"], 88)
            self.assertEqual(new_receipt.payload["adc_comment_id"], 89)
            self.assertNotEqual(_receipt_subject(old_receipt.payload), _receipt_subject(new_receipt.payload))
            self.assertEqual([row["id"] for row in github.comments], [100, 101, 102, 103])
            self.assertEqual(github.comments[-3]["id"], new_id)
            self.assertEqual(
                [(new_receipt.payload["from_phase"], new_receipt.payload["to_phase"]),
                 (design_receipt.payload["from_phase"], design_receipt.payload["to_phase"]),
                 (ready_receipt.payload["from_phase"], ready_receipt.payload["to_phase"])],
                [("requirements", "specification"), ("specification", "design"), ("design", "ready")],
            )
            self.assertEqual(
                [new_receipt.payload["adc_comment_id"], design_receipt.payload["adc_comment_id"],
                 ready_receipt.payload["adc_comment_id"]],
                [89, 89, 89],
            )
            self.assertEqual(github.comments[0]["body"], old_receipt.body())
            self.assertEqual(pr_binding_path.read_bytes(), original_pr_binding_bytes)

    def test_phase_reissue_resumes_partial_current_chain_after_two_empty_successors(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, original = self.make_repository(root)
            head = "c" * 40
            old = original
            intermediate_bytes = original.contract.content.replace(
                b"Add the scoped core modules.", b"Add the first successor implementation.",
            )
            current_bytes = original.contract.content.replace(
                b"Add the scoped core modules.", b"Add the current successor implementation.",
            )

            def generation(comment_id: int, data: bytes) -> VerifiedADC:
                contract = parse_adc(data, repository, 40)
                return VerifiedADC(
                    contract, ADCPointer(comment_id, contract.sha256, len(data), "approved"),
                )

            intermediate = generation(89, intermediate_bytes)
            current = generation(90, current_bytes)
            issue = {
                "number": 40, "state": "open", "pull_request": None,
                "sub_issues_summary": {"total": 0}, "labels": [{"name": "kind:single"}, {"name": "phase:design"}],
            }
            context = VerifiedOrdinaryIssueContext(
                issue, current, IssueKind.SINGLE, "issues/40", head, True,
            )

            def decision(verified: VerifiedADC, source: Phase, target: Phase,
                         commit: str = head) -> PhaseDecision:
                specification = "docs/specs/product.md"
                design = "docs/design/system.md"
                paths = [specification] if target is Phase.SPECIFICATION else [specification, design]
                documents = sorted([{
                    "role": "specification" if path == specification else "design",
                    "path": path,
                    "sha256": hashlib.sha256((root / path).read_bytes()).hexdigest(),
                } for path in paths], key=lambda row: row["path"])
                return PhaseDecision({
                    "schema": "PASES_PHASE_DECISION_V1",
                    "repository": repository,
                    "issue_number": 40,
                    "issue_kind": IssueKind.SINGLE.value,
                    "from_phase": source.value,
                    "to_phase": target.value,
                    "adc_comment_id": verified.pointer.comment_id,
                    "adc_sha256": verified.contract.sha256,
                    "branch_ref": "issues/40",
                    "commit_sha40": commit,
                    "documents": documents,
                    "skip_reasons": {},
                })

            edges = (
                (Phase.REQUIREMENTS, Phase.SPECIFICATION),
                (Phase.SPECIFICATION, Phase.DESIGN),
            )
            history_rows = [
                (201, decision(old, *edges[0], commit="b" * 40)),
                (202, decision(old, *edges[1], commit=head)),
            ]
            github = SimpleNamespace(repo=repository, issue_update_calls=0)
            publication_ids = iter((301, 302))
            publish_calls = 0
            fail_second_publish = True

            def publish(_github, _root, _issue, source, target, _skips, **_kwargs):
                nonlocal publish_calls
                publish_calls += 1
                if fail_second_publish and publish_calls == 2:
                    raise PhaseEvidenceError("simulated partial receipt publication")
                comment_id = next(publication_ids)
                receipt = decision(current, source, target)
                history_rows.append((comment_id, receipt))
                return comment_id, receipt

            def history(_github, _issue):
                return SimpleNamespace(decisions=tuple(
                    (comment_id, receipt, receipt.body(), 101)
                    for comment_id, receipt in history_rows
                ))

            def verify_chain(_github, _root, _issue, _verified, _kind, _branch, _head,
                             _generation, receipts, chain, **_kwargs):
                return [receipts[edge] for edge in chain]

            common_patches = (
                patch("p_ases.phase_evidence.adc_forward_generation_session",
                      side_effect=lambda *_args, **_kwargs: nullcontext()),
                patch("p_ases.phase_evidence.verify_ordinary_issue_context", return_value=context),
                patch("p_ases.phase_evidence._verified_adc_history",
                      return_value=(old, intermediate, current)),
                patch("p_ases.phase_evidence._phase_history", side_effect=history),
                patch("p_ases.phase_evidence.verify_historical_phase_decision"),
                patch("p_ases.phase_evidence._verify_receipt_chain", side_effect=verify_chain),
                patch("p_ases.phase_restart.current_phase_generation", return_value=None),
                patch("p_ases.phase_evidence._publish_phase_evidence", side_effect=publish),
                patch("p_ases.phase_evidence.is_ancestor", return_value=True),
            )
            with common_patches[0], common_patches[1], common_patches[2], common_patches[3], \
                    common_patches[4], common_patches[5], common_patches[6], common_patches[7] as write, \
                    common_patches[8]:
                with self.assertRaisesRegex(PhaseEvidenceError, "partial receipt publication"):
                    reissue_phase_receipts(github, root, 40)
                self.assertEqual([row[0] for row in history_rows], [201, 202, 301])

                fail_second_publish = False
                publish_calls = 0
                result = reissue_phase_receipts(github, root, 40)
                self.assertEqual(result["status"], "REISSUED")
                self.assertEqual(result["predecessor_adc_comment_id"], old.pointer.comment_id)
                self.assertEqual(result["appended_comment_ids"], [302])
                self.assertEqual(result["verified_comment_ids"], [301, 302])
                self.assertEqual(result["writes_performed"], 1)
                self.assertEqual(write.call_count, 3)

                write.reset_mock()
                retry = reissue_phase_receipts(github, root, 40)
                self.assertEqual(retry["status"], "NOOP")
                self.assertEqual(retry["verified_comment_ids"], [301, 302])
                self.assertEqual(retry["appended_comment_ids"], [])
                self.assertEqual(retry["writes_performed"], 0)
                write.assert_not_called()

            self.assertEqual(issue["labels"], [{"name": "kind:single"}, {"name": "phase:design"}])
            self.assertEqual(github.issue_update_calls, 0)
            self.assertEqual([row[0] for row in history_rows], [201, 202, 301, 302])
            self.assertEqual(history_rows[0][1].payload["adc_comment_id"], old.pointer.comment_id)
            self.assertEqual(history_rows[1][1].payload["adc_comment_id"], old.pointer.comment_id)

    def test_phase_reissue_publishes_v3_receipts_with_nullable_restart_and_scope_binding(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, original = self.make_repository(root)
            current_head = "c" * 40
            old_bytes = original.contract.content.replace(
                b"Add the scoped core modules.", b"Add the predecessor implementation.",
            )
            current_bytes = original.contract.content.replace(
                b"Add the scoped core modules.", b"Add the current implementation.",
            )

            def generation(comment_id: int, data: bytes) -> VerifiedADC:
                contract = parse_adc(data, repository, 40)
                return VerifiedADC(
                    contract, ADCPointer(comment_id, contract.sha256, len(data), "approved"),
                )

            old, current = generation(88, old_bytes), generation(89, current_bytes)
            issue = {
                "number": 40, "state": "open", "pull_request": None,
                "sub_issues_summary": {"total": 0}, "labels": [{"name": "kind:single"}, {"name": "phase:design"}],
            }
            context = VerifiedOrdinaryIssueContext(
                issue, current, IssueKind.SINGLE, "issues/40", current_head, True,
            )
            binding_sha = "d" * 64
            scope_by_edge = {
                ("requirements", "specification"): hashlib.sha256(b"spec-scope").hexdigest(),
                ("requirements", "design"): hashlib.sha256(b"direct-design-scope").hexdigest(),
                ("specification", "design"): hashlib.sha256(b"design-scope").hexdigest(),
            }

            def decision(verified: VerifiedADC, source: Phase, target: Phase,
                         binding: str, commit: str = current_head) -> PhaseDecision:
                documents = []
                for path, role in (("docs/specs/product.md", "specification"),
                                   ("docs/design/system.md", "design")):
                    if (target is Phase.SPECIFICATION and role == "design"):
                        continue
                    documents.append({
                        "role": role, "path": path,
                        "sha256": hashlib.sha256((root / path).read_bytes()).hexdigest(),
                    })
                base = {
                    "schema": "PASES_PHASE_DECISION_V3",
                    "repository": repository, "issue_number": 40,
                    "issue_kind": IssueKind.SINGLE.value,
                    "from_phase": source.value, "to_phase": target.value,
                    "adc_comment_id": verified.pointer.comment_id,
                    "adc_sha256": verified.contract.sha256,
                    "branch_ref": "issues/40", "commit_sha40": commit,
                    "documents": sorted(documents, key=lambda row: row["path"]),
                    "skip_reasons": {},
                    "phase_generation_comment_id": None,
                    "phase_generation_sha256": None,
                    "binding_sha256": binding,
                    "scope_record_sha256": scope_by_edge[(source.value, target.value)],
                }
                return PhaseDecision(base)

            edges = (
                (Phase.REQUIREMENTS, Phase.SPECIFICATION),
                (Phase.SPECIFICATION, Phase.DESIGN),
            )
            history_rows = [
                (201, decision(old, *edges[0], "a" * 64, "b" * 40)),
                (202, decision(old, *edges[1], "a" * 64)),
            ]
            github = SimpleNamespace(repo=repository, issue_update_calls=0)
            publication_ids = iter((301, 302))

            def publish(_github, _root, _issue, source, target, _skips, **_kwargs):
                comment_id = next(publication_ids)
                receipt = decision(current, source, target, binding_sha)
                history_rows.append((comment_id, receipt))
                return comment_id, receipt

            def history(_github, _issue):
                return SimpleNamespace(decisions=tuple(
                    (comment_id, receipt, receipt.body(), 101)
                    for comment_id, receipt in history_rows
                ))

            def verify_chain(_github, _root, _issue, _verified, _kind, _branch, _head,
                             _generation, receipts, chain, **_kwargs):
                return [receipts[edge] for edge in chain]

            patches = (
                patch("p_ases.phase_evidence.adc_forward_generation_session",
                      side_effect=lambda *_args, **_kwargs: nullcontext()),
                patch("p_ases.phase_evidence.verify_ordinary_issue_context", return_value=context),
                patch("p_ases.phase_evidence._verified_adc_history", return_value=(old, current)),
                patch("p_ases.phase_evidence._phase_history", side_effect=history),
                patch("p_ases.phase_evidence.verify_historical_phase_decision"),
                patch("p_ases.phase_evidence._verify_receipt_chain", side_effect=verify_chain),
                patch("p_ases.phase_restart.current_phase_generation", return_value=None),
                patch("p_ases.phase_evidence._publish_phase_evidence", side_effect=publish),
                patch("p_ases.phase_evidence.is_ancestor", return_value=True),
                patch("p_ases.phase_evidence._has_implementation_boundaries", return_value=True),
                patch("p_ases.phase_evidence._binding_and_scope_history",
                      return_value=(binding_sha, object())),
                patch("p_ases.phase_evidence._scope_digest_for_commit",
                      side_effect=lambda _root, _verified, source, target, *_args, **_kwargs:
                      scope_by_edge[(source.value, target.value)]),
                patch("p_ases.phase_evidence._effective_artifact_impacts", return_value=({}, {})),
            )
            with (patches[0], patches[1], patches[2], patches[3], patches[4], patches[5],
                  patches[6], patches[7], patches[8], patches[9], patches[10], patches[11],
                  patches[12]):
                result = reissue_phase_receipts(github, root, 40)

            self.assertEqual(result["status"], "REISSUED")
            self.assertEqual(result["appended_comment_ids"], [301, 302])
            self.assertEqual([row[1].payload["schema"] for row in history_rows[2:]],
                             ["PASES_PHASE_DECISION_V3", "PASES_PHASE_DECISION_V3"])
            self.assertTrue(all(row[1].payload["phase_generation_comment_id"] is None
                                for row in history_rows[2:]))
            self.assertTrue(all(row[1].payload["binding_sha256"] == binding_sha
                                for row in history_rows[2:]))
            self.assertTrue(all(row[1].payload["scope_record_sha256"] ==
                                scope_by_edge[(row[1].payload["from_phase"], row[1].payload["to_phase"])]
                                for row in history_rows[2:]))
            self.assertEqual(issue["labels"], [{"name": "kind:single"}, {"name": "phase:design"}])
            self.assertEqual(github.issue_update_calls, 0)

    def test_uncommitted_document_change_blocks_phase_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, verified = self.make_repository(root)
            (root / "docs/specs/product.md").write_bytes(b"uncommitted change\n")
            github = self.fake_github(root, repository)
            with patch("p_ases.phase_evidence._check_activation"), \
                    patch("p_ases.phase_evidence.verify_adc", return_value=verified):
                with self.assertRaisesRegex(PhaseEvidenceError, "working-tree bytes differ"):
                    _collect_payload(github, root, 40, Phase.REQUIREMENTS,
                                     Phase.SPECIFICATION, {})

    def test_phase_evidence_requires_the_issue_branchs_frozen_binding(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            repository, verified = self.make_repository(root)
            github = self.fake_github(root, repository)
            binding_path = root / ".p_ases/state/40/execution-binding.json"
            binding_path.unlink()
            with patch("p_ases.phase_evidence._check_activation"), \
                    patch("p_ases.phase_evidence.verify_adc", return_value=verified):
                with self.assertRaisesRegex(PhaseEvidenceError, "valid frozen Issue ExecutionBinding"):
                    _collect_payload(github, root, 40, Phase.REQUIREMENTS,
                                     Phase.SPECIFICATION, {})

                commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True,
                                        capture_output=True, text=True).stdout.strip()
                write_binding(binding_path, ExecutionBinding(
                    repository, 40, verified.pointer.comment_id, verified.contract.sha256,
                    "main", commit, "issues/other", str(root.resolve()), commit,
                ))
                with self.assertRaisesRegex(PhaseEvidenceError, "does not match this Issue"):
                    _collect_payload(github, root, 40, Phase.REQUIREMENTS,
                                     Phase.SPECIFICATION, {})


class ReadmeWorkflowGraphTests(unittest.TestCase):
    EDGE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)(?:\[[^]]+\])?\s*(-->|-\.->)\s*(?:\|[^|]+\|\s*)?([A-Za-z_][A-Za-z0-9_]*)(?:\[[^]]+\])?\s*$")

    def read_graph(self, name: str):
        text = (ROOT / name).read_text(encoding="utf-8")
        blocks = re.findall(r"```mermaid\s*\n(.*?)\n```", text, re.DOTALL)
        self.assertEqual(len(blocks), 1, name)
        self.assertTrue(blocks[0].startswith("flowchart TD"))
        edges = []
        for line in blocks[0].splitlines():
            match = self.EDGE.fullmatch(line)
            if match:
                edges.append((match.group(1), match.group(3), match.group(2)))
            elif "-->" in line or "-.->" in line:
                self.fail(f"unsupported Mermaid edge in {name}: {line}")
        return edges, blocks[0]

    def test_bilingual_readme_graphs_have_identical_child_topology(self):
        en, en_text = self.read_graph("README.md")
        ja, ja_text = self.read_graph("README.ja.md")
        self.assertEqual({(a, b) for a, b, _ in en}, {(a, b) for a, b, _ in ja})
        self.assertEqual(sum(kind == "-.->" for _, _, kind in en), 3)
        self.assertEqual(sum(kind == "-.->" for _, _, kind in ja), 3)
        edges = {(a, b) for a, b, _ in en}
        self.assertTrue({("req", "spec"), ("spec", "design"), ("design", "ready"),
                         ("ready", "exec"), ("exec", "verify"), ("verify", "review"),
                         ("review", "merge"), ("merge", "closed"), ("req", "design"),
                         ("spec", "ready"), ("req", "ready"), ("review", "exec"),
                         ("review", "req")} <= edges)
        self.assertNotIn("parent_issue", en_text)
        self.assertNotIn("parent_issue", ja_text)
        self.assertIn("separate specification and design reasons", en_text)
        self.assertIn("仕様と設計それぞれの理由", ja_text)


class ExecutionBindingTests(unittest.TestCase):
    def test_binding_is_exact_and_round_trips(self):
        with tempfile.TemporaryDirectory() as temporary:
            binding = ExecutionBinding(
                repository="octo/repo", issue_number=12, adc_comment_id=123,
                adc_sha256="a" * 64, base_ref="main", base_sha="b" * 40,
                branch_ref="issues/12", work_directory=str(Path(temporary) / "repo"),
                initial_head_sha="b" * 40,
            )
            path = Path(temporary) / ".p-ases" / "binding.json"
            write_binding(path, binding)
            self.assertEqual(read_binding(path), binding)
            self.assertEqual(binding_digest(read_binding(path)), binding_digest(binding))
            write_binding(path, binding)
            changed = ExecutionBinding(
                repository="octo/repo", issue_number=12, adc_comment_id=123,
                adc_sha256="a" * 64, base_ref="release", base_sha="c" * 40,
                branch_ref="issues/12", work_directory=str(Path(temporary) / "repo"),
                initial_head_sha="c" * 40,
            )
            with self.assertRaisesRegex(ExecutionError, "frozen and cannot be replaced"):
                write_binding(path, changed)

    def test_approved_adc_supersession_appends_a_new_immutable_binding_generation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            first = ExecutionBinding(
                "octo/repo", 12, 123, "a" * 64, "main", "b" * 40,
                "issues/12", str(root), "b" * 40,
            )
            second = first.__class__(
                "octo/repo", 12, 124, "c" * 64, "main", "b" * 40,
                "issues/12", str(root), "b" * 40,
            )
            path = root / ".p_ases/state/12/execution-binding.json"
            write_binding(path, first)
            write_binding(path, second)
            self.assertEqual(read_binding(path), second)
            self.assertEqual(read_binding_history(path), (first, second))

    def test_binding_history_rejects_conflicting_frozen_identity(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            first = ExecutionBinding(
                "octo/repo", 12, 123, "a" * 64, "main", "b" * 40,
                "issues/12", str(root), "b" * 40,
            )
            conflicting = ExecutionBinding(
                "octo/repo", 12, 124, "c" * 64, "main", "c" * 40,
                "issues/12", str(root), "c" * 40,
            )
            path = root / ".p_ases/state/12/execution-binding.json"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps({
                "schema": "PASES_EXECUTION_BINDING_HISTORY_V1",
                "bindings": [first.__dict__, conflicting.__dict__],
            }), encoding="utf-8")
            with self.assertRaisesRegex(ExecutionError, "conflicts with its frozen work identity"):
                read_binding(path)

    def test_binding_rejects_main_as_work_branch(self):
        with self.assertRaisesRegex(ExecutionError, "dedicated Issue branch"):
            ExecutionBinding(
                "octo/repo", 12, 123, "a" * 64, "main", "b" * 40,
                "main", "/workspace/repo", "b" * 40,
            ).validate()

    def test_binding_rejects_changed_base_or_malformed_sha(self):
        binding = ExecutionBinding(
            repository="octo/repo", issue_number=12, adc_comment_id=123,
            adc_sha256="a" * 64, base_ref="main", base_sha="b" * 40,
            branch_ref="issues/12", work_directory="/workspace/repo", initial_head_sha="c" * 40,
        )
        with self.assertRaisesRegex(ExecutionError, "equal the frozen base"):
            binding.validate()
        invalid = ExecutionBinding(
            repository="octo/repo", issue_number=12, adc_comment_id=123,
            adc_sha256="a" * 64, base_ref="main..evil", base_sha="b" * 40,
            branch_ref="issues/12", work_directory="/workspace/repo", initial_head_sha="b" * 40,
        )
        with self.assertRaisesRegex(ExecutionError, "base ref is invalid"):
            invalid.validate()


class IssueKindTests(unittest.TestCase):
    """The native relations decide the kind; a label only confirms it (REQ-KIND-001, REQ-KIND-002)."""

    URL = "https://api.github.com/repos/octo/repo"

    def row(self, labels=(), **changes):
        row = {"number": 7, "repository_url": self.URL, "body": "Please fix this.",
               "sub_issues_summary": {"total": 0, "completed": 0, "percent_completed": 0},
               "labels": [{"name": name} for name in labels], **changes}
        return {key: value for key, value in row.items() if value != "absent"}

    def test_relations_decide_the_kind(self):
        parent = f"{self.URL}/issues/3"
        marker = "<!-- PASES_CHILD_V1 key=core -->"
        for changes, expected in (
                ({}, IssueKind.SINGLE), ({"parent_issue_url": None}, IssueKind.SINGLE),
                ({"body": None}, IssueKind.SINGLE),
                ({"body": f"```\n{marker}\n```"}, IssueKind.SINGLE), ({"body": f"Text {marker}"}, IssueKind.SINGLE),
                ({"sub_issues_summary": {"total": 6}}, IssueKind.PARENT),
                ({"parent_issue_url": parent}, IssueKind.CHILD),
                ({"parent_issue_url": parent.replace("octo/repo", "Octo/Repo")}, IssueKind.CHILD),
                ({"parent_issue_url": parent, "body": f"Text\n\n{marker}"}, IssueKind.CHILD)):
            for labels in ((), (f"kind:{expected.value}",), ("bug", "phase:design")):
                with self.subTest(changes=changes, labels=labels):
                    self.assertIs(expected, resolve_issue_kind(self.row(labels, **changes)))
            for labels in ({f"kind:{kind.value}"} for kind in IssueKind if kind is not expected):
                with self.subTest(changes=changes, labels=labels), \
                        self.assertRaisesRegex(PhaseError, f"is {expected.value} by its GitHub relations.*{min(labels)}"):
                    resolve_issue_kind(self.row(labels, **changes))

    def test_an_unclear_relation_is_never_a_single_issue(self):
        parent = f"{self.URL}/issues/3"
        for changes, reason in (
                ({"sub_issues_summary": "absent"}, "no valid Sub-issue count"),
                *(({"sub_issues_summary": value}, "no valid Sub-issue count") for value in (
                    None, [], {}, {"total": None}, {"total": "0"}, {"total": -1}, {"total": False}, {"total": 0.0})),
                *(({"parent_issue_url": value}, "parent URL is invalid") for value in (
                    "", 3, self.URL, f"{self.URL}/issues/", f"{self.URL}/issues/0", f"{self.URL}/issues/x", f"{parent}/")),
                ({"parent_issue_url": parent, "repository_url": "absent"}, "parent URL is invalid"),
                ({"parent_issue_url": parent.replace("octo/repo", "octo/other")}, "another repository"),
                ({"parent_issue_url": parent, "sub_issues_summary": {"total": 1}}, "only one level"),
                ({"body": "<!-- PASES_CHILD_V1 key=core -->"}, "run issue split again")):
            for labels in ((), ("kind:single",)):
                with self.subTest(changes=changes, labels=labels), self.assertRaisesRegex(PhaseError, reason):
                    resolve_issue_kind(self.row(labels, **changes))

    def test_every_contradicting_or_duplicate_label_is_named(self):
        for labels, named in ((("kind:single", "kind:child"), "kind:child, kind:single"),
                              (("kind:single", "kind:single"), "kind:single, kind:single"),
                              (("kind:epic",), "kind:epic"), (("kind:",), "kind:")):
            with self.subTest(labels=labels), self.assertRaisesRegex(PhaseError, f"duplicate labels: {named}$"):
                resolve_issue_kind(self.row(labels))
        for rows in (None, ["kind:single"], [{"name": None}], [{}]):
            with self.subTest(rows=rows), self.assertRaises(PhaseError):
                resolve_issue_kind(self.row(labels=()) | {"labels": rows})

    def test_only_a_missing_phase_label_means_requirements(self):
        self.assertIs(Phase.REQUIREMENTS, current_phase([]))
        self.assertIs(Phase.REQUIREMENTS, current_phase(["bug", "kind:single"]))
        for phase in Phase:
            self.assertIs(phase, current_phase(["bug", f"phase:{phase.value}"]))
        for labels in (["phase:design", "phase:ready"], ["phase:unknown"], ["phase:"], [None], None):
            with self.subTest(labels=labels), self.assertRaises(PhaseError):
                current_phase(labels)
        with self.assertRaises(PhaseError):
            parse_phase_labels([])


class UnlabeledIssueJourneyTests(unittest.TestCase):
    """An Issue that a person created without labels passes the ordinary procedure (REQ-KIND-003, REQ-KIND-004)."""

    REPOSITORY = "puchinya/ai-agent-workflow"
    API = f"https://api.github.com/repos/{REPOSITORY}"

    class GitHub:
        """One Issue, its comments, its labels, and one pull request in memory."""

        def __init__(self, test, root):
            self.test, self.root, self.repo = test, root, test.REPOSITORY
            self.labels, self.body, self.relations = [], "Please add the check.", {"sub_issues_summary": {"total": 0}}
            self.comments, self.label_writes, self.reads = [], [], []
            self.owner = {"id": 3744776, "login": "puchinya", "type": "User"}

        def issue(self, number):
            self.reads.append("issue")
            self.test.assertEqual(40, number)
            return copy.deepcopy({
                "id": 4000, "number": 40, "state": "open", "pull_request": None, "body": self.body,
                "repository_url": self.test.API, "created_at": "2026-12-30T00:00:00Z", "comments": len(self.comments),
                "labels": [{"name": name} for name in self.labels], **self.relations})

        def issue_comments(self, _number):
            self.reads.append("comments")
            return copy.deepcopy(self.comments)

        def issue_comment(self, _number, comment_id):
            self.reads.append("comment")
            found = [row for row in self.comments if row["id"] == comment_id]
            if not found:
                raise GitHubError("missing test comment")
            return copy.deepcopy(found[0])

        def create_issue_comment(self, number, body):
            identifier = 100 + len(self.comments)
            now = f"2026-12-30T01:00:{len(self.comments):02d}Z"
            self.comments.append({
                "id": identifier, "body": body, "created_at": now, "updated_at": now, "user": dict(self.owner),
                "issue_url": f"{self.test.API}/issues/{number}", "url": f"{self.test.API}/issues/comments/{identifier}",
                "html_url": f"https://github.com/{self.repo}/issues/{number}#issuecomment-{identifier}"})
            return copy.deepcopy(self.comments[-1])

        def replace_issue_labels(self, _number, labels):
            self.label_writes.append(list(labels))
            self.labels = list(labels)

        def branch(self, name):
            return {"name": name, "commit": {"sha": self.test.git(self.root, "rev-parse", "HEAD")}}

        def regular_content_at_ref(self, path, ref):
            return subprocess.run(["git", "show", f"{ref}:{path}"], cwd=self.root, check=True, capture_output=True).stdout

        def authenticated_user(self):
            return dict(self.owner)

        def repository_metadata(self):
            return {"id": 1401910271, "full_name": self.repo, "default_branch": "main", "owner": dict(self.owner)}

        def pull_request(self, number):
            repo = {"full_name": self.repo}
            return {"number": number, "state": "open", "merged": False, "draft": False, "title": "Add the check",
                    "body": "Text.\n\nCloses #40", "base": {"ref": "main", "sha": "a" * 40, "repo": repo},
                    "head": {"ref": "issues/40", "sha": self.test.git(self.root, "rev-parse", "HEAD"), "repo": repo}}

        def pull_request_commits(self, _number):
            return [{"sha": self.test.git(self.root, "rev-parse", "HEAD"), "commit": {"message": "Add the check"}}]

        def pull_request_closing_issues(self, _number):
            return [{"number": 40, "repository": self.repo}]

        def issue_pull_request_cross_references(self, _number):
            return [{"pr_number": 41, "repository": self.repo, "will_close_target": True}]

    @staticmethod
    def git(root, *arguments):
        return subprocess.run(["git", *arguments], cwd=root, check=True, capture_output=True, text=True).stdout.strip()

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        _repository, verified = PhaseEvidenceCollectionTests().make_repository(self.root)
        shutil.rmtree(self.root / ".p_ases")
        self.contract = verified.contract
        self.adc = self.root / ".p_ases" / "adc.md"
        self.adc.parent.mkdir()
        self.adc.write_bytes(verified.contract.content)
        self.github = self.GitHub(self, self.root)
        passed = {"status": "PASS", "blockers": []}
        # Each gate below has tests of its own; it does not read the kind or the phase.
        for name, options in {
                "p_ases.cli.GitHub": {"return_value": self.github},
                "p_ases.cli.operation_client": {"side_effect": lambda github: github},
                "p_ases.cli.candidate_preflight": {"return_value": passed},
                "p_ases.cli.approved_path_scope": {"return_value": passed},
                "p_ases.phase_evidence._check_activation": {}}.items():
            patcher = patch(name, **options)
            patcher.start()
            self.addCleanup(patcher.stop)

    def command(self, *arguments):
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            status = cli_main([*arguments, "--repo", self.REPOSITORY])
        return status, output.getvalue() + errors.getvalue()

    def plan(self, operation, subject, **options):
        plan = create_authorization_plan(self.github, self.root, operation=operation, subject_sha256=subject,
                                         issue_number=40, target_issue_number=40, **options)
        return plan

    def publish(self):
        return self.command("adc", "publish", "40", str(self.adc), "--state", "approved")

    def prepare(self):
        """Approve and publish the contract, and create the binding."""
        plan = self.plan("ADC_APPROVE", self.contract.sha256, details={"publish_state": "approved"})
        authorize_operator_reported_plan(self.github, self.root, plan, approval_check=lambda _plan: None,
                                         subject_bytes=self.contract.content)
        status, output = self.publish()
        self.assertEqual(0, status, output)
        head = self.git(self.root, "rev-parse", "HEAD")
        write_binding(self.root / ".p_ases/state/40/execution-binding.json", ExecutionBinding(
            self.REPOSITORY, 40, json.loads(output)["comment_id"], self.contract.sha256, "main", head, "issues/40",
            str(self.root), head))

    def advance(self, target, *options):
        return self.command("issue", "advance", "40", target, "--root", str(self.root), *options)

    def advance_with_receipt(self, source, target):
        status, output = self.command("issue", "phase-evidence", "40", source, target, "--root", str(self.root))
        self.assertEqual(0, status, output)
        return self.advance(target, "--phase-evidence-comment-id", str(json.loads(output)["comment_id"]))

    STEPS = (("requirements", "specification"), ("specification", "design"), ("design", "ready"),
             ("ready", "execution"), ("execution", "verification"))

    def step(self, source, target):
        status, output = (self.advance_with_receipt(source, target) if target in {"specification", "design", "ready"}
                          else self.advance(target))
        self.assertEqual(0, status, output)

    def test_the_issue_passes_from_the_contract_to_the_merge_plan(self):
        for labels in ([], ["bug", "kind:single"]):
            with self.subTest(labels=labels):
                self.setUp()
                self.github.labels = list(labels)
                own = [name for name in labels if not name.startswith("phase:")]
                # Without the owner decision nothing is published, with or without labels.
                status, output = self.publish()
                self.assertEqual((2, "PENDING_APPROVAL"), (status, json.loads(output)["status"]))
                self.assertEqual([], self.github.comments)
                self.prepare()
                for source, target in self.STEPS:
                    self.step(source, target)
                    self.assertEqual([*own, f"phase:{target}"], self.github.labels)
                cli._review_phase_transition(self.github, 40, IssueKind.SINGLE,
                                             SimpleNamespace(next_phase="user-review"), "start")
                self.assertEqual([*own, "phase:user-review"], self.github.labels)
                self.assertEqual([[*own, f"phase:{phase}"] for phase in (
                    "specification", "design", "ready", "execution", "verification", "user-review")],
                    self.github.label_writes)
                head = self.git(self.root, "rev-parse", "HEAD")
                details = ordinary_merge_details(self.github, issue_number=40, pr_number=41, pr_head_sha40=head,
                                                 final_delivery_sha256="e" * 64, final_delivery_subject_sha256="f" * 64)
                plan = self.plan("PR_MERGE", "d" * 64, pr_number=41, pr_head_sha40=head, details=details)
                self.assertEqual("PR_MERGE", plan["operation"])
                # The contract is the only owner decision before the review decision and the merge decision.
                self.assertEqual(1, sum("ADC_APPROVE" in row["body"] for row in self.github.comments))

    def test_a_lost_phase_label_never_returns_the_issue_to_requirements(self):
        self.prepare()
        for source, target in self.STEPS:
            self.step(source, target)
            kept, comments, writes = list(self.github.labels), len(self.github.comments), len(self.github.label_writes)
            for labels in ([], ["kind:single"], ["phase:requirements", "phase:design"], ["phase:unknown"]):
                self.github.labels = labels
                lost = not any(name.startswith("phase:") for name in labels)
                results = [self.advance("specification", "--phase-evidence-comment-id", "1"), self.advance("verification")]
                if target != "specification" or not lost:
                    results += [
                        self.command("issue", "phase-evidence", "40", "requirements", "specification",
                                     "--root", str(self.root)),
                        self.command("issue", "phase-reissue", "40", "--root", str(self.root))]
                with self.subTest(phase=target, labels=labels):
                    self.assertEqual({2}, {status for status, _output in results}, results)
                    self.assertEqual((comments, writes), (len(self.github.comments), len(self.github.label_writes)))
                    if target != "specification" and lost:
                        for _status, output in results:
                            self.assertIn("already left requirements", output)
                    with self.assertRaises(cli.CLIError):
                        cli._review_phase_transition(self.github, 40, IssueKind.SINGLE,
                                                     SimpleNamespace(next_phase="user-review"), "start")
                    self.assertEqual(writes, len(self.github.label_writes))
            if target == "specification":
                # The receipt that leaves requirements exists before the label does, so the same step can be repeated.
                self.github.labels = []
                receipt = next(row["id"] for row in self.github.comments if row["body"].startswith("PASES_PHASE_DECISION_"))
                status, output = self.advance("specification", "--phase-evidence-comment-id", str(receipt))
                self.assertEqual((0, kept), (status, self.github.labels), output)
            self.github.labels = kept

    def test_an_issue_that_was_returned_to_requirements_needs_its_phase_label(self):
        self.prepare()
        for body in ("PASES_PHASE_RESTART_APPLIED_V1\n{}", "<!-- PASES_EXECUTION_EPOCH_RESET_V1\n{}\n-->",
                     "PASES_PHASE_DECISION_V1\nnot a decision", "PASES_UNKNOWN_V9\n{}"):
            with self.subTest(body=body):
                self.github.create_issue_comment(40, body)
                status, output = self.advance("verification")
                self.assertEqual(2, status)
                self.assertIn("already left requirements", output)
                self.github.comments.pop()
        self.github.create_issue_comment(40, "Text about PASES_PHASE_RESTART_APPLIED_V1")
        self.assertNotIn("already left requirements", self.advance("verification")[1])
        self.assertEqual([], self.github.label_writes)

    def test_a_relation_that_changes_before_the_label_write_stops_the_step(self):
        self.prepare()
        _status, output = self.command("issue", "phase-evidence", "40", "requirements", "specification",
                                       "--root", str(self.root))
        receipt, relations = str(json.loads(output)["comment_id"]), dict(self.github.relations)
        read, write = self.github.issue, self.github.replace_issue_labels

        def run(position=None, changed=None):
            """Advance once, change the relations at one read, and return the read count at the label write."""
            reads, written = 0, None
            self.github.labels, self.github.relations = [], dict(relations)

            def issue(number):
                nonlocal reads
                reads += 1
                if reads == position:
                    self.github.relations = changed
                return read(number)

            def replace(number, labels):
                nonlocal written
                written = reads
                return write(number, labels)

            with patch.object(self.github, "issue", side_effect=issue), \
                    patch.object(self.github, "replace_issue_labels", side_effect=replace):
                status, text = self.advance("specification", "--phase-evidence-comment-id", receipt)
            return status, text, reads, written

        status, output, total, before_write = run()
        self.assertEqual(0, status, output)
        self.assertGreater(before_write, 3)
        self.assertGreaterEqual(total, before_write + 2)
        child = {"sub_issues_summary": {"total": 0}, "parent_issue_url": f"{self.API}/issues/9"}
        for changed, positions in (({"sub_issues_summary": {"total": 1}}, range(1, before_write + 3)),
                                   ({}, (1, before_write, before_write + 1)), (child, (2, before_write, before_write + 1))):
            for position in positions:
                with self.subTest(changed=changed, position=position):
                    status, output, _reads, written = run(position, changed)
                    self.assertEqual(2, status, output)
                    if position <= before_write:
                        self.assertIsNone(written)
                    else:
                        self.assertIn("BLOCKED after phase label write", output)

    def test_the_kind_option_only_confirms_the_kind(self):
        self.prepare()
        for kind in ("child", "parent"):
            status, output = self.advance("specification", "--kind", kind, "--phase-evidence-comment-id", "1")
            self.assertEqual(2, status)
            self.assertIn(f"--kind {kind} differs from the Issue kind single", output)
        self.assertEqual([], self.github.label_writes)
        status, output = self.command("issue", "phase-evidence", "40", "requirements", "specification",
                                      "--root", str(self.root))
        self.assertEqual(0, self.advance("specification", "--kind", "single", "--phase-evidence-comment-id",
                                         str(json.loads(output)["comment_id"]))[0])
        self.assertEqual(["phase:specification"], self.github.labels)

    def test_an_unclear_kind_publishes_no_contract_without_an_owner_decision(self):
        for relations in ({}, {"sub_issues_summary": None}, {"sub_issues_summary": {"total": 0}, "parent_issue_url": "x"},
                          {"sub_issues_summary": {"total": 1}, "parent_issue_url": f"{self.API}/issues/9"}):
            self.github.relations = relations
            with self.subTest(relations=relations):
                self.assertEqual(2, self.publish()[0])
                self.assertEqual([], self.github.comments)
                with self.assertRaises(OwnerAuthorizationError):
                    self.plan("ADC_APPROVE", self.contract.sha256, details={"publish_state": "approved"})
        self.github.relations = {"sub_issues_summary": {"total": 1}}
        with self.assertRaisesRegex(OwnerAuthorizationError, "ordinary single or child Issue"):
            self.plan("ADC_APPROVE", self.contract.sha256, details={"publish_state": "approved"})

    def test_the_readback_after_the_label_write_checks_the_kind(self):
        issue = self.github.issue(40)

        def check(readback):
            cli._validate_issue_advance_readback(
                readback, original_issue=issue, repository=self.REPOSITORY, issue_number=40,
                expected_labels=["phase:design"], kind=IssueKind.SINGLE, target=Phase.DESIGN, attention=set(),
                ordinary=True)

        written = {**issue, "labels": [{"name": "phase:design"}]}
        check(written)
        with self.assertRaisesRegex(cli.CLIError, "kind changed during the phase transition"):
            check({**written, "parent_issue_url": f"{self.API}/issues/9"})

    def test_a_record_that_appears_during_the_step_stops_the_label_write(self):
        self.prepare()
        _status, output = self.command("issue", "phase-evidence", "40", "requirements", "specification",
                                       "--root", str(self.root))
        checked, passes = cli.require_unstarted_issue, []

        def second_pass(github, number, head):
            passes.append(number)
            if len(passes) == 2:
                raise PhaseEvidenceError("already left requirements")
            return checked(github, number, head)

        with patch("p_ases.cli.require_unstarted_issue", side_effect=second_pass):
            status, text = self.advance("specification", "--phase-evidence-comment-id",
                                        str(json.loads(output)["comment_id"]))
        self.assertEqual((2, []), (status, self.github.label_writes))
        self.assertIn("already left requirements", text)

    def test_a_lost_label_after_skipped_phases_never_returns_the_issue_to_requirements(self):
        content = self.contract.content.replace(
            b"- Specification: docs/specs/product.md", b"- Specification: unchanged because the behavior stays the same").replace(
            b"- Design: docs/design/system.md", b"- Design: unchanged because the structure stays the same")
        self.contract = parse_adc(content, self.REPOSITORY, 40)
        self.adc.write_bytes(content)
        self.prepare()
        skip = ["--skip-phase", "specification=the behavior stays the same", "--skip-phase", "design=the structure stays the same"]

        def evidence():
            return self.command("issue", "phase-evidence", "40", "requirements", "ready", "--root", str(self.root), *skip)

        def commit(text):
            (self.root / "tests/test_dummy.py").write_text(text, encoding="utf-8")
            self.git(self.root, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qam", "Change")

        status, output = evidence()
        self.assertEqual(0, status, output)
        receipt = str(json.loads(output)["comment_id"])
        # A repeat at the same HEAD gives the same receipt and stays possible.
        self.assertEqual((0, receipt), (evidence()[0], str(json.loads(evidence()[1])["comment_id"])))
        status, output = self.advance("ready", "--phase-evidence-comment-id", receipt, *skip)
        self.assertEqual((0, ["phase:ready"]), (status, self.github.labels), output)
        self.step("ready", "execution")
        for phase in ("execution", "verification"):
            commit(f"def test_dummy():\n    assert {phase!r}\n")
            if phase == "verification":
                self.step("execution", "verification")
            comments, writes = len(self.github.comments), len(self.github.label_writes)
            self.github.labels = []
            with patch("p_ases.cli._read_only_github", side_effect=lambda github: github):
                following = self.command("delivery", "next", "40", "--root", str(self.root))[1]
            results = [evidence()[1], self.advance("ready", "--phase-evidence-comment-id", receipt, *skip)[1],
                       self.advance("specification", "--phase-evidence-comment-id", receipt)[1], following]
            with self.subTest(phase=phase):
                for text in results:
                    self.assertIn("already left requirements", text)
                self.assertEqual((comments, writes), (len(self.github.comments), len(self.github.label_writes)))
            self.github.labels = [f"phase:{phase}"]

    def test_only_an_owner_decision_about_the_contract_precedes_the_first_phase(self):
        self.prepare()
        head = self.git(self.root, "rev-parse", "HEAD")
        body = next(row["body"] for row in self.github.comments if row["body"].startswith("<!-- PASES_OWNER_DECISION_V4"))
        start, end = "<!-- PASES_OWNER_DECISION_V4\n", "\n-->"
        value = json.loads(body[len(start):-len(end)])
        cli.require_unstarted_issue(self.github, 40, head)
        merge = {**value, "operation": "PR_MERGE", "pr_number": 41, "pr_head_sha40": head}
        body = start + json.dumps(merge, sort_keys=True, separators=(",", ":")) + end
        self.assertEqual("PR_MERGE", parse_owner_decision(body).operation)
        self.github.create_issue_comment(40, body)
        with self.assertRaisesRegex(PhaseEvidenceError, "already left requirements"):
            cli.require_unstarted_issue(self.github, 40, head)

    def test_an_old_record_behind_the_newest_comment_page_is_found(self):
        rows = [{"id": 1, "body": "PASES_PHASE_RESTART_APPLIED_V1\n{}"}, *({"id": n, "body": "Text"} for n in range(2, 151))]

        def request(_client, _method, endpoint, payload=None):
            page = re.search(r"[?&]page=([0-9]+)", endpoint)
            return rows[(int(page[1]) - 1) * 100:int(page[1]) * 100] if page else {"number": 40, "comments": len(rows)}

        with patch.object(GitHub, "request", request):
            with self.assertRaisesRegex(PhaseEvidenceError, "already left requirements"):
                cli.require_unstarted_issue(GitHub(self.REPOSITORY), 40, None)
            rows[0]["body"] = "Text"
            cli.require_unstarted_issue(GitHub(self.REPOSITORY), 40, None)

    def test_a_record_that_arrives_after_a_full_last_page_is_found(self):
        for total in (99, 100, 101, 200):
            for late in (False, True):
                with self.subTest(total=total, late=late):
                    rows, reads = [{"id": n, "body": "Text"} for n in range(1, total + 1)], []

                    def request(_client, _method, endpoint, payload=None):
                        page = re.search(r"[?&]page=([0-9]+)", endpoint)
                        if page:
                            reads.append(endpoint)
                            return rows[(int(page[1]) - 1) * 100:int(page[1]) * 100]
                        count = len(rows)
                        if late:  # Another command writes its record between the two reads.
                            rows.append({"id": count + 1, "body": "PASES_PHASE_RESTART_APPLIED_V1\n{}"})
                        return {"number": 40, "comments": count}

                    with patch.object(GitHub, "request", request):
                        if late:
                            with self.assertRaises((PhaseEvidenceError, GitHubError)):
                                cli.require_unstarted_issue(GitHub(self.REPOSITORY), 40, None)
                        else:
                            cli.require_unstarted_issue(GitHub(self.REPOSITORY), 40, None)
                            self.assertEqual(total // 100 + 1, len(reads))
                            # Otherwise the names are those of the ADC verification, so both share one read.
                            self.assertEqual(total % 100 == 0, not all("?per_page=100&page=" in name for name in reads))

    def test_a_bootstrap_issue_still_needs_its_phase_label(self):
        writes = []
        github = SimpleNamespace(repo=self.REPOSITORY, replace_issue_labels=lambda *row: writes.append(row), issue=lambda number: {
            "id": 1, "number": number, "state": "open", "pull_request": None, "body": "Text", "comments": 0,
            "repository_url": self.API, "labels": [{"name": "enhancement"}], "sub_issues_summary": {"total": 0}},
            issue_comments=lambda _number: [])
        with patch("p_ases.cli.GitHub", return_value=github):
            status, output = self.command("issue", "advance", "27", "specification", "--kind", "child")
        self.assertEqual((2, []), (status, writes))
        self.assertIn("exactly one phase:* label", output)

    def test_the_first_steps_send_as_many_requests_without_labels(self):
        """Count the requests of the real client; the comment list is shared inside one check."""
        def endpoint_reader(client, method, endpoint, payload=None):
            path = endpoint.split("ai-agent-workflow", 1)[-1]
            sent.append((method, re.sub(r"[0-9a-f]{40}", "SHA", re.sub(r"comments/[0-9]+", "comments/N", path))))
            command = verification_reads._COMMAND.get()
            if method != "GET" and command is not None:
                command.observe("write")
            if method == "POST":
                return self.github.create_issue_comment(40, payload["body"])
            if method == "PUT":
                self.github.replace_issue_labels(40, payload["labels"])
                return self.github.issue(40)["labels"]
            if endpoint == "user":
                return self.github.authenticated_user()
            if path == "":
                return self.github.repository_metadata()
            if "/issues/comments/" in path:
                return self.github.issue_comment(40, int(path.rsplit("/", 1)[1]))
            if path.startswith("/issues/40/comments"):
                return self.github.issue_comments(40)
            if path == "/issues/40":
                return self.github.issue(40)
            if path.startswith("/branches/"):
                return self.github.branch("issues/40")
            if path.startswith("/git/commits/"):
                commit = path.rsplit("/", 1)[1]
                return {"sha": commit, "tree": {"sha": self.git(self.root, "rev-parse", f"{commit}^{{tree}}")}}
            if path.startswith("/git/trees/"):
                tree = path.split("/git/trees/")[1].split("?")[0]
                rows = self.git(self.root, "ls-tree", *(["-r"] if "recursive" in path else []), tree).splitlines()
                return {"sha": tree, "truncated": False, "tree": [
                    dict(zip(("mode", "type", "sha", "path"), row.split(None, 3))) for row in rows]}
            if path.startswith("/contents/"):
                name, ref = path.removeprefix("/contents/").split("?ref=")
                content = self.github.regular_content_at_ref(name, ref)
                return {"type": "file", "path": name, "size": len(content), "encoding": "base64",
                        "content": base64.b64encode(content).decode("ascii"),
                        "sha": self.git(self.root, "rev-parse", f"{ref}:{name}")}
            raise GitHubError(f"no test response for {path}")

        def no_combined_read(*_arguments):
            raise GitHubError("REST only")

        counts = {}
        for labels in ((), ("phase:requirements",), ("kind:single", "phase:requirements")):
            self.setUp()
            self.github.labels = list(labels)
            self.prepare()
            sent = []
            with patch.object(GitHub, "request", endpoint_reader), patch.object(GitHub, "_graphql", no_combined_read), \
                    patch("p_ases.cli.GitHub", side_effect=GitHub):
                status, output = self.command("issue", "phase-evidence", "40", "requirements", "specification",
                                              "--root", str(self.root))
                self.assertEqual(0, status, output)
                evidence, sent = sent, []
                status, output = self.advance("specification", "--phase-evidence-comment-id",
                                              str(json.loads(output)["comment_id"]))
                self.assertEqual(0, status, output)
            counts[labels] = (Counter(evidence), Counter(sent))
        self.assertGreater(sum(counts[()][0].values()), 10)
        for labels, value in counts.items():
            with self.subTest(labels=labels):
                self.assertEqual(counts[()], value)

    def test_the_next_condition_names_a_lost_phase_label(self):
        def issue_row():
            _status, output = self.command("delivery", "next", "40", "--root", str(self.root))
            return next(row for row in json.loads(output)["conditions"] if row["condition"] == "issue")

        with patch("p_ases.cli._read_only_github", side_effect=lambda github: github):
            self.assertEqual("SATISFIED", issue_row()["status"])
            self.github.create_issue_comment(40, "PASES_PHASE_RESTART_APPLIED_V1\n{}")
            row = issue_row()
        self.assertEqual("MISSING", row["status"], row)
        self.assertIn("already left requirements", row["reason"])


if __name__ == "__main__":
    unittest.main()
