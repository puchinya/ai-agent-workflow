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
            self.assertEqual(fixture.counts["blobs"], 1)
            second.regular_content_at_ref(fixture.paths[0], fixture.refs[0])
            self.assertEqual(fixture.counts["commits"], 2)
            self.assertEqual(fixture.counts["blobs"], 2)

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
            fixture.failures["blobs"] = {"sha": "0" * 40, "encoding": "base64", "content": ""}
            with self.assertRaises(GitHubError):
                github.regular_content_at_ref(fixture.paths[0], fixture.refs[0])
            del fixture.failures["blobs"]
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
            fixture.failures["blobs"] = {"sha": blob, "encoding": "base64",
                                         "content": base64.b64encode(b"wrong").decode()}
            with self.assertRaisesRegex(GitHubError, "differs"):
                github.regular_content_at_ref(fixture.paths[0], ref)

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


if __name__ == "__main__":
    unittest.main()
