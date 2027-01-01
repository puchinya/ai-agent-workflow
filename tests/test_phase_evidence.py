from __future__ import annotations

import ast
import base64
import contextlib
import copy
import hashlib
import io
import itertools
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases import phase_evidence as module, verification_reads  # noqa: E402
from p_ases.github import GitHub, GitHubError, ReadOnlyGitHub, conditional_reads  # noqa: E402
from p_ases.immutable_object_reads import (  # noqa: E402
    operation_client, read_operation, use_local_objects,
)
from p_ases.operation_metrics import command_metrics  # noqa: E402
from p_ases.phase_evidence import (  # noqa: E402
    PhaseEvidenceError, _publish_phase_evidence, verification_read_pass,
)
from p_ases.phases import IssueKind, Phase  # noqa: E402


REPOSITORY = "octo/repo"
HEAD = "d" * 40
ADC_SHA = "a" * 64
GENERATION = (6889965335, "b" * 64)


class EpochScopeEvidenceTests(unittest.TestCase):
    def test_pre_epoch_receipts_are_archived_without_becoming_authority(self):
        epoch = SimpleNamespace(historical_binding_provenance="UNVERIFIED",
                                origin={"intent_comment_id": 30, "adc_comment_id": 20})
        payload = {"repository": REPOSITORY, "issue_number": 128, "issue_kind": "single",
                   "branch_ref": "pases/work", "adc_comment_id": 10, "commit_sha40": HEAD}
        old = (15, SimpleNamespace(payload=payload), "body", 1)
        later = (35, SimpleNamespace(payload=payload), "body", 1)
        kwargs = dict(repository=REPOSITORY, issue_number=128, kind=IssueKind.SINGLE,
                      branch_ref="pases/work", current_sha40=HEAD)
        with patch.object(module, "is_ancestor", return_value=True):
            eligible, archived = module._partition_epoch_receipts(Path("."), (old, later), epoch, **kwargs)
        self.assertEqual(eligible, (later,))
        self.assertEqual(archived, [15])
        with patch.object(module, "is_ancestor", return_value=False):
            with self.assertRaisesRegex(module.PhaseEvidenceError, "not an ancestor"):
                module._partition_epoch_receipts(Path("."), (old,), epoch, **kwargs)
        epoch.historical_binding_provenance = "VERIFIED"
        self.assertEqual(module._partition_epoch_receipts(Path("."), (old,), epoch, **kwargs), ((old,), []))

    def epoch(self):
        value = SimpleNamespace(
            schema="PASES_ISSUE_EXECUTION_EPOCH_V3", repository=REPOSITORY,
            issue_number=128, adc_comment_id=6902977193, adc_sha256=ADC_SHA,
            branch_ref="pases/work", base_sha40="a" * 40, sha256="e" * 64,
        )
        value.validate = lambda: value
        return value

    def test_phase_identity_uses_verified_epoch_and_rejects_digest_drift(self):
        verified = SimpleNamespace(pointer=SimpleNamespace(comment_id=6902977193),
                                   contract=SimpleNamespace(sha256=ADC_SHA))
        epoch = self.epoch()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            epoch_file = root / ".p_ases/state/128/execution-epoch.json"
            epoch_file.parent.mkdir(parents=True)
            epoch_file.touch()
            with patch("p_ases.implementation_scope.verified_epoch_for_adc", return_value=epoch) as read, \
                    patch.object(module, "read_binding", side_effect=AssertionError("legacy read")):
                self.assertIs(module._phase_execution_identity(
                    SimpleNamespace(repo=REPOSITORY), root, 128, verified, "pases/work", "e" * 64), epoch)
                read.assert_called_once()
                with self.assertRaisesRegex(module.PhaseEvidenceError, "exact current execution identity"):
                    module._phase_execution_identity(
                        SimpleNamespace(repo=REPOSITORY), root, 128, verified, "pases/work", "f" * 64)

    def test_invalid_epoch_never_falls_back_to_legacy_binding(self):
        from p_ases.current_epoch import CurrentEpochError

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            attachment = root / ".p_ases/state/128/execution-epoch-attachment.json"
            attachment.parent.mkdir(parents=True)
            attachment.touch()
            with patch("p_ases.current_epoch.read_current_epoch", side_effect=CurrentEpochError("invalid")), \
                    patch.object(module, "read_binding", side_effect=AssertionError("legacy read")):
                with self.assertRaisesRegex(module.PhaseEvidenceError, "invalid"):
                    module._phase_execution_identity(SimpleNamespace(repo=REPOSITORY), root, 128,
                                                     SimpleNamespace(), "pases/work")

    def test_historical_legacy_receipt_remains_verifiable_after_epoch_adoption(self):
        legacy = SimpleNamespace(repository=REPOSITORY, issue_number=128, adc_comment_id=6902977193,
                                 adc_sha256=ADC_SHA, branch_ref="pases/work")
        verified = SimpleNamespace(pointer=SimpleNamespace(comment_id=6902977193),
                                   contract=SimpleNamespace(sha256=ADC_SHA))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state = root / ".p_ases/state/128"
            state.mkdir(parents=True)
            (state / "execution-epoch.json").touch()
            (state / "execution-binding.json").touch()
            with patch.object(module, "read_binding_history", return_value=[legacy]), \
                    patch.object(module, "binding_digest", return_value="e" * 64), \
                    patch.object(module, "execution_identity_digest", return_value="e" * 64), \
                    patch("p_ases.current_epoch.read_current_epoch", side_effect=AssertionError("current epoch read")):
                self.assertIs(module._phase_execution_identity(
                    SimpleNamespace(repo=REPOSITORY), root, 128, verified, "pases/work", "e" * 64), legacy)

    def test_scope_history_rejects_unverified_epoch(self):
        from p_ases import implementation_scope as scope

        epoch = self.epoch()
        other = self.epoch()
        other.sha256 = "f" * 64
        verified = SimpleNamespace(pointer=SimpleNamespace(comment_id=6902977193),
                                   contract=SimpleNamespace(repository=REPOSITORY, issue_number=128,
                                                            sha256=ADC_SHA))
        github = SimpleNamespace(repo=REPOSITORY, repository_metadata=lambda: {"id": 1},
                                 issue=lambda _number: {"id": 2})
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(scope, "_parse_implementation_boundaries", return_value=[True]), \
                patch.object(scope, "_read_record_comments", return_value=[]), \
                patch.object(scope, "verified_epoch_for_adc", return_value=other):
            with self.assertRaisesRegex(scope.ScopeRecordError, "does not match"):
                scope.verify_scope_record_history(github, Path(directory), verified, epoch)

    def test_historical_epoch_requires_verified_forward_adc_chain(self):
        from p_ases.current_epoch import ActiveExecutionEpoch
        from p_ases.implementation_scope import ScopeRecordError, verified_epoch_for_adc

        origin = {"schema": "PASES_ISSUE_EXECUTION_EPOCH_V3", "repository": REPOSITORY,
                  "issue_number": 128, "issue_id": 12, "base_ref": "main", "base_sha40": HEAD,
                  "branch_ref": "pases/work", "epoch_id": "a" * 64, "sha256": "b" * 64,
                  "adc_comment_id": 10, "adc_sha256": "c" * 64,
                  "historical_binding_provenance": "UNVERIFIED"}
        current = ActiveExecutionEpoch(origin, 30, "d" * 64, 40, "e" * 64).validate()
        historical = SimpleNamespace(pointer=SimpleNamespace(comment_id=20, sha256="f" * 64))
        with patch("p_ases.current_epoch.read_current_epoch", return_value=current), \
                patch("p_ases.adc.verify_adc_forward_generations") as verify:
            projected = verified_epoch_for_adc(SimpleNamespace(repo=REPOSITORY), Path("."), 128, historical)
            self.assertEqual(projected.sha256, current.sha256)
            self.assertEqual(projected.adc_comment_id, 20)
            verify.assert_called_once()
            historical.pointer.comment_id = 9
            with self.assertRaisesRegex(ScopeRecordError, "does not belong"):
                verified_epoch_for_adc(SimpleNamespace(repo=REPOSITORY), Path("."), 128, historical)


def decision() -> module.PhaseDecision:
    return module.PhaseDecision({
        "schema": module.SENTINEL_V2,
        "repository": REPOSITORY,
        "issue_number": 128,
        "issue_kind": "single",
        "from_phase": "requirements",
        "to_phase": "specification",
        "adc_comment_id": 6902977193,
        "adc_sha256": ADC_SHA,
        "branch_ref": "pases/work",
        "commit_sha40": HEAD,
        "documents": [{
            "role": "specification",
            "path": "docs/specs/workflow-spec.md",
            "sha256": "c" * 64,
        }],
        "skip_reasons": {},
        "phase_generation_comment_id": GENERATION[0],
        "phase_generation_sha256": GENERATION[1],
    })


class GenericPhaseEvidenceTests(unittest.TestCase):
    def test_precomputed_receipt_matches_current_generation_and_head(self):
        prior = decision()
        with tempfile.TemporaryDirectory() as directory, patch.object(module, "is_ancestor", return_value=True):
            result, previous = module._verify_predecessor_receipt(
                SimpleNamespace(repo=REPOSITORY), Path(directory), 128,
                (Phase.REQUIREMENTS, Phase.SPECIFICATION),
                SimpleNamespace(
                    pointer=SimpleNamespace(comment_id=6902977193),
                    contract=SimpleNamespace(sha256=ADC_SHA),
                ),
                IssueKind.SINGLE, "pases/work", HEAD,
                {"specification": ("docs/specs/workflow-spec.md",)}, {},
                {"docs/specs/workflow-spec.md": {
                    "role": "specification", "path": "docs/specs/workflow-spec.md", "sha256": "c" * 64,
                }},
                None, GENERATION, (6893000001, prior),
            )
        self.assertIs(result, prior)
        self.assertEqual(previous, HEAD)

    def test_stale_predecessor_commit_is_rejected(self):
        prior = decision()
        prior.payload["commit_sha40"] = "e" * 40
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(module.PhaseEvidenceError, "current authorized subject"):
                module._verify_predecessor_receipt(
                    SimpleNamespace(repo=REPOSITORY), Path(directory), 128,
                    (Phase.REQUIREMENTS, Phase.SPECIFICATION),
                    SimpleNamespace(pointer=SimpleNamespace(comment_id=6902977193),
                                    contract=SimpleNamespace(sha256=ADC_SHA)),
                    IssueKind.SINGLE, "pases/work", HEAD,
                    {"specification": ("docs/specs/workflow-spec.md",)}, {},
                    {"docs/specs/workflow-spec.md": {
                        "role": "specification", "path": "docs/specs/workflow-spec.md", "sha256": "c" * 64,
                    }},
                    None, GENERATION, (6893000001, prior),
                )

    def test_publish_uses_current_issue_and_adc_for_arbitrary_issue(self):
        issue = {"number": 128, "state": "open", "labels": [{"name": "phase:specification"}],
                 "body": "unchanged", "comments": 0,
                 "repository_url": "https://api.github.com/repos/octo/repo"}
        pointer = SimpleNamespace(comment_id=6902977193, state="approved", sha256=ADC_SHA)
        verified = SimpleNamespace(pointer=pointer, contract=SimpleNamespace(sha256=ADC_SHA))
        github = SimpleNamespace(
            repo=REPOSITORY,
            issue_comments=Mock(return_value=[]),
            issue=Mock(return_value=issue),
            branch=Mock(return_value={"commit": {"sha": HEAD}}),
            create_issue_comment=Mock(return_value={"id": 9001}),
        )
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(module, "_collect_payload", return_value=(
                    decision(), issue, verified, "pases/work", HEAD)) as collect, \
                patch.object(module, "_readback", return_value=decision()) as readback, \
                patch.object(module, "verify_adc", return_value=verified), \
                patch.object(module, "refresh_adc_forward_generation_session"), \
                patch.object(module, "adc_forward_generation_session") as session:
            session.return_value.__enter__ = lambda _self: None
            session.return_value.__exit__ = lambda _self, _type, _exc, _tb: False
            comment_id, result = module.publish_phase_evidence(
                github, Path(directory), 128, Phase.REQUIREMENTS, Phase.SPECIFICATION,
            )
        self.assertEqual(comment_id, 9001)
        self.assertEqual(result.body(), decision().body())
        self.assertEqual(collect.call_count, 2)
        github.create_issue_comment.assert_called_once_with(128, decision().body())
        readback.assert_called_once()

    def test_publish_stale_issue_blocks_before_post(self):
        issue = {"number": 128, "state": "open", "labels": [{"name": "phase:specification"}],
                 "body": "initial", "comments": 0,
                 "repository_url": "https://api.github.com/repos/octo/repo"}
        changed = {**issue, "body": "concurrent edit"}
        pointer = SimpleNamespace(comment_id=6902977193, state="approved", sha256=ADC_SHA)
        verified = SimpleNamespace(pointer=pointer, contract=SimpleNamespace(sha256=ADC_SHA))
        github = SimpleNamespace(
            repo=REPOSITORY, issue_comments=Mock(return_value=[]),
            issue=Mock(return_value=changed),
            branch=Mock(return_value={"commit": {"sha": HEAD}}),
            create_issue_comment=Mock(),
        )
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(module, "_collect_payload", return_value=(
                    decision(), issue, verified, "pases/work", HEAD)), \
                patch.object(module, "verify_adc", return_value=verified), \
                patch.object(module, "refresh_adc_forward_generation_session"), \
                patch.object(module, "adc_forward_generation_session") as session:
            session.return_value.__enter__ = lambda _self: None
            session.return_value.__exit__ = lambda _self, _type, _exc, _tb: False
            # The preflight must use a fresh live Issue snapshot, not only the initial payload.
            with self.assertRaises(module.PhaseEvidenceError):
                module.publish_phase_evidence(
                    github, Path(directory), 128, Phase.REQUIREMENTS, Phase.SPECIFICATION,
                )
        github.create_issue_comment.assert_not_called()

    def test_publish_comment_count_change_blocks_before_post(self):
        issue = {"number": 128, "state": "open", "labels": [{"name": "phase:specification"}],
                 "body": "unchanged", "comments": 0,
                 "repository_url": "https://api.github.com/repos/octo/repo"}
        changed = {**issue, "comments": 1}
        pointer = SimpleNamespace(comment_id=6902977193, state="approved", sha256=ADC_SHA)
        verified = SimpleNamespace(pointer=pointer, contract=SimpleNamespace(sha256=ADC_SHA))
        github = SimpleNamespace(
            repo=REPOSITORY, issue_comments=Mock(return_value=[]),
            issue=Mock(return_value=changed),
            branch=Mock(return_value={"commit": {"sha": HEAD}}),
            create_issue_comment=Mock(),
        )
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(module, "_collect_payload", return_value=(
                    decision(), issue, verified, "pases/work", HEAD)), \
                patch.object(module, "verify_adc", return_value=verified), \
                patch.object(module, "refresh_adc_forward_generation_session"), \
                patch.object(module, "adc_forward_generation_session") as session:
            session.return_value.__enter__ = lambda _self: None
            session.return_value.__exit__ = lambda _self, _type, _exc, _tb: False
            with self.assertRaisesRegex(module.PhaseEvidenceError, "Issue changed"):
                module.publish_phase_evidence(
                    github, Path(directory), 128, Phase.REQUIREMENTS, Phase.SPECIFICATION,
                )
        github.create_issue_comment.assert_not_called()

    def test_ready_receipt_lookups_include_bound_scope(self):
        github = SimpleNamespace(repo=REPOSITORY)
        verified = SimpleNamespace(pointer=SimpleNamespace(comment_id=6902977193),
                                   contract=SimpleNamespace(sha256=ADC_SHA))
        context = ({"body": "issue"}, verified, IssueKind.SINGLE, "pases/work", HEAD, True)
        current = module.PhaseDecision({"binding_sha256": "e" * 64,
                                        "scope_record_sha256": "f" * 64})
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(module, "verify_ordinary_issue_context", return_value=context), \
                patch.object(module, "_ready_labels", return_value=[]), \
                patch.object(module, "_ready_decision_for_context", return_value=(Phase.DESIGN, {}, current)), \
                patch.object(module, "_decision_phase_generation", return_value=GENERATION), \
                patch.object(module, "_find_receipt", side_effect=RuntimeError("lookup")) as lookup:
            for operation in (lambda: module.verify_ready_preparation(github, Path(directory), 128, IssueKind.SINGLE),
                              lambda: module._refresh_ready_phase_evidence(github, Path(directory), 128)):
                with self.assertRaisesRegex(RuntimeError, "lookup"):
                    operation()
                self.assertEqual(lookup.call_args.kwargs["binding_sha256"], "e" * 64)
                self.assertEqual(lookup.call_args.kwargs["scope_record_sha256"], "f" * 64)

    def test_ready_refresh_uses_generic_command_scope(self):
        github = SimpleNamespace(repo=REPOSITORY)
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(module, "_refresh_ready_phase_evidence",
                             return_value=(9001, decision(), "REUSED")) as refresh, \
                patch.object(module, "adc_forward_generation_session") as session:
            session.return_value.__enter__ = lambda _self: None
            session.return_value.__exit__ = lambda _self, _type, _exc, _tb: False
            result = module.refresh_ready_phase_evidence(github, Path(directory), 128)
        self.assertEqual(result[0], 9001)
        refresh.assert_called_once()

    def test_artifact_impact_role_paths_are_generic(self):
        impact = ("- Specification: docs/specs/workflow-spec.md\n"
                  "- Design: docs/design/workflow-design.md\n"
                  "- Testing: docs/testing/pases-lifecycle-tests.md\n")
        verified = SimpleNamespace(contract=SimpleNamespace(section=lambda _name: impact))
        roles, reasons = module._artifact_impacts(verified)
        self.assertEqual(roles["specification"], ("docs/specs/workflow-spec.md",))
        self.assertEqual(roles["design"], ("docs/design/workflow-design.md",))
        self.assertIn("docs/testing/pases-lifecycle-tests.md", roles["test-oracle"])
        self.assertEqual(reasons, {})
        with self.assertRaises(module.PhaseEvidenceError):
            module._artifact_impacts(SimpleNamespace(contract=SimpleNamespace(
                section=lambda _name: impact + "- Specification: docs/specs/workflow-spec.md\n",
            )))

    def test_artifact_paths_exclude_sentence_periods(self):
        impact = ("- Specification: create docs/specs/example.md.\n"
                  "- Design: create docs/design/example.md.\n"
                  "- Testing: create docs/testing/example.md and update docs/testing/traceability.md.\n")
        roles, _ = module._artifact_impacts(SimpleNamespace(contract=SimpleNamespace(section=lambda _: impact)))
        self.assertEqual(roles["specification"], ("docs/specs/example.md",))
        self.assertEqual(roles["design"], ("docs/design/example.md",))
        self.assertEqual(roles["test-oracle"], ("docs/testing/example.md", "docs/testing/traceability.md"))


class ImmutableObjectReadTests(unittest.TestCase):
    @staticmethod
    def fixture():
        import base64
        from collections import Counter
        from urllib.parse import parse_qs, unquote, urlsplit

        def digest(kind, data):
            return hashlib.sha1(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()

        paths = [f"docs/specs/file{i}.md" for i in range(20)] + [f"runtime/file{i}.py" for i in range(12)]
        blobs, trees, commits, files = {}, {}, {}, {}
        for path in paths:
            content = ("fixture " + path).encode()
            sha = digest("blob", content)
            blobs[sha] = content
            files[path] = sha

        def tree(entries):
            ordered = sorted(entries, key=lambda e: (e["path"] + ("/" if e["type"] == "tree" else "")).encode())
            raw = b"".join(e["mode"].lstrip("0").encode() + b" " + e["path"].encode() + b"\0"
                           + bytes.fromhex(e["sha"]) for e in ordered)
            sha = digest("tree", raw)
            trees[sha] = {"sha": sha, "truncated": False, "tree": ordered}
            return sha

        def leaf(path):
            return {"path": path.rsplit("/", 1)[-1], "mode": "100644", "type": "blob", "sha": files[path]}

        def directory(name, sha):
            return {"path": name, "mode": "040000", "type": "tree", "sha": sha}

        specs = tree([leaf(p) for p in paths[:20]])
        docs = tree([directory("specs", specs)])
        runtime = tree([leaf(p) for p in paths[20:]])
        root = tree([directory("docs", docs), directory("runtime", runtime)])
        refs = [hashlib.sha1(f"commit{i}".encode()).hexdigest() for i in range(6)]
        for ref in refs:
            commits[ref] = {"sha": ref, "tree": {"sha": root}}
        counts = Counter()
        failures = {}

        def request(_client, method, endpoint, payload=None):
            counts[method] += 1
            if "/issues/" in endpoint:
                counts["live"] += 1
                return {"number": 1, "revision": counts["live"]}
            category = endpoint.split("/")[4] if "/git/" in endpoint else "contents"
            counts[category] += 1
            if category in failures:
                return failures[category]
            suffix = endpoint.rsplit("/", 1)[-1]
            if "/git/commits/" in endpoint:
                return commits[suffix]
            if "/git/trees/" in endpoint:
                return trees[suffix]
            if "/git/blobs/" in endpoint:
                return {"sha": suffix, "encoding": "base64", "content": base64.b64encode(blobs[suffix]).decode()}
            url = urlsplit(endpoint)
            path = unquote(url.path.split("/contents/", 1)[1])
            assert parse_qs(url.query)["ref"][0] in commits
            sha = files[path]
            return {"path": path, "type": "file", "sha": sha, "encoding": "base64",
                    "content": base64.b64encode(blobs[sha]).decode()}

        return SimpleNamespace(paths=paths, refs=refs, root=root, trees=trees, blobs=blobs,
                               files=files, tree=tree, commits=commits,
                               counts=counts, failures=failures, request=request)

    @classmethod
    def measure_fixture(cls, *, invalid=False):
        import time
        from p_ases.github import GitHub
        from p_ases.immutable_object_reads import read_operation

        fixture = cls.fixture()
        github = GitHub(REPOSITORY)
        generations = [hashlib.sha256(f"adc-{i}".encode()).hexdigest() for i in range(3)]
        scopes = [hashlib.sha256(f"scope-{i}".encode()).hexdigest() for i in range(8)]
        halves = (fixture.paths[:10] + fixture.paths[20:26],
                  fixture.paths[10:20] + fixture.paths[26:])
        receipts = []
        for i in range(12):
            paths = halves[i % 2]
            expected = hashlib.sha256(b"".join(fixture.blobs[fixture.files[p]] for p in paths)).hexdigest()
            receipts.append({"adc": generations[i // 4], "scope": scopes[min(i, 7)],
                             "scope_id": min(i, 7), "cutoff": i + 1, "ref": fixture.refs[i // 2],
                             "paths": paths, "digest": expected})
        if invalid:
            receipts[0]["digest"] = "0" * 64

        def gate():
            evidence = hashlib.sha256()
            for _pass in range(5):
                for receipt in receipts:
                    if receipt["scope_id"] >= receipt["cutoff"]:
                        return ("BLOCKED", REPOSITORY, receipt["ref"])
                    content = b"".join(github.regular_content_at_ref(path, receipt["ref"])
                                       for path in receipt["paths"])
                    if hashlib.sha256(content).hexdigest() != receipt["digest"]:
                        return ("BLOCKED", REPOSITORY, receipt["ref"])
                    evidence.update((receipt["adc"] + receipt["scope"] + receipt["ref"]).encode())
                    evidence.update(content)
            return ("PASS", REPOSITORY, tuple((r["adc"], r["scope"], r["ref"]) for r in receipts),
                    evidence.hexdigest())

        results = []
        with patch.object(GitHub, "request", new=fixture.request):
            for optimized in (False, True):
                fixture.counts.clear()
                start = time.perf_counter()
                if optimized:
                    with read_operation() as context:
                        context.client(github)
                        verdict = gate()
                        metrics = context.metrics.report()
                else:
                    verdict = gate()
                    metrics = {}
                results.append((verdict, dict(fixture.counts), (time.perf_counter() - start) * 1000, metrics))
        return results

    def test_fixed_fixture_preserves_subject_and_digest_and_reduces_fetches(self):
        before, after = self.measure_fixture()
        self.assertEqual(before[0], after[0])
        self.assertGreaterEqual(1 - after[1]["GET"] / before[1]["GET"], 0.8)
        self.assertEqual(after[3]["counts"]["github_gets"], after[1]["GET"])

    def test_fixed_fixture_rejects_changed_evidence_without_writes(self):
        before, after = self.measure_fixture(invalid=True)
        self.assertEqual(before[0], after[0])
        self.assertEqual(after[0][0], "BLOCKED")
        self.assertNotIn("POST", before[1])
        self.assertNotIn("POST", after[1])

    def test_single_flight_and_repository_isolation(self):
        from concurrent.futures import ThreadPoolExecutor
        from p_ases.github import GitHub
        from p_ases.immutable_object_reads import read_operation

        fixture = self.fixture()
        first, second = GitHub(REPOSITORY), GitHub("other/repo")
        with patch.object(GitHub, "request", new=fixture.request), read_operation() as context:
            context.client(first)
            context.client(second)
            with ThreadPoolExecutor(max_workers=8) as pool:
                values = list(pool.map(lambda _: first.regular_content_at_ref(fixture.paths[0], fixture.refs[0]),
                                       range(32)))
            self.assertEqual(len(set(values)), 1)
            self.assertEqual(fixture.counts["commits"], 1)
            self.assertEqual(fixture.counts["contents"], 1)
            second.regular_content_at_ref(fixture.paths[0], fixture.refs[0])
            self.assertEqual(fixture.counts["commits"], 2)
            self.assertEqual(fixture.counts["contents"], 2)

    def test_invalid_objects_are_rejected_and_failures_are_not_cached(self):
        from p_ases.github import GitHub, GitHubError
        from p_ases.immutable_object_reads import read_operation

        fixture = self.fixture()
        github = GitHub(REPOSITORY)
        with patch.object(GitHub, "request", new=fixture.request), read_operation() as context:
            context.client(github)
            fixture.failures["trees"] = {"sha": fixture.root, "truncated": True, "tree": []}
            with self.assertRaises(GitHubError):
                github.regular_content_at_ref(fixture.paths[0], fixture.refs[0])
            del fixture.failures["trees"]
            fixture.failures["contents"] = {"sha": "0" * 40, "encoding": "base64", "content": ""}
            with self.assertRaises(GitHubError):
                github.regular_content_at_ref(fixture.paths[0], fixture.refs[0])
            del fixture.failures["contents"]
            self.assertTrue(github.regular_content_at_ref(fixture.paths[0], fixture.refs[0]))
            for path in ("../file", "docs//file", "docs\\file"):
                with self.assertRaises(GitHubError):
                    github.regular_content_at_ref(path, fixture.refs[0])

    def test_symlink_submodule_and_tampered_tree_or_blob_are_rejected(self):
        import base64
        from p_ases.github import GitHub, GitHubError
        from p_ases.immutable_object_reads import read_operation

        fixture = self.fixture()
        github = GitHub(REPOSITORY)
        ref = fixture.refs[0]
        blob = fixture.files[fixture.paths[0]]
        for mode, kind, path in (("120000", "blob", "link"),
                                 ("120000", "blob", "link/child"),
                                 ("160000", "commit", "link"),
                                 ("160000", "commit", "link/child")):
            fixture.commits[ref]["tree"]["sha"] = fixture.tree([
                {"path": "link", "mode": mode, "type": kind, "sha": blob}])
            with patch.object(GitHub, "request", new=fixture.request), read_operation() as context:
                context.client(github)
                with self.assertRaises(GitHubError):
                    github.regular_content_at_ref(path, ref)
        fixture.commits[ref]["tree"]["sha"] = fixture.root
        with patch.object(GitHub, "request", new=fixture.request), read_operation() as context:
            context.client(github)
            fixture.failures["trees"] = {"sha": fixture.root, "truncated": False, "tree": []}
            with self.assertRaisesRegex(GitHubError, "object ID"):
                github.regular_content_at_ref(fixture.paths[0], ref)
            del fixture.failures["trees"]
            fixture.failures["contents"] = {"path": fixture.paths[0], "type": "file", "sha": blob, "encoding": "base64",
                                         "content": base64.b64encode(b"wrong").decode()}
            with self.assertRaisesRegex(GitHubError, "does not match"):
                github.regular_content_at_ref(fixture.paths[0], ref)

    def test_commit_claiming_another_valid_tree_is_rejected_by_both_readers(self):
        from p_ases.github import GitHub, GitHubError
        from p_ases.immutable_object_reads import read_operation

        fixture = self.fixture()
        path, ref = fixture.paths[0], fixture.refs[0]
        other_blob = fixture.files[fixture.paths[1]]
        subtree = fixture.tree([{"path": "file0.md", "mode": "100644", "type": "blob", "sha": other_blob}])
        fake_root = fixture.tree([{"path": "docs", "mode": "040000", "type": "tree", "sha":
                                  fixture.tree([{"path": "specs", "mode": "040000", "type": "tree", "sha": subtree}])}])
        fixture.commits[ref]["tree"]["sha"] = fake_root
        github = GitHub(REPOSITORY)
        with patch.object(GitHub, "request", new=fixture.request):
            with self.assertRaisesRegex(GitHubError, "differs"):
                github.regular_content_at_ref(path, ref)
            with read_operation() as context:
                context.client(github)
                with self.assertRaisesRegex(GitHubError, "differs"):
                    github.regular_content_at_ref(path, ref)
                self.assertFalse(any(key[2] == "verified-path" for key in context.cache))
        self.assertNotIn("POST", fixture.counts)

    def test_same_repo_different_client_cannot_reuse_authorized_objects(self):
        from p_ases.github import GitHub, GitHubError
        from p_ases.immutable_object_reads import read_operation

        fixture = self.fixture()
        authorized, denied = GitHub(REPOSITORY), GitHub(REPOSITORY)
        denied._admin_config_dir = "different-config"

        def request(client, method, endpoint, payload=None):
            if client is denied:
                raise GitHubError("permission denied", status_code=403)
            return fixture.request(client, method, endpoint, payload)

        with patch.object(GitHub, "request", new=request), read_operation() as context:
            context.client(authorized)
            context.client(denied)
            authorized.regular_content_at_ref(fixture.paths[0], fixture.refs[0])
            with self.assertRaisesRegex(GitHubError, "permission denied"):
                denied.regular_content_at_ref(fixture.paths[0], fixture.refs[0])
        self.assertNotIn("POST", fixture.counts)

    def test_shared_blob_requires_independent_proof_for_each_commit_path(self):
        from p_ases.github import GitHub
        from p_ases.immutable_object_reads import read_operation

        fixture = self.fixture()
        github = GitHub(REPOSITORY)
        with patch.object(GitHub, "request", new=fixture.request), read_operation() as context:
            context.client(github)
            first = github.regular_content_at_ref(fixture.paths[0], fixture.refs[0])
            second = github.regular_content_at_ref(fixture.paths[0], fixture.refs[1])
            self.assertIs(first, second)
            self.assertEqual(fixture.counts["contents"], 2)
            blob_keys = [key for key in context.cache if key[2] == "blob"]
            self.assertEqual(len(blob_keys), 1)

    def test_verified_path_rechecks_blob_after_commit_eviction(self):
        from p_ases.github import GitHub, GitHubError
        from p_ases.immutable_object_reads import read_operation

        fixture = self.fixture()
        path, ref = fixture.paths[0], fixture.refs[0]
        github = GitHub(REPOSITORY)
        with patch.object(GitHub, "request", new=fixture.request), read_operation() as context:
            context.capacity = 6
            context.client(github)
            github.regular_content_at_ref(path, ref)
            context.get(("eviction",), lambda: b"x")
            self.assertFalse(any(key[2] == "commit" for key in context.cache if len(key) == 4))
            other = fixture.files[fixture.paths[1]]
            leaf = fixture.tree([{"path": "file0.md", "mode": "100644", "type": "blob", "sha": other}])
            docs = fixture.tree([{"path": "specs", "mode": "040000", "type": "tree", "sha": leaf}])
            fixture.commits[ref]["tree"]["sha"] = fixture.tree([
                {"path": "docs", "mode": "040000", "type": "tree", "sha": docs}])
            with self.assertRaisesRegex(GitHubError, "differs"):
                github.regular_content_at_ref(path, ref)
        with patch.object(GitHub, "request", new=fixture.request):
            with self.assertRaisesRegex(GitHubError, "differs"):
                github.regular_content_at_ref(path, ref)
        self.assertNotIn("POST", fixture.counts)

    def test_auth_configuration_change_and_live_revocation_fail_closed(self):
        from p_ases.github import GitHub, GitHubError
        from p_ases.immutable_object_reads import read_operation

        fixture = self.fixture()
        github = GitHub(REPOSITORY)
        revoked = False

        def request(client, method, endpoint, payload=None):
            if revoked:
                raise GitHubError("permission revoked", status_code=403)
            return fixture.request(client, method, endpoint, payload)

        with patch.object(GitHub, "request", new=request), read_operation() as context:
            context.client(github)
            github.regular_content_at_ref(fixture.paths[0], fixture.refs[0])
            revoked = True
            # Live checks remain mandatory even after an immutable cache hit.
            with self.assertRaisesRegex(GitHubError, "revoked"):
                github.issue(1)
            github._admin_config_dir = "new-auth-boundary"
            with self.assertRaisesRegex(GitHubError, "revoked"):
                github.regular_content_at_ref(fixture.paths[0], fixture.refs[0])
        self.assertNotIn("POST", fixture.counts)

    def test_phase_history_counts_real_decisions_and_measured_zero(self):
        from p_ases.immutable_object_reads import read_operation

        user = {"id": 12, "login": "owner", "type": "User"}
        row = {
            "id": 123, "body": decision().body(), "user": user,
            "created_at": "2026-12-01T00:00:00Z", "updated_at": "2026-12-01T00:00:00Z",
            "url": f"https://api.github.com/repos/{REPOSITORY}/issues/comments/123",
            "issue_url": f"https://api.github.com/repos/{REPOSITORY}/issues/128",
            "html_url": f"https://github.com/{REPOSITORY}/issues/128#issuecomment-123",
        }
        github = SimpleNamespace(repo=REPOSITORY, issue_comments=Mock(return_value=[row]),
                                 issue_comment=Mock(return_value=row), authenticated_user=Mock(return_value=user))
        with read_operation() as context:
            history = module._phase_history(github, 128)
            counts = context.metrics.report()["counts"]
            self.assertEqual(len(history.decisions), 1)
            self.assertEqual(counts["phase_history_decisions"], 1)
            self.assertEqual(counts["phase_history_restarts"], 0)
        self.assertEqual(github.issue_comments.call_count, 2)
        self.assertEqual(github.issue_comment.call_count, 2)

    def test_live_issue_reads_and_writes_are_never_cached(self):
        from p_ases.github import GitHub
        from p_ases.immutable_object_reads import read_operation

        fixture = self.fixture()
        github = GitHub(REPOSITORY)
        with patch.object(GitHub, "request", new=fixture.request), read_operation() as context:
            context.client(github)
            self.assertNotEqual(github.issue(1), github.issue(1))
            github.request("POST", f"{github.prefix}/issues/1/comments", {"body": "private"})
            self.assertEqual(fixture.counts["POST"], 1)
            self.assertEqual(context.metrics.report()["counts"]["github_gets"], 2)

    def test_cache_is_bounded_and_git_processes_are_counted(self):
        from p_ases.git import run_git
        from p_ases.immutable_object_reads import ReadContext, read_operation
        from p_ases.operation_metrics import OperationMetrics

        metrics = OperationMetrics()
        cache = ReadContext(metrics, capacity=2, byte_limit=3)
        cache.get(("a",), lambda: b"aa")
        cache.get(("b",), lambda: b"bb")
        self.assertNotIn(("a",), cache.cache)
        cache.get(("large",), lambda: b"xxxx")
        self.assertNotIn(("large",), cache.cache)
        with read_operation() as context:
            run_git(ROOT, "--version")
            self.assertEqual(context.metrics.report()["counts"]["git_subprocesses"], 1)

    def test_git_executable_names_are_counted_on_all_platforms(self):
        from p_ases.operation_metrics import _audit, command_metrics

        with command_metrics() as metrics:
            for executable in ("git", r"C:\\Program Files\\Git\\cmd\\git.exe", "GIT.EXE", "github.exe"):
                _audit("subprocess.Popen", (executable,))
            _audit("subprocess.Popen", (None, '"C:\\Program Files\\Git\\cmd\\git.exe" --version'))
            _audit("subprocess.Popen", (None, "git --version"))
            _audit("subprocess.Popen", (None, "github.exe --version"))
            self.assertEqual(metrics.report()["counts"]["git_subprocesses"], 5)


class HistoricalGateReplayTests(unittest.TestCase):
    @unittest.skipUnless(__import__("os").environ.get("PASES_GATE_REPLAY_ROOT"),
                         "requires the read-only historical Issue #86 fixture")
    def test_real_gate_parity(self):
        """Replay actual gate entry points against pinned Git and captured GETs."""
        import argparse
        import base64
        import contextlib
        import copy
        import functools
        import io
        import json
        import os
        import subprocess
        import time
        from collections import Counter
        from urllib.parse import parse_qs, unquote, urlsplit
        from p_ases import cli, operation_metrics
        from p_ases.github import GitHub, GitHubError
        from p_ases.immutable_object_reads import ReadContext, endpoint_kind, read_operation

        root = Path(os.environ["PASES_GATE_REPLAY_ROOT"])
        evidence = Path(os.environ["PASES_GATE_REPLAY_EVIDENCE"])
        responses = json.loads(Path(os.environ["PASES_GATE_REPLAY_RESPONSES"]).read_text())
        repo = "puchinya/ai-agent-workflow"
        head = "634568c1909176f34feddfe90c04d5b59879360d"
        base = "7dd50071907600a6c62f941bed2ef8ddbca83736"
        subject = "97add615277c71c16df3acdde932db0d590e9d8bf2380eb0a92fe7bb594a789a"

        def one(pattern):
            paths = [p for p in root.glob(pattern) if not p.name.endswith(".trace.json")]
            self.assertEqual(len(paths), 1, pattern)
            return paths[0]

        args = argparse.Namespace(
            issue=86, pr=87, head=head, plan=one(".p_ases/plans/86/96fd*.json"),
            verification=evidence / "verification.json", acceptance=evidence / "acceptance.json",
            self_audit=one(f".p_ases/audits/86/{subject}/self-*.json"),
            independent_review=one(f".p_ases/audits/86/{subject}/independent-ef*.json"),
        )
        published = [
            {"id": 9999999991 + i, "body": cli._result_comment(kind, result.as_json())}
            for i, (kind, result) in enumerate((
                ("verification", cli.read_verification_result(args.verification)),
                ("acceptance", cli.read_acceptance_result(args.acceptance)),
            ))
        ]

        @functools.lru_cache(maxsize=None)
        def git(*argv):
            # The transport simulator uses local Git. Its own subprocesses are
            # excluded from the measured command's subprocess count.
            token = operation_metrics._active.set(None)
            try:
                return subprocess.run(["git", *argv], cwd=root, check=True, capture_output=True).stdout
            finally:
                operation_metrics._active.reset(token)

        @functools.lru_cache(maxsize=None)
        def object_response(endpoint):
            if "/git/commits/" in endpoint:
                sha = endpoint.rsplit("/", 1)[1]
                return {"sha": sha, "tree": {"sha": git("rev-parse", sha + "^{tree}").decode().strip()}}
            if "/git/trees/" in endpoint:
                sha = endpoint.rsplit("/", 1)[1]
                entries = []
                for item in git("ls-tree", "-z", sha).split(b"\0"):
                    if item:
                        header, path = item.split(b"\t", 1)
                        mode, kind, oid = header.decode().split()
                        entries.append({"mode": mode, "type": kind, "sha": oid, "path": path.decode()})
                return {"sha": sha, "truncated": False, "tree": entries}
            if "/contents/" in endpoint:
                url = urlsplit(endpoint)
                path = unquote(url.path.split("/contents/", 1)[1])
                ref = parse_qs(url.query)["ref"][0]
                sha = git("rev-parse", ref + ":" + path).decode().strip()
                return {"path": path, "type": "file", "sha": sha, "encoding": "base64",
                        "content": base64.b64encode(git("cat-file", "blob", sha)).decode()}
            return None

        counts = {"gets": 0, "writes": 0}
        endpoints = Counter()
        measurements = []
        fault = None

        def request(_client, method, endpoint, payload=None):
            if method != "GET" or payload is not None:
                counts["writes"] += 1
                raise GitHubError("historical fixture prohibits writes")
            counts["gets"] += 1
            endpoints[endpoint_kind(endpoint)] += 1
            if fault == "permission" and endpoint == f"repos/{repo}/issues/86":
                raise GitHubError("permission revoked", status_code=403)
            if fault == "deleted" and endpoint.endswith("/issues/comments/7663023396"):
                raise GitHubError("comment deleted", status_code=404)
            if fault == "ambiguous" and "/contents/" in endpoint:
                return {"type": "file", "sha": "0" * 40, "content": None}
            if "/issues/comments/" in endpoint:
                for item in published:
                    if endpoint.endswith("/" + str(item["id"])):
                        return copy.deepcopy(item)
            row = object_response(endpoint)
            if row is None:
                row = responses[endpoint]
            row = copy.deepcopy(row)
            if endpoint == f"repos/{repo}/issues/86":
                row["state"] = "open"
                row["comments"] += len(published)
                row["labels"] = [x for x in row["labels"] if not x["name"].startswith("phase:")]
                row["labels"].append({"name": "phase:verification"})
            if endpoint == f"repos/{repo}/pulls/87":
                row.update(state="open", merged=False, merged_at=None, merge_commit_sha=None)
                row["base"]["sha"] = base
                if fault == "head":
                    row["head"]["sha"] = "0" * 40
            if fault == "comment" and endpoint.endswith("/issues/comments/7663023396"):
                row["body"] += "\nEdited after publication"
            if "/check-runs?" in endpoint:
                for run in row["check_runs"]:
                    run["pull_requests"] = [{"number": 87, "base": {"repo": {"full_name": repo}},
                                             "head": {"repo": {"full_name": repo}, "sha": head}}]
            if "/issues/86/comments?" in endpoint and isinstance(row, list) and len(row) < 100:
                row.extend(copy.deepcopy(published))
                if fault == "pointer":
                    # Expose the preceding valid pointer instead of the current
                    # one, as a stale or drifting pointer listing would.
                    row = [comment for comment in row if comment["id"] != 7663024349]
            if "/issues/comments/" in endpoint:
                for item in published:
                    if endpoint.endswith("/" + str(item["id"])):
                        row = copy.deepcopy(item)
            return row

        def run(optimized, gate):
            counts.update(gets=0, writes=0)
            endpoints.clear()
            # Both paths start with equally cold simulator caches. Simulator
            # subprocesses are excluded from the command metrics.
            git.cache_clear()
            object_response.cache_clear()
            output = io.StringIO()
            original_client = ReadContext.client
            started = time.perf_counter()
            with contextlib.ExitStack() as stack:
                stack.enter_context(patch.object(GitHub, "request", request))
                stack.enter_context(patch.object(ReadContext, "client", original_client if optimized else lambda _, g: g))
                stack.enter_context(patch.object(cli, "write_verification_result", return_value=None))
                stack.enter_context(patch.object(cli, "write_readiness", return_value=None))
                stack.enter_context(patch.object(cli, "verification_result_path", return_value=args.verification))
                stack.enter_context(patch.object(cli, "remote_branch_sha", return_value=head))
                context = stack.enter_context(read_operation())
                stack.enter_context(contextlib.redirect_stdout(output))
                client = GitHub(repo)
                try:
                    if gate == "scope":
                        from p_ases.implementation_scope import verify_scope_records
                        result = verify_scope_records(client, root, 86)
                    elif gate == "cutoff":
                        from p_ases.implementation_scope import _current_history, scope_records_for_commit
                        _, _, history, _ = _current_history(client, root, 86, allow_pending=False)
                        self.assertTrue(history.records)
                        first = history.records[0]
                        excluded = scope_records_for_commit(root, history, head, first["applied_comment_id"])
                        included = scope_records_for_commit(root, history, head, first["applied_comment_id"] + 1)
                        self.assertNotIn(first, excluded)
                        self.assertIn(first, included)
                        result = {"status": "PASS", "excluded": len(excluded), "included": len(included)}
                    elif gate == "phase":
                        result = module.reissue_phase_receipts(client, root, 86)
                    elif gate == "verification":
                        result = cli._calculate_verification(args, repo, root, client)[0].as_json()
                    elif gate == "acceptance":
                        result = cli._acceptance_recompute_saved(
                            args, repo, root, client, cli.read_acceptance_result(args.acceptance)).as_json()
                    else:
                        cli._delivery_readiness(args, repo, root, client)
                        result = json.loads(output.getvalue())
                except (ValueError, RuntimeError, OSError) as exc:
                    result = {"status": "ERROR", "error": type(exc).__name__, "reason": str(exc)}
                metrics = context.metrics.report()["counts"]
            self.assertEqual(counts["writes"], 0)
            measurements.append({"gate": gate, "optimized": optimized, "fault": fault,
                                 "wall_ms": round((time.perf_counter() - started) * 1000, 3),
                                 "gets": counts["gets"], "endpoints": dict(endpoints),
                                 "git_subprocesses": metrics.get("git_subprocesses", 0),
                                 "history": {k: v for k, v in metrics.items() if "history" in k},
                                 "writes": counts["writes"], "status": result.get("status"),
                                 "result_sha256": hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()})
            return result, counts["gets"]

        before, _ = run(False, "cutoff")
        after, _ = run(True, "cutoff")
        self.assertEqual(before, after)
        self.assertEqual(after["status"], "PASS", after)
        for gate in ("scope", "phase", "verification", "acceptance", "readiness"):
            with self.subTest(gate=gate):
                before, before_gets = run(False, gate)
                after, after_gets = run(True, gate)
                self.assertEqual(before, after)
                self.assertIn(after["status"], {"VERIFIED", "NOOP", "PASS"})
                self.assertLessEqual(after_gets, before_gets)
        for fault, gate in (("permission", "scope"), ("comment", "phase"), ("deleted", "phase"),
                            ("pointer", "scope"), ("head", "verification"), ("ambiguous", "scope")):
            with self.subTest(fault=fault, gate=gate):
                before, _ = run(False, gate)
                after, _ = run(True, gate)
                self.assertEqual(before, after)
                self.assertNotIn(after["status"], {"VERIFIED", "NOOP", "PASS"})
        if os.environ.get("PASES_GATE_REPLAY_REPORT"):
            Path(os.environ["PASES_GATE_REPLAY_REPORT"]).write_text(json.dumps(measurements, indent=2) + "\n")



class _RecordedTransport:
    """Thread-safe GET fixture behind an exact GitHub client."""

    def __init__(self, responses):
        self.responses = responses
        self.calls = []
        self.active = self.peak = 0
        self.delay = 0.0
        self.lock = threading.Lock()

    def request(self, method, endpoint, payload=None):
        with self.lock:
            self.calls.append((method, endpoint))
            self.active += 1
            self.peak = max(self.peak, self.active)
        try:
            time.sleep(self.delay)
            value = self.responses[endpoint]
            if isinstance(value, Exception):
                raise value
            return copy.deepcopy(value)
        finally:
            with self.lock:
                self.active -= 1

    def client(self):
        github = GitHub("owner/repo")
        github.request = self.request
        return github


class VerificationReadPassTests(unittest.TestCase):
    ISSUE = "repos/owner/repo/issues/7"
    OTHER = "repos/owner/repo/branches/work"

    def setUp(self):
        self.transport = _RecordedTransport({
            self.ISSUE: {"number": 7, "state": "open", "body": "contract", "comments": 1,
                         "labels": [{"name": "phase:design"}]},
            self.OTHER: {"name": "work", "commit": {"sha": "a" * 40}},
        })
        self.github = self.transport.client()

    def read(self, endpoint):
        return self.github.request("GET", endpoint)

    def test_repeated_reads_share_one_response_and_one_closing_reread(self):
        with verification_read_pass(self.github):
            first = self.read(self.ISSUE)
            first["labels"].clear()
            for _ in range(4):
                self.assertEqual("phase:design", self.read(self.ISSUE)["labels"][0]["name"])
            self.read(self.OTHER)
        self.assertEqual([("GET", self.ISSUE), ("GET", self.OTHER), ("GET", self.ISSUE)],
                         self.transport.calls)
        self.read(self.ISSUE)
        self.assertEqual(4, len(self.transport.calls))

    def test_changes_to_shared_evidence_block_the_pass(self):
        cases = {
            "issue body": (self.ISSUE, {"body": "changed"}),
            "label": (self.ISSUE, {"labels": [{"name": "phase:ready"}]}),
            "comment count": (self.ISSUE, {"comments": 2}),
            "branch HEAD": (self.OTHER, {"commit": {"sha": "b" * 40}}),
            "owner": ("repos/owner/repo", {"owner": {"id": 2, "login": "other"}}),
            "ADC pointer comment": ("repos/owner/repo/issues/7/comments?page=1&per_page=100",
                                    {"body": "pointer 2"}),
        }
        for name, (endpoint, change) in cases.items():
            with self.subTest(name):
                self.transport.responses.setdefault(endpoint, {
                    "full_name": "owner/repo", "default_branch": "main", "owner": {"id": 1, "login": "owner"},
                    "body": "pointer 1"})
                before = copy.deepcopy(self.transport.responses[endpoint])
                with self.assertRaisesRegex(PhaseEvidenceError, "changed during verification"):
                    with verification_read_pass(self.github):
                        self.read(endpoint)
                        self.read(endpoint)
                        self.transport.responses[endpoint] = {**before, **change}
                self.transport.responses[endpoint] = before

    def test_repository_counters_do_not_block_but_identity_does(self):
        endpoint = "repos/owner/repo"
        row = {"full_name": "owner/repo", "default_branch": "main", "id": 1, "pushed_at": "1", "open_issues_count": 1}
        for change, blocked in (({"pushed_at": "2", "open_issues_count": 5}, False), ({"id": 2}, True)):
            with self.subTest(change):
                self.transport.responses[endpoint] = dict(row)
                context = (self.assertRaises(PhaseEvidenceError) if blocked else contextlib.nullcontext())
                with context, verification_read_pass(self.github):
                    self.read(endpoint)
                    self.read(endpoint)
                    self.transport.responses[endpoint] = {**row, **change}

    def test_known_reads_fetch_current_values_in_parallel_without_carrying_responses(self):
        endpoints = [f"repos/owner/repo/issues/{number}" for number in range(100, 124)]
        self.transport.responses.update({name: {"value": "old"} for name in endpoints})
        known = set()
        with verification_read_pass(self.github, known):
            for name in endpoints:
                self.read(name)
        self.assertEqual(set(endpoints), known)
        self.assertEqual(1, self.transport.peak)
        self.transport.responses.update({name: {"value": "new"} for name in endpoints})
        self.transport.calls.clear()
        self.transport.delay = 0.01
        with verification_read_pass(self.github, known):
            self.assertEqual({"new"}, {self.read(name)["value"] for name in endpoints})
        self.assertEqual(len(endpoints), len(self.transport.calls))
        self.assertGreater(self.transport.peak, 1)
        self.assertLessEqual(self.transport.peak, 8)

    def test_failed_prefetch_or_closing_read_blocks_and_restores_the_client(self):
        original = self.github.request
        failure = GitHubError("GitHub API GET failed", status_code=403)
        self.transport.responses[self.OTHER] = failure
        with self.assertRaisesRegex(PhaseEvidenceError, "cannot be re-read"):
            with verification_read_pass(self.github, {self.OTHER}):
                self.fail("a pass must not start after a failed read")
        self.assertEqual(original, self.github.request)
        with self.assertRaisesRegex(PhaseEvidenceError, "cannot be re-read"):
            with verification_read_pass(self.github):
                self.read(self.ISSUE)
                self.read(self.ISSUE)
                self.transport.responses[self.ISSUE] = failure
        self.assertEqual(original, self.github.request)

    def test_failed_read_is_never_shared_as_a_result(self):
        self.transport.responses[self.OTHER] = GitHubError("unavailable")
        with verification_read_pass(self.github):
            for _ in range(2):
                with self.assertRaises(GitHubError):
                    self.read(self.OTHER)
        self.assertEqual(2, len(self.transport.calls))

    def test_writes_are_refused_inside_a_pass(self):
        with verification_read_pass(self.github):
            with self.assertRaisesRegex(GitHubError, "does not permit GitHub writes"):
                self.github.create_issue_comment(7, "body")
            with self.assertRaisesRegex(GitHubError, "does not permit GitHub writes"):
                self.github.replace_issue_labels(7, ["phase:ready"])
        self.assertEqual([], self.transport.calls)

    def test_nested_pass_joins_the_outer_pass(self):
        with verification_read_pass(self.github):
            self.read(self.ISSUE)
            with verification_read_pass(self.github):
                self.read(self.ISSUE)
            self.assertEqual(1, len(self.transport.calls))
        self.assertEqual(2, len(self.transport.calls))

    def test_restricted_client_keeps_its_own_reads(self):
        client = ReadOnlyGitHub("owner/repo")
        with verification_read_pass(client):
            client.verify_read_only_scope()

    def test_change_between_preflight_and_publication_never_posts(self):
        endpoint = f"{self.ISSUE}/comments?per_page=100&page=1"
        self.transport.responses[endpoint] = []
        decision = SimpleNamespace(payload={}, body=lambda: "body")
        passes = []

        def collect(github, *_args, **_kwargs):
            if passes:
                self.transport.responses[self.ISSUE]["labels"] = [{"name": "phase:ready"}]
            passes.append(1)
            issue = github.request("GET", self.ISSUE)
            adc = SimpleNamespace(pointer="pointer", contract=SimpleNamespace(sha256="c" * 64))
            return decision, issue, adc, "work", "a" * 40

        self.github.issue_comments = lambda _number: []
        with patch("p_ases.phase_evidence._collect_payload_once", side_effect=collect), \
                patch("p_ases.phase_evidence.refresh_adc_forward_generation_session"), \
                self.assertRaisesRegex(PhaseEvidenceError, "changed"):
            _publish_phase_evidence(self.github, Path("."), 7, Phase.REQUIREMENTS, Phase.SPECIFICATION)
        self.assertEqual(2, len(passes))
        self.assertEqual({"GET"}, {method for method, _endpoint in self.transport.calls})


class SavedReadNameTests(unittest.TestCase):
    """Saved names change only when reads happen, never what a check decides."""

    REPO = "repos/owner/repo"
    ISSUE = f"{REPO}/issues/7"
    PULL = f"{REPO}/pulls/9"
    SECRET = "ghp_" + "Z" * 36

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        (self.root / ".p_ases" / "state").mkdir(parents=True)
        self.path = self.root / ".p_ases" / "state" / "read-names" / "issue-7.json"
        self.transport = _RecordedTransport({
            self.ISSUE: {"number": 7, "state": "open", "body": f"approved {self.SECRET}"},
            self.PULL: {"number": 9, "head": {"sha": HEAD}},
            f"{self.REPO}/git/commits/{HEAD}": {"sha": HEAD},
            f"{self.REPO}/commits/{HEAD}/check-runs?per_page=100": {"total_count": 0},
            "user": {"id": 1, "login": "owner"},
        })
        self.github = self.transport.client()
        self.branch_calls = []
        patcher = patch("p_ases.git.remote_branch_sha", side_effect=self.branch)
        patcher.start()
        self.addCleanup(patcher.stop)

    def branch(self, _root, ref, remote="origin"):
        self.branch_calls.append((remote, ref))
        return HEAD

    def check(self, github, issue_number):
        """One verifier: the Issue must be open and the PR must keep its HEAD."""
        if github.request("GET", f"{self.REPO}/issues/{issue_number}")["state"] != "open":
            return "BLOCKED"
        pull = github.request("GET", self.PULL)
        github.request("GET", f"{self.REPO}/git/commits/{HEAD}")
        github.request("GET", f"{self.REPO}/commits/{HEAD}/check-runs?per_page=100")
        github.request("GET", "user")
        same = pull["head"]["sha"] == verification_reads.shared_remote_branch_sha(self.root, "work")
        return "PASS" if same else "BLOCKED"

    def run_command(self):
        self.transport.calls.clear()
        self.branch_calls.clear()
        with verification_reads.saved_read_names(self.root), \
                verification_reads.verification_read_pass(self.github, check="tests.check", issue_number=7):
            return self.check(self.github, 7)

    def document(self, **changes):
        value = {"schema": verification_reads.NAMES_SCHEMA, "repository": "owner/repo", "issue_number": 7,
                 "checks": {"tests.check": [self.ISSUE, self.PULL, "branch:work"]}}
        return {**value, **changes}

    def store(self, raw):
        self.path.parent.mkdir(exist_ok=True)
        self.path.write_bytes(raw if isinstance(raw, bytes) else json.dumps(raw).encode())

    def test_file_contains_names_only(self):
        self.assertEqual("PASS", self.run_command())
        raw = self.path.read_text(encoding="utf-8")
        self.assertEqual(self.document(checks={"tests.check": sorted([self.ISSUE, self.PULL, "branch:work"])}),
                         json.loads(raw))
        for value in (self.SECRET, HEAD, "approved", "open", "PASS"):
            self.assertNotIn(value, raw)

    def test_names_are_read_in_parallel_and_read_again_before_the_pass_ends(self):
        self.run_command()
        self.transport.delay = 0.01
        self.assertEqual("PASS", self.run_command())
        endpoints = [endpoint for _method, endpoint in self.transport.calls]
        self.assertEqual(2, endpoints.count(self.ISSUE))
        self.assertEqual(2, endpoints.count(self.PULL))
        self.assertEqual([("origin", "work")] * 2, self.branch_calls)
        self.assertGreater(self.transport.peak, 1)

    def test_parallel_reads_have_one_upper_bound(self):
        names = [f"{self.REPO}/issues/{number}" for number in range(100, 140)]
        self.transport.responses.update({name: {"state": "open"} for name in names})
        self.transport.delay = 0.005
        self.store(self.document(checks={"tests.check": names}))
        self.assertEqual("PASS", self.run_command())
        self.assertLessEqual(self.transport.peak, 8)

    def test_a_change_after_an_early_read_is_still_detected(self):
        self.run_command()
        original = self.check

        def change_then_check(github, issue_number):
            self.transport.responses[self.ISSUE] = {"number": 7, "state": "closed", "body": ""}
            return original(github, issue_number)

        self.check = change_then_check
        with self.assertRaisesRegex(GitHubError, "changed during verification"):
            self.run_command()

    def test_invalid_files_are_ignored(self):
        target = self.root / "elsewhere.json"
        target.write_text(json.dumps(self.document()), encoding="utf-8")
        other = "repos/other/repo/issues/7"
        cases = {
            "malformed": b"{",
            "not text": b"\xff\xfe",
            "deep nesting": b"[" * 100_000,
            "wrong shape": [],
            "extra field": self.document(verdict="PASS"),
            "other schema": self.document(schema="X"),
            "other repository": self.document(repository="owner/other"),
            "other issue": self.document(issue_number=8),
            "outside prefix": self.document(checks={"tests.check": [other]}),
            "prefix trick": self.document(checks={"tests.check": ["repos/owner/repository/issues/7"]}),
            "option": self.document(checks={"tests.check": ["--hostname=example.test"]}),
            "parent path": self.document(checks={"tests.check": [f"{self.REPO}/../../user"]}),
            "sha": self.document(checks={"tests.check": [f"{self.REPO}/commits/{HEAD}"]}),
            "branch option": self.document(checks={"tests.check": ["branch:--upload-pack=x"]}),
            "too many": self.document(checks={"tests.check": [f"{self.REPO}/issues/{n}" for n in range(verification_reads._MAX_NAMES + 1)]}),
            "oversized": json.dumps(self.document()).encode() + b" " * verification_reads._MAX_NAMES_BYTES,
        }
        for name, raw in cases.items():
            with self.subTest(name):
                self.store(raw)
                names = verification_reads.ReadNames(self.root)
                self.assertEqual([], names.hints("owner/repo", 7, "tests.check"))
                self.assertEqual("PASS", self.run_command())
                self.assertTrue(all(endpoint == "user" or endpoint.startswith(f"{self.REPO}/")
                                    for _method, endpoint in self.transport.calls))
        for link in ("file", "directory"):
            with self.subTest(symlink=link):
                if self.path.exists() or self.path.is_symlink():
                    self.path.unlink()
                if link == "file":
                    self.path.symlink_to(target)
                else:
                    self.path.parent.rmdir()
                    (self.root / "linked").mkdir()
                    (self.root / "linked" / self.path.name).write_bytes(target.read_bytes())
                    self.path.parent.symlink_to(self.root / "linked", target_is_directory=True)
                self.assertEqual([], verification_reads.ReadNames(self.root).hints("owner/repo", 7, "tests.check"))
                before = target.read_bytes()
                self.assertEqual("PASS", self.run_command())
                self.assertEqual(before, target.read_bytes())

    def test_obsolete_and_failing_names_do_not_change_the_verdict(self):
        gone = f"{self.REPO}/issues/404"
        self.transport.responses[gone] = GitHubError("GitHub API GET failed", status_code=404)
        self.store(self.document(checks={"tests.check": [gone, self.ISSUE, self.PULL, "branch:work"]}))
        self.assertEqual("PASS", self.run_command())
        self.assertNotIn(gone, self.path.read_text(encoding="utf-8"))
        for failure in (GitHubError("limit", status_code=403), GitHubError("network")):
            with self.subTest(str(failure)):
                self.store(self.document())
                good = self.transport.responses[self.PULL]
                self.transport.responses[self.PULL] = failure
                with self.assertRaises(GitHubError) as raised:
                    self.run_command()
                self.assertIs(failure, raised.exception)
                self.transport.responses[self.PULL] = good
                self.assertEqual("PASS", self.run_command())

    def test_unwritable_or_absent_state_does_not_change_the_result(self):
        with patch("p_ases.verification_reads.tempfile.mkstemp", side_effect=OSError("read-only")):
            self.assertEqual("PASS", self.run_command())
        self.assertFalse(self.path.exists())
        self.path.parent.rmdir()
        (self.root / ".p_ases" / "state").rmdir()
        self.assertEqual("PASS", self.run_command())
        self.assertEqual([], list((self.root / ".p_ases").iterdir()))

    def test_a_check_never_uses_the_names_of_another_check(self):
        self.store(self.document(checks={"tests.other": [self.ISSUE]}))
        names = verification_reads.ReadNames(self.root)
        self.assertEqual([self.ISSUE], names.hints("owner/repo", 7, "tests.other"))
        self.assertEqual([], names.hints("owner/repo", 7, "tests.check"))
        self.assertEqual([], names.hints("owner/repo", None, "tests.other"))

    def test_get_only_client_stays_unmodified_while_a_check_shares_its_reads(self):
        calls, seen = [], []

        def run(argv, **kwargs):
            calls.append(argv)
            return subprocess.CompletedProcess(argv, 0, '{"number": 7}', "")

        @verification_reads.verified_reads
        def check(github, issue_number):
            seen.append(github)
            reader.verify_read_only_scope()
            with self.assertRaisesRegex(GitHubError, "does not permit GitHub writes|permits GET requests only"):
                github.request("POST", "repos/owner/repo/issues/7/comments", {"body": "x"})
            with self.assertRaisesRegex(GitHubError, "query operations only"):
                github._graphql("mutation { x }", {})
            return [github.request("GET", "repos/owner/repo/issues/7") for _index in range(3)]

        reader = ReadOnlyGitHub("owner/repo")
        with patch("p_ases.github.subprocess.run", side_effect=run):
            self.assertEqual([{"number": 7}] * 3, check(reader, 7))
            self.assertEqual(2, len(calls))
            # The GET-only client itself performed every read.
            self.assertEqual(2, reader.api_metrics["api_calls"])
            self.assertIsNot(reader, seen[0])
            reader.verify_read_only_scope()
            reader.issue = lambda _number: None
            check(reader, 7)
        self.assertIs(reader, seen[1])

    def test_renewed_reads_are_fresh_and_a_change_before_them_blocks(self):
        def run(change_at):
            self.transport.responses[self.PULL] = {"number": 9, "state": "open"}
            with verification_reads.verification_read_pass(self.github):
                self.github.request("GET", self.PULL)
                if change_at == "before":
                    self.transport.responses[self.PULL] = {"number": 9, "state": "closed"}
                verification_reads.renew_verification_reads()
                if change_at == "after":
                    self.transport.responses[self.PULL] = {"number": 9, "state": "closed"}
                return self.github.request("GET", self.PULL)["state"]

        self.assertEqual("open", run(None))
        for change_at in ("before", "after"):
            with self.subTest(change_at=change_at), self.assertRaisesRegex(
                    GitHubError, "changed during verification"):
                run(change_at)
        verification_reads.renew_verification_reads()

    def test_only_a_merged_pull_request_may_change_its_computed_fields(self):
        for merged, field, value, blocked in (
                (True, "mergeable", None, False), (True, "mergeable_state", "unknown", False),
                (True, "updated_at", "later", False), (True, "merge_commit_sha", "b" * 40, True),
                (True, "state", "open", True), (False, "mergeable", None, True),
                (False, "mergeable_state", "dirty", True), (False, "updated_at", "later", True)):
            with self.subTest(merged=merged, field=field):
                row = {"number": 9, "state": "closed", "merged": merged, "merge_commit_sha": "a" * 40,
                       "mergeable": True, "mergeable_state": "clean", "updated_at": "now"}
                self.transport.responses[self.PULL] = row
                expected = (self.assertRaisesRegex(GitHubError, "changed during verification")
                            if blocked else contextlib.nullcontext())
                with expected, verification_reads.verification_read_pass(self.github):
                    self.github.request("GET", self.PULL)
                    self.github.request("GET", self.PULL)
                    self.transport.responses[self.PULL] = {**row, field: value}

    def test_a_failed_pass_saves_nothing_new(self):
        self.transport.responses[self.PULL] = GitHubError("unavailable")
        with self.assertRaises(GitHubError):
            self.run_command()
        self.assertFalse(self.path.exists())

    def test_diagnostics_count_the_calls_seen_by_the_transport(self):
        self.run_command()
        with command_metrics() as metrics:
            self.run_command()
        counts = metrics.report()["counts"]
        self.assertEqual(3, counts["prefetched_reads"])
        self.assertEqual(3, counts["closing_reads"])
        self.assertEqual(len(self.branch_calls), counts["remote_branch_reads"])
        self.assertEqual(3, counts["shared_reads"])


class VerifierBoundaryTests(unittest.TestCase):
    """Only read-only functions may run as one shared pass."""

    WRITES = re.compile(
        r"\bgithub\.(?:create_|replace_|merge_pull|close_issue|update_|delete_|add_|remove_)"
        r"|\bpush_branch|\b_post(?:_exception)?_once\(|\bpublish_adc\(")

    def test_no_decorated_verifier_writes_to_github_or_pushes(self):
        found = []
        for path in sorted((ROOT / "runtime" / "p_ases").glob("*.py")):
            source = path.read_text(encoding="utf-8")
            for node in ast.walk(ast.parse(source)):
                if isinstance(node, ast.FunctionDef) and any(
                        isinstance(item, ast.Name) and item.id == "verified_reads"
                        for item in node.decorator_list):
                    found.append(f"{path.stem}.{node.name}")
                    self.assertIsNone(self.WRITES.search(ast.get_source_segment(source, node)), found[-1])
                if isinstance(node, ast.With) and any(
                        isinstance(item.context_expr, ast.Call)
                        and getattr(item.context_expr.func, "id", "") in {
                            "verification_read_pass", "shared_read_pass", "get_only_read_pass"} for item in node.items):
                    self.assertIsNone(self.WRITES.search(ast.get_source_segment(source, node)), path.name)
        self.assertIn("owner_recovery.validate_exception_details", found)
        self.assertIn("current_epoch.read_current_epoch", found)

    def test_repeated_evaluations_renew_their_reads_before_the_last_check_and_before_saving(self):
        source = (ROOT / "runtime" / "p_ases" / "cli.py").read_text(encoding="utf-8")
        functions = {node.name: ast.get_source_segment(source, node) for node in ast.parse(source).body
                     if isinstance(node, ast.FunctionDef)}
        renew = "renew_verification_reads()"
        for name, first, last_check, save in (
                ("_delivery_readiness", "current_base_evidence = _current_base_evidence_for_pr(",
                 "final_issue = github.issue(", "write_readiness("),
                ("_delivery_final_checks", "_delivery_readiness(readiness_args",
                 "final_pr_binding = read_pr_binding(", "_write_immutable("),
                ("_user_review_evaluation", "snapshot = merge_feedback_history(",
                 "current_adc = verify_adc(", None)):
            with self.subTest(name=name):
                body = functions[name]
                self.assertIn(renew, body[body.index(first):body.index(last_check)])
                if save is not None:
                    self.assertIn(renew, body[body.index(last_check):body.index(save)])
        run = functions["_user_review_run"]
        self.assertLess(run.index("_user_review_evaluation("), run.index("write_feedback_snapshot("))

    def test_every_review_subject_is_read_in_one_get_only_pass(self):
        source = (ROOT / "runtime" / "p_ases" / "cli.py").read_text(encoding="utf-8")
        functions = {node.name: node for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)}
        guarded = {"_solo_owner_identity", "_read_user_review_relay_approval", "_read_user_review_rework_decision",
                   "_verified_rework_adc_control_ids", "_verified_bootstrap_additional_post_v5_feedback_event"}
        for outer, inner in (("_user_review_owner_context", "_user_review_owner_facts"),
                             ("_user_review_rework_context", "_user_review_rework_facts"),
                             ("_user_review_rework_recovery_context", "_user_review_rework_recovery_facts"),
                             ("_delivery_final_pass", "_delivery_final_checks")):
            with self.subTest(outer=outer):
                calls = [node for node in ast.walk(functions[outer]) if isinstance(node, ast.With)
                         and "get_only_read_pass(" in ast.get_source_segment(source, node.items[0].context_expr)]
                self.assertEqual(1, len(calls))
                self.assertIn(f"{inner}(", ast.get_source_segment(source, calls[0]))
                checked = [node for node in ast.walk(functions[inner]) if isinstance(node, ast.Call)
                           and isinstance(node.func, ast.Name) and node.func.id in guarded]
                self.assertTrue(checked)
                # The checks that require the GET-only client never receive the sharing client.
                self.assertEqual({"reader"}, {node.args[0].id for node in checked})

    def test_a_result_is_printed_only_after_its_reads_were_confirmed(self):
        from p_ases import cli

        transport = _RecordedTransport({"repos/owner/repo/issues/7": {"number": 7}})
        github = transport.client()

        def command(change):
            with verification_reads.verification_read_pass(github):
                for _read in range(2):
                    github.request("GET", "repos/owner/repo/issues/7")
                if change:
                    transport.responses["repos/owner/repo/issues/7"] = {"number": 7, "state": "closed"}
                print("PASS")
                return 0

        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(0, cli._result_after_reads(command)(False))
            with self.assertRaises(verification_reads.VerificationReadError):
                cli._result_after_reads(command)(True)
        self.assertEqual("PASS\n", output.getvalue())


class CombinedPassTests(unittest.TestCase):
    """Combined reads inside one command, over the real client and a synthetic GitHub."""

    REPO = "repos/owner/repo"
    ISSUE = f"{REPO}/issues/7"
    BLOCKED = "changed during verification|cannot be re-read"
    COMMENTS = f"{ISSUE}/comments?page=1&per_page=100"
    PULL = f"{REPO}/pulls/9"

    def setUp(self):
        from test_github_pr import GitHubServer

        self.server = GitHubServer()
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        (self.root / ".p_ases" / "state").mkdir(parents=True)
        patcher = patch("p_ases.github.subprocess.run", side_effect=self.server.run)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.command = "tests"

    def in_command(self, body):
        """Run one CLI command with its own client, as cli.main does."""
        with conditional_reads(), verification_reads.command_reads(self.command) as state, \
                verification_reads.saved_read_names(self.root):
            return body(GitHub("owner/repo"), state)

    def shared(self, github, check="tests.check"):
        return verification_reads.verification_read_pass(github, check=check, issue_number=7)

    def verify(self, github):
        """One verifier over the Issue, its comments, the pull request, a branch, and the owner."""
        issue = github.issue(7)
        rows = github.issue_comments(7)
        direct = [github.issue_comment(7, row["id"]) for row in rows]
        pull = github.pull_request(9)
        head = github.branch(pull["head"]["ref"])["commit"]["sha"]
        checks = {row["conclusion"] for row in github.check_runs_for_ref(head)}
        for field in ("id", "body", "created_at", "updated_at", "user", "issue_url"):
            self.assertEqual([row[field] for row in rows], [row[field] for row in direct])
        self.assertEqual("owner", github.authenticated_user()["login"])
        return (issue["body"], sorted(row["name"] for row in issue["labels"]), [row["body"] for row in rows],
                pull["head"]["sha"], head, checks)

    def pass_once(self, github, _state=None):
        with self.shared(github):
            return self.verify(github)

    @staticmethod
    def git(*arguments):
        with subprocess.Popen(["git", *arguments], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as process:
            return process.wait()

    def test_one_query_serves_a_check_and_one_confirms_it(self):
        plain = self.verify(GitHub("owner/repo"))
        before = self.server.count("GET")
        self.server.calls.clear()
        self.assertEqual(plain, self.in_command(self.pass_once))
        self.server.calls.clear()
        self.assertEqual(plain, self.in_command(self.pass_once))
        # Only the identity stays a REST resource. It is read, and read again at the end.
        self.assertEqual({"QUERY": 2, "GET": 2}, dict(Counter(kind for kind, _name in self.server.calls)))
        self.assertGreaterEqual(before, 8)

    def test_passes_without_a_write_between_them_share_one_confirmation(self):
        def body(github, _state):
            return [self.pass_once(github) for _index in range(4)]

        self.in_command(self.pass_once)
        self.server.calls.clear()
        self.assertEqual(1, len({repr(row) for row in self.in_command(body)}))
        self.assertEqual({"QUERY": 5, "GET": 5}, dict(Counter(kind for kind, _name in self.server.calls)))

    CHANGES = {
        "Issue body": lambda server: server.issues[7].update(body="changed"),
        "Issue state": lambda server: server.issues[7].update(state="closed"),
        "label": lambda server: server.issues[7].update(labels=["kind:single", "phase:ready"]),
        "parent added": lambda server: server.issues[7].update(parent=("owner/repo", 8)),
        "Sub-issue added": lambda server: server.issues[7].update(children=1),
        "comment edited": lambda server: server.comments[7][0].update(body="changed", updated=8),
        "comment deleted": lambda server: server.comments[7].pop(0),
        "comment added": lambda server: server.comments[7].append(server.comment(150, "new pointer")),
        "pull request HEAD": lambda server: server.pulls[9].update(
            head_sha="b" * 40, commits=[("b" * 40, [], "x")]),
        "pull request state": lambda server: server.pulls[9].update(state="closed"),
        "branch": lambda server: server.branches.update({"feature/work": f"{50:040x}"}),
        "branch deleted": lambda server: server.branches.pop("feature/work"),
        "check result": lambda server: server.pulls[9]["runs"][0].update(conclusion="failure"),
        "identity": lambda server: server.owner.update(id=5),
    }

    def test_a_change_after_any_read_blocks_the_pass(self):
        saved = copy.deepcopy((self.server.issues, self.server.comments, self.server.pulls,
                               self.server.branches, self.server.owner))

        def reset():
            (self.server.issues, self.server.comments, self.server.pulls,
             self.server.branches, self.server.owner) = copy.deepcopy(saved)

        for hinted in (False, True):
            for name, change in self.CHANGES.items():
                for moment in ("inside", "between"):
                    with self.subTest(name=name, moment=moment, hinted=hinted):
                        reset()
                        shutil.rmtree(self.root / ".p_ases" / "state" / "read-names", ignore_errors=True)
                        if hinted:
                            self.in_command(self.pass_once)

                        def body(github, _state, change=change, moment=moment):
                            if moment == "between":
                                self.pass_once(github)
                                change(self.server)
                                self.pass_once(github)
                            else:
                                with self.shared(github):
                                    self.verify(github)
                                    change(self.server)
                            github.create_issue_comment(7, "the dependent write")

                        with self.assertRaisesRegex(GitHubError, self.BLOCKED):
                            self.in_command(body)
                        self.assertEqual(0, self.server.count("POST"))

    def test_a_change_at_every_request_blocks_or_is_seen(self):
        """No position of a change lets a check finish with a value that is already old."""
        self.in_command(self.pass_once)
        self.server.calls.clear()
        self.in_command(self.pass_once)
        total = len(self.server.calls)
        for position in range(total + 1):
            with self.subTest(position=position):
                self.server.issues[7]["body"] = "body"
                self.server.calls.clear()

                def change(_kind, _name, position=position):
                    if len(self.server.calls) == position + 1:
                        self.server.issues[7]["body"] = "changed"

                self.server.before = change
                try:
                    result = self.in_command(self.pass_once)
                except GitHubError as exc:
                    self.assertRegex(str(exc), self.BLOCKED)
                    result = None
                self.server.before = None
                queries = [index for index, call in enumerate(self.server.calls) if call[0] == "QUERY"]
                if position <= queries[0]:
                    self.assertEqual("changed", result[0])
                elif position <= queries[-1]:
                    self.assertIsNone(result)
                else:
                    # The change follows the last read of the Issue.
                    self.assertEqual("body", result[0])

    def test_an_attempted_write_or_push_discards_every_earlier_value(self):
        def failing(argv, **options):
            if "POST" in argv:
                sys.audit("subprocess.Popen", argv[0], list(argv), None, None)
                return subprocess.CompletedProcess(argv, 1, "", "gh: HTTP 502")
            return self.server.run(argv, **options)

        def post(github):
            github.create_issue_comment(7, "written")

        def failed_post(github):
            with patch("p_ases.github.subprocess.run", side_effect=failing), self.assertRaises(GitHubError):
                github.create_issue_comment(7, "lost")

        def label(github):
            github.replace_issue_labels(7, ["phase:ready"])

        def push(_github):
            # subprocess.run is replaced here; the audit event comes from the process itself.
            self.assertNotEqual(0, self.git("-C", str(self.root), "push", "origin", "HEAD"))

        def other_client(_github):
            GitHub("owner/repo").create_issue_comment(8, "through another client")

        for write in (post, failed_post, label, push, other_client):
            with self.subTest(write=write.__name__):
                def body(github, state, write=write):
                    self.pass_once(github)
                    self.assertTrue(state.carried)
                    write(github)
                    self.assertFalse(state.carried)
                    self.server.issues[7]["body"] = f"after {write.__name__}"
                    return self.pass_once(github)

                self.assertEqual(f"after {write.__name__}", self.in_command(body)[0])

    def test_reads_do_not_discard_earlier_values(self):
        def body(github, state):
            self.pass_once(github)
            github.request("GET", self.ISSUE)
            self.assertEqual(0, self.git("--version"))
            self.assertTrue(state.carried)

        self.in_command(body)

    def test_a_comment_that_appears_after_a_write_is_read_directly(self):
        def body(github, _state):
            self.pass_once(github)
            created = github.create_issue_comment(7, "written")
            self.server.calls.clear()
            self.pass_once(github)
            direct = f"{self.REPO}/issues/comments/{created['id']}"
            self.assertEqual([direct] * 2, [name for _kind, name in self.server.calls if "/comments/" in name])
            self.server.calls.clear()
            self.pass_once(github)
            self.assertFalse([name for _kind, name in self.server.calls if "/comments/" in name])

        self.in_command(body)

    def test_a_new_comment_must_agree_in_its_list_and_its_direct_response(self):
        for change, list_first in itertools.product((
                {"body": "other"}, {"updated_at": "2026-12-01T00:00:59Z"},
                {"user": {"id": 9, "login": "x", "type": "User"}}, {}), (True, False)):
            with self.subTest(change, list_first=list_first):
                self.server.direct_change = {}

                def body(github, _state, change=change, list_first=list_first):
                    self.pass_once(github)
                    created = github.create_issue_comment(7, "written")
                    self.server.direct_change = change
                    reads = [lambda: github.issue_comments(7), lambda: github.issue_comment(7, created["id"])]
                    with self.shared(github):
                        # The comparison at the end finds a difference that the second order cannot show earlier.
                        for read in reads if list_first else reversed(reads):
                            read()

                if change:
                    with self.assertRaisesRegex(GitHubError, "changed during verification"):
                        self.in_command(body)
                else:
                    self.in_command(body)

    def test_a_new_comment_is_compared_with_a_list_that_is_read_after_a_renewal(self):
        for change in ({}, {"body": "other"}):
            with self.subTest(change):
                self.setUp()  # No earlier command saved the name of the list, so the list is read late.

                def body(github, _state, change=change):
                    created = github.create_issue_comment(7, "written")
                    self.server.direct_change = change
                    with self.shared(github):
                        github.issue_comment(7, created["id"])
                        verification_reads.renew_verification_reads()
                        # The renewed direct response is not loaded again, so only the end compares it with the list.
                        github.issue_comments(7)
                        github.issue_comment(7, created["id"])

                if change:
                    with self.assertRaisesRegex(GitHubError, "changed during verification"):
                        self.in_command(body)
                else:
                    self.in_command(body)

    def test_a_deleted_new_comment_blocks(self):
        def body(github, _state):
            created = github.create_issue_comment(7, "written")
            with self.shared(github):
                github.issue_comment(7, created["id"])
                self.server.comments[7].pop()

        with self.assertRaisesRegex(GitHubError, "cannot be re-read"):
            self.in_command(body)

    def test_a_completed_job_is_read_once_and_its_check_run_every_time(self):
        def check(github):
            run = github.check_run(509)
            return github.workflow_job_for_check_run(run)["created_at"]

        def body(github, _state):
            with self.shared(github):
                github.pull_request(9)
                check(github)
            github.create_issue_comment(7, "written")
            with self.shared(github):
                github.pull_request(9)
                check(github)
            jobs = [name for _kind, name in self.server.calls if "/actions/jobs/" in name]
            self.assertEqual(1, len(jobs))
            self.server.pulls[9]["runs"][0]["conclusion"] = "failure"
            github.create_issue_comment(7, "written again")
            with self.shared(github):
                github.pull_request(9)
                with self.assertRaisesRegex(GitHubError, "does not match the Check Run"):
                    check(github)

        self.in_command(body)

    def test_clients_with_one_authentication_share_fixed_results_and_confirm_live_ones(self):
        tree = f"{self.REPO}/git/trees/{'c' * 40}"
        comparison = f"{self.REPO}/compare/{'a' * 40}...{'b' * 40}"
        fixed = {tree: {"sha": "c" * 40, "tree": []}, comparison: {"status": "ahead"}}
        rest = self.server.rest
        self.server.rest = lambda name: fixed[name] if name in fixed else rest(name)

        def check(shared):
            shared.workflow_job(509)
            shared.request("GET", tree)
            shared.compare_commits("a" * 40, "b" * 40)
            shared.issue(7)

        def body(github, state):
            with self.shared(github):
                check(github)
            for _index in range(2):
                queries = self.server.count("QUERY")
                with verification_reads.get_only_read_pass(
                        ReadOnlyGitHub("owner/repo"), check="tests.reader", issue_number=7) as shared:
                    check(shared)
                    self.assertEqual(queries, self.server.count("QUERY"))
                # Each client reads the live Issue itself before its own pass ends.
                self.assertEqual(queries + 1, self.server.count("QUERY"))
            names = [name for kind, name in self.server.calls if kind == "GET"]
            self.assertEqual([1, 1, 1], [names.count(tree), names.count(comparison),
                                         sum("/actions/jobs/" in name for name in names)])
            self.assertEqual(1, len(state.carried))
            other = GitHub("owner/repo")
            other._admin_config_dir = str(self.root)
            with patch.object(GitHub, "_child_environment", return_value={}), self.shared(other):
                check(other)
            names = [name for kind, name in self.server.calls if kind == "GET"]
            self.assertEqual([2, 2], [names.count(tree), sum("/actions/jobs/" in name for name in names)])
            # A write discards the Git objects, but not a completed job.
            github.create_issue_comment(7, "written")
            with self.shared(github):
                check(github)
            names = [name for kind, name in self.server.calls if kind == "GET"]
            self.assertEqual([3, 2], [names.count(tree), sum("/actions/jobs/" in name for name in names)])

        self.in_command(body)

    def test_a_completed_job_of_one_authentication_does_not_settle_it_for_another(self):
        def body(github, _state):
            with self.shared(github):
                github.workflow_job(509)
            other = GitHub("owner/repo")
            other._admin_config_dir = str(self.root)
            self.server.jobs[509]["status"] = "in_progress"
            with patch.object(GitHub, "_child_environment", return_value={}), self.shared(other):
                self.assertEqual("in_progress", other.workflow_job(509)["status"])
                self.server.jobs[509]["status"] = "completed"

        with self.assertRaisesRegex(GitHubError, self.BLOCKED):
            self.in_command(body)

    def test_each_authentication_receives_its_own_completed_job(self):
        def body(github, _state):
            with self.shared(github):
                github.workflow_job(509)
            other = GitHub("owner/repo")
            other._admin_config_dir = str(self.root)
            self.server.jobs[509] = {**self.server.jobs[509], "runner_name": "visible to one authentication"}
            with patch.object(GitHub, "_child_environment", return_value={}), self.shared(other):
                self.assertIn("runner_name", other.workflow_job(509))
            with self.shared(github):
                self.assertNotIn("runner_name", github.workflow_job(509))

        self.in_command(body)

    def test_label_lists_agree_when_a_failed_combined_read_leaves_the_next_read_to_rest(self):
        def body(github, _state):
            with self.shared(github):
                before = github.issue(7)["labels"]
            github.create_issue_comment(7, "written")
            self.server.graphql_result = lambda _value: {"errors": [{"message": "failed"}]}
            with self.shared(github):
                after = github.issue(7)["labels"]
            self.assertNotEqual(type(before[0]), type(after[0]))
            self.assertEqual(before, after)
            self.assertEqual(["phase:design", "kind:single"], [label["name"] for label in after])

        self.in_command(body)

    def test_a_comparison_of_a_branch_name_is_a_live_result(self):
        self.assertTrue(verification_reads._is_git_object(f"{self.REPO}/compare/{'a' * 40}...{'b' * 40}"))
        for value in (f"main...{'b' * 40}", f"{'a' * 40}...main", f"{'a' * 40}...{'b' * 39}",
                      f"{'a' * 40}...{'b' * 40}?page=2"):
            self.assertFalse(verification_reads._is_git_object(f"{self.REPO}/compare/{value}"), value)

    def test_a_get_only_client_blocks_on_a_change_after_the_values_it_received(self):
        for name, change in self.CHANGES.items():
            with self.subTest(name):
                self.setUp()

                def body(github, _state, change=change):
                    self.pass_once(github)
                    change(self.server)
                    with verification_reads.get_only_read_pass(
                            ReadOnlyGitHub("owner/repo"), check="tests.reader", issue_number=7) as shared:
                        self.verify(shared)

                with self.assertRaises((GitHubError, AssertionError)):
                    self.in_command(body)

    def test_a_command_uses_one_get_only_client(self):
        self.assertIsNot(verification_reads.command_reader("owner/repo"),
                         verification_reads.command_reader("owner/repo"))

        def body(_github, _state):
            reader = verification_reads.command_reader("owner/repo")
            reader.verify_read_only_scope()
            self.assertIs(reader, verification_reads.command_reader("owner/repo"))
            self.assertIsNot(reader, verification_reads.command_reader("owner/other"))
            reader.request = lambda *_arguments: None
            fresh = verification_reads.command_reader("owner/repo")
            self.assertIsNot(reader, fresh)
            fresh.verify_read_only_scope()

        self.in_command(body)

    def test_an_unfinished_job_is_read_again(self):
        self.server.jobs[509].update(status="in_progress", conclusion=None, completed_at=None)

        def body(github, _state):
            for _index in range(2):
                with self.shared(github):
                    github.workflow_job(509)
                github.create_issue_comment(7, "written")

        self.in_command(body)
        self.assertEqual(4, sum("/actions/jobs/" in name for _kind, name in self.server.calls))

    def test_a_check_reads_only_what_the_same_check_of_the_same_command_used(self):
        def pull_only(github, _state):
            with self.shared(github, "tests.pull"):
                github.pull_request(9)

        self.in_command(self.pass_once)
        self.in_command(pull_only)
        self.command = "other"
        for body in (pull_only, pull_only):
            self.server.calls.clear()
            self.in_command(body)
            self.assertEqual(["QUERY", "QUERY"], [kind for kind, _name in self.server.calls])
            self.assertFalse(any("issueOrPullRequest" in query for _kind, query in self.server.calls))
        raw = json.loads((self.root / ".p_ases/state/read-names/issue-7.json").read_text(encoding="utf-8"))
        self.assertEqual({"tests:tests.check", "tests:tests.pull", "other:tests.pull"}, set(raw["checks"]))

    def test_a_failed_query_leaves_the_command_to_rest_with_the_same_result(self):
        plain = self.verify(GitHub("owner/repo"))
        process = subprocess.CompletedProcess
        for name, result in {
                "error": lambda value: {**value, "errors": [{"message": "x"}]},
                "limit": lambda _value: process([], 1, "", "gh: HTTP 403"),
                "empty": lambda _value: {"data": {}}}.items():
            with self.subTest(name):
                self.server.graphql_result = result
                self.server.calls.clear()
                self.assertEqual(plain, self.in_command(self.pass_once))
                self.assertEqual(1, self.server.count("QUERY"))

    def test_rest_and_combined_answers_confirm_each_other(self):
        """A query that fails only at the end is replaced by REST reads of the same evidence."""
        for change, blocked in ((None, False), ("changed", True)):
            with self.subTest(change):
                self.server.graphql_result = None
                self.server.issues[7]["body"] = "body"

                def body(github, _state, change=change):
                    with self.shared(github):
                        result = self.verify(github)
                        self.server.graphql_result = lambda value: {**value, "errors": [1]}
                        if change:
                            self.server.issues[7]["body"] = change
                        return result

                context = self.assertRaisesRegex(GitHubError, self.BLOCKED) if blocked else contextlib.nullcontext()
                with context:
                    self.in_command(body)

    def test_an_unusable_object_is_read_through_rest(self):
        self.server.issues[7]["body"] = ""
        self.server.comments[7][0]["user"] = None

        def body(github, _state):
            with self.shared(github):
                self.assertIsNone(github.issue(7)["body"])
                self.assertIsNone(github.issue_comments(7)[0]["user"])

        self.in_command(body)
        self.assertLessEqual({self.ISSUE, self.COMMENTS}, {name for _kind, name in self.server.calls})

    def test_an_unconverted_field_is_confirmed_by_rest_and_at_the_end(self):
        def body(github, _state, change=None, early=False):
            with self.shared(github):
                issue = github.issue(7)
                if early:
                    self.server.issues[7]["body"] = "changed"
                self.assertIsNone(issue.get("state_reason"))
                self.server.issues[7].update(change or {})

        self.in_command(body)
        self.assertIn(self.ISSUE, {name for _kind, name in self.server.calls})
        for options in ({"change": {"state": "closed"}}, {"early": True}):
            with self.subTest(options), self.assertRaisesRegex(GitHubError, "changed during verification"):
                self.server.issues[7].update(body="body", state="open")
                self.in_command(lambda github, state, options=options: body(github, state, **options))

    def test_a_bot_login_comes_from_rest_and_does_not_block_a_rest_closing_read(self):
        for login in ("helper[bot]", "Copilot"):
            for failing in (False, True):
                with self.subTest(login=login, failing=failing):
                    self.server.comments[7][1]["user"] = {**self.server.bot, "login": login}

                    def body(github, _state, failing=failing):
                        with self.shared(github):
                            user = github.issue_comments(7)[1]["user"]
                            before = self.server.count("GET")
                            self.assertEqual((2, "Bot"), (user["id"], user["type"]))
                            self.assertEqual(before, self.server.count("GET"))
                            if failing:
                                self.server.graphql_result = lambda _value: {"errors": [{"message": "failed"}]}
                            else:
                                self.assertEqual(login, user.get("login"))
                                self.assertEqual(before + 1, self.server.count("GET"))

                    self.addCleanup(setattr, self.server, "graphql_result", None)
                    self.in_command(body)
                    self.server.graphql_result = None

    def test_a_row_from_before_two_renewals_fails_as_a_github_error(self):
        def body(github, _state):
            with self.shared(github):
                issue = github.issue(7)
                for _renewal in range(2):
                    verification_reads.renew_verification_reads()
                with self.assertRaisesRegex(GitHubError, "replaced by a later read"):
                    issue.get("state_reason")

        self.in_command(body)

    def test_a_missing_resource_stays_a_rest_404(self):
        def body(github, _state):
            with self.shared(github), self.assertRaises(GitHubError) as raised:
                github.branch("absent")
            return raised.exception.status_code

        self.assertEqual(404, self.in_command(body))

    def test_verifier_queries_are_shared_and_confirmed(self):
        decision = {"value": "APPROVED"}
        query = "query($owner:String!){reviewDecision}"

        def result(value):
            return {"data": {"decision": decision["value"]}} if "reviewDecision" in self.server.calls[-1][1] else value

        self.server.graphql_result = result

        def body(github, _state, change=False):
            with self.shared(github):
                values = {github._graphql(query, {"owner": "o"})["decision"] for _index in range(3)}
                with self.assertRaisesRegex(GitHubError, "query operations only"):
                    github._graphql("mutation{x}", {})
                decision["value"] = "CHANGES_REQUESTED" if change else decision["value"]
                return values

        self.assertEqual({"APPROVED"}, self.in_command(body))
        self.assertEqual(2, self.server.count("QUERY"))
        with self.assertRaisesRegex(GitHubError, "changed during verification"):
            self.in_command(lambda github, state: body(github, state, True))

    def test_a_receipt_readback_is_one_pass_and_detects_other_bytes(self):
        body = module.PhaseDecision({**decision().payload, "repository": "owner/repo", "issue_number": 7}).body()

        def publish(github, state):
            identifier = github.create_issue_comment(7, body)["id"]
            self.server.calls.clear()
            state.identifier = identifier
            return module._readback(github, 7, identifier, body)

        self.assertEqual(body, self.in_command(publish).body())
        direct = f"{self.REPO}/issues/comments/"
        names = [name for kind, name in self.server.calls if kind == "GET"]
        # The new comment is read directly and confirmed once; its list comes from the combined read.
        self.assertEqual(2, sum(name.startswith(direct) for name in names))
        self.assertFalse([name for name in names if "/comments?" in name])
        self.assertLessEqual(self.server.count("QUERY"), 3)

        for name, change in {
            "direct": lambda row: self.server.direct_change.update(body=body + " "),
            "both": lambda row: row.update(body=body + " "),
            "edited": lambda row: row.update(updated=3),
        }.items():
            with self.subTest(name):
                self.setUp()

                def changed(github, _state, change=change):
                    identifier = github.create_issue_comment(7, body)["id"]
                    change(self.server.comments[7][-1])
                    module._readback(github, 7, identifier, body)

                with self.assertRaises(module.PhaseEvidenceError):
                    self.in_command(changed)

    def test_the_owner_identity_check_is_one_pass_before_the_operation(self):
        from p_ases.owner_consent import OwnerDecisionError, owner_identity, verified_exception_owner

        entered = []

        @verified_exception_owner
        def plan_recovery(github, issue_number):
            entered.append(owner_identity())

        def gate(github, issue_number):
            github.issue(issue_number)
            for row in github.issue_comments(issue_number):
                github.issue_comment(issue_number, row["id"])

        with patch("p_ases.phase_evidence._check_activation", side_effect=gate):
            self.in_command(lambda github, _state: plan_recovery(github, 7))
            self.assertEqual((77, 1), (entered[0].repository_id, entered[0].owner_id))
            self.assertEqual(0, self.server.count("GET"))

            entered.clear()
            for change in (lambda: self.server.owner.update(id=5),
                           lambda: self.server.comments[7][0].update(body="changed")):
                self.setUp()

                def late(github, issue_number, change=change):
                    gate(github, issue_number)
                    change()

                with patch("p_ases.phase_evidence._check_activation", side_effect=late), \
                        self.assertRaises((GitHubError, OwnerDecisionError)):
                    self.in_command(lambda github, _state: plan_recovery(github, 7))
            self.assertEqual([], entered)

    def test_an_owner_decision_readback_reports_a_change_as_a_decision_error(self):
        from p_ases import owner_consent

        def read(github):
            github.issue(7)
            self.server.issues[7].update(body="changed")

        def body(github, _state):
            owner_consent._decision_reads(read)(github)

        with self.assertRaisesRegex(owner_consent.OwnerDecisionError, "changed during verification"):
            self.in_command(body)

    def test_get_only_client_keeps_its_restrictions(self):
        def body(github, _state):
            self.pass_once(github)
            reader = ReadOnlyGitHub("owner/repo")
            self.server.calls.clear()
            for _index in range(2):
                with verification_reads.get_only_read_pass(reader, check="tests.reader", issue_number=7) as shared:
                    self.verify(shared)
                    reader.verify_read_only_scope()
                    with self.assertRaises(GitHubError):
                        shared.create_issue_comment(7, "x")
            reader.verify_read_only_scope()

        self.in_command(body)
        self.assertEqual({"QUERY", "GET"}, {kind for kind, _name in self.server.calls})

    def test_combined_reads_need_a_command_and_one_transport(self):
        self.pass_once(GitHub("owner/repo"))
        self.assertEqual(0, self.server.count("QUERY"))

        def body(github, _state):
            github.request = _RecordedTransport({self.ISSUE: {"number": 7}}).request
            with self.shared(github):
                github.issue(7)

        self.in_command(body)
        self.assertEqual(0, self.server.count("QUERY"))

    def test_the_operation_client_keeps_combined_reads(self):
        def body(github, _state):
            self.pass_once(operation_client(github))

        with read_operation():
            self.in_command(body)
        self.assertGreater(self.server.count("QUERY"), 0)

    def test_renewed_values_are_fresh_and_a_change_before_them_blocks(self):
        for change in (False, True):
            with self.subTest(change):
                def body(github, _state, change=change):
                    with self.shared(github):
                        self.verify(github)
                        if change:
                            self.server.issues[7]["body"] = "changed"
                        verification_reads.renew_verification_reads()
                        self.verify(github)

                context = self.assertRaisesRegex(GitHubError, self.BLOCKED) if change else contextlib.nullcontext()
                with context:
                    self.in_command(body)

    def test_reported_counts_equal_the_requests_of_the_transport(self):
        with command_metrics() as metrics:
            def body(github, _state):
                self.pass_once(github)
                github.create_issue_comment(7, "written")
                self.pass_once(github)

            self.in_command(body)
        counts = metrics.report()["counts"]
        self.assertEqual(self.server.count("GET"), counts["remote_rest"])
        self.assertEqual(self.server.count("QUERY"), counts["remote_graphql"])
        self.assertEqual(self.server.count("POST"), counts["remote_write"])
        self.assertEqual(counts["remote_graphql"], counts["combined_reads"])
        self.assertEqual(counts["combined_reads"], counts["combined_read_cost"])

    def test_only_exact_reads_count_as_reads(self):
        from p_ases.operation_metrics import remote_access

        for argv, expected in (
                (["gh", "api", "--method", "GET", "x"], "rest"), (["gh", "api", "graphql", "--input", "-"], "graphql"),
                (["gh", "api", "--method", "POST", "x"], "write"), (["gh", "api", "x"], "write"),
                (["gh", "auth", "login"], "write"), (["git", "-C", "x", "push", "origin"], "write"),
                (["git", "ls-remote", "origin"], None), (["python3", "push"], None), ([], None),
                (r'"C:\Program Files\Git\git.exe" push origin', "write"),
                (r'"C:\bin\gh.exe" api --method GET x', "rest")):
            with self.subTest(argv):
                self.assertEqual(expected, remote_access((None, argv, None, None)))

    def test_the_runtime_sends_no_mutation_and_copies_no_response_into_a_plain_row(self):
        for path in sorted((ROOT / "runtime" / "p_ases").glob("*.py")):
            source = path.read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"\bmutation\s*[({]", source), path.name)
        source = (ROOT / "runtime" / "p_ases" / "consumer_activation.py").read_text(encoding="utf-8")
        self.assertNotIn("{**row,", source)


class ConditionalReadTests(unittest.TestCase):
    """The fake server alone decides whether a representation is unchanged."""

    ENDPOINT = "repos/owner/repo/issues/7"

    def setUp(self):
        self.rows = {self.ENDPOINT: {"number": 7, "body": "one\n\ntwo"}}
        self.calls = []
        self.override = None
        patcher = patch("p_ases.github.subprocess.run", side_effect=self.run_gh)
        patcher.start()
        self.addCleanup(patcher.stop)
        with conditional_reads():
            self.github = GitHub("owner/repo")

    def run_gh(self, argv, **kwargs):
        tag = next((value.split(": ", 1)[1] for value in argv if value.startswith("If-None-Match: ")), None)
        self.calls.append((argv, tag, kwargs))
        if self.override is not None:
            code, output, error = self.override
            return subprocess.CompletedProcess(argv, code, output, error)
        body = json.dumps(self.rows[argv[4]])
        current = 'W/"' + hashlib.sha256(body.encode()).hexdigest() + '"'
        if tag == current:
            return subprocess.CompletedProcess(
                argv, 1, f"HTTP/2.0 304 Not Modified\nEtag: {current}\n\n", "gh: HTTP 304")
        return subprocess.CompletedProcess(argv, 0, f"HTTP/2.0 200 OK\nEtag: {current}\n\n{body}", "")

    def read(self):
        return self.github.request("GET", self.ENDPOINT)

    def test_unchanged_read_is_revalidated_and_returned_as_a_separate_copy(self):
        first = self.read()
        first["body"] = "caller change"
        self.assertEqual({"number": 7, "body": "one\n\ntwo"}, self.read())
        self.assertIsNone(self.calls[0][1])
        self.assertIsNotNone(self.calls[1][1])
        self.assertEqual(2, self.github.api_metrics["api_calls"])

    def test_changed_read_returns_the_new_body(self):
        self.read()
        self.rows[self.ENDPOINT]["body"] = "changed"
        self.assertEqual("changed", self.read()["body"])
        self.assertEqual("changed", self.read()["body"])

    def test_unrequested_or_mismatched_not_modified_is_not_evidence(self):
        self.override = (1, 'HTTP/2.0 304 Not Modified\nEtag: "x"\n\n', "gh: HTTP 304")
        with self.assertRaises(GitHubError):
            self.read()
        self.override = None
        self.read()
        self.override = (1, 'HTTP/2.0 304 Not Modified\nEtag: "x"\n\n', "gh: HTTP 304")
        with self.assertRaises(GitHubError):
            self.read()

    def test_failures_never_fall_back_to_the_held_body(self):
        cases = {
            "rate limit": (1, 'HTTP/2.0 403 Forbidden\n\n{"message":"limit"}', "gh: limit (HTTP 403)"),
            "missing": (1, 'HTTP/2.0 404 Not Found\n\n{}', "gh: Not Found (HTTP 404)"),
            "no headers": (0, '{"number": 7}', ""),
            "bad JSON": (0, 'HTTP/2.0 200 OK\nEtag: "y"\n\n{', ""),
            "transport": (1, "", "gh: network"),
        }
        for name, override in cases.items():
            with self.subTest(name):
                self.override = None
                self.read()
                self.override = override
                with self.assertRaises(GitHubError):
                    self.read()
                self.override = None
                self.read()
                self.assertIsNone(self.calls[-1][1])

    def test_status_code_is_preserved_for_callers(self):
        self.override = (1, "HTTP/2.0 404 Not Found\n\n{}", "gh: Not Found (HTTP 404)")
        with self.assertRaises(GitHubError) as raised:
            self.read()
        self.assertEqual(404, raised.exception.status_code)

    def test_auth_configurations_clients_and_writes_do_not_share_bodies(self):
        self.read()
        self.github._admin_config_dir = "/admin"
        self.read()
        self.assertIsNone(self.calls[-1][1])
        with conditional_reads():
            other = GitHub("owner/repo")
        other.request("GET", self.ENDPOINT)
        self.assertIsNone(self.calls[-1][1])
        self.override = (0, '{"id": 1}', "")
        self.github.request("POST", self.ENDPOINT + "/comments", {"body": "x"})
        self.assertEqual(["gh", "api", "--method", "POST", self.ENDPOINT + "/comments", "--input", "-"],
                         self.calls[-1][0])

    def test_clients_outside_a_command_keep_the_plain_transport(self):
        self.override = (0, '{"number": 7}', "")
        github = GitHub("owner/repo")
        self.assertEqual({"number": 7}, github.request("GET", self.ENDPOINT))
        self.assertEqual(["gh", "api", "--method", "GET", self.ENDPOINT], self.calls[-1][0])

    def test_read_only_client_revalidates_without_changing_its_scope(self):
        with conditional_reads():
            client = ReadOnlyGitHub("owner/repo")
        client.request("GET", self.ENDPOINT)
        client.request("GET", self.ENDPOINT)
        self.assertIsNotNone(self.calls[-1][1])
        client.verify_read_only_scope()


class LocalGitObjectTests(unittest.TestCase):
    FILES = {"docs/plain.md": b"one\ntwo\n", "docs/no-newline.md": b"one", "docs/blank.md": b"\n\n  x\n\n",
             "docs/crlf.md": b"one\r\ntwo\r\n", "docs/binary.bin": b"\x00\xff\r\n\x80", "docs/日本.md": "本文\n".encode()}
    RELIABLE = ("docs/plain.md", "docs/no-newline.md", "docs/日本.md")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, check=True, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE).stdout.decode().strip()

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.git("init", "-q")
        for key, value in (("user.name", "Test"), ("user.email", "test@example.invalid"),
                           ("core.autocrlf", "false"), ("commit.gpgsign", "false")):
            self.git("config", key, value)
        self.git("remote", "add", "origin", "https://github.com/owner/repo.git")
        for name, content in self.FILES.items():
            (self.root / name).parent.mkdir(exist_ok=True)
            (self.root / name).write_bytes(content)
        self.git("add", ".")
        self.git("commit", "-q", "-m", "fixture")
        self.commit = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", self.commit)
        self.calls = []

    def remote(self, _method, endpoint, payload=None):
        """Serve the same objects as GitHub, using binary Git output."""
        self.calls.append(endpoint)
        name = endpoint.rsplit("/", 1)[-1]
        if "/git/commits/" in endpoint:
            return {"sha": name, "tree": {"sha": self.git("rev-parse", name + "^{tree}")}}
        if "/git/trees/" in endpoint:
            rows = [row.split("\t", 1) for row in self.git("ls-tree", "-z", name).split("\0") if row]
            return {"sha": name, "truncated": False, "tree": [
                dict(zip(("mode", "type", "sha"), fields.split(" ")), path=path) for fields, path in rows]}
        path = unquote(endpoint.split("/contents/", 1)[1].split("?", 1)[0])
        content = self.FILES[path]
        blob = hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()
        return {"type": "file", "path": path, "encoding": "base64", "size": len(content),
                "sha": blob, "content": base64.b64encode(content).decode()}

    def read(self, *paths, commit=None, local=True, checkout=None):
        with patch.object(GitHub, "request", self.remote), read_operation():
            if local:
                use_local_objects(checkout or self.root)
            github = operation_client(GitHub("owner/repo"))
            return [github.regular_content_at_ref(path, commit or self.commit) for path in paths]

    def test_published_objects_need_no_github_read_and_return_equal_bytes(self):
        self.assertEqual([self.FILES[path] for path in self.RELIABLE], self.read(*self.RELIABLE))
        self.assertEqual([], self.calls)

    def test_commit_without_a_final_newline_is_read_locally(self):
        tree = self.git("rev-parse", "HEAD^{tree}")
        raw = f"tree {tree}\nauthor A <a@example.invalid> 1 +0000\ncommitter A <a@example.invalid> 1 +0000\n\nmerge"
        commit = subprocess.run(["git", "hash-object", "-t", "commit", "-w", "--stdin"], cwd=self.root, check=True,
                                input=raw.encode(), stdout=subprocess.PIPE).stdout.decode().strip()
        self.git("update-ref", "refs/remotes/origin/main", commit)
        self.assertEqual([b"one\ntwo\n"], self.read("docs/plain.md", commit=commit))
        self.assertEqual([], self.calls)

    def test_bytes_changed_by_text_conversion_are_read_from_github(self):
        self.assertEqual(list(self.FILES.values()), self.read(*self.FILES))
        self.assertTrue(self.calls)
        self.assertTrue(all("/contents/" in endpoint for endpoint in self.calls))
        self.assertFalse(any("plain.md" in endpoint for endpoint in self.calls))

    def test_other_origin_unpublished_commit_and_missing_checkout_use_github(self):
        cases = {
            "other origin": lambda: self.git("remote", "set-url", "origin", "https://github.com/other/repo.git"),
            "unpublished": lambda: self.git("update-ref", "-d", "refs/remotes/origin/main"),
        }
        for name, prepare in cases.items():
            with self.subTest(name):
                prepare()
                self.calls.clear()
                self.assertEqual([b"one\ntwo\n"], self.read("docs/plain.md"))
                self.assertEqual(4, len(self.calls))
                self.git("remote", "set-url", "origin", "https://github.com/owner/repo.git")
        self.calls.clear()
        self.assertEqual([b"one\ntwo\n"], self.read("docs/plain.md", checkout=self.root / "missing"))
        self.assertEqual(4, len(self.calls))

    def test_altered_local_objects_never_reach_the_caller(self):
        from p_ases import immutable_object_reads as reads
        original = reads.run_git
        for command, count in (("commit", 4), ("ls-tree", 2), ("blob", 1)):
            with self.subTest(command):
                def altered(root, *args):
                    output = original(root, *args)
                    if command == "ls-tree" and args[0] == "ls-tree":
                        return output.replace("100644", "100755").replace("docs", "docz")
                    if args[:2] == ("cat-file", command):
                        return output.replace("tree ", "tree 0", 1) + "forged"
                    return output
                self.calls.clear()
                with patch.object(reads, "run_git", altered):
                    self.assertEqual([b"one\ntwo\n"], self.read("docs/plain.md"))
                self.assertEqual(count, len(self.calls))

    def test_unsafe_paths_stay_rejected(self):
        blob = self.git("rev-parse", "HEAD:docs/plain.md")
        self.git("update-index", "--add", "--cacheinfo", f"120000,{blob},docs/link.md")
        self.git("commit", "-q", "-m", "link")
        commit = self.git("rev-parse", "HEAD")
        self.git("update-ref", "refs/remotes/origin/main", commit)
        for path in ("docs/link.md", "docs", "docs/absent.md"):
            with self.subTest(path), self.assertRaises(GitHubError):
                self.read(path, commit=commit)

    def test_without_a_selected_checkout_github_is_used(self):
        self.assertEqual([b"one\ntwo\n"], self.read("docs/plain.md", local=False))
        self.assertEqual(4, len(self.calls))


if __name__ == "__main__":
    unittest.main()
