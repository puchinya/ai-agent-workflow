from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.checkpoint import PRBinding, WorkCheckpoint, checkpoint_path, write_checkpoint, write_pr_binding
from p_ases.cli import CLIError, _current_base_evidence_for_pr
from p_ases.current_epoch import ActiveExecutionEpoch
from p_ases.delivery import ReadinessResult, evaluate_final_delivery
from p_ases.evidence_store import VerificationSubject
from p_ases.main_integration import (
    AUTH_FIELDS, EVIDENCE_PREFIX, EVIDENCE_SCHEMA, MainIntegrationError, MainIntegrationEvidence,
    _auth_marker, _build_expected_payload, _canonical, _comment_candidates, _matching_evidence_comments,
    _path_digest, _read_evidence_comment, ensure_main_integration,
)
from p_ases.user_review import UserReviewResult, UserReviewSubject
from p_ases.verification import VerificationResult
from p_ases.work import _pr_binding_version_path, _verify_pr_binding_successor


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


def _evidence() -> MainIntegrationEvidence:
    upstream = _paths("upstream", 3)
    integrated = _paths("integrated", 4)
    return MainIntegrationEvidence(
        repository_full_name=REPOSITORY, repository_id=1401910271,
        issue_number=ISSUE, execution_epoch_id="3" * 64,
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
        comment_id=901,
    ).validate()


def _epoch() -> ActiveExecutionEpoch:
    origin = {
        "schema": "PASES_ISSUE_EXECUTION_EPOCH_V3", "repository": REPOSITORY,
        "issue_number": ISSUE, "issue_id": 6135294757,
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

    def issue(self, number: int):
        return {
            "number": number, "state": "open",
            "labels": [{"name": "kind:single"}, {"name": "phase:verification"}],
        }

    def pull_request(self, number: int):
        if number != 75:
            raise AssertionError("unexpected PR")
        return self.pr

    def repository_metadata(self):
        return {"full_name": REPOSITORY, "id": 1401910271}

    def issue_comment(self, issue_number: int, comment_id: int):
        return {"id": comment_id, "body": self.predecessor_body}

    def create_issue_comment(self, issue_number: int, body: str):
        self.comments_created += 1
        raise AssertionError("unexpected write in this read-only validation test")

    def issue_comments(self, issue_number: int):
        return []


def _prior_binding(predecessor_body: str = "approved predecessor ADC") -> PRBinding:
    return PRBinding(
        REPOSITORY, ISSUE, 800, hashlib.sha256(predecessor_body.encode()).hexdigest(), A, BRANCH, 75, P,
        execution_epoch_sha256=EPOCH_SHA,
    ).validate()


class FakeWriteGitHub(FakeGitHub):
    def __init__(self, pr: dict, predecessor_body: str):
        super().__init__(pr=pr, predecessor_body=predecessor_body)
        self.comments: list[dict] = []
        self.next_comment_id = 901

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
                "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/{ISSUE}",
                "html_url": f"https://github.com/{REPOSITORY}/issues/{ISSUE}#issuecomment-800",
                "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/800",
            }
        return next((row for row in self.comments if row["id"] == comment_id), None)

    def create_issue_comment(self, issue_number: int, body: str):
        self.comments_created += 1
        identifier = self.next_comment_id
        row = {
            "id": identifier, "body": body,
            "created_at": "2026-12-02T00:00:00Z", "updated_at": "2026-12-02T00:00:00Z",
            "user": {"id": 7, "login": "owner", "type": "User"},
            "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/{ISSUE}",
            "html_url": f"https://github.com/{REPOSITORY}/issues/{ISSUE}#issuecomment-{identifier}",
            "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/{identifier}",
        }
        self.comments.append(row)
        return {"id": identifier}


def _marker(
    prior: PRBinding,
    allowed: tuple[str, ...],
    predecessor_body: str,
    *,
    predecessor_comment_id: int | None = None,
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
        "base_ref": "main", "branch_ref": BRANCH,
        "current_pr_base_to_merge_paths_count": len(current_to_merge),
        "current_pr_base_to_merge_paths_sha256": _path_digest(current_to_merge),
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
        "issue_number": ISSUE, "merge_head_sha40": M,
        "merge_pre_head_sha40": P, "merge_tree_sha40": TREE,
        "new_effective_base_sha40": B, "old_effective_base_sha40": A,
        "ordered_merge_parents_sha40": [P, B],
        "pr_association": {
            "closing_references_count": 0, "deferred_close": "Refs #71",
            "standalone_refs_count": 1,
        },
        "pr_database_id": 5315430905, "pr_number": 75,
        "predecessor_adc_byte_length": len(predecessor_body.encode()),
        "predecessor_adc_comment_id": (
            prior.adc_comment_id if predecessor_comment_id is None else predecessor_comment_id
        ),
        "predecessor_adc_sha256": hashlib.sha256(predecessor_body.encode()).hexdigest(),
        "prior_pr_binding_head_sha40": P,
        "prior_pr_binding_sha256": prior.sha256,
        "repository_full_name": REPOSITORY, "repository_id": 1401910271,
        "schema": "PASES_MAIN_INTEGRATION_AUTH_V1",
        "upstream_paths_count": len(upstream),
        "upstream_paths_sha256": _path_digest(upstream),
    }


def _verified_adc(
    prior: PRBinding,
    predecessor_body: str,
    allowed: tuple[str, ...],
    *,
    predecessor_comment_id: int | None = None,
):
    marker = _marker(
        prior, allowed, predecessor_body,
        predecessor_comment_id=predecessor_comment_id,
    )
    raw = _canonical(marker).decode()
    content = f"<!-- PASES_MAIN_INTEGRATION_AUTH_V1\n{raw}\n-->\n".encode()
    section = "\n".join((
        "- Exact post-HEAD edit target paths (5):",
        *(f"  - `{path}`" for path in allowed),
    ))
    pointer = SimpleNamespace(comment_id=900, sha256=ADC_SHA, state="approved")
    return SimpleNamespace(pointer=pointer, contract=FakeContract(content, section))


class MainIntegrationTests(unittest.TestCase):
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
                (A, H): _paths("final-frozen", 211),
                (B, H): _paths("final-pr", 162),
            }
            with (
                patch("p_ases.main_integration.verify_remote_repository"),
                patch("p_ases.main_integration.verify_adc", return_value=verified),
                patch("p_ases.main_integration.read_current_epoch", return_value=_epoch()),
                patch("p_ases.main_integration.commit_parents_sha40", return_value=(P, B)),
                patch("p_ases.main_integration._tree_sha40", return_value=TREE),
                patch("p_ases.main_integration._path_set", side_effect=lambda _root, left, right: path_map[(left, right)]),
                patch("p_ases.main_integration.remote_branch_sha", side_effect=lambda _root, ref: H if ref == BRANCH else B),
                patch("p_ases.main_integration.current_branch", return_value=BRANCH),
                patch("p_ases.main_integration.head_sha40", return_value=H),
                patch("p_ases.main_integration.worktree_clean", return_value=True),
                patch("p_ases.main_integration.is_ancestor", return_value=True),
                patch("p_ases.main_integration.run_git", return_value="blob"),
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

                wrong_prior = __import__("dataclasses").replace(prior, pr_head_sha40="f" * 40).validate()
                with self.assertRaisesRegex(
                    MainIntegrationError, "does not authorize this exact epoch and prior PRBinding",
                ):
                    _build_expected_payload(root, github, REPOSITORY, ISSUE, _epoch(), wrong_prior, pr)
                with patch.object(github, "issue_comment", return_value={
                    "id": 850, "body": "tampered current ADC predecessor",
                }):
                    with self.assertRaisesRegex(
                        MainIntegrationError, "differs from the approved marker bytes",
                    ):
                        _build_expected_payload(root, github, REPOSITORY, ISSUE, _epoch(), prior, pr)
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
            with patch("p_ases.work.read_pr_binding_history", return_value=[(binding_path, prior)]), \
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
             patch("p_ases.main_integration.verify_main_integration_evidence", return_value=proof):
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
            with patch("p_ases.main_integration.verify_main_integration_evidence", return_value=wrong_proof):
                with self.assertRaisesRegex(Exception, "directly succeed"):
                    _verify_pr_binding_successor(
                        SimpleNamespace(), ISSUE, old, wrong_new, allow_historical_adc_target=True,
                        repository_root=Path("."),
                    )

    def test_writer_appends_evidence_binding_and_checkpoint_once_with_readback(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            prior_binding_adc_body = "approved ADC pinned by the prior Binding"
            predecessor_body = "approved direct predecessor of the current ADC"
            prior = _prior_binding(prior_binding_adc_body)
            binding_path = _pr_binding_version_path(root, ISSUE, 1)
            binding_path.parent.mkdir(parents=True)
            write_pr_binding(binding_path, prior)
            checkpoint = WorkCheckpoint(
                None, P, True, "pr", tuple(sorted((
                    ("execution-epoch", EPOCH_SHA), ("pr-binding", prior.sha256),
                ))), 39, execution_epoch_sha256=EPOCH_SHA,
            ).validate()
            checkpoint_file = checkpoint_path(root, ISSUE, 39)
            write_checkpoint(checkpoint_file, checkpoint)
            allowed = tuple(sorted(("runtime/p_ases/main_integration.py",)))
            verified = _verified_adc(
                prior, predecessor_body, allowed, predecessor_comment_id=850,
            )
            evidence = _evidence()
            marker_sha = _auth_marker(verified)[1]
            evidence = __import__("dataclasses").replace(
                evidence, prior_pr_binding_sha256=prior.sha256,
                prior_pr_binding_head_sha40=prior.pr_head_sha40,
                adc_comment_id=verified.pointer.comment_id, adc_sha256=verified.pointer.sha256,
                marker_sha256=marker_sha,
            ).validate()
            pr = {
                "id": evidence.pr_database_id, "number": evidence.pr_number,
                "state": "open", "draft": False,
                "body": "Implementation\n\nRefs #71\n",
                "base": {"ref": "main", "sha": B, "repo": {"full_name": REPOSITORY}},
                "head": {"ref": BRANCH, "sha": H, "repo": {"full_name": REPOSITORY}},
            }
            github = FakeWriteGitHub(pr, predecessor_body)
            with (
                patch("p_ases.work.read_pr_binding_history", return_value=[(binding_path, prior)]),
                patch("p_ases.work.latest_checkpoint", return_value=(checkpoint_file, checkpoint)),
                patch("p_ases.main_integration.verify_adc", return_value=verified),
                patch("p_ases.main_integration._build_expected_payload",
                      return_value=(evidence.payload(), verified, pr)),
                patch("p_ases.main_integration.verify_main_integration_evidence", return_value=evidence),
                patch("p_ases.main_integration.head_sha40", return_value=H),
                patch("p_ases.main_integration.is_ancestor", return_value=True),
            ):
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

            v5_path = root / ".p_ases" / "state" / str(ISSUE) / "pr-binding-000002.json"
            v5_binding = __import__("p_ases.checkpoint", fromlist=["read_pr_binding"]).read_pr_binding(v5_path)
            final_checkpoint = __import__("p_ases.checkpoint", fromlist=["read_checkpoint"]).read_checkpoint(
                result.checkpoint_path,
            )
            with (
                patch("p_ases.work.read_pr_binding_history",
                      return_value=[(binding_path, prior), (v5_path, v5_binding)]),
                patch("p_ases.work.latest_checkpoint", return_value=(result.checkpoint_path, final_checkpoint)),
                patch("p_ases.main_integration.verify_adc", return_value=verified),
                patch("p_ases.main_integration._build_expected_payload",
                      return_value=(evidence.payload(), verified, pr)),
                patch("p_ases.main_integration.verify_main_integration_evidence", return_value=result.evidence),
                patch("p_ases.main_integration.head_sha40", return_value=H),
                patch("p_ases.main_integration.is_ancestor", return_value=True),
            ):
                retry = ensure_main_integration(
                    root, github, repository=REPOSITORY, issue_number=ISSUE,
                    execution_epoch=_epoch(), current_pr=pr,
                )
            self.assertTrue(retry.reused_evidence)
            self.assertTrue(retry.reused_binding)
            self.assertTrue(retry.reused_checkpoint)
            self.assertEqual(github.comments_created, 1)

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
        with patch("p_ases.cli.verify_main_integration_evidence", return_value=evidence) as verify:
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
            marker_sha256="d" * 64, comment_id=1234,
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


if __name__ == "__main__":
    unittest.main()
