#!/usr/bin/env python3
"""Run the unit tests once at one clean commit, and write the result of each test."""

from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))
from p_ases.git import head_sha40, worktree_clean  # noqa: E402

# This module builds the distributions in the checkout, so it runs alone.
ALONE = ("test_distribution.py",)
# Few slow files hold most of the time, so a process gets a group of tests, not a file. Each process imports the
# runtime again, so small groups cost time too.
GROUP = 24
# The tests share the computer with other work, for example with a review of the same commit.
MOST_JOBS = 6
# A group that hangs ends the run as a failure.
TIMEOUT_SECONDS = 900
ORDER = ("PASS", "SKIPPED", "FAIL")


class Recorder(unittest.TextTestResult):
    """Keep the weakest outcome of each test, its subtests included."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.outcomes: dict[str, str] = {}

    def _record(self, test, outcome: str) -> None:
        name = test.id()
        self.outcomes[name] = max(self.outcomes.get(name, outcome), outcome, key=ORDER.index)

    def addSuccess(self, test):
        super().addSuccess(test)
        self._record(test, "PASS")

    def addError(self, test, err):
        super().addError(test, err)
        self._record(test, "FAIL")

    def addFailure(self, test, err):
        super().addFailure(test, err)
        self._record(test, "FAIL")

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        if hasattr(test, "test_case") or isinstance(test, unittest.TestCase):
            self._record(getattr(test, "test_case", test), "SKIPPED")

    def skip_class(self, suite: list[unittest.TestCase]) -> None:
        """Record the tests of a class or module that skipped itself in its setup."""
        holders = {test.id() for test, _reason in self.skipped if not isinstance(test, unittest.TestCase)}
        for test in suite:
            owner = type(test)
            if {f"setUpClass ({owner.__module__}.{owner.__qualname__})", f"setUpModule ({owner.__module__})"} & holders:
                self.outcomes.setdefault(test.id(), "SKIPPED")

    def addExpectedFailure(self, test, err):
        super().addExpectedFailure(test, err)
        self._record(test, "SKIPPED")

    def addUnexpectedSuccess(self, test):
        super().addUnexpectedSuccess(test)
        self._record(test, "FAIL")

    def addSubTest(self, test, subtest, err):
        super().addSubTest(test, subtest, err)
        if err is not None:
            self._record(test, "FAIL")


def cases(suite) -> list[unittest.TestCase]:
    return [case for item in suite for case in (cases(item) if isinstance(item, unittest.TestSuite) else [item])]


def load(tests: Path, pattern: str) -> list[unittest.TestCase]:
    return cases(unittest.TestLoader().discover(str(tests), pattern=pattern))


def run_group(tests: Path, pattern: str, start: int, size: int, output: Path) -> int:
    group = load(tests, pattern)[start:start + size]
    result = unittest.TextTestRunner(resultclass=Recorder).run(unittest.TestSuite(group))
    result.skip_class(group)
    output.write_text(json.dumps(result.outcomes), encoding="utf-8")
    return 0 if result.wasSuccessful() else 1


def ascii_text(output: bytes) -> str:
    """Keep a failure message printable on every console."""
    return output.decode("utf-8", errors="replace").encode("ascii", errors="backslashreplace").decode("ascii")


def run_all(tests: Path, jobs: int) -> tuple[int, dict[str, str]]:
    """Run each test once, in small groups. A process that stops early fails the run."""
    def start(name: str, *arguments: str) -> tuple[bool, Any]:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "output.json"
            try:
                done = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--tests", str(tests),
                                       "--file", name, "--output", str(output), *arguments],
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                print(f"{name}: no result after {TIMEOUT_SECONDS} seconds", flush=True)
                return False, None
            if done.returncode:
                print(f"{name}\n{ascii_text(done.stdout)}", flush=True)
            try:
                return done.returncode == 0, json.loads(output.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return False, None

    def run(group: tuple[str, int, int]) -> tuple[bool, dict[str, str]]:
        name, first, size = group
        passed, outcomes = start(name, "--start", str(first), "--size", str(size))
        return passed, outcomes or {}

    nested = [path.relative_to(tests).as_posix() for path in tests.rglob("test_*.py") if path.parent != tests]
    if nested:
        print("test files in subfolders are not supported: " + ", ".join(sorted(nested)), flush=True)
        return 1, {}
    files = sorted(path.name for path in tests.glob("test_*.py"))
    with ThreadPoolExecutor(jobs) as pool:
        found = dict(zip(files, pool.map(start, files)))
        rows = list(pool.map(run, [(name, first, GROUP) for name, (_passed, ids) in found.items()
                                   if name not in ALONE for first in range(0, len(ids or ()), GROUP)]))
    rows += [run((name, 0, len(ids))) for name, (_passed, ids) in found.items() if name in ALONE and ids]
    results = {name: outcome for _passed, part in rows for name, outcome in part.items()}
    missing = sorted({name for _passed, ids in found.values() for name in ids or ()} - set(results))
    if missing:
        print("not executed: " + ", ".join(missing), flush=True)
    passed = results and not missing and all(row[0] for row in (*found.values(), *rows))
    return 0 if passed else 1, results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="file for the test results")
    parser.add_argument("--environment", default=f"{platform.system().lower()}-python{platform.python_version()}")
    parser.add_argument("--jobs", type=int, default=MOST_JOBS,
                        help=f"processes at the same time; at most {MOST_JOBS}, and not more than the processors")
    parser.add_argument("--tests", type=Path, default=ROOT / "tests", help=argparse.SUPPRESS)
    parser.add_argument("--file", help=argparse.SUPPRESS)
    parser.add_argument("--start", type=int, default=0, help=argparse.SUPPRESS)
    parser.add_argument("--size", type=int, default=0, help=argparse.SUPPRESS)
    argv = sys.argv[1:] if argv is None else argv
    args = parser.parse_args(argv)
    if args.file and not args.size:
        args.output.write_text(json.dumps([case.id() for case in load(args.tests, args.file)]), encoding="utf-8")
        return 0
    if args.file:
        return run_group(args.tests, args.file, args.start, args.size, args.output)
    head = head_sha40(ROOT)
    if not worktree_clean(ROOT):
        print("commit or remove all changes first: the results name one commit", file=sys.stderr)
        return 2
    status, results = run_all(args.tests, max(1, min(args.jobs, MOST_JOBS, os.cpu_count() or 1)))
    if head_sha40(ROOT) != head or not worktree_clean(ROOT):
        print("the checkout changed during the run, so no results are written", file=sys.stderr)
        return 2
    value = {"command": [sys.executable, "tools/run_tests.py", *argv], "environment": args.environment,
             "exit_status": status, "head_sha40": head,
             "observed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
             "results": dict(sorted(results.items())), "schema": "PASES_TEST_RESULTS_V1"}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    for name, outcome in value["results"].items():
        if outcome != "PASS":
            print(f"{outcome}: {ascii_text(name.encode())}")
    counts = {name: sum(row == name for row in results.values()) for name in ORDER}
    print(f"{len(results)} tests at {head}: {counts}; exit status {status}")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
