"""Build the input of a Verification Plan from the traceability matrix (REQ-RUN-001).

The matrix already names the specification, the Oracle, and the test items of each requirement, so an
agent does not write them again. The result is an input file: ``verification plan`` and ``delivery run``
check it as they check an input that was written by hand.
"""

from __future__ import annotations

import os
import posixpath
import re
import shlex
import shutil
import sys
from typing import Any, Callable, Iterable

from .test_evidence import (
    HEADING_ID, HIDDEN_BLOCK, MATRIX_PATH, TEST_MAP_KIND, TEST_MAP_PATH, TEST_RESULTS_TYPE, TestMap,
)
from .verification_plan import ORACLE_ID, REQ_ID, TEST_ID, PlanError

LINK = re.compile(r"\[([^\[\]]+)\]\(([^()#\s]*)#[^()\s]*\)")
SECTION_END = re.compile(r"^(?: {0,3}#{1,6}[ \t]|<a id=)", re.MULTILINE)
UNIT_SUITE = "unit_suite"


def command_words(text: str) -> tuple[str, ...]:
    """Split one command as a POSIX shell does. The Plan needs the absolute path of the program.

    A first word ``python`` names the running interpreter."""
    try:
        words = shlex.split(text)
    except ValueError as exc:
        raise PlanError(f"the command cannot be split into words: {exc}") from exc
    if not words or not all(words):
        raise PlanError("a command needs at least one word, and no word may be empty")
    if words[0] in {"python", "python3"}:
        words[0] = sys.executable
    elif not os.path.isabs(words[0]):
        found = None if re.search(r"[/\\]", words[0]) else shutil.which(words[0])
        if found is None:
            raise PlanError(f"the program was not found: {words[0]}; give its name on the PATH or its absolute path")
        words[0] = os.path.abspath(found)
    return tuple(words)


def check_option(text: str) -> tuple[str, str]:
    """Split ``KIND=TEXT`` of ``--check``, ``--check-tests``, or ``--manual-check``."""
    kind, separator, value = text.partition("=")
    if not separator or re.fullmatch(r"[a-z][a-z0-9_]*", kind) is None or not value.strip():
        raise PlanError("a check must have the form KIND=TEXT")
    return kind, value.strip()


def _section(document: str, identifier: str, source: str) -> str:
    """Return the text under the heading of one Oracle or test item, on one line.

    A heading inside a comment or a code block is no heading, but a code block belongs to the text.
    """
    visible = HIDDEN_BLOCK.sub(lambda match: re.sub(r"[^\n]", " ", match.group()), document)
    for match in HEADING_ID.finditer(visible):
        if match.group(1) != identifier:
            continue
        line_end = visible.find("\n", match.end())
        start = len(visible) if line_end < 0 else line_end + 1
        end = SECTION_END.search(visible, start)
        shown = HIDDEN_BLOCK.sub(lambda match: "" if match.group().lstrip().startswith("<!--") else match.group(),
                                 document[start:end.start() if end else None])
        if text := " ".join(shown.split()):
            return text
        break
    raise PlanError(f"{source} has no text under the heading of {identifier}")


def _matrix_rows(matrix: str) -> dict[str, list[dict[str, dict[str, str]]]]:
    """Return the linked files of each requirement row: the specification, the Oracles, and the test items."""
    folder, rows = posixpath.dirname(MATRIX_PATH), {}
    for line in matrix.splitlines():
        cells = line.strip().split("|")
        if len(cells) < 3 or cells[0]:
            continue

        def links(text: str, pattern: re.Pattern[str]) -> dict[str, str]:
            return {name: posixpath.normpath(posixpath.join(folder, target)) if target else MATRIX_PATH
                    for name, target in LINK.findall(text) if pattern.fullmatch(name)}

        for requirement, specification in links(cells[1], REQ_ID).items():
            rest = "|".join(cells[2:])
            rows.setdefault(requirement, []).append({
                "specification": {requirement: specification},
                "oracles": links(rest, ORACLE_ID), "tests": links(rest, TEST_ID)})
    return rows


def _chosen_tests(
    kind: str, text: str, contract: list[str], mapped: dict[str, list[tuple[str, str, str]]], test_map: TestMap | None,
) -> list[tuple[str, tuple[str, str, str], list[str]]]:
    """Return each test item of a requirement with its named tests that give evidence of another kind.

    Only a mapped test is accepted. The ``test_results`` entry of the same item then proves that the test ran and
    passed at this HEAD, so a missing, skipped, or failed test never gives a passing Verification.
    """
    names = list(dict.fromkeys(name.strip() for name in text.split(",")))
    chosen, used = [], set()
    for requirement in contract:
        items = [(item, [name for name in names if name in test_map.mapped[item[1]]])
                 for item in mapped.get(requirement, ())]
        items = [(item, found) for item, found in items if found]
        if not items:
            raise PlanError(f"--check-tests {kind} names no mapped test of {requirement}; name one from "
                            f"{TEST_MAP_PATH}, or use --check with a command")
        used.update(name for _item, found in items for name in found)
        chosen += [(requirement, item, found) for item, found in items]
    if unknown := [name for name in names if name not in used]:
        raise PlanError(f"--check-tests {kind} names tests that the test map does not give to a requirement of the "
                        f"contract: {', '.join(unknown)}")
    return chosen


def build_plan_input(
    requirement_ids: Iterable[str], read: Callable[[str], str], declared: Callable[[str], Iterable[str]],
    test_map: TestMap | None, *, environment: str, target: str, test_command: tuple[str, ...],
    checks: Iterable[tuple[str, str]] = (), manual_checks: Iterable[tuple[str, str]] = (),
    check_tests: Iterable[tuple[str, str]] = (),
) -> dict[str, Any]:
    """Plan every requirement of the changed specifications. Each check covers each requirement of the contract."""
    contract = sorted(set(requirement_ids))
    checks, manual_checks, check_tests = tuple(checks), tuple(manual_checks), tuple(check_tests)
    kinds = [kind for kind, _text in (*checks, *manual_checks, *check_tests)]
    if len(set(kinds)) != len(kinds):
        raise PlanError("give each KIND only once; one command can make several checks")
    rows = _matrix_rows(read(MATRIX_PATH))

    def row_of(requirement: str) -> list[dict[str, dict[str, str]]]:
        found = [row for row in rows.get(requirement, ()) if row["oracles"] and row["tests"]]
        if not found:
            raise PlanError(f"{MATRIX_PATH} links {requirement} to no Oracle and test item; add the row first")
        return found

    specifications = sorted({name for requirement in contract for row in row_of(requirement)
                             for name in row["specification"].values()})
    required = {*contract, *(item for name in specifications for item in declared(read(name)))}
    documents: set[str] = set()
    while missing := {name for requirement in required for row in row_of(requirement)
                      for name in row["tests"].values()} - documents:
        documents |= missing
        required |= {item for name in missing for item in declared(read(name))}

    entries: list[dict[str, Any]] = []
    tests: list[dict[str, Any]] = []
    oracles: dict[str, dict[str, Any]] = {}
    first: dict[str, tuple[str, str, str]] = {}
    mapped: dict[str, list[tuple[str, str, str]]] = {}

    def add(requirement: str, oracle: str, test: str, document: str, name: str, command: Iterable[str],
            procedure: str, acceptance: str, kind: str) -> None:
        entries.append({
            "req_id": requirement, "oracle_id": oracle, "test_id": test, "target": name,
            "environment": environment, "command": list(command), "manual_procedure": procedure, "risk": "high",
            "acceptance": acceptance, "evidence_required": [kind]})
        definition = {"test_id": test, "req_id": requirement, "target": name, "source_ref": document,
                      "derived_from_implementation": False}
        if definition not in tests:  # Two Oracles can use one test item, and a Plan defines it once.
            tests.append(definition)

    for requirement in sorted(required):
        seen: set[tuple[str, str]] = set()
        for row in row_of(requirement):
            for oracle, source in row["oracles"].items():
                item = oracles.setdefault(oracle, {
                    "oracle_id": oracle, "req_ids": [], "source_kind": "frozen_specification",
                    "source_ref": MATRIX_PATH, "expected_behavior": _section(read(source), oracle, source),
                    "derived_from_implementation": False})
                if requirement not in item["req_ids"]:
                    item["req_ids"].append(requirement)
                for test, document in row["tests"].items():
                    if (oracle, test) in seen:
                        continue
                    seen.add((oracle, test))
                    first.setdefault(requirement, (oracle, test, document))
                    state = None if test_map is None else test_map.state(test)
                    if state == "mapped":
                        mapped.setdefault(requirement, []).append((oracle, test, document))
                    manual = state == "manual"
                    add(requirement, oracle, test, document, target, () if manual else test_command,
                        _section(read(document), test, document) if manual else "",
                        f"The result of {oracle} holds for {test}.",
                        "manual_verification" if manual else TEST_RESULTS_TYPE if state == "mapped" else UNIT_SUITE)
    for requirement in contract:
        oracle, test, document = first[requirement]
        for kind, text in checks:
            add(requirement, oracle, test, document, f"{target}-{kind}", command_words(text), "",
                f"The command exits with 0 when the result of {oracle} holds.", kind)
        for kind, text in manual_checks:
            add(requirement, oracle, test, document, f"{target}-{kind}", (), text,
                f"The observed result agrees with {oracle}.", kind)
    for kind, text in check_tests:
        for requirement, item, names in _chosen_tests(kind, text, contract, mapped, test_map):
            add(requirement, *item, f"{target}-{kind}", test_command, "",
                "These tests in the run of all tests show the result: " + ", ".join(names), kind)
    sources = [("oracle", MATRIX_PATH), *(("specification", name) for name in specifications),
               *(("test_specification", name) for name in sorted(documents))]
    if test_map is not None:
        sources.append((TEST_MAP_KIND, TEST_MAP_PATH))
    return {"sources": [{"kind": kind, "name": name} for kind, name in sources], "entries": entries,
            "oracles": list(oracles.values()), "tests": tests}
