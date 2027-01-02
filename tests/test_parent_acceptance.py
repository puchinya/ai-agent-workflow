from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import run_tests  # noqa: E402
from build_dist import EXPECTED_SKILLS  # noqa: E402
from validate_parent_acceptance import PARENT_CANONICAL_SKILLS, validate_skill_package  # noqa: E402
from validate_pases_traceability import validate  # noqa: E402
from p_ases.test_evidence import parse_test_results  # noqa: E402



def write_map(root, **states):
    (root / "docs/testing/test-map.json").write_text(json.dumps(
        {"schema": "PASES_TEST_MAP_V1", "mapped": {}, "manual": {}, "migrating": [], **states}), encoding="utf-8")


class ParentAcceptanceTests(unittest.TestCase):
    def test_repository_spec_design_and_test_oracle_traceability_are_complete(self):
        for scope in ("specification", "design", "test-oracle"):
            with self.subTest(scope=scope):
                self.assertEqual(validate(ROOT, scope), ())

    def test_traceability_blocks_an_unmapped_oracle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("docs/specs", "docs/design", "docs/testing", "tests"):
                (root / name).mkdir(parents=True, exist_ok=True)
            (root / "docs/specs/spec.md").write_text('<a id="req-wf-001"></a>\n', encoding="utf-8")
            (root / "docs/design/design.md").write_text('<a id="des-wf-001"></a>\n', encoding="utf-8")
            (root / "docs/testing/oracle.md").write_text(
                '<a id="ora-wf-001"></a>\n<a id="tst-wf-001"></a>\n', encoding="utf-8")
            (root / "tests/test_oracle.py").write_text("pass\n", encoding="utf-8")
            matrix = root / "docs/testing/traceability.md"
            matrix.write_text(
                "| REQ | DES | Oracle | Test | Evidence |\n"
                "| --- | --- | --- | --- | --- |\n"
                "| [REQ-WF-001](../specs/spec.md#req-wf-001) | "
                "[DES-WF-001](../design/design.md#des-wf-001) | "
                "[ORA-WF-001](oracle.md#ora-wf-001) | "
                "[TST-WF-001](oracle.md#tst-wf-001) | [test source](../../tests/test_oracle.py) |\n",
                encoding="utf-8")
            write_map(root, migrating=["TST-WF-001"])
            self.assertEqual(validate(root, "test-oracle"), ())
            matrix.write_text(matrix.read_text(encoding="utf-8").replace(
                "[ORA-WF-001](oracle.md#ora-wf-001) | [TST-WF-001](oracle.md#tst-wf-001)",
                "[ORA-WF-001](oracle.md#ora-wf-001) | [TST-WF-002](oracle.md#tst-wf-001)"), encoding="utf-8")
            self.assertTrue(any("omits TST IDs" in reason for reason in validate(root, "test-oracle")))

    def test_traceability_accepts_feature_scoped_stable_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("docs/specs", "docs/design", "docs/testing", "tests"):
                (root / name).mkdir(parents=True, exist_ok=True)
            (root / "docs/specs/spec.md").write_text('<a id="req-f01-001"></a>\n', encoding="utf-8")
            (root / "docs/design/design.md").write_text('<a id="des-f01-001"></a>\n', encoding="utf-8")
            (root / "docs/testing/oracle.md").write_text(
                '<a id="ora-f01-001"></a>\n<a id="tst-f01-001"></a>\n', encoding="utf-8")
            (root / "tests/test_oracle.py").write_text("pass\n", encoding="utf-8")
            (root / "docs/testing/traceability.md").write_text(
                "| REQ | DES | Oracle | Test | Evidence |\n"
                "| --- | --- | --- | --- | --- |\n"
                "| [REQ-F01-001](../specs/spec.md#req-f01-001) | "
                "[DES-F01-001](../design/design.md#des-f01-001) | "
                "[ORA-F01-001](oracle.md#ora-f01-001) | "
                "[TST-F01-001](oracle.md#tst-f01-001) | [test source](../../tests/test_oracle.py) |\n",
                encoding="utf-8")
            write_map(root, migrating=["TST-F01-001"])
            for scope in ("specification", "design", "test-oracle"):
                with self.subTest(scope=scope):
                    self.assertEqual(validate(root, scope), ())

    def test_the_test_map_must_agree_with_the_matrix_and_the_test_files(self):
        item, name = "TST-WF-001", "test_oracle.OracleTests.test_one"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for folder in ("docs/specs", "docs/design", "docs/testing", "tests"):
                (root / folder).mkdir(parents=True)
            (root / "docs/specs/spec.md").write_text('<a id="req-wf-001"></a>\n', encoding="utf-8")
            (root / "docs/design/design.md").write_text('<a id="des-wf-001"></a>\n', encoding="utf-8")
            (root / "docs/testing/oracle.md").write_text(
                '<a id="ora-wf-001"></a>\n<a id="tst-wf-001"></a>\n', encoding="utf-8")
            source = "class OracleTests:\n    def test_one(self): pass\n    def helper(self): pass\n"
            (root / "tests/test_oracle.py").write_text(source, encoding="utf-8")
            (root / "tests/test_other.py").write_text(source, encoding="utf-8")
            (root / "docs/testing/traceability.md").write_text(
                "| [REQ-WF-001](../specs/spec.md#req-wf-001) | [DES-WF-001](../design/design.md#des-wf-001) | "
                "[ORA-WF-001](oracle.md#ora-wf-001) | [TST-WF-001](oracle.md#tst-wf-001) | "
                "[test source](../../tests/test_oracle.py) |\n", encoding="utf-8")
            self.assertIn("missing or invalid", " ".join(validate(root, "test-oracle")))
            for states, expected in (
                    ({"mapped": {item: [name]}}, None), ({"manual": {item: "needs a person"}}, None), ({}, f"omits {item}"),
                    ({"mapped": {item: [name]}, "migrating": ["TST-WF-002"]}, "unknown test item: TST-WF-002"),
                    ({"mapped": {item: [name + "_renamed"]}}, "do not define"),
                    ({"mapped": {item: ["test_oracle.OracleTests.helper"]}}, "do not define"),
                    ({"mapped": {item: ["test_other.OracleTests.test_one"]}}, "do not define")):
                with self.subTest(states=states):
                    write_map(root, **states)
                    errors = validate(root, "test-oracle")
                    self.assertEqual(len(errors), 0 if expected is None else 1)
                    self.assertIn(expected or "", " ".join(errors))
            write_map(root, mapped={item: [name]})
            (root / "tests/test_oracle.py").write_text("def broken(\n", encoding="utf-8")
            self.assertIn("test source is unreadable", " ".join(validate(root, "test-oracle")))

    def test_seventeen_skill_gate_matches_the_pinned_canonical_set(self):
        self.assertEqual(tuple(EXPECTED_SKILLS), PARENT_CANONICAL_SKILLS)
        self.assertEqual(validate_skill_package(ROOT), ())



class RunTestsTests(unittest.TestCase):
    SOURCE = '''
import os
import unittest


class Plain(unittest.TestCase):
    def test_pass(self):
        pass

    def test_fail(self):
        self.fail("x")

    def test_error(self):
        raise OSError("x")

    def test_skip(self):
        self.skipTest("x")

    @unittest.expectedFailure
    def test_expected(self):
        self.fail("x")

    @unittest.expectedFailure
    def test_unexpected(self):
        pass

    def test_subtest_fails(self):
        for value in (1, 2, 3):
            with self.subTest(value=value):
                self.assertNotEqual(value, 2)

    def test_subtest_skips(self):
        for value in (1, 2):
            with self.subTest(value=value):
                if value == 1:
                    self.skipTest("x")

    def test_subtest_fails_then_skips(self):
        for value in (1, 2):
            with self.subTest(value=value):
                if value == 2:
                    self.skipTest("x")
                self.fail("x")

    def test_subtests_pass(self):
        with self.subTest(value=1):
            pass


@unittest.skip("x")
class Skipped(unittest.TestCase):
    def test_one(self):
        pass


class SkipsItself(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raise unittest.SkipTest("x")

    def test_one(self):
        pass


class Broken(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raise OSError("x")

    def test_one(self):
        pass
'''

    def run_files(self, **files):
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(io.StringIO()):
            for name, text in files.items():
                (Path(directory) / f"test_{name}.py").write_text(text, encoding="utf-8")
            return run_tests.run_all(Path(directory), 2)

    def test_each_test_has_its_real_outcome(self):
        status, results = self.run_files(sample=self.SOURCE)
        self.assertEqual(status, 1)
        prefix = "test_sample."
        expected = {"Plain.test_pass": "PASS", "Plain.test_subtests_pass": "PASS", "Plain.test_skip": "SKIPPED",
                    "Plain.test_expected": "SKIPPED", "Plain.test_subtest_skips": "SKIPPED", "Skipped.test_one": "SKIPPED",
                    "SkipsItself.test_one": "SKIPPED",
                    "Plain.test_fail": "FAIL", "Plain.test_error": "FAIL", "Plain.test_unexpected": "FAIL",
                    "Plain.test_subtest_fails": "FAIL", "Plain.test_subtest_fails_then_skips": "FAIL"}
        self.assertEqual({name[len(prefix):]: outcome for name, outcome in results.items()
                          if name.startswith(prefix)}, expected)
        self.assertEqual([name for name, outcome in results.items() if outcome == "PASS"
                          and name not in (prefix + "Plain.test_pass", prefix + "Plain.test_subtests_pass")], [])

    def test_a_process_that_stops_early_fails_the_run(self):
        good = "import unittest\n\n\nclass Good(unittest.TestCase):\n    def test_one(self):\n        pass\n"
        self.assertEqual(self.run_files(good=good), (0, {"test_good.Good.test_one": "PASS"}))
        for body in ("import os\n        os._exit(0)", "raise KeyboardInterrupt"):
            status, results = self.run_files(good=good, stops=good.replace("pass", body))
            self.assertEqual((status, results), (1, {"test_good.Good.test_one": "PASS"}))
        status, results = self.run_files(good=good, broken="import no_such_module\n")
        self.assertEqual((status, results["test_good.Good.test_one"]), (1, "PASS"))
        self.assertEqual(self.run_files(), (1, {}))
        # Each process finds another name, so the listed test has no result although no process fails.
        changing = ("import os\nimport unittest\n\n\nclass Changing(unittest.TestCase):\n    pass\n\n\n"
                    "setattr(Changing, f'test_{os.getpid()}', lambda self: None)\n")
        status, results = self.run_files(changing=changing)
        self.assertEqual((status, list(results.values())), (1, ["PASS"]))

    def test_files_in_subfolders_fail_the_run(self):
        good = "import unittest\n\n\nclass Good(unittest.TestCase):\n    def test_one(self):\n        pass\n"
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(io.StringIO()) as output:
            (Path(directory) / "test_good.py").write_text(good, encoding="utf-8")
            (Path(directory) / "sub").mkdir()
            (Path(directory) / "sub/test_more.py").write_text(good, encoding="utf-8")
            self.assertEqual(run_tests.run_all(Path(directory), 2), (1, {}))
        self.assertIn("sub/test_more.py", output.getvalue())

    def test_a_file_that_runs_alone_starts_after_the_others(self):
        waits = ("import time\nimport unittest\nfrom pathlib import Path\n\n\nclass Waits(unittest.TestCase):\n"
                 "    def test_one(self):\n        time.sleep(1)\n        Path(__file__).with_name('done').mkdir()\n")
        alone = ("import unittest\nfrom pathlib import Path\n\n\nclass Alone(unittest.TestCase):\n"
                 "    def test_one(self):\n        self.assertTrue(Path(__file__).with_name('done').is_dir())\n")
        with patch.object(run_tests, "ALONE", ("test_alone.py",)):
            self.assertEqual(self.run_files(alone=alone, waits=waits), (0, {
                "test_alone.Alone.test_one": "PASS", "test_waits.Waits.test_one": "PASS"}))
            # A file without a list of tests is a failure and is not started again.
            self.assertEqual(self.run_files(alone="import os\nos._exit(3)\n"), (1, {}))

    def test_a_listing_that_fails_once_is_a_failure(self):
        source = ("import os\nimport unittest\nfrom pathlib import Path\n\n"
                  "mark = Path(__file__).with_name('listed')\nif not mark.exists():\n    mark.mkdir()\n    os._exit(3)\n\n\n"
                  "class Alone(unittest.TestCase):\n    def test_one(self):\n        pass\n")
        with patch.object(run_tests, "ALONE", ("test_alone.py",)):
            self.assertEqual(self.run_files(alone=source), (1, {}))

    def test_a_failure_message_is_printable_on_every_console(self):
        self.assertEqual(run_tests.ascii_text("\u5931\u6557 x".encode()), "\\u5931\\u6557 x")
        self.assertEqual(run_tests.ascii_text(b"\xff"), "\\ufffd")

    def test_a_module_that_skips_itself_is_skipped(self):
        source = ("import unittest\n\n\ndef setUpModule():\n    raise unittest.SkipTest('x')\n\n\n"
                  "class Any(unittest.TestCase):\n    def test_one(self):\n        pass\n")
        self.assertEqual(self.run_files(module=source), (0, {"test_module.Any.test_one": "SKIPPED"}))

    def test_a_group_that_hangs_fails_the_run(self):
        slow = ("import time\nimport unittest\n\n\nclass Slow(unittest.TestCase):\n"
                "    def test_one(self):\n        time.sleep(600)\n")
        with patch.object(run_tests, "TIMEOUT_SECONDS", 5):
            self.assertEqual(self.run_files(slow=slow), (1, {}))

    def test_every_test_runs_once_in_groups(self):
        count = run_tests.GROUP * 2 + 1
        source = "import unittest\nfrom pathlib import Path\n\n\nclass Many(unittest.TestCase):\n" + "".join(
            f"    def test_{number:02d}(self):\n        (Path(__file__).parent / 'ran-{number}').mkdir()\n\n"
            for number in range(count))
        status, results = self.run_files(many=source)
        self.assertEqual((status, len(results), set(results.values())), (0, count, {"PASS"}))

    def test_ci_runs_each_test_of_the_earlier_command_once(self):
        for name in ("ci.yml", "release.yml"):
            text = (ROOT / ".github/workflows" / name).read_text(encoding="utf-8")
            self.assertEqual(1, text.count("run: python tools/run_tests.py --output .p_ases/test-results.json\n"), name)
            self.assertNotIn("unittest discover", text)
        # The package install of CI leaves a folder, and the tool needs a clean checkout.
        self.assertIn("*.egg-info/", (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines())
        code = ("import json, sys\nfrom pathlib import Path\nsys.path.insert(0, 'tools')\nimport run_tests\n"
                "tests = Path('tests').resolve()\n"
                "groups = [[case.id() for case in run_tests.load(tests, path.name)] for path in sorted(tests.glob('test_*.py'))]\n"
                "print(json.dumps([[case.id() for case in run_tests.load(tests, 'test_*.py')], sum(groups, [])]))")
        done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
        together, in_groups = json.loads(done.stdout)
        self.assertEqual(sorted(together), sorted(in_groups))
        self.assertEqual(len(set(together)), len(together))
        self.assertGreater(len(together), 1000)

    def test_the_number_of_processes_has_a_limit(self):
        for processors, asked, expected in ((8, [], 6), (4, [], 4), (None, [], 1), (8, ["--jobs", "2"], 2),
                                            (64, ["--jobs", "50"], 6), (2, ["--jobs", "6"], 2), (8, ["--jobs", "0"], 1)):
            with self.subTest(processors=processors, asked=asked), tempfile.TemporaryDirectory() as directory, \
                    patch.object(run_tests, "head_sha40", return_value="a" * 40), \
                    patch.object(run_tests, "worktree_clean", return_value=True), \
                    patch.object(run_tests.os, "cpu_count", return_value=processors), \
                    patch.object(run_tests, "run_all", return_value=(1, {
                        "a.A.one": "PASS", "a.A.two": "SKIPPED", "a.A.\u4e09": "FAIL"})) as run, \
                    contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(1, run_tests.main(["--output", str(Path(directory) / "results.json"), *asked]))
                self.assertEqual(expected, run.call_args.args[1])
                # A reader of the log sees each test that did not pass, and the numbers.
                self.assertEqual(["SKIPPED: a.A.two", "FAIL: a.A.\\u4e09"], sorted(
                    output.getvalue().splitlines()[:-1], key=len))
                self.assertIn("'PASS': 1, 'SKIPPED': 1, 'FAIL': 1", output.getvalue())

    def test_a_changed_checkout_gives_no_results(self):
        head, other = "a" * 40, "b" * 40
        for heads, clean, runs, code in (
                ([head, head], [True, True], 1, 0), ([head], [False], 0, 2),
                ([head, other], [True, True], 1, 2), ([head, head], [True, False], 1, 2)):
            with self.subTest(heads=heads, clean=clean), tempfile.TemporaryDirectory() as directory, \
                    patch.object(run_tests, "head_sha40", side_effect=heads), \
                    patch.object(run_tests, "worktree_clean", side_effect=clean), \
                    patch.object(run_tests, "run_all", return_value=(0, {"test_a.A.test_b": "PASS"})) as run, \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                output = Path(directory) / "results.json"
                self.assertEqual(run_tests.main(["--output", str(output), "--environment", "local"]), code)
                self.assertEqual((run.call_count, output.exists()), (runs, code == 0))
                if code == 0:
                    parsed = parse_test_results(output.read_bytes())
                    self.assertEqual((parsed.head_sha40, parsed.environment, parsed.exit_status, parsed.results),
                                     (head, "local", 0, {"test_a.A.test_b": "PASS"}))


if __name__ == "__main__":
    unittest.main()
