<!-- agent-doc-type: test-specification -->
<!-- agent-doc-schema: 2 -->
# Documentation Tool Test Specification

- Status: Approved for Issue #28
- Owning Issue: https://github.com/puchinya/ai-agent-workflow/issues/28

<!-- contents:start -->
**Contents**
- [1 Test purpose](#1-test-purpose)
- [2 Test conditions and oracles](#2-test-conditions-and-oracles)
  - [2.1 TST-DOC-001 Document role separation](#21-tst-doc-001-document-role-separation)
    - [2.1.1 ORA-DOC-001 Expected result](#211-ora-doc-001-expected-result)
  - [2.2 TST-DOC-002 Stable traceability graph](#22-tst-doc-002-stable-traceability-graph)
    - [2.2.1 ORA-DOC-002 Expected result](#221-ora-doc-002-expected-result)
  - [2.3 TST-DOC-003 Hierarchical heading numbering](#23-tst-doc-003-hierarchical-heading-numbering)
    - [2.3.1 ORA-DOC-003 Expected result](#231-ora-doc-003-expected-result)
  - [2.4 TST-DOC-004 Opaque source blocks](#24-tst-doc-004-opaque-source-blocks)
    - [2.4.1 ORA-DOC-004 Expected result](#241-ora-doc-004-expected-result)
  - [2.5 TST-DOC-005 Contents and anchor continuity](#25-tst-doc-005-contents-and-anchor-continuity)
    - [2.5.1 ORA-DOC-005 Expected result](#251-ora-doc-005-expected-result)
  - [2.6 TST-DOC-006 Markdown fragment repair](#26-tst-doc-006-markdown-fragment-repair)
    - [2.6.1 ORA-DOC-006 Expected result](#261-ora-doc-006-expected-result)
  - [2.7 TST-DOC-007 Read-only and write boundaries](#27-tst-doc-007-read-only-and-write-boundaries)
    - [2.7.1 ORA-DOC-007 Expected result](#271-ora-doc-007-expected-result)
  - [2.8 TST-DOC-008 Record of retired requirements](#28-tst-doc-008-record-of-retired-requirements)
    - [2.8.1 ORA-DOC-008 Expected result](#281-ora-doc-008-expected-result)
  - [2.9 TST-DOC-009 Feature headings](#29-tst-doc-009-feature-headings)
    - [2.9.1 ORA-DOC-009 Expected result](#291-ora-doc-009-expected-result)
  - [2.10 TST-DOC-010 References to Python files](#210-tst-doc-010-references-to-python-files)
    - [2.10.1 ORA-DOC-010 Expected result](#2101-ora-doc-010-expected-result)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
- [TST-DOC-001](#tst-doc-001) — 2.1 TST-DOC-001 Document role separation
- [ORA-DOC-001](#ora-doc-001) — 2.1.1 ORA-DOC-001 Expected result
- [TST-DOC-002](#tst-doc-002) — 2.2 TST-DOC-002 Stable traceability graph
- [ORA-DOC-002](#ora-doc-002) — 2.2.1 ORA-DOC-002 Expected result
- [TST-DOC-003](#tst-doc-003) — 2.3 TST-DOC-003 Hierarchical heading numbering
- [ORA-DOC-003](#ora-doc-003) — 2.3.1 ORA-DOC-003 Expected result
- [TST-DOC-004](#tst-doc-004) — 2.4 TST-DOC-004 Opaque source blocks
- [ORA-DOC-004](#ora-doc-004) — 2.4.1 ORA-DOC-004 Expected result
- [TST-DOC-005](#tst-doc-005) — 2.5 TST-DOC-005 Contents and anchor continuity
- [ORA-DOC-005](#ora-doc-005) — 2.5.1 ORA-DOC-005 Expected result
- [TST-DOC-006](#tst-doc-006) — 2.6 TST-DOC-006 Markdown fragment repair
- [ORA-DOC-006](#ora-doc-006) — 2.6.1 ORA-DOC-006 Expected result
- [TST-DOC-007](#tst-doc-007) — 2.7 TST-DOC-007 Read-only and write boundaries
- [ORA-DOC-007](#ora-doc-007) — 2.7.1 ORA-DOC-007 Expected result
- [TST-DOC-008](#tst-doc-008) — 2.8 TST-DOC-008 Record of retired requirements
- [ORA-DOC-008](#ora-doc-008) — 2.8.1 ORA-DOC-008 Expected result
- [TST-DOC-009](#tst-doc-009) — 2.9 TST-DOC-009 Feature headings
- [ORA-DOC-009](#ora-doc-009) — 2.9.1 ORA-DOC-009 Expected result
- [TST-DOC-010](#tst-doc-010) — 2.10 TST-DOC-010 References to Python files
- [ORA-DOC-010](#ora-doc-010) — 2.10.1 ORA-DOC-010 Expected result
<!-- heading-map:end -->


<a id="test-purpose"></a>
## 1 Test purpose

Define reproducible conditions and expected results independently of implementation details.

<a id="test-conditions-and-oracles"></a>
## 2 Test conditions and oracles

<a id="tst-doc-001"></a>
<a id="tst-doc-001-document-role-separation"></a>
### 2.1 TST-DOC-001 Document role separation

**Setup and action:** Validate a product spec, design, and test spec with the supported schemas.

<a id="ora-doc-001"></a>
<a id="ora-doc-001-expected-result"></a>
#### 2.1.1 ORA-DOC-001 Expected result

Each role accepts its own required sections; a product spec without Verification Strategy is valid.

<a id="tst-doc-002"></a>
<a id="tst-doc-002-stable-traceability-graph"></a>
### 2.2 TST-DOC-002 Stable traceability graph

**Setup and action:** Validate a complete matrix, then remove a REQ, DES, Oracle, Test, evidence link, and stable anchor in turn.

<a id="ora-doc-002"></a>
<a id="ora-doc-002-expected-result"></a>
#### 2.2.1 ORA-DOC-002 Expected result

The complete REQ-to-DES-to-Oracle/Test-to-Evidence path passes; each missing or duplicate edge returns a precise validation error.

<a id="tst-doc-003"></a>
<a id="tst-doc-003-hierarchical-heading-numbering"></a>
### 2.3 TST-DOC-003 Hierarchical heading numbering

**Setup and action:** Format mixed H1-H6 headings, repeated headings, already generated numbers, author titles beginning with years/numbers, and Setext headings. Include ATX titles `C#`, `F#`, and `name###`, a valid closing sequence in `Title ###`, and links to each original slug. Run `format_markdown` twice and run `format_tree --write` followed by `format_tree --check`.

<a id="ora-doc-003"></a>
<a id="ora-doc-003-expected-result"></a>
#### 2.3.1 ORA-DOC-003 Expected result

H1 remains unnumbered, including a year-leading title. H2-H6 have deterministic hierarchical counters; a numeric prefix is removed and re-added only when it matches the next counter. Other leading numbers remain part of the title. `C#`, `F#`, and `name###` retain their trailing hashes, while whitespace-separated closing hashes are removed; generated legacy anchors and links use the preserved titles' slugs. A second format has no changes.

<a id="tst-doc-004"></a>
<a id="tst-doc-004-opaque-source-blocks"></a>
### 2.4 TST-DOC-004 Opaque source blocks

**Setup and action:** Place heading-like lines and generated contents markers inside fenced code, including a fence-like line with an info string that cannot close the block; four-column indented code with multiple internal blank lines; HTML comments; raw pre blocks; and front matter. Put a real heading after the protected examples following H1. Run `format_markdown` twice and run `format_tree --write` followed by `format_tree --check` on the same source document.

<a id="ora-doc-004"></a>
<a id="ora-doc-004-expected-result"></a>
#### 2.4.1 ORA-DOC-004 Expected result

Protected headings, generated-marker examples, and blank lines inside the examples are unchanged byte-for-byte. The info-string fence does not close a fenced block, and indented markers are never treated as generated markers. Formatting is idempotent; the second tree write changes no files and tree check reports clean. Contents and heading maps are inserted outside protected regions, before the first real heading after H1.

<a id="tst-doc-005"></a>
<a id="tst-doc-005-contents-and-anchor-continuity"></a>
### 2.5 TST-DOC-005 Contents and anchor continuity

**Setup and action:** Change heading titles/numbers with explicit anchors, duplicate slugs, and generated contents blocks.

<a id="ora-doc-005"></a>
<a id="ora-doc-005-expected-result"></a>
#### 2.5.1 ORA-DOC-005 Expected result

Maps are regenerated, explicit anchors remain, and previous occurrence slugs remain resolvable.

<a id="tst-doc-006"></a>
<a id="tst-doc-006-markdown-fragment-repair"></a>
### 2.6 TST-DOC-006 Markdown fragment repair

**Setup and action:** Use local links and reference definitions to old same-file and cross-file heading slugs.

<a id="ora-doc-006"></a>
<a id="ora-doc-006-expected-result"></a>
#### 2.6.1 ORA-DOC-006 Expected result

Known changed fragments point to current slugs; external, unknown, and inline-code examples remain unchanged.

<a id="tst-doc-007"></a>
<a id="tst-doc-007-read-only-and-write-boundaries"></a>
### 2.7 TST-DOC-007 Read-only and write boundaries

**Setup and action:** Run check on drift, then write twice; attempt a symlink and a target outside docs.

<a id="ora-doc-007"></a>
<a id="ora-doc-007-expected-result"></a>
#### 2.7.1 ORA-DOC-007 Expected result

Check changes no bytes; write is idempotent and atomic; unsafe targets are rejected.

<a id="tst-doc-008"></a>
<a id="tst-doc-008-record-of-retired-requirements"></a>
### 2.8 TST-DOC-008 Record of retired requirements

**Setup and action:** Read `docs/status/retired-requirements.md` and the normative documents of this repository. Then compare the list with a text that uses one retired ID again.

<a id="ora-doc-008"></a>
<a id="ora-doc-008-expected-result"></a>
#### 2.8.1 ORA-DOC-008 Expected result

The record says that it is not normative and names the main commit with 40 characters. It lists 79 requirements, 22 designs, 34 test conditions, and 34 Oracles, each with a reason and a place of the current rule. No normative document and no entry of `docs/testing/test-map.json` uses a listed ID. The comparison finds the ID that was used again.

<a id="tst-doc-009"></a>
<a id="tst-doc-009-feature-headings"></a>
### 2.9 TST-DOC-009 Feature headings

**Setup and action:** Make a small source repository with a correct document set. Add one heading at a time: with `#` and a number, with a number after `Issue`, `PR`, and `ADC`, and with a second number of the forms `10 9 Name` and `2.1 2.1 Name`. Also use `Existing Issue preservation`, `Seventeen Skills`, and a heading in fenced code. Put the wrong headings into a document outside the normative directories, and into a repository that contains only a distribution.

<a id="ora-doc-009"></a>
<a id="ora-doc-009-expected-result"></a>
#### 2.9.1 ORA-DOC-009 Expected result

Each wrong heading gives one error with the document, the line, and the title. The correct headings, the fenced example, the document outside the normative directories, and the consumer repository give no error.

<a id="tst-doc-010"></a>
<a id="tst-doc-010-references-to-python-files"></a>
### 2.10 TST-DOC-010 References to Python files

**Setup and action:** In the same small source repository, name a missing file with and without a directory, a file that exists only at another path, an absolute path, and a path that leaves the repository. Also name existing files in both forms, `test_*.py`, `<name>.py`, a missing file in fenced code, and a web address. Put a missing name into `docs/status/`, and into a repository that contains only a distribution.

<a id="ora-doc-010"></a>
<a id="ora-doc-010-expected-result"></a>
#### 2.10.1 ORA-DOC-010 Expected result

Each missing name gives one error with the document, the line, and the name. A file that exists only below `dist/` counts as missing. The other names, the document in `docs/status/`, and the consumer repository give no error. This repository has no error.
