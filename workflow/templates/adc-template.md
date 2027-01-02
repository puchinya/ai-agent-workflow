# Agent Development Contract — <child-key>

Repository: <owner/repository>
Issue: <issue URL>
Parent contract: <pinned document or commit>
Assigned requirements: <REQ-AREA-NNN, ...>
Dependencies: <issue numbers>
Target release: <explicit value or unspecified>

## Approval summary

### What changes

- <one result for the user, in plain words>

### What stays the same

- <one limit of the work>

### What to know

- <one risk, one open question, or one fact that was not checked; `- なし` when there is none. The complete request with this section has at most 1,900 characters>

## Issue and scope

State the user-visible problem, change kind, boundaries, and implementation owner.

## Requirements

- REQ-AREA-001: <observable obligation and acceptance condition>

## Architecture decisions

Record fixed module/data ownership, runtime boundaries, and any decisions that cannot change during execution.

## Requirement path map

| REQ | Specification | Design | Oracle | Test | Executable test source | Runtime implementation modules |
|---|---|---|---|---|---|---|
| REQ-AREA-001 | docs/specs/example.md#req-area-001 | docs/design/example.md#des-area-001 | docs/testing/example-tests.md#ora-area-001 | docs/testing/example-tests.md#tst-area-001 | tests/test_example.py | runtime/p_ases/example.py |

List every matching traceability row for existing requirements. For a new Issue-specific requirement with no committed row yet, this is its explicit pre-approval map. Use semicolon-separated paths when one cell contains multiple links.

## Path impact classification

| Path | Classification | Reason |
|---|---|---|
| runtime/p_ases/example.py | edit | <why this path changes> |
| docs/specs/shared.md | read-only | <why this dependency is read-only> |

Classify every path in the requirement path map and every Exact changes path exactly once as edit or read-only. Editable paths must appear in Exact changes; read-only paths must not.

## Implementation change boundaries

For ADCs that permit concrete path additions after approval, list the bounded repository path families and protected exclusions. Each family is only an upper boundary; every added exact path still needs an append-only pre-edit scope plan and post-commit applied record. If no additional paths may be registered, state that explicitly and omit this table.

| Family | Record classes | Restrictions |
|---|---|---|
| runtime/p_ases/** | edit; read-only | <allowed modules and protected exclusions> |
| tests/** | edit; read-only | <allowed test scope> |
| docs/specs/**; docs/design/**; docs/testing/** | edit; read-only | <document ownership and exclusions> |

## Artifact impact

- Specification: <create/update docs/specs/<file>.md; or unchanged/not applicable: <reason>>
- Design: <create/update docs/design/<file>.md; or unchanged/not applicable: <reason>>
- Testing: <create/update docs/testing/<file>.md>, docs/testing/traceability.md <or, for a contract that does not lead to ready, only: not applicable: <reason>>
- Status: <create/update links or evidence-only/unchanged/not applicable with reason>

A contract that leads to `ready` names docs/testing/traceability.md in the Testing entry, also when the work does not edit that file.

## Exact change set

List source files and their required behavior.

List the exact initial edit paths separately from the family boundary. Any future concrete path addition must be registered by `issue scope-record prepare` before editing and finalized against the committed diff. Read-only or protected paths cannot be promoted.

## Invariants and non-goals

List prohibited side effects, compatibility promises, destructive operations, and scope exclusions.

## Verification obligations

For each REQ, identify its DES, TST, independent ORA, executable evidence, and unverified environments.

## Acceptance and completion report

Record actual commit, branch, PR identity, exact HEAD, test and CI outcomes, dependencies, risks, and remaining blockers. Never claim a step that was not observed.

