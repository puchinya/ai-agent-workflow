from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases import phase_evidence as module  # noqa: E402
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


if __name__ == "__main__":
    unittest.main()
