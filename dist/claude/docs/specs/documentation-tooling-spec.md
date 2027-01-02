<!-- agent-doc-type: specification -->
<!-- agent-doc-schema: 2 -->
# P-ASES Documentation Tool Specification

- Status: Approved for Issue #28
- Owning Issue: https://github.com/puchinya/ai-agent-workflow/issues/28
- Related design: ../design/documentation-tooling-design.md

<!-- contents:start -->
**Contents**
- [1 Purpose](#1-purpose)
- [2 Scope](#2-scope)
- [3 Normative requirements](#3-normative-requirements)
  - [3.1 REQ-DOC-001 Document roles](#31-req-doc-001-document-roles)
  - [3.2 REQ-DOC-002 Stable traceability](#32-req-doc-002-stable-traceability)
  - [3.3 REQ-DOC-003 Deterministic heading numbers](#33-req-doc-003-deterministic-heading-numbers)
  - [3.4 REQ-DOC-004 Contents maps and anchors](#34-req-doc-004-contents-maps-and-anchors)
  - [3.5 REQ-DOC-005 Local Markdown links](#35-req-doc-005-local-markdown-links)
  - [3.6 REQ-DOC-006 Read-only check and idempotent write](#36-req-doc-006-read-only-check-and-idempotent-write)
  - [3.7 REQ-DOC-007 Fail-closed boundaries](#37-req-doc-007-fail-closed-boundaries)
  - [3.8 REQ-DOC-008 Current rules and retired records](#38-req-doc-008-current-rules-and-retired-records)
  - [3.9 REQ-DOC-009 Feature headings](#39-req-doc-009-feature-headings)
  - [3.10 REQ-DOC-010 References to Python files](#310-req-doc-010-references-to-python-files)
- [4 Observable behavior](#4-observable-behavior)
- [5 Error and boundary behavior](#5-error-and-boundary-behavior)
- [6 Security and privacy](#6-security-and-privacy)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
- [REQ-DOC-001](#req-doc-001) — 3.1 REQ-DOC-001 Document roles
- [REQ-DOC-002](#req-doc-002) — 3.2 REQ-DOC-002 Stable traceability
- [REQ-DOC-003](#req-doc-003) — 3.3 REQ-DOC-003 Deterministic heading numbers
- [REQ-DOC-004](#req-doc-004) — 3.4 REQ-DOC-004 Contents maps and anchors
- [REQ-DOC-005](#req-doc-005) — 3.5 REQ-DOC-005 Local Markdown links
- [REQ-DOC-006](#req-doc-006) — 3.6 REQ-DOC-006 Read-only check and idempotent write
- [REQ-DOC-007](#req-doc-007) — 3.7 REQ-DOC-007 Fail-closed boundaries
- [REQ-DOC-008](#req-doc-008) — 3.8 REQ-DOC-008 Current rules and retired records
- [REQ-DOC-009](#req-doc-009) — 3.9 REQ-DOC-009 Feature headings
- [REQ-DOC-010](#req-doc-010) — 3.10 REQ-DOC-010 References to Python files
<!-- heading-map:end -->


<a id="purpose"></a>
## 1 Purpose

Define the offline validation and deterministic source formatting commands for P-ASES documentation.

<a id="scope"></a>
## 2 Scope

The commands are exposed through python -m p_ases docs. Validation covers Markdown under docs/specs, docs/design, and docs/testing. Formatting reads and writes Markdown under docs only. It does not contact GitHub, format immutable comments, edit workflow/templates, or hand-edit generated distributions.

<a id="normative-requirements"></a>
## 3 Normative requirements

<a id="req-doc-001"></a>
<a id="req-doc-001-document-roles"></a>
### 3.1 REQ-DOC-001 Document roles

Product behavior belongs in docs/specs; architecture and ownership belong in docs/design; test conditions, independent Oracles, and evidence sources belong in docs/testing. A product specification has no mandatory Verification Strategy chapter.

<a id="req-doc-002"></a>
<a id="req-doc-002-stable-traceability"></a>
### 3.2 REQ-DOC-002 Stable traceability

Requirements, design decisions, test conditions, and independent Oracles use unique stable REQ-AREA-NNN, DES-AREA-NNN, TST-AREA-NNN, and ORA-AREA-NNN identifiers. The traceability matrix must link every REQ through at least one DES and one ORA/TST to an existing executable evidence source. IDs and links are validated without fetching external URLs.

<a id="req-doc-003"></a>
<a id="req-doc-003-deterministic-heading-numbers"></a>
### 3.3 REQ-DOC-003 Deterministic heading numbers

The formatter leaves H1 titles unnumbered and assigns hierarchical numbering to H2 through H6 in document order. It ignores headings inside fenced code, four-column indented code blocks, HTML comments, raw pre blocks, and YAML front matter. A fenced block closes only on a matching fence character with a delimiter at least as long as the opener and whitespace only after the delimiter. An ATX closing-hash sequence is removed only when whitespace separates it from the heading text; otherwise trailing hash characters remain part of the title.

For H2-H6, it treats a leading numeric prefix as a previously generated number only when it matches that heading's next hierarchical counter; other numeric prefixes remain part of the heading title. It converts Setext headings to the corresponding ATX form.

<a id="req-doc-004"></a>
<a id="req-doc-004-contents-maps-and-anchors"></a>
### 3.4 REQ-DOC-004 Contents maps and anchors

The formatter regenerates contents and stable-ID heading maps from source headings. It preserves explicit/manual anchors and inserts a legacy anchor when a generated heading slug changes, including the original occurrence slug for duplicate headings.

<a id="req-doc-005"></a>
<a id="req-doc-005-local-markdown-links"></a>
### 3.5 REQ-DOC-005 Local Markdown links

When numbering changes a heading slug, formatting updates matching same-file and relative Markdown links, including reference definitions. Links to external URLs, code examples, unknown fragments, and explicit manual anchors retain their values. The validator checks that local files and fragments resolve within the repository.

<a id="req-doc-006"></a>
<a id="req-doc-006-read-only-check-and-idempotent-write"></a>
### 3.6 REQ-DOC-006 Read-only check and idempotent write

docs format --check reports drift and performs no writes. docs format --write produces deterministic UTF-8 source and is idempotent. Writes use temporary sibling files and atomic replacement while preserving existing mode bits.

<a id="req-doc-007"></a>
<a id="req-doc-007-fail-closed-boundaries"></a>
### 3.7 REQ-DOC-007 Fail-closed boundaries

Formatting refuses symlinks, non-UTF-8 source, or paths outside docs. Validation reports malformed document markers, required sections, duplicate/misplaced IDs, incomplete traceability, broken local links, and formatting drift as nonzero results. Neither command invokes shell hooks, GitHub, or subprocesses.

<a id="req-doc-008"></a>
<a id="req-doc-008-current-rules-and-retired-records"></a>
### 3.8 REQ-DOC-008 Current rules and retired records

The normative documents are the documents in `docs/specs/`, `docs/design/`, and `docs/testing/`. They contain only the current rules, and the compatibility that reads past records. A text about compatibility names its Issue and says that new operations cannot use it.

Completed history stays out of the normative documents. `docs/status/retired-requirements.md` lists it and says that it is not normative. The list contains each retired ID, each removed section without an ID, and each section that lost a part. Each row gives the original place and title, the reason, and the place of the current rule, or the reason why no current rule exists. The list names the main commit that holds the full text with its 40 characters.

A normative document does not use a retired ID again. `tests/test_documents.py` reads the list and checks this rule.

<a id="req-doc-009"></a>
<a id="req-doc-009-feature-headings"></a>
### 3.9 REQ-DOC-009 Feature headings

A heading of a normative document names a feature. It contains no Issue, pull request, or ADC number, and its only number is the one that the formatter assigns. A new rule goes into the section of its feature, not into a section for its Issue.

In the source repository, `docs validate` rejects these headings of a normative document:

- A heading with `#` and a digit, or with a number directly after `Issue`, `PR`, or `ADC`.
- A heading whose title, without the number of the formatter, starts with a number and a space. The number can contain points. Write a number at the start of a title as a word, for example `Seventeen Skills`.

A title such as `Existing Issue preservation` is correct. [REQ-DOC-003](#req-doc-003) still defines how the formatter assigns numbers.

<a id="req-doc-010"></a>
<a id="req-doc-010-references-to-python-files"></a>
### 3.10 REQ-DOC-010 References to Python files

In the source repository, `docs validate` fails when a normative document names a `.py` file that does not exist. The error gives the document, the line, and the name.

A name with a directory must exist at that path from the repository root. A name without a directory must exist below `runtime/`, `tools/`, `tests/`, `workflow/`, or `adapters/`. The check does not search `dist/`.

The check ignores fenced code, names with `*`, and placeholders in `<` and `>`. The link check covers link targets. Documents outside the three normative directories can name removed files.

The source repository is a repository with `runtime/p_ases/documents.py`, `workflow/skills/`, and `tools/build_dist.py`. This check and the heading check do not apply to a consumer repository that contains only a distribution.

<a id="observable-behavior"></a>
## 4 Observable behavior

docs validate returns a machine-readable result with status and bounded errors. docs format --check returns a clean result when formatting is stable and a nonzero drift result otherwise. docs format --write reports each changed docs-relative path and leaves a second run unchanged.

<a id="error-and-boundary-behavior"></a>
## 5 Error and boundary behavior

| Condition | Required behavior |
|---|---|
| Missing docs tree or malformed source encoding | Return a nonzero document error without broadening the path scope. |
| Broken local link, duplicate stable ID, or incomplete graph | Report the source path and defect; return nonzero. |
| Formatting check detects changes | Report drift without modifying any byte. |
| Formatting write encounters a symlink or write error | Refuse the target or report the failed path; do not follow the link outside docs. |
| A normative document of the source repository has an Issue number or a second number in a heading, or names a `.py` file that does not exist | Report the document, the line, and the heading or the name; return nonzero. |
| External link is unreachable | Do not fetch it; external link status is not evaluated. |

<a id="security-and-privacy"></a>
## 6 Security and privacy

The formatter only accesses source Markdown below docs and uses local atomic filesystem writes. It does not print document bodies, invoke hooks, use credentials, or mutate GitHub state.
