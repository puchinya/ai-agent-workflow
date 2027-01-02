from __future__ import annotations

import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runtime"))

from p_ases.document_format import format_tree
from p_ases.documents import validate_documents


class DocumentValidationTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.repo = Path(self.temporary.name)
        (self.repo / "tests").mkdir()
        (self.repo / "tests" / "evidence.py").write_text("# executable evidence source\n", encoding="utf-8")
        (self.repo / "docs" / "specs").mkdir(parents=True)
        (self.repo / "docs" / "design").mkdir()
        (self.repo / "docs" / "testing").mkdir()
        (self.repo / "docs" / "specs" / "demo.md").write_text(
            """<!-- agent-doc-type: specification -->
<!-- agent-doc-schema: 2 -->
# Demo specification

## Purpose
## Scope
## Normative requirements
<a id="req-demo-001"></a>
### REQ-DEMO-001 Stable behavior
## Observable behavior
## Error and boundary behavior
## Security and privacy
""",
            encoding="utf-8",
        )
        (self.repo / "docs" / "design" / "demo.md").write_text(
            """<!-- agent-doc-type: design -->
<!-- agent-doc-schema: 2 -->
# Demo design

## Context and goals
## Requirements traceability
<a id="des-demo-001"></a>
### DES-DEMO-001 Ownership decision
## Architecture
## Data flow and ownership
## Failure handling
## Alternatives considered
""",
            encoding="utf-8",
        )
        (self.repo / "docs" / "testing" / "demo.md").write_text(
            """<!-- agent-doc-type: test-specification -->
<!-- agent-doc-schema: 2 -->
# Demo tests

## Test purpose
## Test conditions and oracles
<a id="tst-demo-001"></a>
### TST-DEMO-001 Input boundary
Given an input at the documented boundary, exercise the public command.
<a id="ora-demo-001"></a>
#### ORA-DEMO-001 Independent expected result
The command returns a nonzero result before any external mutation.
""",
            encoding="utf-8",
        )
        (self.repo / "docs" / "testing" / "traceability.md").write_text(
            """<!-- agent-doc-type: test-specification -->
<!-- agent-doc-schema: 2 -->
# Traceability matrix

## Test purpose
## Test conditions and oracles

| REQ | DES | Oracle | Test | Evidence |
|---|---|---|---|---|
| [REQ-DEMO-001](../specs/demo.md#req-demo-001) | [DES-DEMO-001](../design/demo.md#des-demo-001) | [ORA-DEMO-001](demo.md#ora-demo-001) | [TST-DEMO-001](demo.md#tst-demo-001) | [test source](../../tests/evidence.py) |
""",
            encoding="utf-8",
        )
        format_tree(self.repo, write=True)

    def test_complete_req_design_oracle_test_evidence_graph_passes(self):
        self.assertEqual(validate_documents(self.repo), [])

    def test_product_spec_does_not_require_verification_strategy(self):
        text = (self.repo / "docs" / "specs" / "demo.md").read_text(encoding="utf-8")
        self.assertNotIn("Verification Strategy", text)
        self.assertEqual(validate_documents(self.repo), [])

    def test_missing_traceability_edge_is_reported(self):
        matrix = self.repo / "docs" / "testing" / "traceability.md"
        text = matrix.read_text(encoding="utf-8").replace(
            "[DES-DEMO-001](../design/demo.md#des-demo-001)", "DES-DEMO-001", 1
        )
        matrix.write_text(text, encoding="utf-8")
        errors = validate_documents(self.repo)
        self.assertTrue(any("exactly one linked DES ID" in error for error in errors), errors)

    def test_duplicate_stable_id_is_reported(self):
        design = self.repo / "docs" / "design" / "demo.md"
        text = design.read_text(encoding="utf-8") + (
            "\n<a id=\"des-demo-001\"></a>\n### DES-DEMO-001 Duplicate\n"
        )
        design.write_text(text, encoding="utf-8")
        errors = validate_documents(self.repo)
        self.assertTrue(any("duplicate stable ID definition DES-DEMO-001" in error for error in errors), errors)

    def test_missing_local_fragment_is_reported(self):
        matrix = self.repo / "docs" / "testing" / "traceability.md"
        text = matrix.read_text(encoding="utf-8").replace("#req-demo-001", "#missing", 1)
        matrix.write_text(text, encoding="utf-8")
        errors = validate_documents(self.repo)
        self.assertTrue(any("missing link fragment" in error for error in errors), errors)

    def test_stable_anchor_inside_fenced_example_is_not_a_definition(self):
        spec = self.repo / "docs" / "specs" / "demo.md"
        text = spec.read_text(encoding="utf-8").replace(
            '<a id="req-demo-001"></a>',
            '```html\n<a id="req-demo-001"></a>\n```',
            1,
        )
        spec.write_text(text, encoding="utf-8")
        errors = validate_documents(self.repo)
        self.assertTrue(any("stable ID REQ-DEMO-001 needs a manual anchor" in error for error in errors), errors)


class SourceDocumentTests(DocumentValidationTests):
    """Checks that apply only to the source repository of P-ASES."""

    def setUp(self):
        super().setUp()
        for name in ("runtime/p_ases/documents.py", "tools/build_dist.py", "tests/test_known.py",
                     "dist/claude/runtime/only_dist.py", "workflow/skills/demo/SKILL.md"):
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("", encoding="utf-8", newline="\n")
        self.spec = self.repo / "docs/specs/demo.md"
        self.original = self.spec.read_text(encoding="utf-8")

    def errors(self, added: str, path: Path | None = None) -> list[str]:
        """Return the errors after one text was added, without the formatting drift of this text."""
        path = path or self.spec
        before = path.read_text(encoding="utf-8") if path.exists() else ""
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"{before}\n{added}\n", encoding="utf-8", newline="\n")
        try:
            return [error for error in validate_documents(self.repo) if "formatting drift" not in error]
        finally:
            if before:
                path.write_text(before, encoding="utf-8", newline="\n")
            else:
                path.unlink()

    def line(self) -> int:
        return len(self.original.splitlines()) + 2

    def test_a_heading_with_an_issue_number_or_a_second_number_is_reported(self):
        for title, reason in (
                ("7 Compatibility of #63", "names an Issue"), ("7 Issue 63 compatibility", "names an Issue"),
                ("7 PR 64 compatibility", "names an Issue"), ("7 ADC 5 compatibility", "names an Issue"),
                ("10 9 Consumer contract", "has a number"), ("2.1 2.1 Consumer contract", "has a number"),
                ("7 17 Skills", "has a number")):
            with self.subTest(title=title):
                errors = self.errors(f"## {title}")
                self.assertEqual(len(errors), 1, errors)
                self.assertTrue(errors[0].startswith(f"docs/specs/demo.md:{self.line()}: heading {reason}"), errors)
                self.assertIn(title, errors[0])

    def test_a_correct_heading_is_accepted(self):
        for added in ("## 7 Existing Issue preservation", "## 7 Seventeen Skills", "## 7 Review PR establishment",
                      "## Not yet formatted", "```text\n## 10 9 Consumer contract\n## Issue #63\n```"):
            with self.subTest(added=added):
                self.assertEqual(self.errors(added), [])

    def test_a_missing_python_file_is_reported(self):
        for name in ("missing.py", "runtime/p_ases/missing.py", "p_ases/documents.py", "only_dist.py",
                     "/etc/documents.py", "../documents.py", "test_known.pyx.py"):
            for added in (f"The module `{name}` owns it.", f"Use {name}:12 for it."):
                with self.subTest(added=added):
                    self.assertEqual(self.errors(added), [
                        f"docs/specs/demo.md:{self.line()}: Python file does not exist: {name}"])
        # These files exist, but a document must name them from the repository root.
        for name in ((self.repo / "tools/build_dist.py").as_posix(), f"../{self.repo.name}/tools/build_dist.py"):
            self.assertEqual(len(self.errors(f"The module `{name}` owns it.")), 1, name)
        after_fence = self.errors("~~~~text\n~~~\nmissing.py\n~~~~\nother.py")
        self.assertEqual(after_fence, [f"docs/specs/demo.md:{self.line() + 4}: Python file does not exist: other.py"])

    def test_a_correct_or_excluded_python_name_is_accepted(self):
        for added in ("`documents.py`, `runtime/p_ases/documents.py`, and test_known.py.", "`test_*.py` and `tests/*.py`",
                      "`<name>.py` and `tests/<name>.py`", "```text\nmissing.py\n```", "A `.py` file and `module.pyi`.",
                      "See https://example.com/missing.py for it.", "[the source](../../tests/evidence.py)"):
            with self.subTest(added=added):
                self.assertEqual(self.errors(added), [])

    def test_other_documents_and_consumer_repositories_are_not_checked(self):
        wrong = "## 10 9 Issue #63\n\nThe module `missing.py` owns it."
        self.assertEqual(len(self.errors(wrong)), 2)
        self.assertEqual(self.errors(f"# History\n\n{wrong}", self.repo / "docs/status/history.md"), [])
        # A distribution in the root of a consumer repository lacks a part of the source repository.
        for part in ("tools/build_dist.py", "workflow/skills", "runtime/p_ases/documents.py"):
            with self.subTest(part=part):
                path, moved = self.repo / part, self.repo / "moved"
                path.rename(moved)
                self.assertEqual(self.errors(wrong), [])
                moved.rename(path)


class RetiredRequirementTests(unittest.TestCase):
    RECORD = ROOT / "docs/status/retired-requirements.md"
    ID = re.compile(r"\b(?:REQ|DES|TST|ORA)-[A-Z0-9]+-\d{3}\b")

    def rows(self) -> list[list[str]]:
        text = self.RECORD.read_text(encoding="utf-8")
        rows = [[cell.strip() for cell in line.strip("|").split("|")]
                for line in text.splitlines() if re.match(r"\| (?:REQ|DES|TST|ORA)-", line)]
        return rows

    def retired(self) -> list[str]:
        return [item for row in self.rows() for item in self.ID.findall(row[0])]

    def used_again(self, text: str) -> set[str]:
        return set(self.ID.findall(text)) & set(self.retired())

    def test_the_record_lists_each_retired_id_with_its_reason(self):
        text = self.RECORD.read_text(encoding="utf-8")
        self.assertIn("**This record is history. It is not normative", text)
        # The commit that holds the full text. CI may have no history to look it up.
        self.assertIn("The full text is in commit `84bf104825db9eba95dc724e5a6198aa4ca66ff8`.", text)
        retired = self.retired()
        self.assertEqual(len(retired), len(set(retired)))
        counts = {prefix: sum(item.startswith(prefix) for item in retired) for prefix in ("REQ", "DES", "TST", "ORA")}
        self.assertEqual(counts, {"REQ": 79, "DES": 22, "TST": 34, "ORA": 34})
        for row in self.rows():
            self.assertEqual(len(row), 4, row)
            self.assertTrue(all(row), row)

    def test_no_normative_document_uses_a_retired_id_again(self):
        paths = [path for tree in ("specs", "design", "testing") for path in sorted((ROOT / "docs" / tree).rglob("*"))
                 if path.suffix in {".md", ".json"}]
        self.assertIn(ROOT / "docs/testing/test-map.json", paths)
        for path in paths:
            self.assertEqual(self.used_again(path.read_text(encoding="utf-8")), set(), path.name)
        self.assertEqual(self.used_again("### REQ-F01-018 New rule and REQ-DOC-008"), {"REQ-F01-018"})

    def test_this_repository_passes_its_own_document_checks(self):
        self.assertEqual(validate_documents(ROOT), [])


if __name__ == "__main__":
    unittest.main()
