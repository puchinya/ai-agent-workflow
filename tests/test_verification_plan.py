from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.acceptance import AcceptanceObservation, evaluate_acceptance
from p_ases.evidence_store import EvidenceError, EvidenceRecord, VerificationSubject, read_evidence, write_evidence
from p_ases.oracle_trace import (
    OracleDefinition, OracleTraceError, TestDefinition, trace_requirements,
    validate_plan_oracles, validate_plan_tests,
)
from p_ases.test_evidence import (
    TestEvidence, TestEvidenceError, parse_test_map, parse_test_results, plan_problems, state_report,
)
from p_ases.verification import (
    GateResult, RequiredCheckPolicy, VerificationError, VerificationResult,
    build_verification_result, evaluate_evidence, evaluate_required_checks,
    read_verification_result, required_check_fork_status, verify_final,
    write_verification_result,
)
from p_ases.verification_plan import (
    PlanEntry, PlanError, VerificationPlan, create_plan, entry_ref, read_plan,
    validate_plan_coverage,
)


ADC_SHA = "a" * 64
HEAD = "b" * 40
PLAN_INPUTS = (
    ("specification", "spec.md", "c" * 64),
    ("test_specification", "test.md", "d" * 64),
    ("oracle", "docs/specs/core.md", "e" * 64),
)


def entry(req="REQ-01", *, evidence=("result",), target="linux"):
    return PlanEntry(
        req_id=req, oracle_id="ORACLE-core", test_id="TEST-core", target=target,
        environment="ubuntu-py314", command=("/usr/bin/python", "-m", "unittest"),
        risk="high", acceptance="assert the independently specified invariant",
        evidence_required=evidence,
    )


def plan(entries=None):
    return create_plan(
        repository="octo/repo", issue_number=29, adc_comment_id=123,
        adc_sha256=ADC_SHA, source_digests=PLAN_INPUTS,
        entries=entries if entries is not None else (entry(),), required_req_ids=("REQ-01",),
    )


def oracle(*, derived=False, reqs=("REQ-01",)):
    return OracleDefinition(
        oracle_id="ORACLE-core", source_kind="frozen_specification", source_ref="docs/specs/core.md",
        source_sha256="e" * 64, expected_behavior="preserve the exact pointer predecessor",
        req_ids=reqs, derived_from_implementation=derived,
    )


def subject(p=None, *, head=HEAD):
    current = p or plan()
    return VerificationSubject("octo/repo", 29, 54, 123, ADC_SHA, current.sha256, head).validate()


def pr_association(number=54, *, base_repo="octo/repo", head_repo="octo/repo", head=HEAD):
    base_owner, base_name = base_repo.split("/")
    head_owner, head_name = head_repo.split("/")
    return [{
        "number": number,
        "base": {"repo": {"url": f"https://api.github.com/repos/{base_owner}/{base_name}"}, "sha": "c" * 40},
        "head": {"repo": {"url": f"https://api.github.com/repos/{head_owner}/{head_name}"}, "sha": head},
    }]


def evidence(p=None, *, outcome="PASS", evidence_type="result", head=HEAD, observed_at="2026-10-11T00:00:00Z"):
    current = p or plan()
    current_subject = subject(current, head=head)
    row = current.entries[0]
    return EvidenceRecord(
        subject=current_subject, entry_key=entry_ref(row), evidence_type=evidence_type,
        command=row.command, manual_procedure="", environment=row.environment,
        runner_source="local", observed_at=observed_at, outcome=outcome,
        exit_status=0 if outcome == "PASS" else 1, output_sha256="f" * 64,
    ).validate()


class VerificationPlanTests(unittest.TestCase):
    def test_plan_has_stable_digest_and_round_trips_canonical_bytes(self):
        first = plan()
        second = plan(tuple(reversed(first.entries)))
        self.assertEqual(first.sha256, second.sha256)
        self.assertEqual(read_plan(first.to_bytes()), first)

    def test_canonical_document_ids_round_trip_and_trace_without_renaming(self):
        canonical_entry = replace(entry("REQ-DOC-001"), oracle_id="ORA-DOC-001", test_id="TST-DOC-001")
        canonical_plan = create_plan(
            repository="octo/repo", issue_number=29, adc_comment_id=123, adc_sha256=ADC_SHA,
            source_digests=PLAN_INPUTS, entries=(canonical_entry,), required_req_ids=("REQ-DOC-001",),
        )
        self.assertEqual(read_plan(canonical_plan.to_bytes()), canonical_plan)
        self.assertEqual(canonical_plan.entries[0].req_id, "REQ-DOC-001")

        canonical_oracle = replace(
            oracle(reqs=("REQ-DOC-001",)), oracle_id="ORA-DOC-001",
            req_ids=("REQ-DOC-001",),
        )
        canonical_test = TestDefinition(
            test_id="TST-DOC-001", req_id="REQ-DOC-001", target="linux",
            source_ref="test.md", source_sha256="d" * 64,
        ).validate()
        self.assertEqual(OracleDefinition.from_dict(canonical_oracle.as_dict()), canonical_oracle)
        self.assertEqual(TestDefinition.from_dict(canonical_test.as_dict()), canonical_test)
        trace = trace_requirements(
            ("REQ-DOC-001",), canonical_plan.entries, {canonical_oracle.oracle_id: canonical_oracle},
        )
        self.assertEqual(trace.status, "PASS")
        validate_plan_oracles(canonical_plan, ("REQ-DOC-001",), {canonical_oracle.oracle_id: canonical_oracle})
        self.assertEqual(validate_plan_tests(canonical_plan, (canonical_test,)), (canonical_test,))
        with self.assertRaisesRegex(OracleTraceError, "mapping mismatch"):
            validate_plan_tests(canonical_plan, (replace(canonical_test, test_id="TST-DOC-002"),))
        with self.assertRaisesRegex(OracleTraceError, "duplicate"):
            validate_plan_tests(canonical_plan, (canonical_test, canonical_test))

    def test_canonical_ids_reject_malformed_undefined_missing_and_duplicate_mappings(self):
        for changes in (
            {"req_id": "REQ-DOC-0001"}, {"oracle_id": "ORA-doc-001"}, {"test_id": "TST-DOC-01"},
        ):
            with self.subTest(changes=changes), self.assertRaises(PlanError):
                replace(entry("REQ-DOC-001"), **changes).validate()
        canonical_entry = replace(entry("REQ-DOC-001"), oracle_id="ORA-DOC-001", test_id="TST-DOC-001")
        canonical_oracle = replace(
            oracle(reqs=("REQ-DOC-001",)), oracle_id="ORA-DOC-001", req_ids=("REQ-DOC-001",),
        )
        with self.assertRaisesRegex(OracleTraceError, "undefined Oracle IDs"):
            trace_requirements(("REQ-DOC-001",), (canonical_entry,), {"ORACLE-core": oracle()})
        with self.assertRaisesRegex(OracleTraceError, "does not define REQ-DOC-001"):
            trace_requirements(("REQ-DOC-001",), (canonical_entry,), {
                "ORA-DOC-001": replace(canonical_oracle, req_ids=("REQ-DOC-002",)),
            })
        with self.assertRaises(OracleTraceError):
            replace(canonical_oracle, req_ids=("REQ-DOC-001", "REQ-DOC-001")).validate()
        with self.assertRaises(OracleTraceError):
            trace_requirements(("REQ-DOC-001", "REQ-DOC-001"), (canonical_entry,), {
                "ORA-DOC-001": canonical_oracle,
            })

    def test_plan_rejects_empty_missing_or_unexpected_requirement_coverage(self):
        with self.assertRaises(PlanError):
            create_plan(repository="octo/repo", issue_number=29, adc_comment_id=123,
                        adc_sha256=ADC_SHA, source_digests=PLAN_INPUTS, entries=(),
                        required_req_ids=("REQ-01",))
        with self.assertRaises(PlanError):
            validate_plan_coverage(plan(), ("REQ-01", "REQ-02"))
        extra = entry("REQ-02", target="macos")
        with self.assertRaises(PlanError):
            create_plan(repository="octo/repo", issue_number=29, adc_comment_id=123,
                        adc_sha256=ADC_SHA, source_digests=PLAN_INPUTS,
                        entries=(entry(), extra), required_req_ids=("REQ-01",))

    def test_plan_requires_explicit_absolute_command_or_named_manual_procedure(self):
        with self.assertRaises(PlanError):
            replace(entry(), command=("python", "-m", "unittest")).validate()
        manual = replace(entry(), command=(), manual_procedure="Inspect the rendered artifact and record the observed state.")
        self.assertIs(manual.validate(), manual)
        with self.assertRaises(PlanError):
            replace(manual, manual_procedure="").validate()

    def test_plan_reader_rejects_digest_and_noncanonical_tampering(self):
        encoded = plan().to_bytes()
        with self.assertRaises(PlanError):
            read_plan(encoded.replace(b"REQ-01", b"REQ-02", 1))
        with self.assertRaises(PlanError):
            read_plan(encoded.rstrip(b"\n"))

    def test_oracle_trace_requires_independent_defined_oracles_and_exact_coverage(self):
        self.assertEqual(trace_requirements(("REQ-01",), (entry(),), {"ORACLE-core": oracle()}).status, "PASS")
        with self.assertRaises(OracleTraceError):
            trace_requirements(("REQ-01",), (entry(),), {})
        with self.assertRaises(OracleTraceError):
            trace_requirements(("REQ-01",), (entry(),), {"ORACLE-core": oracle(derived=True)})
        with self.assertRaises(OracleTraceError):
            trace_requirements(("REQ-01", "REQ-02"), (entry(),), {"ORACLE-core": oracle()})
        with self.assertRaises(OracleTraceError):
            validate_plan_oracles(plan(), ("REQ-01",), {"ORACLE-core": replace(oracle(), source_sha256="9" * 64)})

    def test_evidence_is_immutable_idempotent_and_exact_subject_bound(self):
        p = plan()
        item = evidence(p)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "evidence.json"
            self.assertEqual(write_evidence(path, item), item.evidence_sha256)
            self.assertEqual(write_evidence(path, item), item.evidence_sha256)
            self.assertEqual(read_evidence(path), item)
            with self.assertRaises(EvidenceError):
                write_evidence(path, replace(item, outcome="FAIL", exit_status=1))

    def test_evidence_store_rejects_symlink(self):
        p = plan()
        item = evidence(p)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "target.json"
            target.write_bytes(item.to_bytes())
            link = Path(directory) / "link.json"
            link.symlink_to(target)
            with self.assertRaises(EvidenceError):
                read_evidence(link)

    def test_evidence_evaluation_preserves_fail_skip_flaky_and_stale(self):
        p = plan()
        current_subject = subject(p)
        self.assertEqual(evaluate_evidence(p, current_subject, (evidence(p),)).status, "PASS")
        self.assertEqual(evaluate_evidence(p, current_subject, (evidence(p, outcome="FAIL"),)).status, "FAIL")
        self.assertEqual(evaluate_evidence(p, current_subject, (evidence(p, outcome="SKIPPED"),)).status, "BLOCKED")
        self.assertEqual(evaluate_evidence(p, current_subject, (evidence(p, outcome="FLAKY"),)).status, "CONCERNS")
        stale = evidence(p, head="c" * 40)
        self.assertEqual(evaluate_evidence(p, current_subject, (stale,)).status, "BLOCKED")
        self.assertEqual(evaluate_evidence(p, current_subject, ()).status, "BLOCKED")

    def test_latest_required_check_rerun_wins_and_app_head_are_bound(self):
        p = plan()
        current = subject(p)
        policy = RequiredCheckPolicy((("test (ubuntu, 3.14)", 789),))
        run = {"id": 1, "name": policy.checks[0][0], "head_sha": HEAD, "status": "completed",
               "conclusion": "success", "app": {"id": 789}, "pull_requests": pr_association()}
        self.assertFalse(required_check_fork_status(policy, (run,), subject=current, expected_repository="octo/repo"))
        passed = evaluate_required_checks(policy, (run,), subject=current, expected_repository="octo/repo",
                                          response_repository="octo/repo", head_sha40=HEAD, is_fork=False)
        self.assertEqual(passed.status, "PASS")
        newer_success = evaluate_required_checks(
            policy, (dict(run, id=2),), subject=current, expected_repository="octo/repo",
            response_repository="octo/repo", head_sha40=HEAD, is_fork=False,
        )
        self.assertEqual(newer_success.status, "PASS")
        self.assertNotEqual(passed.sha256, newer_success.sha256)
        failed_rerun = dict(run, id=2, conclusion="skipped")
        rejected = evaluate_required_checks(policy, (run, failed_rerun), subject=current, expected_repository="octo/repo",
                                           response_repository="octo/repo", head_sha40=HEAD, is_fork=False)
        self.assertEqual(rejected.status, "BLOCKED")

        wrong_app_latest = dict(run, id=3, app={"id": 999})
        rejected = evaluate_required_checks(policy, (run, wrong_app_latest), subject=current,
                                            expected_repository="octo/repo", response_repository="octo/repo",
                                            head_sha40=HEAD, is_fork=False)
        self.assertEqual(rejected.status, "BLOCKED")

        forked = dict(run, pull_requests=pr_association(head_repo="someone/fork"))
        self.assertTrue(required_check_fork_status(policy, (forked,), subject=current, expected_repository="octo/repo"))
        rejected = evaluate_required_checks(policy, (forked,), subject=current, expected_repository="octo/repo",
                                            response_repository="octo/repo", head_sha40=HEAD, is_fork=True)
        self.assertEqual(rejected.status, "BLOCKED")
        wrong_app = dict(run, app={"id": 999})
        rejected = evaluate_required_checks(policy, (wrong_app,), subject=current, expected_repository="octo/repo",
                                           response_repository="octo/repo", head_sha40=HEAD, is_fork=False)
        self.assertEqual(rejected.status, "BLOCKED")
        stale = evaluate_required_checks(policy, (run,), subject=current, expected_repository="octo/repo",
                                         response_repository="octo/repo", head_sha40="c" * 40, is_fork=False)
        self.assertEqual(stale.status, "BLOCKED")
        empty = evaluate_required_checks(RequiredCheckPolicy(()), (run,), subject=current, expected_repository="octo/repo",
                                         response_repository="octo/repo", head_sha40=HEAD, is_fork=False)
        self.assertEqual(empty.status, "BLOCKED")

    def test_final_verification_requires_checks_for_same_exact_subject(self):
        p = plan()
        current = subject(p)
        passing = GateResult("PASS", (), current)
        self.assertEqual(verify_final(p, current, (evidence(p),), passing).status, "PASS")
        self.assertEqual(verify_final(p, current, (evidence(p),), GateResult("PASS", ())).status, "BLOCKED")

    def test_final_verification_result_binds_required_check_policy_and_round_trips(self):
        p = plan()
        current = subject(p)
        checks = RequiredCheckPolicy((("test (ubuntu, 3.14)", 789),))
        passing = GateResult("PASS", (), current)
        result = build_verification_result(p, current, (evidence(p),), passing, checks)
        self.assertIsInstance(result, VerificationResult)
        self.assertEqual(result.status, "PASS")
        self.assertEqual(VerificationResult.from_bytes(result.to_bytes()), result)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "verification.json"
            self.assertEqual(write_verification_result(path, result), result.sha256)
            self.assertEqual(read_verification_result(path), result)
        changed_policy = RequiredCheckPolicy((("test (ubuntu, 3.14)", 790),))
        self.assertNotEqual(checks.sha256, changed_policy.sha256)

    def test_required_check_config_requires_explicit_trusted_app_id(self):
        with self.assertRaises(VerificationError):
            RequiredCheckPolicy.from_project_config({"branch": {"required_checks": [{"name": "ci"}]}})
        policy = RequiredCheckPolicy.from_project_config({
            "branch": {"required_checks": [{"name": "ci", "trusted_app_id": 789}]},
        })
        self.assertEqual(policy.checks, (("ci", 789),))

    def test_artifact_acceptance_requires_its_specific_independent_observations(self):
        p = plan()
        current = subject(p)
        passing = GateResult("PASS", (), current)
        criteria = AcceptanceObservation(
            "acceptance_criteria", current, HEAD, "PASS", "1" * 64, "acceptance.md#REQ-01",
        )
        spec = evaluate_acceptance(
            artifact_type="spec_change", subject=current, required_req_ids=("REQ-01",),
            mapped_req_ids=("REQ-01",), verification=passing, oracle_trace=passing,
            observations=(criteria,),
        )
        self.assertEqual(spec.status, "PASS")
        canonical_spec = evaluate_acceptance(
            artifact_type="spec_change", subject=current, required_req_ids=("REQ-DOC-001",),
            mapped_req_ids=("REQ-DOC-001",), verification=passing, oracle_trace=passing,
            observations=(replace(criteria, reference="acceptance.md#REQ-DOC-001"),),
        )
        self.assertEqual(canonical_spec.status, "PASS")
        docs = evaluate_acceptance(
            artifact_type="documentation_only", subject=current, required_req_ids=("REQ-01",),
            mapped_req_ids=("REQ-01",), verification=passing, oracle_trace=passing,
            observations=(criteria,),
        )
        self.assertEqual(docs.status, "BLOCKED")
        red = AcceptanceObservation("red_before", current, "c" * 40, "FAIL", "2" * 64, "before.json")
        green = AcceptanceObservation("green_after", current, HEAD, "PASS", "3" * 64, "after.json")
        bug = evaluate_acceptance(
            artifact_type="bug_fix", subject=current, required_req_ids=("REQ-01",),
            mapped_req_ids=("REQ-01",), verification=passing, oracle_trace=passing,
            observations=(red, green), baseline_sha40="c" * 40,
        )
        self.assertEqual(bug.status, "PASS")
        no_red = evaluate_acceptance(
            artifact_type="bug_fix", subject=current, required_req_ids=("REQ-01",),
            mapped_req_ids=("REQ-01",), verification=passing, oracle_trace=passing,
            observations=(green,), baseline_sha40="c" * 40,
        )
        self.assertEqual(no_red.status, "BLOCKED")



MAPPED = "test_demo.DemoTests.test_mapped"
OTHER = "test_demo.DemoTests.test_other"


def map_bytes(**changes):
    value = {"schema": "PASES_TEST_MAP_V1", "mapped": {}, "manual": {}, "migrating": []}
    return json.dumps({**value, **changes}).encode()


def results_bytes(row, outcomes, **changes):
    return json.dumps({
        "schema": "PASES_TEST_RESULTS_V1", "head_sha40": row.subject.pr_head_sha40, "command": list(row.command),
        "environment": row.environment, "observed_at": row.observed_at, "exit_status": row.exit_status,
        "results": outcomes, **changes}).encode()


def linked(data, selected):
    """Parse a map whose matrix links exactly the items of the Plan."""
    links = {}
    for row in selected.entries:
        links.setdefault(row.req_id, set()).add(row.test_id)
    return replace(parse_test_map(data), links=links)


class TestMapTests(unittest.TestCase):
    def test_only_a_map_with_one_state_for_each_item_is_accepted(self):
        good = parse_test_map(map_bytes(mapped={"TST-AA-001": [MAPPED]}, manual={"TST-AA-002": "needs a person"},
                                        migrating=["TST-AA-003"]))
        self.assertEqual([good.state(f"TST-AA-00{number}") for number in range(1, 5)],
                         ["mapped", "manual", "migrating", None])
        damaged = (
            b"[]", b"{", b"\xff", b"[" * 100_000, map_bytes(schema="PASES_TEST_MAP_V2"), map_bytes(extra=1),
            map_bytes(mapped=[]), map_bytes(manual=[]), map_bytes(migrating={}), map_bytes(migrating=[1]),
            map_bytes(migrating=["REQ-AA-001"]), map_bytes(mapped={"TST-AA-001": []}),
            map_bytes(mapped={"TST-AA-001": MAPPED}), map_bytes(mapped={"TST-AA-001": [""]}),
            map_bytes(mapped={"TST-AA-001": [MAPPED, MAPPED]}), map_bytes(mapped={"TST-AA-001": [1]}),
            map_bytes(manual={"TST-AA-001": " "}), map_bytes(migrating=["TST-AA-001", "TST-AA-001"]),
            map_bytes(mapped={"TST-AA-001": [MAPPED]}, migrating=["TST-AA-001"]),
            map_bytes(mapped={"TST-AA-001": [MAPPED]}, manual={"TST-AA-001": "a reason"}),
            b'{"schema": "PASES_TEST_MAP_V1", "manual": {}, "migrating": [], "mapped":'
            b' {"TST-AA-001": ["a"], "TST-AA-001": ["b"]}}',
        )
        for data in damaged:
            with self.subTest(data=data[:90]), self.assertRaises(TestEvidenceError):
                parse_test_map(data)

    def test_damaged_results_are_refused(self):
        row = evidence()
        self.assertEqual(parse_test_results(results_bytes(row, {MAPPED: "PASS"})).results, {MAPPED: "PASS"})
        for changes in ({"schema": "X"}, {"extra": 1}, {"head_sha40": "b" * 39}, {"head_sha40": None}, {"command": []},
                        {"command": "x"}, {"command": [1]}, {"environment": ""}, {"exit_status": True},
                        {"exit_status": None}, {"observed_at": "now"}, {"observed_at": None},
                        {"observed_at": "2026-10-11T00:00:00"}, {"observed_at": "2026-10-11T00:00:00+09:00"},
                        {"results": {}}, {"results": []}, {"results": {MAPPED: "OK"}}, {"results": {MAPPED: []}},
                        {"results": {"": "PASS"}}):
            with self.subTest(changes=changes), self.assertRaises(TestEvidenceError):
                parse_test_results(results_bytes(row, {MAPPED: "PASS"}, **changes))

    def test_a_plan_must_fit_the_state_of_each_item(self):
        suite, listed = entry(), entry(evidence=("test_results",))
        manual = replace(suite, command=(), manual_procedure="look at the screen")
        maps = {"mapped": {"mapped": {"TEST-core": [MAPPED]}}, "manual": {"manual": {"TEST-core": "needs a person"}},
                "migrating": {"migrating": ["TEST-core"]}, "unknown": {}}
        allowed = {("mapped", listed), ("manual", manual), ("migrating", suite), (None, suite), (None, manual)}
        for state in (*maps, None):
            test_map = None if state is None else linked(map_bytes(**maps[state]), plan())
            for row in (suite, listed, manual, replace(manual, evidence_required=("test_results",))):
                with self.subTest(state=state, row=row):
                    self.assertEqual(plan_problems(plan([row]), test_map) == (), (state, row) in allowed)
        # A live check of a mapped item may have its own entry beside the test run.
        live = entry(evidence=("e2e_verification",), target="live")
        self.assertEqual(plan_problems(plan([listed, live]), linked(map_bytes(**maps["mapped"]), plan())), ())

    def test_a_plan_accepts_the_map_as_its_only_other_source_kind(self):
        digests = plan().source_digests
        for kind, accepted in (("test_map", True), ("other", False)):
            selected = replace(plan(), source_digests=tuple(sorted((*digests, (kind, "map.json", "a" * 64)))))
            with self.subTest(kind=kind):
                if accepted:
                    self.assertEqual(read_plan(selected.to_bytes()), selected)
                else:
                    with self.assertRaises(PlanError):
                        selected.validate()

    def test_a_plan_still_needs_each_source_kind(self):
        digests = plan().source_digests
        for kind in ("specification", "test_specification", "oracle"):
            for extra in ((), (("test_map", "map.json", "a" * 64),)):
                rows = tuple(sorted((*(row for row in digests if row[0] != kind), *extra)))
                with self.subTest(kind=kind, extra=extra), self.assertRaisesRegex(PlanError, f"missing.*: {kind}$"):
                    replace(plan(), source_digests=rows).validate()

    def test_a_plan_needs_exactly_the_items_of_the_matrix(self):
        matrix = (b"| [REQ-AA-001](a#b) | [DES-AA-001](a#b) | [ORA-AA-001](a#b) | [TST-AA-001](a#b) | [t](x) |\n"
                  b"| [REQ-AA-001](a#b) | [DES-AA-001](a#b) | [ORA-AA-002](a#b) | [TST-AA-002](a#b) | [t](x) |\n"
                  b"text [REQ-AA-001](a#b) [TST-AA-003](a#b)\n"
                  b"text | [REQ-AA-001](a#b) | [TST-AA-003](a#b) |\n"
                  b"  | [REQ-01](a#b) | see [REQ-AA-001](a#b) | [TEST-core](a#b) |\n")
        names = ["TST-AA-001", "TST-AA-002", "TST-AA-003"]
        test_map = parse_test_map(map_bytes(migrating=names), matrix)
        self.assertEqual(test_map.links, {"REQ-AA-001": {"TST-AA-001", "TST-AA-002"}, "REQ-01": {"TEST-core"}})

        def problems(req, *tests):
            rows = [replace(entry(req), test_id=test) for test in tests]
            return plan_problems(replace(plan(), entries=tuple(sorted(rows, key=entry_ref))).validate(), test_map)

        self.assertEqual(problems("REQ-AA-001", *names[:2]), ())
        for tests in (names[:1], names[1:], names, names[2:]):
            with self.subTest(tests=tests):
                self.assertIn("needs exactly the test items", " ".join(problems("REQ-AA-001", *tests)))
        self.assertIn("links no test item to REQ-AA-002", " ".join(problems("REQ-AA-002", names[0])))
        with self.assertRaises(TestEvidenceError):
            parse_test_map(map_bytes(), b"\xff")

    def test_the_states_are_listed_separately(self):
        def item(req, test):
            return replace(entry(req), test_id=test)
        rows = replace(plan(), entries=tuple(sorted([item("REQ-01", "TEST-A"), item("REQ-02", "TEST-B"), item("REQ-03", "TEST-C"),
                     item("REQ-04", "TEST-A"), item("REQ-04", "TEST-C"), item("REQ-05", "TEST-A"),
                     item("REQ-05", "TEST-B")], key=entry_ref))).validate()
        test_map = parse_test_map(map_bytes(mapped={"TEST-A": [MAPPED]}, manual={"TEST-B": "needs a person"},
                                            migrating=["TEST-C"]))
        self.assertEqual(state_report(rows, test_map), {
            "mapped": ["REQ-01"], "manual": ["REQ-02", "REQ-05"], "migrating": ["REQ-03", "REQ-04"]})
        self.assertEqual(state_report(rows, None), {
            "mapped": [], "manual": [], "migrating": [f"REQ-0{number}" for number in range(1, 6)]})


class JudgeTests(unittest.TestCase):
    def judge(self, results=None, *, data=None, stored=True, test_map=None, outcome="PASS", **changes):
        selected = plan([entry(evidence=("test_results",))])
        row = evidence(selected, evidence_type="test_results", outcome=outcome)
        if data is None:
            data = results_bytes(row, {MAPPED: "PASS"} if results is None else results, **changes)
        digest = hashlib.sha256(data).hexdigest()
        row = replace(row, output_sha256=digest)
        test_map = linked(test_map or map_bytes(mapped={"TEST-core": [MAPPED]}), selected)
        kept = {True: {digest: data}, False: {}, "changed": {digest: data + b" "}}[stored]
        return evaluate_evidence(selected, subject(selected), (row,), TestEvidence(test_map, kept))

    def test_only_a_passing_mapped_test_gives_pass(self):
        self.assertEqual(self.judge({MAPPED: "PASS", OTHER: "FAIL"}).status, "PASS")
        for results, status, word in (
                ({MAPPED: "FAIL", OTHER: "PASS"}, "FAIL", "failed"),
                ({MAPPED: "SKIPPED", OTHER: "PASS"}, "BLOCKED", "skipped"),
                ({OTHER: "PASS"}, "BLOCKED", "not executed"),
                ({MAPPED + "_renamed": "PASS"}, "BLOCKED", "not executed")):
            with self.subTest(results=results):
                result = self.judge(results)
                self.assertEqual(result.status, status)
                self.assertEqual(result.reasons, (f"mapped test {'' if status == 'FAIL' else 'was '}{word}: "
                                                  f"TEST-core / {MAPPED}",))
        failed = self.judge({MAPPED: "FAIL", OTHER: "PASS"}, outcome="FAIL")
        self.assertEqual(failed.status, "FAIL")
        self.assertIn(f"mapped test failed: TEST-core / {MAPPED}", failed.reasons)
        # Another failing test fails the run, and no mapped test is named.
        other = self.judge({MAPPED: "PASS", OTHER: "FAIL"}, outcome="FAIL")
        self.assertEqual((other.status, len(other.reasons)), ("FAIL", 1))
        both = self.judge({MAPPED: "PASS"}, test_map=map_bytes(mapped={"TEST-core": [MAPPED, OTHER]}))
        self.assertEqual(both.status, "BLOCKED")

    def test_a_plan_that_avoids_the_mapped_tests_gives_no_pass(self):
        # The Plan names other evidence for a mapped item, or an item that the matrix does not link.
        selected = plan()
        row = evidence(selected)
        test_map = linked(map_bytes(mapped={"TEST-core": [MAPPED]}), selected)
        self.assertEqual(evaluate_evidence(selected, subject(selected), (row,), TestEvidence(test_map, {})).status,
                         "BLOCKED")
        test_map = replace(linked(map_bytes(migrating=["TEST-core"]), selected), links={"REQ-01": {"TEST-other"}})
        self.assertEqual(evaluate_evidence(selected, subject(selected), (row,), TestEvidence(test_map, {})).status,
                         "BLOCKED")

    def test_other_runs_and_changed_results_give_no_pass(self):
        self.assertEqual(self.judge().status, "PASS")
        for changes in ({"stored": False}, {"stored": "changed"}, {"data": b"{}"}, {"head_sha40": "c" * 40},
                        {"command": ["/other"]}, {"environment": "other"}, {"exit_status": 1},
                        {"observed_at": "2026-10-11T00:00:01Z"}):
            with self.subTest(changes=changes):
                self.assertEqual(self.judge(**changes).status, "BLOCKED")

    def test_migrating_and_manual_requirements_keep_the_earlier_rule(self):
        for selected, test_map in (
                (plan(), map_bytes(migrating=["TEST-core"])),
                (plan([replace(entry(), command=(), manual_procedure="look at the screen")]),
                 map_bytes(manual={"TEST-core": "needs a person"}))):
            row = replace(evidence(), subject=subject(selected))
            if selected.entries[0].manual_procedure:
                row = replace(row, command=(), manual_procedure="look at the screen", runner_source="manual",
                              exit_status=None)
            held = TestEvidence(linked(test_map, selected), {})
            self.assertEqual(evaluate_evidence(selected, subject(selected), (row,), held).status, "PASS")
            self.assertEqual(evaluate_evidence(selected, subject(selected), (row,)).status, "PASS")
            self.assertEqual(evaluate_evidence(selected, subject(selected), (), held).status, "BLOCKED")
        # A Plan that needs test results gives no PASS without a map.
        selected = plan([entry(evidence=("test_results",))])
        row = evidence(selected, evidence_type="test_results")
        self.assertEqual(evaluate_evidence(selected, subject(selected), (row,)).status, "BLOCKED")


class SavedRecordTests(unittest.TestCase):
    def test_fixed_records_keep_their_bytes_and_digests(self):
        selected = plan()
        self.assertEqual(read_plan(selected.to_bytes()), selected)
        self.assertEqual(
            (selected.sha256, evidence(selected).evidence_sha256),
            ("b8b8d5071b92f40b2d610e4339b94b73fe40822fe30d69ab97838f547f164d12",
             "166541d7f5b0c6a9cd48fb90f96fd7343ed1d313e919da4d868a9a2de790721b"))


if __name__ == "__main__":
    unittest.main()
