<!-- agent-doc-type: design -->
<!-- agent-doc-schema: 2 -->
# Portable Workflow Design

- Historical progress snapshot (before the later #63 exception close): Issue #63 was OPEN at `phase:requirements`. Its then-current ADC comment #6471580482 had SHA-256 `22ec1585a11d9a791eaf9b0e89baf604775e5168b3f5844a290485a7aab5d218`; its Phase V2 Intent/Applied pair was #6472026312/#6472411402. The V3 recovery generations were #6469356263/#6469538910 and #6469619562/#6470070164. PR #64 HEAD immediately before that documentation update was `5d1267f1ba436d3681ea261372aca6ea084a757e`; it had no current-head Independent Review V2, Readiness PASS, or User Review record. This is a retained historical snapshot, not the current Issue state.
- Current reconciliation (2026-11-21): PR #64 is MERGED and Issue #63 is CLOSED under the one-time development exception. This was not normal P-ASES Final Delivery success. Ruleset and Activation V2 work remains with Issue #71.
- Owning Issue: [Issue #7](https://github.com/puchinya/ai-agent-workflow/issues/7)
- Related specification: [Portable Workflow Specification](../specs/workflow-spec.md)

<!-- contents:start -->
**Contents**
- [1 Context and goals](#1-context-and-goals)
- [2 Requirements traceability](#2-requirements-traceability)
- [3 DES-WF-001 Architecture](#3-des-wf-001-architecture)
- [4 DES-WF-002 Data flow and ownership](#4-des-wf-002-data-flow-and-ownership)
- [5 DES-F01 Consumer gate routing and history](#5-des-f01-consumer-gate-routing-and-history)
  - [5.1 DES-F01-008 Effective branch-policy assessment](#51-des-f01-008-effective-branch-policy-assessment)
  - [5.2 DES-F01-009 Exact-plan Ruleset writes](#52-des-f01-009-exact-plan-ruleset-writes)
  - [5.3 DES-F01-010 V1 preservation and current checks](#53-des-f01-010-v1-preservation-and-current-checks)
  - [5.4 DES-F01-011 Versioned V2 setup and record](#54-des-f01-011-versioned-v2-setup-and-record)
  - [5.5 DES-F01-012 Record-comment effective time](#55-des-f01-012-record-comment-effective-time)
  - [5.6 DES-F01-013 Bootstrap and independent delivery gates](#56-des-f01-013-bootstrap-and-independent-delivery-gates)
  - [5.7 DES-F01-014 Activation-scoped administrator session](#57-des-f01-014-activation-scoped-administrator-session)
  - [5.8 DES-F01-015 Chat-confirmed decisions and separated operations](#58-des-f01-015-chat-confirmed-decisions-and-separated-operations)
  - [5.9 DES-F01-016 Native Independent Review execution and confidence](#59-des-f01-016-native-independent-review-execution-and-confidence)
  - [5.10 DES-F01-018 Exact Phase evidence recovery](#510-des-f01-018-exact-phase-evidence-recovery)
  - [5.11 DES-F01-031 Generic ADC-authorized Phase rebaseline](#511-des-f01-031-generic-adc-authorized-phase-rebaseline)
  - [5.12 DES-F01-038 Historical Binding provenance](#512-des-f01-038-historical-binding-provenance)
  - [5.13 DES-F01-039 Single exact epoch authority](#513-des-f01-039-single-exact-epoch-authority)
  - [5.14 DES-F01-040 Separate append-only journal](#514-des-f01-040-separate-append-only-journal)
  - [5.15 DES-F01-041 One-shot migration state machine](#515-des-f01-041-one-shot-migration-state-machine)
  - [5.16 DES-F01-042 Current evidence selection](#516-des-f01-042-current-evidence-selection)
  - [5.17 DES-F01-043 Shared local eligibility guard](#517-des-f01-043-shared-local-eligibility-guard)
  - [5.18 DES-F01-044 Scoped device-auth Admin client](#518-des-f01-044-scoped-device-auth-admin-client)
  - [5.19 DES-F01-045 Separated policy and merge authority](#519-des-f01-045-separated-policy-and-merge-authority)
  - [5.20 DES-F01-046 Compatibility boundary](#520-des-f01-046-compatibility-boundary)
  - [5.21 DES-F01-047 Retired first V1 migration](#521-des-f01-047-retired-first-v1-migration)
  - [5.22 DES-F01-048 Exact V2 marker contents](#522-des-f01-048-exact-v2-marker-contents)
  - [5.23 DES-F01-049 V2 journal payload](#523-des-f01-049-v2-journal-payload)
  - [5.24 DES-F01-050 Partial-state recovery](#524-des-f01-050-partial-state-recovery)
  - [5.25 DES-F01-051 Phase re-entry before product work](#525-des-f01-051-phase-re-entry-before-product-work)
  - [5.26 DES-F01-052 Reuse existing Activation V2 machinery](#526-des-f01-052-reuse-existing-activation-v2-machinery)
  - [5.27 DES-F01-053 Canonical artifact generation](#527-des-f01-053-canonical-artifact-generation)
  - [5.28 DES-F01-054 Failure-oriented verification](#528-des-f01-054-failure-oriented-verification)
  - [5.29 DES-F01-067 Issue #71 epoch-3 Phase generation](#529-des-f01-067-issue-71-epoch-3-phase-generation)
  - [5.30 DES-F01-090 Successor ADC bootstrap and active Phase bridge](#530-des-f01-090-successor-adc-bootstrap-and-active-phase-bridge)
  - [5.31 DES-F01-091 Pending phase-rework continuation](#531-des-f01-091-pending-phase-rework-continuation)
  - [5.32 DES-F01-092 Applied timestamp reconciliation and Phase resumption](#532-des-f01-092-applied-timestamp-reconciliation-and-phase-resumption)
  - [5.33 DES-F01-093 Exact continuation ADC reader and lineage](#533-des-f01-093-exact-continuation-adc-reader-and-lineage)
  - [5.34 DES-F01-094 Execution transition readback record](#534-des-f01-094-execution-transition-readback-record)
  - [5.35 DES-F01-095 Exact Markdown predecessor parsing and successor chain](#535-des-f01-095-exact-markdown-predecessor-parsing-and-successor-chain)
  - [5.36 DES-F01-096 Generic approved history reader and successor segment](#536-des-f01-096-generic-approved-history-reader-and-successor-segment)
- [6 DES-WF-003 Workspace execution flow](#6-des-wf-003-workspace-execution-flow)
  - [6.1 5.37 DES-F01-097 Combined Phase continuation and Issue #71 User Review](#61-537-des-f01-097-combined-phase-continuation-and-issue-71-user-review)
  - [6.2 6.3 5.39 DES-F01-099 Approved historical commit segment map](#62-63-539-des-f01-099-approved-historical-commit-segment-map)
  - [6.3 6.4 5.40 DES-F01-100 Verification-phase post-rework label validation](#63-64-540-des-f01-100-verification-phase-post-rework-label-validation)
  - [6.4 6.3 6.2 5.38 DES-F01-098 Current ADC pointer and direct predecessor declaration](#64-63-62-538-des-f01-098-current-adc-pointer-and-direct-predecessor-declaration)
  - [6.5 DES-F01-101 Batch the selected ADC journal range](#65-des-f01-101-batch-the-selected-adc-journal-range)
  - [6.6 DES-F01-102 Append one V3 rework generation](#66-des-f01-102-append-one-v3-rework-generation)
  - [6.7 DES-F01-103 Resolve continuation labels from the current Phase graph](#67-des-f01-103-resolve-continuation-labels-from-the-current-phase-graph)
  - [6.8 DES-F01-104 Validate event and publication timestamps uniformly](#68-des-f01-104-validate-event-and-publication-timestamps-uniformly)
  - [6.9 DES-F01-105 Resolve the immutable V3 origin independently](#69-des-f01-105-resolve-the-immutable-v3-origin-independently)
  - [6.10 DES-F01-106 Bind one marker-derived continuation commit](#610-des-f01-106-bind-one-marker-derived-continuation-commit)
  - [6.11 DES-F01-107 Parse generic current continuation markers](#611-des-f01-107-parse-generic-current-continuation-markers)
  - [6.12 DES-F01-108 Reuse command-local ADC history safely](#612-des-f01-108-reuse-command-local-adc-history-safely)
  - [6.13 DES-F01-109 Bound GitHub API child processes](#613-des-f01-109-bound-github-api-child-processes)
- [7 DES-WF-004 Failure handling](#7-des-wf-004-failure-handling)
- [8 DES-WF-005 Authorization boundary and PR handoff](#8-des-wf-005-authorization-boundary-and-pr-handoff)
- [9 Alternatives considered](#9-alternatives-considered)
- [10 Migration gate routing](#10-migration-gate-routing)
- [11 DES-WF-006 Human review and final delivery](#11-des-wf-006-human-review-and-final-delivery)
- [12 Issue #79 — design decisions and ownership](#12-issue-79-design-decisions-and-ownership)
  - [12.1 6.14 DES-F01-110 Issue #71 main integration gate flow](#121-614-des-f01-110-issue-71-main-integration-gate-flow)
  - [12.2 12.1 DES-F79-001 Dedicated rework transition](#122-121-des-f79-001-dedicated-rework-transition)
  - [12.3 12.2 DES-F79-002 Trusted journal and recovery](#123-122-des-f79-002-trusted-journal-and-recovery)
  - [12.4 12.3 DES-F79-003 Head and generation gate](#124-123-des-f79-003-head-and-generation-gate)
  - [12.5 12.4 DES-F79-004 Review classification compatibility](#125-124-des-f79-004-review-classification-compatibility)
  - [12.6 12.5 DES-F79-005 Session boundary](#126-125-des-f79-005-session-boundary)
  - [12.7 12.6 DES-F79-006 Exact merge approval](#127-126-des-f79-006-exact-merge-approval)
  - [12.8 12.7 DES-F79-007 Stable document and package boundary](#128-127-des-f79-007-stable-document-and-package-boundary)
- [13 Issue #81 — standard-host Owner authorization](#13-issue-81-standard-host-owner-authorization)
  - [13.1 DES-OAC-001 Host-mediated explicit authorization](#131-des-oac-001-host-mediated-explicit-authorization)
  - [13.2 DES-OAC-005 User Review rework orchestration](#132-des-oac-005-user-review-rework-orchestration)
  - [13.3 Self-host bootstrap sequencing](#133-self-host-bootstrap-sequencing)
  - [13.4 Issue #81 recovery sequence](#134-issue-81-recovery-sequence)
- [14 Issue #86 — successor ADC Phase receipt lifecycle](#14-issue-86-successor-adc-phase-receipt-lifecycle)
  - [14.1 Successor receipt sequence](#141-successor-receipt-sequence)
- [15 Issue #85 portable exception and consumer acceptance](#15-issue-85-portable-exception-and-consumer-acceptance)
  - [15.1 DES-E2E-001 Isolated consumer scenario](#151-des-e2e-001-isolated-consumer-scenario)
  - [15.2 DES-E2E-002 Host instruction parity](#152-des-e2e-002-host-instruction-parity)
- [16 Issues without labels](#16-issues-without-labels)
  - [16.1 DES-KIND-001 One resolver for the Issue kind](#161-des-kind-001-one-resolver-for-the-issue-kind)
  - [16.2 DES-KIND-002 Labels as an optional assertion](#162-des-kind-002-labels-as-an-optional-assertion)
  - [16.3 DES-KIND-003 Missing phase label](#163-des-kind-003-missing-phase-label)
  - [16.4 DES-KIND-004 Ordinary target without labels](#164-des-kind-004-ordinary-target-without-labels)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
- [DES-WF-001](#des-wf-001) — 3 DES-WF-001 Architecture
- [DES-WF-002](#des-wf-002) — 4 DES-WF-002 Data flow and ownership
- [DES-F01-008](#des-f01-008) — 5.1 DES-F01-008 Effective branch-policy assessment
- [DES-F01-009](#des-f01-009) — 5.2 DES-F01-009 Exact-plan Ruleset writes
- [DES-F01-010](#des-f01-010) — 5.3 DES-F01-010 V1 preservation and current checks
- [DES-F01-011](#des-f01-011) — 5.4 DES-F01-011 Versioned V2 setup and record
- [DES-F01-012](#des-f01-012) — 5.5 DES-F01-012 Record-comment effective time
- [DES-F01-013](#des-f01-013) — 5.6 DES-F01-013 Bootstrap and independent delivery gates
- [DES-F01-014](#des-f01-014) — 5.7 DES-F01-014 Activation-scoped administrator session
- [DES-F01-015](#des-f01-015) — 5.8 DES-F01-015 Chat-confirmed decisions and separated operations
- [DES-F01-016](#des-f01-016) — 5.9 DES-F01-016 Native Independent Review execution and confidence
- [DES-F01-018](#des-f01-018) — 5.10 DES-F01-018 Exact Phase evidence recovery
- [DES-F01-031](#des-f01-031) — 5.11 DES-F01-031 Generic ADC-authorized Phase rebaseline
- [DES-F01-038](#des-f01-038) — 5.12 DES-F01-038 Historical Binding provenance
- [DES-F01-039](#des-f01-039) — 5.13 DES-F01-039 Single exact epoch authority
- [DES-F01-040](#des-f01-040) — 5.14 DES-F01-040 Separate append-only journal
- [DES-F01-041](#des-f01-041) — 5.15 DES-F01-041 One-shot migration state machine
- [DES-F01-042](#des-f01-042) — 5.16 DES-F01-042 Current evidence selection
- [DES-F01-043](#des-f01-043) — 5.17 DES-F01-043 Shared local eligibility guard
- [DES-F01-044](#des-f01-044) — 5.18 DES-F01-044 Scoped device-auth Admin client
- [DES-F01-045](#des-f01-045) — 5.19 DES-F01-045 Separated policy and merge authority
- [DES-F01-046](#des-f01-046) — 5.20 DES-F01-046 Compatibility boundary
- [DES-F01-047](#des-f01-047) — 5.21 DES-F01-047 Retired first V1 migration
- [DES-F01-048](#des-f01-048) — 5.22 DES-F01-048 Exact V2 marker contents
- [DES-F01-049](#des-f01-049) — 5.23 DES-F01-049 V2 journal payload
- [DES-F01-050](#des-f01-050) — 5.24 DES-F01-050 Partial-state recovery
- [DES-F01-051](#des-f01-051) — 5.25 DES-F01-051 Phase re-entry before product work
- [DES-F01-052](#des-f01-052) — 5.26 DES-F01-052 Reuse existing Activation V2 machinery
- [DES-F01-053](#des-f01-053) — 5.27 DES-F01-053 Canonical artifact generation
- [DES-F01-054](#des-f01-054) — 5.28 DES-F01-054 Failure-oriented verification
- [DES-F01-067](#des-f01-067) — 5.29 DES-F01-067 Issue #71 epoch-3 Phase generation
- [DES-F01-090](#des-f01-090) — 5.30 DES-F01-090 Successor ADC bootstrap and active Phase bridge
- [DES-F01-091](#des-f01-091) — 5.31 DES-F01-091 Pending phase-rework continuation
- [DES-F01-092](#des-f01-092) — 5.32 DES-F01-092 Applied timestamp reconciliation and Phase resumption
- [DES-F01-093](#des-f01-093) — 5.33 DES-F01-093 Exact continuation ADC reader and lineage
- [DES-F01-094](#des-f01-094) — 5.34 DES-F01-094 Execution transition readback record
- [DES-F01-095](#des-f01-095) — 5.35 DES-F01-095 Exact Markdown predecessor parsing and successor chain
- [DES-F01-096](#des-f01-096) — 5.36 DES-F01-096 Generic approved history reader and successor segment
- [DES-WF-003](#des-wf-003) — 6 DES-WF-003 Workspace execution flow
- [DES-F01-097](#des-f01-097) — 6.1 5.37 DES-F01-097 Combined Phase continuation and Issue #71 User Review
- [DES-F01-099](#des-f01-099) — 6.2 6.3 5.39 DES-F01-099 Approved historical commit segment map
- [DES-F01-100](#des-f01-100) — 6.3 6.4 5.40 DES-F01-100 Verification-phase post-rework label validation
- [DES-F01-098](#des-f01-098) — 6.4 6.3 6.2 5.38 DES-F01-098 Current ADC pointer and direct predecessor declaration
- [DES-F01-101](#des-f01-101) — 6.5 DES-F01-101 Batch the selected ADC journal range
- [DES-F01-102](#des-f01-102) — 6.6 DES-F01-102 Append one V3 rework generation
- [DES-F01-103](#des-f01-103) — 6.7 DES-F01-103 Resolve continuation labels from the current Phase graph
- [DES-F01-104](#des-f01-104) — 6.8 DES-F01-104 Validate event and publication timestamps uniformly
- [DES-F01-105](#des-f01-105) — 6.9 DES-F01-105 Resolve the immutable V3 origin independently
- [DES-F01-106](#des-f01-106) — 6.10 DES-F01-106 Bind one marker-derived continuation commit
- [DES-F01-107](#des-f01-107) — 6.11 DES-F01-107 Parse generic current continuation markers
- [DES-F01-108](#des-f01-108) — 6.12 DES-F01-108 Reuse command-local ADC history safely
- [DES-F01-109](#des-f01-109) — 6.13 DES-F01-109 Bound GitHub API child processes
- [DES-WF-004](#des-wf-004) — 7 DES-WF-004 Failure handling
- [DES-WF-005](#des-wf-005) — 8 DES-WF-005 Authorization boundary and PR handoff
- [DES-WF-006](#des-wf-006) — 11 DES-WF-006 Human review and final delivery
- [DES-F01-110](#des-f01-110) — 12.1 6.14 DES-F01-110 Issue #71 main integration gate flow
- [DES-F79-001](#des-f79-001) — 12.2 12.1 DES-F79-001 Dedicated rework transition
- [DES-F79-002](#des-f79-002) — 12.3 12.2 DES-F79-002 Trusted journal and recovery
- [DES-F79-003](#des-f79-003) — 12.4 12.3 DES-F79-003 Head and generation gate
- [DES-F79-004](#des-f79-004) — 12.5 12.4 DES-F79-004 Review classification compatibility
- [DES-F79-005](#des-f79-005) — 12.6 12.5 DES-F79-005 Session boundary
- [DES-F79-006](#des-f79-006) — 12.7 12.6 DES-F79-006 Exact merge approval
- [DES-F79-007](#des-f79-007) — 12.8 12.7 DES-F79-007 Stable document and package boundary
- [DES-OAC-001](#des-oac-001) — 13.1 DES-OAC-001 Host-mediated explicit authorization
- [DES-OAC-005](#des-oac-005) — 13.2 DES-OAC-005 User Review rework orchestration
- [DES-E2E-001](#des-e2e-001) — 15.1 DES-E2E-001 Isolated consumer scenario
- [DES-E2E-002](#des-e2e-002) — 15.2 DES-E2E-002 Host instruction parity
- [DES-KIND-001](#des-kind-001) — 16.1 DES-KIND-001 One resolver for the Issue kind
- [DES-KIND-002](#des-kind-002) — 16.2 DES-KIND-002 Labels as an optional assertion
- [DES-KIND-003](#des-kind-003) — 16.3 DES-KIND-003 Missing phase label
- [DES-KIND-004](#des-kind-004) — 16.4 DES-KIND-004 Ordinary target without labels
<!-- heading-map:end -->


<a id="context-and-goals"></a>
## 1 Context and goals

The workflow must feel consistent in three agent hosts while respecting each host's plugin format. The source remains repository-owned Markdown, standards, and a standard-library Python CLI. Host packages are deterministic projections of that source, not separate authoring trees.

Goals are explicit Issue authority, progressive context loading, reliable local verification, exact-byte records, independent review evidence, and reproducible delivery gates. The current product exposes 17 Skills and the `python -m p_ases` namespace CLI; no remote service or persistent runtime process is introduced.

Legacy design note: detailed procedures below that still mention the former flat CLI or ten-Skill execution sequence are historical Agent Workflow behavior. The current interface and Skill inventory are defined by `python -m p_ases --help`, the README, and `workflow/skills/`.

<a id="requirements-traceability"></a>
## 2 Requirements traceability

| Requirement | Design consequence |
|---|---|
| One semantic owner per rule | Workflow phase policy lives in this specification; CLI data and failure semantics live in the [Runtime specification](../specs/runtime-spec.md). |
| Seventeen host-portable Skills | The exact canonical inventory lives under `workflow/skills/`; the distribution builder copies it unchanged. |
| Compact context routing | The runtime emits validated paths and identifiers rather than document contents. |
| Review is evidence, not approval | Self-review and independent-review records bind claims to contract units, checklist, and exact PR HEAD. The host must spawn and join a native child even when optional host IDs are unavailable; those IDs affect recorded confidence, not whether the review runs. Runtime context-ID validation does not authenticate the host session. |
| Self-review covers the complete approved contract | A schema-v2 contract-conformance layer records evidence for deterministic H2 units; safely normalized new Reviewer Checklist H2 may be excluded, while legacy/non-canonical historical checklist H2 remains covered as a unit. The Reviewer Checklist remains a separate concise summary. |
| Durable documents agree in the final result | The Issue carries Specification, Design, and Status decisions; implementation checks them against the final diff, and self-review verifies alignment. Artifact creation/edit order is not an acceptance condition. |
| Four evidence gates precede Required Checks | The delivery gate checks Final Verification, self-review, QA, and Independent Review in order before Required Checks for the same current HEAD. |
| Host-specific packages differ | The builder emits three isolated packages from shared sources and adapters. |
| Work context is reproducible | `work base`, `work branch`, and `work bind` freeze identity; `work recover` verifies an existing immutable binding and cannot synthesize a missing one. |
| Approved Contract execution has a stable workspace | The Contract execution Skill asks the host to reuse/create its native isolated workspace according to policy, then writes a local Issue execution binding before edits; host lifecycle stays outside the runtime. |
| Execution authorization continues to the review PR | An approved Issue contract covers routine Issue-scoped commit/push/PR/review-phase/self-review/check operations; Skills do not add a PR-specific prompt. |
| Activation administrator authority is temporary and owner-mediated | Only the two explicit Activation admin commands create a private browser-device-auth child session; ordinary commands retain ambient authentication and never escalate. |
| Implementation owns end-to-end handoff | The implementation flow continues through a review-ready PR, exact-HEAD self-review, and delivery gate before reporting completion. |
| New Contract layout is checked without changing legacy publication | A separate read-only preflight validates the canonical template's physical H2 structure before new-template contracts are saved or published; the historical comment and mirror path remains unchanged. |
| Chat project instructions work across hosts | One Japanese project-instructions body uses one repository URL substitution and describes only capabilities available to the active chat; it does not depend on installing this workflow plugin. |
| [REQ-F01-171](../specs/workflow-spec.md#req-f01-171) | [DES-F01-101](#des-f01-101): Two complete journal snapshots bound one selected ADC range; per-generation direct reads and exact immutable fingerprints remain mandatory. |
| [REQ-F01-172](../specs/workflow-spec.md#req-f01-172) | [DES-F01-102](#des-f01-102): The append-only V3 phase-rework generation preserves V2 bytes and permits one exact one-shot transition. |
| [REQ-F01-197](../specs/workflow-spec.md#req-f01-197) | [DES-F01-127](runtime-design.md#des-f01-127): ADC repair uses the same ordinary-Issue eligibility rule as Owner V4 and carries one exact observation to publication. |
| [REQ-F01-198](../specs/workflow-spec.md#req-f01-198) | [DES-F01-128](runtime-design.md#des-f01-128): Historical integration authorization and current-ADC continuation remain separate evidence scopes. |
| [REQ-F01-199](../specs/workflow-spec.md#req-f01-199) | [DES-F01-129](runtime-design.md#des-f01-129): Successor behavior inherits timestamp pins from its direct predecessor and uses canonical Recovery. |
| [REQ-F01-202](../specs/workflow-spec.md#req-f01-202) | [DES-F01-132](runtime-design.md#des-f01-132): A successor ADC receives a new append-only receipt chain only after prior Phase progress is verified. |
| [REQ-F01-203](../specs/workflow-spec.md#req-f01-203) | [DES-F01-133](runtime-design.md#des-f01-133): A bounded pre-edit plan and exact post-commit record track additions within the ADC boundary. |
| [REQ-RT-014](../specs/runtime-spec.md#req-rt-014) | [DES-F01-132](runtime-design.md#des-f01-132): CLI receipt reissue is technical evidence; it never changes phase labels. |

<a id="des-wf-001"></a>
<a id="des-wf-001-architecture-and-phase-authority"></a>
<a id="des-wf-001-architecture"></a>
## 3 DES-WF-001 Architecture

```text
workflow/ ─────┐
runtime/ ──────┼──> tools/build_dist.py ──> dist/openai|claude|antigravity
adapters/ ─────┘             │
                             └──> tools/validate_dist.py

consumer Issue + .agent/project.json
                 │
                 v
          P-ASES CLI (python -m p_ases)
          ├── project status / context show (read-only)
          ├── ADC / Issue / work / PR routes
          ├── verification / acceptance / audit / review
          ├── delivery and parent integration
          └── authenticated GitHub API boundary
```

`workflow/`, `runtime/`, and `adapters/` are canonical hand-authored trees. `dist/**` is generated and MUST NOT be hand-edited. The CLI is a one-shot Python 3.10+ application using the standard library. GitHub transport is isolated in one module. Git lifecycle commands are isolated in `git.py`; they use subprocess argv, never shell interpolation. Tests replace those boundaries with fakes and do not use network credentials.

The ordinary single/child phase path is `requirements -> [specification] -> [design] -> ready -> execution -> verification -> user-review -> closed`. Parent Issues keep `requirements -> ready -> execution -> integration -> user-review -> closed`. The only optional-phase edges are the two single skips and the combined skip from requirements to ready; each skip has an independent ADC-backed reason. `closed` remains an internal terminal state and is never a repository label. Fixed parent #26 and Bootstrap #27–#32 bypass the new ordinary evidence gate.

<a id="des-wf-002"></a>
<a id="des-wf-002-data-flow-and-artifact-ownership"></a>
<a id="des-wf-002-data-flow-and-ownership"></a>
## 4 DES-WF-002 Data flow and ownership

1. A Skill starts from an Issue and reads only the routing data and documents relevant to that task. The Issue declares structured document decisions; older link-only sections remain routable.
2. A consumer's `.agent/project.json` is parsed and fully validated before profile-dependent output or hook execution.
3. Context resolution emits a compact, deterministic manifest. It never writes consumer-controlled files.
4. Contract, receipt, QA, and review payloads are validated locally before GitHub mutations. New contract input with a recognizable legacy Reviewer Checklist H2 is structurally normalized before its exact payload SHA is computed; item text/order and bytes outside the checklist remain unchanged, and ambiguous prose fails closed. Historical approved bytes remain readable and restorable unchanged. Final Verification requires a clean worktree and exact local/PR HEAD equality, then publishes only command identities and hashes. Self-review binds the named approved contract ID and verified SHA, derives exact-byte section identities, and keeps contract conformance separate from checklist review. QA remains a separate HEAD/contract-bound result. A dedicated host-native subagent authors Independent Review after reading the exact subject, complete approved Contract, checklist, full diff, and tests. The host owns spawn/join/cancel and provenance; the runtime does not spawn agent binaries or treat distinct context IDs as proof of host identity. The parent ingests the child's unedited result through the existing audit route. Each immutable comment is read back by exact ID before its pointer is changed; a failed readback or changed state leaves orphan evidence.
5. Current work routes through ADC and Issue validation, exact-base work binding, PR establishment, subject-bound Verification and Acceptance evidence, separate Audit and User Review, and the delivery gate. Each mutation is followed by exact readback; any new subject commit invalidates evidence bound to the previous HEAD.
6. `build_dist.py` constructs each host package in memory from canonical source and adapter metadata, then writes a deterministic path set.

`phase_evidence.py` owns the `PASES_PHASE_DECISION_V1` model, canonical JSON codec, document hashing, generation-scoped predecessor lookup, and two complete direct/list/direct identity snapshots. The record is a technical receipt derived from the current approved ADC, not a user approval. `ExecutionBinding` records the dedicated Issue branch and the `work` route appends an immutable binding generation when the approved ADC is explicitly superseded, retaining the original base, branch, worktree, and initial HEAD. Specification receipts inspect only specification artifacts; design receipts also verify the unchanged specification predecessor; ready receipts verify the completed predecessor chain and ready-stage documents. A changed prior artifact blocks dependent receipts. Ready resolves each `REQ`/`DES`/`ORA`/`TST` link to a canonical file in the same commit, checks the actual anchor, verifies the ADC path or explicit unchanged decision, and reads each executable test source from the commit tree. `github.py` reads and writes comments, Issues, labels, definitions, and branch refs; `git.py` supplies the local branch, HEAD, and ancestry checks. Every ordinary single/child phase transition verifies the actual kind, approved ADC, current Activation/Gate Selection, branch, and binding. `ready -> execution` rebuilds the ready decision on the current HEAD before any label write. Advance re-reads the Issue and evidence immediately before its label mutation and then reads the full Issue state back. Unchanged labels survive the transition. Existing child Issues are checked in place and never reset to requirements.

<a id="des-f01-workflow-consumer-activation"></a>
<a id="des-f01-consumer-gate-routing-and-history"></a>
## 5 DES-F01 Consumer gate routing and history

Migration routing is selected only for the exact P-ASES repository plus its fixed #26–#32 cohort. The consumer path is selected for other repository/Issue pairs even when the Issue number overlaps that cohort. The project locator names the consumer's one marked Activation Issue; it is not proof. ADC comments and their pointer journal define the proposed and approved policy generations.

Consumer Activation is a resumable seven-stage transaction: `DISCOVER_AND_PREFLIGHT`, `PREPARE_SETUP_BRANCH`, `POLICY_PLAN`, `AWAIT_OWNER_POLICY_DECISION` when a write is needed, `APPLY_AND_READBACK`, `SETUP_PR_REVIEW_AND_MERGE`, then `ACTIVATION_RECORD`. The typed checkpoint binds the repository/owner, Activation Issue and ADC generation, default-branch base, predecessor record, committed setup profile SHA, canonical plan SHA, policy evidence, and current stage. Stage 2 creates or resumes only the one-file setup branch; its name binds the default-branch base, and it never creates the V2 setup PR. A create/update plan waits for one exact V3 chat-confirmed `RULESET_PLAN_APPLY` owner decision and the existing two-line #57 approval, followed by isolated browser device Admin auth; no owner-local approval TTY is required. Exact owned policy is a zero-write `NOOP`. Only after verified double readback does Activation create/reuse the policy-bound V2 setup PR. If current policy no longer matches an open setup proposal, Activation leaves that immutable PR untouched, prepares a new branch generation bound to the current policy, and recomputes the canonical plan before creating another PR. Repeated calls recompute exact subjects and safely resume; stale branch/profile/plan state, 403, collisions, or legacy conflicts remain blocked. The Admin credential is never passed to the regular PR writer. Ruleset discovery, planning, apply, ownership proof, and effective-policy checks belong to this Activation transaction; normal Phase, Verification, Readiness, User Review, Final Delivery, and owner merge evaluation do not invoke them. Complete Consumer Activation V2 only after #64 merges. No phase label changes during setup or Activation verification. No-op and pending statuses include a complete mode-specific setting inventory; external-reviewer V1 marks the solo-owner Ruleset as `UNSUPPORTED`, which is outside its mandatory settings. Each successful Activation comment is linked to the previous record ID. For each Required Check, issuance selects the latest run created no later than the exact PR `merged_at`, with Check Run ID as the deterministic tie-breaker for equal `created_at`; that run must be completed successfully at or before merge. A pending or failed run at merge cannot be rescued by a post-merge rerun. History reads validate every comment, ADC generation, PR subject and setup branch, main ancestry, pinned Required Check Run IDs/results and their completion-before-merge bound, merger, and predecessor, then compare complete marker snapshots before returning. A partial approval without its Activation record is never treated as active; an exact retry can finish that same PR only.

The setup PR's verified `merged_at` controls strict Issue creation-time routing; the later record-comment timestamp is retained and checked as history. A later Activation appends a successor and does not change older Gate Selection payloads. New selection chooses the latest merged Activation before the Issue's `created_at`; re-running gate-policy follows an existing selection's exact Activation Comment ID and digest through history. Phase validation resolves the same historical authority. The consumer path stores the Activation Issue number in the Gate Selection while preserving the existing fixed-cohort payload shape.

<a id="des-f01-008"></a>
<a id="des-f01-008-effective-branch-policy-assessment"></a>
### 5.1 DES-F01-008 Effective branch-policy assessment

`branch_policy.py` remains pure: it combines the branch flag, legacy protection read, effective branch rules, Ruleset details, current profile mode, and exact trusted checks into the #62-compatible `EffectiveBranchPolicy`. `github.py` owns the GitHub reads and reports HTTP status codes without logging credentials. A 403 is `UNAVAILABLE`; only a verified 404 is evidence that legacy protection is absent. Consumer Activation V2 issuance requires `VERIFIED` plus the active repository Ruleset and readable policy endpoints. This assessment is not part of ordinary Final Delivery or owner merge-gate evaluation.

<a id="des-f01-009"></a>
<a id="des-f01-009-exact-plan-ruleset-writes"></a>
### 5.2 DES-F01-009 Exact-plan Ruleset writes

`ruleset_management.py` builds the one canonical plan from repository/owner identity, the configured Activation Issue, the exact committed setup-branch profile SHA, default-branch policy, the one same-name repository Ruleset, its ownership predecessor, and open PRs. The plan digest also binds the ADC/predecessor/setup-branch generation for Activation. A create/update plan stays pending until the exact V3 chat-confirmed decision and existing owner-authenticated Issue #57 approval are read back. The isolated browser device Admin client then calls the existing `apply_ruleset_plan`; it is the only Ruleset writer. Before a POST or PUT it atomically writes a local intent bound to the plan, approval ID, and predecessor. A retry after `WRITE_STARTED` performs reads only: it verifies the original preconditions, the unique exact Ruleset ID/body, and the effective policy, then appends or reuses the one matching ownership record. An exact already-owned policy is a zero-write `NOOP`. No intent means an unowned same-name Ruleset cannot be adopted. Ambiguous state blocks without a second write or rollback. Ordinary Activation users do not run a separate Ruleset preparation workflow.

The managed state is `P-ASES Final Delivery (managed)` at repository scope, active on `~DEFAULT_BRANCH`, with no bypass actors, the exact trusted Required Check set, zero required approvals, resolved review threads, supported merge methods, and `non_fast_forward`. The exact body digest, owner-approval comment ID, and predecessor form append-only ownership evidence on the configured Activation Issue. Future PUTs require the prior ruleset ID and digest from that evidence. Other Rulesets and legacy protection are never mutated. An independently observed legacy approval requirement is retained as a constraint; it cannot be overwritten by the managed Ruleset's lower approval count.

<a id="des-f01-010"></a>
<a id="des-f01-010-v1-preservation-and-current-checks"></a>
### 5.3 DES-F01-010 V1 preservation and current checks

V1 record payloads, creation-time semantics, and existing Gate Selections retain their original representation. Existing Issues resolve their pinned record through a shared strict-prefix history reader, then run the current live policy and runtime checks. A later corrupt V2 record is outside an older Issue's validated prefix; corruption in the selected prefix still blocks. New selection and successor setup read the full Activation chain.

<a id="des-f01-011"></a>
<a id="des-f01-011-versioned-v2-setup-and-record"></a>
### 5.4 DES-F01-011 Versioned V2 setup and record

V2 uses separate setup, approval, and record markers. Its setup binds the raw committed profile bytes, explicit `solo_owner` mode, required `(context, App ID)` checks, exact setup branch generation, managed Ruleset ID, exact earlier Ruleset applied-record ID, and effective-policy digest. The setup PR is created only after provisioning has been verified; it never represents a planned or pending policy as applied. Verification reads current policy during merged-PR validation and repeats the full read immediately before publishing the Activation record; both snapshots must match the setup's branch, Ruleset ID, applied-record ID, and policy digest. The record keeps the V1 merge and check evidence and adds those V2 fields. V1 serialization remains byte-for-byte stable. Existing V2 history validates the Ruleset ownership prefix through its bound applied-record ID; new V2 issuance checks the full ownership history.

<a id="des-f01-012"></a>
<a id="des-f01-012-record-comment-effective-time"></a>
### 5.5 DES-F01-012 Record-comment effective time

For V1, `activated_at` remains the setup PR `merged_at`. For V2, the record's GitHub comment `created_at` supplies `activated_at`; it is retained from direct/list/direct readback rather than inferred from a setup PR. Gate selection compares Issue `created_at` strictly with that time, so an Issue in the merge-to-record gap continues to use the previous eligible V1 record.

<a id="des-f01-013"></a>
<a id="des-f01-013-bootstrap-and-independent-delivery-gates"></a>
### 5.6 DES-F01-013 Bootstrap and independent delivery gates

**Historical delivery sequence, superseded by the one-time development exception:** the former #63 route described implementation; successor ADC and Phase receipts; PR #64 current-HEAD gates and `Refs #63` merge; then Activation V2, Ruleset readback, and one-shot Issue closure. PR #64 is merged and Issue #63 is closed. The exception close did not establish normal Final Delivery success; outstanding Ruleset/Activation V2 work is tracked by Issue #71. Preserve this sequence and its evidence only as history; do not replay it. Final Delivery's P-ASES evidence includes exact HEAD/ADC/Binding/Phase, Verification, Acceptance, Self-Audit, Independent Review, User Review, trusted Required Checks, PR identity and mergeability. For `solo_owner`, the normal `PASES_FINAL_DELIVERY_V3` explicitly has no branch-policy digest; V1/V2 stored result bytes and hashes remain unchanged. Final Delivery and owner merge gates do not read Rulesets or require a managed/effective policy. GitHub enforces its native branch/merge constraints at merge time and a rejection blocks without bypass or retry. Historically, #63 used the deferred association while ordinary PRs kept standalone `Closes #N` and normal GitHub auto-close behavior. The shared closing-reference detector recognizes case-insensitive GitHub close/closes/closed, fix/fixes/fixed, and resolve/resolves/resolved forms with optional colons and supports both `#N` and `OWNER/REPO#N`; repository-qualified references are compared against the target repository case-insensitively. The former #64 merge preflight applied this detector to PR title/body, all commits and the planned merge message, then also checks GitHub `closingIssuesReferences` and Issue cross-reference metadata. Any auto-close token/relation or incomplete read blocks; merge and merged-commit readbacks use the same detector. Activation `ACTIVE` is post-merge completion evidence and does not gate the earlier #64 merge; its `created_at` must be later than the #64 merge. PR #62 later reuses the shared branch-policy and profile APIs without changing its #60 ADC or closing association. Before User Review readiness, the host starts and joins one dedicated native Independent Review subagent and obtains its actual result. The child authors the raw context artifact and the parent ingests it unchanged. The V2 review record reports `HIGH` when all spawn/session, reviewer, and implementation-binding identifiers are available and match, or `LIMITED` when any are unavailable. Missing identifiers alone do not block an actual child review or Readiness. No child result, failed or unknown spawn/join, known implementation-context result, stale HEAD, malformed result, available mismatching binding, or blocking finding blocks. A complete current PASS set triggers one automatic User Review session start; that pending session is not an approval.

`ExecutionBinding` uses the current nine-field row, including `branch_ref`, either as a single record or inside the append-only history wrapper. The prior eight-field form is outside the supported contract and may be rejected by read/resume commands; callers must not assume compatibility, branch inference, migration, or automatic rewrite. At `ready`, a linked test source file must already exist in the branch commit, but it may be a failing scaffold awaiting implementation; the receipt binds its path and bytes without claiming a test pass. Execution may extend that source, and later verification establishes the outcome.

After `issue advance` attempts its label PUT, both a normal response and an error/lost response take the same readback path. The runtime checks Issue number, repository URL, non-PR/open identity, unchanged body and complete intended label set, including kind, phase, and attention. Ordinary Issues also revalidate the current approved ADC pointer and comment generation. Any mismatch returns `BLOCKED` and states that the PUT may already have applied; the runtime does not roll labels back or retry automatically.

The existing `kind:parent` definition remains migration-owned; ordinary procedures create no kind label ([DES-KIND-002](#des-kind-002)). `issue_graph.py` owns only the child initialization definition `phase:requirements` (`0e8a16`, `Workflow phase: requirements`). It checks the repository definition before creating a child, creates a missing definition with exact readback, then creates the child with that label and existing `enhancement`. Existing children may have one matching `kind:child` label, and must have at most one valid phase and at most one attention label. Fixed legacy Bootstrap children #27–#32 are read without automatic relabeling. A create response lost after GitHub writes is recovered only when one exact child marker can be read back.

The structural Contract preflight is a separate local flow: the CLI reads the explicit source path, `contracts.py` reuses `_prepare_contract_input` and `_contract_h2_headings`, and bounded JSON reports the normalized payload identity. It neither writes a mirror nor contacts GitHub. The implementation Skill invokes it before saving or publishing new contracts created from the canonical template; legacy contract APIs and historical reads do not depend on it.

<a id="des-f01-014"></a>
### 5.7 DES-F01-014 Activation-scoped administrator session

`admin_auth.py::temporary_admin_client` supports only `isolated-gh-device`. Each Activation Admin command requires the shared local interactive guard and runs `gh auth login --hostname github.com --web --git-protocol https --insecure-storage` in its own child with a new mode-0700 `GH_CONFIG_DIR`; all four ambient token variables are removed from login and API child environments. The operator must confirm local host control in the visible terminal. The existing normal `gh` config is unchanged, and there is no PAT, App, network-secret, or ordinary-credential fallback. Authentication is not approval.

The isolated config is deleted best-effort on exit, errors, SIGINT, and handled SIGTERM; that does not revoke the GitHub OAuth grant. The private config is passed only to its scoped `gh` children, and all four ambient token variables are removed. No token is written to arguments, logs, JSON, artifacts, chat, or parent `os.environ`; same-OS-user subprocesses are not a strong sandbox. Before an Admin plan or apply, the selected authenticated client verifies owner/repository IDs, owner login, `permissions.admin=true`, collaborator `admin`, and complete legacy protection, Ruleset, and effective-policy reads. A 403 is unavailable. Admin-plan writes only a local canonical blocker-free plan. Admin-apply validates the exact plan and distinct approval, then reuses the single existing Ruleset writer, durable intent, and readback.

<a id="des-f01-015"></a>
### 5.8 DES-F01-015 Chat-confirmed decisions and separated operations

`owner_consent.py` preserves V1 delegated and V2 owner-local-TTY semantics and adds V3 `chat_confirmed_gh_v1` records. V3 means operator-reported direct same-conversation user approval followed by an authenticated GitHub owner action. It does not provide an independent broker, signed chat, or cryptographic user-role provenance. `approval_scope_sha256` binds the exact presentation and is not a signature. The chat host must provide a real direct user-role event; otherwise the path blocks as `CHAT_PROVENANCE_UNAVAILABLE` and does not write. The standard route has no owner-local approval TTY, SHA retyping, GitHub UI, `--approved`, or file-based consent. CLI `owner-authorize-commit` fails closed; only the in-process chat integration passes an ephemeral typed grant to the writer.

`owner_authorization.py` builds and revalidates a canonical exact-scope plan, verifies the configured owner actor and current subject, appends once through the `GitHub` adapter, and performs complete direct/list/direct readback. V3 binds repository/Issue/operation/subject, plan and approval-scope digests, optional PR/HEAD, owner ID, channel, and predecessor. V1/V2 history remains append-only and unchanged. GitHub API reads and writes stay in `github.py` and invoke only `gh`; JSON request bodies use stdin. Repository refs and Git objects use the existing Git boundary for fetch/push/readback. No connector, SDK, direct HTTP, or UI write is accepted.

History collection recognizes owner decisions only when the body starts with the exact owner-decision HTML marker prefix, and recognizes User Review decisions from the top-level JSON `schema`. Unknown or malformed carrier-shaped records block; ordinary contract prose that mentions schema names is ignored. This keeps unrelated Issue comments out of the append-only carrier chain without weakening validation of actual records.

The four operation classes are separate: ADC_SUPERSEDE binds exact successor bytes and the direct current approved predecessor, then uses the existing ADC publisher. The former Issue #63-specific automatic Phase Intent/Applied writer is retired; active Phase state uses generic/current-only readers, and sealed V1 adoption remains immutable compatibility. RULESET_PLAN_APPLY binds the exact plan and additionally verifies the existing exact two-line #57 approval before the single Ruleset writer; USER_REVIEW uses a dedicated V3 carrier bound to session, Readiness, ADC, HEAD, feedback and plan scope and enters the existing full evaluator; Setup PR and #64 each use independent exact-HEAD PR_MERGE decisions. The GitHub read verifier is a transport identity distinct from the pinned repository owner and PR author. It never supplies owner identity or approval authority. Final Delivery repeats User Review carrier and snapshot reads. Merge gates, durable intent and read-only recovery remain unchanged.

**Status: RETIRED; historical design record only.** `phase_rebaseline.py` no longer exists as an active writer and MUST NOT be restored or invoked. This preserved #63 account describes its former validation of the approved ADC pointer chain from the pinned baseline. The original V1 Intent/Applied pair remains immutable evidence for the first physical `ready -> requirements` label update; active runtime does not replay the retired writer or traverse old ADC bodies. Both published V1 payloads recorded `executor_user_id`, checked against the stable GitHub User author and paired Applied author; the backward-compatible form could omit that optional field. The two incomplete #63 ADC edges were authorized by the then-current ADC and recorded through V3 pairs under DES-F01-018. Later ordinary ADC generations used V2 pairs linked to the preceding Applied ID and payload digest. V2 `adopt_existing_requirements` bound the Issue body digest and complete sorted labels, required `requirements` and `kind:single`, and made no label update. The historical runtime reread carrier history, Issue state, and ADC generation before Applied; interrupted Intent recovery appended only its exact matching Applied record. These details describe the retired route; active lifecycle paths use generic/current-only validation, and the immutable #63 journal remains historical evidence.

For a new approved ADC publication, the shared `validate_approval_ready_adc` check is run from owner-plan preview, chat-confirmed commit, `publish_adc`, and direct CLI publication before the first write. It checks final title/header/status and, for a successor, exact equality between the candidate's declared predecessor Issue/comment/SHA and the currently verified approved pointer. It never rewrites bytes after approval. `parse_adc` and `verify_adc_generation` remain structural/history readers so a prior immutable approved pointer whose body contains draft-only text remains readable; draft publication is unchanged.

<a id="des-f01-018"></a>
<a id="des-f01-018-exact-phase-evidence-recovery"></a>
<a id="des-f01-016"></a>
### 5.9 DES-F01-016 Native Independent Review execution and confidence

The host owns the review lifecycle. Once the exact current subject exists and its Verification Plan is frozen, it starts one dedicated native child. It does not wait for CI or the local verification; the child reads their records when they are finished. The host waits for that child to finish, and collects the child's own result. Missing host-reported spawn/session, reviewer, or implementation-binding identifiers do not suppress this lifecycle. The child emits `PASES_INDEPENDENT_REVIEW_CONTEXT_V2`: one evidence-backed `review_units` row for every current ADC requirement ID and Reviewer Checklist ID, plus typed finding rows with `blocks_readiness`. The child writes this file itself and reports its digest ([DES-RVO-001](runtime-design.md#des-rvo-001)). The host records every identifier it can supply and passes the child's file unchanged to the runtime. A complete matching identity set yields `HIGH`; missing optional identifiers yield `LIMITED` and are listed. The runtime never infers that a child ran from IDs or from an artifact alone.

The child's result must bind the current repository, Issue, PR, approved ADC, HEAD, full diff, checklist, and test evidence. Runtime compares the child-authored review-unit IDs against the exact current required set. Missing, duplicate, unknown, or failed units prevent PASS. `PASES_INDEPENDENT_REVIEW_V3` persists those unit results and C blocking flags; unresolved A/B findings block by severity, while unresolved C findings block when the child explicitly sets `blocks_readiness=true`. No child result, failed or unknown spawn/join, implementation-context identity, stale or malformed result, available binding mismatch, incomplete checklist, non-PASS verdict, unresolved A/B finding, or blocking C finding remains blocking. Missing IDs alone do not block a valid joined child's result. Independent Review remains a required gate before Readiness and the User Review handoff; confidence describes provenance completeness and does not replace performing the review. V1/V2 bytes and readers remain unchanged for historical inspection, but cannot satisfy current Readiness without V3 coverage. Verification, Acceptance, Self-Audit, CI, User Review, Final Delivery, and merge gates otherwise remain unchanged.

<a id="des-f01-018"></a>
### 5.10 DES-F01-018 Exact Phase evidence recovery

**Status: RETIRED; historical design record only.** This V3 Phase receipt path recorded the two former #63 ADC-edge recoveries listed in REQ-F01-018. Its records bound the predecessor/successor ADCs, prior Applied, Issue body, full labels, operation, phases, and executor; the first edge performed at most one `execution -> requirements` label update and the second adopted `requirements` without a write. The dedicated writer route is retired. Preserve its V1/V2/V3 bytes and #63 journal; active Phase lifecycle operations use generic/current-only readers and do not replay these edges or traverse old ADC bodies.

<a id="des-f01-031"></a>
### 5.11 DES-F01-031 Generic ADC-authorized Phase rebaseline

The former Issue #63-specific `phase_rebaseline.py` route is retired. The ordinary restart path remains generic: `issue phase-restart ISSUE` verifies the exact current approved ADC and parses one canonical `PASES_PHASE_RESTART_AUTHORIZATION_V1` block outside code fences. It accepts only an open single or child Issue at `phase:execution`, with a matching current ExecutionBinding generation and the exact `execution -> requirements` declaration. No Issue number, SHA, title, or prose sentence is embedded in the generic policy.

The operation serializes canonical Intent and Applied comment records. Intent is persisted and read back before the final live-state recheck. The sole full-label update is permitted only while the complete label set still matches the planned before-state. Applied is written only after exact after-state readback. Each carrier is verified by complete direct/list/direct snapshots, stable GitHub User identity, exact Issue/repository URLs, immutable created/updated timestamp, and byte-identical body. Restart history discovery retains malformed/edited reserved marker candidates even when bounded comment punctuation/whitespace edits (including separated hyphens) change their first line; ordinary prose mentions outside a header are ignored. These candidates block rather than disappear from the journal. Lost responses are reconciled by reads and cannot cause a second update. There is no atomic GitHub ETag/CAS guarantee for the label endpoint; the workflow assumes one P-ASES writer and blocks on any observed competing state.

An Applied record defines the active Phase generation for its exact ADC and Binding. Existing V1 phase decisions need no schema rewrite. While a restart Applied record is active, new phase receipts use `PASES_PHASE_DECISION_V2` and bind the Applied comment ID and exact body digest; V1 serialization stays byte-identical. The reader recognizes the reserved plain-text `PASES_PHASE_DECISION_V*` marker family, parses only canonical V1/V2 bodies, and verifies recognized history direct/list/direct against the authenticated GitHub User. A malformed edited header remains a history candidate and blocks the operation. Generation lookup compares the initial candidate IDs/bodies with the later verified history, blocking an edit or deletion between reads. With no restart marker, generation lookup parses every reserved Decision candidate before returning: malformed candidates and canonical V2 without an Applied predecessor block, while valid V1-only history preserves the pre-restart route. The current approved ADC, current Binding, and matching restart Applied record are revalidated at each later phase transition. Old decisions remain historical and cannot satisfy the restarted generation even when they name the same ADC. A completed restart replay is a NOOP only at its exact after-label snapshot or when an unbroken same-generation V2 chain explains the live labels. Each receipt in that chain is revalidated read-only against ADC-declared paths, authorized skip reasons, regular branch blobs and SHA-256 values at the receipt commit, and normal READY traceability constraints; linked documents for authorized skipped specification/design roles are fetched from that same historical commit, while executable sources are loaded only for current ADC requirement rows. Existing path, anchor, skip, allowlist, committed-blob, digest, and source checks remain authoritative; later working-tree state is not used to invent historical evidence. A later execution label also requires READY proof revalidation. For a later authorized restart, the predecessor is the newest valid Applied or Phase Decision event; a later decision therefore supersedes an older Applied event as the immediate predecessor. An incomplete restart Intent from any prior ADC generation blocks all further Phase operations. If no restart record exists for a normal execution, the ordinary ADC/Binding generation remains active. A later successor ADC requires its own authorized generation and cannot inherit the prior restart authority.

The exact approved ADC is the only authorization for a single rebaseline. Intent/Applied receipts are technical records. The typed authorization marker is one-shot, current-pointer-bound, and has a fixed transition pair and `max_applications=1`; absent, duplicate, edited, stale, malformed, or mismatched markers block before writes. The former Issue #63 `phase_rebaseline.py` writer is retired; sealed V1 adoption and all published V1/V2/V3 records remain immutable compatibility history. Current Phase operations use generic/current-only validation without Issue-number-specific routing.

<a id="des-f01-038"></a>
### 5.12 DES-F01-038 Historical Binding provenance

Treat the missing old ExecutionBinding as an absent capability with a stable BLOCKED_BINDING_PROVENANCE_MISSING result. Preserve the five-generation digest only as an opaque historical reference with provenance UNVERIFIED. The epoch selector has its own schema and cannot insert a fabricated row into execution-binding.json.

<a id="des-f01-039"></a>
### 5.13 DES-F01-039 Single exact epoch authority

Parse one exact authorization marker only after verifying the current approved ADC pointer and bytes. The marker pins repository/owner/Issue identity, body digest, predecessor ADC and Phase Applied, retired Intent digest, base, branch, reason, direction and one-use limit. All comparisons happen before any migration write.

<a id="des-f01-040"></a>
### 5.14 DES-F01-040 Separate append-only journal

Store migration lineage in distinct V2 Intent and Applied Issue comments. The local epoch record and attachment reference that complete pair and do not replace it. The journal binds stable IDs, actor, ADC and marker, predecessor generation, retired V1 history, UNVERIFIED provenance, exact branch/base, label snapshots, unique epoch ID and exact body hashes.

<a id="des-f01-041"></a>
### 5.15 DES-F01-041 One-shot migration state machine

The migration advances through preflight, Intent, one complete-label replacement, Applied, and local attachment. Each boundary has an exact readback. Only a fully paired journal can become ACTIVE; inspection never repairs a GitHub partial state.

<a id="des-f01-042"></a>
### 5.16 DES-F01-042 Current evidence selection

After the approved epoch-3 rebaseline, the Issue #71 active selector verifies the complete `PASES_ISSUE_EXECUTION_EPOCH_V3` journal, current approved ADC, immutable attachment, Issue body/labels, branch and remote HEAD. The epoch-2 V2 journal remains immutable predecessor history and cannot satisfy the current selector. Phase evidence uses the active epoch-3 Applied ID/body digest as the Phase generation. PRBinding V4 and WorkCheckpoint V3 carry only the active `execution_epoch_sha256`; readiness verifies that bridge against the current epoch. Current-epoch PR ensure validates the exact standalone association mode declared by the requested body against the live PR and leaves PR metadata unchanged; Issue #71 retains its deferred-close `Refs #71` association. Generic Issues still use ExecutionBinding and generic Phase restart; Issue 63 retains its adopted-epoch selector. No selector falls back from an invalid Issue 71 epoch to V1 or epoch-2 history.

<a id="des-f01-043"></a>
### 5.17 DES-F01-043 Shared local eligibility guard

One capability check guards every live Activation and administrative CLI and direct-runtime entrypoint. It checks known Cloud/hosted/CI/SSH/remote markers, requires interactive stdin and visible output, and asks the operator to confirm control of the local host. Authenticated owner identity and complete current Admin policy readback are checked through the isolated device client before a plan or apply. Local Codex, local Claude Code and owner-controlled VMs receive the same treatment; no agent name or missing marker proves locality. Cloud, hosted, CI, remote, noninteractive and unconfirmed contexts fail before writes. The operator statement remains an operational trust assumption, not machine attestation.

<a id="des-f01-044"></a>
### 5.18 DES-F01-044 Scoped device-auth Admin client

The existing isolated-gh-device route creates a fresh private mode-0700 GH_CONFIG_DIR and strips all four ambient GitHub token variables from Admin children. The browser challenge uses the owner-controlled local interactive terminal; the saved normal gh login is never used as a fallback. Admin reads and writes use gh api through the existing GitHub boundary. There is no PAT, App, network-secret, ordinary credential, SDK, direct REST, or alternate writer fallback. Incomplete or denied reads stay unavailable.

<a id="des-f01-045"></a>
### 5.19 DES-F01-045 Separated policy and merge authority

Keep ruleset_management.py::apply_ruleset_plan as the only Ruleset writer. A newly computed exact plan and separate RULESET_PLAN_APPLY decision are required before it runs; a separate exact-HEAD PR_MERGE decision is required before Setup PR merge. Neither ADC, migration, authentication, CI, nor review substitutes for these authorities. Missing chat provenance produces no approval-dependent write.

<a id="des-f01-046"></a>
### 5.20 DES-F01-046 Compatibility boundary

The epoch path is isolated by exact repository and Issue number. It does not rewrite Issue 57 V1, Issue 63/PR 64, predecessor ADC/Binding/Phase history, or Issue 72/PR 73. Existing generic V1 binding and Issue 63 adoption tests remain regression gates.

<a id="des-f01-047"></a>
### 5.21 DES-F01-047 Retired first V1 migration

Treat the first approved successor ADC and its incomplete V1 Intent as immutable retired history. The reader confirms their exact IDs and body digests but never completes, attaches, retries, deletes or selects them. The old branch is also preserved.

<a id="des-f01-048"></a>
### 5.22 DES-F01-048 Exact V2 marker contents

The successor marker has an exact canonical field set and fixed subject values. Its digest is stored in the V2 journal and local epoch identity. A new ADC SHA or changed branch/base is not substituted during migration.

<a id="des-f01-049"></a>
### 5.23 DES-F01-049 V2 journal payload

Intent and Applied are separately named schemas with canonical JSON. Applied names the exact Intent comment and body hash; all common subject fields are equal. Comment order, author, issue/repository URLs, list membership, timestamps, labels and exact body bytes are read back before activation.

<a id="des-f01-050"></a>
### 5.24 DES-F01-050 Partial-state recovery

A partial journal or ambiguous label outcome is an absorbing blocked state for this authorization. The tool reports the exact observed stage and performs only reads. Recovery requires a separately approved successor contract; the caller cannot retry or force labels.

<a id="des-f01-051"></a>
### 5.25 DES-F01-051 Phase re-entry before product work

After activation, issue fresh current-epoch requirements, specification, design and ready decisions in order while retaining the pinned Issue body. Only after Ready passes may product implementation begin. Old READY receipts have no current generation key and therefore cannot satisfy this sequence.

<a id="des-f01-052"></a>
### 5.26 DES-F01-052 Reuse existing Activation V2 machinery

Issue 71 changes only the entry guard, authentication/readback semantics and current-epoch plumbing required by the approved contract. Continue through the existing Activation V2, Ruleset plan and setup PR components; do not fork their writer or weaken operation-specific approvals.

<a id="des-f01-053"></a>
### 5.27 DES-F01-053 Canonical artifact generation

Specifications, design, Oracles, traceability, Skills, adapters and status are hand-authored in their owning trees. The three host packages remain independent projections, regenerated only with the repository distribution builder.

<a id="des-f01-054"></a>
### 5.28 DES-F01-054 Failure-oriented verification

Test authorization parsing, journal integrity and each write boundary with injected failures and complete write-count assertions. Test both accepted local agents and VM execution plus hosted, remote and unknown denials through CLI and direct-runtime routes. Admin auth and permission failures must be tested with no Ruleset, PR or Activation write.

<a id="des-wf-003"></a>
<a id="des-wf-003-workspace-execution-flow"></a>
<a id="5-des-wf-003-workspace-execution-flow"></a>
<a id="des-f01-067"></a>
<a id="des-f01-067-issue-71-epoch-3-phase-generation"></a>
### 5.29 DES-F01-067 Issue #71 epoch-3 Phase generation

A repository- and Issue-scoped bootstrap validates the typed authorization against the current ADC and immutable predecessor evidence, then uses one forward-only state machine: direct/list/direct preflight; one Intent; a second complete preflight; at most one complete-label replacement; label readback; one matching Applied record; and a canonical local epoch identity plus workspace attachment. Durable Issue comments remain the source of journal truth, while the local files attach that verified identity to this exact branch/worktree.

The epoch-3 reader is the only active-generation selector for Issue #71. It checks the current approved ADC, exact repository/Issue identity and body, the Issue kind `single`, the unique phase label, branch/base ancestry, canonical local files and attachment paths, and the immutable Intent/Applied chain. Phase receipt generation and restart lookup use the Applied comment ID and exact body digest. Legacy V1 Binding, epoch-2 records, and old READY receipts remain readable history but cannot satisfy the new generation. Ordinary Issues and Issue #63 continue through their existing independent readers.

<a id="des-f01-090"></a>
### 5.30 DES-F01-090 Successor ADC bootstrap and active Phase bridge

**Historical design record (superseded):** DES-F01-090 through DES-F01-096 document the original Issue #71-specific V2 recovery and approved-ADC predecessor-chain implementation. Those runtime paths, including `phase_epoch_rebaseline.py` and `phase_rework.py`, and the historical chain test suite `tests/test_phase_rework.py` have been retired. Their statements below describe historical journal provenance, **not active verification requirements or available runtime APIs**. Immutable GitHub journals are preserved. For current operation, DES-F01-098, DES-F01-101, DES-F01-102, and DES-F01-105–108 are authoritative: the current approved ADC, direct active-epoch/Phase journal, generic rework lifecycle, and current PR/HEAD are checked without replaying an approved ADC history chain.

`phase_epoch_rebaseline.py` reads the immutable epoch-3 files against origin ADC #6881591677, then verifies the full approved ADC successor chain before returning an active view. `Issue71ActiveExecutionEpoch` keeps the origin epoch digest and attachment unchanged while exposing the latest approved ADC pointer and active Phase Applied identity to existing work, PR, evidence, and readiness readers. `phase_rework.py` validates the exact V2 marker and bootstrap ancestry/path allowlist. Before writing the one-shot Intent attempt marker, the original V2 path recomputes exact-subject Readiness, rereads the complete Issue/ADC/owner/branch/remote/PR #75 identity, compares it with the payload, and confirms no User Review session exists. After Intent, it reuses the PASS Readiness already bound by that Intent and rereads the complete live identity; normal Readiness recomputation is blocked while the Intent is incomplete. The Recovery ADC path additionally checks the exact original Intent, its local attempt marker, the original Readiness bytes and subject, the full three-generation ADC chain, and one allowlisted descendant commit. Before code gates, `issue phase-rework` with no gate inputs performs only a local-only, create-once PRBinding V4 and WorkCheckpoint V3 append for the current Recovery ADC and exact HEAD. It verifies the existing open PR #75 identity, title/body digest, frozen base, remote refs, epoch digest, complete prior PRBinding chain, and checkpoint predecessor; ordinary `pr ensure` remains blocked while Intent is incomplete. A later recovery invocation requires the current binding before a label update or Applied write. Rebinding does not change PR metadata or Issue data. The Recovery path permits the label PUT only when labels remain at the exact before-state and the label-attempt marker is absent. The marker precedes the PUT; after-state reconciliation requires that exact marker and never sends a second PUT. One matching Applied record completes the generation. An incomplete Intent blocks ordinary Phase operations; a completed Applied remains active on valid descendant commits of the exact branch. Existing Issues and epoch-3 bytes retain their current reader paths.

<a id="des-f01-091"></a>
### 5.31 DES-F01-091 Pending phase-rework continuation

The current Recovery ADC is parsed as a separate exact-byte authorization and chained to its exact predecessor, while the original V2 authorization is recovered from the approved history and remains the authority recorded in Intent #6888474848. The Recovery marker pins the one existing Intent ID/body digest, original Readiness and subject digests, local Intent-attempt digest, pre-recovery HEAD, branch, PR/base, owner/repository/Issue, epoch/Phase generation, full before/after labels, and exact recovery path allowlist. The live reader verifies exactly one descendant commit after the pinned pre-recovery HEAD plus the total bootstrap chain and its combined path policy.

Recovery first validates the stored Intent against its original ADC authorization, validates the canonical original PASS Readiness file at its subject-addressed path, and compares the local Intent-attempt marker byte-for-byte with the pinned payload digest. The no-gate command route verifies the same live subject and appends one current-ADC V4 PRBinding and V3 checkpoint as local immutable records; retries reuse only byte-identical records. The gated continuation refuses to write labels or Applied until those records bind the exact current HEAD. With exact before-labels and no label-attempt marker, it writes the label marker, performs one full-label PUT, reads back the Issue, and appends the matching Applied record. If labels already equal the after-state, Recovery accepts only a matching existing label marker and completes Applied without a PUT. If labels remain before after a marker exists, or after-labels have no marker, it blocks. A lost/ambiguous response therefore permits only read-only reconciliation. No new Intent or post-Intent Readiness is produced.

<a id="des-f01-092"></a>
### 5.32 DES-F01-092 Applied timestamp reconciliation and Phase resumption

The exact approved timestamp-recovery ADC #6890080277 follows Recovery ADC #6888665795 and adds one immutable authorization marker. The reader verifies the full four-generation approved chain, exact marker bytes, predecessor identity, pinned Issue #71 state, epoch, branch, PR #75, HEAD, labels, and local attempt records. The original rework Intent remains bound to ADC #6886911700; its existing Applied record remains unchanged.

For this exact Applied record only, `applied_at` is the local event time and GitHub `created_at` is publication time. Both must be canonical UTC timestamps. The reader accepts `0 <= created_at - applied_at <= 300` seconds and rejects negative or larger differences. It additionally pins the exact Intent ID/body digest, Applied ID/body digest, both timestamps, and observed delta from the successor marker. Other records and Issues retain exact timestamp equality.

The original bootstrap prefix through `4185a510054a2a8781659191c1a48178336f8571` is validated separately with the original ADC's bounded bootstrap allowlist. The Recovery commit remains one descendant of that boundary. The timestamp correction permits exactly one additional commit parented by `574d7970323840933c34c37e874ad1616d577a8a`; its paths must be in the exact successor allowlist. The complete branch therefore has exactly two descendants of the original Recovery base, with each segment checked against its own marker. Generated host mirrors come only from `python tools/build_dist.py`.

With Applied already present, reconciliation verifies its exact bytes, the original Intent and Readiness, local label and Applied attempt markers, current labels, and PR subject. A no-gate invocation may append only a current-ADC PRBinding V4 and WorkCheckpoint V3 locally; it performs no GitHub writes. A second invocation with the current binding returns a read-only NOOP and does not recompute Readiness or write Issue labels/comments. It never repeats the transition.

After reconciliation and exact-HEAD gates, fresh requirements, specification, design, and READY receipts bind the corrected HEAD and current active Phase generation. The ordinary Phase path then advances to execution before the inherited `solo_owner` User Review identity correction continues. PR merge, Admin policy, Ruleset, Activation, Issue #63, release, tag, and Issue-close operations remain separately gated.

<a id="des-f01-093"></a>
### 5.33 DES-F01-093 Exact continuation ADC reader and lineage

`phase_rework.py` accepts the execution-receipt reader continuation only after the ADC reader verifies the complete nine-generation approved chain from #6886911700 through #6894441752. It separately validates the immutable traceability-only predecessor #6893385802, reader-continuation predecessor #6893557456, and exact current continuation marker, including canonical JSON, pinned marker bytes/digest, exact predecessor, Artifact impact paths, Issue/repository/owner, existing Intent/Applied, epoch, phase, labels, branch, frozen base, PR, starting HEAD, and allowlist. Earlier ADC generations remain independently pinned, and the generic Artifact impact path parser is unchanged.

Lineage validation composes five independent one-commit segments after the pinned pre-recovery boundary: the existing Recovery commit, timestamp reconciliation commit, first reader-continuation commit, reader/traceability correction commit, and execution-receipt reader continuation. Each segment requires one direct parent, one exact endpoint, and only its own allowlisted paths. The original bootstrap prefix is still checked with the original bootstrap policy. A missing or duplicate marker, reordered/unapproved generation, changed Intent/Applied binding, invalid live identity, merge, extra descendant, wrong parent, or changed path blocks.

The continuation preserves the original Intent and Applied journal. Its read-only reconciliation validates the existing pair and local attempt records; PRBinding/checkpoint rebinding remains local-only and create-once. REQ-F01-124 historically used `tests/test_phase_rework.py`, now retired. Current operation is covered by generic current-epoch and phase-rework lifecycle tests; the old ADC-chain assertions are not an active acceptance gate. Once the current binding and all exact-HEAD gates pass, publish/read back the fresh `design → ready` receipt and advance to READY. The normal execution advance then rebuilds the current READY proof before writing `phase:execution`; its successful result and complete Issue-state readback form the execution transition record. No separate execution Phase Decision comment is created. Stop at execution. No Admin, Activation, User Review identity implementation, PR merge, release, tag, Issue #63, or Issue-close operation is part of this continuation.

<a id="des-f01-094"></a>
### 5.34 DES-F01-094 Execution transition readback record

`PASES_PHASE_DECISION_V1` is supported for specification, design, and ready. Execution has a different record: the normal `issue advance 71 execution` command revalidates the current READY proof immediately before the label write, returns `ADVANCED` after the write, and reads back the full Issue label state. Keep that command result with its READY proof reference and direct before/after Issue snapshots, timestamps, and digests. This is the verifiable `ready → execution` transition record; do not try to publish an execution-target Phase Decision comment.

<a id="des-f01-095"></a>
### 5.35 DES-F01-095 Exact Markdown predecessor parsing and successor chain

The #6894441752 ADC predecessor header wraps the SHA-256 in one Markdown inline-code pair. The reader accepts exactly either 64 lowercase hex characters or one matched pair around those characters, while still comparing the exact predecessor comment ID and digest. It rejects unmatched or repeated delimiters, extra whitespace, punctuation, or altered identities. The current successor reader pins the ten-generation ADC chain and validates the new direct-child segment from `93477af0aefc22f5723c3de1e5fc7b8dade7ec21` independently after all earlier one-commit segments. Its marker binds the exact Issue, epoch, PR, journal, branch, base, start HEAD, and 15-path allowlist. Only after exact-head gates and zero-write Applied reconciliation pass does the existing design→ready→execution route continue.

<a id="des-f01-096"></a>
### 5.36 DES-F01-096 Generic approved history reader and successor segment

D68: Parse the current approved authorization marker strictly. Treat every earlier ADC body as immutable provenance and validate it through the complete ordered pointer chain, exact comment ID, body digest and byte length, approved state, full body readback, and direct predecessor link. Do not interpret historical marker syntax.

D69: The current marker carries the six still-effective authorization tuple digests. Compare them with the pinned implementation constants; historical markers cannot add, remove, or change authority.

D70: Apply one history-validation rule to every earlier generation. The incomplete duplicate opener in ADC #6896448736 remains ordinary immutable body content and receives no suffix, comment-ID, or generation-specific parser exception.

D71: Keep the complete commit lineage segmented. Validate every earlier segment independently, then require exactly one direct child of `d1704c125d4de49e84ffffceb14756c9cc555962` on the exact 15-path allowlist. All exact-head gates and read-only zero-write Applied reconciliation remain prerequisites for `design → ready → execution`.

## 6 DES-WF-003 Workspace execution flow

```text
approved Contract
 -> context show (read-only)
 -> existing valid binding?
      yes -> reuse frozen execution identity
      no  -> work base -> exact base_ref/base_sha
             -> work branch / bind
             -> existing continuation with Binding file? work recover after exact readback
 -> implementation
 -> canonical remote branch / PR
 -> evidence gates / independent review
```

Issue and PR remain the user-facing identities. One implementation writer owns an execution; corrections reuse the same host workspace and binding, including its frozen base ref/SHA. On a new execution, native isolation is eligible only when the host can start the workspace at the exact selected base SHA; `auto` otherwise falls back to the current checkout and `required` blocks before edits. The host owns worktree creation, resume, access control, and cleanup. For Independent Review, the host must spawn and join a dedicated native subagent and obtain its actual result. In `PASES_INDEPENDENT_REVIEW_CONTEXT_V2`, the child records `context_id`, every exact current requirement/checklist ID in `review_units`, evidence references for each unit, and typed C-finding blocking decisions. Its `provenance` string may contain compact canonical JSON for host `spawn_session_id`, `reviewer_id`, and `implementation_binding_id`. The parent checks every available identifier against host metadata and the current binding before passing the untouched artifact to `audit independent`; the CLI checks exact unit coverage and persists `PASES_INDEPENDENT_REVIEW_V3`, preserving the raw artifact digest and deriving implementation context from the binding. All available matching identifiers yield `HIGH` provenance confidence; any unavailable identifier yields `LIMITED`. Missing identifiers alone do not block a completed valid child review. The child authors its raw result; the parent does not edit findings, review units, verdict, context ID, or provenance. The runtime never shells out to another coding-agent binary, exposes a spawn API, creates raw automatic sibling worktrees, copies secrets, or routes work globally. A distinct context ID alone is not host provenance.

Verification and Acceptance bind the current open, non-draft, same-repository PR and its exact HEAD for every Issue. Their common PR readback accepts the sole standalone `Closes #N` or `Refs #N` association without Issue-number-specific PR/branch exceptions; frozen branch/base constraints are checked by the active execution identity, PRBinding, and operation-specific gates, not a hardcoded Verification table. Acceptance derives upstream dependency blockers only from the current ADC `Dependencies` section, never from an Issue-number fallback. Absent declarations do not silently inject legacy dependency edges. Tests in `tests/test_verification_cli.py` cover arbitrary Issue/PR subjects, both association modes, invalid PR identity, and declared dependencies. Verification/Acceptance immutable result publication uses `cli._matching_immutable_evidence_comments`: stream the complete Issue comment range newest-first without materializing unrelated bodies, detect duplicate identical evidence bodies across pages, and verify the Issue comment count before reuse or POST. After a no-match, another count read immediately before POST rejects intervening comments; an ambiguous POST outcome triggers a fresh unique-body readback, never a blind retry. Without a durable evidence comment ID, no earlier Issue/ADC cutoff is assumed. `tests/test_immutable_evidence_comment_scan.py` covers multi-page scans, duplicate detection, empty histories, ambiguous POST and count drift.

The host Skills and adapters own the single orchestration sequence; there is no persistent parallel phase state machine. `delivery run` performs the mechanical part of this sequence from the Plan to Readiness and keeps no state. After ADC approval/rebaseline and exact Binding, the host establishes the specification/design/Oracle artifacts and receipts, enters `ready` and `execution`, and implements at the exact current HEAD. While still in `execution`, it completes current Verification, Acceptance, Self-Audit, and a current Independent Review. Every finding that the work can fix is fixed before phase advancement, also a nonblocking C or a D, and requires a new HEAD that the same child reviews. Missing host identifiers lower provenance confidence but do not block an otherwise valid review. Only after every prerequisite passes does the host run `issue advance ... verification`, then `delivery readiness`, then `user-review start`. The runtime independently prevents ordinary single/child readiness PASS outside `verification`, except identical-session recomputation in `user-review`; it checks Issue phase before User Review creates local session or feedback evidence. User Review CLI kind is derived from the Issue's native relations when `--kind` is omitted; an explicit value must match, and contradicting or duplicate kind labels block before writes. A matching session written before an interrupted Phase update is resumed by `sync` without changing `started_at`, followed by the ordinary Phase update/readback. `PENDING` with verified session, feedback snapshot, and `phase:user-review` is normal waiting, not failure or approval. Once `verification` is reached, the phase graph has no backward edge to `execution`; required code rework blocks for a separate decision.

The host Skills and adapters own the single orchestration sequence; there is no persistent parallel phase state machine. `delivery run` performs the mechanical part of this sequence from the Plan to Readiness and keeps no state. After ADC approval/rebaseline and exact Binding, the host establishes the specification/design/Oracle artifacts and receipts, enters `ready` and `execution`, and implements at the exact current HEAD. While still in `execution`, it completes current Verification, Acceptance, Self-Audit, and a current Independent Review. Every finding that the work can fix is fixed before phase advancement, also a nonblocking C or a D, and requires a new HEAD that the same child reviews. Missing host identifiers lower provenance confidence but do not block an otherwise valid review. Only after every prerequisite passes does the host run `issue advance ... verification`, then `delivery readiness`, then `user-review start`. The runtime independently prevents ordinary single/child readiness PASS outside `verification`, except identical-session recomputation in `user-review`; it checks Issue phase before User Review creates local session or feedback evidence. User Review CLI kind is derived from the Issue's native relations when `--kind` is omitted; an explicit value must match, and contradicting or duplicate kind labels block before writes. A matching session written before an interrupted Phase update is resumed by `sync` without changing `started_at`, followed by the ordinary Phase update/readback. `PENDING` with verified session, feedback snapshot, and `phase:user-review` is normal waiting, not failure or approval. Once `verification` is reached, the ordinary `advance` graph still has no backward edge. The separate `runtime/p_ases/verification_rework.py::verification_rework` command verifies an exact-HEAD unresolved A finding or failing Verification result, current ADC/Binding/PR and committed Phase generation, and the absence of an existing User Review session. It appends one immutable Intent, applies at most one complete-label `verification → execution` update, and appends one Applied record. Journal history is direct/list/direct verified and chained by predecessor digest; errors and ambiguous PUTs do not blindly retry. Three successful corrections per ADC generation are allowed; a subsequent `execution → verification` requires a new descendant HEAD (`require_rework_progress`). Old evidence remains historical only, and each new HEAD needs new QA and CI, and the same child reviews it. C/D findings alone do not authorize this transition, so they are fixed while the Issue is still in `execution`, as [REQ-GRD-007](../specs/runtime-spec.md#req-grd-007) requires.

**Generic Owner authorization and completion contract (current):** Ruleset plans retain their own repository, repository-ID, owner-ID, Activation Issue, Required Checks and plan digest. The operator supplies the exact approval comment ID; the reader identifies the decision's carrier Issue from the direct GitHub comment's repository-scoped `issue_url`, then verifies the *entire* typed Owner decision against that Issue, owner and plan digest. Missing or mismatched approval cannot authorize an Admin write. The ordinary Authorization Plan for `RULESET_PLAN_APPLY` binds its decision Issue and target to the plan's configured Activation Issue; historical V2 plans with an owner decision on #63 remain readable only through their exact existing comment IDs, with no fallback search. Admin writes still require isolated local device credentials and repeated Ruleset/policy readback. The first-party Owner authorization repository/owner identity remains pinned in `owner_authorization.py`; changing repository-level ownership is not part of this migration.

For ordinary `PR_MERGE` on a deferred-close `Refs #N` Issue, `owner_authorization.deferred_merge_details` binds the requested Issue/PR/HEAD and rejects competing close references in PR body, title, commits, GitHub closing-Issue metadata and Issue-side cross references. The exact plan contains its safe merge title/message and a one-shot merge attempt record. `delivery finalize` derives the Issue and PR from the command's exact subject, the Activation locator from the validated project profile, and only closes after a fresh ACTIVE V2 policy proof effective *after* PR merge. A durable Issue-close intent is created exclusively before the single PATCH; ambiguous closure is recovered only through direct/list/direct state readback and never retried. An unrelated Issue, altered plan or missing isolated Admin policy proof must not be treated as approved. The historical Issue #63/PR #64 deferred-merge helper remains a read-compatible adapter that preserves previously approved bytes, not a new authorization shortcut.

For newly authorized execution-origin recovery, the generic `epoch_lifecycle.reset_execution_epoch` and `phase_rework_lifecycle.apply_phase_rework` consume current typed ADC authorization for any valid Issue; their post/label one-shot boundaries remain authoritative. The historical `execution_adoption.py` V1 plan and its exact Issue #63/PR #64/ADC hashes are sealed compatibility records, **not** a template for creating new V1 adoption records under arbitrary Issues. Generic Verification and work-status adopted-state checks use the persisted repository/Issue identity and exact ADC/PRBinding, never Issue-number-only shortcuts. This rejects the alternative of editing or reinterpreting V1 adoption histories to manufacture new owner approval or Binding provenance. A genuinely new adopted-epoch V2 schema, if required beyond typed generic epoch reset, needs separately reviewed requirements and an explicit owner-consent contract.

**Historical Issue #63 / PR #64 exception; completed and sealed.** The following adoption and continuation paragraphs describe the completed exception only. Issue #63 is closed under the development exception, not normal P-ASES Final Delivery; do not replay these Issue-specific operations. Its unfinished Ruleset/Activation V2 work belongs to Issue #71.

The one-time Issue #63 / PR #64 adoption is a separate prospective origin, not a repair of missing history. Bootstrap implementation is permitted before adoption; after the final bootstrap HEAD is pushed and exact-HEAD Required Checks pass, the host emits the full deterministic plan, obtains one V3 `EXECUTION_ADOPTION` Owner decision for that exact plan and PR HEAD, and calls the explicit apply/readback route. It records `historical_binding_provenance=UNVERIFIED`, preserves the selected base SHA separately from the observed PR start HEAD, and creates only an adopted epoch plus a physical workspace attachment and first PRBinding. The journal payload's canonical UTC `created_at` is captured before POST; GitHub's immutable carrier `created_at` and `updated_at` are separate persistence timestamps and need not be equal to the payload timestamp. An absent or invalid original tuple never becomes an ordinary `ExecutionBinding`. Before adoption, no ordinary Phase receipts, Verification, Acceptance, Self-Audit, Independent Review, Readiness, or User Review PASS may be produced. After adoption, the host resumes the usual requirements→specification→design→ready→execution lifecycle and all ordinary QA/Review/User Review gates. The exact adoption approval does not authorize User Review, Ruleset writes, Activation, or merge.

The adopted epoch is the immutable execution origin, while the latest PRBinding is the generation-specific authority. For the single adopted #63/#64 execution, a new approved ADC must first form a complete forward chain from the epoch ADC and have its own completed V2 Phase pair. A dedicated `work adoption-refresh 63` then appends one PRBinding V3 preserving adoption ID, Issue, PR, frozen base and branch while binding the current ADC and exact current PR HEAD; its V2 checkpoint retains the original epoch SHA. Before that append, normal verification blocks as `ADC_REFRESH_REQUIRED`; before the current generation's Applied receipt it blocks as `ADC_REFRESH_PENDING_PHASE_REBASELINE`. The operation revalidates the immutable remote adoption history and all local/remote ancestry immediately before its create-only append. If only the checkpoint is absent on retry, it appends that one artifact; if both records exist, it is a zero-write NOOP. `work recover` never refreshes, and `pr ensure` can only append a same-current-generation HEAD row. No generic adoption journal or V1 Binding migration is introduced.

Git cleanliness sees untracked content in the main checkout. Claude Code’s default `.claude/worktrees/` location is nested under that checkout, but host settings or `WorktreeCreate` hooks can place worktrees elsewhere. Project-owned ignore rules are therefore guidance and configuration, not runtime host-path inference or a universal preflight. This does not change host-owned worktree lifecycle or PR gates. If a local original binding is lost, an exact PR continuation by itself is not evidence for that original base, worktree, or initial HEAD. The current runtime blocks `work recover` without an authenticated binding. The distinct one-time Issue #63 / PR #64 adoption route above is historical and sealed; no new execution may invoke it. Durable remote anchors and workspace reattachment for ordinary new work remain a separate follow-up.

<a id="des-f01-097"></a>
<a id="537-des-f01-097-combined-phase-continuation-and-issue-71-user-review"></a>
### 6.1 5.37 DES-F01-097 Combined Phase continuation and Issue #71 User Review

The current ADC reader discovers the newest approved pointer, verifies its directly addressed ADC body and exact subject, and parses the typed current authorization marker. It does **not** traverse or validate the ordered historical ADC predecessor chain. Current PR/HEAD and any marker-derived commit boundaries are checked independently. Historical ADC bodies stay opaque and do not authorize current operations.

The ADC declares structured Specification, Design, and Testing paths in the Artifact impact section. The strict generic phase-evidence reader parses those roles and paths; the combined ADC reader verifies the same exact section against the approved current contract. A prose-only or mismatched declaration fails before any receipt write.

Historical Phase receipts are checked against their immutable ADC, Phase generation, source commit, authors, and document blobs. Replacement receipts separately bind the exact current Specification/Design bytes authorized by the current-document snapshot. The two snapshots may differ across generations; each must match its own exact subject.

The generic solo_owner identity reader uses a dedicated GET-only client and the current approved ADC, without approved-history chain verification or Issue-number-specific routing. User Review and V3 authorization retain repository, Issue, PR, profile, verifier, HEAD, session, Readiness, feedback, actor, carrier, and direct-chat checks. The profile SHA is computed from UTF-8 bytes after normalizing CRLF pairs to LF, rejects bare CR, and never parses or reserializes JSON.

<a id="des-f01-099"></a>
<a id="63-539-des-f01-099-approved-historical-commit-segment-map"></a>
### 6.2 6.3 5.39 DES-F01-099 Approved historical commit segment map

The current approved ADC or operation marker supplies the start HEAD, exact parent rule, commit-count bound and changed-path allowlist. Validate only this current Git boundary and the live remote PR HEAD; do not replay approved-history commit segments or use historical ADC pointers as authorization. Subsequent Phase receipts, Independent Review and User Review remain separate current-subject gates. A complete Applied record returns read-only NOOP.

<a id="des-f01-100"></a>
<a id="64-540-des-f01-100-verification-phase-post-rework-label-validation"></a>
### 6.3 6.4 5.40 DES-F01-100 Verification-phase post-rework label validation

The active phase-rework reader uses the same recognized phase vocabulary as the ordinary single/child lifecycle, including `verification`. It requires one known `phase:*` label, the exact Issue kind, and the required enhancement label. The reader validates state only; it never changes Issue labels or creates a backward transition. Unknown or duplicate phase labels fail closed.

<a id="des-f01-098"></a>
<a id="62-538-des-f01-098-generic-historical-adc-predecessor-validation"></a>
<a id="63-62-538-des-f01-098-generic-historical-adc-predecessor-validation"></a>
### 6.4 6.3 6.2 5.38 DES-F01-098 Current ADC pointer and direct predecessor declaration

`adc.verify_adc` resolves the newest current approved pointer using `GitHub.issue_comment_pages_newest` and reads its directly addressed ADC content. It validates exact Issue/repository identity, pointer state, SHA and UTF-8 byte length, with competing newest-pointer detection. Older pointer histories are retained but not scanned in normal current readers. At new ADC publication, an optional predecessor suffix is limited to canonical `(N bytes)` and must equal the directly observed current pointer byte length; no prior body is opened. The active lifecycle resolves typed authorization by marker/schema and observed Issue/PR/epoch fields, not by fixed Issue numbers.

<a id="des-f01-101"></a>
### 6.5 DES-F01-101 Batch the selected ADC journal range

The current-only reader performs bounded newest-pointer discovery and direct retrieval of exactly the named current ADC comment. The old two-full-snapshot, per-historical-body batch validator is not called by active lifecycle routes. Mutable subjects are re-read before and after writes; stale or competing current pointers, malformed bodies, draft state and changed direct evidence fail closed. Intent/Applied journal duplication checks are independent of ADC history. A first epoch-reset write has no immutable origin comment that could bound prior attempts: `epoch_lifecycle._no_remote_epoch_journal` therefore streams all Issue comment pages newest-first, checking only the epoch-reset Intent/Applied schemas and retaining at most one page in memory; it stops immediately on a matching record. A changed Issue comment count before the Intent POST blocks. Do not replace this complete absence proof with a fixed recent-page limit or an unverified historical ADC cutoff.

<a id="des-f01-102"></a>
### 6.6 DES-F01-102 Append one V3 rework generation

`phase_rework_lifecycle.py` consumes typed `PASES_PHASE_REWORK_AUTH_V1` from the current approved ADC. It checks the active epoch through `current_epoch.py`, current Issue/PR/HEAD and fresh PASS Readiness, then writes Intent, one-shot local attempt, at most one Phase label PUT, Applied and direct readback. Ambiguity prevents replay. A complete exact V3 pair is zero-write NOOP. Before any new V3 Intent, the remote anti-replay check scans newest-first Issue comment pages only down to the immutable epoch origin Applied comment. Any post-origin V3 Intent or Applied blocks, including an incomplete attempt; a missing origin, malformed page/comment or changed Issue comment count fails closed before POST. The second live Issue readback must retain the initial comment count. Pre-origin Issue comments and historical ADC chains are not traversed for this check. Old V2/V3 bodies remain immutable but are not searched as ADC authority. Any blocked attention, duplicate kind or stale subject blocks.

<a id="des-f01-103"></a>
### 6.7 DES-F01-103 Resolve continuation labels from the current Phase graph

The ordinary Phase vocabulary and exact typed current ADC authorization determine valid Phase transitions for all Issues. Exactly one recognized kind and one Phase label are required, and any `attention:*` label blocks a new mutation. Historic continuation marker graphs and old ADC chains do not introduce additional allowed edges. PR/branch/HEAD and direct receipts are checked at every write boundary.

<a id="des-f01-104"></a>
### 6.8 DES-F01-104 Validate event and publication timestamps uniformly

The phase-rework timestamp policy maps V2 and V3 Intent to their embedded `created_at` event and Applied to `applied_at`, then compares each event with its GitHub comment's server `created_at`. V2 records are read only through exact ID/SHA references in the current ADC marker; V3 details are checked from that marker and the post-origin journal. Strict UTC parsing and the inclusive 0..300 second window are shared across all four schemas; older ADC generations are never traversed. Existing V2/V3 records remain immutable; complete records are reconciled as a read-only NOOP, with no second append or label write.

<a id="des-f01-105"></a>
### 6.9 DES-F01-105 Resolve the immutable V3 origin independently

The immutable epoch origin is canonical local execution-epoch and workspace-attachment data joined to a directly addressed origin Applied carrier, with its immutable Intent and active Phase Applied/Intent links. `current_epoch.read_current_epoch` checks exact schema, repository/Issue, hashes, frozen branch/base and live HEAD, then scans post-origin V3 Intent/Applied records through the origin. It returns a generation only for zero records or one complete, ordered, digest-matched pair. An unmatched Intent, duplicate, wrong epoch/owner/branch, order anomaly, missing origin or comment-count drift blocks Phase evidence, readiness and ordinary advance before writes. It does not enumerate an old approved ADC chain to find the origin. A complete current generation is read-only; partial or conflicted records never authorize blind retry.

<a id="des-f01-106"></a>
### 6.10 DES-F01-106 Bind one marker-derived continuation commit

The current marker pins its start HEAD, current PR subject, and sorted path allowlist. Its follow-up parent must equal that start. Git verifies no descendant before implementation, then exactly one direct child with the exact parent, the pushed remote HEAD, and changed paths contained by the allowlist. Continuation readers derive accepted labels from the verified current ADC's phase_edges. At the child HEAD, receipt reissue binds committed documents and preserves historical receipts; supported edges proceed through execution and verification. Verification, Acceptance, two-stage Self-Audit, Independent Review, and Readiness are exact-subject gates. User Review begins once after Readiness PASS and remains PENDING.

<a id="des-f01-107"></a>
### 6.11 DES-F01-107 Parse generic current continuation markers

A current typed marker is parsed by schema and verified against the latest approved ADC, current predecessor declaration, exact repository/Issue/epoch, start HEAD, sorted path list and any explicit checklist count. Historical marker versions remain unchanged but are not read to authorize a live operation. Unknown, stale, duplicate or non-canonical current markers and malformed path constraints block before mutation.

<a id="des-f01-108"></a>
### 6.12 DES-F01-108 Reuse command-local ADC history safely

The outer command may reuse its one exact verified current ADC for nested readers on the same client, repository and Issue. There is no command-local historical approved-range cache on the current path and no full-history fallback on cache misses. Mutable labels, Issue/PR, branch/HEAD, direct operation journals and feedback are read live at their required boundaries. A pointer change or mutation invalidates the current proof.

<a id="des-f01-109"></a>
### 6.13 DES-F01-109 Bound GitHub API child processes

`GitHub.request` supplies a finite timeout to every `gh api` subprocess. `subprocess.run` handles child termination and reaping on timeout; the adapter converts `TimeoutExpired` to a `GitHubError` containing only the HTTP method, validated endpoint, and configured timeout. It omits raw stderr, input payloads, and authentication environment data. The existing response parser and status handling run only after a completed child response.

<a id="des-wf-004"></a>
<a id="des-wf-004-failure-handling"></a>
<a id="6-des-wf-004-failure-handling"></a>
## 7 DES-WF-004 Failure handling

Malformed profiles and Document impact declarations fail closed before hooks or scoped validation. Unknown selected components and invalid doc selectors never broaden scope. Host or target requirement mismatches skip commands and remain unverified. Self-review contract `fail`/`untested`, checklist `fail`, Final Verification other than PASS, QA other than PASS/N/A, independent contract units not all PASS, independent checklist `fail`, and blocking A/B/C findings block handoff. Independent D findings and checklist `untested` remain non-blocking by themselves; unresolved D cannot carry `blocks_readiness=true`. Category A must identify a current approved-ADC violation and a reachable failure, B a material unresolved ambiguity, C a new requirement, and D optional work outside current obligations. No child result, unavailable child delegation, failed or unknown spawn/join, known implementation-context result, stale HEAD, malformed result, available mismatching binding, or same-HEAD no-progress retry blocks as `INDEPENDENT_SUBAGENT_UNAVAILABLE` or the exact stale/failure status; missing spawn/session, reviewer, or implementation-binding identifiers alone yield `LIMITED` confidence and do not block an otherwise valid child review. No second prompt to the implementation agent, human, or User Review fallback creates Independent Review PASS. The same child reviews a HEAD that a fix changed ([REQ-GRD-008](../specs/runtime-spec.md#req-grd-008)). After Independent Review PASS, any missing/stale Phase, Binding, Verification, Acceptance, Self-Audit, or Required CI evidence blocks automatic progression. Only a complete current PASS set permits `delivery readiness`; only its PASS automatically starts `user-review start`. Starting User Review never records user approval. Legacy schema-v1 self-reviews remain diagnostic-only. GitHub ambiguity fails closed. Atomic local replacements preserve the old verified bytes on failure. Build/check mismatches identify drift without silently accepting edited generated output.

**GitHub comment trust enforcement (REQ-WF-008).** Partition public Issue/PR comments at the shared GitHub read boundary before interpreting marker syntax or feeding User Review. Validate stable actor ID, login, type, and exact repository/Issue/comment origin against GitHub direct/list/direct reads. Resolve the repository Owner from trusted repository metadata; for other human accounts use the repository collaborator-permission endpoint and accept only current `write`, `maintain`, or `admin`. `author_association` alone is not sufficient. Bot/App control records need a separate explicit allowlist and verifiable App/installation identity plus effective repository permissions; no default Bot trust is granted. Reuse verified permission results within a single gate evaluation without extending trust across executions or after permission changes.

Apply the verified-role filter to the currently selected ADC pointer and its publication/ADC carriers, newly consumed typed workflow records, and feedback that can change or block User Review. A proven outsider's valid-looking or malformed sentinel/comment is skipped *before* parsing its control schema; the most recent eligible pointer remains authoritative. A malformed carrier from an eligible publisher, identity disagreement, revoked/unknown required permission, or unavailable authorization API is not silently downgraded to harmless discussion: a dependent gate fails closed with no mutation. Do not scan unrelated superseded ADC bodies merely to revalidate author roles; immutable historical records and existing generation/binding/epoch compatibility rules are not rewritten. Owner-only approval and exact chat provenance still use their dedicated stronger verifier.

A feedback snapshot may retain outsider discussion for display and audit but must label it non-authoritative and exclude it from P-ASES blocker, approval, and transition calculations. A verified external/nonparticipant's PR conversation or review thread cannot cause P-ASES `CHANGES_REQUESTED` or a mandatory P-ASES question blocker; native GitHub branch policy or review-thread merge restrictions remain a separate boundary, not something P-ASES bypasses.

<a id="des-wf-005"></a>
<a id="des-wf-005-authorization-boundary-and-pr-handoff"></a>
<a id="7-des-wf-005-authorization-boundary-and-pr-handoff"></a>
## 8 DES-WF-005 Authorization boundary and PR handoff

The approved Issue contract is the authority for routine work through a review-ready PR. The implementation Skill retains ownership after local verification and invokes the delivery Skill for PR establishment and gates. A separate decision is reserved for material scope/architecture changes, contract supersession, ambiguous ownership/base, destructive Git operations, merge/release, permission escalation, unrelated GitHub mutation, or an explicit request to stop. A missing PR is an implementation blocker, not a reason to return a “next step.” Pending CI leaves the PR in place and reports blocked delivery. For ordinary Issues other than #57/#63, `owner_authorization.py::ordinary_merge_details` binds the Issue-local PR_MERGE plan to one open non-draft same-repository PR, full HEAD, standalone `Closes #N` body, and body/title digests. The exact chat-confirmed owner decision is published and verified against that Issue's own append-only history, not against Issue #63. `cli._owner_merge_gate` re-evaluates the final delivery gates for the current target Issue/HEAD before one merge attempt. Owner approval of ADC or User Review cannot imply PR_MERGE; Ruleset/Admin operations remain distinct. Issue #57 Setup and #63 deferred-close retain their existing behavior.

<a id="alternatives-considered"></a>
<a id="8-alternatives-considered"></a>
## 9 Alternatives considered

- Copying the reference repository or its 105 KiB CLI would introduce template ownership and a monolith. The new runtime uses focused modules and only carries forward specified behavior.
- Hand-authored host-specific Skill trees would drift. Adapters contain only explicit host differences.
- A database, MCP server, daemon, or hosted API would add a second authority and is outside the product boundary.
- A shared OpenAI/Antigravity `plugin.json` would violate their different schemas. Packages are separate directories.

<a id="migration-gate-routing"></a>
<a id="9-migration-gate-routing"></a>
## 10 Migration gate routing

`runtime/p_ases/gate_policy.py` owns a versioned gate decision alongside, not inside, `delivery.evaluate_readiness`. Only Issues #26–#32 in `puchinya/ai-agent-workflow` select `bootstrap-legacy-v1`; repository identity comparisons are case-insensitive and all other repositories fail closed. A `PASES_GATE_SELECTION_V1` Issue comment pins the selection. Other Issues require a unique, exact-readback `PASES_ACTIVATION_V1` plus an explicit earlier `PASES_ACTIVATION_APPROVAL_V1`; without them routing is `UNDETERMINED` and stops.

`delivery bootstrap-check` reads the current approved ADC and PR, runs the bounded local verification commands, and reads current-head Check Runs and the Actions workflow run through `github.py`. Review comments, review citations, and independent-context artifacts are not inputs to this fixed-cohort technical decision. A new result records `review_mode=WAIVED_BOOTSTRAP`; technical success is `BOOTSTRAP_TECHNICAL_READY`, with reviewer/context IDs null, review evidence empty, the separate-context flag false, and final-user-review eligibility false. The checkout is rechecked after local tests, after GitHub evidence collection, and immediately before publishing. The full PR identity and body, ADC pointer, and immutable gate selection are re-read before and after publication. If any field changes after a result is published, a newer `BOOTSTRAP_BLOCKED` observation is appended and read back as latest. Failed or stale technical inputs return machine-readable `BOOTSTRAP_BLOCKED`; normal P-ASES readiness, phase advancement, and review requirements remain unchanged. This policy does not grant PR merge permission or close an Issue.

When the Bootstrap evaluator lives on a downstream stacked PR, run its CLI from that evaluator checkout and pass `--root` pointing to a separate clean checkout of the earlier target PR's exact current HEAD. The evaluator fingerprint comes from the evaluator checkout while local checks and cleanliness checks run against the target checkout; do not copy evaluator code into the target branch. For legacy Issue-body ADC pointers, retain the original `## Agent Development Contract` block as the first journal record's predecessor anchor (or record `none` when absent); do not edit or delete the old anchor during migration.

`gate_policy.py` treats the V1 integration comment only as an envelope that names the typed Verification and Acceptance V2 comments. It verifies their complete direct/list/direct comment identities, reconstructs both referenced Actions runs through `parent_gate.py` on the Activation commit SHA and approved parent ADC, checks App ID 15368 and the fixed job/step/check sets, and verifies all six actual child merge SHAs are in that commit. Activation approval, Activation record, and evidence comments must be unique and unedited (`created_at == updated_at`), attached to Issue #26, and authored by the repository owner's stable GitHub User identity. Identity equality includes ID, case-normalized login, type, body, timestamps, and canonical URLs while ignoring avatar/profile presentation fields. Every API error, deletion, duplicate, identity mismatch, or direct/list/direct change blocks. At issuance the activation SHA must be on main; later main advances preserve the record while that SHA remains an ancestor. Existing activation history is read-only. No activation record is issued during child implementation.

<a id="des-wf-006"></a>
<a id="10-des-wf-006-human-review-and-final-delivery"></a>
<a id="des-wf-006-human-review-and-final-delivery"></a>
## 11 DES-WF-006 Human review and final delivery

For ordinary single/child Issues, new Readiness PASS is limited to `phase:verification`. Recalculation in `phase:user-review` is accepted only for a result whose exact subject and Readiness SHA match the immutable existing session. Before Readiness PASS or the first User Review session/snapshot/result write, the runtime validates the Issue kind, one `phase:*`, and no `attention:*`; malformed, unknown, or multiple attention labels fail closed. Attention observed at a gate blocks Readiness PASS and subsequent User Review evidence writes without clearing the label. If attention appears after session creation, retain the session and stop before snapshot/result or Phase writes. User Review also validates the allowed Phase transition before creating local state: verification may create one session, user-review may resume only that exact session, and other phases fail closed. `sync` recovers a session in verification after interruption and preserves its original timestamp. Immediately before the Phase update the runtime re-reads kind, phase, and attention; after a lost write response it confirms the complete intended label state and does not repeat a confirmed write. PENDING remains exit code 2; a host calls it `WAITING_USER_REVIEW_DECISION` only after verifying session, complete snapshot, and the GitHub `phase:user-review` label. CHANGES_REQUESTED advances to execution, and a separately triaged scope change advances to requirements. No implicit rework edge leaves verification.

user_review.py owns the subject-bound human decision, immutable session start, and feedback snapshots. A child session binds the current ADC, PR HEAD, plan, and Readiness digest; older approvals and change requests cannot satisfy a newly started session. After an Independent Review PASS and all current Phase, Binding, Verification, Acceptance, Self-Audit, and Required CI evidence pass, the host runs `delivery readiness`; a PASS automatically starts `user-review start`. No extra confirmation is needed to start this session, but the user's explicit exact-subject decision is still required to complete it. ChatGPT may be the Owner-selected User Review method for code review; this satisfies the method choice without demanding a duplicate code review, but the chat review alone is not the formal User Review approval record. Ordinary comments from verified workflow participants are questions; nonparticipant comments are visible nonblocking discussion. The only comment-driven execution transition is the exact whole-body P-ASES-DECISION / P-ASES-HEAD pair from the authenticated human; inline comments must name their GitHub commit ID. `github.py` is the only network boundary and uses only `gh`, paginating feedback and GraphQL review-thread state. Review history retains immutable snapshots and deletion tombstones. Review evaluation derives the owner from pinned repository authority, PR author from the current PR, and read verifier from its authenticated GitHub client; the verifier may differ from the owner and never becomes approval evidence. External reviewers can use native formal review. For a self-authored `solo_owner` PR, V1 relay and V2 local-TTY records remain read-compatible; V3 `chat_confirmed_gh_v1` binds an operator-reported direct same-chat user approval to exact session, Readiness, ADC, HEAD, feedback, plan and scope. It is not a host signature. If the chat host cannot supply a direct user-role event, approval blocks. The typed V3 record enters the ordinary complete feedback/thread evaluator; Final Delivery re-reads the carrier and snapshot. Formal self-approval remains invalid.

`integration.py` owns the fixed parent child set, native dependency DAG, merged PR/Issue readback, main ancestry, and typed Integration Verification/Acceptance evidence. `parent_gate.py` owns shared reconstruction of these evidence bundles from GitHub Actions run, job, step, and Check Run APIs; the #26 comments are discoverable pointers/cache and cannot prove execution on their own. This resolves Git's self-reference conflict by keeping proof outside the named commit, while deletion or edit fails closed. `delivery parent-evidence <issue> <kind> <run-id>` reconstructs new evidence from those API records and requires the latest matching run and attempt on exact main. New Verification requires all four configured matrix jobs, App ID 15368, and successful compile, committed/generated distribution checks, unit tests, documentation validation, distribution build/validation, generated-path stability, and committed-diff whitespace steps. New Acceptance requires the latest exact-main `parent-integration.yml` workflow_dispatch run and successful specification/design/test-oracle traceability, exact 16-Skill package, generated-distribution consistency, and distribution validation. Each referenced job Check Run URL must name the same repository and resolve to that App's completed/success Check Run on the exact SHA. The reader rejects caller-supplied PASS JSON even when all supplied artifact hashes match. When validating an already-issued Activation, `parent_gate.py` uses the exact run ID/attempt embedded in the referenced V2 evidence comment and the attempt-specific GitHub Actions run/jobs APIs; it verifies that attempt's workflow, event, branch, repository, SHA, jobs, steps, and Check Runs without comparing it to the latest attempt. If the historical attempt cannot be fetched or any API provenance is incomplete, it blocks with no comment/cache fallback. Thus retries do not erase valid historical evidence while issuance still rejects stale results. Each Activation read emits a debug diagnostic with the GitHub API request count and cumulative client-observed latency; these metrics do not affect or skip evidence checks. Since parent #26 predates ADC pointer journals, the shared module obtains its pinned ADC digest and source declaration from the approved child #31 ADC and verifies the pinned migration-contract source. The Issue evidence comment remains editable/deletable GitHub storage: exact comment ID/body/actor/repository/subject are double-read, detected mutation blocks, and no intrinsic immutability is claimed. The dedicated parent-label migration remains read-only by default and mutates labels only under explicit `--apply`; parent delivery never applies it implicitly. After Integration PASS, parent User Review binds the ADC, six child merge pairs, and Integration result digest; approval never activates, closes, or merges the parent.

The CLI performs phase transitions only after re-reading the Issue and confirming its current labels. An in-scope request returns the same Issue to execution; an explicitly triaged new scope returns it to requirements. Finalize is a readback command and has no merge or close mutation. Parent final delivery remains blocked until child Integration and the separate parent review/activation gates are satisfied.

<a id="issue-79-design-decisions-and-ownership"></a>
## 12 Issue #79 — design decisions and ownership

<a id="des-f01-110"></a>
<a id="des-f01-110-issue-71-main-integration-gate-flow"></a>
<a id="614-des-f01-110-issue-71-main-integration-gate-flow"></a>
### 12.1 6.14 DES-F01-110 Issue #71 main integration gate flow

The execution epoch keeps its frozen origin A while each authorized integration edge advances the PR's effective base. The first edge is validated from the existing PRBinding V4 to a new V6; a later edge is V6→V6 and names its exact predecessor proof. V1–V5 canonical bytes remain unchanged, and main-integration evidence remains separate from Activation current-base proof. Each operation writes one Evidence V2 comment, PRBinding V6, then WorkCheckpoint V3, with exact readback between writes. Every consumer uses the same current resolver for the latest proof while historical edges are checked only against their immutable references. Verification and later gates bind the latest proof digest. Path sets and digests derive from the exact current marker and Git facts; runtime does not pin final path counts. The operation does not change Phase or grant merge, Ruleset, Admin, Activation, or Issue-close authority.

<a id="des-f79-001"></a>
<a id="des-f79-001-dedicated-rework-transition"></a>
<a id="121-des-f79-001-dedicated-rework-transition"></a>
### 12.2 12.1 DES-F79-001 Dedicated rework transition
`verification_rework.verification_rework` owns the only typed backwards label replacement. The pure Phase graph remains conservative, and `phase_restart` continues to own the unrelated ADC-authorized execution-to-requirements path.

<a id="des-f79-002"></a>
<a id="des-f79-002-trusted-journal-and-recovery"></a>
<a id="122-des-f79-002-trusted-journal-and-recovery"></a>
### 12.3 12.2 DES-F79-002 Trusted journal and recovery
`read_rework_history` filters Issue comments by stable GitHub OWNER/COLLABORATOR author associations before treating markers as records; the current caller identity does not erase past executor history. Interrupted Intent recovery by an authorized successor records the successor's actual Applied author without rewriting the predecessor's Intent. Accepted entries require exact direct/list/direct readback and predecessor SHA. A pending Intent cannot be replaced; after an uncertain PUT the writer reads labels once, and only the identical after-state permits Applied recovery with no second PUT.

<a id="des-f79-003"></a>
<a id="des-f79-003-head-and-generation-gate"></a>
<a id="123-des-f79-003-head-and-generation-gate"></a>
### 12.4 12.3 DES-F79-003 Head and generation gate
`require_rework_progress`, invoked by ordinary execution-to-verification `advance`, rejects a pending current-ADC Intent and enforces descendant HEAD progress since the latest Applied. Every new HEAD must rebuild all mandatory checks and the native independent review. A generation has a maximum of three completed corrections.

<a id="des-f79-004"></a>
<a id="des-f79-004-review-classification-compatibility"></a>
<a id="124-des-f79-004-review-classification-compatibility"></a>
### 12.5 12.4 DES-F79-004 Review classification compatibility
Only V3 `ReviewFindingV3` accepts category D; it may not set `blocks_readiness`. A and B remain blocking and C is explicitly triaged. When all V3 units PASS and there are no blocking findings, a non-PASS verdict is invalid evidence (not a reason to block on D); the child must provide a consistent artifact. V1/V2 schema and serializer behavior are unchanged.

<a id="des-f79-005"></a>
<a id="des-f79-005-session-boundary"></a>
<a id="125-des-f79-005-session-boundary"></a>
### 12.6 12.5 DES-F79-005 Session boundary
The local immutable User Review session and canonical authenticated owner decision carriers block the verification correction; untrusted third-party reserved-marker text has no authority. Post-start edits remain governed by the separate CHANGES_REQUESTED path, never by an ordinary continuation or merged approval.

<a id="des-f79-006"></a>
<a id="des-f79-006-exact-merge-approval"></a>
<a id="126-des-f79-006-exact-merge-approval"></a>
### 12.7 12.6 DES-F79-006 Exact merge approval
`ordinary_merge_details` captures the PR's target base ref/SHA, method `merge`, head, closure association, title/body digests, and complete PR commit-list digest. The normal path requires the repository default branch; it validates every PR-title/commit closer against its sole Issue and checks GitHub's computed closing set plus target cross-references at planning and again before merge. Mismatched or unavailable closure evidence blocks rather than selecting another issue. Post-merge readback requires that Issue to be CLOSED, otherwise completion is blocked pending read-only recovery. At plan creation `_owner_merge_gate` must pass Final Delivery and freeze its result and subject hashes. Authorization stays Issue-local. Machine PR_MERGE decisions are filtered from User Review feedback only after verified immutable owner decision history readback, while genuine feedback still invalidates a stale approval; before the one merge call the same gate, head and base are rechecked, with no blind retry on an uncertain response. Only #57/#63 retain specialized paths.

<a id="des-f79-007"></a>
<a id="des-f79-007-stable-document-and-package-boundary"></a>
<a id="127-des-f79-007-stable-document-and-package-boundary"></a>
### 12.8 12.7 DES-F79-007 Stable document and package boundary
`runtime/p_ases` owns authority; Skills orchestrate; three `dist/` packages are generated and checked. No new process engine, historical metadata rewrite or Activation dependency is introduced.

<a id="issue-81-standard-host-owner-authorization-design"></a>
## 13 Issue #81 — standard-host Owner authorization

Owning Issue: [Issue #81](https://github.com/puchinya/ai-agent-workflow/issues/81)
Normative behavior: [Workflow specification, REQ-OAC-001–010](../specs/workflow-spec.md#issue-81-standard-host-owner-authorization)
Runtime ownership: [Runtime design](runtime-design.md#issue-81-standard-host-owner-authorization-runtime)
Requirement traceability: REQ-OAC-001 and REQ-OAC-002 map to DES-OAC-001.

<a id="des-oac-001"></a>
<a id="des-oac-001-host-mediated-explicit-authorization"></a>
### 13.1 DES-OAC-001 Host-mediated explicit authorization

The standard-host Skill owns the interaction boundary. It shows the unchanged request of the plan, then waits for a direct and explicit owner response to that exact subject in the same conversation. On Claude Code the response is a button of the question dialog ([DES-APR-004](runtime-design.md#des-apr-004)). Only the agent that observed that response invokes the one-shot commit command. Host hooks record the presentation and the reply locally, and the command requires this record ([DES-GRD-001](runtime-design.md#des-grd-001)). The CLI receives the canonical plan and operation subject files; it does not receive a chat transcript or a claimed role, source, or conversation identifier. Its decision carrier therefore records `operator_reported_cli_v1`, not host attestation. The Skill and both host adapters must state this limit and must not treat assistant output, a vague continuation, a file, or an external comment as approval.

The same interaction is available through the canonical Skills for Codex and Claude Code. Host packaging remains adapter-specific, but the scope shown to the owner and the CLI operation are the same. No additional server, resident host process, custom integration, owner TTY, manual GitHub comment, or user-entered SHA is introduced. Real-host behavior is measured independently per host and is not inferred from a mocked CLI test.

<a id="des-oac-005"></a>
<a id="des-oac-005-user-review-rework-orchestration"></a>
### 13.2 DES-OAC-005 User Review rework orchestration

`USER_REVIEW_REWORK` is a host mediated operator decision with a frozen exact plan. The plan captures the old User Review session and Readiness, the session ADC and PR HEAD, the current approved ADC pointer, current source HEAD, full pre-decision feedback digest, remediation target list, and scope digest. Remediation targets are restricted to owner-authored feedback created or last edited after the immutable session began; older comments remain bound as history, and an empty selection blocks planning. The standard Codex host presents those values and waits for a direct user approval before the one-shot V5 decision write. V5 records only `CHANGES_REQUESTED`; it is not User Review approval, merge authority, or general permission to change scope.

The host then runs `user-review sync` or `status` against the same session, Readiness, feedback snapshot, plan, and PR HEAD. The runtime reads the complete owner carrier history through one validator and all feedback surfaces. It permits only the immediately adjacent same-session V2/V3/V4 approval → V5 pair with identical repository/Issue/PR/owner/Readiness/ADC/HEAD subjects; a valid current-session history without a carrier evaluates to `PENDING` when all other checks pass. V5 never becomes approval. Edited/deleted feedback, subject drift, unresolved threads, incomplete reads, or new scope remain `BLOCKED`. Approval writers, resume, and Final Delivery still require the exact current-session V1–V4 approval. Only a fully matching V5 result permits the existing `user-review` to `execution` phase transition. A subsequent bootstrap push is a separate, Issue #81-only command that requires the same V5 evidence and execution-phase readback; all current-HEAD delivery gates are rebuilt after the resulting commit.

### 13.3 Self-host bootstrap sequencing

Issue #81's prior review session is immutable and references an ADC generation that is no longer current. The host first confirms the original work Binding, appends the current ADC generation with the existing base and branch values, and verifies the unchanged history prefix. It then creates one local direct-child commit while the remote PR stays at its reviewed HEAD. The exact rework plan separates historical session/Readiness/feedback from the current ADC and local source commit. The host obtains direct approval, writes V5 once, verifies the full rework result and `phase:execution`, and only then invokes the fixed bootstrap push. The push is at most once; exact remote branch and PR-head readback confirms its result. All later gates bind the pushed HEAD.

<a id="issue-81-recovery-sequence"></a>
### 13.4 Issue #81 recovery sequence

The recovery sequence for REQ-OAC-010 is specified by [DES-OAC-008](runtime-design.md#des-oac-008). Keep its plan, carrier, exact phase readback, and one-time push in that order. The existing V5 remains immutable; recovery does not create a new review decision, approval, or merge authorization. The current ADC binds the only allowed post-V5 PR comment, and the exact recovery plan preserves the historical feedback digest while including all separately bound remediation events in its evaluation snapshot.
<a id="issue-86-successor-phase-receipt-lifecycle"></a>
## 14 Issue #86 — successor ADC Phase receipt lifecycle

Owning Issue: [Issue #86](https://github.com/puchinya/ai-agent-workflow/issues/86)
Normative requirements: [REQ-F01-202](../specs/workflow-spec.md#req-f01-202), [REQ-RT-014](../specs/runtime-spec.md#req-rt-014)

The implementation ledger separates immutable ADC policy from concrete path additions. Before editing a path outside the ADC's exact initial set, the host prepares an append-only scope plan for that exact ADC generation, binding, branch, and basis HEAD. After commit, finalize proves the exact diff and appends the applied record. Verification, phase:verification, and Readiness consume only complete verified records; planned-only paths do not authorize changes. A record can never change the requirement set, acceptance thresholds, security boundary, compatibility, non-goals, or protected exclusions.

Phase receipt recovery first proves historical progress from the newest valid predecessor generation, then appends current-subject receipts with exact HEAD and per-edge scope digest. A source or relevant record change creates a new receipt subject and invalidates only intersecting evidence. Old and partial receipts remain unchanged, exact retries do not write, and the Issue Phase label never moves backward.
Runtime design: [DES-F01-132](runtime-design.md#des-f01-132)

<a id="des-f01-132"></a>
### 14.1 Successor receipt sequence

- Implementation modules for REQ-F01-202: `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/cli.py`.
- Implementation modules for REQ-RT-014: `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/cli.py`.

An ADC successor changes the subject of Phase receipts but does not undo a Phase the Issue has already reached. The runtime first verifies that the current ADC is approved and that the frozen Binding has appended that generation without changing its original base, branch, worktree, or initial HEAD. It then searches the verified pointer history backwards for the newest earlier generation with a complete valid receipt chain through the live Phase. Any intermediate generation with no chain is skipped; malformed, duplicated, edited, deleted, or conflicting history stops the operation.

The prior chain proves historical progress only. The runtime derives all completed edges for the current generation, binds each to its exact ADC comment/SHA, current Phase generation when present, and exact committed source SHA, then appends missing receipts in order. It leaves Phase labels and all previous comment bytes untouched. An exact retry is read-only; after a verified partial append, retry writes only the missing suffix. Normal issue advance still owns every label transition and requires the new current-generation receipt for its next edge.

<a id="issue-85-portable-exception-and-consumer-acceptance"></a>
## 15 Issue #85 portable exception and consumer acceptance

<a id="des-e2e-001"></a>
<a id="des-e2e-001-isolated-consumer-scenario"></a>
### 15.1 DES-E2E-001 Isolated consumer scenario

- Implementation modules for REQ-E2E-001: `runtime/p_ases/cli.py`; `runtime/p_ases/delivery.py`; `runtime/p_ases/owner_recovery.py`.

The Ruleset-skip V3 setup may use an explicit solo-owner review selection bound to the exact PR_MERGE plan. The CLI records the risk in the plan and uses the existing owner decision. Consumer Activation verifies that decision and the exact merge parents on readback. The normal independent-review route remains the default. The acceptance fixture is an isolated consumer/test repository with at least two ordinary Issue/PR pairs. The scenario runner records each pair's repository ID, Issue and PR identities, approved ADC bytes, base/branch/HEAD, plan/decision digests, and remote readbacks in a canonical status artifact. It exercises ordinary Recovery, valid-pointer ADC comment repair, damaged-pointer rejection and separately authorized append-only repair, exception continuation, both completion outcomes, and ordinary Delivery. Destructive operations use disposable test data; each Activation V2 setup/update and each exception merge/close is separately authorized for the exact plan and subject.

For a confirmed Ruleset policy-access failure, setup returns a question and persists the existing subject-bound checkpoint. A rejected Ruleset write is observed at the authenticated client boundary and requires an unchanged exact plan on readback. The host resumes with `--skip-ruleset` only after the user selects skip. Setup rechecks the checkpoint and live access failure or the unchanged plan before creating a V3 setup PR. The merged PR, trusted checks, independent review and authenticated merger authorize a V3 record with a skip reason and no managed-policy identifiers. V3 takes effect at record creation time. V1 and V2 history retain their original representations and validation.

`cli._solo_owner_identity` serves production and consumer Issues. For a consumer it resolves the Issue's Gate Selection to its exact Activation record and requires that record to select `solo_owner`; the live metadata, PR and profile checks are shared with production. The feedback reader resolves the same live owner, and `owner_authorization._read_history` verifies published owner decisions under that verified consumer identity. Ordinary and deferred merge metadata readers bind the same verified identity before an exact merge plan is built. `_production_legacy_target` confines the historical Issue #57 and #63 routes to the production repository. `_merge_readback` checks the closed Issue against the repository bound by the approved plan. The V4 User Review carrier still rejects Issue numbers 57 and 63 in every repository, so a consumer Issue with either number remains blocked at approval.

Codex and Claude Code run the same normal Issue path from the canonical Skills. Each host reaches a fresh current-head Verification, Acceptance, Independent Review, Readiness, and exact PENDING User Review snapshot. Host provenance is recorded per run; one host's result cannot stand in for the other. The run never writes production Activation/Ruleset policy, revisits Issue #71, attaches evidence to a closed historical Issue, or changes ordinary quality gates.

<a id="des-e2e-002"></a>
<a id="des-e2e-002-host-instruction-parity"></a>
### 15.2 DES-E2E-002 Host instruction parity

- Implementation modules for REQ-E2E-001: `runtime/p_ases/cli.py`; `runtime/p_ases/delivery.py`; `runtime/p_ases/owner_recovery.py`.

work-execution presents ordinary Retry, ordinary Recovery, exception continuation, and both completion plans with the exact gates, risk, paths, limit, and subject. It waits for the exact Owner response before calling the existing authorization flow; vague language and a previously approved plan do not authorize a changed subject. delivery-control keeps merge and Issue close as separate plan/decision/readback sequences and returns to normal gates after continuation. A no-merge completion records disposition and cannot report delivery. Each host package carries its own adapter text and canonical Skills, generated by python tools/build_dist.py; package validation checks that none of the host copies silently broadens authority.

<a id="issue-61-issues-without-labels-design"></a>
## 16 Issues without labels

<a id="des-kind-001"></a>
### 16.1 DES-KIND-001 One resolver for the Issue kind

- Implementation modules for REQ-KIND-001: `runtime/p_ases/phases.py`; `runtime/p_ases/github_snapshot.py`; `runtime/p_ases/issue_graph.py`.

`phases.resolve_issue_kind` is a pure function over one Issue row in the REST shape. It reads `parent_issue_url` and `sub_issues_summary.total`. GitHub omits `parent_issue_url` when an Issue has no parent, but it always sends `sub_issues_summary`. Therefore a missing summary means that the relation data is missing, and the function raises an error. The parent URL must name an Issue in the repository of the Issue.

Every other module passes the row that it already read. No module derives a kind from a label. The combined read of `github_snapshot.py` asks for `parent` and `subIssuesSummary` and converts them to the two REST fields. An Issue without a parent reports `parent_issue_url` as absent, so that the value needs no REST read.

`issue split` creates a child first and links it to the parent later. The body of the child contains the `PASES_CHILD_V1` marker. A row with this marker outside a code fence and without a parent is a child whose link is missing, and the function raises an error.

An additional request for the parent of an Issue was rejected. It adds a read to every command and needs its own rule for a 404 response.

<a id="des-kind-002"></a>
### 16.2 DES-KIND-002 Labels as an optional assertion

- Implementation modules for REQ-KIND-002: `runtime/p_ases/phases.py`; `runtime/p_ases/cli.py`; `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/phase_restart.py`; `runtime/p_ases/phase_rework_lifecycle.py`; `runtime/p_ases/epoch_lifecycle.py`; `runtime/p_ases/current_epoch.py`; `runtime/p_ases/verification_rework.py`; `runtime/p_ases/main_integration.py`; `runtime/p_ases/owner_recovery.py`; `runtime/p_ases/issue_graph.py`.

The resolver compares the `kind:*` labels of the row with its result, so no caller can forget this check. `--kind` is compared with the result in the same way.

The records of a restart, a rework, an epoch reset, and a ready refresh contain complete label lists. Their validators accept no kind label or one valid kind label. The kind of the Issue is still recorded in the existing `issue_kind` field where the schema has one. A live label set must equal the recorded one, as before.

A phase write keeps every label except `phase:*` and `attention:*`. The Issue is resolved again directly before the write and in the readback, so a relation that changes in between stops the command.

<a id="des-kind-003"></a>
### 16.3 DES-KIND-003 Missing phase label

- Implementation modules for REQ-KIND-003: `runtime/p_ases/phases.py`; `runtime/p_ases/cli.py`; `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/next_action.py`.

`phases.current_phase` returns `requirements` for a label list without a `phase:*` label. `phases.parse_phase_labels` stays strict. Validators of records, readbacks after a write, and commands for a later phase use the strict function.

A receipt is published before the transition that it permits. A receipt that leaves `requirements` is therefore normal for an Issue without a label and does not show progress. `phase_evidence.require_unstarted_issue` reads all comment pages in the same way as the ADC verification, so a check of an Issue with fewer than 100 comments sends no additional request. When the number of comments is a multiple of 100, the last page is full and cannot show a comment that arrived after the Issue was read. The function then reads the complete list with its next page. It accepts the record types from before the first transition, the owner decisions `ADC_APPROVE`, `ADC_SUPERSEDE`, and `ADC_POINTER_REPAIR`, and receipts whose source is `requirements`. Every other comment that begins with a P-ASES marker stops the command. This is a list of accepted types, so a new record type stops the command until someone adds it.

When only a receipt that leaves `requirements` exists, a removed label cannot be told apart from a first transition. For a receipt to `specification` or `design`, the next `issue advance` sets the phase that the Issue was in, and the next receipt ends this state. No receipt follows a transition to `ready`. A receipt to `ready` is therefore accepted only while its `commit_sha40` is the current branch HEAD. The first commit after it makes the missing label an error.

One limit remains. An Issue that skipped `specification` and `design`, has no commit after its receipt to `ready`, and has no other P-ASES record looks unstarted when its label is removed. It can then repeat its transitions from `ready`. The records on the Issue do not contain the difference. A published Verification or Acceptance result ends this state. `delivery next` compares the receipt with the HEAD of the local checkout, so its result is correct only on the branch of the Issue. The commands that write also verify the branch.

If a commit is added between the receipt and its transition, the user must add `phase:requirements` before the next receipt.

The check does not read the author of a comment. A comment from another person can only stop the command, and the `phase:*` label ends that state.

<a id="des-kind-004"></a>
### 16.4 DES-KIND-004 Ordinary target without labels

- Implementation modules for REQ-KIND-004: `runtime/p_ases/adc.py`; `runtime/p_ases/cli.py`; `runtime/p_ases/owner_consent.py`; `runtime/p_ases/owner_authorization.py`.

`adc.is_ordinary_issue_target` uses the resolver. It is true for a single or child Issue, false for a parent Issue and for the special routes, and it raises an error when the kind cannot be decided. The former predicate was false for an Issue without a kind label, and a caller could read this as "no owner decision needed". An error leaves no such result.
