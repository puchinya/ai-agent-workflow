from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import os
import shutil
import sys
import subprocess
import tempfile
import threading
import time
import unittest
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.adc import (
    ADCPointer, ADCError, adc_forward_generation_session, inspect_adc_pointer_repair,
    parse_adc, publish_adc, restore_adc,
    ADCPointer, ADCError, VerifiedADC, adc_forward_generation_session, parse_adc, publish_adc, restore_adc,
    inspect_adc_supersede_repair, refresh_adc_forward_generation_session, validate_approval_ready_adc, verify_adc,
    verify_adc_forward_generations, verify_adc_generation,
)
from p_ases.adc_preflight import (
    ADCPreflightError, _build_scoped_paths, approved_path_scope, candidate_preflight,
)
from p_ases.github import GitHub, GitHubError
from p_ases.owner_authorization import _decision_body_v4, create_authorization_plan
from p_ases.owner_authorization import OwnerAuthorizationError
from p_ases.cli import _publish_owner_approved_ordinary_adc
from p_ases.intake import (
    Decision,
    Intent,
    decide,
    draft_from_request,
    from_chat,
    from_file,
    from_issue,
)


def adc_bytes(repository: str = "octo/repo", *, child_key: str | None = None,
              issue: int | None = 1, newline: str = "\n", requirement_id: str = "REQ-01") -> bytes:
    metadata = [
        "# Agent Development Contract",
        f"Repository: {repository}",
    ]
    if issue is not None:
        metadata.append(f"Issue: #{issue}")
    if child_key is not None:
        metadata.append(f"Child key: {child_key}")
    metadata.extend([
        "State: approved",
        "",
        "## Issue",
        "Implement the scoped workflow change.",
        "",
        "## Scope and change kind",
        "Scope: ADC intake and lifecycle.",
        "Change kind: implementation and tests.",
        "",
        "## Requirements",
        f"- {requirement_id}: Accept the explicit supported input paths.",
        "",
        "## Architecture decisions",
        "Use the standard-library runtime.",
        "",
        "## Artifact impact",
        "Runtime and tests are created; product behavior is unchanged.",
        "",
        "## Exact changes",
        "Add the scoped core modules.",
        "",
        "## Invariants and non-goals",
        "Keep payload bytes exact.",
        "",
        "## Verification obligations",
        "Run the focused regression tests.",
        "",
        "## Reviewer Checklist",
        "- [ ] Verify exact ADC identity.",
        "- [ ] Verify failure paths.",
        "",
        "## Completion gates",
        "Open a review-ready PR and stop at User Review.",
        "",
    ])
    return newline.join(metadata).encode("utf-8")


class FakeGitHub:
    def __init__(self, repo: str = "octo/repo", issue_number: int = 1) -> None:
        self.repo = repo
        self.issue_number = issue_number
        self.issue_data = {
            "id": 1001,
            "number": issue_number,
            "repository_url": f"https://api.github.com/repos/{repo}",
            "state": "open",
            "body": "# Parent issue\nKeep this text.\n",
            "pull_request": None,
            "sub_issues_summary": {"total": 0}, "labels": [{"name": "kind:single"}],
        }
        self.comments: dict[int, dict[str, object]] = {}
        self.next_comment_id = 2001
        self.race_body: str | None = None
        self.concurrent_body_on_pointer_record: str | None = None
        self.competing_pointer_body: str | None = None
        self.wrong_comment_issue = False
        self.fail_pointer_commit = False
        self.issue_update_calls = 0
        self.extra_listed_comments: list[dict[str, object]] = []
        self.altered_readback: dict[int, str] = {}
        self.issue_comments_calls = 0
        self.issue_comment_calls = 0
        self.after_first_comment_list = None
        self.owner_login = repo.split("/", 1)[0]
        self.permission_roles = {"collaborator": "write"}
        self.permission_user_ids = {"collaborator": 102, "outside": 909, "other": 910}
        self.permission_error: GitHubError | None = None
        self.permission_user_id_override: int | None = None
        self.authenticated_identity = {"id": 101, "login": self.owner_login, "type": "User"}
        self.comment_identity: dict[str, object] | None = {
            "user": copy.deepcopy(self.authenticated_identity),
            "author_association": "OWNER",
        }

    def repository_metadata(self) -> dict[str, object]:
        return {
            "full_name": self.repo,
            "owner": {"id": 101, "login": self.owner_login, "type": "User"},
        }

    def authenticated_user(self) -> dict[str, object]:
        return copy.deepcopy(self.authenticated_identity)

    def collaborator_permission(self, login: str) -> dict[str, object]:
        if self.permission_error is not None:
            raise self.permission_error
        key = login.casefold()
        user_id = self.permission_user_ids.get(key, 911)
        if self.permission_user_id_override is not None:
            user_id = self.permission_user_id_override
        return {
            "permission": self.permission_roles.get(key, "none"),
            "user": {"id": user_id, "login": login, "type": "User"},
        }

    def issue(self, number: int) -> dict[str, object]:
        assert number == self.issue_number
        return copy.deepcopy(self.issue_data)

    def create_issue_comment(self, number: int, body: str) -> dict[str, object]:
        assert number == self.issue_number
        if body.startswith("<!-- PASES_ADC_POINTER_V1\n"):
            if self.concurrent_body_on_pointer_record is not None:
                self.issue_data["body"] = self.concurrent_body_on_pointer_record
            if self.competing_pointer_body is not None:
                competing_id = self.next_comment_id
                self.next_comment_id += 1
                self.comments[competing_id] = {
                    "id": competing_id,
                    "body": self.competing_pointer_body,
                    "issue_url": f"https://api.github.com/repos/{self.repo}/issues/{number}",
                    "user": {"id": 101, "login": self.owner_login, "type": "User"},
                    "author_association": "COLLABORATOR",
                }
                self.competing_pointer_body = None
            if self.fail_pointer_commit:
                raise GitHubError("simulated pointer journal write failure")
        comment_id = self.next_comment_id
        self.next_comment_id += 1
        comment = {
            "id": comment_id,
            "body": body,
            "created_at": "2026-10-18T08:00:00Z",
            "updated_at": "2026-10-18T08:00:00Z",
            "url": f"https://api.github.com/repos/{self.repo}/issues/comments/{comment_id}",
            "issue_url": f"https://api.github.com/repos/{self.repo}/issues/{number}",
            "html_url": f"https://github.com/{self.repo}/issues/{number}#issuecomment-{comment_id}",
        }
        if self.comment_identity is not None:
            comment.update(copy.deepcopy(self.comment_identity))
        self.comments[comment_id] = comment
        return copy.deepcopy(self.comments[comment_id])

    def issue_comment(self, number: int, comment_id: int) -> dict[str, object]:
        assert number == self.issue_number
        self.issue_comment_calls += 1
        if comment_id not in self.comments:
            raise GitHubError("Issue comment not found", status_code=404)
        comment = copy.deepcopy(self.comments[comment_id])
        if comment_id in self.altered_readback:
            comment["body"] = self.altered_readback[comment_id]
        if self.race_body is not None:
            self.issue_data["body"] = self.race_body
        if self.wrong_comment_issue:
            comment["issue_url"] = "https://api.github.com/repos/octo/repo/issues/2"
        return comment

    def issue_comments(self, number: int) -> list[dict[str, object]]:
        assert number == self.issue_number
        self.issue_comments_calls += 1
        rows = ([copy.deepcopy(comment) for comment in self.comments.values()]
                + copy.deepcopy(self.extra_listed_comments))
        if self.issue_comments_calls == 1 and callable(self.after_first_comment_list):
            callback = self.after_first_comment_list
            self.after_first_comment_list = None
            callback(self)
        return rows

    def update_issue(self, number: int, body: str) -> dict[str, object]:
        assert number == self.issue_number
        self.issue_update_calls += 1
        self.issue_data["body"] = body
        return self.issue(number)


class ScopeRecordJournalTrustTests(unittest.TestCase):
    def setUp(self):
        from p_ases.implementation_scope import PLAN_SCHEMA, _record_body

        self.github = FakeGitHub()
        self.plan_schema = PLAN_SCHEMA
        self.payload = {
            "schema": PLAN_SCHEMA,
            "repository": "octo/repo",
            "repository_id": 55,
            "issue_number": 1,
            "issue_id": 1001,
            "adc_comment_id": 21,
            "adc_sha256": "a" * 64,
            "binding_generation": 1,
            "binding_sha256": "b" * 64,
            "branch_ref": "feature/scoped",
            "basis_head_sha40": "c" * 40,
            "predecessor_comment_id": None,
            "predecessor_chain_sha256": "d" * 64,
            "entries": [{
                "requirement": "REQ-01", "artifact_role": "runtime-module",
                "path": "runtime/p_ases/example.py", "classification": "edit",
                "reason": "Add the mapped runtime implementation.",
            }],
        }
        self.body = _record_body(PLAN_SCHEMA, self.payload)

    def add_comment(self, *, comment_id=2001, body=None, author=None, created="2026-10-18T08:00:00Z",
                    updated=None):
        row = {
            "id": comment_id,
            "body": self.body if body is None else body,
            "created_at": created,
            "updated_at": created if updated is None else updated,
            "url": f"https://api.github.com/repos/octo/repo/issues/comments/{comment_id}",
            "issue_url": "https://api.github.com/repos/octo/repo/issues/1",
            "html_url": f"https://github.com/octo/repo/issues/1#issuecomment-{comment_id}",
            "user": author or {"id": 101, "login": "octo", "type": "User"},
            "author_association": "OWNER",
        }
        self.github.comments[comment_id] = row
        return row

    def test_verified_outsider_valid_and_malformed_markers_are_ignored_before_parsing(self):
        from p_ases.implementation_scope import _read_record_comments

        self.add_comment(comment_id=2001, author={"id": 909, "login": "outside", "type": "User"})
        self.add_comment(comment_id=2002, body=self.plan_schema + "\nnot-json",
                         author={"id": 909, "login": "outside", "type": "User"})

        self.assertEqual(_read_record_comments(self.github, 1), [])

    def test_trusted_malformed_record_fails_closed(self):
        from p_ases.implementation_scope import ScopeRecordError, _read_record_comments

        self.add_comment(body=self.plan_schema + "\nnot-json")

        with self.assertRaisesRegex(ScopeRecordError, "malformed"):
            _read_record_comments(self.github, 1)

    def test_unavailable_publisher_permission_fails_closed(self):
        from p_ases.implementation_scope import ScopeRecordError, _read_record_comments

        self.add_comment(author={"id": 102, "login": "collaborator", "type": "User"})
        self.github.permission_error = GitHubError("permission lookup unavailable", status_code=503)

        with self.assertRaisesRegex(ScopeRecordError, "permission"):
            _read_record_comments(self.github, 1)

    def test_first_list_snapshot_body_change_is_detected(self):
        from p_ases.implementation_scope import ScopeRecordError, _read_record_comments

        self.add_comment()
        self.github.after_first_comment_list = lambda target: target.comments[2001].update(
            {"body": self.plan_schema + "\n{}"},
        )

        with self.assertRaisesRegex(ScopeRecordError, "identity changed"):
            _read_record_comments(self.github, 1)

    def test_author_change_between_list_and_direct_reads_is_detected(self):
        from p_ases.implementation_scope import ScopeRecordError, _read_record_comments

        self.add_comment()
        self.github.after_first_comment_list = lambda target: target.comments[2001].update({
            "user": {"id": 102, "login": "collaborator", "type": "User"},
            "author_association": "COLLABORATOR",
        })

        with self.assertRaisesRegex(ScopeRecordError, "identity changed"):
            _read_record_comments(self.github, 1)

    def test_edited_trusted_record_is_rejected_even_when_all_reads_match(self):
        from p_ases.implementation_scope import ScopeRecordError, _read_record_comments

        self.add_comment(updated="2026-10-18T08:01:00Z")

        with self.assertRaisesRegex(ScopeRecordError, "edited"):
            _read_record_comments(self.github, 1)

    def test_writer_permission_is_checked_before_comment_creation(self):
        from p_ases.implementation_scope import APPLIED_FIELDS, APPLIED_SCHEMA, _append_exact

        self.github.authenticated_identity = {"id": 102, "login": "collaborator", "type": "User"}
        self.github.permission_error = GitHubError("permission lookup unavailable", status_code=503)
        before = set(self.github.comments)

        with self.assertRaisesRegex(ADCError, "permission"):
            _append_exact(self.github, 1, "test", APPLIED_SCHEMA, APPLIED_FIELDS)

        self.assertEqual(set(self.github.comments), before)

    def test_nonpublisher_writer_is_rejected_before_comment_creation(self):
        from p_ases.implementation_scope import APPLIED_FIELDS, APPLIED_SCHEMA, _append_exact

        self.github.authenticated_identity = {"id": 909, "login": "outside", "type": "User"}
        before = set(self.github.comments)

        with self.assertRaisesRegex(ADCError, "publishing permission"):
            _append_exact(self.github, 1, "test", APPLIED_SCHEMA, APPLIED_FIELDS)

        self.assertEqual(set(self.github.comments), before)


class ADCValidationTests(unittest.TestCase):
    def test_collaborator_permission_none_is_a_valid_nonparticipant_response(self):
        github = GitHub("octo/repo")
        response = {"permission": "none", "user": {"id": 909, "login": "outside", "type": "User"}}
        with patch.object(github, "request", return_value=response):
            self.assertEqual(github.collaborator_permission("outside"), response)

    def test_area_scoped_requirement_ids_are_preserved_for_traceability(self):
        contract = parse_adc(adc_bytes(requirement_id="REQ-WF-001"), "octo/repo", 1)
        self.assertEqual(contract.requirement_ids, ("REQ-WF-001",))

    def test_exact_bytes_and_crlf_are_preserved(self):
        payload = adc_bytes(newline="\r\n")
        contract = parse_adc(payload, "octo/repo", 1)
        self.assertEqual(contract.content, payload)
        self.assertEqual(contract.sha256, hashlib.sha256(payload).hexdigest())
        self.assertEqual(contract.byte_length, len(payload))
        self.assertEqual(contract.requirement_ids, ("REQ-01",))

    def test_repository_and_issue_must_match_selected_target(self):
        with self.assertRaisesRegex(ADCError, "Repository does not match"):
            parse_adc(adc_bytes("someone/else"), "octo/repo", 1)
        with self.assertRaisesRegex(ADCError, "Issue metadata does not match"):
            parse_adc(adc_bytes(issue=2), "octo/repo", 1)

    def test_code_fence_headings_are_not_sections(self):
        payload = adc_bytes().replace(
            b"## Exact changes\nAdd the scoped core modules.",
            b"## Exact changes\n```md\n## Requirements\n- REQ-99: not a section\n```\nAdd the scoped core modules.",
        )
        contract = parse_adc(payload, "octo/repo", 1)
        self.assertEqual(contract.requirement_ids, ("REQ-01",))

    def test_code_fence_requirement_examples_are_not_requirements(self):
        payload = adc_bytes().replace(
            b"- REQ-01: Accept the explicit supported input paths.",
            b"- REQ-01: Accept the explicit supported input paths.\n```md\n- REQ-99: example only\n```\n    - REQ-98: indented code example",
        )
        contract = parse_adc(payload, "octo/repo", 1)
        self.assertEqual(contract.requirement_ids, ("REQ-01",))

    def test_code_fence_metadata_cannot_override_the_contract_header(self):
        payload = adc_bytes().replace(
            b"Issue: #1\n",
            b"Issue: #1\n```md\nRepository: attacker/repo\nChild key: fake\n```\n",
        )
        contract = parse_adc(payload, "octo/repo", 1)
        self.assertIsNone(contract.child_key)

    def test_missing_section_duplicate_req_and_secret_fail_closed(self):
        payload = adc_bytes().replace(b"## Artifact impact\nRuntime and tests are created; product behavior is unchanged.\n\n", b"")
        with self.assertRaisesRegex(ADCError, "missing required sections"):
            parse_adc(payload, "octo/repo", 1)
        duplicate = adc_bytes().replace(b"- REQ-01: Accept", b"- REQ-01: First\n- REQ-01: Accept")
        with self.assertRaisesRegex(ADCError, "duplicate REQ-IDs"):
            parse_adc(duplicate, "octo/repo", 1)
        secret = adc_bytes().replace(b"Keep payload bytes exact.", b"api_key=example-secret-value")
        with self.assertRaisesRegex(ADCError, "credential or secret"):
            parse_adc(secret, "octo/repo", 1)

    def test_approval_preflight_rejects_draft_title_header_and_status(self):
        draft_title = adc_bytes().replace(
            b"# Agent Development Contract", "# Agent Development Contract — successor-draft".encode("utf-8"), 1,
        )
        draft_header = adc_bytes().replace(
            b"\nState: approved", "\nDraft only — not approved for execution or publication.\nState: approved".encode("utf-8"), 1,
        )
        draft_state = adc_bytes().replace(b"State: approved", b"State: draft", 1)
        for candidate in (draft_title, draft_header, draft_state):
            with self.subTest(candidate=candidate[:80]), self.assertRaises(ADCError):
                validate_approval_ready_adc(candidate, "octo/repo", 1)
            # Structural and historical parsing deliberately remain compatible.
            self.assertEqual(parse_adc(candidate, "octo/repo", 1).content, candidate)

    def test_approval_preflight_ignores_draft_prose_outside_header(self):
        candidate = adc_bytes().replace(
            b"## Exact changes\nAdd the scoped core modules.",
            b"## Exact changes\nThe historical draft said Draft only; this final section is descriptive.",
        )
        self.assertEqual(validate_approval_ready_adc(candidate, "octo/repo", 1).content, candidate)

    def test_approval_preflight_requires_exact_declared_predecessor(self):
        predecessor = ADCPointer(41, "a" * 64, 1234, "approved")
        stale = adc_bytes("puchinya/ai-agent-workflow", issue=63).replace(
            b"Repository: puchinya/ai-agent-workflow\n",
            b"Repository: puchinya/ai-agent-workflow\nPredecessor ADC: Issue #63 comment #40, SHA-256 `" + b"b" * 64 + b"`\n",
            1,
        )
        with self.assertRaisesRegex(ADCError, "does not match the current approved pointer"):
            validate_approval_ready_adc(
                stale, "puchinya/ai-agent-workflow", 63,
                current_pointer=predecessor, check_current_pointer=True,
            )
        exact = stale.replace(b"Issue #63 comment #40, SHA-256 `" + b"b" * 64,
                              b"Issue #63 comment #41, SHA-256 `" + b"a" * 64, 1)
        self.assertEqual(validate_approval_ready_adc(
            exact, "puchinya/ai-agent-workflow", 63,
            current_pointer=predecessor, check_current_pointer=True,
        ).content, exact)

    def test_predecessor_declaration_is_optional_and_validated_for_any_issue(self):
        current = ADCPointer(6244160653, "f1cab9b9edca34d4e80c486642059881b62abd5d95b993999a52494494bafac8",
                             2048, "approved")
        candidate = adc_bytes("puchinya/ai-agent-workflow", issue=63)
        self.assertEqual(validate_approval_ready_adc(
            candidate, "puchinya/ai-agent-workflow", 63,
            current_pointer=current, check_current_pointer=True,
        ).content, candidate)
        candidate = candidate.replace(
            b"Repository: puchinya/ai-agent-workflow\n",
            b"Repository: puchinya/ai-agent-workflow\nPredecessor ADC: Issue #63 comment #6244160653, SHA-256 `f1cab9b9edca34d4e80c486642059881b62abd5d95b993999a52494494bafac8`\n",
            1,
        )
        self.assertEqual(validate_approval_ready_adc(
            candidate, "puchinya/ai-agent-workflow", 63,
            current_pointer=current, check_current_pointer=True,
        ).content, candidate)

    def test_predecessor_byte_suffix_is_canonical_and_matches_only_current_pointer(self):
        current = ADCPointer(41, "a" * 64, 2048, "approved")
        prefix = b"Repository: puchinya/ai-agent-workflow\n"
        header = (b"Predecessor ADC: Issue #63 comment #41, SHA-256 `" + b"a" * 64
                  + b"` (2048 bytes)\n")
        candidate = adc_bytes("puchinya/ai-agent-workflow", issue=63).replace(
            prefix, prefix + header, 1,
        )
        self.assertEqual(validate_approval_ready_adc(
            candidate, "puchinya/ai-agent-workflow", 63,
            current_pointer=current, check_current_pointer=True,
        ).content, candidate)
        wrong_length = candidate.replace(b"(2048 bytes)", b"(2049 bytes)", 1)
        with self.assertRaisesRegex(ADCError, "does not match the current approved pointer"):
            validate_approval_ready_adc(
                wrong_length, "puchinya/ai-agent-workflow", 63,
                current_pointer=current, check_current_pointer=True,
            )
        for suffix in (b"(historical note)", b"(02048 bytes)", b"(0 bytes)"):
            with self.subTest(suffix=suffix), self.assertRaisesRegex(ADCError, "malformed"):
                validate_approval_ready_adc(
                    candidate.replace(b"(2048 bytes)", suffix, 1),
                    "puchinya/ai-agent-workflow", 63,
                    current_pointer=current, check_current_pointer=True,
                )
        with self.assertRaisesRegex(ADCError, "direct current pointer"):
            validate_approval_ready_adc(candidate, "puchinya/ai-agent-workflow", 63)
        invalid_pointer = ADCPointer(41, "a" * 64, True, "approved")
        with self.assertRaisesRegex(ADCError, "byte length is invalid"):
            validate_approval_ready_adc(
                candidate, "puchinya/ai-agent-workflow", 63,
                current_pointer=invalid_pointer, check_current_pointer=True,
            )

    def test_final_issue63_candidate_is_approval_ready_for_exact_journal_predecessor(self):
        candidate = (ROOT / "docs/contracts/issue-63-successor-adc-final.md").read_bytes()
        current = ADCPointer(
            6244160653,
            "f1cab9b9edca34d4e80c486642059881b62abd5d95b993999a52494494bafac8",
            2048,
            "approved",
        )
        self.assertEqual(validate_approval_ready_adc(
            candidate,
            "puchinya/ai-agent-workflow",
            63,
            current_pointer=current,
            check_current_pointer=True,
        ).content, candidate)


class ADCForwardGenerationCacheTests(unittest.TestCase):
    def test_nested_same_identity_sessions_reuse_the_outer_verified_range(self):
        github = GitHub("octo/repo")
        generations = tuple(
            SimpleNamespace(pointer=ADCPointer(comment_id, digest, 100, "approved"))
            for comment_id, digest in zip((2101, 2102, 2103), ("1" * 64, "2" * 64, "3" * 64))
        )
        with patch("p_ases.adc._verify_adc_forward_generations_uncached",
                   return_value=generations) as verify:
            with adc_forward_generation_session(github, 1):
                with adc_forward_generation_session(github, 1):
                    full = verify_adc_forward_generations(
                        github, 1, prior_comment_id=2101, prior_sha256="1" * 64,
                        current_comment_id=2103, current_sha256="3" * 64,
                    )
                    middle = verify_adc_forward_generations(
                        github, 1, prior_comment_id=2101, prior_sha256="1" * 64,
                        current_comment_id=2102, current_sha256="2" * 64,
                        allow_historical_target=True,
                    )
                    self.assertEqual(len(full), 3)
                    self.assertEqual([row.pointer.comment_id for row in middle], [2101, 2102])
                    self.assertEqual(verify.call_count, 1)

    def test_session_does_not_reuse_ranges_after_client_repository_identity_changes(self):
        github = GitHub("octo/repo")
        generations = tuple(
            SimpleNamespace(pointer=ADCPointer(comment_id, digest, 100, "approved"))
            for comment_id, digest in zip((2201, 2202), ("1" * 64, "2" * 64))
        )
        with patch("p_ases.adc._verify_adc_forward_generations_uncached",
                   return_value=generations) as verify:
            with adc_forward_generation_session(github, 1):
                verify_adc_forward_generations(
                    github, 1, prior_comment_id=2201, prior_sha256="1" * 64,
                    current_comment_id=2202, current_sha256="2" * 64,
                )
                github.repo = "other/repo"
                verify_adc_forward_generations(
                    github, 1, prior_comment_id=2201, prior_sha256="1" * 64,
                    current_comment_id=2202, current_sha256="2" * 64,
                )
                self.assertEqual(verify.call_count, 2)

    def test_read_session_reuses_validated_ranges_and_final_refresh_discards_them(self):
        github = GitHub("octo/repo")
        generations = tuple(
            SimpleNamespace(pointer=ADCPointer(comment_id, digest, 100, "approved"))
            for comment_id, digest in zip((2001, 2002, 2003), ("1" * 64, "2" * 64, "3" * 64))
        )
        with patch("p_ases.adc._verify_adc_forward_generations_uncached",
                   return_value=generations) as verify:
            with adc_forward_generation_session(github, 1):
                full = verify_adc_forward_generations(
                    github, 1, prior_comment_id=2001, prior_sha256="1" * 64,
                    current_comment_id=2003, current_sha256="3" * 64,
                    allow_historical_target=True,
                )
                earlier = verify_adc_forward_generations(
                    github, 1, prior_comment_id=2001, prior_sha256="1" * 64,
                    current_comment_id=2002, current_sha256="2" * 64,
                    allow_historical_target=True,
                )
                self.assertEqual(len(full), 3)
                self.assertEqual([row.pointer.comment_id for row in earlier], [2001, 2002])
                self.assertEqual(verify.call_count, 1)

                refresh_adc_forward_generation_session(github, 1)
                verify_adc_forward_generations(
                    github, 1, prior_comment_id=2001, prior_sha256="1" * 64,
                    current_comment_id=2003, current_sha256="3" * 64,
                    allow_historical_target=True,
                )
                self.assertEqual(verify.call_count, 2)

    def test_historical_cache_cannot_satisfy_a_strict_current_generation_check(self):
        github = GitHub("octo/repo")
        generations = tuple(
            SimpleNamespace(pointer=ADCPointer(comment_id, digest, 100, "approved"))
            for comment_id, digest in zip((2001, 2002), ("1" * 64, "2" * 64))
        )
        with patch("p_ases.adc._verify_adc_forward_generations_uncached",
                   return_value=generations) as verify:
            with adc_forward_generation_session(github, 1):
                verify_adc_forward_generations(
                    github, 1, prior_comment_id=2001, prior_sha256="1" * 64,
                    current_comment_id=2002, current_sha256="2" * 64,
                    allow_historical_target=True,
                )
                verify_adc_forward_generations(
                    github, 1, prior_comment_id=2001, prior_sha256="1" * 64,
                    current_comment_id=2002, current_sha256="2" * 64,
                )
                self.assertEqual(verify.call_count, 2)

    def test_cache_misses_on_client_issue_or_range_identity_changes(self):
        github = GitHub("octo/repo")
        other_client = GitHub("octo/repo")
        generations = tuple(
            SimpleNamespace(pointer=ADCPointer(comment_id, digest, 100, "approved"))
            for comment_id, digest in zip((2301, 2302, 2303), ("1" * 64, "2" * 64, "3" * 64))
        )
        with patch("p_ases.adc._verify_adc_forward_generations_uncached",
                   return_value=generations) as verify:
            with adc_forward_generation_session(github, 1):
                verify_adc_forward_generations(
                    github, 1, prior_comment_id=2301, prior_sha256="1" * 64,
                    current_comment_id=2302, current_sha256="2" * 64,
                )
                verify_adc_forward_generations(
                    other_client, 1, prior_comment_id=2301, prior_sha256="1" * 64,
                    current_comment_id=2302, current_sha256="2" * 64,
                )
                verify_adc_forward_generations(
                    github, 2, prior_comment_id=2301, prior_sha256="1" * 64,
                    current_comment_id=2302, current_sha256="2" * 64,
                )
                verify_adc_forward_generations(
                    github, 1, prior_comment_id=2301, prior_sha256="1" * 64,
                    current_comment_id=2302, current_sha256="4" * 64,
                )
                self.assertEqual(verify.call_count, 4)

    def test_unapproved_range_is_never_reused_from_a_session(self):
        github = GitHub("octo/repo")
        generations = tuple(
            SimpleNamespace(pointer=ADCPointer(comment_id, digest, 100, state))
            for comment_id, digest, state in (
                (2401, "1" * 64, "approved"), (2402, "2" * 64, "draft"),
            )
        )
        with patch("p_ases.adc._verify_adc_forward_generations_uncached",
                   return_value=generations) as verify:
            with adc_forward_generation_session(github, 1):
                for _ in range(2):
                    verify_adc_forward_generations(
                        github, 1, prior_comment_id=2401, prior_sha256="1" * 64,
                        current_comment_id=2402, current_sha256="2" * 64,
                        allow_historical_target=True,
                    )
                self.assertEqual(verify.call_count, 2)


class ADCForwardGenerationBatchTests(unittest.TestCase):
    def _published_chain(self, count: int) -> tuple[FakeGitHub, list[ADCPointer]]:
        github = FakeGitHub()
        pointers: list[ADCPointer] = []
        for index in range(count):
            payload = adc_bytes(requirement_id=f"REQ-{index + 1}")
            pointer = publish_adc(
                github, 1, payload, state="approved", explicitly_approved=True,
                supersede=bool(pointers),
            )
            pointers.append(pointer)
        github.issue_comments_calls = 0
        github.issue_comment_calls = 0
        return github, pointers

    def test_one_successor_and_many_successors_use_exactly_two_full_snapshots(self):
        for generation_count in (2, 55):
            with self.subTest(generation_count=generation_count):
                github, pointers = self._published_chain(generation_count)
                active = 0
                maximum_active = 0
                lock = threading.Lock()
                overlapped = threading.Event()
                original_issue_comment = github.issue_comment

                def tracked_issue_comment(number: int, comment_id: int):
                    nonlocal active, maximum_active
                    with lock:
                        active += 1
                        maximum_active = max(maximum_active, active)
                        if active > 1:
                            overlapped.set()
                    try:
                        # Hold the first read until another one runs, so that a busy computer does not matter.
                        if not overlapped.wait(10):
                            overlapped.set()
                        time.sleep(0.002)
                        return original_issue_comment(number, comment_id)
                    finally:
                        with lock:
                            active -= 1

                github.issue_comment = tracked_issue_comment
                rows = verify_adc_forward_generations(
                    github, 1,
                    prior_comment_id=pointers[0].comment_id,
                    prior_sha256=pointers[0].sha256,
                    current_comment_id=pointers[-1].comment_id,
                    current_sha256=pointers[-1].sha256,
                )
                self.assertEqual(len(rows), generation_count)
                self.assertEqual(github.issue_comments_calls, 2)
                self.assertEqual(github.issue_comment_calls, 2 * generation_count)
                self.assertGreater(maximum_active, 1)
                self.assertLessEqual(maximum_active, 16)

    def test_direct_read_failure_still_joins_both_complete_batches_and_returns_no_rows(self):
        github, pointers = self._published_chain(3)
        original_issue_comment = github.issue_comment
        failed_once = False
        attempts = 0

        def fail_one_before_read(number: int, comment_id: int):
            nonlocal attempts, failed_once
            attempts += 1
            if comment_id == pointers[1].comment_id and not failed_once:
                failed_once = True
                raise GitHubError("simulated direct-read failure")
            return original_issue_comment(number, comment_id)

        github.issue_comment = fail_one_before_read
        with self.assertRaisesRegex(ADCError, "direct read failed"):
            verify_adc_forward_generations(
                github, 1,
                prior_comment_id=pointers[0].comment_id,
                prior_sha256=pointers[0].sha256,
                current_comment_id=pointers[-1].comment_id,
                current_sha256=pointers[-1].sha256,
            )
        self.assertEqual(github.issue_comments_calls, 2)
        self.assertEqual(github.issue_comment_calls, 2 * len(pointers) - 1)
        self.assertEqual(attempts, 2 * len(pointers))

    def test_pointer_and_adc_snapshot_drift_fails_closed(self):
        for mutation in ("insert", "delete", "duplicate", "reorder", "edit"):
            with self.subTest(mutation=mutation):
                github, pointers = self._published_chain(3)
                pointer_rows = [
                    row for row in github.comments.values()
                    if isinstance(row.get("body"), str)
                    and row["body"].startswith("<!-- PASES_ADC_POINTER_V1")
                ]

                def mutate(target: FakeGitHub) -> None:
                    if mutation == "insert":
                        duplicate = copy.deepcopy(pointer_rows[-1])
                        duplicate_id = max(target.comments) + 1
                        duplicate["id"] = duplicate_id
                        duplicate["url"] = f"https://api.github.com/repos/octo/repo/issues/comments/{duplicate_id}"
                        duplicate["html_url"] = f"https://github.com/octo/repo/issues/1#issuecomment-{duplicate_id}"
                        target.comments[duplicate_id] = duplicate
                    elif mutation == "delete":
                        del target.comments[pointers[1].comment_id]
                    elif mutation == "duplicate":
                        target.extra_listed_comments.append(copy.deepcopy(pointer_rows[0]))
                    elif mutation == "reorder":
                        target.comments = dict(reversed(list(target.comments.items())))
                    elif mutation == "edit":
                        target.comments[pointers[1].comment_id]["body"] = "changed ADC bytes"

                github.after_first_comment_list = mutate
                with self.assertRaises(ADCError):
                    verify_adc_forward_generations(
                        github, 1,
                        prior_comment_id=pointers[0].comment_id,
                        prior_sha256=pointers[0].sha256,
                        current_comment_id=pointers[-1].comment_id,
                        current_sha256=pointers[-1].sha256,
                    )
                self.assertEqual(github.issue_comments_calls, 2)

class ADCPublicationTests(unittest.TestCase):
    def setUp(self):
        self.github = FakeGitHub()
        self.payload = adc_bytes()

    def adc_comment_ids(self):
        return {
            comment_id for comment_id, comment in self.github.comments.items()
            if isinstance(comment.get("body"), str)
            and comment["body"].startswith("# Agent Development Contract")
        }

    def publication_marker_ids(self):
        return {
            comment_id for comment_id, comment in self.github.comments.items()
            if isinstance(comment.get("body"), str)
            and comment["body"].startswith("<!-- PASES_ADC_PUBLISH_V1\n")
        }

    def pointer_record_ids(self):
        return {
            comment_id for comment_id, comment in self.github.comments.items()
            if isinstance(comment.get("body"), str)
            and comment["body"].startswith("<!-- PASES_ADC_POINTER_V1\n")
        }

    def repair_successor(self, predecessor, issue_number=71):
        successor = adc_bytes("puchinya/ai-agent-workflow", issue=issue_number).replace(b"REQ-01", b"REQ-02")
        declaration = (
            f"Predecessor ADC: Issue #{issue_number} comment #{predecessor.comment_id}, "
            f"SHA-256 `{predecessor.sha256}` ({predecessor.byte_length} bytes)\n"
        ).encode()
        return successor.replace(
            b"Repository: puchinya/ai-agent-workflow\n",
            b"Repository: puchinya/ai-agent-workflow\n" + declaration,
            1,
        )

    def test_adc_pointer_repair_finds_only_the_last_verified_approved_anchor(self):
        self.github = FakeGitHub("puchinya/ai-agent-workflow", 71)
        original = adc_bytes("puchinya/ai-agent-workflow", issue=71)
        anchor = publish_adc(self.github, 71, original, state="approved", explicitly_approved=True)
        damaged = self.github.create_issue_comment(
            71, "<!-- PASES_ADC_POINTER_V1\ntruncated immutable pointer record -->",
        )

        observed_anchor, observation = inspect_adc_pointer_repair(self.github, 71)

        self.assertEqual(observed_anchor, anchor)
        self.assertEqual(observation["schema"], "PASES_ADC_POINTER_REPAIR_OBSERVATION_V1")
        self.assertEqual(observation["anchor_record_comment_id"], min(self.pointer_record_ids()))
        self.assertEqual(observation["damaged_records"], [{
            "comment_id": damaged["id"],
            "body_sha256": hashlib.sha256(damaged["body"].encode()).hexdigest(),
        }])

    def test_adc_pointer_repair_rejects_missing_anchor_and_observation_drift(self):
        self.github = FakeGitHub("puchinya/ai-agent-workflow", 71)
        self.github.create_issue_comment(
            71, "<!-- PASES_ADC_POINTER_V1\ntruncated immutable pointer record -->",
        )
        with self.assertRaisesRegex(ADCError, "approved anchor"):
            inspect_adc_pointer_repair(self.github, 71)

        self.github = FakeGitHub("puchinya/ai-agent-workflow", 71)
        anchor = publish_adc(
            self.github, 71, adc_bytes("puchinya/ai-agent-workflow", issue=71),
            state="approved", explicitly_approved=True,
        )
        damaged = self.github.create_issue_comment(
            71, "<!-- PASES_ADC_POINTER_V1\ntruncated immutable pointer record -->",
        )
        _anchor, observation = inspect_adc_pointer_repair(self.github, 71)
        self.github.comments[damaged["id"]]["body"] = "<!-- PASES_ADC_POINTER_V1\nchanged -->"
        with self.assertRaisesRegex(ADCError, "observation changed"):
            inspect_adc_pointer_repair(self.github, 71, expected_observation=observation)

    def test_adc_repair_windows_replacement_uses_write_through(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock

        move = MagicMock(return_value=1)
        kernel = SimpleNamespace(MoveFileExW=move)
        destination = Path("state.json")
        with patch("p_ases.adc.os", SimpleNamespace(name="nt")), \
                patch("ctypes.WinDLL", return_value=kernel, create=True):
            from p_ases.adc import _replace_adc_repair_state
            _replace_adc_repair_state("temporary", destination)
        move.assert_called_once_with("temporary", str(destination), 0x00000009)

    def test_adc_pointer_repair_publishes_new_generation_without_rewriting_history(self):
        self.github = FakeGitHub("puchinya/ai-agent-workflow", 71)
        owner_id = 3744776
        self.github.authenticated_identity = {"id": owner_id, "login": "puchinya", "type": "User"}
        self.github.comment_identity = {
            "user": copy.deepcopy(self.github.authenticated_identity),
            "author_association": "OWNER",
        }
        self.github.repository_metadata = lambda: {
            "id": 1401910271, "full_name": self.github.repo,
            "owner": {"id": owner_id, "login": "puchinya", "type": "User"},
        }
        original = adc_bytes("puchinya/ai-agent-workflow", issue=71)
        anchor = publish_adc(self.github, 71, original, state="approved", explicitly_approved=True)
        damaged = self.github.create_issue_comment(
            71, "<!-- PASES_ADC_POINTER_V1\ntruncated immutable pointer record -->",
        )
        anchor, observation = inspect_adc_pointer_repair(self.github, 71)
        successor = self.repair_successor(anchor)
        candidate_sha256 = hashlib.sha256(successor).hexdigest()
        details = {
            "predecessor_comment_id": anchor.comment_id,
            "predecessor_sha256": anchor.sha256,
            "predecessor_byte_length": anchor.byte_length,
            "predecessor_state": anchor.state,
            "pointer_repair": observation,
        }
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                    patch("p_ases.owner_authorization.head_sha40", return_value="b" * 40):
                plan = create_authorization_plan(
                    self.github, root, operation="ADC_POINTER_REPAIR",
                    subject_sha256=candidate_sha256, issue_number=71,
                    target_issue_number=71, details=details,
                )
            decision_body = _decision_body_v4(
                plan, None, evidence_channel="operator_reported_cli_v1",
            )
            decision_comment = self.github.create_issue_comment(71, decision_body)
            subject_path = root / "successor.md"
            subject_path.write_bytes(successor)
            before = {comment_id: comment["body"] for comment_id, comment in self.github.comments.items()}

            decision_result = {
                "owner_decision_comment_id": decision_comment["id"],
                "evidence_type": "PASES_OWNER_DECISION_V4",
                "evidence_channel": "operator_reported_cli_v1",
            }
            from p_ases import adc as adc_module
            append_artifact = adc_module._append_pointer_repair_artifact

            def interrupt_after_checkpoint(*args, **kwargs):
                comment_id = append_artifact(*args, **kwargs)
                if kwargs.get("label") == "checkpoint":
                    raise ADCError("simulated restart after durable checkpoint")
                return comment_id

            with patch("p_ases.adc._append_pointer_repair_artifact",
                       side_effect=interrupt_after_checkpoint):
                with self.assertRaisesRegex(OwnerAuthorizationError, "simulated restart"):
                    _publish_owner_approved_ordinary_adc(
                        SimpleNamespace(subject_file=subject_path), self.github.repo,
                        self.github, plan, decision_result, subject_bytes=successor, root=root,
                    )
            checkpoint_count = sum(
                1 for comment in self.github.comments.values()
                if isinstance(comment.get("body"), str)
                and comment["body"].startswith("<!-- PASES_ADC_POINTER_REPAIR_V1\n")
            )
            self.assertEqual(checkpoint_count, 1)
            published = _publish_owner_approved_ordinary_adc(
                SimpleNamespace(subject_file=subject_path), self.github.repo,
                self.github, plan, decision_result, subject_bytes=successor, root=root,
            )
            committed_comments = copy.deepcopy(self.github.comments)
            repeated = publish_adc(
                self.github, 71, successor, state="approved", explicitly_approved=True,
                supersede=True, expected_current=anchor, pointer_repair=observation,
                pointer_repair_owner_decision_comment_id=decision_comment["id"],
                pointer_repair_plan_sha256=plan["plan_sha256"],
                pointer_repair_approval_scope_sha256=plan["approval_scope_sha256"],
                attempt_root=root,
            )
            self.assertEqual(repeated.comment_id, published["adc_comment_id"])
            self.assertEqual(self.github.comments, committed_comments)

        self.assertEqual(published["adc_sha256"], candidate_sha256)
        self.assertEqual(verify_adc(self.github, 71).contract.content, successor)
        self.assertEqual(verify_adc_generation(self.github, 71, anchor.comment_id, anchor.sha256,
                                               state="approved").contract.content, original)
        self.assertEqual(self.github.comments[damaged["id"]]["body"],
                         "<!-- PASES_ADC_POINTER_V1\ntruncated immutable pointer record -->")
        self.assertEqual({comment_id: self.github.comments[comment_id]["body"]
                          for comment_id in before}, before)
        repair_records = [comment for comment in self.github.comments.values()
                          if isinstance(comment.get("body"), str)
                          and comment["body"].startswith("<!-- PASES_ADC_POINTER_REPAIR_V1\n")]
        self.assertEqual(len(repair_records), 1)
        self.assertIn(f"Owner Decision Comment ID: {decision_comment['id']}", repair_records[0]["body"])

    def test_issue_71_adc_supersede_repairs_only_an_exact_observed_body_mismatch(self):
        self.github = FakeGitHub("puchinya/ai-agent-workflow", 71)
        original = adc_bytes("puchinya/ai-agent-workflow", issue=71)
        predecessor = publish_adc(
            self.github, 71, original, state="approved", explicitly_approved=True,
        )
        self.github.comments[predecessor.comment_id]["body"] = original.decode() + "\nowner edit"
        self.github.comments[predecessor.comment_id]["updated_at"] = "2026-10-18T08:01:00Z"

        observed_pointer, repair = inspect_adc_supersede_repair(self.github, 71)
        self.assertEqual(observed_pointer, predecessor)
        self.assertEqual(repair["status"], "BODY_MISMATCH")
        before = set(self.github.comments)
        with self.assertRaisesRegex(ADCError, "pointer SHA-256 or byte length"):
            publish_adc(
                self.github, 71, self.repair_successor(predecessor), state="approved",
                explicitly_approved=True, supersede=True, expected_current=predecessor,
            )
        self.assertEqual(set(self.github.comments), before)

        successor = self.repair_successor(predecessor)
        published = publish_adc(
            self.github, 71, successor, state="approved", explicitly_approved=True,
            supersede=True, expected_current=predecessor, repair_predecessor=repair,
        )
        self.assertNotEqual(published.comment_id, predecessor.comment_id)
        self.assertEqual(verify_adc(self.github, 71).contract.content, successor)

    def test_issue_71_adc_supersede_can_repair_a_missing_named_comment(self):
        self.github = FakeGitHub("puchinya/ai-agent-workflow", 71)
        predecessor = publish_adc(
            self.github, 71, adc_bytes("puchinya/ai-agent-workflow", issue=71),
            state="approved", explicitly_approved=True,
        )
        del self.github.comments[predecessor.comment_id]
        observed_pointer, repair = inspect_adc_supersede_repair(self.github, 71)
        self.assertEqual(observed_pointer, predecessor)
        self.assertEqual(repair["status"], "MISSING")

        successor = self.repair_successor(predecessor)
        published = publish_adc(
            self.github, 71, successor, state="approved", explicitly_approved=True,
            supersede=True, expected_current=predecessor, repair_predecessor=repair,
        )
        self.assertEqual(verify_adc(self.github, 71).contract.content, successor)
        self.assertNotEqual(published.comment_id, predecessor.comment_id)

    def test_issue_71_adc_repair_rejects_a_malformed_pointer_record_before_writes(self):
        self.github = FakeGitHub("puchinya/ai-agent-workflow", 71)
        predecessor = publish_adc(
            self.github, 71, adc_bytes("puchinya/ai-agent-workflow", issue=71),
            state="approved", explicitly_approved=True,
        )
        pointer_record_id = max(self.pointer_record_ids())
        self.github.comments[pointer_record_id]["body"] += "\nchanged"
        before = set(self.github.comments)

        with self.assertRaises(ADCError):
            inspect_adc_supersede_repair(self.github, 71)
        self.assertEqual(set(self.github.comments), before)

    def test_adc_supersede_repair_supports_other_ordinary_issues(self):
        for missing in (False, True):
            with self.subTest(missing=missing):
                self.github = FakeGitHub("puchinya/ai-agent-workflow", 128)
                original = adc_bytes("puchinya/ai-agent-workflow", issue=128)
                predecessor = publish_adc(
                    self.github, 128, original, state="approved", explicitly_approved=True,
                )
                if missing:
                    del self.github.comments[predecessor.comment_id]
                else:
                    self.github.comments[predecessor.comment_id]["body"] = original.decode() + "\nowner edit"
                    self.github.comments[predecessor.comment_id]["updated_at"] = "2026-10-18T08:01:00Z"
                observed_pointer, repair = inspect_adc_supersede_repair(self.github, 128)
                self.assertEqual(observed_pointer, predecessor)
                self.assertEqual(repair["status"], "MISSING" if missing else "BODY_MISMATCH")
                successor = self.repair_successor(predecessor, 128)
                published = publish_adc(
                    self.github, 128, successor, state="approved", explicitly_approved=True,
                    supersede=True, expected_current=predecessor, repair_predecessor=repair,
                )
                self.assertNotEqual(published.comment_id, predecessor.comment_id)
                self.assertEqual(verify_adc(self.github, 128).contract.content, successor)

    def test_adc_supersede_repair_excludes_special_bootstrap_and_invalid_kind_targets_before_comment_reads(self):
        for issue_number in (26, 57, 63):
            with self.subTest(issue=issue_number):
                github = FakeGitHub("puchinya/ai-agent-workflow", issue_number)
                with self.assertRaisesRegex(ADCError, "ordinary single or child"):
                    inspect_adc_supersede_repair(github, issue_number)
                self.assertEqual(github.issue_comments_calls, 0)
        parent = "https://api.github.com/repos/puchinya/ai-agent-workflow/issues/9"
        for change, reason in (
                ({"sub_issues_summary": {"total": 2}, "labels": []}, "ordinary single or child"),
                ({"labels": [{"name": "kind:single"}, {"name": "kind:child"}]}, "remove the contradicting"),
                ({"labels": [{"name": "kind:epic"}]}, "remove the contradicting"),
                ({"sub_issues_summary": None, "labels": []}, "kind is undecided"),
                ({"sub_issues_summary": {"total": 1}, "parent_issue_url": parent, "labels": []}, "only one level")):
            with self.subTest(change=change):
                github = FakeGitHub("puchinya/ai-agent-workflow", 128)
                github.issue_data.update(change)
                with self.assertRaisesRegex(ADCError, reason):
                    inspect_adc_supersede_repair(github, 128)
                self.assertEqual(github.issue_comments_calls, 0)

    def test_issue_71_adc_supersede_repair_blocks_when_the_observation_drifts(self):
        self.github = FakeGitHub("puchinya/ai-agent-workflow", 71)
        original = adc_bytes("puchinya/ai-agent-workflow", issue=71)
        predecessor = publish_adc(
            self.github, 71, original, state="approved", explicitly_approved=True,
        )
        self.github.comments[predecessor.comment_id]["body"] = original.decode() + "\nfirst edit"
        self.github.comments[predecessor.comment_id]["updated_at"] = "2026-10-18T08:01:00Z"
        _pointer, repair = inspect_adc_supersede_repair(self.github, 71)
        self.github.comments[predecessor.comment_id]["body"] += "\nsecond edit"
        self.github.comments[predecessor.comment_id]["updated_at"] = "2026-10-18T08:02:00Z"
        before = set(self.github.comments)

        with self.assertRaisesRegex(ADCError, "repair predecessor differs from the exact approved observation"):
            publish_adc(
                self.github, 71, self.repair_successor(predecessor), state="approved",
                explicitly_approved=True, supersede=True, expected_current=predecessor,
                repair_predecessor=repair,
            )
        self.assertEqual(set(self.github.comments), before)

    def test_approved_draft_rejected_before_any_github_write(self):
        draft = self.payload.replace(
            b"# Agent Development Contract", "# Agent Development Contract — successor-draft".encode("utf-8"), 1,
        ).replace(b"State: approved", "Draft only — not approved for execution or publication.\nState: approved".encode("utf-8"), 1)
        with self.assertRaisesRegex(ADCError, "draft"):
            publish_adc(self.github, 1, draft, state="approved", explicitly_approved=True)
        self.assertEqual(self.github.comments, {})

    def test_mismatched_predecessor_is_rejected_before_publication_marker(self):
        self.github = FakeGitHub("puchinya/ai-agent-workflow", 63)
        candidate = adc_bytes("puchinya/ai-agent-workflow", issue=63)
        predecessor = publish_adc(self.github, 63, candidate, state="approved", explicitly_approved=True)
        successor = candidate.replace(b"REQ-01", b"REQ-02").replace(
            b"Repository: puchinya/ai-agent-workflow\n",
            b"Repository: puchinya/ai-agent-workflow\nPredecessor ADC: Issue #63 comment #999, SHA-256 `" + b"f" * 64 + b"`\n",
            1,
        )
        before = set(self.github.comments)
        with self.assertRaisesRegex(ADCError, "does not match the current approved pointer"):
            publish_adc(self.github, 63, successor, state="approved", explicitly_approved=True,
                        supersede=True, expected_current=predecessor)
        self.assertEqual(set(self.github.comments), before)

    def test_publish_checks_optional_predecessor_bytes_against_current_pointer(self):
        self.github = FakeGitHub("puchinya/ai-agent-workflow", 63)
        first = adc_bytes("puchinya/ai-agent-workflow", issue=63)
        predecessor = publish_adc(
            self.github, 63, first, state="approved", explicitly_approved=True,
        )
        successor = adc_bytes("puchinya/ai-agent-workflow", issue=63).replace(
            b"REQ-01", b"REQ-02",
        )
        declaration = (
            f"Predecessor ADC: Issue #63 comment #{predecessor.comment_id}, "
            f"SHA-256 `{predecessor.sha256}` ({predecessor.byte_length} bytes)\n"
        ).encode()
        successor = successor.replace(
            b"Repository: puchinya/ai-agent-workflow\n",
            b"Repository: puchinya/ai-agent-workflow\n" + declaration,
            1,
        )
        published = publish_adc(
            self.github, 63, successor, state="approved", explicitly_approved=True,
            supersede=True, expected_current=predecessor,
        )
        self.assertEqual(published.byte_length, len(successor))
        self.assertEqual(verify_adc(self.github, 63).contract.content, successor)

    def test_historical_approved_draft_generation_remains_readable(self):
        historical = self.payload.replace(
            b"# Agent Development Contract", "# Agent Development Contract — successor-draft".encode("utf-8"), 1,
        ).replace(b"State: approved", "Draft only — not approved for execution or publication.\nState: approved".encode("utf-8"), 1)
        # Simulate the immutable generation as it was written before the stricter
        # approval-ready preflight existed; historical verification must not apply
        # today's publication rules retroactively.
        with patch("p_ases.adc.validate_approval_ready_adc",
                   side_effect=lambda raw, repo, issue, **_kwargs: parse_adc(raw, repo, issue)):
            pointer = publish_adc(
                self.github, 1, historical, state="approved", explicitly_approved=True,
            )
        verified = verify_adc_generation(
            self.github, 1, pointer.comment_id, pointer.sha256, state="approved",
        )
        self.assertEqual(verified.contract.content, historical)

    def set_legacy_pointer(self, pointer):
        self.github.issue_data["body"] = (
            "# Parent issue\n\n"
            "## Agent Development Contract\n"
            f"Comment ID: {pointer.comment_id}\n"
            f"SHA-256: {pointer.sha256}\n"
            f"Bytes: {pointer.byte_length}\n"
            f"State: {pointer.state}\n"
        )

    def remove_pointer_journal(self):
        self.github.comments = {
            comment_id: comment
            for comment_id, comment in self.github.comments.items()
            if not (isinstance(comment.get("body"), str)
                    and comment["body"].startswith("<!-- PASES_ADC_POINTER_V1\n"))
        }

    def append_test_pointer_record(self, payload, predecessor_id):
        adc_comment = self.github.create_issue_comment(1, payload.decode("utf-8"))
        comment_id = adc_comment["id"]
        digest = hashlib.sha256(payload).hexdigest()
        byte_length = len(payload)
        operation_id = hashlib.sha256(
            f"octo/repo\n1\n{predecessor_id}\n{digest}\n{byte_length}\napproved\n".encode()
        ).hexdigest()
        record_body = (
            "<!-- PASES_ADC_POINTER_V1\n"
            f"Operation ID: {operation_id}\n"
            f"Predecessor Comment ID: {predecessor_id}\n"
            f"ADC Comment ID: {comment_id}\n"
            f"SHA-256: {digest}\n"
            f"Bytes: {byte_length}\n"
            "State: approved\n-->\n\n"
            f"ADC pointer: [comment #{comment_id}](https://github.com/octo/repo/issues/1#issuecomment-{comment_id}) · "
            f"SHA-256 `{digest}` · {byte_length} bytes · state `approved`."
        )
        self.github.create_issue_comment(1, record_body)
        return comment_id

    def test_first_journal_record_continues_the_legacy_issue_body_pointer(self):
        legacy = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        self.remove_pointer_journal()
        self.set_legacy_pointer(legacy)
        next_payload = self.payload.replace(b"REQ-01", b"REQ-02")
        next_comment_id = self.append_test_pointer_record(next_payload, str(legacy.comment_id))

        verified = verify_adc(self.github, 1)

        self.assertEqual(verified.pointer.comment_id, next_comment_id)
        self.assertEqual(verified.contract.content, next_payload)

    def test_current_adc_read_requires_direct_legacy_predecessor_without_history_walk(self):
        legacy = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        self.remove_pointer_journal()
        self.set_legacy_pointer(legacy)
        next_payload = self.payload.replace(b"REQ-01", b"REQ-02")
        base_comments = copy.deepcopy(self.github.comments)

        for predecessor in ("none", "9999"):
            with self.subTest(predecessor=predecessor):
                self.github.comments = copy.deepcopy(base_comments)
                self.append_test_pointer_record(next_payload, predecessor)
                with self.assertRaisesRegex(ADCError, "does not continue the legacy pointer"):
                    verify_adc(self.github, 1)

    def test_current_adc_reader_uses_none_only_when_no_legacy_pointer_exists(self):
        next_payload = self.payload.replace(b"REQ-01", b"REQ-02")
        comment_id = self.append_test_pointer_record(next_payload, "none")
        self.assertEqual(verify_adc(self.github, 1).pointer.comment_id, comment_id)

        github = FakeGitHub()
        self.github = github
        self.append_test_pointer_record(next_payload, "9999")
        with self.assertRaisesRegex(ADCError, "does not continue the legacy pointer"):
            verify_adc(self.github, 1)

    def test_supersession_does_not_reuse_a_historical_adc_after_a_to_b_to_a(self):
        first_a = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        payload_b = self.payload.replace(
            b"Accept the explicit supported input paths.",
            b"Accept the explicitly supported review input paths.",
        )
        published_b = publish_adc(
            self.github, 1, payload_b, state="approved", explicitly_approved=True, supersede=True,
        )
        second_a = publish_adc(
            self.github, 1, self.payload, state="approved", explicitly_approved=True, supersede=True,
        )

        self.assertEqual(len({first_a.comment_id, published_b.comment_id, second_a.comment_id}), 3)
        self.assertEqual(len(self.adc_comment_ids()), 3)
        self.assertEqual(len(self.publication_marker_ids()), 3)
        marker_bodies = {self.github.comments[comment_id]["body"] for comment_id in self.publication_marker_ids()}
        self.assertEqual(len(marker_bodies), 3)
        operation_ids = {body.splitlines()[1] for body in marker_bodies}
        self.assertEqual(len(operation_ids), 3)
        self.assertEqual(verify_adc(self.github, 1).pointer.comment_id, second_a.comment_id)

    def test_historical_successor_range_is_valid_only_inside_current_approved_chain(self):
        first = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        payload_b = self.payload.replace(b"REQ-01", b"REQ-02")
        second = publish_adc(
            self.github, 1, payload_b, state="approved", explicitly_approved=True, supersede=True,
        )
        payload_c = self.payload.replace(b"REQ-01", b"REQ-03")
        third = publish_adc(
            self.github, 1, payload_c, state="approved", explicitly_approved=True, supersede=True,
        )

        with self.assertRaisesRegex(ADCError, "current approved ADC pointer"):
            verify_adc_forward_generations(
                self.github, 1, prior_comment_id=first.comment_id, prior_sha256=first.sha256,
                current_comment_id=second.comment_id, current_sha256=second.sha256,
            )
        historical = verify_adc_forward_generations(
            self.github, 1, prior_comment_id=first.comment_id, prior_sha256=first.sha256,
            current_comment_id=second.comment_id, current_sha256=second.sha256,
            allow_historical_target=True,
        )
        self.assertEqual([item.pointer for item in historical], [first, second])

        latest = verify_adc_forward_generations(
            self.github, 1, prior_comment_id=first.comment_id, prior_sha256=first.sha256,
            current_comment_id=third.comment_id, current_sha256=third.sha256,
        )
        self.assertEqual([item.pointer for item in latest], [first, second, third])
        with self.assertRaisesRegex(ADCError, "malformed, stale or backward"):
            verify_adc_forward_generations(
                self.github, 1, prior_comment_id=first.comment_id, prior_sha256=first.sha256,
                current_comment_id=second.comment_id, current_sha256=second.sha256,
                allow_historical_target=1,
            )

    def test_publish_reads_back_comment_before_pointer_and_verifies(self):
        pointer = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        self.assertEqual(pointer.comment_id, 2002)
        self.assertEqual(len(self.adc_comment_ids()), 1)
        self.assertEqual(self.github.issue_data["body"], "# Parent issue\nKeep this text.\n")
        self.assertEqual(self.github.issue_update_calls, 0)
        record_body = self.github.comments[next(iter(self.pointer_record_ids()))]["body"]
        self.assertIn("[comment #2002](https://github.com/octo/repo/issues/1#issuecomment-2002)", record_body)
        verified = verify_adc(self.github, 1)
        self.assertEqual(verified.contract.content, self.payload)
        self.assertEqual(verified.pointer, pointer)

    def test_current_adc_lookup_avoids_full_history_even_for_large_issues(self):
        pointer = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        marker_id = next(iter(self.pointer_record_ids()))
        recent = copy.deepcopy(self.github.comments[marker_id])
        self.github.issue_data["comments"] = 1000000
        self.github.issue_comments_calls = 0
        with patch.object(self.github, "issue_comment_pages_newest", create=True,
                          return_value=iter(([recent],))) as newest:
            self.assertEqual(verify_adc(self.github, 1).pointer, pointer)
            newest.assert_called_once_with(1, 1000000)
        self.assertEqual(self.github.issue_comments_calls, 0)

    def test_current_adc_read_has_bounded_latency_independent_of_history_length(self):
        """Measure CPU work at small/large reported history, and assert API read bounds."""
        pointer = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        pointer_id = next(iter(self.pointer_record_ids()))
        current_marker = copy.deepcopy(self.github.comments[pointer_id])
        samples: list[tuple[int, float]] = []
        for comment_count in (100, 1_000_000):
            self.github.issue_data["comments"] = comment_count
            self.github.issue_comments_calls = 0
            timings: list[float] = []
            with patch.object(self.github, "issue_comment_pages_newest", create=True,
                              return_value=iter(([current_marker],))) as newest:
                started = time.perf_counter_ns()
                self.assertEqual(verify_adc(self.github, 1).pointer, pointer)
                timings.append((time.perf_counter_ns() - started) / 1_000_000)
                newest.assert_called_once_with(1, comment_count)
            self.assertEqual(self.github.issue_comments_calls, 0)
            # The same latest-page fixture is deliberately used for both sizes:
            # history length must not affect parsing work or historical API calls.
            samples.append((comment_count, timings[0]))
        print("ADC current-only synthetic latency (ms): "
              + ", ".join(f"{count} comments={ms:.3f}" for count, ms in samples))

    def test_pointer_example_in_code_fence_does_not_count_as_the_live_pointer(self):
        self.github.issue_data["body"] += (
            "\n```md\n## Agent Development Contract\n"
            "Comment ID: 9999\nSHA-256: " + "f" * 64 + "\nBytes: 1\nState: approved\n```\n"
        )
        pointer = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        self.assertEqual(verify_adc(self.github, 1).pointer, pointer)

    def test_approved_publication_requires_explicit_user_decision(self):
        with self.assertRaisesRegex(ADCError, "explicit user approval"):
            publish_adc(self.github, 1, self.payload, state="approved")
        self.assertEqual(self.github.comments, {})

    def test_pointer_is_not_updated_when_issue_changes_during_publish(self):
        self.github.race_body = "# concurrently edited issue\n"
        with self.assertRaisesRegex(ADCError, "changed during publication"):
            publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        self.assertNotIn("## Agent Development Contract", self.github.issue_data["body"])

    def test_concurrent_issue_edit_after_last_get_is_preserved_by_append_only_pointer_commit(self):
        concurrent_body = "# Parent issue\nA collaborator's edit after the final GET.\n"
        self.github.concurrent_body_on_pointer_record = concurrent_body
        pointer = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)

        self.assertEqual(self.github.issue_data["body"], concurrent_body)
        self.assertEqual(self.github.issue_update_calls, 0)
        self.assertEqual(verify_adc(self.github, 1).pointer, pointer)

    def test_concurrent_pointer_writers_create_a_fail_closed_branch(self):
        first = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        candidate_payload = self.payload.replace(b"REQ-01", b"REQ-02")
        candidate_id = self.github.next_comment_id
        self.github.comments[candidate_id] = {
            "id": candidate_id,
            "body": candidate_payload.decode(),
            "issue_url": "https://api.github.com/repos/octo/repo/issues/1",
            "user": {"id": 101, "login": self.github.owner_login, "type": "User"},
            "author_association": "COLLABORATOR",
        }
        self.github.next_comment_id += 1
        candidate_sha = hashlib.sha256(candidate_payload).hexdigest()
        candidate_operation = hashlib.sha256(
            f"octo/repo\n1\n{first.comment_id}\n{candidate_sha}\n{len(candidate_payload)}\napproved\n".encode()
        ).hexdigest()
        self.github.competing_pointer_body = (
            "<!-- PASES_ADC_POINTER_V1\n"
            f"Operation ID: {candidate_operation}\n"
            f"Predecessor Comment ID: {first.comment_id}\n"
            f"ADC Comment ID: {candidate_id}\n"
            f"SHA-256: {candidate_sha}\n"
            f"Bytes: {len(candidate_payload)}\n"
            "State: approved\n-->\n\n"
            f"ADC pointer: [comment #{candidate_id}](https://github.com/octo/repo/issues/1#issuecomment-{candidate_id}) · "
            f"SHA-256 `{candidate_sha}` · {len(candidate_payload)} bytes · state `approved`."
        )
        payload_c = self.payload.replace(b"REQ-01", b"REQ-03")

        with self.assertRaisesRegex(ADCError, "competing publications from one predecessor"):
            publish_adc(self.github, 1, payload_c, state="approved",
                        explicitly_approved=True, supersede=True)

        with self.assertRaisesRegex(ADCError, "competing publications from one predecessor"):
            verify_adc(self.github, 1)

    def test_retry_reuses_exact_orphan_comment_after_pointer_journal_failure(self):
        self.github.fail_pointer_commit = True
        with self.assertRaisesRegex(ADCError, "pointer journal write failure"):
            publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        self.assertEqual(len(self.adc_comment_ids()), 1)
        self.assertEqual(len(self.github.comments), 2)  # transaction marker plus ADC comment
        self.github.fail_pointer_commit = False
        pointer = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        self.assertEqual(len(self.adc_comment_ids()), 1)
        self.assertEqual(len(self.github.comments), 3)
        self.assertEqual(pointer.comment_id, 2002)
        self.assertEqual(len(self.pointer_record_ids()), 1)

    def test_comment_from_another_issue_cannot_satisfy_the_pointer(self):
        self.github.wrong_comment_issue = True
        with self.assertRaisesRegex(ADCError, "does not belong"):
            publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)

    def test_republishing_the_same_adc_is_idempotent_and_preserves_the_comment(self):
        first = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        repeated = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        second = publish_adc(self.github, 1, self.payload, state="approved",
                             explicitly_approved=True, supersede=True)
        self.assertEqual(first.comment_id, repeated.comment_id)
        self.assertEqual(first.comment_id, second.comment_id)
        self.assertEqual(self.github.comments[first.comment_id]["body"], self.payload.decode())
        self.assertEqual(verify_adc(self.github, 1).pointer.comment_id, second.comment_id)

    def test_verified_nonparticipant_and_bot_markers_are_skipped_before_parsing(self):
        for role in ("none", "read", "triage", "404", "bot"):
            with self.subTest(role=role):
                github = FakeGitHub()
                if role == "bot":
                    author = {"id": 918, "login": "thirdparty[bot]", "type": "Bot"}
                else:
                    author = {"id": 909, "login": "outside", "type": "User"}
                    if role == "404":
                        github.permission_error = GitHubError("not a collaborator", status_code=404)
                    else:
                        github.permission_roles["outside"] = role
                github.extra_listed_comments.append({
                    "id": 1999,
                    "body": "<!-- PASES_ADC_PUBLISH_V1\nmalformed third-party marker -->",
                    "issue_url": "https://api.github.com/repos/octo/repo/issues/1",
                    "user": author,
                    "author_association": "OWNER",
                })
                pointer = publish_adc(github, 1, self.payload, state="approved", explicitly_approved=True)
                self.assertEqual(verify_adc(github, 1).pointer, pointer)

    def test_trusted_malformed_publication_marker_fails_closed(self):
        self.github.extra_listed_comments.append({
            "id": 1999,
            "body": "<!-- PASES_ADC_PUBLISH_V1\nmalformed marker -->",
            "issue_url": "https://api.github.com/repos/octo/repo/issues/1",
            "user": {"id": 102, "login": "collaborator", "type": "User"},
            "author_association": "NONE",
        })
        with self.assertRaisesRegex(ADCError, "malformed ADC publication marker"):
            publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        self.assertEqual(self.github.comments, {})

    def test_marker_with_oversized_numeric_field_fails_as_adc_error(self):
        marker = (
            "<!-- PASES_ADC_PUBLISH_V1\n"
            f"Operation ID: {'a' * 64}\n"
            "Predecessor Comment ID: none\n"
            f"ADC SHA-256: {'b' * 64}\n"
            f"Bytes: {'9' * 5000}\n"
            "State: approved\n-->"
        )
        self.github.extra_listed_comments.append({
            "id": 1999,
            "body": marker,
            "issue_url": "https://api.github.com/repos/octo/repo/issues/1",
            "user": {"id": 101, "login": "octo", "type": "User"},
            "author_association": "NONE",
        })
        with self.assertRaisesRegex(ADCError, "malformed ADC publication marker"):
            publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)

    def test_untrusted_malformed_pointer_marker_is_skipped_before_parsing(self):
        self.github.extra_listed_comments.append({
            "id": 1999,
            "body": "<!-- PASES_ADC_POINTER_V1\nmalformed third-party pointer -->",
            "issue_url": "https://api.github.com/repos/octo/repo/issues/1",
            "user": {"id": 909, "login": "outside", "type": "User"},
            "author_association": "OWNER",
        })
        pointer = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        self.assertEqual(verify_adc(self.github, 1).pointer, pointer)

    def test_trusted_malformed_pointer_marker_fails_closed(self):
        self.github.extra_listed_comments.append({
            "id": 1999,
            "body": "<!-- PASES_ADC_POINTER_V1\nmalformed trusted pointer -->",
            "issue_url": "https://api.github.com/repos/octo/repo/issues/1",
            "user": {"id": 101, "login": "octo", "type": "User"},
            "author_association": "NONE",
        })
        with self.assertRaisesRegex(ADCError, "current ADC pointer marker is malformed"):
            publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        self.assertEqual(self.github.comments, {})

    def test_author_association_does_not_replace_stable_owner_identity(self):
        for association in ("OWNER", "NONE", "MEMBER"):
            with self.subTest(association=association):
                github = FakeGitHub()
                github.comment_identity = {
                    "user": copy.deepcopy(github.authenticated_identity),
                    "author_association": association,
                }
                pointer = publish_adc(github, 1, self.payload, state="approved", explicitly_approved=True)
                self.assertEqual(verify_adc(github, 1).pointer, pointer)

    def test_current_approved_adc_comment_requires_owner_identity(self):
        pointer = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        self.github.comments[pointer.comment_id]["user"] = {
            "id": 102, "login": "collaborator", "type": "User",
        }
        with self.assertRaisesRegex(ADCError, "approved named ADC comment requires the repository Owner"):
            verify_adc(self.github, 1)

    def test_collaborator_cannot_publish_approved_pointer(self):
        self.github.authenticated_identity = {
            "id": 102, "login": "collaborator", "type": "User",
        }
        with self.assertRaisesRegex(ADCError, "approved ADC publication requires the repository Owner"):
            publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        self.assertEqual(self.github.comments, {})

    def test_write_collaborator_can_publish_draft_but_not_approved_transaction(self):
        github = FakeGitHub()
        collaborator = {"id": 102, "login": "collaborator", "type": "User"}
        github.authenticated_identity = collaborator
        github.comment_identity = {"user": collaborator, "author_association": "NONE"}
        draft = publish_adc(github, 1, self.payload, state="draft")
        self.assertEqual(verify_adc(github, 1).pointer, draft)

        approved_github = FakeGitHub()
        operation = hashlib.sha256(
            f"octo/repo\n1\nnone\n{hashlib.sha256(self.payload).hexdigest()}\n"
            f"{len(self.payload)}\napproved\n".encode()
        ).hexdigest()
        approved_github.extra_listed_comments.append({
            "id": 1999,
            "body": (
                "<!-- PASES_ADC_PUBLISH_V1\n"
                f"Operation ID: {operation}\n"
                "Predecessor Comment ID: none\n"
                f"ADC SHA-256: {hashlib.sha256(self.payload).hexdigest()}\n"
                f"Bytes: {len(self.payload)}\n"
                "State: approved\n--->"
            ).replace("--->", "-->") ,
            "issue_url": "https://api.github.com/repos/octo/repo/issues/1",
            "user": collaborator,
            "author_association": "OWNER",
        })
        with self.assertRaisesRegex(ADCError, "approved ADC publication marker requires the repository Owner"):
            publish_adc(approved_github, 1, self.payload, state="approved", explicitly_approved=True)
        self.assertEqual(approved_github.comments, {})

    def test_permission_lookup_failure_and_identity_mismatch_block_before_writes(self):
        outsider_marker = {
            "id": 1999,
            "body": "<!-- PASES_ADC_PUBLISH_V1\nforged -->",
            "issue_url": "https://api.github.com/repos/octo/repo/issues/1",
            "user": {"id": 909, "login": "outside", "type": "User"},
        }
        for mode in ("unavailable", "mismatch"):
            with self.subTest(mode=mode):
                github = FakeGitHub()
                github.extra_listed_comments.append(copy.deepcopy(outsider_marker))
                if mode == "unavailable":
                    github.permission_error = GitHubError("permission endpoint failed", status_code=403)
                else:
                    github.permission_user_id_override = 910
                with self.assertRaisesRegex(ADCError, "could not verify ADC carrier commenter permission|mismatched"):
                    publish_adc(github, 1, adc_bytes(), state="approved", explicitly_approved=True)
                self.assertEqual(github.comments, {})

    def test_permission_lookup_failure_and_identity_mismatch_block_before_writes(self):
        outsider_marker = {
            "id": 1999,
            "body": "<!-- PASES_ADC_PUBLISH_V1\nforged -->",
            "issue_url": "https://api.github.com/repos/octo/repo/issues/1",
            "user": {"id": 909, "login": "outside", "type": "User"},
        }
        for mode in ("unavailable", "mismatch"):
            with self.subTest(mode=mode):
                github = FakeGitHub()
                github.extra_listed_comments.append(copy.deepcopy(outsider_marker))
                if mode == "unavailable":
                    github.permission_error = GitHubError("permission endpoint failed", status_code=403)
                else:
                    github.permission_user_id_override = 910
                with self.assertRaisesRegex(ADCError, "could not verify ADC carrier commenter permission|mismatched"):
                    publish_adc(github, 1, adc_bytes(), state="approved", explicitly_approved=True)
                self.assertEqual(github.comments, {})

    def test_trusted_pointer_cannot_rollback_or_repeat_a_generation(self):
        first = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        from p_ases.adc import _publication_operation_id, _pointer_record_body
        rollback_operation = _publication_operation_id(
            self.github.repo, 1, "none", first.sha256, first.byte_length, "approved",
        )
        rollback_body = _pointer_record_body(
            rollback_operation, "none", first, self.github.repo, 1,
        )
        self.github.create_issue_comment(1, rollback_body)
        with self.assertRaisesRegex(ADCError, "directly previous trusted generation"):
            verify_adc(self.github, 1)

    def test_supersession_retry_reuses_unpointed_comment_after_pointer_journal_failure(self):
        first = publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        updated_payload = self.payload.replace(
            b"Accept the explicit supported input paths.",
            b"Accept the explicitly confirmed supported input paths.",
        )
        self.github.fail_pointer_commit = True
        with self.assertRaisesRegex(ADCError, "pointer journal write failure"):
            publish_adc(self.github, 1, updated_payload, state="approved",
                        explicitly_approved=True, supersede=True)
        orphaned_id = self.github.next_comment_id - 1
        self.assertEqual(len(self.adc_comment_ids()), 2)
        self.assertEqual(len(self.publication_marker_ids()), 2)
        self.assertEqual(len(self.github.comments), 5)
        self.assertEqual(verify_adc(self.github, 1).pointer, first)

        self.github.fail_pointer_commit = False
        retried = publish_adc(self.github, 1, updated_payload, state="approved",
                              explicitly_approved=True, supersede=True)
        self.assertEqual(len(self.adc_comment_ids()), 2)
        self.assertEqual(len(self.publication_marker_ids()), 2)
        self.assertEqual(len(self.github.comments), 6)
        self.assertEqual(retried.comment_id, orphaned_id)
        self.assertEqual(verify_adc(self.github, 1).contract.content, updated_payload)

    def test_different_publish_cannot_claim_an_unresolved_operation_candidate(self):
        publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        payload_b = self.payload.replace(b"REQ-01", b"REQ-02")
        payload_c = self.payload.replace(b"REQ-01", b"REQ-03")
        self.github.fail_pointer_commit = True
        with self.assertRaisesRegex(ADCError, "pointer journal write failure"):
            publish_adc(self.github, 1, payload_b, state="approved",
                        explicitly_approved=True, supersede=True)

        self.github.fail_pointer_commit = False
        with self.assertRaisesRegex(ADCError, "another ADC publication is unresolved"):
            publish_adc(self.github, 1, payload_c, state="approved",
                        explicitly_approved=True, supersede=True)
        self.assertEqual(len(self.publication_marker_ids()), 2)
        self.assertEqual(len(self.adc_comment_ids()), 2)

        retried = publish_adc(self.github, 1, payload_b, state="approved",
                              explicitly_approved=True, supersede=True)
        self.assertEqual(len(self.publication_marker_ids()), 2)
        self.assertEqual(len(self.adc_comment_ids()), 2)
        self.assertEqual(verify_adc(self.github, 1).contract.content, payload_b)
        self.assertGreater(retried.comment_id, max(self.publication_marker_ids()))

    def test_supersession_retry_fails_closed_for_duplicate_unpointed_comments(self):
        publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        updated_payload = self.payload.replace(b"REQ-01", b"REQ-02")
        self.github.fail_pointer_commit = True
        with self.assertRaisesRegex(ADCError, "pointer journal write failure"):
            publish_adc(self.github, 1, updated_payload, state="approved",
                        explicitly_approved=True, supersede=True)
        duplicate = copy.deepcopy(self.github.comments[self.github.next_comment_id - 1])
        duplicate["id"] = self.github.next_comment_id
        self.github.extra_listed_comments.append(duplicate)
        self.github.fail_pointer_commit = False

        with self.assertRaisesRegex(ADCError, "multiple identical unpointed"):
            publish_adc(self.github, 1, updated_payload, state="approved",
                        explicitly_approved=True, supersede=True)
        self.assertEqual(len(self.adc_comment_ids()), 2)

    def test_supersession_retry_rejects_candidate_owned_by_another_issue(self):
        publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        updated_payload = self.payload.replace(b"REQ-01", b"REQ-02")
        self.github.extra_listed_comments.append({
            "id": 2999,
            "body": updated_payload.decode(),
            "issue_url": "https://api.github.com/repos/octo/repo/issues/2",
            "user": {"id": 101, "login": "octo", "type": "User"},
        })
        with self.assertRaisesRegex(ADCError, "does not belong to the selected Issue"):
            publish_adc(self.github, 1, updated_payload, state="approved",
                        explicitly_approved=True, supersede=True)
        self.assertEqual(len(self.adc_comment_ids()), 1)

    def test_supersession_retry_rejects_changed_readback_for_candidate(self):
        publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        updated_payload = self.payload.replace(b"REQ-01", b"REQ-02")
        self.github.fail_pointer_commit = True
        with self.assertRaisesRegex(ADCError, "pointer journal write failure"):
            publish_adc(self.github, 1, updated_payload, state="approved",
                        explicitly_approved=True, supersede=True)
        candidate_id = self.github.next_comment_id - 1
        self.github.altered_readback[candidate_id] = updated_payload.decode() + "tampered"
        self.github.fail_pointer_commit = False
        with self.assertRaisesRegex(ADCError, "readback does not match"):
            publish_adc(self.github, 1, updated_payload, state="approved",
                        explicitly_approved=True, supersede=True)
        self.assertEqual(len(self.adc_comment_ids()), 2)

    def test_restore_writes_the_exact_verified_payload(self):
        publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "contract.md"
            restored = restore_adc(self.github, 1, destination)
            self.assertEqual(destination.read_bytes(), self.payload)
            self.assertEqual(restored.verified.contract.sha256, hashlib.sha256(self.payload).hexdigest())


class RestoreTests(unittest.TestCase):
    """A restore keeps every local change that the contract does not contain."""

    LOCAL = b"my local notes\r\n"

    def setUp(self):
        self.github = FakeGitHub()
        self.payload = adc_bytes()
        publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name).resolve()
        self.path = self.folder / "contract.md"

    def files(self):
        return {path.name: path.read_bytes() for path in self.folder.iterdir() if path.is_file()}

    def backup_name(self, data=None):
        return f"contract.md.{hashlib.sha256(self.LOCAL if data is None else data).hexdigest()[:12]}.bak"

    def command(self, *options):
        from p_ases.cli import main

        output, errors = io.StringIO(), io.StringIO()
        with patch("p_ases.cli.GitHub", return_value=self.github), \
                contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            status = main(["adc", "restore", "1", str(self.path), "--repo", self.github.repo, *options])
        return status, (json.loads(output.getvalue()) if output.getvalue() else None), errors.getvalue()

    def test_a_missing_file_is_created_with_its_folders(self):
        self.path = self.folder / "new" / "folder" / "contract.md"
        status, result, _errors = self.command()
        self.assertEqual((status, result["status"], result["changed"], result["backup"]),
                         (0, "RESTORED", True, None))
        self.assertEqual(self.path.read_bytes(), self.payload)
        self.assertEqual([item.name for item in self.path.parent.iterdir()], ["contract.md"])

    def test_the_same_bytes_need_no_write(self):
        self.path.write_bytes(self.payload)
        for options in ((), ("--replace",)):
            with self.subTest(options=options), \
                    patch("p_ases.adc.tempfile.mkstemp", side_effect=AssertionError("no write is allowed")):
                status, result, _errors = self.command(*options)
                self.assertEqual((status, result["status"], result["changed"], result["backup"]),
                                 (0, "RESTORED", False, None))
        self.assertEqual(self.files(), {"contract.md": self.payload})

    def test_other_bytes_stop_the_command_and_name_the_option(self):
        self.path.write_bytes(self.LOCAL)
        status, result, errors = self.command()
        self.assertEqual((status, result), (2, None))
        self.assertIn("--replace", errors)
        self.assertEqual(self.files(), {"contract.md": self.LOCAL})

    def test_a_replacement_keeps_a_private_backup(self):
        self.path.write_bytes(self.LOCAL)
        status, result, _errors = self.command("--replace")
        backup = self.folder / self.backup_name()
        self.assertEqual((status, result["changed"], result["backup"]), (0, True, str(backup)))
        self.assertEqual(self.files(), {"contract.md": self.payload, backup.name: self.LOCAL})
        if os.name == "posix":
            self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
        # The same local bytes again use the same backup.
        self.path.write_bytes(self.LOCAL)
        status, result, _errors = self.command("--replace")
        self.assertEqual((status, result["changed"], result["backup"]), (0, True, str(backup)))
        self.assertEqual(self.files(), {"contract.md": self.payload, backup.name: self.LOCAL})

    def test_a_backup_with_other_bytes_stops_the_replacement(self):
        self.path.write_bytes(self.LOCAL)
        (self.folder / self.backup_name()).write_bytes(b"something else")
        before = self.files()
        status, result, errors = self.command("--replace")
        self.assertEqual((status, result), (2, None))
        self.assertIn(".bak", errors)
        self.assertEqual(self.files(), before)

    def test_a_link_or_a_folder_stops_the_command(self):
        target = self.folder / "target.md"
        target.write_bytes(self.LOCAL)
        kinds = [("folder", lambda: self.path.mkdir(), lambda: self.path.rmdir())]
        if os.name == "posix":
            kinds += [("link", lambda: self.path.symlink_to(target), lambda: self.path.unlink()),
                      ("broken link", lambda: self.path.symlink_to(self.folder / "none"),
                       lambda: self.path.unlink())]
        for name, make, remove in kinds:
            for options in ((), ("--replace",)):
                with self.subTest(kind=name, options=options):
                    make()
                    status, result, errors = self.command(*options)
                    self.assertEqual((status, result), (2, None))
                    self.assertIn("not a regular file", errors)
                    self.assertEqual(target.read_bytes(), self.LOCAL)
                    remove()

    def test_a_file_that_appears_or_changes_during_the_restore_is_kept(self):
        from p_ases import adc

        write = adc._verified_temporary

        def changed_by_another_program(path, data):
            temporary = write(path, data)
            if path == self.path:
                self.path.write_bytes(b"newer text")
            return temporary

        for local, options in ((None, ()), (self.LOCAL, ("--replace",))):
            with self.subTest(local=local):
                self.path.unlink(missing_ok=True)
                if local is not None:
                    self.path.write_bytes(local)
                with patch("p_ases.adc._verified_temporary", side_effect=changed_by_another_program):
                    status, result, errors = self.command(*options)
                self.assertEqual((status, result), (2, None))
                self.assertIn("during the restore", errors)
                self.assertEqual(self.path.read_bytes(), b"newer text")
                self.assertEqual([name for name in self.files() if name.endswith(".tmp")], [])

    def test_every_failed_write_keeps_the_local_file(self):
        self.path.write_bytes(self.LOCAL)
        steps = (("p_ases.adc.tempfile.mkstemp", {}), ("p_ases.adc.os.fsync", {}),
                 ("p_ases.adc.os.link", {}),
                 ("p_ases.adc.os.replace", {self.backup_name(): self.LOCAL}))
        for target, kept in steps:
            with self.subTest(step=target):
                with patch(target, side_effect=OSError(28, "No space left on device")):
                    status, result, errors = self.command("--replace")
                self.assertEqual((status, result), (2, None))
                self.assertIn("No space left", errors)
                self.assertEqual(self.files(), {"contract.md": self.LOCAL, **kept})

    def test_an_unverified_contract_never_reads_the_destination(self):
        self.path.write_bytes(self.LOCAL)
        with patch("p_ases.adc.verify_adc", side_effect=ADCError("pointer mismatch")), \
                patch("p_ases.adc._local_bytes", side_effect=AssertionError("read before the check")):
            status, result, errors = self.command("--replace")
        self.assertEqual((status, result), (2, None))
        self.assertIn("pointer mismatch", errors)
        self.assertEqual(self.files(), {"contract.md": self.LOCAL})


def _shared_publication_client(*args, **kwargs):
    from test_owner_recovery import shared_client
    return shared_client(_UnsharedFakeGitHub)(*args, **kwargs)


_UnsharedFakeGitHub = FakeGitHub


class SharedReadADCPublicationTests(ADCPublicationTests):
    """Every publication keeps its verdict and writes when each check shares its reads."""

    def setUp(self):
        for target, value in ((f"{__name__}.FakeGitHub", _shared_publication_client),
                              ("p_ases.verification_reads._shareable",
                               lambda github: hasattr(github, "raw_calls"))):
            patcher = patch(target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        super().setUp()

    def steps(self):
        """Split the raw calls at the writes; each part is one read-only check."""
        parts = [[]]
        for method, endpoint in self.github.raw_log:
            if method == "GET":
                parts[-1].append(endpoint)
            else:
                parts.append([])
        return parts

    def test_sharing_bounds_the_reads_of_each_step_and_keeps_every_write(self):
        publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        parts = self.steps()
        self.assertEqual(4, len(parts))
        # A step holds at most two checks: the readback of one write and the check before the next.
        for part in parts:
            self.assertLessEqual(max(map(part.count, part)), 4, part)
        with patch("p_ases.verification_reads._shareable", return_value=False):
            unshared = _shared_publication_client()
            publish_adc(unshared, 1, self.payload, state="approved", explicitly_approved=True)
        writes = [call for call in self.github.raw_log if call[0] != "GET"]
        self.assertEqual(writes, [call for call in unshared.raw_log if call[0] != "GET"])
        self.assertEqual(3, len(writes))

    def test_every_read_of_a_publication_is_in_a_pass_and_every_write_is_outside(self):
        from p_ases.verification_reads import VerificationReads

        github = _shared_publication_client("puchinya/ai-agent-workflow", 71)
        request, seen = github.request, []

        def observed(method, endpoint, payload=None):
            current = vars(github).get("request")
            seen.append((method == "GET", isinstance(getattr(current, "__self__", None), VerificationReads)))
            return request(method, endpoint, payload)

        github.request = observed
        first = publish_adc(github, 71, adc_bytes("puchinya/ai-agent-workflow", issue=71),
                            state="approved", explicitly_approved=True)
        publish_adc(github, 71, self.repair_successor(first), state="approved", explicitly_approved=True,
                    supersede=True, expected_current=first)
        self.assertEqual({(True, True), (False, False)}, set(seen))
        self.assertEqual(6, seen.count((False, False)))

    def test_an_approved_publication_shares_the_reads_before_and_after_it(self):
        from p_ases.verification_reads import VerificationReads

        repository = "puchinya/ai-agent-workflow"
        github = _shared_publication_client(repository, 71)
        content = adc_bytes(repository, issue=71)
        owner = {"id": 3744776, "login": "puchinya", "type": "User"}
        github.authenticated_identity = owner
        github.comment_identity = {"user": owner, "author_association": "OWNER"}
        request, seen = github.request, []

        def observed(method, endpoint, payload=None):
            current = vars(github).get("request")
            seen.append((method == "GET", isinstance(getattr(current, "__self__", None), VerificationReads)))
            value = request(method, endpoint, payload)
            if endpoint.startswith("repository_metadata"):
                value = {"id": 1401910271, "full_name": repository, "owner": owner}
            return copy.deepcopy(value)

        github.request = observed
        with tempfile.TemporaryDirectory() as directory, \
                patch("p_ases.owner_authorization.worktree_clean", return_value=True), \
                patch("p_ases.owner_authorization.head_sha40", return_value="b" * 40):
            subject = Path(directory) / "adc.md"
            subject.write_bytes(content)
            plan = create_authorization_plan(
                github, Path(directory), operation="ADC_APPROVE", subject_sha256=hashlib.sha256(content).hexdigest(),
                issue_number=71, target_issue_number=71, details={"publish_state": "approved"},
            )
            comment = github.create_issue_comment(
                71, _decision_body_v4(plan, None, evidence_channel="operator_reported_cli_v1"))
            seen.clear()
            _publish_owner_approved_ordinary_adc(
                SimpleNamespace(subject_file=subject), repository, github, plan,
                {"owner_decision_comment_id": comment["id"], "evidence_type": "PASES_OWNER_DECISION_V4",
                 "evidence_channel": "operator_reported_cli_v1"}, subject_bytes=content)
        self.assertEqual({(True, True), (False, False)}, set(seen))
        self.assertEqual(3, seen.count((False, False)))

    def test_a_publication_reads_nothing_that_only_other_checks_needed(self):
        from p_ases.verification_reads import ReadNames, saved_read_names

        unrelated, seen = "repos/octo/repo/pulls/9", []
        request = self.github.request

        def observed(method, endpoint, payload=None):
            seen.append(endpoint)
            return request(method, endpoint, payload)

        self.github.request = observed
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".p_ases" / "state").mkdir(parents=True)
            names = ReadNames(root)
            names.record("octo/repo", 1, "other.check", [unrelated])
            names.save()
            self.assertEqual([unrelated], ReadNames(root).hints("octo/repo", 1, "other.check"))
            with saved_read_names(root):
                publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        self.assertTrue(seen)
        self.assertNotIn(unrelated, seen)

    def test_a_change_during_any_publication_step_blocks_before_its_next_write(self):
        probe = _shared_publication_client()
        publish_adc(probe, 1, self.payload, state="approved", explicitly_approved=True)
        total = len(probe.raw_log)
        last_write = max(index for index, call in enumerate(probe.raw_log) if call[0] != "GET")
        for position in range(1, last_write):
            with self.subTest(position=position):
                github = _shared_publication_client()
                request, seen = github.request, []

                def changing(method, endpoint, payload=None, *, github=github, request=request, seen=seen,
                             position=position):
                    if len(seen) == position:
                        github.issue_data["body"] = "changed by another writer"
                    seen.append(method)
                    return request(method, endpoint, payload)

                github.request = changing
                next_write = next(index for index in range(position, total) if probe.raw_log[index][0] != "GET")
                last_issue_read = max((index for index in range(position, next_write)
                                       if probe.raw_log[index][1].startswith("issue (")), default=None)
                if last_issue_read is None:
                    continue
                with self.assertRaises(ADCError):
                    publish_adc(github, 1, self.payload, state="approved", explicitly_approved=True)
                self.assertNotIn("POST", seen[position:])


class ADCPreflightTests(unittest.TestCase):
    def candidate(self, *, sources: tuple[str, ...] = ("tests/test_feature.py",),
                  include_second_row: bool = False, secondary_design: bool = False,
                  include_boundaries: bool = True) -> bytes:
        data = adc_bytes().replace(
            b"Runtime and tests are created; product behavior is unchanged.",
            b"- Specification: docs/specs/product.md\n"
            b"- Design: docs/design/system.md\n"
            b"- Testing: docs/testing/oracle.md, docs/testing/traceability.md",
        ).replace(
            b"Add the scoped core modules.",
            b"Update `runtime/p_ases/feature.py` for the scoped behavior.",
        )
        source_cell = "; ".join(sources).encode()
        design_cell = b"docs/design/system.md#des-wf-001"
        if secondary_design:
            design_cell += b"; docs/design/workflow-design.md#des-wf-002"
        tables = (
            b"## Requirement path map\n\n"
            b"| REQ | Specification | Design | Oracle | Test | Executable test source | Runtime implementation modules |\n"
            b"|---|---|---|---|---|---|---|\n"
            b"| REQ-01 | docs/specs/product.md#req-01 | " + design_cell + b" | "
            b"docs/testing/runtime-tests.md#ora-wf-001 | docs/testing/runtime-tests.md#tst-wf-001 | "
            + source_cell + b" | runtime/p_ases/feature.py |\n\n"
            b"## Path impact classification\n\n"
            b"| Path | Classification | Reason |\n|---|---|---|\n"
            b"| docs/specs/product.md | read-only | Existing specification dependency. |\n"
            b"| docs/design/system.md | read-only | Existing design dependency. |\n"
            + (b"| docs/design/workflow-design.md | read-only | Linked workflow design context. |\n"
               if secondary_design else b"")
            + b"| docs/testing/runtime-tests.md | read-only | Existing Oracle and test dependency. |\n"
            b"| tests/test_feature.py | read-only | Existing executable test source. |\n"
            + (b"| tests/test_feature_extra.py | read-only | Additional executable test source. |\n"
               if "tests/test_feature_extra.py" in sources else b"")
            + b"| runtime/p_ases/feature.py | edit | Implements the approved behavior. |\n\n"
            + (b"## Implementation change boundaries\n\n"
               b"| Family | Record classes | Restrictions |\n"
               b"|---|---|---|\n"
               b"| runtime/p_ases/**; tests/**; docs/** | edit; read-only | Approved mapped paths only; keep GitHub and Git adapters read-only. |\n\n"
               if include_boundaries else b"")
        )
        marker = b"## Exact changes\n"
        return data.replace(marker, tables + marker)

    def repository(self, root: Path, *, include_second_row: bool = False,
                   missing_anchor: bool = False, missing_source: bool = False,
                   secondary_design: bool = False) -> None:
        design_anchor = "des-wf-999" if missing_anchor else "des-wf-001"
        files = {
            "docs/specs/product.md": b'<a id="req-01"></a>\n# Product specification\n',
            "docs/design/system.md": (
                f'<a id="{design_anchor}"></a>\n# Technical design\n\n'
                "Implementation modules for REQ-01: `runtime/p_ases/feature.py`\n"
            ).encode(),
            "docs/testing/runtime-tests.md": (
                b'<a id="ora-wf-001"></a>\n<a id="tst-wf-001"></a>\n# Independent Oracle\n'
            ),
        }
        if secondary_design:
            files["docs/design/workflow-design.md"] = (
                b'<a id="des-wf-002"></a>\n# Workflow design\n\n'
                b"Runtime design: [DES-WF-001](system.md#des-wf-001)\n"
                b"Implementation modules for REQ-01: `runtime/p_ases/feature.py`\n"
            )
        sources = ["tests/test_feature.py"]
        if include_second_row:
            sources.append("tests/test_feature_extra.py")
        rows = []
        for source in sources:
            if not (missing_source and source == "tests/test_feature_extra.py"):
                files[source] = b"def test_feature():\n    assert True\n"
            rows.append(
                "| [REQ-01](../specs/product.md#req-01) | "
                "[DES-WF-001](../design/system.md#des-wf-001) | "
                "[ORA-WF-001](runtime-tests.md#ora-wf-001) | [TST-WF-001](runtime-tests.md#tst-wf-001) | "
                f"[test source](../../{source}) |"
            )
        files["docs/testing/traceability.md"] = (
            "# Traceability\n\n| REQ | DES | Oracle | Test | Evidence |\n|---|---|---|---|---|\n"
            + "\n".join(rows) + "\n"
        ).encode()
        for relative, content in files.items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        for command in (
            ["git", "init", "-b", "issues/1"],
            ["git", "add", "."],
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "commit", "-m", "preflight fixture"],
        ):
            subprocess.run(command, cwd=root, check=True, capture_output=True)

    def test_tools_root_is_supported_but_unknown_roots_stay_fail_closed(self):
        from p_ases.adc_preflight import _extract_inline_paths, _safe_repo_path

        self.assertEqual(_safe_repo_path("tools/build_dist.py"), "tools/build_dist.py")
        self.assertEqual(_extract_inline_paths("Update `tools/build_dist.py`."), ("tools/build_dist.py",))
        with self.assertRaisesRegex(ADCPreflightError, "unsupported repository path"):
            _safe_repo_path("vendor/build_dist.py")

    def test_only_canonical_root_readmes_are_supported_repository_root_files(self):
        from p_ases.adc_preflight import _extract_inline_paths, _safe_repo_path

        self.assertEqual(_safe_repo_path("README.md"), "README.md")
        self.assertEqual(_safe_repo_path("README.ja.md"), "README.ja.md")
        self.assertEqual(
            _extract_inline_paths("Update `README.md` and `README.ja.md`."),
            ("README.md", "README.ja.md"),
        )
        with self.assertRaisesRegex(ADCPreflightError, "unsupported repository path"):
            _safe_repo_path("AGENTS.md")

    def test_implementation_boundary_families_match_only_concrete_subtree_paths(self):
        from p_ases.adc_preflight import _matches_family, _safe_repo_path

        self.assertEqual(_safe_repo_path("tests/**", allow_glob=True), "tests/**")
        self.assertTrue(_matches_family("tests/test_feature.py", "tests/**"))
        self.assertFalse(_matches_family("tests-extra/test_feature.py", "tests/**"))

    def test_generated_only_boundary_allows_read_only_records(self):
        from p_ases.adc_preflight import _parse_implementation_boundaries
        from p_ases.implementation_scope import _validate_entries

        data = self.candidate()
        data = data.replace(
            b"| runtime/p_ases/**; tests/**; docs/** | edit; read-only | Approved mapped paths only; keep GitHub and Git adapters read-only. |",
            b"| runtime/p_ases/**; tests/**; docs/** | edit; read-only | Approved mapped paths only; keep GitHub and Git adapters read-only. |\n"
            b"| dist/** | edit (generated only); read-only | Builder output only. |",
        )
        contract = parse_adc(data, "octo/repo", 1)
        boundaries = _parse_implementation_boundaries(contract, required=True)
        distribution = next(row for row in boundaries if row["family"] == "dist/**")
        self.assertTrue(distribution["generated_only"])
        self.assertEqual(distribution["classes"], ("edit", "read-only"))
        readonly = _validate_entries(contract, [{
            "requirement": "REQ-01", "artifact_role": "distribution",
            "path": "dist/openai/README.md", "classification": "read-only",
            "reason": "Read the existing generated package documentation.",
        }])
        self.assertEqual(readonly[0]["classification"], "read-only")

    def test_declared_protected_exclusion_overrides_an_allowed_family(self):
        from p_ases.adc_preflight import boundary_allows

        data = self.candidate().replace(
            b"Approved mapped paths only; keep GitHub and Git adapters read-only.",
            b"Approved mapped paths only; protected exclusions: docs/contracts/**; keep Git adapters read-only.",
        )
        contract = parse_adc(data, "octo/repo", 1)
        self.assertFalse(boundary_allows(contract, "docs/contracts/issue-63.md", "edit"))

    def test_requirement_prose_does_not_create_protected_path_exclusions(self):
        from p_ases.adc_preflight import boundary_allows

        data = self.candidate().replace(
            b"- REQ-01: Accept the explicit supported input paths.\n",
            b"- REQ-01: Accept the explicit supported input paths.\n"
            b"  Context mentions protected exclusions and tests/test_extra.py as an example.\n",
        )
        contract = parse_adc(data, "octo/repo", 1)
        self.assertTrue(boundary_allows(contract, "tests/test_extra.py", "edit"))

    def test_scope_record_entries_are_bounded_and_keep_initial_and_read_only_paths(self):
        from p_ases.implementation_scope import ScopeRecordError, _validate_entries

        contract = parse_adc(self.candidate(), "octo/repo", 1)
        allowed = _validate_entries(contract, [{
            "requirement": "REQ-01", "artifact_role": "runtime-module",
            "path": "runtime/p_ases/phase_restart.py", "classification": "edit",
            "reason": "Include V3 receipt generation validation.",
        }])
        self.assertEqual(allowed[0]["path"], "runtime/p_ases/phase_restart.py")
        invalid_entries = (
            {"requirement": "REQ-01", "artifact_role": "runtime-module",
             "path": "runtime/p_ases/feature.py", "classification": "edit",
             "reason": "Duplicate an initial path."},
            {"requirement": "REQ-01", "artifact_role": "design",
             "path": "docs/specs/product.md", "classification": "edit",
             "reason": "Promote a read-only dependency."},
            {"requirement": "REQ-01", "artifact_role": "documentation",
             "path": "adapters/openai/README.md", "classification": "edit",
             "reason": "Outside the declared families."},
            {"requirement": "REQ-01", "artifact_role": "documentation",
             "path": "runtime/p_ases/scope_extra.py", "classification": "edit",
             "reason": "A generic role cannot classify a runtime module."},
        )
        for entry in invalid_entries:
            with self.subTest(path=entry["path"]), self.assertRaises(ScopeRecordError):
                _validate_entries(contract, [entry])

    def test_initial_scope_does_not_accept_arbitrary_wildcard_paths(self):
        from p_ases.adc_preflight import _parse_tables, _validate_initial_boundary_scope

        data = self.candidate().replace(
            b"Update `runtime/p_ases/feature.py` for the scoped behavior.",
            b"Update `runtime/p_ases/**` for the scoped behavior.",
        )
        contract = parse_adc(data, "octo/repo", 1)
        _maps, classifications = _parse_tables(contract)
        with self.assertRaisesRegex(ADCPreflightError, "pattern is not permitted"):
            _validate_initial_boundary_scope(contract, classifications)

    def test_candidate_report_binds_exact_sha_and_head_and_performs_no_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.repository(root)
            before = subprocess.run(["git", "status", "--porcelain"], cwd=root, check=True,
                                    capture_output=True, text=True).stdout
            data = self.candidate()
            report = candidate_preflight(root, data, "octo/repo", 1)
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["candidate_sha256"], hashlib.sha256(data).hexdigest())
            self.assertEqual(report["source_head_sha40"], subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=root, check=True,
                capture_output=True, text=True,
            ).stdout.strip())
            self.assertEqual(report["writes_performed"], 0)
            self.assertEqual(report["requirements"][0]["requirement"], "REQ-01")
            after = subprocess.run(["git", "status", "--porcelain"], cwd=root, check=True,
                                   capture_output=True, text=True).stdout
            self.assertEqual(after, before)

    TESTING = b"- Testing: docs/testing/oracle.md, docs/testing/traceability.md"

    def impact(self, testing: bytes) -> bytes:
        data = self.candidate()
        self.assertEqual(data.count(self.TESTING), 1)
        return data.replace(self.TESTING, testing)

    def impact_cases(self) -> dict[str, tuple[bytes, str]]:
        whole = self.candidate()
        impact = whole[whole.index(b"- Specification: docs/specs/product.md"):
                       whole.index(self.TESTING) + len(self.TESTING)]
        canonical = b"Canonical: docs/specs/product.md, docs/design/system.md, docs/testing/"
        return {
            "named": (self.candidate(), "PASS"),
            "named but not edited": (self.impact(
                b"- Testing: docs/testing/oracle.md gets the tests. docs/testing/traceability.md is not edited."), "PASS"),
            "canonical list": (whole.replace(impact, canonical + b"{oracle,traceability}.md"), "PASS"),
            "missing": (self.impact(b"- Testing: docs/testing/oracle.md"), "BLOCKED"),
            "canonical list without the matrix": (whole.replace(impact, canonical + b"oracle.md"), "BLOCKED"),
            "only named outside the Testing entry": (self.impact(
                b"- Testing: docs/testing/oracle.md\n- Status: see docs/testing/traceability.md"), "BLOCKED"),
            "unreadable": (self.impact(b"- Testing: to be decided"), "BLOCKED"),
            "skipped": (self.impact(b"- Testing: not applicable: no test document exists"), "PASS"),
        }

    def test_a_contract_without_the_ready_matrix_is_blocked_before_approval(self):
        from p_ases.phase_evidence import PhaseEvidenceError, _artifact_impacts, has_ready_matrix
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.repository(root)
            for name, (data, status) in self.impact_cases().items():
                with self.subTest(name=name):
                    report = candidate_preflight(root, data, "octo/repo", 1)
                    self.assertEqual(report["status"], status, report["blockers"])
                    # The ready gate and the preflight decide the same for every contract with test documents.
                    try:
                        paths, reasons = _artifact_impacts(SimpleNamespace(contract=parse_adc(data, "octo/repo", 1)))
                    except PhaseEvidenceError:
                        self.assertEqual("unreadable", name)
                        self.assertIn("Artifact impact", report["blockers"][0])
                        self.assertIn("Testing (test-oracle) entry", report["blockers"][0])
                        continue
                    if name == "skipped":
                        self.assertIn("test-oracle", reasons)
                        self.assertEqual(1, len(report["notices"]))
                        self.assertIn("cannot enter ready", report["notices"][0])
                        continue
                    self.assertEqual([], report["notices"])
                    self.assertEqual(status == "PASS", has_ready_matrix(paths["test-oracle"]))
                    if status == "BLOCKED":
                        self.assertEqual(1, len(report["blockers"]))
                        self.assertIn("docs/testing/traceability.md", report["blockers"][0])
                        self.assertIn("Testing entry", report["blockers"][0])

    def test_the_ready_gate_and_its_history_check_need_the_matrix_like_the_preflight(self):
        from p_ases import phase_evidence as gate
        from p_ases.phases import IssueKind, Phase
        cases = self.impact_cases()
        commit = "a" * 40
        for name, matrix, live, historical in (
                ("missing", False, "ready requires the committed canonical", "lacks the canonical ADC-bound"),
                ("named", True, "must be a regular file", "artifact is unavailable")):
            contract = parse_adc(cases[name][0], "octo/repo", 1)
            verified = SimpleNamespace(contract=contract, pointer=SimpleNamespace(comment_id=5))
            github = Mock(repo="octo/repo")
            github.regular_content_at_ref.side_effect = GitHubError("not reached without the matrix")
            issue = {"comments": 0, "labels": [{"name": "phase:design"}]}
            decision = SimpleNamespace(payload={
                "schema": gate.SENTINEL, "repository": "octo/repo", "issue_number": 1, "issue_kind": "single",
                "adc_comment_id": 5, "adc_sha256": contract.sha256, "branch_ref": "issues/1",
                "from_phase": "design", "to_phase": "ready", "commit_sha40": commit, "skip_reasons": {}})
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary, \
                    patch.object(gate, "_reuse_verified_context", return_value=(
                        issue, verified, IssueKind.SINGLE, "issues/1", commit, True)), \
                    patch.object(gate, "_active_phase_generation_subject", return_value=None), \
                    patch.object(gate, "_has_implementation_boundaries", return_value=False), \
                    patch.object(gate, "_decision_phase_generation", return_value=None), \
                    patch.object(gate, "is_ancestor", return_value=True):
                with self.assertRaisesRegex(gate.PhaseEvidenceError, live):
                    gate._collect_payload_once(
                        github, Path(temporary), 1, Phase.DESIGN, Phase.READY, {}, check_source_phase=True,
                        verified_context=Mock(), predecessor_receipts=None)
                with self.assertRaisesRegex(gate.PhaseEvidenceError, historical):
                    gate.verify_historical_phase_decision(
                        github, Path(temporary), 1, decision, verified_adc=verified, issue_kind=IssueKind.SINGLE,
                        branch_ref="issues/1", current_sha40=commit, phase_generation=None)
                self.assertEqual(matrix, github.regular_content_at_ref.called)

    def test_no_approval_plan_is_created_without_the_ready_matrix(self):
        from p_ases.cli import _build_owner_authorization_plan
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "repo"
            self.repository(root)
            source = Path(temporary) / "candidate.md"
            cases = self.impact_cases()
            for operation in ("ADC_APPROVE", "ADC_SUPERSEDE"):
                args = SimpleNamespace(operation=operation, subject_file=source, ruleset_plan=None, target_issue=1)
                with self.subTest(operation=operation):
                    source.write_bytes(cases["missing"][0])
                    github = Mock()
                    with self.assertRaisesRegex(OwnerAuthorizationError, "does not name docs/testing/traceability.md"):
                        _build_owner_authorization_plan(args, "octo/repo", root, github)
                    self.assertEqual([], github.mock_calls)
                    # A skipped Testing entry passes this check, prints the notice, and reaches the next one.
                    source.write_bytes(cases["skipped"][0])
                    errors = io.StringIO()
                    with patch("p_ases.cli.verify_adc", side_effect=RuntimeError("next check")), \
                            contextlib.redirect_stderr(errors), self.assertRaisesRegex(RuntimeError, "next check"):
                        _build_owner_authorization_plan(args, "octo/repo", root, github)
                    self.assertIn("cannot enter ready", errors.getvalue())

    def test_candidate_preflight_rejects_a_symlinked_parent_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            root = base / "repo"
            self.repository(root)
            outside = base / "outside-testing"
            (root / "docs/testing").replace(outside)
            (root / "docs/testing").symlink_to(outside, target_is_directory=True)

            report = candidate_preflight(root, self.candidate(), "octo/repo", 1)

            self.assertEqual(report["status"], "BLOCKED")
            self.assertTrue(any("unsafe" in blocker for blocker in report["blockers"]))

    def test_all_matching_traceability_rows_contribute_executable_sources(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.repository(root, include_second_row=True)
            report = candidate_preflight(
                root, self.candidate(sources=("tests/test_feature.py", "tests/test_feature_extra.py"),
                                     include_second_row=True),
                "octo/repo", 1,
            )
            self.assertEqual(report["status"], "PASS")
            self.assertEqual(report["requirements"][0]["traceability_rows"], 2)

    def test_secondary_design_requires_explicit_link_to_traceability_owner(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.repository(root, secondary_design=True)
            report = candidate_preflight(
                root, self.candidate(secondary_design=True), "octo/repo", 1,
            )
            self.assertEqual(report["status"], "PASS", report["blockers"])
            self.assertTrue(any(
                value.startswith("docs/design/workflow-design.md#")
                for value in report["requirements"][0]["paths"]["design"]
            ))

    def test_scope_records_extend_effective_traceability_and_phase_artifacts(self):
        from p_ases.adc_preflight import _validate_traceability, effective_requirement_scope
        from p_ases.phase_evidence import _effective_artifact_impacts

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.repository(root, include_second_row=True)
            matrix = root / "docs/testing/traceability.md"
            lines = matrix.read_text(encoding="utf-8").splitlines()
            matching_rows = [index for index, line in enumerate(lines) if line.startswith("| [REQ-01]")]
            self.assertEqual(len(matching_rows), 2)
            lines[matching_rows[1]] = (
                "| [REQ-01](../specs/extra.md#req-02) | "
                "[DES-WF-002](../design/addendum.md#des-wf-002) | "
                "[ORA-WF-002](additional-tests.md#ora-wf-002) | "
                "[TST-WF-002](additional-tests.md#tst-wf-002) | "
                "[test source](../../tests/test_feature_extra.py) |"
            )
            matrix.write_text("\n".join(lines) + "\n", encoding="utf-8")
            system_design = root / "docs/design/system.md"
            system_design.write_text(
                system_design.read_text(encoding="utf-8").replace(
                    "`runtime/p_ases/feature.py`",
                    "`runtime/p_ases/feature.py`; `runtime/p_ases/phase_restart.py`",
                ),
                encoding="utf-8",
            )
            additions = {
                "runtime/p_ases/feature.py": b"IMPLEMENTED = True\n",
                "runtime/p_ases/phase_restart.py": b"LEGACY_SCOPED_MODULE = True\n",
                "docs/specs/extra.md": b'<a id="req-02"></a>\n# Additional specification\n',
                "docs/design/addendum.md": (
                    b'<a id="des-wf-002"></a>\n# Additional design\n\n'
                    b"Implementation modules for REQ-01: `runtime/p_ases/feature.py`; "
                    b"`runtime/p_ases/phase_restart.py`\n"
                ),
                "docs/testing/additional-tests.md": (
                    b'<a id="ora-wf-002"></a>\n<a id="tst-wf-002"></a>\n# Additional Oracle\n'
                ),
            }
            for relative, content in additions.items():
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
            subprocess.run(
                ["git", "add", "docs/testing/traceability.md", "docs/design/system.md", *additions],
                cwd=root, check=True, capture_output=True,
            )
            subprocess.run(
                ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "commit", "-m", "extend requirement evidence"],
                cwd=root, check=True, capture_output=True,
            )
            head = subprocess.run(
                ["git", "rev-parse", "HEAD"], cwd=root, check=True,
                capture_output=True, text=True,
            ).stdout.strip()
            contract_bytes = self.candidate()
            contract = parse_adc(contract_bytes, "octo/repo", 1)
            entries = [
                {"requirement": "REQ-01", "artifact_role": "specification",
                 "path": "docs/specs/extra.md", "classification": "read-only",
                 "reason": "Read the linked secondary requirement specification."},
                {"requirement": "REQ-01", "artifact_role": "design",
                 "path": "docs/design/addendum.md", "classification": "read-only",
                 "reason": "Read the linked secondary implementation design."},
                {"requirement": "REQ-01", "artifact_role": "test-oracle",
                 "path": "docs/testing/additional-tests.md", "classification": "read-only",
                 "reason": "Read the additional linked independent oracle."},
                {"requirement": "REQ-01", "artifact_role": "test-source",
                 "path": "tests/test_feature_extra.py", "classification": "read-only",
                 "reason": "Read the newly linked executable test source."},
            ]
            legacy_entry = {
                "requirement": "REQ-01", "artifact_role": "runtime-module",
                "path": "runtime/p_ases/phase_restart.py", "classification": "edit",
                "reason": "Keep the historical runtime module in the current effective map.",
            }
            all_entries = [legacy_entry, *entries]

            def read_at_ref(path: str, reference: str) -> bytes:
                self.assertEqual(reference, head)
                return (root / path).read_bytes()

            github = SimpleNamespace(regular_content_at_ref=read_at_ref)
            maps, classifications = effective_requirement_scope(
                root, contract, all_entries,
                content_reader=lambda path: read_at_ref(path, head),
            )
            self.assertIn("docs/specs/extra.md#req-02", maps["REQ-01"]["specification"])
            self.assertIn("docs/design/addendum.md#des-wf-002", maps["REQ-01"]["design"])
            self.assertIn("docs/testing/additional-tests.md#ora-wf-002", maps["REQ-01"]["oracle"])
            self.assertIn("docs/testing/additional-tests.md#tst-wf-002", maps["REQ-01"]["test"])
            self.assertIn("tests/test_feature_extra.py", maps["REQ-01"]["sources"])
            self.assertEqual(classifications["docs/specs/extra.md"]["classification"], "read-only")
            _planned, blockers = _validate_traceability(
                root, "REQ-01", maps["REQ-01"], classifications,
                content_reader=lambda path: read_at_ref(path, head),
            )
            self.assertEqual(blockers, [])
            self.assertIn("runtime/p_ases/phase_restart.py", maps["REQ-01"]["modules"])

            verified = VerifiedADC(
                contract, ADCPointer(100, contract.sha256, len(contract_bytes), "approved"),
            )
            history = SimpleNamespace(records=({
                "applied_comment_id": 2002,
                "evidence_head_sha40": head,
                "entries": tuple(all_entries),
            },))
            declared, _reasons = _effective_artifact_impacts(
                root, github, verified, history, head,
            )
            self.assertIn("docs/specs/extra.md", declared["specification"])
            self.assertIn("docs/design/addendum.md", declared["design"])
            self.assertIn("docs/testing/additional-tests.md", declared["test-oracle"])

            # The same verified record must extend the real current-worktree
            # audit map, including read-only dependencies and executable sources.
            audit_history = SimpleNamespace(
                chain_sha256="e" * 64,
                edit_paths=(legacy_entry["path"],),
                readonly_paths=tuple(sorted(entry["path"] for entry in entries)),
                entries=tuple(all_entries),
                pending_plan=None,
            )
            binding = SimpleNamespace(
                repository="octo/repo", issue_number=1, adc_comment_id=100,
                adc_sha256=contract.sha256, observed_start_head_sha40=head,
            )
            with patch("p_ases.implementation_scope.verify_scope_record_history",
                       return_value=audit_history):
                audit = approved_path_scope(root, verified, binding, github)
            self.assertEqual(audit["status"], "PASS", audit["blockers"])
            self.assertIn(legacy_entry["path"], audit["edit_paths"])
            self.assertEqual(audit["read_only_paths"], sorted(
                ["docs/specs/product.md", "docs/specs/extra.md",
                 "docs/design/system.md", "docs/design/addendum.md",
                 "docs/testing/runtime-tests.md", "docs/testing/additional-tests.md",
                 "tests/test_feature.py", "tests/test_feature_extra.py"],
            ))

            with self.assertRaisesRegex(ADCPreflightError, "not linked"):
                effective_requirement_scope(root, contract, [{
                    "requirement": "REQ-01", "artifact_role": "specification",
                    "path": "docs/specs/unregistered.md", "classification": "read-only",
                    "reason": "This path has no matching traceability reference.",
                }])
            with self.assertRaisesRegex(ADCPreflightError, "unknown REQ, role, or classification"):
                effective_requirement_scope(root, contract, [{
                    "requirement": "REQ-01", "artifact_role": "fake-role",
                    "path": "docs/specs/extra.md", "classification": "read-only",
                    "reason": "The role is not part of the scope-record schema.",
                }])
            with self.assertRaisesRegex(ADCPreflightError, "artifact role documentation does not match path type"):
                effective_requirement_scope(root, contract, [{
                    "requirement": "REQ-01", "artifact_role": "documentation",
                    "path": "runtime/p_ases/unmapped.py", "classification": "edit",
                    "reason": "A generic role cannot bypass runtime traceability.",
                }])
            matrix.write_text(
                matrix.read_text(encoding="utf-8").replace(
                    "[REQ-01](../specs/extra.md#req-02)",
                    "[REQ-01](../specs/extra.md#req-02); [REQ-01](../specs/extra.md#req-03)",
                ),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ADCPreflightError, "ambiguous specification anchors"):
                effective_requirement_scope(root, contract, entries)

    def test_design_runtime_module_mapping_must_be_parseable_and_exact(self):
        from p_ases.adc_preflight import _parse_tables, _validate_traceability

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.repository(root)
            design = root / "docs/design/system.md"
            text = design.read_text(encoding="utf-8")
            text = text.replace(
                "Implementation modules for REQ-01: `runtime/p_ases/feature.py`",
                "Implementation modules for REQ-01: runtime/p_ases/feature.py",
            )
            design.write_text(text, encoding="utf-8")
            contract = parse_adc(self.candidate(), "octo/repo", 1)
            maps, classifications = _parse_tables(contract)

            _planned, blockers = _validate_traceability(
                root, "REQ-01", maps["REQ-01"], classifications,
            )

            self.assertTrue(any("malformed" in row or "differ from ADC map" in row for row in blockers))

    def test_missing_anchor_or_source_blocks_candidate_preflight(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.repository(root, include_second_row=True, missing_anchor=True, missing_source=True)
            report = candidate_preflight(
                root, self.candidate(sources=("tests/test_feature.py", "tests/test_feature_extra.py"),
                                     include_second_row=True),
                "octo/repo", 1,
            )
            self.assertEqual(report["status"], "BLOCKED")
            text = " ".join(report["blockers"])
            self.assertIn("anchor missing", text)
            self.assertIn("test_feature_extra.py", text)

    def test_exact_changes_cannot_reference_read_only_path(self):
        data = self.candidate().replace(
            b"Update `runtime/p_ases/feature.py` for the scoped behavior.",
            b"Update `runtime/p_ases/feature.py` and `docs/specs/product.md`.",
        )
        contract = parse_adc(data, "octo/repo", 1)
        with self.assertRaisesRegex(ADCPreflightError, "read-only path"):
            _build_scoped_paths(contract, allow_legacy=False)

    def test_approved_scope_allows_declared_edit_and_blocks_read_only_change(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.repository(root)
            data = self.candidate(include_boundaries=False)
            contract = parse_adc(data, "octo/repo", 1)
            verified = VerifiedADC(
                contract, ADCPointer(100, contract.sha256, len(data), "approved"),
            )
            initial = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True,
                                     capture_output=True, text=True).stdout.strip()
            module = root / "runtime/p_ases/feature.py"
            module.parent.mkdir(parents=True)
            module.write_text("IMPLEMENTED = True\n", encoding="utf-8")
            subprocess.run(["git", "add", "runtime/p_ases/feature.py"], cwd=root, check=True,
                           capture_output=True)
            subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                            "commit", "-m", "approved edit"], cwd=root, check=True,
                           capture_output=True)
            binding = SimpleNamespace(
                repository="octo/repo", issue_number=1, adc_comment_id=100,
                adc_sha256=contract.sha256, observed_start_head_sha40=initial,
            )
            allowed = approved_path_scope(root, verified, binding)
            self.assertEqual(allowed["status"], "PASS")
            self.assertEqual(allowed["changed_paths"], ["runtime/p_ases/feature.py"])

            specification = root / "docs/specs/product.md"
            specification.write_text(
                '<a id="req-01"></a>\n# Changed but read-only specification\n', encoding="utf-8",
            )
            subprocess.run(["git", "add", "docs/specs/product.md"], cwd=root, check=True,
                           capture_output=True)
            subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                            "commit", "-m", "read-only dependency change"], cwd=root, check=True,
                           capture_output=True)
            blocked = approved_path_scope(root, verified, binding)
            self.assertEqual(blocked["status"], "BLOCKED")
            self.assertEqual(blocked["outside_paths"], ["docs/specs/product.md"])


class ScopeRecordCurrentHeadTests(unittest.TestCase):
    def _new_context(self, root: Path, *, extra_source: str | None = None):
        from p_ases.adc import ADCPointer, VerifiedADC, parse_adc
        from p_ases.execution import ExecutionBinding, binding_digest, write_binding
        from p_ases.work import execution_binding_path

        fixture = ADCPreflightTests()
        fixture.repository(root)
        if extra_source is not None:
            traceability = root / "docs/testing/traceability.md"
            traceability.write_text(
                traceability.read_text(encoding="utf-8").replace(
                    "[test source](../../tests/test_feature.py)",
                    "[test source](../../tests/test_feature.py); "
                    f"[planned test source](../../{extra_source})",
                ),
                encoding="utf-8",
            )
        module = root / "runtime/p_ases/feature.py"
        module.parent.mkdir(parents=True, exist_ok=True)
        module.write_text("IMPLEMENTED = True\n", encoding="utf-8")
        paths = ["runtime/p_ases/feature.py"]
        if extra_source is not None:
            paths.append("docs/testing/traceability.md")
        subprocess.run(["git", "add", *paths], cwd=root, check=True,
                       capture_output=True)
        subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "commit", "-m", "add mapped runtime module"],
            cwd=root, check=True, capture_output=True,
        )
        data = fixture.candidate()
        contract = parse_adc(data, "octo/repo", 1)
        initial = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, check=True,
            capture_output=True, text=True,
        ).stdout.strip()
        binding = ExecutionBinding(
            repository="octo/repo", issue_number=1, adc_comment_id=100,
            adc_sha256=contract.sha256, base_ref="main", base_sha=initial,
            branch_ref="feature/scoped", work_directory=str(root), initial_head_sha=initial,
        )
        write_binding(execution_binding_path(root, 1), binding)
        verified = VerifiedADC(
            contract, ADCPointer(100, contract.sha256, len(data), "approved"),
        )
        github = FakeGitHub()
        github.repository_metadata = lambda: {
            "id": 55,
            "full_name": "octo/repo",
            "owner": {"id": 101, "login": "octo", "type": "User"},
        }
        # A commit never changes, so each file of it is read once.
        github.regular_content_at_ref = lru_cache(maxsize=None)(lambda path, ref: subprocess.run(
            ["git", "show", f"{ref}:{path}"], cwd=root, check=True,
            capture_output=True,
        ).stdout)
        return github, verified, binding, binding_digest(binding), initial

    @staticmethod
    def _commit_file(root: Path, path: str, content: str, message: str) -> str:
        destination = root / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content, encoding="utf-8", newline="\n")
        subprocess.run(["git", "add", path], cwd=root, check=True, capture_output=True)
        subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "commit", "-m", message],
            cwd=root, check=True, capture_output=True,
        )
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, check=True,
            capture_output=True, text=True,
        ).stdout.strip()

    @staticmethod
    def _append_record(github, verified, binding, binding_sha256, basis, evidence,
                       path, plan_id, applied_id, predecessor_id, predecessor_digest,
                       created_at="2026-10-18T08:00:00Z", artifact_role="runtime-module",
                       plan_nonce=None):
        from p_ases.implementation_scope import (
            APPLIED_SCHEMA, APPLIED_SCHEMA_V2, PLAN_SCHEMA, PLAN_SCHEMA_V2,
            _canonical, _record_body,
        )

        plan_schema = PLAN_SCHEMA_V2 if plan_nonce is not None else PLAN_SCHEMA
        applied_schema = APPLIED_SCHEMA_V2 if plan_nonce is not None else APPLIED_SCHEMA
        entries = [{
            "requirement": "REQ-01", "artifact_role": artifact_role,
            "path": path, "classification": "edit", "reason": "Add the mapped runtime helper.",
        }]
        plan = {
            "schema": plan_schema,
            "repository": "octo/repo", "repository_id": 55,
            "issue_number": 1, "issue_id": 1001,
            "adc_comment_id": verified.pointer.comment_id,
            "adc_sha256": verified.contract.sha256,
            "binding_generation": 1, "binding_sha256": binding_sha256,
            "branch_ref": binding.branch_ref,
            "basis_head_sha40": basis,
            "predecessor_comment_id": predecessor_id,
            "predecessor_chain_sha256": predecessor_digest,
            "entries": entries,
        }
        if plan_nonce is not None:
            plan["plan_nonce"] = plan_nonce
        applied_without_digest = {
            "schema": applied_schema,
            "repository": "octo/repo", "repository_id": 55,
            "issue_number": 1, "issue_id": 1001,
            "adc_comment_id": verified.pointer.comment_id,
            "adc_sha256": verified.contract.sha256,
            "binding_generation": 1, "binding_sha256": binding_sha256,
            "branch_ref": binding.branch_ref,
            "plan_comment_id": plan_id,
            "plan_sha256": hashlib.sha256(_canonical(plan).encode("utf-8")).hexdigest(),
            "evidence_head_sha40": evidence,
            "changed_paths": [path], "read_only_paths": [],
            "predecessor_comment_id": predecessor_id,
            "predecessor_chain_sha256": predecessor_digest,
            "generated_provenance": None,
        }
        chain_sha256 = hashlib.sha256(
            (predecessor_digest + "\n" + _canonical(applied_without_digest)).encode("utf-8"),
        ).hexdigest()
        applied = {**applied_without_digest, "chain_sha256": chain_sha256}
        author = {"id": 101, "login": "octo", "type": "User"}
        for comment_id, schema, payload in (
                (plan_id, plan_schema, plan), (applied_id, applied_schema, applied)):
            github.comments[comment_id] = {
                "id": comment_id,
                "body": _record_body(schema, payload),
                "created_at": created_at,
                "updated_at": created_at,
                "url": f"https://api.github.com/repos/octo/repo/issues/comments/{comment_id}",
                "issue_url": "https://api.github.com/repos/octo/repo/issues/1",
                "html_url": f"https://github.com/octo/repo/issues/1#issuecomment-{comment_id}",
                "user": copy.deepcopy(author),
                "author_association": "OWNER",
            }
        return applied_id, chain_sha256

    def test_prepare_finalize_verify_scope_record_v2_and_exact_retries(self):
        from contextlib import nullcontext
        from p_ases import implementation_scope
        from p_ases.implementation_scope import (
            EMPTY_CHAIN_SHA256, INPUT_SCHEMA, ScopeRecordHistory, finalize_scope_record,
            prepare_scope_record, verify_scope_records,
        )

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github, verified, binding, binding_sha256, initial = self._new_context(root)
            subject = {
                "repository": "octo/repo", "repository_id": 55, "issue_number": 1,
                "issue_id": 1001, "adc_comment_id": verified.pointer.comment_id,
                "adc_sha256": verified.contract.sha256, "binding_generation": 1,
                "binding_sha256": binding_sha256, "branch_ref": binding.branch_ref,
            }
            entry = {
                "requirement": "REQ-01", "artifact_role": "status",
                "path": "docs/status/scope-lifecycle.md", "classification": "edit",
                "reason": "Record the scoped lifecycle evidence.",
            }
            plan_path = root / "plan.json"
            plan_path.write_text(implementation_scope._canonical({
                "schema": INPUT_SCHEMA, "basis_head_sha40": initial, "entries": [entry],
            }), encoding="utf-8")

            def current_subject(_github, _root, _issue_number, verified_adc=None):
                commit = subprocess.run(
                    ["git", "rev-parse", "HEAD"], cwd=root, check=True,
                    capture_output=True, text=True,
                ).stdout.strip()
                context = SimpleNamespace(
                    verified_adc=verified if verified_adc is None else verified_adc,
                    commit_sha40=commit, branch_ref=binding.branch_ref,
                    issue={"labels": [{"name": "phase:execution"}], "body": ""},
                )
                return subject, binding, context

            with patch.object(implementation_scope, "adc_forward_generation_session",
                              return_value=nullcontext()), \
                    patch.object(implementation_scope, "_current_subject", side_effect=current_subject):
                observed = []

                def observer(*values):
                    observed.append(values)

                first = prepare_scope_record(github, root, 1, plan_path, observer=observer)
                retry = prepare_scope_record(github, root, 1, plan_path, observer=observer)
                # Both results report the planned path, so its commit is possible.
                for seen_adc, seen_binding, seen_history in observed:
                    self.assertEqual((verified, binding), (seen_adc, seen_binding))
                    self.assertEqual([entry], seen_history.pending_plan[1]["entries"])
                self.assertEqual(2, len(observed))
                self.assertEqual(first["writes_performed"], 1)
                self.assertEqual(retry["writes_performed"], 0)
                self.assertEqual(first["comment_id"], retry["comment_id"])
                self.assertEqual(first["plan_nonce"], retry["plan_nonce"])
                self.assertEqual(len(first["plan_nonce"]), 64)

                destination = root / entry["path"]
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_text("# Scope lifecycle\n", encoding="utf-8")
                subprocess.run(["git", "add", entry["path"]], cwd=root, check=True,
                               capture_output=True)
                subprocess.run(
                    ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                     "commit", "-m", "Record scope lifecycle\n\n"
                     f"PASES-Scope-Plan: {first['comment_id']}\n"
                     f"PASES-Scope-Nonce: {json.loads(github.comments[first['comment_id']]['body'].splitlines()[1])['plan_nonce']}"],
                    cwd=root, check=True, capture_output=True,
                )
                current_head = subprocess.run(
                    ["git", "rev-parse", "HEAD"], cwd=root, check=True,
                    capture_output=True, text=True,
                ).stdout.strip()
                observed.clear()
                finalized = finalize_scope_record(
                    github, root, 1, first["comment_id"], observer=observer,
                )
                finalized_retry = finalize_scope_record(github, root, 1, first["comment_id"], observer=observer)
                verified_result = verify_scope_records(github, root, 1)

            self.assertEqual([((entry["path"],), None)] * 2,
                             [(row[2].edit_paths, row[2].pending_plan) for row in observed])
            self.assertEqual(finalized["writes_performed"], 1)
            self.assertEqual(finalized["evidence_head_sha40"], current_head)
            self.assertEqual(finalized_retry["writes_performed"], 0)
            self.assertEqual(verified_result["status"], "VERIFIED")
            self.assertEqual(verified_result["edit_paths"], [entry["path"]])
            self.assertEqual(github.issue_update_calls, 0)

    def test_prepare_and_finalize_new_traceability_linked_test_source(self):
        from contextlib import nullcontext
        from p_ases import implementation_scope
        from p_ases.implementation_scope import (
            INPUT_SCHEMA, finalize_scope_record, prepare_scope_record, verify_scope_records,
        )

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source_path = "tests/test_feature_extra.py"
            github, verified, binding, binding_sha256, initial = self._new_context(
                root, extra_source=source_path,
            )
            subject = {
                "repository": "octo/repo", "repository_id": 55, "issue_number": 1,
                "issue_id": 1001, "adc_comment_id": verified.pointer.comment_id,
                "adc_sha256": verified.contract.sha256, "binding_generation": 1,
                "binding_sha256": binding_sha256, "branch_ref": binding.branch_ref,
            }
            entry = {
                "requirement": "REQ-01", "artifact_role": "test-source",
                "path": source_path, "classification": "edit",
                "reason": "Add the planned executable test source linked by traceability.",
            }
            plan_path = root / "plan.json"
            plan_path.write_text(implementation_scope._canonical({
                "schema": INPUT_SCHEMA, "basis_head_sha40": initial, "entries": [entry],
            }), encoding="utf-8")

            def current_subject(_github, _root, _issue_number, verified_adc=None):
                commit = subprocess.run(
                    ["git", "rev-parse", "HEAD"], cwd=root, check=True,
                    capture_output=True, text=True,
                ).stdout.strip()
                context = SimpleNamespace(
                    verified_adc=verified if verified_adc is None else verified_adc,
                    commit_sha40=commit, branch_ref=binding.branch_ref,
                    issue={"labels": [{"name": "phase:execution"}], "body": ""},
                )
                return subject, binding, context

            with patch.object(implementation_scope, "adc_forward_generation_session",
                              return_value=nullcontext()), \
                    patch.object(implementation_scope, "_current_subject", side_effect=current_subject):
                prepared = prepare_scope_record(github, root, 1, plan_path)
                source = root / source_path
                source.write_text("def test_extra():\n    assert True\n", encoding="utf-8")
                subprocess.run(["git", "add", source_path], cwd=root, check=True,
                               capture_output=True)
                subprocess.run(
                    ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                     "commit", "-m", "Add the planned executable test source\n\n"
                     f"PASES-Scope-Plan: {prepared['comment_id']}\n"
                     f"PASES-Scope-Nonce: {prepared['plan_nonce']}"],
                    cwd=root, check=True, capture_output=True,
                )
                finalized = finalize_scope_record(github, root, 1, prepared["comment_id"])
                verified_result = verify_scope_records(github, root, 1)

            self.assertEqual(finalized["status"], "FINALIZED")
            self.assertEqual(finalized["changed_paths"], [source_path])
            self.assertEqual(verified_result["status"], "VERIFIED")
            self.assertEqual(verified_result["edit_paths"], [source_path])

    MATRIX = "docs/testing/traceability.md"
    MODULE = "runtime/p_ases/unmapped.py"

    @classmethod
    def _matrix(cls, *rows: tuple[str, str, str]) -> str:
        """Return a trace matrix with the row of the fixture and one row for each design, oracle, and source."""
        text = '<a id="ora-wf-009"></a>\n# Traceability\n\n'
        for design, oracle, source in (("system.md#des-wf-001", "runtime-tests.md#ora-wf-001", "test_feature.py"), *rows):
            text += (f"| [REQ-01](../specs/product.md#req-01) | [DES-WF-001](../design/{design}) | "
                     f"[ORA-WF-001]({oracle}) | [TST-WF-001](runtime-tests.md#tst-wf-001) | "
                     f"[test source](../../tests/{source}) |\n")
        return text

    def _prepare_plan(self, root: Path, basis_files: dict[str, str | None], entries: list[dict[str, str]]):
        """Commit the basis files and return the context and a function that prepares the plan there."""
        from contextlib import ExitStack, nullcontext
        from p_ases import implementation_scope

        github, verified, binding, binding_sha256, _initial = self._new_context(root)
        for path, content in basis_files.items():
            if content is None:
                subprocess.run(["git", "rm", "-q", path], cwd=root, check=True, capture_output=True)
                subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                                "commit", "-m", "remove"], cwd=root, check=True, capture_output=True)
            else:
                self._commit_file(root, path, content, "basis")
        basis = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True,
                               text=True).stdout.strip()
        subject = {
            "repository": "octo/repo", "repository_id": 55, "issue_number": 1, "issue_id": 1001,
            "adc_comment_id": verified.pointer.comment_id, "adc_sha256": verified.contract.sha256,
            "binding_generation": 1, "binding_sha256": binding_sha256, "branch_ref": binding.branch_ref,
        }
        plan_path = root / "plan.json"
        plan_path.write_text(implementation_scope._canonical({
            "schema": implementation_scope.INPUT_SCHEMA, "basis_head_sha40": basis, "entries": entries,
        }), encoding="utf-8")
        context = SimpleNamespace(verified_adc=verified, commit_sha40=basis, branch_ref=binding.branch_ref,
                                  issue={"labels": [{"name": "phase:execution"}], "body": ""})
        stack = ExitStack()
        stack.enter_context(patch.object(
            implementation_scope, "adc_forward_generation_session", return_value=nullcontext()))
        stack.enter_context(patch.object(
            implementation_scope, "_current_subject", return_value=(subject, binding, context)))
        self.addCleanup(stack.close)
        return github, verified, context, lambda: implementation_scope.prepare_scope_record(
            github, root, 1, plan_path)

    def _finalize_plan(self, root: Path, github, context, prepared, evidence: dict[str, str]):
        from p_ases.implementation_scope import finalize_scope_record

        for path, content in evidence.items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(content, encoding="utf-8", newline="\n")
            subprocess.run(["git", "add", path], cwd=root, check=True, capture_output=True)
        if evidence:
            subprocess.run(
                ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m",
                 f"Evidence\n\nPASES-Scope-Plan: {prepared['comment_id']}\n"
                 f"PASES-Scope-Nonce: {prepared['plan_nonce']}"], cwd=root, check=True, capture_output=True)
        context.commit_sha40 = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()
        return finalize_scope_record(github, root, 1, prepared["comment_id"])

    @staticmethod
    def _plan_entry(role: str, path: str, classification: str = "edit") -> dict[str, str]:
        return {"requirement": "REQ-01", "artifact_role": role, "path": path, "classification": classification,
                "reason": "Add a planned path."}

    def test_a_scope_plan_that_finalize_could_never_complete_is_refused_before_a_write(self):
        from p_ases import implementation_scope
        from p_ases.implementation_scope import ScopeRecordError

        entry = self._plan_entry
        module, matrix = entry("runtime-module", self.MODULE), entry("test-oracle", self.MATRIX)
        source = entry("test-source", "tests/test_feature_extra.py")
        specification = entry("specification", "docs/specs/unlinked.md")
        design, note = entry("design", "docs/design/linked.md"), entry("status", "docs/status/note.md")
        fixed = entry("design", "docs/design/fixed.md", "read-only")
        # The Japanese heading gives no anchor that a trace link can use.
        undeclared = {"docs/design/fixed.md": '<a id="des-wf-009"></a>\n# \u8a2d\u8a08\n\nNo module line.\n'}
        no_module = {"runtime/p_ases/feature.py": None}
        for name, basis, entries, refused in (
            ("module without its design entry", {}, [module], "docs/design/system.md"),
            ("an unrelated document cannot name the module", {}, [module, note], "docs/design/system.md"),
            ("the matrix cannot name the module", {}, [module, matrix], "docs/design/system.md"),
            ("one repairable link hides no other problem", {}, [source, matrix, module], "docs/design/system.md"),
            ("a new design needs its link too", {}, [module, design], self.MATRIX),
            ("test source without a link", {}, [source], self.MATRIX),
            ("specification without a link", {}, [specification], self.MATRIX),
            ("another document cannot add the link", {}, [source, design], self.MATRIX),
            ("a module of the ADC does not exist yet", no_module, [note], "runtime/p_ases/feature.py"),
            ("a missing module of the ADC and a new link", no_module, [source, matrix], "runtime/p_ases/feature.py"),
            ("a fixed design has no module line", undeclared, [fixed, matrix], "no implementation-module mapping"),
            ("a fixed design does not exist", {}, [fixed, matrix], "docs/design/fixed.md"),
            ("a fixed module does not exist", {}, [entry("runtime-module", self.MODULE, "read-only"), design, matrix],
             self.MODULE),
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                github, verified, context, prepare = self._prepare_plan(root, basis, entries)
                with self.assertRaisesRegex(ScopeRecordError, "could never complete.*" + refused):
                    prepare()
                self.assertEqual(0, len(github.comments))
                # A plan that was published before this check stays readable.
                implementation_scope._validate_plan_entries_at_basis(
                    github, root, verified.contract, (), entries, context.commit_sha40)

    def test_an_unreadable_basis_file_is_not_reported_as_an_impossible_plan(self):
        from p_ases.implementation_scope import ScopeRecordError

        with tempfile.TemporaryDirectory() as temporary:
            github, _verified, _context, prepare = self._prepare_plan(
                Path(temporary), {}, [self._plan_entry("status", "docs/status/note.md")])
            github.regular_content_at_ref = Mock(side_effect=OSError("connection lost"))
            with self.assertRaisesRegex(ScopeRecordError, "could not be checked.*traceability.md"):
                prepare()
            self.assertEqual(0, len(github.comments))

    def test_every_accepted_scope_plan_can_really_be_finalized(self):
        entry = self._plan_entry
        module, matrix = entry("runtime-module", self.MODULE), entry("test-oracle", self.MATRIX)
        fixed = entry("design", "docs/design/fixed.md", "read-only")
        own_oracle = "#ora-wf-009"  # The matrix is a planned test document itself and needs a link.
        declares = f"Implementation modules for REQ-01: `{self.MODULE}`\n"
        for name, basis, entries, evidence in (
            ("a file without a trace link", {}, [entry("status", "docs/status/note.md")],
             {"docs/status/note.md": "Note.\n"}),
            ("a linked new design names the module", {}, [module, entry("design", "docs/design/linked.md"), matrix], {
                self.MODULE: "VALUE = 1\n",
                "docs/design/linked.md": '<a id="des-wf-003"></a>\n# Linked\n\n' + declares,
                self.MATRIX: self._matrix(("linked.md#des-wf-003", own_oracle, "test_feature.py"))}),
            ("a new test source and its link", {}, [entry("test-source", "tests/test_feature_extra.py"), matrix], {
                "tests/test_feature_extra.py": "VALUE = 1\n",
                self.MATRIX: self._matrix(("system.md#des-wf-001", own_oracle, "test_feature_extra.py"))}),
            ("a fixed design already names the module",
             {"docs/design/fixed.md": '<a id="des-wf-009"></a>\n# Fixed\n\n' + declares}, [module, fixed, matrix], {
                 self.MODULE: "VALUE = 1\n",
                 self.MATRIX: self._matrix(("fixed.md#des-wf-009", own_oracle, "test_feature.py"))}),
            # Only the lists on the next lines differ, and the first section names another module.
            ("a fixed design declares the module on the next line",
             {"docs/design/fixed.md": '<a id="des-wf-008"></a>\n# First\n\nImplementation modules for REQ-01:\n\n'
                                      '`runtime/p_ases/other.py`\n\n<a id="des-wf-009"></a>\n# Second\n\n'
                                      f'Implementation modules for REQ-01:\n\n`{self.MODULE}`\n'},
             [module, fixed, matrix], {
                 self.MODULE: "VALUE = 1\n",
                 self.MATRIX: self._matrix(("fixed.md#des-wf-009", own_oracle, "test_feature.py"))}),
            # Finalize asks for no module line when the link names a heading instead of an explicit anchor.
            ("a fixed design is linked by its heading",
             {"docs/design/fixed.md": '<a id="des-wf-009"></a>\n# Fixed design\n\nNo module line.\n'},
             [fixed, matrix],
             {self.MATRIX: self._matrix(("fixed.md#fixed-design", own_oracle, "test_feature.py"))}),
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                github, _verified, context, prepare = self._prepare_plan(root, basis, entries)
                prepared = prepare()
                self.assertEqual(1, len(github.comments))
                self.assertEqual("FINALIZED", self._finalize_plan(
                    root, github, context, prepared, evidence)["status"])

    def test_planned_generated_files_need_an_edit_that_can_change_them(self):
        from p_ases import implementation_scope
        from p_ases.implementation_scope import ScopeRecordError, _require_completable_distribution

        outdated = ScopeRecordError("differs")
        for paths, current, refused in (
            ({"dist/a.md"}, None, True), ({"dist/a.md", "tests/test_a.py", self.MATRIX}, None, True),
            ({"dist/a.md"}, outdated, False), ({"docs/status/note.md"}, None, False),
        ):
            with self.subTest(paths=paths, current=current), patch.object(
                    implementation_scope, "run_git", return_value="tools/build_dist.py"), patch.object(
                    implementation_scope, "verify_generated_distribution", side_effect=current):
                if refused:
                    with self.assertRaisesRegex(ScopeRecordError, "already up to date"):
                        _require_completable_distribution(Path("."), paths, "0" * 40)
                else:
                    _require_completable_distribution(Path("."), paths, "0" * 40)

        with tempfile.TemporaryDirectory() as temporary, patch.object(
                implementation_scope, "boundary_allows", return_value=True), patch(
                "p_ases.adc_preflight.boundary_allows", return_value=True), patch.object(
                implementation_scope, "verify_generated_distribution"):
            github, _verified, _context, prepare = self._prepare_plan(
                Path(temporary), {"tools/build_dist.py": "pass\n"},
                [self._plan_entry("distribution", "dist/openai/README.md")])
            with self.assertRaisesRegex(ScopeRecordError, "already up to date"):
                prepare()
            self.assertEqual(0, len(github.comments))

    # A small generator: two copies of each Skill with a changed link and a banner, and one file that joins all Skills.
    GENERATOR = """\
import sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
banner, files = root / "workflow/templates/banner.md", {}
start = banner.read_bytes().strip() if banner.is_file() else b""
for source in sorted(path for folder in ("skills", "standards") for path in (root / "workflow" / folder).rglob("*")):
    if source.is_file():
        data = (start if source != banner else b"") + source.read_bytes().replace(b"../../docs/", b"../docs/")
        for host in ("claude", "openai"):
            files[f"dist/{host}/skills/{source.parent.name}/{source.name}"] = data
        files["dist/index.txt"] = files.get("dist/index.txt", b"") + data
if "--check" in sys.argv:
    actual = {path.relative_to(root).as_posix() for path in (root / "dist").rglob("*") if path.is_file()}
    sys.exit(actual != set(files) or any((root / name).read_bytes() != data for name, data in files.items()))
for name, data in files.items():
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_bytes(data)
"""
    SKILL, OTHER_SKILL = "workflow/skills/a/SKILL.md", "workflow/skills/b/SKILL.md"
    COPIES = ["dist/claude/skills/a/SKILL.md", "dist/openai/skills/a/SKILL.md"]
    OTHER_COPIES = ["dist/claude/skills/b/SKILL.md", "dist/openai/skills/b/SKILL.md"]
    INDEX = "dist/index.txt"

    def _generated_plan(self, root: Path, paths: list[str], changes: dict[str, str | None] | None = None):
        """Prepare a plan with these paths at a basis with the generator, two Skills, and their current copies."""
        basis = {"tools/build_dist.py": self.GENERATOR, "workflow/templates/banner.md": "", "workflow/templates/t.md": "T\n",
                 "workflow/templates/d/x.md": "X\n"}
        for name in ("a", "b"):
            basis[f"workflow/skills/{name}/SKILL.md"] = f"# {name}\n\n[Link](../../docs/{name}.md)\n"
            for host in ("claude", "openai"):
                basis[f"dist/{host}/skills/{name}/SKILL.md"] = f"# {name}\n\n[Link](../docs/{name}.md)\n"
        basis[self.INDEX] = "".join(f"# {name}\n\n[Link](../docs/{name}.md)\n" for name in ("a", "b"))
        basis = {path: text for path, text in {**basis, **(changes or {})}.items() if text is not None}
        for target in ("p_ases.implementation_scope.boundary_allows", "p_ases.adc_preflight.boundary_allows"):
            patcher = patch(target, return_value=True)
            patcher.start()
            self.addCleanup(patcher.stop)
        roles = {"dist": "distribution", "tools": "tool", "docs": "test-oracle"}
        return self._prepare_plan(root, basis, [
            self._plan_entry(roles.get(path.split("/")[0], "workflow-guidance"), path) for path in paths])

    def test_a_plan_of_generated_files_that_cannot_be_complete_is_refused(self):
        from p_ases.implementation_scope import ScopeRecordError

        skill, copies, index = self.SKILL, self.COPIES, self.INDEX
        missing = "does not contain them; add them to the plan: "
        extra, added = "workflow/skills/a/extra", "dist/{}/skills/a/extra"
        for name, changes, paths, expected in (
            ("one copy is missing", {}, [skill, copies[0], index], missing + copies[1]),
            *((f"one copy of a new {kind} file is missing", {}, [extra + kind, added.format("claude") + kind, index],
               missing + added.format("openai") + kind) for kind in (".md", ".json", ".yaml")),
            ("one copy is missing beside a moved Skill", {},
             [skill, "workflow/standards/a/SKILL.md", self.OTHER_SKILL, self.OTHER_COPIES[0], index],
             missing + self.OTHER_COPIES[1]),
            # The generator stops without this Skill, so the new file cannot be its new place.
            ("one copy of a required Skill is missing beside a new file", {"tools/build_dist.py": self.GENERATOR.replace(
                "banner, files =", '(root / "workflow/skills/a/SKILL.md").read_bytes()\nbanner, files =')},
             [skill, copies[0], extra + ".md", *(added.format(host) + ".md" for host in ("claude", "openai")), index],
             missing + copies[1]),
            # The generator does not read the matrix, so its edit does not hide the missing copy.
            ("one copy is missing beside a new file and a test document", {},
             [skill, copies[0], extra + ".md", *(added.format(host) + ".md" for host in ("claude", "openai")), index,
              self.MATRIX], missing + copies[1]),
            ("one copy is missing beside a file that becomes a folder", {},
             [skill, copies[0], "workflow/templates/t.md", "workflow/templates/t.md/new.md", index], missing + copies[1]),
            ("no generator", {"tools/build_dist.py": None}, [skill, *copies, index], "remove these files from the plan"),
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                github, _verified, _context, prepare = self._generated_plan(Path(temporary), paths, changes)
                with self.assertRaisesRegex(ScopeRecordError, "could never complete.*" + expected) as raised:
                    prepare()
                # The correction belongs to the plan, so the message does not ask for a link or a module line.
                self.assertNotIn("trace links", str(raised.exception))
                self.assertEqual(0, len(github.comments))

    def test_a_possible_plan_of_generated_files_can_really_be_finalized(self):
        skill, new, banner = self.SKILL, "workflow/skills/a/extra.md", "workflow/templates/banner.md"
        added = ["dist/claude/skills/a/extra.md", "dist/openai/skills/a/extra.md"]
        moved, same = "workflow/standards/a/SKILL.md", "# a\n\n[Link](../../docs/a.md)\n"
        listed, text = "workflow/templates/list.json", "# b\n\nChanged [Link](../../docs/b.md)\n"
        # One generator skips a Skill without a link and reads each JSON file. The other one reads its inputs from a list.
        selective = {"tools/build_dist.py": self.GENERATOR.replace("    if source.is_file():\n", """\
    if source.suffix == ".json":
        __import__("json").loads(source.read_bytes())
    if source.is_file() and (source.suffix == ".json" or b"[Link]" in source.read_bytes()):
""")}
        start = self.GENERATOR.index("for source in sorted("), self.GENERATOR.index("    if source.is_file():")
        from_list = {listed: json.dumps([skill, self.OTHER_SKILL]), "tools/build_dist.py": (
            self.GENERATOR[:start[0]] + f'for source in map(root.joinpath, __import__("json").loads('
            f'(root / "{listed}").read_bytes())):\n' + self.GENERATOR[start[1]:])}
        for name, evidence, generated, *changes in (
            ("every generated file", {skill: text}, self.COPIES),
            ("every copy of a new file", {new: text}, added),
            ("a deleted Skill", {skill: None}, self.COPIES),
            ("an input without a copy changes every copy", {banner: "Banner\n"}, [*self.COPIES, *self.OTHER_COPIES]),
            ("a moved Skill keeps its copies", {skill: None, moved: same, self.OTHER_SKILL: text}, self.OTHER_COPIES),
            ("a moved Skill and a new file of another type", {
                skill: None, moved: same, "workflow/standards/a/x.json": "{}\n", self.OTHER_SKILL: text},
             [*self.OTHER_COPIES, "dist/claude/skills/a/x.json", "dist/openai/skills/a/x.json"], selective),
            ("a moved Skill with its new place in a list", {
                skill: None, moved: same, listed: json.dumps([moved, self.OTHER_SKILL]), self.OTHER_SKILL: text},
             self.OTHER_COPIES, from_list),
            ("a moved Skill and a file that becomes a folder", {
                skill: None, moved: same, "workflow/templates/t.md": None, "workflow/templates/t.md/new.md": "New\n",
                self.OTHER_SKILL: text}, self.OTHER_COPIES),
            ("a folder becomes a file", {
                "workflow/templates/d/x.md": None, "workflow/templates/d": "New\n", skill: text}, self.COPIES),
            ("a file becomes a folder", {
                "workflow/templates/t.md": None, "workflow/templates/t.md/new.md": "New\n", skill: text}, self.COPIES),
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                github, _verified, context, prepare = self._generated_plan(
                    root, [*evidence, *generated, self.INDEX], *changes)
                prepared = prepare()
                for path, content in evidence.items():
                    if content is None:
                        subprocess.run(["git", "rm", "-q", path], cwd=root, check=True)
                    else:
                        (root / path).parent.mkdir(parents=True, exist_ok=True)
                        (root / path).write_text(content, encoding="utf-8", newline="\n")
                shutil.rmtree(root / "dist")
                subprocess.run([sys.executable, "tools/build_dist.py"], cwd=root, check=True)
                subprocess.run(["git", "add", "-A", "dist", "workflow"], cwd=root, check=True)
                written = {path: content for path, content in evidence.items() if content is not None}
                changed = {self.INDEX: (root / self.INDEX).read_text(encoding="utf-8")}
                self.assertEqual("FINALIZED", self._finalize_plan(
                    root, github, context, prepared, {**written, **changed})["status"])

    def test_generated_files_that_prepare_cannot_decide_are_left_to_finalize(self):
        from p_ases.implementation_scope import ScopeRecordError

        refuses = self.GENERATOR + 'sys.exit((root / "workflow/skills/a/SKILL.md").read_bytes().startswith(b"\\n"))\n'
        needs_name = self.GENERATOR + """\
for source in (root / "workflow").rglob("*.json"):
    __import__("json").loads(source.read_bytes())["name"]
"""
        complete = [self.SKILL, *self.COPIES, self.INDEX]
        for name, changes, paths in (
            ("a file that joins several inputs is missing", {}, [self.SKILL, *self.COPIES]),
            ("the plan changes the generator", {}, ["tools/build_dist.py", self.SKILL, self.COPIES[0]]),
            # The generator writes its files and then fails, so its output shows nothing.
            ("the generator refuses the example", {"tools/build_dist.py": refuses}, [self.SKILL, self.COPIES[0], self.INDEX]),
            ("the generator refuses the example of a new file", {"tools/build_dist.py": needs_name},
             [self.SKILL, self.COPIES[0], self.INDEX, "workflow/skills/a/x.json"]),
            ("a planned copy of an unplanned file", {}, [*complete, self.OTHER_COPIES[0]]),
        ):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                github, _verified, context, prepare = self._generated_plan(root, paths, changes)
                prepared = prepare()
                self.assertEqual(1, len(github.comments))
                self.assertEqual("", subprocess.run(["git", "status", "--porcelain", "dist", "workflow"], cwd=root,
                                                    check=True, capture_output=True, text=True).stdout)
                (root / self.SKILL).write_text("# b\n\nChanged\n", encoding="utf-8", newline="\n")
                subprocess.run([sys.executable, "tools/build_dist.py"], cwd=root, check=True)
                subprocess.run(["git", "add", "dist"], cwd=root, check=True)
                with self.assertRaises(ScopeRecordError):
                    self._finalize_plan(root, github, context, prepared, {self.SKILL: "# b\n\nChanged\n"})

    def test_scope_record_core_mapping_is_checked_at_evidence_before_applied_write(self):
        from contextlib import nullcontext
        from p_ases import implementation_scope
        from p_ases.implementation_scope import INPUT_SCHEMA, ScopeRecordError, finalize_scope_record, prepare_scope_record

        for entry, content, expected in (
            ({"requirement": "REQ-01", "artifact_role": "runtime-module",
              "path": "runtime/p_ases/unmapped.py", "classification": "edit",
              "reason": "Add a runtime path and map it at the evidence commit."},
             "IMPLEMENTED = True\n", "not fully mapped"),
            ({"requirement": "REQ-01", "artifact_role": "specification",
              "path": "docs/specs/unlinked.md", "classification": "edit",
              "reason": "Add a specification and map it at the evidence commit."},
             '<a id="req-02"></a>\n# Unlinked specification\n',
             "does not resolve through effective traceability"),
        ):
            with self.subTest(path=entry["path"]), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                github, verified, binding, binding_sha256, initial = self._new_context(root)
                subject = {
                    "repository": "octo/repo", "repository_id": 55, "issue_number": 1,
                    "issue_id": 1001, "adc_comment_id": verified.pointer.comment_id,
                    "adc_sha256": verified.contract.sha256, "binding_generation": 1,
                    "binding_sha256": binding_sha256, "branch_ref": binding.branch_ref,
                }
                plan_path = root / "plan.json"
                plan_path.write_text(implementation_scope._canonical({
                    "schema": INPUT_SCHEMA, "basis_head_sha40": initial, "entries": [entry],
                }), encoding="utf-8")
                context = SimpleNamespace(
                    verified_adc=verified, commit_sha40=initial, branch_ref=binding.branch_ref,
                    issue={"labels": [{"name": "phase:execution"}], "body": ""},
                )

                with patch.object(implementation_scope, "adc_forward_generation_session",
                                  return_value=nullcontext()), \
                        patch.object(implementation_scope, "_current_subject",
                                     return_value=(subject, binding, context)):
                    # An older runtime could publish this plan; finalize still refuses it.
                    with patch.object(implementation_scope, "_require_completable_plan"):
                        prepared = prepare_scope_record(github, root, 1, plan_path)
                    self.assertEqual(prepared["writes_performed"], 1)
                    destination = root / entry["path"]
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_text(content, encoding="utf-8")
                    subprocess.run(["git", "add", entry["path"]], cwd=root, check=True,
                                   capture_output=True)
                    subprocess.run(
                        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                         "commit", "-m", "Add planned scope path\n\n"
                         f"PASES-Scope-Plan: {prepared['comment_id']}\n"
                         f"PASES-Scope-Nonce: {prepared['plan_nonce']}"],
                        cwd=root, check=True, capture_output=True,
                    )
                    with self.assertRaisesRegex(ScopeRecordError, expected):
                        finalize_scope_record(github, root, 1, prepared["comment_id"])

                self.assertEqual(len(github.comments), 1)

    def test_diverged_evidence_cannot_authorize_the_current_audit_head(self):
        from p_ases.implementation_scope import EMPTY_CHAIN_SHA256, ScopeRecordError, _record_history

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github, verified, binding, binding_sha256, initial = self._new_context(root)
            subprocess.run(["git", "switch", "-c", "scope-evidence"], cwd=root, check=True,
                           capture_output=True)
            evidence = self._commit_file(
                root, "runtime/p_ases/scoped_one.py", "VALUE = 1\n", "commit scoped evidence",
            )
            subprocess.run(["git", "switch", "-c", "current-audit", initial], cwd=root, check=True,
                           capture_output=True)
            self._append_record(
                github, verified, binding, binding_sha256, initial, evidence,
                "runtime/p_ases/scoped_one.py", 2001, 2002, None, EMPTY_CHAIN_SHA256,
            )

            with self.assertRaisesRegex(ScopeRecordError, "outside the current audit HEAD"):
                _record_history(github, root, verified, binding, allow_pending=False)

    def test_multiple_scope_records_on_the_current_branch_pass(self):
        from p_ases.implementation_scope import EMPTY_CHAIN_SHA256, _record_history

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github, verified, binding, binding_sha256, initial = self._new_context(root)
            first = self._commit_file(
                root, "runtime/p_ases/scoped_one.py", "VALUE = 1\n", "first scoped edit",
            )
            predecessor_id, predecessor_digest = self._append_record(
                github, verified, binding, binding_sha256, initial, first,
                "runtime/p_ases/scoped_one.py", 2001, 2002, None, EMPTY_CHAIN_SHA256,
            )
            second = self._commit_file(
                root, "runtime/p_ases/scoped_two.py", "VALUE = 2\n", "second scoped edit",
            )
            self._append_record(
                github, verified, binding, binding_sha256, first, second,
                "runtime/p_ases/scoped_two.py", 2003, 2004,
                predecessor_id, predecessor_digest,
            )

            history = _record_history(github, root, verified, binding, allow_pending=False)
            self.assertEqual(history.applied_comment_ids, (2002, 2004))
            self.assertEqual(history.edit_paths, (
                "runtime/p_ases/scoped_one.py", "runtime/p_ases/scoped_two.py",
            ))

    def test_history_rejects_plan_comment_created_after_evidence_commit(self):
        from p_ases.implementation_scope import EMPTY_CHAIN_SHA256, ScopeRecordError, _record_history

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github, verified, binding, binding_sha256, initial = self._new_context(root)
            evidence = self._commit_file(
                root, "runtime/p_ases/scoped_one.py", "VALUE = 1\n", "commit before scope plan",
            )
            self._append_record(
                github, verified, binding, binding_sha256, initial, evidence,
                "runtime/p_ases/scoped_one.py", 2001, 2002, None, EMPTY_CHAIN_SHA256,
                created_at="2099-01-01T00:00:00Z",
            )

            with self.assertRaisesRegex(ScopeRecordError, "does not precede every evidence commit"):
                _record_history(github, root, verified, binding, allow_pending=False)

    def test_v2_history_requires_commit_trailers_bound_to_its_posted_plan(self):
        from p_ases.implementation_scope import EMPTY_CHAIN_SHA256, ScopeRecordError, _record_history

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            github, verified, binding, binding_sha256, initial = self._new_context(root)
            evidence = self._commit_file(
                root, "docs/status/late-scope.md", "# Late plan\n", "post hoc scope change",
            )
            self._append_record(
                github, verified, binding, binding_sha256, initial, evidence,
                "docs/status/late-scope.md", 2001, 2002, None, EMPTY_CHAIN_SHA256,
                artifact_role="status", plan_nonce="a" * 64,
            )

            with self.assertRaisesRegex(ScopeRecordError, "lacks the exact plan ID and nonce trailers"):
                _record_history(github, root, verified, binding, allow_pending=False)


class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.github = FakeGitHub()
        self.payload = adc_bytes()
        publish_adc(self.github, 1, self.payload, state="approved", explicitly_approved=True)
        self.verified = verify_adc(self.github, 1)

    def test_same_approved_contract_executes_from_file_chat_and_issue(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "adc.md"
            path.write_bytes(self.payload)
            file_submission = from_file(
                path, repository="octo/repo", issue_number=1, explicitly_submitted=True,
                state="approved",
            )
        chat_submission = from_chat(
            self.payload.decode("utf-8"), repository="octo/repo", issue_number=1,
            explicitly_submitted=True, state="approved",
        )
        issue_submission, verified = from_issue(self.github, 1, explicitly_submitted=True)
        results = [
            decide(file_submission, expected_repository="octo/repo", verified_adc=self.verified),
            decide(chat_submission, expected_repository="octo/repo", verified_adc=self.verified),
            decide(issue_submission, expected_repository="octo/repo", verified_adc=verified),
        ]
        self.assertTrue(all(result.decision is Decision.EXECUTE for result in results))
        self.assertEqual({result.submission.content for result in results}, {self.payload})

    def test_draft_and_review_only_requests_do_not_execute(self):
        draft = from_chat(
            self.payload.decode(), repository="octo/repo", issue_number=1, explicitly_submitted=True,
            intent=Intent.DRAFT_ONLY,
        )
        review = from_chat(
            self.payload.decode(), repository="octo/repo", issue_number=1, explicitly_submitted=True,
            intent=Intent.REVIEW_ONLY, state="approved",
        )
        self.assertIs(decide(draft, expected_repository="octo/repo").decision, Decision.DRAFT)
        self.assertIs(decide(review, expected_repository="octo/repo").decision, Decision.REVIEW_ONLY)

    def test_direct_request_creates_a_complete_unapproved_draft(self):
        proposal = draft_from_request(
            "Add a configurable retry limit.", repository="octo/repo", issue_number=1,
        )
        draft = parse_adc(proposal.submission.content, "octo/repo", 1)
        self.assertEqual(draft.requirement_ids, ("REQ-01",))
        self.assertIs(decide(proposal.submission, expected_repository="octo/repo").decision, Decision.DRAFT)
        self.assertGreaterEqual(len(proposal.unresolved_questions), 1)

    def test_repository_invariant_conflict_stops_execution_with_a_concrete_question(self):
        submission = from_chat(
            self.payload.decode(), repository="octo/repo", issue_number=1, explicitly_submitted=True,
            state="approved",
        )
        result = decide(
            submission, expected_repository="octo/repo", verified_adc=self.verified,
            invariant_conflicts=("Should the existing default remain unchanged?",),
        )
        self.assertIs(result.decision, Decision.BLOCKED)
        self.assertIn("Should the existing default remain unchanged?", result.reason)

    def test_unsubmitted_quoted_mismatched_and_unapproved_content_blocks(self):
        unsubmitted = from_file(
            Path(__file__), repository="octo/repo", issue_number=1, explicitly_submitted=False,
        )
        quoted = from_chat(
            self.payload.decode(), repository="octo/repo", issue_number=1, explicitly_submitted=True,
            state="approved", quoted_or_forwarded=True,
        )
        wrong_repo = from_file(
            Path(__file__), repository="octo/other", issue_number=1, explicitly_submitted=True,
            state="approved",
        )
        unapproved = from_chat(
            self.payload.decode(), repository="octo/repo", issue_number=1, explicitly_submitted=True,
            state="draft",
        )
        self.assertIs(decide(unsubmitted, expected_repository="octo/repo").decision, Decision.BLOCKED)
        self.assertIs(decide(quoted, expected_repository="octo/repo").decision, Decision.BLOCKED)
        self.assertIs(decide(wrong_repo, expected_repository="octo/repo").decision, Decision.BLOCKED)
        self.assertIs(decide(unapproved, expected_repository="octo/repo").decision, Decision.NEEDS_APPROVAL)

    def test_approved_source_needs_an_immutable_comment_readback_before_execution(self):
        approved = from_chat(
            self.payload.decode(), repository="octo/repo", issue_number=1, explicitly_submitted=True,
            state="approved",
        )
        result = decide(approved, expected_repository="octo/repo")
        self.assertIs(result.decision, Decision.NEEDS_VERIFICATION)

    def test_chat_intake_does_not_require_issuer_identity_fields(self):
        submission = from_chat(
            self.payload.decode(), repository="octo/repo", issue_number=1, explicitly_submitted=True,
            state="approved",
        )
        result = decide(submission, expected_repository="octo/repo", verified_adc=self.verified)
        self.assertIs(result.decision, Decision.EXECUTE)

    def test_closed_issue_cannot_start_execution(self):
        submission, _ = from_issue(self.github, 1, explicitly_submitted=True)
        self.github.issue_data["state"] = "closed"
        from p_ases.intake import Submission
        closed = Submission(**{**submission.__dict__, "issue_snapshot": self.github.issue(1)})
        self.assertIs(decide(closed, expected_repository="octo/repo").decision, Decision.BLOCKED)


class ScopeCutoffReadTests(unittest.TestCase):
    def test_initial_edit_paths_include_only_explicit_edit_classified_artifacts(self):
        from p_ases.adc_preflight import _initial_edit_paths

        sections = {"exact_changes": "Update `runtime/p_ases/cli.py`.",
                    "artifact_impact": "Update `docs/specs/runtime-spec.md` and inspect `tools/build_dist.py`."}
        contract = SimpleNamespace(section=sections.__getitem__)
        classes = {"docs/specs/runtime-spec.md": {"classification": "edit"},
                   "tools/build_dist.py": {"classification": "read-only"},
                   "docs/specs/other.md": {"classification": "edit"}}
        self.assertEqual(_initial_edit_paths(contract, classes),
                         {"runtime/p_ases/cli.py", "docs/specs/runtime-spec.md"})

    def test_same_commit_different_cutoffs_keep_distinct_scope(self):
        from p_ases.implementation_scope import ScopeRecordHistory, scope_records_for_commit

        records = tuple({"applied_comment_id": i, "evidence_head_sha40": "a" * 40}
                        for i in (10, 20, 30))
        history = ScopeRecordHistory("b" * 64, (), (), (), records, (), ())
        with patch("p_ases.implementation_scope.is_ancestor", return_value=True):
            self.assertEqual(scope_records_for_commit(ROOT, history, "a" * 40, 20), records[:1])
            self.assertEqual(scope_records_for_commit(ROOT, history, "a" * 40, 30), records[:2])
            self.assertEqual(scope_records_for_commit(ROOT, history, "a" * 40), records)


if __name__ == "__main__":
    unittest.main()
