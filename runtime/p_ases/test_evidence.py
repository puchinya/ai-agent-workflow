"""Link test items to executed test functions, and judge a stored list of test results.

The test map names the functions for each test item. The test results name what one
run executed. Neither can prove that a test checks enough; reviewers decide that.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Mapping

from .evidence_store import EvidenceRecord
from .verification_plan import REQ_ID, TEST_ID, PlanError, VerificationPlan

TEST_MAP_KIND = "test_map"
TEST_MAP_PATH = "docs/testing/test-map.json"
MATRIX_PATH = "docs/testing/traceability.md"
TEST_RESULTS_TYPE = "test_results"
TEST_OUTCOMES = {"PASS", "FAIL", "SKIPPED"}
STATES = ("mapped", "manual", "migrating")
TEST_NAME = re.compile(r"[^\s\x00-\x1f\x7f](?:[^\x00-\x1f\x7f]*[^\s\x00-\x1f\x7f])?")
SHA40 = re.compile(r"[0-9a-f]{40}")
MATRIX_LINK = re.compile(r"\[([^\[\]]+)\]\(")
HEADING_ID = re.compile(r"^ {0,3}#{1,6}[ \t]+(?:[0-9]+(?:\.[0-9]+)*[ \t]+)*([A-Za-z0-9._-]+)(?=\s|:|\||\(|$)", re.MULTILINE)
# The block that starts first wins, so a fence in a comment and a comment mark in a code block have no effect.
HIDDEN_BLOCK = re.compile(
    r"^ {0,3}(?:<!--.*?(?:-->[^\n]*|\Z)"
    r"|(`{3,})[^`\n]*$.*?(?:^ {0,3}\1`*[ \t]*$|\Z)"
    r"|(~{3,})[^\n]*$.*?(?:^ {0,3}\2~*[ \t]*$|\Z))", re.MULTILINE | re.DOTALL)


class TestEvidenceError(PlanError):
    __test__ = False


def _load(data: bytes, label: str) -> dict[str, Any]:
    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        value = dict(pairs)
        if len(value) != len(pairs):
            raise TestEvidenceError(f"{label} contains a repeated name")
        return value

    try:
        value = json.loads(data.decode("utf-8", errors="strict"), object_pairs_hook=unique)
    except TestEvidenceError:
        raise
    except (RecursionError, ValueError) as exc:
        raise TestEvidenceError(f"{label} is not valid JSON") from exc
    if not isinstance(value, dict):
        raise TestEvidenceError(f"{label} must be a JSON object")
    return value


def _name(value: Any, label: str) -> str:
    if not isinstance(value, str) or not TEST_NAME.fullmatch(value):
        raise TestEvidenceError(f"{label} must be one line of text")
    return value


@dataclass(frozen=True)
class TestMap:
    __test__ = False

    mapped: Mapping[str, tuple[str, ...]]
    manual: Mapping[str, str]
    migrating: frozenset[str]
    links: Mapping[str, frozenset[str]]

    def state(self, test_id: str) -> str | None:
        return next((name for name in STATES if test_id in getattr(self, name)), None)


def _matrix_links(matrix: bytes) -> dict[str, frozenset[str]]:
    """Return the test items that the traceability matrix links to each requirement."""
    try:
        text = matrix.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise TestEvidenceError("the traceability matrix is not valid text") from exc
    links: dict[str, set[str]] = {}
    for line in text.splitlines():
        cells = line.strip().split("|")
        if len(cells) < 3 or cells[0]:
            continue
        # Like the preflight, only the first cell names the requirement of a row.
        for requirement in filter(REQ_ID.fullmatch, MATRIX_LINK.findall(cells[1])):
            links.setdefault(requirement, set()).update(filter(TEST_ID.fullmatch, MATRIX_LINK.findall(line)))
    return {requirement: frozenset(items) for requirement, items in links.items()}


def linked_requirements(document: str, matrix: bytes) -> frozenset[str]:
    """Return the requirements whose linked test item has its own heading in the test specification."""
    defined = set(HEADING_ID.findall(HIDDEN_BLOCK.sub("", document)))
    return frozenset(requirement for requirement, items in _matrix_links(matrix).items() if items & defined)


def parse_test_map(data: bytes, matrix: bytes = b"") -> TestMap:
    value = _load(data, "test map")
    if set(value) != {"manual", "mapped", "migrating", "schema"} or value["schema"] != "PASES_TEST_MAP_V1":
        raise TestEvidenceError("test map has unknown or missing fields, or another schema")
    mapped, manual, migrating = value["mapped"], value["manual"], value["migrating"]
    if not isinstance(mapped, dict) or not isinstance(manual, dict) or not isinstance(migrating, list):
        raise TestEvidenceError("test map must contain the objects mapped and manual, and the list migrating")
    ids = [*mapped, *manual, *migrating]
    if any(not isinstance(item, str) or not TEST_ID.fullmatch(item) for item in ids):
        raise TestEvidenceError("test map contains an invalid test item ID")
    if len(set(ids)) != len(ids):
        raise TestEvidenceError("test map must give each test item exactly one state")
    for test_id, names in mapped.items():
        if not isinstance(names, list) or not names:
            raise TestEvidenceError(f"test map must name at least one test for {test_id}")
        for name in names:
            _name(name, f"each test of {test_id}")
        if len(set(names)) != len(names):
            raise TestEvidenceError(f"test map repeats a test of {test_id}")
    for test_id, reason in manual.items():
        _name(reason, f"the reason for the manual check of {test_id}")
    return TestMap({key: tuple(names) for key, names in mapped.items()}, dict(manual), frozenset(migrating),
                   _matrix_links(matrix))


@dataclass(frozen=True)
class TestResults:
    __test__ = False

    head_sha40: str
    command: tuple[str, ...]
    environment: str
    observed_at: str
    exit_status: int
    results: Mapping[str, str]


def parse_test_results(data: bytes) -> TestResults:
    value = _load(data, "test results")
    fields = {"command", "environment", "exit_status", "head_sha40", "observed_at", "results", "schema"}
    if set(value) != fields or value["schema"] != "PASES_TEST_RESULTS_V1":
        raise TestEvidenceError("test results have unknown or missing fields, or another schema")
    if not isinstance(value["head_sha40"], str) or not SHA40.fullmatch(value["head_sha40"]):
        raise TestEvidenceError("test results must name the full commit SHA")
    command = value["command"]
    if not isinstance(command, list) or not command or any(not isinstance(arg, str) or not arg for arg in command):
        raise TestEvidenceError("test results must name the command as a list of arguments")
    if type(value["exit_status"]) is not int:
        raise TestEvidenceError("test results must name the exit status")
    _name(value["environment"], "the environment of the test results")
    try:
        observed = datetime.fromisoformat(value["observed_at"].replace("Z", "+00:00"))
    except (AttributeError, ValueError) as exc:
        raise TestEvidenceError("test results must name the time in UTC") from exc
    if observed.utcoffset() != timedelta(0):
        raise TestEvidenceError("test results must name the time in UTC")
    results = value["results"]
    if not isinstance(results, dict) or not results:
        raise TestEvidenceError("test results list no test")
    for name, outcome in results.items():
        _name(name, "each name in the test results")
        if not isinstance(outcome, str) or outcome not in TEST_OUTCOMES:
            raise TestEvidenceError(f"test results contain an unknown outcome for {name}")
    return TestResults(value["head_sha40"], tuple(command), value["environment"], value["observed_at"],
                       value["exit_status"], dict(results))


def plan_problems(plan: VerificationPlan, test_map: TestMap | None) -> tuple[str, ...]:
    """Name every Plan entry that does not fit the state of its test item."""
    problems: list[str] = []
    groups: dict[tuple[str, str], list[Any]] = {}
    for entry in plan.entries:
        groups.setdefault((entry.req_id, entry.test_id), []).append(entry)
    if test_map is not None:
        for req_id in sorted({entry.req_id for entry in plan.entries}):
            linked = test_map.links.get(req_id, frozenset())
            planned = {test_id for req, test_id in groups if req == req_id}
            if not linked:
                problems.append(f"the traceability matrix links no test item to {req_id}")
            elif planned != linked:
                problems.append(f"{req_id} needs exactly the test items of the traceability matrix: "
                                + ", ".join(sorted(linked)))
    for (req_id, test_id), entries in sorted(groups.items()):
        state = None if test_map is None else test_map.state(test_id)
        listed = [entry for entry in entries if TEST_RESULTS_TYPE in entry.evidence_required]
        if state != "mapped" and listed:
            problems.append(f"{test_id} requires {TEST_RESULTS_TYPE} evidence, but the test map names no test for it")
        if test_map is None:
            continue
        if state is None:
            problems.append(f"the test map does not contain {test_id}")
        elif state == "mapped" and not listed:
            problems.append(f"{req_id} / {test_id} has mapped tests, so one entry must require "
                            f"{TEST_RESULTS_TYPE} evidence")
        elif state == "mapped" and any(not entry.command for entry in listed):
            problems.append(f"{req_id} / {test_id} has mapped tests, so a manual procedure cannot give "
                            f"{TEST_RESULTS_TYPE} evidence")
        elif state == "manual" and any(entry.command for entry in entries):
            problems.append(f"{test_id} is a manual check, so each entry must name a manual procedure")
        elif state == "migrating" and any(not entry.command for entry in entries):
            problems.append(f"{test_id} names a manual procedure, so the test map must list it as manual")
    return tuple(problems)


def state_report(plan: VerificationPlan, test_map: TestMap | None) -> dict[str, list[str]]:
    """List the requirements of the Plan by state. Without a map, all are migrating.

    A requirement with several test items gets its weakest state.
    """
    states: dict[str, set[str]] = {}
    for entry in plan.entries:
        state = None if test_map is None else test_map.state(entry.test_id)
        states.setdefault(entry.req_id, set()).add(state or "migrating")
    weakest = {req: max(found, key=STATES.index) for req, found in states.items()}
    return {name: sorted(req for req, state in weakest.items() if state == name) for name in STATES}


@dataclass(frozen=True)
class TestEvidence:
    """The frozen test map and the stored test results, by the digest of their bytes."""

    __test__ = False

    test_map: TestMap | None
    results: Mapping[str, bytes]


def results_match(record: EvidenceRecord, run: TestResults) -> bool:
    """Say whether the results name the same commit and run as the record."""
    return (run.head_sha40, run.command, run.environment, run.observed_at, run.exit_status) == (
        record.subject.pr_head_sha40, record.command, record.environment, record.observed_at, record.exit_status)


def judge_record(record: EvidenceRecord, test_id: str, evidence: TestEvidence
                 ) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return (failed, unproven) reasons for one test_results record."""
    names = () if evidence.test_map is None else evidence.test_map.mapped.get(test_id, ())
    if not names:
        return (), (f"the test map names no test for {test_id}",)
    data = evidence.results.get(record.output_sha256)
    if data is None or hashlib.sha256(data).hexdigest() != record.output_sha256:
        return (), (f"the stored test results are missing or changed: {test_id}",)
    try:
        run = parse_test_results(data)
    except TestEvidenceError as exc:
        return (), (f"the stored test results are invalid: {test_id}: {exc}",)
    if not results_match(record, run):
        return (), (f"the test results belong to another run or another HEAD: {test_id}",)
    failed = tuple(f"mapped test failed: {test_id} / {name}" for name in names if run.results.get(name) == "FAIL")
    unproven = tuple(f"mapped test was {'skipped' if name in run.results else 'not executed'}: {test_id} / {name}"
                     for name in names if run.results.get(name) not in {"PASS", "FAIL"})
    return failed, unproven
