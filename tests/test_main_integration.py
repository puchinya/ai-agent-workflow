from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from contextlib import contextmanager
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.checkpoint import (
    PRBinding, WorkCheckpoint, checkpoint_path, read_checkpoint, read_pr_binding,
    write_checkpoint, write_pr_binding,
)
from p_ases.cli import CLIError, _current_base_evidence_for_pr
from p_ases.current_epoch import ActiveExecutionEpoch
from p_ases.delivery import ReadinessResult, evaluate_final_delivery
from p_ases.evidence_store import VerificationSubject
from p_ases.git import commit_parents_sha40, run_git
from p_ases.github import GitHubError
from p_ases.main_integration import (
    AUTH_FIELDS, AUTH_SCHEMA, CONTINUATION_SCHEMA, EVIDENCE_PREFIX, EVIDENCE_SCHEMA,
    MainIntegrationError, MainIntegrationEvidence, _ContinuationContext,
    _auth_marker, _build_expected_payload, _canonical, _comment_candidates, _matching_evidence_comments,
    _continuation_marker, _first_parent_descendant_paths, _path_digest, _path_set,
    _payload_matches_historical_evidence, _post_start_path_set,
    _read_evidence_comment, _tree_sha40, ensure_main_integration,
    resolve_main_integration, validate_main_integration_history,
)
from p_ases.user_review import (
    UserReviewResult, UserReviewSession, UserReviewSubject, review_session_path, write_review_session,
)
from p_ases.verification import VerificationResult
from p_ases.work import (
    WorkError, _pr_binding_version_path, _verify_pr_binding_successor,
    ensure_epoch_pull_request, read_pr_binding_history,
)


REPOSITORY = "puchinya/ai-agent-workflow"
ISSUE = 71
A = "a" * 40
B = "b" * 40
P = "c" * 40
M = "d" * 40
H = "e" * 40
TREE = "f" * 40
BRANCH = "pases/issue-71-local-activation-v2-phase-rebaseline-epoch-3"
EPOCH_SHA = "1" * 64
ADC_SHA = "2" * 64


def _paths(prefix: str, count: int) -> tuple[str, ...]:
    return tuple(f"{prefix}/{index:03d}.txt" for index in range(count))


def _evidence(issue_number: int = ISSUE) -> MainIntegrationEvidence:
    upstream = _paths("upstream", 3)
    integrated = _paths("integrated", 4)
    return MainIntegrationEvidence(
        repository_full_name=REPOSITORY, repository_id=1401910271,
        issue_number=issue_number, execution_epoch_id="3" * 64,
        execution_epoch_sha256=EPOCH_SHA, base_ref="main", frozen_base_sha40=A,
        old_effective_base_sha40=A, new_effective_base_sha40=B,
        pr_number=75, pr_database_id=5315430905, branch_ref=BRANCH,
        prior_pr_binding_sha256="4" * 64, prior_pr_binding_head_sha40=P,
        merge_pre_head_sha40=P, merge_head_sha40=M, merge_tree_sha40=TREE,
        ordered_merge_parents_sha40=(P, B), upstream_paths=upstream,
        upstream_paths_count=len(upstream), upstream_paths_sha256=_path_digest(upstream),
        integrated_result_paths=integrated, integrated_result_paths_count=len(integrated),
        integrated_result_paths_sha256=_path_digest(integrated),
        adc_comment_id=900, adc_sha256=ADC_SHA, marker_sha256="5" * 64,
        comment_id=901, operation_id="8" * 64,
        predecessor_main_integration_comment_id=None,
        predecessor_main_integration_sha256=None,
    ).validate()


def _epoch(issue_number: int = ISSUE) -> ActiveExecutionEpoch:
    origin = {
        "schema": "PASES_ISSUE_EXECUTION_EPOCH_V3", "repository": REPOSITORY,
        "issue_number": issue_number, "issue_id": 6135294757,
        "adc_comment_id": 900, "adc_sha256": ADC_SHA,
        "base_ref": "main", "base_sha40": A, "branch_ref": BRANCH,
        "epoch_id": "6" * 64, "historical_binding_provenance": "UNVERIFIED",
        "sha256": EPOCH_SHA,
    }
    return ActiveExecutionEpoch(origin, 900, ADC_SHA, 901, "7" * 64).validate()


class FakeContract:
    def __init__(self, content: bytes, artifact_impact: str):
        self.content = content
        self._artifact_impact = artifact_impact

    def section(self, name: str) -> str:
        if name != "artifact_impact":
            raise KeyError(name)
        return self._artifact_impact


class FakeGitHub:
    repo = REPOSITORY

    def __init__(self, *, pr: dict, predecessor_body: str):
        self.pr = pr
        self.predecessor_body = predecessor_body
        self.comments_created = 0
        self.issue_comment_reads: list[int] = []

    def issue(self, number: int):
        return {
            "number": number, "state": "open",
            "sub_issues_summary": {"total": 0}, "labels": [{"name": "phase:verification"}],
        }

    def pull_request(self, number: int):
        if number != 75:
            raise AssertionError("unexpected PR")
        return self.pr

    def repository_metadata(self):
        return {
            "full_name": REPOSITORY, "id": 1401910271,
            "owner": {"id": 7, "login": "puchinya", "type": "User"},
        }

    def issue_comment(self, issue_number: int, comment_id: int):
        self.issue_comment_reads.append(comment_id)
        return {"id": comment_id, "body": self.predecessor_body}

    def create_issue_comment(self, issue_number: int, body: str):
        self.comments_created += 1
        raise AssertionError("unexpected write in this read-only validation test")

    def issue_comments(self, issue_number: int):
        return []


def _prior_binding(predecessor_body: str = "approved predecessor ADC", *, issue_number: int = ISSUE) -> PRBinding:
    return PRBinding(
        REPOSITORY, issue_number, 800, hashlib.sha256(predecessor_body.encode()).hexdigest(), A, BRANCH, 75, P,
        execution_epoch_sha256=EPOCH_SHA,
    ).validate()


class FakeWriteGitHub(FakeGitHub):
    def __init__(self, pr: dict, predecessor_body: str, *, issue_number: int = ISSUE):
        super().__init__(pr=pr, predecessor_body=predecessor_body)
        self.issue_number = issue_number
        self.comments: list[dict] = []
        self.next_comment_id = 901
        self.lose_next_post_response = False

    def issue(self, number: int):
        row = super().issue(number)
        row.update({"comments": len(self.comments), "body": "Issue contract body"})
        return row

    def issue_comments(self, issue_number: int):
        return list(self.comments)

    def issue_comment(self, issue_number: int, comment_id: int):
        if comment_id == 800:
            return {
                "id": 800, "body": self.predecessor_body,
                "created_at": "2026-11-22T00:00:00Z", "updated_at": "2026-11-22T00:00:00Z",
                "user": {"id": 7, "login": "owner", "type": "User"},
                "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/{self.issue_number}",
                "html_url": f"https://github.com/{REPOSITORY}/issues/{self.issue_number}#issuecomment-800",
                "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/800",
            }
        return next((row for row in self.comments if row["id"] == comment_id), None)

    def _append_comment(self, identifier: int, body: str) -> dict:
        row = {
            "id": identifier, "body": body,
            "created_at": "2026-12-02T00:00:00Z", "updated_at": "2026-12-02T00:00:00Z",
            "user": {"id": 7, "login": "owner", "type": "User"},
            "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/{self.issue_number}",
            "html_url": f"https://github.com/{REPOSITORY}/issues/{self.issue_number}#issuecomment-{identifier}",
            "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/{identifier}",
        }
        self.comments.append(row)
        return row

    def seed_comment(self, body: str) -> dict:
        identifier = self.next_comment_id
        self.next_comment_id += 1
        return self._append_comment(identifier, body)

    def create_issue_comment(self, issue_number: int, body: str):
        self.comments_created += 1
        identifier = self.next_comment_id
        self.next_comment_id += 1
        self._append_comment(identifier, body)
        if self.lose_next_post_response:
            self.lose_next_post_response = False
            raise GitHubError("simulated response lost after comment persistence")
        return {"id": identifier}


def _marker(
    prior: PRBinding,
    allowed: tuple[str, ...],
    predecessor_body: str,
    *,
    predecessor_comment_id: int | None = None,
    issue_number: int = ISSUE,
) -> dict:
    upstream = _paths("upstream", 103)
    integrated = _paths("integrated", 109)
    frozen_to_merge = _paths("frozen-to-merge", 206)
    current_to_merge = _paths("current-to-merge", 157)
    final_frozen = _paths("final-frozen", 211)
    final_pr = _paths("final-pr", 162)
    return {
        "authorized_edit_paths_count": len(allowed),
        "authorized_edit_paths_sha256": _path_digest(allowed),
        "authorized_path_policy": "changed_paths_subset_exact_adc_allowlist; no_rename_or_delete",
        "authorized_start_pr_head_sha40": P,
        "base_ref": "main", "branch_ref": BRANCH,
        "binding_schema": "PASES_PR_BINDING_V6",
        "current_pr_base_to_merge_paths_count": len(current_to_merge),
        "current_pr_base_to_merge_paths_sha256": _path_digest(current_to_merge),
        "descendant_commit_policy": "first_parent_chain_from_authorized_start_only",
        "evidence_schema": EVIDENCE_SCHEMA,
        "execution_epoch_id": "6" * 64, "execution_epoch_sha256": EPOCH_SHA,
        "expected_final_frozen_base_paths_count": len(final_frozen),
        "expected_final_frozen_base_paths_sha256": _path_digest(final_frozen),
        "expected_final_pr_base_paths_count": len(final_pr),
        "expected_final_pr_base_paths_sha256": _path_digest(final_pr),
        "frozen_base_sha40": A,
        "frozen_base_to_merge_paths_count": len(frozen_to_merge),
        "frozen_base_to_merge_paths_sha256": _path_digest(frozen_to_merge),
        "integrated_result_paths_count": len(integrated),
        "integrated_result_paths_sha256": _path_digest(integrated),
        "issue_number": issue_number, "merge_head_sha40": M,
        "merge_pre_head_sha40": P, "merge_tree_sha40": TREE,
        "new_effective_base_sha40": B, "old_effective_base_sha40": A,
        "operation_id": "8" * 64,
        "ordered_merge_parents_sha40": [P, B],
        "pr_association": {
            "closing_references_count": 0, "deferred_close": f"Refs #{issue_number}",
            "standalone_refs_count": 1,
        },
        "pr_database_id": 5315430905, "pr_number": 75,
        "predecessor_adc_byte_length": len(predecessor_body.encode()),
        "predecessor_adc_comment_id": (
            prior.adc_comment_id if predecessor_comment_id is None else predecessor_comment_id
        ),
        "predecessor_adc_sha256": hashlib.sha256(predecessor_body.encode()).hexdigest(),
        "predecessor_main_integration_comment_id": None,
        "predecessor_main_integration_sha256": None,
        "prior_pr_binding_head_sha40": P,
        "prior_pr_binding_sha256": prior.sha256,
        "repository_full_name": REPOSITORY, "repository_id": 1401910271,
        "schema": AUTH_SCHEMA,
        "upstream_paths_count": len(upstream),
        "upstream_paths_sha256": _path_digest(upstream),
    }


def _verified_adc(
    prior: PRBinding,
    predecessor_body: str,
    allowed: tuple[str, ...],
    *,
    predecessor_comment_id: int | None = None,
    issue_number: int = ISSUE,
):
    marker = _marker(
        prior, allowed, predecessor_body,
        predecessor_comment_id=predecessor_comment_id, issue_number=issue_number,
    )
    raw = _canonical(marker).decode()
    content = f"<!-- {AUTH_SCHEMA}\n{raw}\n-->\n".encode()
    section = "\n".join((
        "- Exact post-HEAD edit target paths (5):",
        *(f"  - `{path}`" for path in allowed),
    ))
    pointer = SimpleNamespace(comment_id=900, sha256=ADC_SHA, state="approved")
    return SimpleNamespace(pointer=pointer, contract=FakeContract(content, section))


def _writer_fixture(root: Path, *, issue_number: int = ISSUE):
    prior_binding_adc_body = "approved ADC pinned by the prior Binding"
    predecessor_body = "approved direct predecessor of the current ADC"
    prior = _prior_binding(prior_binding_adc_body, issue_number=issue_number)
    binding_path = _pr_binding_version_path(root, issue_number, 1)
    binding_path.parent.mkdir(parents=True)
    write_pr_binding(binding_path, prior)
    checkpoint = WorkCheckpoint(
        None, P, True, "pr", tuple(sorted((
            ("execution-epoch", EPOCH_SHA), ("pr-binding", prior.sha256),
        ))), 39, execution_epoch_sha256=EPOCH_SHA,
    ).validate()
    checkpoint_file = checkpoint_path(root, issue_number, 39)
    write_checkpoint(checkpoint_file, checkpoint)
    allowed = tuple(sorted(("runtime/p_ases/main_integration.py",)))
    verified = _verified_adc(prior, predecessor_body, allowed, predecessor_comment_id=850, issue_number=issue_number)
    evidence = _evidence(issue_number)
    evidence = __import__("dataclasses").replace(
        evidence, prior_pr_binding_sha256=prior.sha256,
        prior_pr_binding_head_sha40=prior.pr_head_sha40,
        adc_comment_id=verified.pointer.comment_id, adc_sha256=verified.pointer.sha256,
        marker_sha256=_auth_marker(verified)[1],
    ).validate()
    pr = {
        "id": evidence.pr_database_id, "number": evidence.pr_number,
        "state": "open", "draft": False,
        "body": f"Implementation\n\nRefs #{issue_number}\n",
        "base": {"ref": "main", "sha": B, "repo": {"full_name": REPOSITORY}},
        "head": {"ref": BRANCH, "sha": H, "repo": {"full_name": REPOSITORY}},
    }
    github = FakeWriteGitHub(pr, predecessor_body, issue_number=issue_number)
    return prior, binding_path, checkpoint_file, verified, evidence, pr, github


def _continuation_authorization(original_adc, evidence, predecessor_binding,
                                current_adc_id: int, current_adc_sha: str, *,
                                direct_predecessor_body: str | None = None,
                                direct_predecessor_comment_id: int | None = None) -> dict:
    old_marker, old_marker_sha = _auth_marker(original_adc)
    predecessor_body = (original_adc.contract.content.decode("utf-8")
                        if direct_predecessor_body is None else direct_predecessor_body)
    predecessor_bytes = predecessor_body.encode("utf-8")
    predecessor_sha = hashlib.sha256(predecessor_bytes).hexdigest()
    marker = {
        "authorized_edit_paths_count": 1,
        "authorized_edit_paths_sha256": _path_digest(("runtime/p_ases/main_integration.py",)),
        "base_ref": "main",
        "effective_base_sha40": B,
        "execution_epoch_id": _epoch().epoch_id,
        "execution_epoch_sha256": EPOCH_SHA,
        "historical_auth_marker_sha256": old_marker_sha,
        "historical_operation_id": old_marker["operation_id"],
        "issue_number": evidence.issue_number,
        "main_integration_comment_id": evidence.comment_id,
        "main_integration_sha256": evidence.sha256,
        "observed_descendant_paths_count": 1,
        "observed_descendant_paths_sha256": _path_digest(("runtime/p_ases/main_integration.py",)),
        "observed_pr_head_sha40": H,
        "operation": "CURRENT_ADC_BINDING_CONTINUATION",
        "path_policy": "first_parent_from_predecessor_binding; changed_paths_subset_current_adc_allowlist; no_rename_or_delete",
        "pr_association": {
            "closing_references_count": 0,
            "deferred_close": f"Refs #{evidence.issue_number}",
            "standalone_refs_count": 1,
        },
        "pr_database_id": evidence.pr_database_id,
        "pr_number": evidence.pr_number,
        "predecessor_adc_byte_length": len(predecessor_bytes),
        "predecessor_adc_comment_id": (original_adc.pointer.comment_id if direct_predecessor_comment_id is None
                                        else direct_predecessor_comment_id),
        "predecessor_adc_sha256": predecessor_sha,
        "predecessor_binding_head_sha40": predecessor_binding.pr_head_sha40,
        "predecessor_binding_sha256": predecessor_binding.sha256,
        "repository_full_name": REPOSITORY,
        "repository_id": evidence.repository_id,
        "schema": CONTINUATION_SCHEMA,
    }
    marker["operation_id"] = hashlib.sha256(
        CONTINUATION_SCHEMA.encode("ascii") + b"\0" + _canonical(marker)
    ).hexdigest()
    return marker


def _current_continuation_adc(original_adc, evidence, predecessor_binding, *,
                              current_adc_id: int = 901, direct_predecessor_body: str | None = None,
                              direct_predecessor_comment_id: int | None = None):
    marker = _continuation_authorization(
        original_adc, evidence, predecessor_binding, current_adc_id, "d" * 64,
        direct_predecessor_body=direct_predecessor_body,
        direct_predecessor_comment_id=direct_predecessor_comment_id,
    )
    content = original_adc.contract.content + (
        f"<!-- {CONTINUATION_SCHEMA}\n{_canonical(marker).decode()}\n-->\n"
    ).encode()
    current_sha = hashlib.sha256(content).hexdigest()
    section = "\n".join((
        "- Exact post-HEAD edit target paths (1):",
        "  - `runtime/p_ases/main_integration.py`",
    ))
    return SimpleNamespace(
        pointer=SimpleNamespace(comment_id=current_adc_id, sha256=current_sha, state="approved"),
        contract=FakeContract(content, section),
    ), marker


def _align_continuation_history(original_adc, evidence, *, issue_number: int = ISSUE):
    old_marker, _old_digest = _auth_marker(original_adc)
    upstream = _paths("upstream", old_marker["upstream_paths_count"])
    integrated = _paths("integrated", old_marker["integrated_result_paths_count"])
    old_marker["execution_epoch_id"] = _epoch(issue_number).epoch_id
    text = original_adc.contract.content.decode("utf-8")
    prefix = f"<!-- {AUTH_SCHEMA}\n"
    start = text.index(prefix)
    end = text.index("\n-->", start)
    content = text[:start] + prefix + _canonical(old_marker).decode() + text[end:]
    original_adc.contract.content = content.encode("utf-8")
    original_adc.pointer.sha256 = hashlib.sha256(original_adc.contract.content).hexdigest()
    evidence = __import__("dataclasses").replace(
        evidence,
        adc_sha256=original_adc.pointer.sha256,
        execution_epoch_id=old_marker["execution_epoch_id"],
        upstream_paths=upstream,
        upstream_paths_count=len(upstream),
        upstream_paths_sha256=_path_digest(upstream),
        integrated_result_paths=integrated,
        integrated_result_paths_count=len(integrated),
        integrated_result_paths_sha256=_path_digest(integrated),
        marker_sha256=hashlib.sha256(_canonical(old_marker)).hexdigest(),
    ).validate()
    return evidence


@contextmanager
def _writer_stubs(root: Path, verified, evidence, pr, *, head: str = H,
                  ancestor: bool = True, payload: dict | None = None, current_adc=None,
                  issue_number: int = ISSUE):
    state = root / ".p_ases" / "state" / str(issue_number)
    active_adc = verified if current_adc is None else current_adc

    def history_reader(_root, issue_number, github=None):
        if issue_number != evidence.issue_number:
            raise AssertionError("unexpected Issue for Binding history")
        paths = sorted(state.glob("pr-binding-*.json"))
        return [(path, read_pr_binding(path)) for path in paths]

    def checkpoint_reader(_root, issue_number):
        if issue_number != evidence.issue_number:
            raise AssertionError("unexpected Issue for checkpoint readback")
        paths = sorted(state.glob("checkpoint-*.json"))
        if not paths:
            return None
        path = paths[-1]
        return path, read_checkpoint(path)

    with (
        patch("p_ases.work._read_pr_binding_history_for_main_integration_writer",
              side_effect=history_reader),
        patch("p_ases.work.latest_checkpoint", side_effect=checkpoint_reader),
        patch("p_ases.main_integration.verify_adc", return_value=active_adc),
        patch("p_ases.main_integration._build_expected_payload",
              return_value=(evidence.payload() if payload is None else payload, active_adc, pr)),
        patch("p_ases.main_integration.resolve_main_integration", return_value=evidence),
        patch("p_ases.main_integration.validate_main_integration_history", return_value=evidence),
        patch("p_ases.main_integration.head_sha40", return_value=head),
        patch("p_ases.main_integration.is_ancestor", return_value=ancestor),
    ):
        yield


class MainIntegrationTests(unittest.TestCase):
    def test_continuation_marker_requires_canonical_exact_fields_and_subject_digest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _prior, _path, _checkpoint, original_adc, evidence, _pr, _github = _writer_fixture(root)
            predecessor = PRBinding(
                REPOSITORY, ISSUE, original_adc.pointer.comment_id, original_adc.pointer.sha256,
                A, BRANCH, 75, H, current_base_sha40=B,
                execution_epoch_sha256=EPOCH_SHA,
                main_integration_sha256=evidence.sha256,
                main_integration_comment_id=evidence.comment_id,
            ).validate()
            current_adc, marker = _current_continuation_adc(original_adc, evidence, predecessor)
            parsed, digest = _continuation_marker(current_adc, required=True)
            self.assertEqual(parsed, marker)
            self.assertEqual(digest, hashlib.sha256(_canonical(marker)).hexdigest())

            tampered = dict(marker)
            tampered["operation_id"] = "0" * 64
            content = original_adc.contract.content + (
                f"<!-- {CONTINUATION_SCHEMA}\n{_canonical(tampered).decode()}\n-->\n"
            ).encode()
            current_adc.contract.content = content
            with self.assertRaisesRegex(MainIntegrationError, "operation ID"):
                _continuation_marker(current_adc, required=True)

            for field, value in (("closing_references_count", False), ("standalone_refs_count", True)):
                tampered = dict(marker)
                association = dict(tampered["pr_association"])
                association[field] = value
                tampered["pr_association"] = association
                operation_input = dict(tampered)
                operation_input.pop("operation_id")
                tampered["operation_id"] = hashlib.sha256(
                    CONTINUATION_SCHEMA.encode("ascii") + b"\0" + _canonical(operation_input)
                ).hexdigest()
                current_adc.contract.content = original_adc.contract.content + (
                    f"<!-- {CONTINUATION_SCHEMA}\n{_canonical(tampered).decode()}\n-->\n"
                ).encode()
                with self.assertRaisesRegex(MainIntegrationError, "association shape"):
                    _continuation_marker(current_adc, required=True)

    def test_continuation_context_resolves_direct_predecessor_and_live_subject_read_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _prior, _binding_path, _checkpoint, original_adc, evidence, pr, github = _writer_fixture(root)
            evidence = _align_continuation_history(original_adc, evidence)
            predecessor_body = original_adc.contract.content.decode("utf-8")
            predecessor_sha = hashlib.sha256(original_adc.contract.content).hexdigest()
            predecessor = PRBinding(
                REPOSITORY, ISSUE, original_adc.pointer.comment_id, predecessor_sha,
                A, BRANCH, 75, H, current_base_sha40=B,
                execution_epoch_sha256=EPOCH_SHA,
                main_integration_sha256=evidence.sha256,
                main_integration_comment_id=evidence.comment_id,
            ).validate()
            current_adc, marker = _current_continuation_adc(original_adc, evidence, predecessor)
            predecessor_row = {
                "id": original_adc.pointer.comment_id, "body": predecessor_body,
                "created_at": "2026-12-01T00:00:00Z", "updated_at": "2026-12-01T00:00:00Z",
                "user": {"id": 7, "login": "puchinya", "type": "User"},
                "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/{ISSUE}",
                "html_url": f"https://github.com/{REPOSITORY}/issues/{ISSUE}#issuecomment-{original_adc.pointer.comment_id}",
                "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/{original_adc.pointer.comment_id}",
            }
            with (
                patch("p_ases.main_integration.verify_adc", return_value=current_adc),
                patch("p_ases.main_integration._direct_list_direct_record", return_value=(predecessor_row, 10)),
                patch("p_ases.main_integration._find_binding_by_digest", return_value=predecessor),
                patch("p_ases.main_integration._read_evidence_comment", return_value=evidence),
                patch("p_ases.main_integration.validate_main_integration_history", return_value=evidence),
                patch("p_ases.main_integration.read_current_epoch", return_value=_epoch()),
                patch("p_ases.main_integration.verify_remote_repository"),
                patch("p_ases.main_integration.remote_branch_sha", side_effect=lambda _root, ref: B if ref == "main" else H),
                patch("p_ases.main_integration.head_sha40", return_value=H),
                patch("p_ases.main_integration.current_branch", return_value=BRANCH),
                patch("p_ases.main_integration.worktree_clean", return_value=True),
                patch("p_ases.main_integration._first_parent_descendant_paths",
                      return_value=((H,), ("runtime/p_ases/main_integration.py",))),
                patch("p_ases.main_integration._path_set", return_value=("runtime/p_ases/main_integration.py",)),
            ):
                context = __import__("p_ases.main_integration", fromlist=["_validate_continuation_context"])
                resolved = context._validate_continuation_context(
                    root, github, repository=REPOSITORY, issue_number=ISSUE,
                    execution_epoch=_epoch(), current_adc=current_adc,
                    current_pr=pr,
                )
                bad_marker = dict(marker)
                outside_path = ("outside/current-scope.txt",)
                bad_marker["observed_descendant_paths_count"] = len(outside_path)
                bad_marker["observed_descendant_paths_sha256"] = _path_digest(outside_path)
                operation_input = dict(bad_marker)
                operation_input.pop("operation_id")
                bad_marker["operation_id"] = hashlib.sha256(
                    CONTINUATION_SCHEMA.encode("ascii") + b"\0" + _canonical(operation_input)
                ).hexdigest()
                current_adc.contract.content = original_adc.contract.content + (
                    f"<!-- {CONTINUATION_SCHEMA}\n{_canonical(bad_marker).decode()}\n-->\n"
                ).encode()
                current_adc.pointer.sha256 = hashlib.sha256(current_adc.contract.content).hexdigest()
                with patch("p_ases.main_integration._first_parent_descendant_paths",
                           return_value=((H,), outside_path)), \
                     patch("p_ases.main_integration._path_set", return_value=outside_path):
                    with self.assertRaisesRegex(MainIntegrationError, "outside the exact current ADC allowlist"):
                        context._validate_continuation_context(
                            root, github, repository=REPOSITORY, issue_number=ISSUE,
                            execution_epoch=_epoch(), current_adc=current_adc,
                            current_pr=pr,
                        )
            self.assertEqual(resolved.marker, marker)
            self.assertEqual(resolved.evidence, evidence)
            self.assertEqual(resolved.predecessor_binding, predecessor)
            self.assertEqual(github.comments_created, 0)

    def test_first_parent_path_reader_rejects_deletions_and_renames(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            subprocess.run(["git", "-C", str(root), "config", "user.name", "Test"], check=True)
            subprocess.run(["git", "-C", str(root), "config", "user.email", "test@example.invalid"], check=True)
            source = root / "first.txt"
            source.write_text("first\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "first.txt"], check=True)
            subprocess.run(["git", "-C", str(root), "commit", "-qm", "base"], check=True)
            base = run_git(root, "rev-parse", "HEAD")
            source.write_text("second\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "first.txt"], check=True)
            subprocess.run(["git", "-C", str(root), "commit", "-qm", "modify"], check=True)
            head = run_git(root, "rev-parse", "HEAD")
            commits, paths = _first_parent_descendant_paths(root, base, head)
            self.assertEqual(commits, (head,))
            self.assertEqual(paths, ("first.txt",))

            source.unlink()
            subprocess.run(["git", "-C", str(root), "add", "-u"], check=True)
            subprocess.run(["git", "-C", str(root), "commit", "-qm", "delete"], check=True)
            deleted = run_git(root, "rev-parse", "HEAD")
            with self.assertRaisesRegex(MainIntegrationError, "deleted, renamed"):
                _first_parent_descendant_paths(root, base, deleted)

    def test_historical_evidence_comparison_allows_only_current_adc_identity_change(self):
        evidence = _evidence()
        payload = evidence.payload()
        self.assertTrue(_payload_matches_historical_evidence(payload, evidence))
        successor = dict(payload)
        successor["adc_comment_id"] += 1
        successor["adc_sha256"] = "d" * 64
        self.assertTrue(_payload_matches_historical_evidence(successor, evidence))
        successor["marker_sha256"] = "e" * 64
        self.assertFalse(_payload_matches_historical_evidence(successor, evidence))

    def test_writer_appends_current_adc_binding_successor_without_republishing_evidence(self):
        successor_head = "9" * 40
        for head in (H, successor_head):
            with self.subTest(head=head), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                prior, binding_path, _checkpoint_file, original_adc, evidence, pr, github = _writer_fixture(root)
                historical_binding = PRBinding(
                    REPOSITORY, ISSUE, original_adc.pointer.comment_id, original_adc.pointer.sha256,
                    A, BRANCH, 75, H, current_base_sha40=B,
                    execution_epoch_sha256=EPOCH_SHA,
                    main_integration_sha256=evidence.sha256,
                    main_integration_comment_id=evidence.comment_id,
                ).validate()
                history_path = _pr_binding_version_path(root, ISSUE, 2)
                write_pr_binding(history_path, historical_binding)
                current_adc = SimpleNamespace(
                    pointer=SimpleNamespace(comment_id=901, sha256="d" * 64, state="approved"),
                    contract=original_adc.contract,
                )
                payload = evidence.payload()
                payload["adc_comment_id"] = current_adc.pointer.comment_id
                payload["adc_sha256"] = current_adc.pointer.sha256
                if head != H:
                    pr["head"]["sha"] = head

                with _writer_stubs(
                    root, original_adc, evidence, pr, head=head, payload=payload,
                    current_adc=current_adc,
                ):
                    result = ensure_main_integration(
                        root, github, repository=REPOSITORY, issue_number=ISSUE,
                        execution_epoch=_epoch(), current_pr=pr,
                    )

                self.assertEqual(result.evidence, evidence)
                self.assertEqual(result.binding.adc_comment_id, current_adc.pointer.comment_id)
                self.assertEqual(result.binding.adc_sha256, current_adc.pointer.sha256)
                self.assertEqual(result.binding.main_integration_sha256, evidence.sha256)
                self.assertEqual(result.binding.pr_head_sha40, head)
                self.assertTrue(result.reused_evidence)
                self.assertFalse(result.reused_binding)
                self.assertFalse(result.reused_checkpoint)
                self.assertEqual(github.comments_created, 0)
                saved = read_pr_binding(_pr_binding_version_path(root, ISSUE, 3))
                self.assertEqual(saved, result.binding)

    def test_continuation_writer_reuses_evidence_and_exact_partial_resume_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            prior, _binding_path, _checkpoint_file, original_adc, evidence, pr, github = _writer_fixture(root)
            predecessor = PRBinding(
                REPOSITORY, ISSUE, original_adc.pointer.comment_id, original_adc.pointer.sha256,
                A, BRANCH, 75, H, current_base_sha40=B,
                execution_epoch_sha256=EPOCH_SHA,
                main_integration_sha256=evidence.sha256,
                main_integration_comment_id=evidence.comment_id,
            ).validate()
            predecessor_path = _pr_binding_version_path(root, ISSUE, 2)
            write_pr_binding(predecessor_path, predecessor)
            current_adc, marker = _current_continuation_adc(original_adc, evidence, predecessor)
            marker_value, marker_sha = _continuation_marker(current_adc, required=True)
            context = _ContinuationContext(
                marker_value, marker_sha, _auth_marker(original_adc)[0], evidence, predecessor,
                ("runtime/p_ases/main_integration.py",), H, pr,
            )

            with _writer_stubs(
                root, original_adc, evidence, pr, head=H,
                current_adc=current_adc,
            ), patch("p_ases.main_integration._validate_continuation_context", return_value=context):
                result = ensure_main_integration(
                    root, github, repository=REPOSITORY, issue_number=ISSUE,
                    execution_epoch=_epoch(), current_pr=pr,
                )
                self.assertEqual(result.evidence, evidence)
                self.assertEqual(result.binding.adc_comment_id, current_adc.pointer.comment_id)
                self.assertEqual(result.binding.adc_sha256, current_adc.pointer.sha256)
                self.assertEqual(result.binding.main_integration_sha256, evidence.sha256)
                self.assertTrue(result.reused_evidence)
                self.assertFalse(result.reused_binding)
                self.assertFalse(result.reused_checkpoint)
                self.assertEqual(github.comments_created, 0)
                self.assertEqual(read_pr_binding(_pr_binding_version_path(root, ISSUE, 3)), result.binding)
                first_checkpoint = result.checkpoint_path.read_bytes()

                resumed = ensure_main_integration(
                    root, github, repository=REPOSITORY, issue_number=ISSUE,
                    execution_epoch=_epoch(), current_pr=pr,
                )
                self.assertEqual(resumed.binding, result.binding)
                self.assertTrue(resumed.reused_evidence)
                self.assertTrue(resumed.reused_binding)
                self.assertTrue(resumed.reused_checkpoint)
                self.assertEqual(resumed.checkpoint_path.read_bytes(), first_checkpoint)
                self.assertEqual(github.comments_created, 0)
                self.assertFalse(_pr_binding_version_path(root, ISSUE, 4).exists())

                successor_head = "9" * 40
                pr["head"]["sha"] = successor_head
                second_context = __import__("dataclasses").replace(
                    context, current_head_sha40=successor_head, live_pr=pr,
                )
                with (
                    patch("p_ases.main_integration.head_sha40", return_value=successor_head),
                    patch("p_ases.main_integration._first_parent_descendant_paths",
                          return_value=((successor_head,), ("runtime/p_ases/main_integration.py",))),
                    patch("p_ases.main_integration._validate_continuation_context",
                          return_value=second_context),
                ):
                    second = ensure_main_integration(
                        root, github, repository=REPOSITORY, issue_number=ISSUE,
                        execution_epoch=_epoch(), current_pr=pr,
                    )
                    self.assertEqual(second.binding.pr_head_sha40, successor_head)
                    self.assertEqual(read_pr_binding(_pr_binding_version_path(root, ISSUE, 4)), second.binding)
                    self.assertTrue(second.reused_evidence)
                    self.assertFalse(second.reused_binding)
                    repeated_second = ensure_main_integration(
                        root, github, repository=REPOSITORY, issue_number=ISSUE,
                        execution_epoch=_epoch(), current_pr=pr,
                    )
                    self.assertEqual(repeated_second.binding, second.binding)
                    self.assertTrue(repeated_second.reused_binding)
                    self.assertTrue(repeated_second.reused_checkpoint)
                    self.assertFalse(_pr_binding_version_path(root, ISSUE, 5).exists())
                    self.assertEqual(github.comments_created, 0)

    def test_continuation_is_issue_neutral_and_separates_direct_predecessor_from_evidence_adc(self):
        issue_number = 128
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _prior, _binding_path, _checkpoint, original_adc, evidence, _pr, _unused_github = _writer_fixture(
                root, issue_number=issue_number,
            )
            evidence = _align_continuation_history(original_adc, evidence, issue_number=issue_number)
            predecessor = PRBinding(
                REPOSITORY, issue_number, original_adc.pointer.comment_id, original_adc.pointer.sha256,
                A, BRANCH, 75, H, current_base_sha40=B,
                execution_epoch_sha256=EPOCH_SHA,
                main_integration_sha256=evidence.sha256,
                main_integration_comment_id=evidence.comment_id,
            ).validate()
            direct_predecessor_body = original_adc.contract.content.decode("utf-8") + "\nSuccessor ADC body\n"
            current_adc, _marker = _current_continuation_adc(
                original_adc, evidence, predecessor, current_adc_id=903,
                direct_predecessor_body=direct_predecessor_body,
                direct_predecessor_comment_id=902,
            )
            pr = {
                "id": evidence.pr_database_id, "number": evidence.pr_number,
                "state": "open", "draft": False, "body": "Implementation\n\nRefs #128\n",
                "base": {"ref": "main", "sha": B, "repo": {"full_name": REPOSITORY}},
                "head": {"ref": BRANCH, "sha": H, "repo": {"full_name": REPOSITORY}},
            }
            github = FakeGitHub(pr=pr, predecessor_body=direct_predecessor_body)
            owner = {"id": 7, "login": "puchinya", "type": "User"}

            def comment_row(comment_id: int, body: str) -> dict:
                return {
                    "id": comment_id, "body": body, "user": owner,
                    "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/{issue_number}",
                    "html_url": f"https://github.com/{REPOSITORY}/issues/{issue_number}#issuecomment-{comment_id}",
                    "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/{comment_id}",
                }

            direct_row = comment_row(902, direct_predecessor_body)
            evidence_source_row = comment_row(900, original_adc.contract.content.decode("utf-8"))
            reads = []

            def direct_record(_github, _issue_number, comment_id):
                reads.append(comment_id)
                return ({902: direct_row, 900: evidence_source_row}[comment_id], 12)

            with (
                patch("p_ases.main_integration.verify_adc", return_value=current_adc),
                patch("p_ases.main_integration._direct_list_direct_record", side_effect=direct_record),
                patch("p_ases.main_integration._find_binding_by_digest", return_value=predecessor),
                patch("p_ases.main_integration._read_evidence_comment", return_value=evidence),
                patch("p_ases.main_integration.validate_main_integration_history", return_value=evidence),
                patch("p_ases.main_integration.read_current_epoch", return_value=_epoch(issue_number)),
                patch("p_ases.main_integration.verify_remote_repository"),
                patch("p_ases.main_integration.remote_branch_sha", side_effect=lambda _root, ref: B if ref == "main" else H),
                patch("p_ases.main_integration.head_sha40", return_value=H),
                patch("p_ases.main_integration.current_branch", return_value=BRANCH),
                patch("p_ases.main_integration.worktree_clean", return_value=True),
                patch("p_ases.main_integration._first_parent_descendant_paths",
                      return_value=((H,), ("runtime/p_ases/main_integration.py",))),
                patch("p_ases.main_integration._path_set", return_value=("runtime/p_ases/main_integration.py",)),
            ):
                from p_ases.main_integration import _validate_continuation_context
                resolved = _validate_continuation_context(
                    root, github, repository=REPOSITORY, issue_number=issue_number,
                    execution_epoch=_epoch(issue_number), current_adc=current_adc, current_pr=pr,
                )

            self.assertEqual(resolved.evidence, evidence)
            self.assertEqual(resolved.predecessor_binding, predecessor)
            self.assertEqual(reads, [902, 900])
            self.assertEqual(github.comments_created, 0)

    def test_evidence_comment_round_trips_canonical_payload(self):
        evidence = _evidence()
        parsed = MainIntegrationEvidence.from_comment(evidence.to_comment(), comment_id=901)
        self.assertEqual(parsed, evidence)
        self.assertEqual(parsed.sha256, evidence.sha256)
        self.assertTrue(evidence.to_comment().startswith(EVIDENCE_PREFIX))

    def test_evidence_comment_rejects_noncanonical_or_unknown_payload(self):
        evidence = _evidence()
        comment = evidence.to_comment()
        with self.assertRaises(MainIntegrationError):
            MainIntegrationEvidence.from_comment(comment.replace(",", ", ", 1), comment_id=901)
        value = evidence.payload() | {"unexpected": True}
        malformed = EVIDENCE_PREFIX + _canonical(value).decode() + "\n-->"
        with self.assertRaises(MainIntegrationError):
            MainIntegrationEvidence.from_comment(malformed, comment_id=901)

    def test_prbinding_v5_requires_epoch_and_exactly_one_typed_current_base_proof(self):
        binding = PRBinding(
            REPOSITORY, ISSUE, 900, ADC_SHA, A, BRANCH, 75, H,
            current_base_sha40=B, execution_epoch_sha256=EPOCH_SHA,
            main_integration_sha256="9" * 64,
        ).validate()
        self.assertEqual(binding.payload()["schema"], "PASES_PR_BINDING_V5")
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "pr-binding.json"
            write_pr_binding(path, binding)
            self.assertEqual(path.read_bytes(), binding.to_bytes())
        with self.assertRaises(ValueError):
            PRBinding(
                REPOSITORY, ISSUE, 900, ADC_SHA, A, BRANCH, 75, H,
                current_base_sha40=B, main_integration_sha256="9" * 64,
            ).validate()
        with self.assertRaises(ValueError):
            PRBinding(
                REPOSITORY, ISSUE, 900, ADC_SHA, A, BRANCH, 75, H,
                current_base_sha40=B, execution_epoch_sha256=EPOCH_SHA,
                current_base_advance_sha256="a" * 64, main_integration_sha256="9" * 64,
            ).validate()

    def test_exact_a_to_b_marker_and_path_sets_validate_read_only(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            prior_binding_adc_body = "approved ADC pinned by the prior Binding"
            predecessor_body = "approved direct predecessor of the current ADC"
            prior = _prior_binding(prior_binding_adc_body)
            path = _pr_binding_version_path(root, ISSUE, 1)
            path.parent.mkdir(parents=True)
            write_pr_binding(path, prior)
            allowed = tuple(sorted((
                "runtime/p_ases/main_integration.py", "runtime/p_ases/cli.py",
                "runtime/p_ases/work.py", "runtime/p_ases/checkpoint.py",
                "runtime/p_ases/delivery.py",
            )))
            verified = _verified_adc(
                prior, predecessor_body, allowed, predecessor_comment_id=850,
            )
            pr = {
                "id": 5315430905, "number": 75, "state": "open", "draft": False,
                "body": "Implementation\n\nRefs #71\n",
                "base": {"ref": "main", "sha": B, "repo": {"full_name": REPOSITORY}},
                "head": {"ref": BRANCH, "sha": H, "repo": {"full_name": REPOSITORY}},
            }
            github = FakeGitHub(pr=pr, predecessor_body=predecessor_body)
            path_map = {
                (A, B): _paths("upstream", 103),
                (P, M): _paths("integrated", 109),
                (A, M): _paths("frozen-to-merge", 206),
                (B, M): _paths("current-to-merge", 157),
                (M, H): tuple(sorted(allowed)),
                (P, H): tuple(sorted(allowed)),
                (A, H): _paths("final-frozen", 211),
                (B, H): _paths("final-pr", 162),
            }
            with (
                patch("p_ases.main_integration.verify_remote_repository"),
                patch("p_ases.main_integration.verify_adc", return_value=verified),
                patch("p_ases.main_integration.read_current_epoch", return_value=_epoch()),
                patch("p_ases.main_integration.commit_parents_sha40",
                      side_effect=lambda _root, commit: (P, B) if commit == M else (P,)),
                patch("p_ases.main_integration._tree_sha40", return_value=TREE),
                patch("p_ases.main_integration._path_set", side_effect=lambda _root, left, right: path_map[(left, right)]),
                patch("p_ases.main_integration._post_start_path_set",
                      side_effect=lambda _root, left, right: path_map[(left, right)]),
                patch("p_ases.main_integration.remote_branch_sha", side_effect=lambda _root, ref: H if ref == BRANCH else B),
                patch("p_ases.main_integration.current_branch", return_value=BRANCH),
                patch("p_ases.main_integration.head_sha40", return_value=H),
                patch("p_ases.main_integration.worktree_clean", return_value=True),
                patch("p_ases.main_integration.is_ancestor", return_value=True),
                patch("p_ases.main_integration.run_git",
                      side_effect=lambda _root, *args: H if args[0] == "rev-list" else "blob"),
            ):
                payload, checked_adc, live_pr = _build_expected_payload(
                    root, github, REPOSITORY, ISSUE, _epoch(), prior, pr,
                )
                self.assertEqual(payload["merge_head_sha40"], M)
                self.assertEqual(payload["new_effective_base_sha40"], B)
                self.assertEqual(payload["integrated_result_paths_count"], 109)
                self.assertEqual(payload["upstream_paths_count"], 103)
                self.assertEqual(checked_adc, verified)
                self.assertEqual(live_pr["head"]["sha"], H)
                self.assertEqual(github.comments_created, 0)

                review_subject = UserReviewSubject(
                    VerificationSubject(
                        REPOSITORY, ISSUE, 75, verified.pointer.comment_id,
                        verified.pointer.sha256, "b" * 64, H,
                    ),
                    "c" * 64,
                ).validate()
                active_session = UserReviewSession(
                    review_subject, "2026-12-04T00:00:00Z",
                ).validate()
                write_review_session(review_session_path(root, active_session), active_session)
                with self.assertRaisesRegex(MainIntegrationError, "active User Review session"):
                    _build_expected_payload(
                        root, github, REPOSITORY, ISSUE, _epoch(), prior, pr,
                        require_writer_phase=True,
                    )
                self.assertEqual(github.comments_created, 0)

                wrong_prior = __import__("dataclasses").replace(prior, pr_head_sha40="f" * 40).validate()
                with self.assertRaisesRegex(
                    MainIntegrationError, "does not authorize this exact epoch and prior PRBinding",
                ):
                    _build_expected_payload(root, github, REPOSITORY, ISSUE, _epoch(), wrong_prior, pr)
                self.assertEqual(github.issue_comment_reads, [])
                self.assertEqual(github.comments_created, 0)

    def test_wrong_merge_parent_order_blocks_before_any_github_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            prior = _prior_binding()
            binding_path = _pr_binding_version_path(root, ISSUE, 1)
            binding_path.parent.mkdir(parents=True)
            write_pr_binding(binding_path, prior)
            checkpoint = WorkCheckpoint(
                None, P, True, "pr", tuple(sorted((
                    ("execution-epoch", EPOCH_SHA), ("pr-binding", prior.sha256),
                ))), 1, execution_epoch_sha256=EPOCH_SHA,
            ).validate()
            write_checkpoint(checkpoint_path(root, ISSUE, 1), checkpoint)
            github = FakeGitHub(pr={}, predecessor_body="approved predecessor ADC")
            verified = _verified_adc(
                prior, "approved predecessor ADC", ("runtime/p_ases/main_integration.py",),
            )
            with patch("p_ases.work._read_pr_binding_history_for_main_integration_writer",
                       return_value=[(binding_path, prior)]), \
                 patch("p_ases.main_integration.verify_adc", return_value=verified), \
                 patch("p_ases.main_integration._build_expected_payload", side_effect=MainIntegrationError("wrong ordered parents")):
                with self.assertRaisesRegex(MainIntegrationError, "wrong ordered parents"):
                    ensure_main_integration(
                        root, github, repository=REPOSITORY, issue_number=ISSUE,
                        execution_epoch=_epoch(), current_pr={},
                    )
            self.assertEqual(github.comments_created, 0)

    def test_current_adc_marker_rejects_duplicate_markers_and_wrong_allowlist_digest(self):
        prior = _prior_binding()
        predecessor = "approved predecessor ADC"
        allowed = ("runtime/p_ases/main_integration.py",)
        verified = _verified_adc(prior, predecessor, allowed)
        _marker_value, _digest = _auth_marker(verified)
        duplicated = SimpleNamespace(
            contract=FakeContract(verified.contract.content * 2, verified.contract._artifact_impact),
        )
        with self.assertRaisesRegex(MainIntegrationError, "exactly one"):
            _auth_marker(duplicated)
        marker = _marker(prior, allowed, predecessor)
        marker["authorized_edit_paths_sha256"] = "0" * 64
        with self.assertRaisesRegex(MainIntegrationError, "allowlist"):
            from p_ases.main_integration import _authorized_edit_paths
            _authorized_edit_paths(verified, marker)

    def test_evidence_candidate_scan_requires_exact_schema_framing(self):
        adc_body = f"Approved ADC prose mentions {EVIDENCE_SCHEMA} as the evidence schema."
        adc_row = {"id": 900, "body": adc_body}
        evidence_row = {"id": 901, "body": EVIDENCE_PREFIX + "{}\n-->"}
        with patch("p_ases.main_integration._list_comments",
                   return_value=({"comments": 2}, [adc_row, evidence_row])):
            self.assertEqual(_matching_evidence_comments(SimpleNamespace(), ISSUE), (evidence_row,))
            self.assertEqual(_comment_candidates(SimpleNamespace(), ISSUE), (evidence_row,))

    def test_duplicate_evidence_comments_fail_closed(self):
        row = {"id": 901, "body": _evidence().to_comment()}
        github = FakeGitHub(pr={}, predecessor_body="none")
        with patch("p_ases.main_integration._matching_evidence_comments", return_value=(row, row)):
            with self.assertRaisesRegex(MainIntegrationError, "exactly one"):
                _read_evidence_comment(github, ISSUE)
        self.assertEqual(github.comments_created, 0)

    def test_v5_binding_successor_must_directly_name_the_authorized_v4_predecessor(self):
        proof = _evidence()
        old = _prior_binding("approved predecessor ADC")
        proof = __import__("dataclasses").replace(
            proof, prior_pr_binding_sha256=old.sha256, prior_pr_binding_head_sha40=old.pr_head_sha40,
        ).validate()
        new = PRBinding(
            old.repository, old.issue_number, 900, ADC_SHA, A, BRANCH, 75, H,
            current_base_sha40=B, execution_epoch_sha256=EPOCH_SHA,
            main_integration_sha256=proof.sha256,
        ).validate()
        with patch("p_ases.current_epoch.read_current_epoch", return_value=_epoch()), \
             patch("p_ases.main_integration.validate_main_integration_history", return_value=proof):
            _verify_pr_binding_successor(
                SimpleNamespace(), ISSUE, old, new, allow_historical_adc_target=True,
                repository_root=Path("."),
            )
            wrong_proof = __import__("dataclasses").replace(
                proof, prior_pr_binding_sha256="0" * 64,
            ).validate()
            wrong_new = __import__("dataclasses").replace(
                new, main_integration_sha256=wrong_proof.sha256,
            ).validate()
            with patch("p_ases.main_integration.validate_main_integration_history", return_value=wrong_proof):
                with self.assertRaisesRegex(Exception, "directly succeed"):
                    _verify_pr_binding_successor(
                        SimpleNamespace(), ISSUE, old, wrong_new, allow_historical_adc_target=True,
                        repository_root=Path("."),
                    )

    def test_v6_binding_successor_must_name_the_exact_prior_integration_edge(self):
        import dataclasses

        proof_ab = _evidence()
        old_v6 = PRBinding(
            REPOSITORY, ISSUE, 900, ADC_SHA, A, BRANCH, 75, H,
            current_base_sha40=B, execution_epoch_sha256=EPOCH_SHA,
            main_integration_sha256=proof_ab.sha256, main_integration_comment_id=901,
        ).validate()
        proof_bc = dataclasses.replace(
            proof_ab,
            old_effective_base_sha40=B,
            new_effective_base_sha40="9" * 40,
            prior_pr_binding_sha256=old_v6.sha256,
            prior_pr_binding_head_sha40=old_v6.pr_head_sha40,
            operation_id="a" * 64,
            predecessor_main_integration_comment_id=901,
            predecessor_main_integration_sha256=proof_ab.sha256,
            comment_id=902,
        ).validate()
        new_v6 = PRBinding(
            REPOSITORY, ISSUE, 902, "3" * 64, A, BRANCH, 75, H,
            current_base_sha40=proof_bc.new_effective_base_sha40,
            execution_epoch_sha256=EPOCH_SHA,
            main_integration_sha256=proof_bc.sha256, main_integration_comment_id=902,
        ).validate()
        with patch("p_ases.current_epoch.read_current_epoch", return_value=_epoch()), \
             patch("p_ases.main_integration.validate_main_integration_history", return_value=proof_bc):
            _verify_pr_binding_successor(
                SimpleNamespace(), ISSUE, old_v6, new_v6, allow_historical_adc_target=True,
                repository_root=Path("."),
            )
            wrong = dataclasses.replace(proof_bc, predecessor_main_integration_sha256="0" * 64).validate()
            wrong_v6 = dataclasses.replace(new_v6, main_integration_sha256=wrong.sha256).validate()
            with patch("p_ases.main_integration.validate_main_integration_history", return_value=wrong):
                with self.assertRaisesRegex(Exception, "directly succeed the exact prior V6 Binding"):
                    _verify_pr_binding_successor(
                        SimpleNamespace(), ISSUE, old_v6, wrong_v6, allow_historical_adc_target=True,
                        repository_root=Path("."),
                    )

    def test_resolver_and_history_reader_accept_current_adc_successor_of_historical_proof(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            prior, _binding_path, _checkpoint_file, original_adc, evidence, pr, github = _writer_fixture(root)
            current_adc = SimpleNamespace(
                pointer=SimpleNamespace(comment_id=901, sha256="d" * 64, state="approved"),
                contract=original_adc.contract,
            )
            historical_binding = PRBinding(
                REPOSITORY, ISSUE, original_adc.pointer.comment_id, original_adc.pointer.sha256,
                A, BRANCH, 75, H, current_base_sha40=B,
                execution_epoch_sha256=EPOCH_SHA,
                main_integration_sha256=evidence.sha256,
                main_integration_comment_id=evidence.comment_id,
            ).validate()
            current_binding = PRBinding(
                REPOSITORY, ISSUE, current_adc.pointer.comment_id, current_adc.pointer.sha256,
                A, BRANCH, 75, H, current_base_sha40=B,
                execution_epoch_sha256=EPOCH_SHA,
                main_integration_sha256=evidence.sha256,
                main_integration_comment_id=evidence.comment_id,
            ).validate()
            later_head = "9" * 40
            later_head_binding = __import__("dataclasses").replace(
                current_binding, pr_head_sha40=later_head,
            ).validate()
            write_pr_binding(_pr_binding_version_path(root, ISSUE, 2), historical_binding)
            write_pr_binding(_pr_binding_version_path(root, ISSUE, 3), current_binding)
            write_pr_binding(_pr_binding_version_path(root, ISSUE, 4), later_head_binding)
            pr["head"]["sha"] = later_head

            with (
                patch("p_ases.current_epoch.read_current_epoch", return_value=_epoch()),
                patch("p_ases.main_integration.validate_main_integration_history", return_value=evidence),
                patch("p_ases.main_integration.verify_adc", return_value=current_adc),
                patch("p_ases.main_integration.verify_remote_repository"),
                patch("p_ases.main_integration.remote_branch_sha",
                      side_effect=lambda _root, ref: B if ref == "main" else later_head),
                patch("p_ases.main_integration.head_sha40", return_value=later_head),
                patch("p_ases.main_integration.current_branch", return_value=BRANCH),
                patch("p_ases.main_integration.worktree_clean", return_value=True),
                patch("p_ases.main_integration.is_ancestor", return_value=True),
                patch("p_ases.work.is_ancestor", return_value=True),
            ):
                rows = read_pr_binding_history(root, ISSUE, github=github)
                resolved = resolve_main_integration(
                    root, github, repository=REPOSITORY, issue_number=ISSUE,
                    execution_epoch=_epoch(), pr_binding=later_head_binding,
                )

            self.assertEqual([item for _path, item in rows],
                             [prior, historical_binding, current_binding, later_head_binding])
            self.assertEqual(resolved, evidence)
            stale_adc = SimpleNamespace(
                pointer=SimpleNamespace(comment_id=original_adc.pointer.comment_id,
                                         sha256=original_adc.pointer.sha256, state="approved"),
                contract=original_adc.contract,
            )
            with patch("p_ases.main_integration.validate_main_integration_history", return_value=evidence),                  patch("p_ases.main_integration.verify_adc", return_value=stale_adc):
                with self.assertRaisesRegex(MainIntegrationError, "current approved ADC"):
                    resolve_main_integration(
                        root, github, repository=REPOSITORY, issue_number=ISSUE,
                        execution_epoch=_epoch(), pr_binding=later_head_binding,
                    )
            unapproved_adc = SimpleNamespace(
                pointer=SimpleNamespace(comment_id=current_adc.pointer.comment_id,
                                         sha256=current_adc.pointer.sha256, state="draft"),
                contract=current_adc.contract,
            )
            with patch("p_ases.main_integration.validate_main_integration_history", return_value=evidence),                  patch("p_ases.main_integration.verify_adc", return_value=unapproved_adc):
                with self.assertRaisesRegex(MainIntegrationError, "is not approved"):
                    resolve_main_integration(
                        root, github, repository=REPOSITORY, issue_number=ISSUE,
                        execution_epoch=_epoch(), pr_binding=later_head_binding,
                    )

    def test_writer_appends_evidence_binding_and_checkpoint_once_with_readback(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _prior, binding_path, _checkpoint_file, verified, evidence, pr, github = _writer_fixture(root)
            with _writer_stubs(root, verified, evidence, pr):
                result = ensure_main_integration(
                    root, github, repository=REPOSITORY, issue_number=ISSUE,
                    execution_epoch=_epoch(), current_pr=pr,
                )
                self.assertEqual(github.comments_created, 1)
                self.assertEqual(len(github.comments), 1)
                self.assertEqual(MainIntegrationEvidence.from_comment(
                    github.comments[0]["body"], comment_id=901,
                ), result.evidence)
                self.assertEqual(result.binding.main_integration_sha256, result.evidence.sha256)
                self.assertEqual(result.binding.current_base_sha40, B)
                saved_checkpoint = json.loads(result.checkpoint_path.read_text(encoding="utf-8"))
                self.assertEqual(saved_checkpoint["schema"], "PASES_WORK_CHECKPOINT_V3")
                checkpoint_artifacts = {row["name"]: row["sha256"]
                                        for row in saved_checkpoint["artifact_digests"]}
                self.assertEqual(checkpoint_artifacts["main-integration"], result.evidence.sha256)
                self.assertEqual(checkpoint_artifacts["pr-binding"], result.binding.sha256)

                v6_path = root / ".p_ases" / "state" / str(ISSUE) / "pr-binding-000002.json"
                v6_binding = read_pr_binding(v6_path)
                final_checkpoint = read_checkpoint(result.checkpoint_path)
                retry = ensure_main_integration(
                    root, github, repository=REPOSITORY, issue_number=ISSUE,
                    execution_epoch=_epoch(), current_pr=pr,
                )
                self.assertTrue(retry.reused_evidence)
                self.assertTrue(retry.reused_binding)
                self.assertTrue(retry.reused_checkpoint)
                self.assertEqual(github.comments_created, 1)
                self.assertEqual(read_pr_binding(v6_path), v6_binding)
                self.assertEqual(read_checkpoint(result.checkpoint_path), final_checkpoint)

    def test_writer_advances_same_evidence_binding_to_authorized_descendant(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _prior, _binding_path, _checkpoint_file, verified, evidence, pr, github = _writer_fixture(root)
            with _writer_stubs(root, verified, evidence, pr):
                initial = ensure_main_integration(
                    root, github, repository=REPOSITORY, issue_number=ISSUE,
                    execution_epoch=_epoch(), current_pr=pr,
                )

            descendant = "9" * 40
            pr["head"]["sha"] = descendant
            with _writer_stubs(root, verified, evidence, pr, head=descendant):
                advanced = ensure_main_integration(
                    root, github, repository=REPOSITORY, issue_number=ISSUE,
                    execution_epoch=_epoch(), current_pr=pr,
                )

            self.assertEqual(github.comments_created, 1)
            self.assertEqual(advanced.evidence, initial.evidence)
            self.assertTrue(advanced.reused_evidence)
            self.assertFalse(advanced.reused_binding)
            self.assertFalse(advanced.reused_checkpoint)
            self.assertEqual(advanced.binding.pr_head_sha40, descendant)
            self.assertEqual(advanced.binding.main_integration_sha256, evidence.sha256)
            self.assertEqual(advanced.binding.main_integration_comment_id, evidence.comment_id)
            self.assertEqual(advanced.checkpoint_path.name, "checkpoint-000041.json")
            checkpoint = read_checkpoint(advanced.checkpoint_path)
            self.assertEqual(checkpoint.current_head_sha40, descendant)
            self.assertEqual(
                dict(checkpoint.artifact_digests)["pr-binding"], advanced.binding.sha256,
            )

    def test_writer_blocks_same_operation_binding_on_payload_or_ancestry_drift(self):
        for case in ("payload", "ancestry"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                _prior, _binding_path, _checkpoint_file, verified, evidence, pr, github = _writer_fixture(root)
                with _writer_stubs(root, verified, evidence, pr):
                    initial = ensure_main_integration(
                        root, github, repository=REPOSITORY, issue_number=ISSUE,
                        execution_epoch=_epoch(), current_pr=pr,
                    )

                descendant = "9" * 40
                pr["head"]["sha"] = descendant
                altered_payload = evidence.payload()
                altered_payload["new_effective_base_sha40"] = "0" * 40
                options = {"head": descendant}
                if case == "payload":
                    options["payload"] = altered_payload
                else:
                    options["ancestor"] = False
                with _writer_stubs(root, verified, evidence, pr, **options):
                    with self.assertRaisesRegex(
                        MainIntegrationError,
                        "existing integration evidence is stale|current PRBinding cannot advance",
                    ):
                        ensure_main_integration(
                            root, github, repository=REPOSITORY, issue_number=ISSUE,
                            execution_epoch=_epoch(), current_pr=pr,
                        )

                bindings = sorted((root / ".p_ases" / "state" / str(ISSUE))
                                  .glob("pr-binding-*.json"))
                self.assertEqual(len(bindings), 2)
                self.assertEqual(read_pr_binding(bindings[-1]), initial.binding)
                checkpoints = sorted((root / ".p_ases" / "state" / str(ISSUE))
                                     .glob("checkpoint-*.json"))
                self.assertEqual(len(checkpoints), 2)
                self.assertEqual(github.comments_created, 1)

    def test_writer_recovers_exact_partial_states_without_repeating_writes(self):
        for boundary in ("evidence", "binding", "checkpoint"):
            with self.subTest(boundary=boundary), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                _prior, _binding_path, _checkpoint_file, verified, evidence, pr, github = _writer_fixture(root)
                writes = {"binding": 0, "checkpoint": 0}
                original_binding_writer = write_pr_binding
                original_checkpoint_writer = write_checkpoint

                def binding_writer(path, binding):
                    writes["binding"] += 1
                    original_binding_writer(path, binding)
                    if boundary == "binding" and writes["binding"] == 1:
                        raise OSError("simulated interruption after PRBinding V6 append")

                def checkpoint_writer(path, checkpoint):
                    writes["checkpoint"] += 1
                    original_checkpoint_writer(path, checkpoint)
                    if boundary == "checkpoint" and writes["checkpoint"] == 1:
                        raise OSError("simulated interruption after WorkCheckpoint V3 append")

                with _writer_stubs(root, verified, evidence, pr), \
                     patch("p_ases.main_integration.write_pr_binding", side_effect=binding_writer), \
                     patch("p_ases.main_integration.write_checkpoint", side_effect=checkpoint_writer):
                    if boundary == "evidence":
                        from p_ases.main_integration import _direct_list_direct
                        original_readback = _direct_list_direct
                        interrupted = [False]

                        def readback_with_one_outage(*args, **kwargs):
                            if not interrupted[0]:
                                interrupted[0] = True
                                raise MainIntegrationError("simulated direct/list/direct readback outage")
                            return original_readback(*args, **kwargs)

                        with patch("p_ases.main_integration._direct_list_direct",
                                   side_effect=readback_with_one_outage):
                            with self.assertRaisesRegex(MainIntegrationError, "readback outage"):
                                ensure_main_integration(
                                    root, github, repository=REPOSITORY, issue_number=ISSUE,
                                    execution_epoch=_epoch(), current_pr=pr,
                                )
                    else:
                        with self.assertRaises(MainIntegrationError):
                            ensure_main_integration(
                                root, github, repository=REPOSITORY, issue_number=ISSUE,
                                execution_epoch=_epoch(), current_pr=pr,
                            )

                    after_failure = (github.comments_created, writes["binding"], writes["checkpoint"])
                    expected_partial = {
                        "evidence": (1, 0, 0),
                        "binding": (1, 1, 0),
                        "checkpoint": (1, 1, 1),
                    }[boundary]
                    self.assertEqual(after_failure, expected_partial)

                    resumed = ensure_main_integration(
                        root, github, repository=REPOSITORY, issue_number=ISSUE,
                        execution_epoch=_epoch(), current_pr=pr,
                    )
                    after_resume = (github.comments_created, writes["binding"], writes["checkpoint"])
                    expected_final = {
                        "evidence": (1, 1, 1),
                        "binding": (1, 1, 1),
                        "checkpoint": (1, 1, 1),
                    }[boundary]
                    self.assertEqual(after_resume, expected_final)
                    self.assertTrue(resumed.reused_evidence)
                    self.assertEqual(resumed.reused_binding, boundary != "evidence")
                    self.assertEqual(resumed.reused_checkpoint, boundary == "checkpoint")

    def test_writer_recovers_lost_post_response_by_exact_evidence_readback(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _prior, _binding_path, _checkpoint_file, verified, evidence, pr, github = _writer_fixture(root)
            github.lose_next_post_response = True
            writes = {"binding": 0, "checkpoint": 0}
            original_binding_writer = write_pr_binding
            original_checkpoint_writer = write_checkpoint

            def binding_writer(path, binding):
                writes["binding"] += 1
                original_binding_writer(path, binding)

            def checkpoint_writer(path, checkpoint):
                writes["checkpoint"] += 1
                original_checkpoint_writer(path, checkpoint)

            with _writer_stubs(root, verified, evidence, pr), \
                 patch("p_ases.main_integration.write_pr_binding", side_effect=binding_writer), \
                 patch("p_ases.main_integration.write_checkpoint", side_effect=checkpoint_writer):
                result = ensure_main_integration(
                    root, github, repository=REPOSITORY, issue_number=ISSUE,
                    execution_epoch=_epoch(), current_pr=pr,
                )
            self.assertTrue(result.reused_evidence)
            self.assertFalse(result.reused_binding)
            self.assertFalse(result.reused_checkpoint)
            self.assertEqual((github.comments_created, writes["binding"], writes["checkpoint"]), (1, 1, 1))

    def test_writer_rejects_competing_evidence_and_stale_checkpoint_before_writes(self):
        for case in ("competing", "duplicate", "stale-checkpoint"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                _prior, _binding_path, checkpoint_file, verified, evidence, pr, github = _writer_fixture(root)
                if case == "competing":
                    competing = __import__("dataclasses").replace(
                        evidence, new_effective_base_sha40="9" * 40,
                    ).validate()
                    github.seed_comment(competing.to_comment())
                elif case == "duplicate":
                    github.seed_comment(evidence.to_comment())
                    github.seed_comment(evidence.to_comment())
                else:
                    stale = WorkCheckpoint(
                        None, P, True, "pr", tuple(sorted((
                            ("execution-epoch", EPOCH_SHA), ("pr-binding", "0" * 64),
                        ))), 39, execution_epoch_sha256=EPOCH_SHA,
                    ).validate()
                    checkpoint_file.unlink()
                    write_checkpoint(checkpoint_file, stale)

                with _writer_stubs(root, verified, evidence, pr):
                    with self.assertRaises(MainIntegrationError):
                        ensure_main_integration(
                            root, github, repository=REPOSITORY, issue_number=ISSUE,
                            execution_epoch=_epoch(), current_pr=pr,
                        )
                self.assertEqual(github.comments_created, 0)
                self.assertEqual(
                    sorted(path.name for path in (root / ".p_ases" / "state" / str(ISSUE))
                           .glob("pr-binding-*.json")),
                    ["pr-binding-000001.json"],
                )
                self.assertFalse((root / ".p_ases" / "state" / str(ISSUE)
                                  / "checkpoint-000040.json").exists())


    def test_post_start_path_set_rejects_git_rename_as_delete_and_add(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)

            def git(*args: str) -> str:
                result = subprocess.run(
                    ["git", "-C", str(root), *args], text=True, capture_output=True, check=True,
                )
                return result.stdout.strip()

            git("init", "-q", "-b", "main")
            git("config", "user.name", "P-ASES Test")
            git("config", "user.email", "pases@example.invalid")
            source = root / "tests" / "test_current_epoch.py"
            source.parent.mkdir(parents=True)
            source.write_text("same approved test content\n", encoding="utf-8")
            git("add", "-A")
            git("commit", "--quiet", "-m", "authorized starting tree")
            base = git("rev-parse", "HEAD")

            git("mv", "tests/test_current_epoch.py", "tests/test_owner_recovery.py")
            git("commit", "--quiet", "-m", "rename an approved path")
            head = git("rev-parse", "HEAD")

            detected_names = git(
                "diff", "--name-only", "--diff-filter=ACDMRTUXB", base, head, "--",
            ).splitlines()
            self.assertEqual(detected_names, ["tests/test_owner_recovery.py"])
            with self.assertRaisesRegex(MainIntegrationError, "deleted or renamed path"):
                _post_start_path_set(root, base, head)

    def test_real_git_a_to_b_to_c_history_resolves_v4_v6_v6_chain(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)

            def git(*args: str) -> str:
                result = subprocess.run(
                    ["git", "-C", str(root), *args], text=True, capture_output=True, check=True,
                )
                return result.stdout.strip()

            git("init", "-q", "-b", "main")
            git("config", "user.name", "P-ASES Test")
            git("config", "user.email", "pases@example.invalid")
            (root / ".gitignore").write_text(".p_ases/\n", encoding="utf-8")
            git("add", ".gitignore")

            def commit_file(name: str, content: str, message: str) -> str:
                (root / name).write_text(content, encoding="utf-8")
                git("add", name)
                git("commit", "--quiet", "-m", message)
                return git("rev-parse", "HEAD")

            frozen = commit_file("origin.txt", "origin\n", "frozen origin A")
            git("checkout", "-q", "-b", BRANCH)
            pre_a = commit_file("pr.txt", "feature A\n", "PR before integration A")
            git("checkout", "-q", "main")
            base_b = commit_file("upstream-b.txt", "base B\n", "effective base B")
            git("checkout", "-q", BRANCH)
            git("merge", "--no-ff", "--no-edit", "main")
            merge_ab = git("rev-parse", "HEAD")
            git("commit", "--allow-empty", "--quiet", "-m", "authorized A to B start")
            start_ab = git("rev-parse", "HEAD")
            git("checkout", "-q", "main")
            base_c = commit_file("upstream-c.txt", "base C\n", "effective base C")
            git("checkout", "-q", BRANCH)
            git("merge", "--no-ff", "--no-edit", "main")
            merge_bc = git("rev-parse", "HEAD")

            epoch_template = _epoch()
            epoch_origin = {**epoch_template.origin, "base_sha40": frozen}
            epoch = ActiveExecutionEpoch(
                epoch_origin, epoch_template.adc_comment_id, epoch_template.adc_sha256,
                epoch_template.applied_comment_id, epoch_template.applied_body_sha256,
            ).validate()
            prior_adc_body = "approved initial ADC predecessor"
            prior_v4 = PRBinding(
                REPOSITORY, ISSUE, 800, hashlib.sha256(prior_adc_body.encode()).hexdigest(),
                frozen, BRANCH, 75, pre_a, execution_epoch_sha256=epoch.sha256,
            ).validate()
            state_directory = root / ".p_ases" / "state" / str(ISSUE)
            state_directory.mkdir(parents=True)
            write_pr_binding(state_directory / "pr-binding-000001.json", prior_v4)

            def make_marker(
                prior: PRBinding, *, old_base: str, new_base: str, merge_pre: str,
                merge_head: str, authorized_start: str, writer_head: str,
                predecessor_adc_id: int, predecessor_adc_body: str,
                predecessor_proof: MainIntegrationEvidence | None, operation_id: str,
                allowed_paths: tuple[str, ...],
            ) -> tuple[dict, SimpleNamespace]:
                upstream = _path_set(root, old_base, new_base)
                integrated = _path_set(root, merge_pre, merge_head)
                frozen_to_merge = _path_set(root, frozen, merge_head)
                current_to_merge = _path_set(root, new_base, merge_head)
                final_frozen = _path_set(root, frozen, writer_head)
                final_pr = _path_set(root, new_base, writer_head)
                marker = _marker(
                    prior, allowed_paths, predecessor_adc_body,
                    predecessor_comment_id=predecessor_adc_id,
                )
                marker.update({
                    "authorized_start_pr_head_sha40": authorized_start,
                    "current_pr_base_to_merge_paths_count": len(current_to_merge),
                    "current_pr_base_to_merge_paths_sha256": _path_digest(current_to_merge),
                    "expected_final_frozen_base_paths_count": len(final_frozen),
                    "expected_final_frozen_base_paths_sha256": _path_digest(final_frozen),
                    "expected_final_pr_base_paths_count": len(final_pr),
                    "expected_final_pr_base_paths_sha256": _path_digest(final_pr),
                    "frozen_base_sha40": frozen,
                    "frozen_base_to_merge_paths_count": len(frozen_to_merge),
                    "frozen_base_to_merge_paths_sha256": _path_digest(frozen_to_merge),
                    "integrated_result_paths_count": len(integrated),
                    "integrated_result_paths_sha256": _path_digest(integrated),
                    "merge_head_sha40": merge_head,
                    "merge_pre_head_sha40": merge_pre,
                    "merge_tree_sha40": _tree_sha40(root, merge_head),
                    "new_effective_base_sha40": new_base,
                    "old_effective_base_sha40": old_base,
                    "operation_id": operation_id,
                    "ordered_merge_parents_sha40": list(commit_parents_sha40(root, merge_head)),
                    "predecessor_main_integration_comment_id": (
                        None if predecessor_proof is None else predecessor_proof.comment_id
                    ),
                    "predecessor_main_integration_sha256": (
                        None if predecessor_proof is None else predecessor_proof.sha256
                    ),
                    "prior_pr_binding_head_sha40": prior.pr_head_sha40,
                    "prior_pr_binding_sha256": prior.sha256,
                    "upstream_paths_count": len(upstream),
                    "upstream_paths_sha256": _path_digest(upstream),
                })
                content = f"<!-- {AUTH_SCHEMA}\n{_canonical(marker).decode()}\n-->\n".encode()
                pointer_sha = hashlib.sha256(content).hexdigest()
                section = "\n".join((
                    f"- Exact post-HEAD edit target paths ({len(allowed_paths)}):",
                    *(f"  - `{path}`" for path in allowed_paths),
                ))
                verified = SimpleNamespace(
                    pointer=SimpleNamespace(comment_id=predecessor_adc_id + 100,
                                             sha256=pointer_sha, state="approved"),
                    contract=FakeContract(content, section),
                )
                return marker, verified

            allowed_ab = ("runtime/p_ases/main_integration.py",)
            marker_ab, adc_ab = make_marker(
                prior_v4, old_base=frozen, new_base=base_b, merge_pre=pre_a,
                merge_head=merge_ab, authorized_start=start_ab, writer_head=start_ab,
                predecessor_adc_id=800, predecessor_adc_body=prior_adc_body,
                predecessor_proof=None, operation_id="1" * 64, allowed_paths=allowed_ab,
            )

            def make_evidence(marker: dict, adc: SimpleNamespace, prior: PRBinding,
                              comment_id: int) -> MainIntegrationEvidence:
                old_base = marker["old_effective_base_sha40"]
                new_base = marker["new_effective_base_sha40"]
                upstream = _path_set(root, old_base, new_base)
                integrated = _path_set(root, marker["merge_pre_head_sha40"], marker["merge_head_sha40"])
                return MainIntegrationEvidence(
                    repository_full_name=REPOSITORY, repository_id=1401910271,
                    issue_number=ISSUE, execution_epoch_id=epoch.epoch_id,
                    execution_epoch_sha256=epoch.sha256, base_ref="main",
                    frozen_base_sha40=frozen, old_effective_base_sha40=old_base,
                    new_effective_base_sha40=new_base, pr_number=75, pr_database_id=5315430905,
                    branch_ref=BRANCH, prior_pr_binding_sha256=prior.sha256,
                    prior_pr_binding_head_sha40=prior.pr_head_sha40,
                    merge_pre_head_sha40=marker["merge_pre_head_sha40"],
                    merge_head_sha40=marker["merge_head_sha40"],
                    merge_tree_sha40=marker["merge_tree_sha40"],
                    ordered_merge_parents_sha40=tuple(marker["ordered_merge_parents_sha40"]),
                    upstream_paths=upstream, upstream_paths_count=len(upstream),
                    upstream_paths_sha256=_path_digest(upstream),
                    integrated_result_paths=integrated, integrated_result_paths_count=len(integrated),
                    integrated_result_paths_sha256=_path_digest(integrated),
                    adc_comment_id=adc.pointer.comment_id, adc_sha256=adc.pointer.sha256,
                    marker_sha256=hashlib.sha256(_canonical(marker)).hexdigest(),
                    comment_id=comment_id, operation_id=marker["operation_id"],
                    predecessor_main_integration_comment_id=marker["predecessor_main_integration_comment_id"],
                    predecessor_main_integration_sha256=marker["predecessor_main_integration_sha256"],
                ).validate()

            proof_ab = make_evidence(marker_ab, adc_ab, prior_v4, 901)
            binding_ab = PRBinding(
                REPOSITORY, ISSUE, adc_ab.pointer.comment_id, adc_ab.pointer.sha256,
                frozen, BRANCH, 75, start_ab, current_base_sha40=base_b,
                execution_epoch_sha256=epoch.sha256, main_integration_sha256=proof_ab.sha256,
                main_integration_comment_id=proof_ab.comment_id,
            ).validate()
            write_pr_binding(state_directory / "pr-binding-000002.json", binding_ab)

            allowed_bc = _path_set(root, start_ab, merge_bc)
            marker_bc, adc_bc = make_marker(
                binding_ab, old_base=base_b, new_base=base_c, merge_pre=start_ab,
                merge_head=merge_bc, authorized_start=start_ab, writer_head=merge_bc,
                predecessor_adc_id=adc_ab.pointer.comment_id, predecessor_adc_body=adc_ab.contract.content.decode(),
                predecessor_proof=proof_ab, operation_id="2" * 64, allowed_paths=allowed_bc,
            )
            proof_bc = make_evidence(marker_bc, adc_bc, binding_ab, 902)
            binding_bc = PRBinding(
                REPOSITORY, ISSUE, adc_bc.pointer.comment_id, adc_bc.pointer.sha256,
                frozen, BRANCH, 75, merge_bc, current_base_sha40=base_c,
                execution_epoch_sha256=epoch.sha256, main_integration_sha256=proof_bc.sha256,
                main_integration_comment_id=proof_bc.comment_id,
            ).validate()
            write_pr_binding(state_directory / "pr-binding-000003.json", binding_bc)

            def comment_row(identifier: int, body: str) -> dict:
                timestamp = f"2026-12-04T00:00:{identifier % 60:02d}Z"
                return {
                    "id": identifier, "body": body, "created_at": timestamp, "updated_at": timestamp,
                    "user": {"id": 7, "login": "owner", "type": "User"},
                    "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/{ISSUE}",
                    "html_url": f"https://github.com/{REPOSITORY}/issues/{ISSUE}#issuecomment-{identifier}",
                    "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/{identifier}",
                }

            rows = [
                comment_row(adc_ab.pointer.comment_id, adc_ab.contract.content.decode()),
                comment_row(proof_ab.comment_id, proof_ab.to_comment()),
                comment_row(proof_bc.comment_id, proof_bc.to_comment()),
            ]

            historical_adc_ids = {adc_ab.pointer.comment_id, adc_bc.pointer.comment_id}

            class HistoryGitHub:
                repo = REPOSITORY
                historical_adc_read_attempts = 0
                comment_posts = 0
                live_pr = {
                    "id": 5315430905, "number": 75, "state": "open", "draft": False,
                    "title": "Issue #71 integration",
                    "body": "Implementation\n\nRefs #71\n",
                    "base": {"ref": "main", "sha": base_c, "repo": {"full_name": REPOSITORY}},
                    "head": {"ref": BRANCH, "sha": merge_bc, "repo": {"full_name": REPOSITORY}},
                }

                def issue(self, number: int):
                    return {
                        "number": number, "state": "open", "comments": len(rows), "body": "contract",
                        "sub_issues_summary": {"total": 0}, "labels": [{"name": "kind:single"}, {"name": "phase:verification"}],
                    }

                def repository_metadata(self):
                    return {"full_name": REPOSITORY, "id": 1401910271}

                def issue_comments(self, number: int):
                    return list(rows)

                def issue_comment(self, number: int, comment_id: int):
                    if comment_id in historical_adc_ids:
                        type(self).historical_adc_read_attempts += 1
                        raise AssertionError("historical ADC bodies must not be read")
                    return next((row for row in rows if row["id"] == comment_id), None)

                def pull_request(self, number: int):
                    return dict(self.live_pr)

                def pull_requests_for_refs(self, *, base_ref: str, head_ref: str):
                    if base_ref != "main" or head_ref != BRANCH:
                        return []
                    return [dict(self.live_pr)]

                def create_issue_comment(self, issue_number: int, body: str):
                    type(self).comment_posts += 1
                    raise AssertionError("ADC successor must reuse immutable integration evidence")

            with tempfile.TemporaryDirectory() as pre_bc_temporary:
                pre_bc_root = Path(pre_bc_temporary)
                shutil.copytree(root, pre_bc_root, dirs_exist_ok=True)
                (pre_bc_root / ".p_ases" / "state" / str(ISSUE) / "pr-binding-000003.json").unlink()
                checkpoint = WorkCheckpoint(
                    None, start_ab, True, "pr",
                    tuple(sorted((
                        ("execution-epoch", epoch.sha256),
                        ("main-integration", proof_ab.sha256),
                        ("pr-binding", binding_ab.sha256),
                    ))),
                    1, execution_epoch_sha256=epoch.sha256,
                ).validate()
                write_checkpoint(checkpoint_path(pre_bc_root, ISSUE, 1), checkpoint)
                with (
                    patch("p_ases.current_epoch.read_current_epoch", return_value=epoch),
                    patch("p_ases.main_integration.read_current_epoch", return_value=epoch),
                    patch("p_ases.main_integration.verify_adc", return_value=adc_bc),
                    patch("p_ases.main_integration.verify_remote_repository"),
                    patch("p_ases.main_integration.remote_branch_sha",
                          side_effect=lambda _root, ref: base_c if ref == "main" else merge_bc),
                ):
                    from p_ases.work import read_pr_binding_history

                    historical_rows = read_pr_binding_history(pre_bc_root, ISSUE, github=HistoryGitHub())
                    from p_ases.work import _read_pr_binding_history
                    with patch("p_ases.current_epoch.read_current_epoch",
                               side_effect=AssertionError("history must reuse the validated epoch")):
                        projected_rows = _read_pr_binding_history(
                            pre_bc_root, ISSUE, github=HistoryGitHub(), resolve_latest=False,
                            execution_epoch=epoch,
                        )
                        self.assertEqual(projected_rows, historical_rows)
                        with self.assertRaises(WorkError):
                            _read_pr_binding_history(
                                pre_bc_root, ISSUE, github=HistoryGitHub(), resolve_latest=False,
                                execution_epoch=_epoch(),
                            )
                    payload_bc, _checked_adc, _checked_pr = _build_expected_payload(
                        pre_bc_root, HistoryGitHub(), REPOSITORY, ISSUE, epoch,
                        binding_ab, HistoryGitHub.live_pr, require_writer_phase=True,
                    )
                    marker_bc, marker_bc_sha = _auth_marker(adc_bc)
                    wrong_predecessor_marker = dict(marker_bc)
                    wrong_predecessor_marker["predecessor_adc_comment_id"] += 1
                    with patch("p_ases.main_integration._auth_marker",
                               return_value=(wrong_predecessor_marker, marker_bc_sha)):
                        with self.assertRaisesRegex(
                            MainIntegrationError, "predecessor reference differs from its predecessor evidence",
                        ):
                            _build_expected_payload(
                                pre_bc_root, HistoryGitHub(), REPOSITORY, ISSUE, epoch,
                                binding_ab, HistoryGitHub.live_pr, require_writer_phase=True,
                            )
                    self.assertEqual(payload_bc, proof_bc.payload(), {
                        key: (payload_bc.get(key), proof_bc.payload().get(key))
                        for key in sorted(set(payload_bc) | set(proof_bc.payload()))
                        if payload_bc.get(key) != proof_bc.payload().get(key)
                    })
                    result_bc = ensure_main_integration(
                        pre_bc_root, HistoryGitHub(), repository=REPOSITORY,
                        issue_number=ISSUE, execution_epoch=epoch,
                        current_pr=HistoryGitHub.live_pr,
                    )

                # A later approved ADC keeps the immutable A-to-B evidence under X,
                # then bridges the latest Binding to Y through the writer-only history path.
                def adc_with_marker(marker: dict, comment_id: int):
                    content = (
                        b"# approved ADC successor\n"
                        + f"<!-- {AUTH_SCHEMA}\n".encode()
                        + _canonical(marker) + b"\n-->\n"
                    )
                    return SimpleNamespace(
                        pointer=SimpleNamespace(
                            comment_id=comment_id, sha256=hashlib.sha256(content).hexdigest(),
                            byte_length=len(content), state="approved",
                        ),
                        contract=FakeContract(content, adc_bc.contract._artifact_impact),
                    )

                adc_y = adc_with_marker(marker_bc, adc_bc.pointer.comment_id + 1)
                wrong_operation_marker = dict(marker_bc)
                wrong_operation_marker["operation_id"] = "3" * 64
                adc_wrong_operation = adc_with_marker(
                    wrong_operation_marker, adc_y.pointer.comment_id + 1,
                )
                stale_payload_marker = dict(marker_bc)
                stale_payload_marker["predecessor_adc_comment_id"] += 1
                adc_stale_payload = adc_with_marker(
                    stale_payload_marker, adc_y.pointer.comment_id + 2,
                )
                with tempfile.TemporaryDirectory() as adc_successor_temporary:
                    for name, advance_head in (("same-head", False), ("later-head", True)):
                        successor_root = Path(adc_successor_temporary) / name
                        shutil.copytree(pre_bc_root, successor_root)
                        target_head = merge_bc
                        if advance_head:
                            subprocess.run(
                                ["git", "-C", str(successor_root), "commit", "--allow-empty",
                                 "--quiet", "-m", "authorized descendant after ADC successor"],
                                text=True, capture_output=True, check=True,
                            )
                            target_head = subprocess.run(
                                ["git", "-C", str(successor_root), "rev-parse", "HEAD"],
                                text=True, capture_output=True, check=True,
                            ).stdout.strip()
                        HistoryGitHub.live_pr["head"]["sha"] = target_head
                        posts_before = HistoryGitHub.comment_posts
                        with (
                            patch("p_ases.current_epoch.read_current_epoch", return_value=epoch),
                            patch("p_ases.main_integration.read_current_epoch", return_value=epoch),
                            patch("p_ases.main_integration.verify_adc", return_value=adc_y),
                            patch("p_ases.main_integration.verify_remote_repository"),
                            patch("p_ases.main_integration.remote_branch_sha",
                                  side_effect=lambda _root, ref: base_c if ref == "main" else target_head),
                            patch("p_ases.work.remote_branch_sha",
                                  side_effect=lambda _root, ref: base_c if ref == "main" else target_head),
                        ):
                            with self.assertRaises(WorkError):
                                read_pr_binding_history(
                                    successor_root, ISSUE, github=HistoryGitHub(),
                                )
                            self.assertEqual(HistoryGitHub.comment_posts, posts_before)
                            ensured = ensure_epoch_pull_request(
                                successor_root, HistoryGitHub(), repository=REPOSITORY,
                                issue_number=ISSUE, execution_epoch=epoch,
                                branch_ref=BRANCH, base_ref="main",
                                title="Issue #71 integration",
                                body="Implementation\n\nRefs #71\n",
                            )
                            current_rows = read_pr_binding_history(
                                successor_root, ISSUE, github=HistoryGitHub(),
                            )
                        self.assertEqual(ensured.binding.adc_comment_id, adc_y.pointer.comment_id)
                        self.assertEqual(ensured.binding.adc_sha256, adc_y.pointer.sha256)
                        self.assertEqual(ensured.binding.pr_head_sha40, target_head)
                        self.assertEqual(ensured.binding.main_integration_sha256, proof_bc.sha256)
                        self.assertEqual(current_rows[-1][1], ensured.binding)
                        self.assertEqual(len(rows), 3, "ADC successor must not publish duplicate integration evidence")
                        self.assertEqual(HistoryGitHub.comment_posts, posts_before)

                        # Exercise the already-bound same-evidence forward writer with
                        # real Git ancestry and the ADC allowlist, without stubbing the
                        # payload builder, history resolver, or is_ancestor.
                        subprocess.run(
                            ["git", "-C", str(successor_root), "commit", "--allow-empty",
                             "--quiet", "-m", "authorized same-evidence descendant"],
                            text=True, capture_output=True, check=True,
                        )
                        forward_head = subprocess.run(
                            ["git", "-C", str(successor_root), "rev-parse", "HEAD"],
                            text=True, capture_output=True, check=True,
                        ).stdout.strip()
                        HistoryGitHub.live_pr["head"]["sha"] = forward_head
                        with (
                            patch("p_ases.current_epoch.read_current_epoch", return_value=epoch),
                            patch("p_ases.main_integration.read_current_epoch", return_value=epoch),
                            patch("p_ases.main_integration.verify_adc", return_value=adc_y),
                            patch("p_ases.main_integration.verify_remote_repository"),
                            patch("p_ases.main_integration.remote_branch_sha",
                                  side_effect=lambda _root, ref: base_c if ref == "main" else forward_head),
                        ):
                            advanced = ensure_main_integration(
                                successor_root, HistoryGitHub(), repository=REPOSITORY,
                                issue_number=ISSUE, execution_epoch=epoch,
                                current_pr=HistoryGitHub.live_pr,
                            )
                            advanced_rows = read_pr_binding_history(
                                successor_root, ISSUE, github=HistoryGitHub(),
                            )
                        self.assertEqual(advanced.evidence, proof_bc)
                        self.assertTrue(advanced.reused_evidence)
                        self.assertFalse(advanced.reused_binding)
                        self.assertFalse(advanced.reused_checkpoint)
                        self.assertEqual(advanced.binding.pr_head_sha40, forward_head)
                        self.assertEqual(advanced_rows[-1][1], advanced.binding)
                        self.assertEqual(advanced.evidence.comment_id, proof_bc.comment_id)
                        self.assertEqual(HistoryGitHub.comment_posts, posts_before)

                    for name, current_adc, expected_message in (
                        ("wrong-operation", adc_wrong_operation, "new ADC does not authorize the exact next integration edge"),
                        ("stale-payload", adc_stale_payload, "predecessor reference differs from its predecessor evidence"),
                    ):
                        rejected_root = Path(adc_successor_temporary) / name
                        shutil.copytree(pre_bc_root, rejected_root)
                        HistoryGitHub.live_pr["head"]["sha"] = merge_bc
                        state = rejected_root / ".p_ases" / "state" / str(ISSUE)
                        bindings_before = {path.name: path.read_bytes() for path in state.glob("pr-binding-*.json")}
                        checkpoints_before = {path.name: path.read_bytes() for path in state.glob("checkpoint-*.json")}
                        posts_before = HistoryGitHub.comment_posts
                        with (
                            patch("p_ases.current_epoch.read_current_epoch", return_value=epoch),
                            patch("p_ases.main_integration.read_current_epoch", return_value=epoch),
                            patch("p_ases.main_integration.verify_adc", return_value=current_adc),
                            patch("p_ases.main_integration.verify_remote_repository"),
                            patch("p_ases.main_integration.remote_branch_sha",
                                  side_effect=lambda _root, ref: base_c if ref == "main" else merge_bc),
                        ):
                            with self.assertRaisesRegex(MainIntegrationError, expected_message):
                                ensure_main_integration(
                                    rejected_root, HistoryGitHub(), repository=REPOSITORY,
                                    issue_number=ISSUE, execution_epoch=epoch,
                                    current_pr=HistoryGitHub.live_pr,
                                )
                        self.assertEqual(HistoryGitHub.comment_posts, posts_before)
                        self.assertEqual(
                            {path.name: path.read_bytes() for path in state.glob("pr-binding-*.json")},
                            bindings_before,
                        )
                        self.assertEqual(
                            {path.name: path.read_bytes() for path in state.glob("checkpoint-*.json")},
                            checkpoints_before,
                        )
                    HistoryGitHub.live_pr["head"]["sha"] = merge_bc
            self.assertEqual([binding for _path, binding in historical_rows], [prior_v4, binding_ab])
            self.assertEqual(result_bc.evidence, proof_bc)
            self.assertEqual(result_bc.binding, binding_bc)
            self.assertTrue(result_bc.reused_evidence)
            self.assertFalse(result_bc.reused_binding)
            self.assertEqual(result_bc.checkpoint_path.name, "checkpoint-000002.json")
            self.assertEqual(HistoryGitHub.historical_adc_read_attempts, 0)


            resolved = validate_main_integration_history(
                root, HistoryGitHub(), repository=REPOSITORY, issue_number=ISSUE,
                execution_epoch=epoch, pr_binding=binding_bc,
            )
            live_github = HistoryGitHub()
            with (
                patch("p_ases.main_integration.verify_adc", return_value=adc_bc),
                patch("p_ases.main_integration.verify_remote_repository"),
                patch("p_ases.main_integration.remote_branch_sha",
                      side_effect=lambda _root, ref: base_c if ref == "main" else merge_bc),
            ):
                live = resolve_main_integration(
                    root, live_github, repository=REPOSITORY, issue_number=ISSUE,
                    execution_epoch=epoch, pr_binding=binding_bc,
                )
                live_github.live_pr["base"]["sha"] = "0" * 40
                with self.assertRaisesRegex(MainIntegrationError, "live clean PR base and HEAD"):
                    resolve_main_integration(
                        root, live_github, repository=REPOSITORY, issue_number=ISSUE,
                        execution_epoch=epoch, pr_binding=binding_bc,
                    )
            live_github.live_pr["base"]["sha"] = base_c
            with (
                patch("p_ases.main_integration.verify_remote_repository"),
                patch("p_ases.main_integration.verify_adc", return_value=adc_bc),
                patch("p_ases.main_integration.read_current_epoch", return_value=epoch),
                patch("p_ases.main_integration.remote_branch_sha",
                      side_effect=lambda _root, ref: base_c if ref == "main" else merge_bc),
            ):
                payload, checked_adc, _live_pr = _build_expected_payload(
                    root, live_github, REPOSITORY, ISSUE, epoch, binding_ab, live_github.live_pr,
                )
            self.assertEqual(payload["old_effective_base_sha40"], base_b)
            self.assertEqual(payload["new_effective_base_sha40"], base_c)
            self.assertEqual(payload["predecessor_main_integration_sha256"], proof_ab.sha256)
            self.assertEqual(checked_adc, adc_bc)
            with patch("p_ases.current_epoch.read_current_epoch", return_value=epoch):
                _verify_pr_binding_successor(
                    live_github, ISSUE, binding_ab, binding_bc,
                    allow_historical_adc_target=True, repository_root=root,
                )
            self.assertEqual(resolved.sha256, proof_bc.sha256)
            self.assertEqual(live.sha256, proof_bc.sha256)
            self.assertEqual(resolved.old_effective_base_sha40, base_b)
            self.assertEqual(resolved.new_effective_base_sha40, base_c)
            self.assertEqual(resolved.predecessor_main_integration_comment_id, proof_ab.comment_id)
            self.assertEqual(binding_ab.payload()["schema"], "PASES_PR_BINDING_V6")
            self.assertEqual(binding_bc.payload()["schema"], "PASES_PR_BINDING_V6")

            v1_evidence = __import__("dataclasses").replace(
                proof_ab, schema="PASES_MAIN_INTEGRATION_EVIDENCE_V1",
                operation_id=None, predecessor_main_integration_comment_id=None,
                predecessor_main_integration_sha256=None, comment_id=903,
            ).validate()
            v1_binding = PRBinding(
                REPOSITORY, ISSUE, adc_ab.pointer.comment_id, adc_ab.pointer.sha256,
                frozen, BRANCH, 75, start_ab, current_base_sha40=base_b,
                execution_epoch_sha256=epoch.sha256,
                main_integration_sha256=v1_evidence.sha256,
            ).validate()
            with tempfile.TemporaryDirectory() as v1_temporary:
                v1_root = Path(v1_temporary)
                shutil.copytree(root, v1_root, dirs_exist_ok=True)
                state = v1_root / ".p_ases" / "state" / str(ISSUE)
                (state / "pr-binding-000002.json").unlink()
                (state / "pr-binding-000003.json").unlink()
                write_pr_binding(state / "pr-binding-000002.json", v1_binding)
                v1_rows = [
                    comment_row(adc_ab.pointer.comment_id, adc_ab.contract.content.decode()),
                    comment_row(v1_evidence.comment_id, v1_evidence.to_comment()),
                ]

                class LegacyHistoryGitHub:
                    repo = REPOSITORY
                    historical_adc_read_attempts = 0

                    def issue(self, number: int):
                        return {
                            "number": number, "state": "open", "body": "contract",
                            "comments": len(v1_rows),
                        }

                    def issue_comments(self, number: int):
                        return list(v1_rows)

                    def issue_comment(self, number: int, comment_id: int):
                        if comment_id == adc_ab.pointer.comment_id:
                            type(self).historical_adc_read_attempts += 1
                            raise AssertionError("historical ADC bodies must not be read")
                        return next((row for row in v1_rows if row["id"] == comment_id), None)

                v1_resolved = validate_main_integration_history(
                    v1_root, LegacyHistoryGitHub(), repository=REPOSITORY, issue_number=ISSUE,
                    execution_epoch=epoch, pr_binding=v1_binding,
                )
            self.assertEqual(v1_binding.payload()["schema"], "PASES_PR_BINDING_V5")
            self.assertEqual(v1_resolved.sha256, v1_evidence.sha256)
            self.assertEqual(LegacyHistoryGitHub.historical_adc_read_attempts, 0)

    def test_current_base_resolver_requires_v5_proof_for_epoch_base_drift(self):
        evidence = _evidence()
        epoch = _epoch()
        binding = PRBinding(
            REPOSITORY, ISSUE, 900, ADC_SHA, A, BRANCH, 75, H,
            current_base_sha40=B, execution_epoch_sha256=EPOCH_SHA,
            main_integration_sha256=evidence.sha256,
        ).validate()
        raw_pr = {
            "base": {"ref": "main", "sha": B},
            "head": {"ref": BRANCH, "sha": H},
        }
        with patch("p_ases.cli.resolve_main_integration", return_value=evidence) as verify:
            result = _current_base_evidence_for_pr(
                Path("."), SimpleNamespace(), REPOSITORY, ISSUE, epoch, binding, raw_pr,
            )
        self.assertEqual(result, evidence)
        verify.assert_called_once()
        with self.assertRaisesRegex(CLIError, "lacks its exact typed main-integration proof"):
            _current_base_evidence_for_pr(
                Path("."), SimpleNamespace(), REPOSITORY, ISSUE, epoch,
                PRBinding(REPOSITORY, ISSUE, 900, ADC_SHA, A, BRANCH, 75, H,
                          execution_epoch_sha256=EPOCH_SHA).validate(), raw_pr,
            )
        with self.assertRaisesRegex(CLIError, "lacks its exact typed main-integration proof"):
            _current_base_evidence_for_pr(
                Path("."), SimpleNamespace(), REPOSITORY, ISSUE, epoch, binding,
                {"base": {"ref": "main", "sha": "0" * 40},
                 "head": {"ref": BRANCH, "sha": H}},
            )

    def test_final_delivery_v4_binds_typed_main_integration_without_reusing_activation_field(self):
        head, frozen, current = "a" * 40, "4" * 40, "5" * 40
        subject = VerificationSubject(
            "octo/repo", 31, 37, 123, "b" * 64, "c" * 64, head,
        ).validate()
        readiness = ReadinessResult("PASS", subject, (), ("d" * 64,), "e" * 64).validate()
        user_subject = UserReviewSubject(subject, readiness.sha256).validate()
        user_review = UserReviewResult(
            "APPROVED", user_subject, "f" * 64, (), "user-review", "pr-review:5",
        ).validate()
        verification = VerificationResult(
            "PASS", subject, (), "1" * 64, "2" * 64, ("3" * 64,), (),
        ).validate()
        upstream, integrated = ("a.txt",), ("b.txt",)
        proof = MainIntegrationEvidence(
            repository_full_name=subject.repository, repository_id=55,
            issue_number=subject.issue_number, execution_epoch_id="6" * 64,
            execution_epoch_sha256="7" * 64, base_ref="main", frozen_base_sha40=frozen,
            old_effective_base_sha40=frozen, new_effective_base_sha40=current,
            pr_number=subject.pr_number, pr_database_id=99, branch_ref="pases/work",
            prior_pr_binding_sha256="8" * 64, prior_pr_binding_head_sha40="9" * 40,
            merge_pre_head_sha40="9" * 40, merge_head_sha40="a" * 40,
            merge_tree_sha40="b" * 40, ordered_merge_parents_sha40=("9" * 40, "c" * 40),
            upstream_paths=upstream, upstream_paths_count=1, upstream_paths_sha256=_path_digest(upstream),
            integrated_result_paths=integrated, integrated_result_paths_count=1,
            integrated_result_paths_sha256=_path_digest(integrated),
            adc_comment_id=subject.adc_comment_id, adc_sha256=subject.adc_sha256,
            marker_sha256="d" * 64, comment_id=1234, operation_id="e" * 64,
            predecessor_main_integration_comment_id=None,
            predecessor_main_integration_sha256=None,
        ).validate()
        protection = {
            "required_status_checks": {"contexts": ["ci"]},
            "required_pull_request_reviews": {"required_approving_review_count": 1},
        }

        def evaluate(base: str):
            return evaluate_final_delivery(
                subject=subject, user_review=user_review, verification=verification,
                current_pr_head_sha40=head, current_pr_state="open", current_pr_draft=False,
                github_review_decision="APPROVED", github_review_head_sha40=head,
                branch_protection=protection, required_check_names=("ci",), mergeable=True,
                current_pr_base_sha40=base, frozen_base_sha40=frozen, main_integration=proof,
            )

        result = evaluate(current)
        value = result.as_dict()
        self.assertEqual(result.status, "READY_FOR_EXPLICIT_MERGE_AUTHORIZATION")
        self.assertEqual(value["schema"], "PASES_FINAL_DELIVERY_V4")
        self.assertEqual(value["current_base_sha40"], current)
        self.assertEqual(value["main_integration_sha256"], proof.sha256)
        self.assertNotIn("current_base_advance_sha256", value)
        self.assertFalse(value["merge_authorized"])
        self.assertEqual(evaluate("e" * 40).status, "BLOCKED")


class IssueStateTests(unittest.TestCase):
    def test_the_kind_comes_from_the_relations_and_the_phase_label_is_required(self):
        from p_ases.main_integration import _issue_phase
        from p_ases.phases import IssueKind, Phase

        def row(labels, total=0):
            return {"number": 40, "state": "open", "sub_issues_summary": {"total": total},
                    "labels": [{"name": name} for name in labels]}

        for labels in (["phase:verification"], ["kind:single", "phase:verification"]):
            self.assertEqual((IssueKind.SINGLE, Phase.VERIFICATION, frozenset()), _issue_phase(row(labels), 40))
        for value in (row(["kind:child", "phase:verification"]), row(["phase:verification"], None), row([]),
                      row(["kind:single"])):
            with self.subTest(value=value), self.assertRaises(MainIntegrationError):
                _issue_phase(value, 40)


if __name__ == "__main__":
    unittest.main()
