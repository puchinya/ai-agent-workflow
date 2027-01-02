<!-- agent-doc-type: design -->
<!-- agent-doc-schema: 2 -->
# Portable Workflow Design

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
  - [5.3 DES-F01-205 Verification of two approval comments](#53-des-f01-205-verification-of-two-approval-comments)
  - [5.4 DES-F01-010 V1 preservation and current checks](#54-des-f01-010-v1-preservation-and-current-checks)
  - [5.5 DES-F01-011 Versioned V2 setup and record](#55-des-f01-011-versioned-v2-setup-and-record)
  - [5.6 DES-F01-012 Record-comment effective time](#56-des-f01-012-record-comment-effective-time)
  - [5.7 DES-F01-013 Bootstrap and independent delivery gates](#57-des-f01-013-bootstrap-and-independent-delivery-gates)
  - [5.8 DES-F01-014 Activation-scoped administrator session](#58-des-f01-014-activation-scoped-administrator-session)
  - [5.9 DES-F01-206 Places that open the administrator session](#59-des-f01-206-places-that-open-the-administrator-session)
  - [5.10 DES-F01-207 Proof and close of a deferred Issue](#510-des-f01-207-proof-and-close-of-a-deferred-issue)
  - [5.11 DES-F01-208 Continuation of a merged setup](#511-des-f01-208-continuation-of-a-merged-setup)
  - [5.12 DES-F01-209 One source of the setting inventory](#512-des-f01-209-one-source-of-the-setting-inventory)
  - [5.13 DES-F01-015 Chat-confirmed decisions and separated operations](#513-des-f01-015-chat-confirmed-decisions-and-separated-operations)
  - [5.14 DES-F01-016 Native Independent Review execution and confidence](#514-des-f01-016-native-independent-review-execution-and-confidence)
  - [5.15 DES-F01-031 Generic ADC-authorized Phase rebaseline](#515-des-f01-031-generic-adc-authorized-phase-rebaseline)
  - [5.16 DES-F01-038 Historical Binding provenance](#516-des-f01-038-historical-binding-provenance)
  - [5.17 DES-F01-042 Current evidence selection](#517-des-f01-042-current-evidence-selection)
  - [5.18 DES-F01-043 Shared local eligibility guard](#518-des-f01-043-shared-local-eligibility-guard)
  - [5.19 DES-F01-044 Scoped device-auth Admin client](#519-des-f01-044-scoped-device-auth-admin-client)
  - [5.20 DES-F01-045 Separated policy and merge authority](#520-des-f01-045-separated-policy-and-merge-authority)
  - [5.21 DES-F01-067 Execution epoch reset and active identity](#521-des-f01-067-execution-epoch-reset-and-active-identity)
- [6 DES-WF-003 Workspace execution flow](#6-des-wf-003-workspace-execution-flow)
  - [6.1 DES-F01-097 Combined Phase continuation and solo-owner identity](#61-des-f01-097-combined-phase-continuation-and-solo-owner-identity)
  - [6.2 DES-F01-099 Approved historical commit segment map](#62-des-f01-099-approved-historical-commit-segment-map)
  - [6.3 DES-F01-100 Verification-phase post-rework label validation](#63-des-f01-100-verification-phase-post-rework-label-validation)
  - [6.4 DES-F01-098 Current ADC pointer and direct predecessor declaration](#64-des-f01-098-current-adc-pointer-and-direct-predecessor-declaration)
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
- [12 Verification rework and merge decisions](#12-verification-rework-and-merge-decisions)
  - [12.1 DES-F01-110 Main integration gate flow](#121-des-f01-110-main-integration-gate-flow)
  - [12.2 DES-F79-001 Dedicated rework transition](#122-des-f79-001-dedicated-rework-transition)
  - [12.3 DES-F79-002 Trusted journal and recovery](#123-des-f79-002-trusted-journal-and-recovery)
  - [12.4 DES-F79-003 Head and generation gate](#124-des-f79-003-head-and-generation-gate)
  - [12.5 DES-F79-004 Review classification compatibility](#125-des-f79-004-review-classification-compatibility)
  - [12.6 DES-F79-005 Session boundary](#126-des-f79-005-session-boundary)
  - [12.7 DES-F79-006 Exact merge approval](#127-des-f79-006-exact-merge-approval)
  - [12.8 DES-F79-007 Stable document and package boundary](#128-des-f79-007-stable-document-and-package-boundary)
- [13 Owner authorization in standard hosts](#13-owner-authorization-in-standard-hosts)
  - [13.1 DES-OAC-001 Host-mediated explicit authorization](#131-des-oac-001-host-mediated-explicit-authorization)
  - [13.2 DES-OAC-005 User Review rework orchestration](#132-des-oac-005-user-review-rework-orchestration)
- [14 Successor ADC Phase receipt lifecycle](#14-successor-adc-phase-receipt-lifecycle)
  - [14.1 Successor receipt sequence](#141-successor-receipt-sequence)
- [15 Portable exceptions and consumer acceptance](#15-portable-exceptions-and-consumer-acceptance)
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
- [DES-F01-205](#des-f01-205) — 5.3 DES-F01-205 Verification of two approval comments
- [DES-F01-010](#des-f01-010) — 5.4 DES-F01-010 V1 preservation and current checks
- [DES-F01-011](#des-f01-011) — 5.5 DES-F01-011 Versioned V2 setup and record
- [DES-F01-012](#des-f01-012) — 5.6 DES-F01-012 Record-comment effective time
- [DES-F01-013](#des-f01-013) — 5.7 DES-F01-013 Bootstrap and independent delivery gates
- [DES-F01-014](#des-f01-014) — 5.8 DES-F01-014 Activation-scoped administrator session
- [DES-F01-206](#des-f01-206) — 5.9 DES-F01-206 Places that open the administrator session
- [DES-F01-207](#des-f01-207) — 5.10 DES-F01-207 Proof and close of a deferred Issue
- [DES-F01-208](#des-f01-208) — 5.11 DES-F01-208 Continuation of a merged setup
- [DES-F01-209](#des-f01-209) — 5.12 DES-F01-209 One source of the setting inventory
- [DES-F01-015](#des-f01-015) — 5.13 DES-F01-015 Chat-confirmed decisions and separated operations
- [DES-F01-016](#des-f01-016) — 5.14 DES-F01-016 Native Independent Review execution and confidence
- [DES-F01-031](#des-f01-031) — 5.15 DES-F01-031 Generic ADC-authorized Phase rebaseline
- [DES-F01-038](#des-f01-038) — 5.16 DES-F01-038 Historical Binding provenance
- [DES-F01-042](#des-f01-042) — 5.17 DES-F01-042 Current evidence selection
- [DES-F01-043](#des-f01-043) — 5.18 DES-F01-043 Shared local eligibility guard
- [DES-F01-044](#des-f01-044) — 5.19 DES-F01-044 Scoped device-auth Admin client
- [DES-F01-045](#des-f01-045) — 5.20 DES-F01-045 Separated policy and merge authority
- [DES-F01-067](#des-f01-067) — 5.21 DES-F01-067 Execution epoch reset and active identity
- [DES-WF-003](#des-wf-003) — 6 DES-WF-003 Workspace execution flow
- [DES-F01-097](#des-f01-097) — 6.1 DES-F01-097 Combined Phase continuation and solo-owner identity
- [DES-F01-099](#des-f01-099) — 6.2 DES-F01-099 Approved historical commit segment map
- [DES-F01-100](#des-f01-100) — 6.3 DES-F01-100 Verification-phase post-rework label validation
- [DES-F01-098](#des-f01-098) — 6.4 DES-F01-098 Current ADC pointer and direct predecessor declaration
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
- [DES-F01-110](#des-f01-110) — 12.1 DES-F01-110 Main integration gate flow
- [DES-F79-001](#des-f79-001) — 12.2 DES-F79-001 Dedicated rework transition
- [DES-F79-002](#des-f79-002) — 12.3 DES-F79-002 Trusted journal and recovery
- [DES-F79-003](#des-f79-003) — 12.4 DES-F79-003 Head and generation gate
- [DES-F79-004](#des-f79-004) — 12.5 DES-F79-004 Review classification compatibility
- [DES-F79-005](#des-f79-005) — 12.6 DES-F79-005 Session boundary
- [DES-F79-006](#des-f79-006) — 12.7 DES-F79-006 Exact merge approval
- [DES-F79-007](#des-f79-007) — 12.8 DES-F79-007 Stable document and package boundary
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
| Review is evidence, not approval | The self-audit and the independent review bind claims to requirements, checklist items, and the exact PR HEAD. The host must spawn and join a native child even when optional host IDs are unavailable; those IDs affect recorded confidence, not whether the review runs. Runtime context-ID validation does not authenticate the host session. |
| The self-audit covers the complete approved ADC | One result for each requirement and each checklist item. |
| Durable documents agree in the final result | The ADC carries the specification, design, testing, and status decisions. Implementation checks them against the final diff. Artifact creation/edit order is not an acceptance condition. |
| Readiness combines independent records | `delivery.py` needs Verification with its Required Checks, Acceptance, the self-audit, and the independent review for one HEAD. |
| Host-specific packages differ | The builder emits three isolated packages from shared sources and adapters. |
| Work context is reproducible | `work base`, `work branch`, and `work bind` freeze identity; `work recover` verifies an existing immutable binding and cannot synthesize a missing one. |
| Approved Contract execution has a stable workspace | The `work-execution` Skill asks the host to reuse or create its native isolated workspace according to policy, then writes a local Issue execution binding before edits; host lifecycle stays outside the runtime. |
| Execution authorization continues to User Review | An approved ADC covers routine commits, normal pushes, the pull request, phase changes, evidence records, and the reading of checks; Skills do not add a PR-specific prompt. |
| Activation administrator authority is temporary and owner-mediated | Only the operations of [REQ-F01-206](../specs/workflow-spec.md#req-f01-206) create a private browser-device-auth child session; all other commands retain ambient authentication and never escalate. |
| Implementation owns end-to-end handoff | The implementation flow continues through the pull request, the exact-HEAD evidence, and the delivery gate before reporting completion. |
| Chat project instructions work across hosts | One Japanese project-instructions body uses one repository URL substitution and describes only capabilities available to the active chat; it does not depend on installing this workflow plugin. |
| [REQ-F01-171](../specs/workflow-spec.md#req-f01-171) | [DES-F01-101](#des-f01-101): The current ADC reader finds the newest pointer first and then reads only the ADC comment that it names. |
| [REQ-F01-172](../specs/workflow-spec.md#req-f01-172) | [DES-F01-102](#des-f01-102): The append-only V3 phase-rework generation preserves V2 bytes and permits one exact one-shot transition. |
| [REQ-F01-197](../specs/workflow-spec.md#req-f01-197) | [DES-F01-127](runtime-design.md#des-f01-127): ADC repair uses the same ordinary-Issue eligibility rule as Owner V4 and carries one exact observation to publication. |
| [REQ-F01-198](../specs/workflow-spec.md#req-f01-198) | [DES-F01-128](runtime-design.md#des-f01-128): The scope of an earlier integration and the scope of the current continuation stay separate. |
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

`workflow/`, `runtime/`, and `adapters/` are canonical hand-authored trees. `dist/**` is generated and MUST NOT be hand-edited. The CLI is a one-shot Python 3.10+ application using the standard library. Tests replace the external boundaries with fakes and do not use network credentials.

GitHub API calls are isolated in `github.py`. The one exception is the administrator login: `admin_auth.py` runs `gh auth login`. Git commands are isolated in `git.py`; they use subprocess argv, never shell interpolation.

The ordinary single/child phase path is `requirements -> [specification] -> [design] -> ready -> execution -> verification -> user-review -> closed`. Parent Issues keep `requirements -> ready -> execution -> integration -> user-review -> closed`. The only optional-phase edges are the two single skips and the combined skip from requirements to ready; each skip has an independent ADC-backed reason. `closed` remains an internal terminal state and is never a repository label. The closed migration Issues #26 to #32 keep their own gate ([section 10](#migration-gate-routing)).

<a id="des-wf-002"></a>
<a id="des-wf-002-data-flow-and-artifact-ownership"></a>
<a id="des-wf-002-data-flow-and-ownership"></a>
## 4 DES-WF-002 Data flow and ownership

1. A Skill reads the Issue, the approved ADC, and the documents that the ADC names.
2. A command that needs the project profile validates it before use.
3. `context show` prints the identity of the Issue, the ADC, and the work. It does not select documents.
4. Evidence is validated before it is published. Each comment is read back. The independent review comes from a separate agent of the host, and the runtime does not start that agent.
5. Current work routes through ADC and Issue validation, exact-base work binding, PR establishment, subject-bound Verification and Acceptance evidence, separate Audit and User Review, and the delivery gate. Each mutation is followed by exact readback; any new subject commit invalidates evidence bound to the previous HEAD.
6. `build_dist.py` constructs each host package in memory from canonical source and adapter metadata, then writes a deterministic path set.

`phase_evidence.py` owns the `PASES_PHASE_DECISION_V1`, V2, and V3 models, canonical JSON codec, document hashing, generation-scoped predecessor lookup, and two complete direct/list/direct identity snapshots. The record is a technical receipt derived from the current approved ADC, not a user approval. `ExecutionBinding` records the dedicated Issue branch and the `work` route appends an immutable binding generation when the approved ADC is explicitly superseded, retaining the original base, branch, worktree, and initial HEAD.

Specification receipts inspect only specification artifacts; design receipts also verify the unchanged specification predecessor; ready receipts verify the completed predecessor chain and ready-stage documents. A changed prior artifact blocks dependent receipts. Ready resolves each `REQ`/`DES`/`ORA`/`TST` link to a canonical file in the same commit, checks the actual anchor, verifies the ADC path or explicit unchanged decision, and reads each executable test source from the commit tree.

`github.py` reads and writes comments, Issues, labels, definitions, and branch refs; `git.py` supplies the local branch, HEAD, and ancestry checks. Every ordinary single/child phase transition verifies the actual kind, approved ADC, Gate Selection with the Activation that it pins, branch, and binding. `ready -> execution` rebuilds the ready decision on the current HEAD before any label write. Advance re-reads the Issue and evidence immediately before its label mutation and then reads the full Issue state back. Unchanged labels survive the transition.

<a id="des-f01-workflow-consumer-activation"></a>
<a id="des-f01-consumer-gate-routing-and-history"></a>
## 5 DES-F01 Consumer gate routing and history

Migration routing is selected only for the closed #26–#32 cohort of the exact P-ASES repository. The consumer path is selected for other repository/Issue pairs even when the Issue number overlaps that cohort. The project locator names the consumer's one marked Activation Issue; it is not proof. ADC comments and their pointer journal define the proposed and approved policy generations.

Consumer Activation is a resumable seven-stage transaction: `DISCOVER_AND_PREFLIGHT`, `PREPARE_SETUP_BRANCH`, `POLICY_PLAN`, `AWAIT_OWNER_POLICY_DECISION` when a write is needed, `APPLY_AND_READBACK`, `SETUP_PR_REVIEW_AND_MERGE`, then `ACTIVATION_RECORD`. The typed checkpoint binds the repository/owner, Activation Issue and ADC generation, default-branch base, predecessor record, committed setup profile SHA, canonical plan SHA, policy evidence, and current stage.

Stage 2 creates or resumes only the one-file setup branch; its name binds the default-branch base, and it never creates the V2 setup PR. A create/update plan waits for one exact V3 chat-confirmed `RULESET_PLAN_APPLY` owner decision and the two-line approval on the Activation Issue, followed by isolated browser device Admin auth; no owner-local approval TTY is required. Exact owned policy is a zero-write `NOOP`. Only after verified double readback does Activation create/reuse the policy-bound V2 setup PR.

If current policy no longer matches an open setup proposal, Activation leaves that immutable PR untouched, prepares a new branch generation bound to the current policy, and recomputes the canonical plan before creating another PR. Repeated calls recompute exact subjects and safely resume; stale branch/profile/plan state, 403, collisions, or legacy conflicts remain blocked. The Admin credential is never passed to the regular PR writer.

Ruleset discovery, planning, apply, ownership proof, and effective-policy checks belong to this Activation transaction; normal Phase, Verification, Readiness, User Review, Final Delivery, and owner merge evaluation do not invoke them. No phase label changes during setup or Activation verification. No-op and pending statuses include a complete mode-specific setting inventory; external-reviewer V1 marks the solo-owner Ruleset as `UNSUPPORTED`, which is outside its mandatory settings.

Each successful Activation comment is linked to the previous record ID. For each Required Check, issuance selects the latest run created no later than the exact PR `merged_at`, with Check Run ID as the deterministic tie-breaker for equal `created_at`; that run must be completed successfully at or before merge. A pending or failed run at merge cannot be rescued by a post-merge rerun.

History reads validate every comment, ADC generation, PR subject and setup branch, main ancestry, pinned Required Check Run IDs/results and their completion-before-merge bound, merger, and predecessor, then compare complete marker snapshots before returning. A partial approval without its Activation record is never treated as active; an exact retry can finish that same PR only.

For V1, the setup PR's verified `merged_at` controls strict Issue creation-time routing; the later record-comment timestamp is retained and checked as history. [DES-F01-012](#des-f01-012) defines the time for V2 and V3. A later Activation appends a successor and does not change older Gate Selection payloads. New selection chooses the latest Activation that became effective before the Issue's `created_at`; re-running gate-policy follows an existing selection's exact Activation Comment ID and digest through history. Phase validation resolves the same historical authority.

The consumer path stores the Activation Issue number in the Gate Selection while preserving the existing fixed-cohort payload shape.

<a id="des-f01-008"></a>
<a id="des-f01-008-effective-branch-policy-assessment"></a>
### 5.1 DES-F01-008 Effective branch-policy assessment

`branch_policy.py` remains pure: it combines the branch flag, legacy protection read, effective branch rules, Ruleset details, current profile mode, and exact trusted checks into `EffectiveBranchPolicy`. `github.py` owns the GitHub reads and reports HTTP status codes without logging credentials. A 403 is `UNAVAILABLE`; only a verified 404 is evidence that legacy protection is absent. Consumer Activation V2 issuance requires `VERIFIED` plus the active repository Ruleset and readable policy endpoints.

This assessment is not part of ordinary Final Delivery or owner merge-gate evaluation.

<a id="des-f01-009"></a>
<a id="des-f01-009-exact-plan-ruleset-writes"></a>
### 5.2 DES-F01-009 Exact-plan Ruleset writes

`ruleset_management.py` builds the one canonical plan from repository/owner identity, the configured Activation Issue, the exact committed setup-branch profile SHA, default-branch policy, the one same-name repository Ruleset, its ownership predecessor, and open PRs. The plan digest also binds the ADC/predecessor/setup-branch generation for Activation. A create/update plan stays pending until the exact V3 chat-confirmed decision and the owner-authenticated approval on the Activation Issue are read back.

The isolated browser device Admin client then calls the existing `apply_ruleset_plan`; it is the only Ruleset writer. Before a POST or PUT it atomically writes a local intent bound to the plan, approval ID, and predecessor. A retry after `WRITE_STARTED` performs reads only: it verifies the original preconditions, the unique exact Ruleset ID/body, and the effective policy, then appends or reuses the one matching ownership record. An exact already-owned policy is a zero-write `NOOP`. No intent means an unowned same-name Ruleset cannot be adopted.

Ambiguous state blocks without a second write or rollback. Ordinary Activation users do not run a separate Ruleset preparation workflow.

The Ruleset write works only for the Activation of `puchinya/ai-agent-workflow`, with its fixed repository ID, owner ID, and Activation Issue #57 ([REQ-F01-009](../specs/workflow-spec.md#req-f01-009)). `delivery consumer-activation-ruleset-apply` only verifies an unchanged Ruleset.

The managed state is `P-ASES Final Delivery (managed)` at repository scope, active on `~DEFAULT_BRANCH`, with no bypass actors, the exact trusted Required Check set, zero required approvals, resolved review threads, supported merge methods, and `non_fast_forward`. The exact body digest, owner-approval comment ID, and predecessor form append-only ownership evidence on the configured Activation Issue. Future PUTs require the prior ruleset ID and digest from that evidence. Other Rulesets and legacy protection are never mutated.

An independently observed legacy approval requirement is retained as a constraint; it cannot be overwritten by the managed Ruleset's lower approval count.

<a id="des-f01-205"></a>
<a id="des-f01-205-verification-of-two-approval-comments"></a>
### 5.3 DES-F01-205 Verification of two approval comments

- Implementation modules for REQ-F01-205: `runtime/p_ases/cli.py`; `runtime/p_ases/ruleset_management.py`.

`cli.py::_ruleset_operation_plan` verifies both comments with the ordinary client, before the administrator login. It reads the decision with the existing reader of owner decisions. It checks the two-line approval with the function that the Ruleset writer uses, so both checks apply the same rule. The writer repeats its own check immediately before the write.

The operator gives two explicit IDs. A search for the decision would hide which comment was used. One comment for both approvals would change the format of the existing records.

<a id="des-f01-010"></a>
<a id="des-f01-010-v1-preservation-and-current-checks"></a>
### 5.4 DES-F01-010 V1 preservation and current checks

V1 record payloads, creation-time semantics, and existing Gate Selections retain their original representation. Existing Issues resolve their pinned record through a shared strict-prefix history reader, then run the current live policy and runtime checks. A later corrupt V2 record is outside an older Issue's validated prefix; corruption in the selected prefix still blocks. New selection and successor setup read the full Activation chain.

<a id="des-f01-011"></a>
<a id="des-f01-011-versioned-v2-setup-and-record"></a>
### 5.5 DES-F01-011 Versioned V2 setup and record

V2 uses separate setup, approval, and record markers. Its setup binds the raw committed profile bytes, explicit `solo_owner` mode, required `(context, App ID)` checks, exact setup branch generation, managed Ruleset ID, exact earlier Ruleset applied-record ID, and effective-policy digest. The setup PR is created only after provisioning has been verified; it never represents a planned or pending policy as applied.

Verification reads current policy during merged-PR validation and repeats the full read immediately before publishing the Activation record; both snapshots must match the setup's branch, Ruleset ID, applied-record ID, and policy digest. The record keeps the V1 merge and check evidence and adds those V2 fields. V1 serialization remains byte-for-byte stable. Existing V2 history validates the Ruleset ownership prefix through its bound applied-record ID; new V2 issuance checks the full ownership history.

<a id="des-f01-012"></a>
<a id="des-f01-012-record-comment-effective-time"></a>
### 5.6 DES-F01-012 Record-comment effective time

For V1, `activated_at` remains the setup PR `merged_at`. For V2 and V3, the record's GitHub comment `created_at` supplies `activated_at`; it is retained from direct/list/direct readback rather than inferred from a setup PR. Gate selection compares Issue `created_at` strictly with that time, so an Issue in the merge-to-record gap continues to use the previous eligible record.

<a id="des-f01-013"></a>
<a id="des-f01-013-bootstrap-and-independent-delivery-gates"></a>
### 5.7 DES-F01-013 Bootstrap and independent delivery gates

Final Delivery's P-ASES evidence includes exact HEAD/ADC/Binding/Phase, Verification, Acceptance, Self-Audit, Independent Review, User Review, trusted Required Checks, PR identity and mergeability. For `solo_owner`, the normal `PASES_FINAL_DELIVERY_V3` explicitly has no branch-policy digest; V1/V2 stored result bytes and hashes remain unchanged. Final Delivery and owner merge gates do not read Rulesets or require a managed/effective policy. GitHub enforces its native branch/merge constraints at merge time and a rejection blocks without bypass or retry.

Ordinary PRs have a standalone `Closes #N` line and use normal GitHub auto-close behavior. A PR with a deferred close has a standalone `Refs #N` line. The shared closing-reference detector recognizes case-insensitive GitHub close/closes/closed, fix/fixes/fixed, and resolve/resolves/resolved forms with optional colons and supports both `#N` and `OWNER/REPO#N`; repository-qualified references are compared against the target repository case-insensitively.

The merge preflight of a deferred close applies this detector to PR title/body, all commits and the planned merge message, then also checks GitHub `closingIssuesReferences` and Issue cross-reference metadata. Any auto-close token/relation or incomplete read blocks; merge and merged-commit readbacks use the same detector. An `ACTIVE` Activation is evidence for the later Issue close and does not gate the merge ([DES-WF-006](#des-wf-006)).

Before User Review readiness, the host starts and joins one dedicated native Independent Review subagent and obtains its actual result. The child authors the raw context artifact and the parent ingests it unchanged. The V2 review record reports `HIGH` when all spawn/session, reviewer, and implementation-binding identifiers are available and match, or `LIMITED` when any are unavailable. Missing identifiers alone do not block an actual child review or Readiness.

No child result, failed or unknown spawn/join, known implementation-context result, stale HEAD, malformed result, available mismatching binding, or blocking finding blocks. A complete current PASS set triggers one automatic User Review session start; that pending session is not an approval.

`ExecutionBinding` uses the nine-field row, including `branch_ref`, either as a single record or inside the append-only history wrapper. A reader rejects an older row with eight fields. Only `work bind` converts it, and it uses the branch that the caller names. At `ready`, a linked test source file must already exist in the branch commit, but it may be a failing scaffold awaiting implementation; the receipt binds its path and bytes without claiming a test pass.

Execution may extend that source, and later verification establishes the outcome.

After `issue advance` attempts its label PUT, both a normal response and an error/lost response take the same readback path. The runtime checks Issue number, repository URL, non-PR/open identity, unchanged body and complete intended label set, including kind, phase, and attention. Ordinary Issues also revalidate the current approved ADC pointer and comment generation. Any mismatch returns `BLOCKED` and states that the PUT may already have applied; the runtime does not roll labels back or retry automatically.

Ordinary procedures create no kind label ([DES-KIND-002](#des-kind-002)). `issue_graph.py` owns only the child initialization definition `phase:requirements` (`0e8a16`, `Workflow phase: requirements`). It checks the repository definition before creating a child, creates a missing definition with exact readback, then creates the child with that label and existing `enhancement`. Existing children may have one matching `kind:child` label, and must have at most one valid phase and at most one attention label.

A create response lost after GitHub writes is recovered only when one exact child marker can be read back.

<a id="des-f01-014"></a>
<a id="des-f01-014-activation-scoped-administrator-session"></a>
### 5.8 DES-F01-014 Activation-scoped administrator session

`admin_auth.py::temporary_admin_client` supports only `isolated-gh-device`. Each operation of [REQ-F01-206](../specs/workflow-spec.md#req-f01-206) requires the shared local interactive guard and runs `gh auth login --hostname github.com --web --git-protocol https --insecure-storage` in its own child with a new mode-0700 `GH_CONFIG_DIR`; all four ambient token variables are removed from login and API child environments. The operator must confirm local host control in the visible terminal. The existing normal `gh` config is unchanged, and there is no PAT, App, network-secret, or ordinary-credential fallback.

Authentication is not approval.

The isolated config is deleted best-effort on exit, errors, SIGINT, and handled SIGTERM; that does not revoke the GitHub OAuth grant. The private config is passed only to its scoped `gh` children, and all four ambient token variables are removed. No token is written to arguments, logs, JSON, artifacts, chat, or parent `os.environ`; same-OS-user subprocesses are not a strong sandbox.

Before an Admin plan or apply, the selected authenticated client verifies owner/repository IDs, owner login, `permissions.admin=true`, collaborator `admin`, and complete legacy protection, Ruleset, and effective-policy reads. A 403 is unavailable. Admin-plan writes only a local canonical blocker-free plan. Admin-apply validates the exact plan and distinct approval, then reuses the single existing Ruleset writer, durable intent, and readback.

<a id="des-f01-206"></a>
<a id="des-f01-206-places-that-open-the-administrator-session"></a>
### 5.9 DES-F01-206 Places that open the administrator session

- Implementation modules for REQ-F01-206: `runtime/p_ases/cli.py`; `runtime/p_ases/consumer_activation.py`.

Only `cli.py` opens the session. Three functions of `consumer_activation.py` decide the conditions of the setup, the skipped Ruleset, and the setup pull request. `delivery finalize` opens the session inside the proof of V2 ([DES-F01-207](#des-f01-207)). A test compares every place that opens a session with the list in the specification, so a new place fails until the list names it.

<a id="des-f01-207"></a>
<a id="des-f01-207-proof-and-close-of-a-deferred-issue"></a>
### 5.10 DES-F01-207 Proof and close of a deferred Issue

- Implementation modules for REQ-F01-207: `runtime/p_ases/cli.py`.

`_delivery_finalize` keeps the checks of the merge. `_deferred_close_exclusion` then finds the Issues that the command does not close. It uses `phases.resolve_issue_kind`, the Activation Issue of the profile, the complete comment list with the marker recognition of `current_epoch._exception_candidate_kind`, and the message of the merge commit. It does not validate an exception record. A wrong stop loses nothing, but a missed record would skip a necessary approval. Two sources identify an exception merge, so a later change of the association in the pull request body does not hide it. A call of `owner_recovery.exception_close_details` decides which next step the result names.

`_activation_common_proof` makes the checks that V2 and V3 share and starts with `phase_evidence._check_activation`. `_activation_v2_proof` calls it, opens the administrator session, reads the policy twice, and compares main and the worktree again. `_activation_v3_proof` calls it and compares the ordinary user with the repository owner. The two proofs have different fields and different result names, so a skipped Ruleset cannot look verified.

The session opens inside the proof and not at the entry of the command. Therefore a case with a known result does not ask for a login. The close request uses the ordinary client.

The intent of V2 keeps its bytes. The comparison with an existing intent leaves out `default_branch_sha40`. This does not weaken the close: the proof always uses the current main, and the comparison serves only the reading after a close.

V1 stays outside this close. Its effective time is the merge of the setup pull request and not the time of its record.

<a id="des-f01-208"></a>
<a id="des-f01-208-continuation-of-a-merged-setup"></a>
### 5.11 DES-F01-208 Continuation of a merged setup

- Implementation modules for REQ-F01-208: `runtime/p_ases/cli.py`; `runtime/p_ases/consumer_activation.py`.

The checkpoint is only a pointer to the pull request and not a proof. `verify_and_record_activation` gives the proof, so setup and verify have the same checks. `_merged_v2_setup_pr` reads the checkpoint and the pull request before the first write of the checkpoint. Without a checkpoint and a record, setup cannot find the merged V2 pull request; use `consumer-activation-verify`.

`_checkpoint_v2` keeps the number of the pull request when a step has no own number and the checkpoint has the same subject. Without this, a setup that stops while its pull request is open would lose the number. The record does not depend on the number in the checkpoint: a verified record with the same predecessor record replaces it. A checkpoint with another predecessor record belongs to another setup and stays unchanged. The SHA-256 of the ADC cannot show this, because two setups can use the same ADC.

Setup reads the history with `allow_pending_approval`. It continues only when the unfinished approval belongs to the merged pull request. Each other path stops as before.

The runtime does not classify a failure as temporary or permanent, because it cannot do so reliably. It stops, and the owner or the operator gives up the pull request with `--new-setup-pr`.

A recorded V2 is compared with the bytes of the profile on main. The setup content is not used, because it changes the order of the keys to make a reviewable commit. A failed policy read is a stop and not a difference.

<a id="des-f01-209"></a>
<a id="des-f01-209-one-source-of-the-setting-inventory"></a>
### 5.12 DES-F01-209 One source of the setting inventory

- Implementation modules for REQ-F01-209: `runtime/p_ases/cli.py`; `runtime/p_ases/consumer_activation.py`.

`activation_setting_inventory` and `_policy_inventory` create every inventory. The results of a skipped Ruleset, a rejected Ruleset write, and a necessary login use them too. `cli.py` adds the inventory to a setup that stops with an exception of the login, the profile, or the Activation. It reads the profile for the review mode, and reports `BLOCKED` for every setting when the profile is unreadable.

<a id="des-f01-015"></a>
<a id="des-f01-015-chat-confirmed-decisions-and-separated-operations"></a>
<a id="510-des-f01-015-chat-confirmed-decisions-and-separated-operations"></a>
### 5.13 DES-F01-015 Chat-confirmed decisions and separated operations

`owner_consent.py` preserves V1 delegated, V2 owner-local-TTY, and V3 `chat_confirmed_gh_v1` semantics. Ordinary Issues use V4 ([section 13](#owner-authorization-in-standard-hosts)); for them, V3 records are only read. V3 means operator-reported direct same-conversation user approval followed by an authenticated GitHub owner action. It does not provide an independent broker, signed chat, or cryptographic user-role provenance. `approval_scope_sha256` binds the exact presentation and is not a signature.

The chat host must provide a real direct user-role event; otherwise the path blocks as `CHAT_PROVENANCE_UNAVAILABLE` and does not write.

The V3 route has no owner-local approval TTY, SHA retyping, GitHub UI, `--approved`, or file-based consent. `owner-authorize-commit` cannot write a V3 record; only the in-process chat integration passes an ephemeral typed grant to the writer.

`owner_authorization.py` builds and revalidates a canonical exact-scope plan, verifies the configured owner actor and current subject, appends once through the `GitHub` adapter, and performs complete direct/list/direct readback. V3 binds repository/Issue/operation/subject, plan and approval-scope digests, optional PR/HEAD, owner ID, channel, and predecessor. V1/V2 history remains append-only and unchanged. GitHub API reads and writes stay in `github.py` and invoke only `gh`; JSON request bodies use stdin. Repository refs and Git objects use the existing Git boundary for fetch/push/readback.

No connector, SDK, direct HTTP, or UI write is accepted.

History collection recognizes owner decisions only when the body starts with the exact owner-decision HTML marker prefix, and recognizes User Review decisions from the top-level JSON `schema`. Unknown or malformed carrier-shaped records block; ordinary contract prose that mentions schema names is ignored. This keeps unrelated Issue comments out of the append-only carrier chain without weakening validation of actual records.

The operation classes are separate. ADC_SUPERSEDE binds exact successor bytes and the direct current approved predecessor, then uses the existing ADC publisher. The publication does not change the Phase.

RULESET_PLAN_APPLY binds the exact plan and additionally verifies the exact two-line approval on the Activation Issue before the single Ruleset writer. USER_REVIEW uses a dedicated carrier bound to session, Readiness, ADC, HEAD, feedback and plan scope and enters the existing full evaluator. Each merge, including a setup PR merge, uses an independent exact-HEAD PR_MERGE decision. The GitHub read verifier is a transport identity distinct from the repository owner and PR author. It never supplies owner identity or approval authority. Final Delivery repeats User Review carrier and snapshot reads.

Merge gates, durable intent and read-only recovery remain unchanged.

For a new approved ADC publication, the shared `validate_approval_ready_adc` check is run from owner-plan preview, its commit, `publish_adc`, and direct CLI publication before the first write. It checks final title/header/status and, for a successor, exact equality between the candidate's declared predecessor Issue/comment/SHA and the currently verified approved pointer. It never rewrites bytes after approval.

`parse_adc` and `verify_adc_generation` remain structural/history readers so a prior immutable approved pointer whose body contains draft-only text remains readable; draft publication is unchanged.

<a id="des-f01-016"></a>
<a id="des-f01-016-native-independent-review-execution-and-confidence"></a>
<a id="511-des-f01-016-native-independent-review-execution-and-confidence"></a>
### 5.14 DES-F01-016 Native Independent Review execution and confidence

The host owns the review lifecycle. Once the exact current subject exists and its Verification Plan is frozen, it starts one dedicated native child. It does not wait for CI or the local verification; the child reads their records when they are finished. The host waits for that child to finish, and collects the child's own result. Missing host-reported spawn/session, reviewer, or implementation-binding identifiers do not suppress this lifecycle.

The child emits `PASES_INDEPENDENT_REVIEW_CONTEXT_V2`: one evidence-backed `review_units` row for every current ADC requirement ID and Reviewer Checklist ID, plus typed finding rows with `blocks_readiness`. The child writes this file itself and reports its digest ([DES-RVO-001](runtime-design.md#des-rvo-001)). The host records every identifier it can supply and passes the child's file unchanged to the runtime. A complete matching identity set yields `HIGH`; missing optional identifiers yield `LIMITED` and are listed. The runtime never infers that a child ran from IDs or from an artifact alone.

The child's result must bind the current repository, Issue, PR, approved ADC, HEAD, full diff, checklist, and test evidence. Runtime compares the child-authored review-unit IDs against the exact current required set. Missing, duplicate, unknown, or failed units prevent PASS. `PASES_INDEPENDENT_REVIEW_V3` persists those unit results and C blocking flags; unresolved A/B findings block by severity, while unresolved C findings block when the child explicitly sets `blocks_readiness=true`.

No child result, failed or unknown spawn/join, implementation-context identity, stale or malformed result, available binding mismatch, incomplete checklist, non-PASS verdict, unresolved A/B finding, or blocking C finding remains blocking. Missing IDs alone do not block a valid joined child's result. Independent Review remains a required gate before Readiness and the User Review handoff; confidence describes provenance completeness and does not replace performing the review.

V1/V2 bytes and readers remain unchanged for historical inspection, but cannot satisfy current Readiness without V3 coverage. Verification, Acceptance, Self-Audit, CI, User Review, Final Delivery, and merge gates otherwise remain unchanged.

<a id="des-f01-031"></a>
<a id="des-f01-031-generic-adc-authorized-phase-rebaseline"></a>
<a id="512-des-f01-031-generic-adc-authorized-phase-rebaseline"></a>
### 5.15 DES-F01-031 Generic ADC-authorized Phase rebaseline

`issue phase-restart ISSUE` (alias `phase-rebaseline`) verifies the exact current approved ADC and parses one canonical `PASES_PHASE_RESTART_AUTHORIZATION_V1` block outside code fences. It accepts only an open single or child Issue at `phase:execution`, with a matching current ExecutionBinding generation and the exact `execution -> requirements` declaration. No Issue number, SHA, title, or prose sentence is embedded in the generic policy.

The operation serializes canonical Intent and Applied comment records. Intent is persisted and read back before the final live-state recheck. The sole full-label update is permitted only while the complete label set still matches the planned before-state. Applied is written only after exact after-state readback. Each carrier is verified by complete direct/list/direct snapshots, stable GitHub User identity, exact Issue/repository URLs, immutable created/updated timestamp, and byte-identical body.

Restart history discovery retains malformed/edited reserved marker candidates even when bounded comment punctuation/whitespace edits (including separated hyphens) change their first line; ordinary prose mentions outside a header are ignored. These candidates block rather than disappear from the journal. Lost responses are reconciled by reads and cannot cause a second update. There is no atomic GitHub ETag/CAS guarantee for the label endpoint; the workflow assumes one P-ASES writer and blocks on any observed competing state.

An Applied record defines the active Phase generation for its exact ADC and Binding. Existing V1 phase decisions need no schema rewrite. While a restart Applied record is active, new phase receipts bind the Applied comment ID and exact body digest. They use `PASES_PHASE_DECISION_V3` when the ADC has an implementation boundary table, and V2 in other cases; V1 serialization stays byte-identical. The reader recognizes the reserved plain-text `PASES_PHASE_DECISION_V*` marker family, parses only canonical bodies of a known version, and verifies recognized history direct/list/direct against the authenticated GitHub User.

A malformed edited header remains a history candidate and blocks the operation. Generation lookup compares the initial candidate IDs/bodies with the later verified history, blocking an edit or deletion between reads. With no restart marker, generation lookup parses every reserved Decision candidate before returning: malformed candidates and canonical V2 without an Applied predecessor block, while valid V1-only history preserves the pre-restart route. The current approved ADC, current Binding, and matching restart Applied record are revalidated at each later phase transition.

Old decisions remain historical and cannot satisfy the restarted generation even when they name the same ADC. A completed restart replay is a NOOP only at its exact after-label snapshot or when an unbroken same-generation receipt chain explains the live labels.

Each receipt in that chain is revalidated read-only against ADC-declared paths, authorized skip reasons, regular branch blobs and SHA-256 values at the receipt commit, and normal READY traceability constraints; linked documents for authorized skipped specification/design roles are fetched from that same historical commit, while executable sources are loaded only for current ADC requirement rows. Existing path, anchor, skip, allowlist, committed-blob, digest, and source checks remain authoritative; later working-tree state is not used to invent historical evidence.

A later execution label also requires READY proof revalidation. For a later authorized restart, the predecessor is the newest valid Applied or Phase Decision event; a later decision therefore supersedes an older Applied event as the immediate predecessor. An incomplete restart Intent from any prior ADC generation blocks all further Phase operations. If no restart record exists for a normal execution, the ordinary ADC/Binding generation remains active. A later successor ADC requires its own authorized generation and cannot inherit the prior restart authority.

The exact approved ADC is the only authorization for a single restart. Intent/Applied receipts are technical records. The typed authorization marker is one-shot, current-pointer-bound, and has a fixed transition pair and `max_applications=1`; absent, duplicate, edited, stale, malformed, or mismatched markers block before writes. Current Phase operations use generic/current-only validation without Issue-number-specific routing.

<a id="des-f01-038"></a>
<a id="des-f01-038-historical-binding-provenance"></a>
<a id="513-des-f01-038-historical-binding-provenance"></a>
### 5.16 DES-F01-038 Historical Binding provenance

Treat the missing old ExecutionBinding as an absent capability. Work stops, and no command reconstructs, relabels, or overwrites the Binding history. A new execution epoch is a separate generation with its own schema. It cannot insert a row into `execution-binding.json`, and the provenance of the earlier Binding stays `UNVERIFIED`.

<a id="des-f01-042"></a>
<a id="des-f01-042-current-evidence-selection"></a>
<a id="514-des-f01-042-current-evidence-selection"></a>
### 5.17 DES-F01-042 Current evidence selection

`current_epoch.py` selects the active epoch for any Issue. It verifies the local epoch and attachment files, the Applied record that they name, the current approved ADC, the branch, and the remote HEAD. Phase evidence uses the Applied ID and body digest as the Phase generation. PRBinding V4 and WorkCheckpoint V3 carry only the active `execution_epoch_sha256`; a main-integration successor uses a later PRBinding schema. Readiness verifies that bridge against the current epoch.

The persisted files select the identity: the epoch and its attachment, the V1 Binding, or the sealed adoption of Issue #63. The Issue number does not select it. An active epoch must not coexist with a V1 Binding, and an invalid epoch never falls back to another identity. Readiness cites only the files of the validated identity, and each cited file must exist.

`pr ensure` validates the exact standalone association mode declared by the requested body against the live PR. It reports a different title or body and leaves PR metadata unchanged.

<a id="des-f01-043"></a>
<a id="des-f01-043-shared-local-eligibility-guard"></a>
<a id="515-des-f01-043-shared-local-eligibility-guard"></a>
### 5.18 DES-F01-043 Shared local eligibility guard

One capability check guards every live Admin operation and Activation V2 operation, in the CLI and in the direct runtime ([REQ-F01-008](../specs/workflow-spec.md#req-f01-008)). It checks known Cloud/hosted/CI/SSH/remote markers, requires interactive stdin and visible output, and asks the operator to confirm control of the local host. Authenticated owner identity and complete current Admin policy readback are checked through the isolated device client before a plan or apply. Local Codex, local Claude Code and owner-controlled VMs receive the same treatment; no agent name or missing marker proves locality.

Cloud, hosted, CI, remote, noninteractive and unconfirmed contexts fail before writes. The operator statement remains an operational trust assumption, not machine attestation.

<a id="des-f01-044"></a>
<a id="des-f01-044-scoped-device-auth-admin-client"></a>
<a id="516-des-f01-044-scoped-device-auth-admin-client"></a>
### 5.19 DES-F01-044 Scoped device-auth Admin client

The existing isolated-gh-device route creates a fresh private mode-0700 GH_CONFIG_DIR and strips all four ambient GitHub token variables from Admin children. The browser challenge uses the owner-controlled local interactive terminal; the saved normal gh login is never used as a fallback. Admin reads and writes use gh api through the existing GitHub boundary. There is no PAT, App, network-secret, ordinary credential, SDK, direct REST, or alternate writer fallback. Incomplete or denied reads stay unavailable.

<a id="des-f01-045"></a>
<a id="des-f01-045-separated-policy-and-merge-authority"></a>
<a id="517-des-f01-045-separated-policy-and-merge-authority"></a>
### 5.20 DES-F01-045 Separated policy and merge authority

Keep ruleset_management.py::apply_ruleset_plan as the only Ruleset writer. A newly computed exact plan and separate RULESET_PLAN_APPLY decision are required before it runs; a separate exact-HEAD PR_MERGE decision is required before Setup PR merge. Neither ADC, migration, authentication, CI, nor review substitutes for these authorities. Missing chat provenance produces no approval-dependent write.

<a id="des-f01-067"></a>
<a id="des-f01-067-issue-71-epoch-3-phase-generation"></a>
<a id="des-f01-067-execution-epoch-reset-and-active-identity"></a>
<a id="518-des-f01-067-execution-epoch-reset-and-active-identity"></a>
### 5.21 DES-F01-067 Execution epoch reset and active identity

`epoch_lifecycle.reset_execution_epoch` validates the typed `PASES_EXECUTION_EPOCH_RESET_AUTH_V1` marker of the current approved ADC. It accepts any open ordinary Issue that has no V1 Binding and no earlier reset record. It has no Issue-number rule.

The writer uses one forward-only sequence: preflight; a create-only local attempt; one Intent; a second complete preflight; at most one complete-label replacement; label readback; one matching Applied record; and the canonical local epoch identity plus workspace attachment. Each GitHub record is read direct/list/direct. The Issue comments are the source of journal truth. The local files attach that identity to this exact branch and worktree.

An existing valid epoch returns `NOOP`. An uncertain response blocks, and no write is repeated. `--restore-local` rebuilds missing local files from the one published pair without a GitHub write.

`current_epoch.read_current_epoch` is the only reader of an active epoch. Phase receipt generation and restart lookup use the Applied comment ID and exact body digest. A V1 Binding, records of an earlier epoch, and old READY receipts remain readable history but cannot satisfy the new generation.

An Issue without epoch files uses its `ExecutionBinding`.

<a id="des-wf-003"></a>
<a id="des-wf-003-workspace-execution-flow"></a>
<a id="5-des-wf-003-workspace-execution-flow"></a>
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

Issue and PR remain the user-facing identities. One implementation writer owns an execution; corrections reuse the same host workspace and binding, including its frozen base ref/SHA. On a new execution, native isolation is eligible only when the host can start the workspace at the exact selected base SHA; `auto` otherwise falls back to the current checkout and `required` blocks before edits. The host owns worktree creation, resume, access control, and cleanup. For Independent Review, the host must spawn and join a dedicated native subagent and obtain its actual result.

In `PASES_INDEPENDENT_REVIEW_CONTEXT_V2`, the child records `context_id`, every exact current requirement/checklist ID in `review_units`, evidence references for each unit, and typed C-finding blocking decisions. Its `provenance` string may contain compact canonical JSON for host `spawn_session_id`, `reviewer_id`, and `implementation_binding_id`.

The parent checks every available identifier against host metadata and the current binding before passing the untouched artifact to `audit independent`; the CLI checks exact unit coverage and persists `PASES_INDEPENDENT_REVIEW_V3`, preserving the raw artifact digest and deriving implementation context from the binding. All available matching identifiers yield `HIGH` provenance confidence; any unavailable identifier yields `LIMITED`. Missing identifiers alone do not block a completed valid child review.

The child authors its raw result; the parent does not edit findings, review units, verdict, context ID, or provenance. The runtime never shells out to another coding-agent binary, exposes a spawn API, creates raw automatic sibling worktrees, copies secrets, or routes work globally. A distinct context ID alone is not host provenance.

Verification and Acceptance bind the current open, non-draft, same-repository PR and its exact HEAD for every Issue. Their common PR readback accepts the sole standalone `Closes #N` or `Refs #N` association without Issue-number-specific PR/branch exceptions; frozen branch/base constraints are checked by the active execution identity, PRBinding, and operation-specific gates, not a hardcoded Verification table. Acceptance derives upstream dependency blockers only from the current ADC `Dependencies` section, never from an Issue-number fallback.

Absent declarations do not silently inject dependency edges. Tests in `tests/test_verification_cli.py` cover arbitrary Issue/PR subjects, both association modes, invalid PR identity, and declared dependencies. Verification/Acceptance immutable result publication uses `cli._matching_immutable_evidence_comments`: stream the complete Issue comment range newest-first without materializing unrelated bodies, detect duplicate identical evidence bodies across pages, and verify the Issue comment count before reuse or POST.

After a no-match, another count read immediately before POST rejects intervening comments; an ambiguous POST outcome triggers a fresh unique-body readback, never a blind retry. Without a durable evidence comment ID, no earlier Issue/ADC cutoff is assumed. `tests/test_immutable_evidence_comment_scan.py` covers multi-page scans, duplicate detection, empty histories, ambiguous POST and count drift.

The host Skills and adapters own the single orchestration sequence; there is no persistent parallel phase state machine. `delivery run` performs the mechanical part of this sequence from the Plan to Readiness and keeps no state. After the ADC approval, an optional phase restart, and the exact Binding, the host establishes the specification/design/Oracle artifacts and receipts, enters `ready` and `execution`, and implements at the exact current HEAD. While still in `execution`, it completes current Verification, Acceptance, Self-Audit, and a current Independent Review.

Every finding that the work can fix is fixed before phase advancement, also a nonblocking C or a D, and requires a new HEAD that the same child reviews. Missing host identifiers lower provenance confidence but do not block an otherwise valid review. Only after every prerequisite passes does the host run `issue advance ... verification`, then `delivery readiness`, then `user-review start`.

The runtime independently prevents ordinary single/child readiness PASS outside `verification`, except identical-session recomputation in `user-review`; it checks Issue phase before User Review creates local session or feedback evidence. User Review CLI kind is derived from the Issue's native relations when `--kind` is omitted; an explicit value must match, and contradicting or duplicate kind labels block before writes. A matching session written before an interrupted Phase update is resumed by `sync` without changing `started_at`, followed by the ordinary Phase update/readback.

`PENDING` with verified session, feedback snapshot, and `phase:user-review` is normal waiting, not failure or approval. Once `verification` is reached, the ordinary `advance` graph still has no backward edge. The separate `runtime/p_ases/verification_rework.py::verification_rework` command verifies an exact-HEAD unresolved A finding or failing Verification result, current ADC/Binding/PR and committed Phase generation, and the absence of an existing User Review session.

It appends one immutable Intent, applies at most one complete-label `verification → execution` update, and appends one Applied record. Journal history is direct/list/direct verified and chained by predecessor digest; errors and ambiguous PUTs do not blindly retry. Three successful corrections per ADC generation are allowed; a subsequent `execution → verification` requires a new descendant HEAD (`require_rework_progress`). Old evidence remains historical only. Each new HEAD needs new Verification, Acceptance, Self-Audit, and CI, and the same child reviews it.

C/D findings alone do not authorize this transition, so they are fixed while the Issue is still in `execution`, as [REQ-GRD-007](../specs/runtime-spec.md#req-grd-007) requires.

**Owner authorization and completion.** Ruleset plans retain their own repository, repository-ID, owner-ID, Activation Issue, Required Checks and plan digest. The operator supplies the exact comment IDs of the decision and of the two-line approval. The reader requires the decision on the Activation Issue of the plan, then verifies the *entire* typed Owner decision against that Issue, owner and plan digest ([DES-F01-205](#des-f01-205)). Missing or mismatched approval cannot authorize an Admin write.

The ordinary Authorization Plan for `RULESET_PLAN_APPLY` binds its decision Issue and target to the plan's configured Activation Issue; historical V2 decisions on #63 stay readable as records, but they cannot authorize a Ruleset write. Admin writes still require isolated local device credentials and repeated Ruleset/policy readback. The owner identity of the production repository remains pinned in `owner_authorization.py`. A consumer uses its verified identity ([DES-E2E-001](#des-e2e-001)).

For ordinary `PR_MERGE` on a deferred-close `Refs #N` Issue, `owner_authorization.deferred_merge_details` binds the requested Issue/PR/HEAD and rejects competing close references in PR body, title, commits, GitHub closing-Issue metadata and Issue-side cross references. The exact plan contains its safe merge title/message and a one-shot merge attempt record. `delivery finalize` derives the Issue and PR from the command's exact subject, the Activation locator from the validated project profile, and only closes after a fresh proof of an Activation V2 or V3 that became effective *after* the PR merge ([DES-F01-207](#des-f01-207)).

A durable Issue-close intent is created exclusively before the single PATCH; ambiguous closure is recovered only through direct/list/direct state readback and never retried. An unrelated Issue, an altered plan, or a missing policy proof of V2 must not be treated as approved. V3 gives its own proof, which names the skipped Ruleset.

For execution-origin recovery, the generic `epoch_lifecycle.reset_execution_epoch` and `phase_rework_lifecycle.apply_phase_rework` consume current typed ADC authorization for any valid Issue; their post/label one-shot boundaries remain authoritative.

`execution_adoption.py` and the `work adoption-*` commands served only the closed Issue #63. Their records stay readable, and no new execution can use them.

Generic Verification and work-status checks use the persisted repository/Issue identity and exact ADC/PRBinding, never Issue-number-only shortcuts. No command edits or reinterprets an old record to make a new owner approval or Binding provenance.

Git cleanliness sees untracked content in the main checkout. Claude Code’s default `.claude/worktrees/` location is nested under that checkout, but host settings or `WorktreeCreate` hooks can place worktrees elsewhere. Project-owned ignore rules are therefore guidance and configuration, not runtime host-path inference or a universal preflight. This does not change host-owned worktree lifecycle or PR gates. If a local original binding is lost, an exact PR continuation by itself is not evidence for that original base, worktree, or initial HEAD.

`work recover` blocks without an authenticated binding.

<a id="des-f01-097"></a>
<a id="537-des-f01-097-combined-phase-continuation-and-issue-71-user-review"></a>
<a id="des-f01-097-combined-phase-continuation-and-solo-owner-identity"></a>
### 6.1 DES-F01-097 Combined Phase continuation and solo-owner identity

The current ADC reader discovers the newest approved pointer, verifies its directly addressed ADC body and exact subject, and parses the typed current authorization marker. It does **not** traverse or validate the ordered historical ADC predecessor chain. [DES-F01-098](#des-f01-098) names the operations that do. Current PR/HEAD and any marker-derived commit boundaries are checked independently. Historical ADC bodies stay opaque and do not authorize current operations.

The ADC declares structured Specification, Design, and Testing paths in the Artifact impact section. The strict generic phase-evidence reader parses those roles and paths; the ADC reader verifies the same exact section against the approved current contract. A prose-only or mismatched declaration fails before any receipt write.

Historical Phase receipts are checked against their immutable ADC, Phase generation, source commit, authors, and document blobs. Replacement receipts separately bind the exact current Specification/Design bytes authorized by the current-document snapshot. The two snapshots may differ across generations; each must match its own exact subject.

The generic solo_owner identity reader uses a dedicated GET-only client and the current approved ADC, without approved-history chain verification or Issue-number-specific routing. User Review authorization retains repository, Issue, PR, profile, verifier, HEAD, session, Readiness, feedback, actor, carrier, and direct-chat checks. The profile SHA is computed from UTF-8 bytes after normalizing CRLF pairs to LF, rejects bare CR, and never parses or reserializes JSON.

<a id="des-f01-099"></a>
<a id="63-539-des-f01-099-approved-historical-commit-segment-map"></a>
<a id="des-f01-099-approved-historical-commit-segment-map"></a>
### 6.2 DES-F01-099 Approved historical commit segment map

A marker with a commit boundary supplies its own start HEAD, parent rule, commit bound, and changed-path allowlist. Validate only this current Git boundary and the live remote PR HEAD; do not replay approved-history commit segments or use historical ADC pointers as authorization. Subsequent Phase receipts, Independent Review and User Review remain separate current-subject gates. A complete Applied record returns read-only NOOP.

<a id="des-f01-100"></a>
<a id="64-540-des-f01-100-verification-phase-post-rework-label-validation"></a>
<a id="des-f01-100-verification-phase-post-rework-label-validation"></a>
### 6.3 DES-F01-100 Verification-phase post-rework label validation

The active phase-rework reader uses the same recognized phase vocabulary as the ordinary single/child lifecycle, including `verification`. It requires one known `phase:*` label and the exact Issue kind from the native relations. A matching `kind:*` label is optional ([DES-KIND-002](#des-kind-002)). The reader validates state only; it never changes Issue labels or creates a backward transition. Unknown or duplicate phase labels fail closed.

<a id="des-f01-098"></a>
<a id="62-538-des-f01-098-generic-historical-adc-predecessor-validation"></a>
<a id="63-62-538-des-f01-098-generic-historical-adc-predecessor-validation"></a>
<a id="des-f01-098-current-adc-pointer-and-direct-predecessor-declaration"></a>
### 6.4 DES-F01-098 Current ADC pointer and direct predecessor declaration

`adc.verify_adc` resolves the newest current approved pointer using `GitHub.issue_comment_pages_newest` and reads its directly addressed ADC content. It validates exact Issue/repository identity, pointer state, SHA and UTF-8 byte length, with competing newest-pointer detection. Ordinary operations do not scan older pointers.

An ADC can declare its predecessor in one line before its first `##` heading: `Predecessor ADC: Issue #<N> comment #<ID>, SHA-256 <64 hex> (<bytes> bytes)`. The byte length is optional. At a new publication, the values must equal the directly observed current pointer; no prior body is opened.

Receipt reissue, local epoch restoration, scope-record history, and the comparison of a User Review session from before a rework also verify earlier approved generations ([REQ-F01-166](../specs/workflow-spec.md#req-f01-166)). A main-integration continuation reads the direct predecessor that its marker pins.

The active lifecycle resolves typed authorization by marker/schema and observed Issue/PR/epoch fields, not by fixed Issue numbers.

<a id="des-f01-101"></a>
<a id="des-f01-101-batch-the-selected-adc-journal-range"></a>
### 6.5 DES-F01-101 Batch the selected ADC journal range

The current-only reader performs bounded newest-pointer discovery and direct retrieval of exactly the named current ADC comment. Mutable subjects are re-read before and after writes; stale or competing current pointers, malformed bodies, draft state and changed direct evidence fail closed. Intent/Applied journal duplication checks are independent of ADC history.

A first epoch-reset write has no immutable origin comment that could bound prior attempts: `epoch_lifecycle._no_remote_epoch_journal` therefore streams all Issue comment pages newest-first, checking only the epoch-reset Intent/Applied schemas and retaining at most one page in memory; it stops immediately on a matching record. A changed Issue comment count before the Intent POST blocks. Do not replace this complete absence proof with a fixed recent-page limit or an unverified historical ADC cutoff.

<a id="des-f01-102"></a>
<a id="des-f01-102-append-one-v3-rework-generation"></a>
### 6.6 DES-F01-102 Append one V3 rework generation

`phase_rework_lifecycle.py` consumes typed `PASES_PHASE_REWORK_AUTH_V1` from the current approved ADC. It checks the active epoch through `current_epoch.py`, current Issue/PR/HEAD and fresh PASS Readiness, then writes Intent, one-shot local attempt, at most one Phase label PUT, Applied and direct readback. Ambiguity prevents replay. A complete exact V3 pair is zero-write NOOP. Before any new V3 Intent, the remote anti-replay check scans newest-first Issue comment pages only down to the immutable epoch origin Applied comment.

Any post-origin V3 Intent or Applied blocks, including an incomplete attempt; a missing origin, malformed page/comment or changed Issue comment count fails closed before POST. The second live Issue readback must retain the initial comment count. Pre-origin Issue comments and historical ADC chains are not traversed for this check. Old V2/V3 bodies remain immutable but are not searched as ADC authority. Any attention label, contradicting or duplicate kind label, or stale subject blocks.

<a id="des-f01-103"></a>
<a id="des-f01-103-resolve-continuation-labels-from-the-current-phase-graph"></a>
### 6.7 DES-F01-103 Resolve continuation labels from the current Phase graph

The ordinary Phase vocabulary and exact typed current ADC authorization determine valid Phase transitions for all Issues. The native relations give the kind, and a matching `kind:*` label is optional. Exactly one Phase label is required, and any `attention:*` label blocks a new mutation. Earlier continuation markers and old ADC chains do not introduce additional allowed edges. PR/branch/HEAD and direct receipts are checked at every write boundary.

<a id="des-f01-104"></a>
<a id="des-f01-104-validate-event-and-publication-timestamps-uniformly"></a>
### 6.8 DES-F01-104 Validate event and publication timestamps uniformly

The phase-rework timestamp policy maps V2 and V3 Intent to their embedded `created_at` event and Applied to `applied_at`, then compares each event with its GitHub comment's server `created_at`. This check applies to V3 records of every Issue. V2 records are read only through exact ID/SHA references in the current ADC marker; V3 details are checked from that marker and the post-origin journal. Strict UTC parsing and the inclusive 0..300 second window are shared across all four schemas; older ADC generations are never traversed.

Existing V2/V3 records remain immutable; complete records are reconciled as a read-only NOOP, with no second append or label write.

<a id="des-f01-105"></a>
<a id="des-f01-105-resolve-the-immutable-v3-origin-independently"></a>
### 6.9 DES-F01-105 Resolve the immutable V3 origin independently

The immutable epoch origin is canonical local execution-epoch and workspace-attachment data joined to a directly addressed origin Applied carrier, with its immutable Intent and active Phase Applied/Intent links. `current_epoch.read_current_epoch` checks exact schema, repository/Issue, hashes, frozen branch/base and live HEAD, then scans post-origin V3 Intent/Applied records through the origin. It returns a generation only for zero records or one complete, ordered, digest-matched pair.

An unmatched Intent, duplicate, wrong epoch/owner/branch, order anomaly, missing origin or comment-count drift blocks Phase evidence, readiness and ordinary advance before writes. It does not enumerate an old approved ADC chain to find the origin. A complete current generation is read-only; partial or conflicted records never authorize blind retry.

<a id="des-f01-106"></a>
<a id="des-f01-106-bind-one-marker-derived-continuation-commit"></a>
### 6.10 DES-F01-106 Bind one marker-derived continuation commit

Git checks prove the exact parent, the pushed remote HEAD, and the changed paths of a marker that sets a commit boundary. [DES-F01-110](#des-f01-110) describes this for a main integration. Receipt reissue binds the committed documents at the new HEAD and preserves historical receipts.

Verification, Acceptance, Self-Audit, Independent Review, and Readiness are exact-subject gates in this order. User Review begins once after Readiness PASS and remains PENDING.

<a id="des-f01-107"></a>
<a id="des-f01-107-parse-generic-current-continuation-markers"></a>
### 6.11 DES-F01-107 Parse generic current continuation markers

A current typed marker is parsed by its declared schema. Its own fields are verified against the latest approved ADC and the live repository, Issue, and epoch. Historical marker versions remain unchanged but are not read to authorize a live operation. Unknown, stale, duplicate or non-canonical current markers and malformed path constraints block before mutation.

<a id="des-f01-108"></a>
<a id="des-f01-108-reuse-command-local-adc-history-safely"></a>
### 6.12 DES-F01-108 Reuse command-local ADC history safely

The outer command may reuse its one exact verified current ADC for nested readers on the same client, repository and Issue. An operation that verifies earlier generations keeps them only in its command-local `adc_forward_generation_session`. Mutable labels, Issue/PR, branch/HEAD, direct operation journals and feedback are read live at their required boundaries. A pointer change or mutation invalidates the current proof.

<a id="des-f01-109"></a>
<a id="des-f01-109-bound-github-api-child-processes"></a>
### 6.13 DES-F01-109 Bound GitHub API child processes

`GitHub.request` supplies a finite timeout to every `gh api` subprocess. `subprocess.run` handles child termination and reaping on timeout; the adapter converts `TimeoutExpired` to a `GitHubError` containing only the HTTP method, validated endpoint, and configured timeout. It omits raw stderr, input payloads, and authentication environment data. The existing response parser and status handling run only after a completed child response.

<a id="des-wf-004"></a>
<a id="des-wf-004-failure-handling"></a>
<a id="6-des-wf-004-failure-handling"></a>
## 7 DES-WF-004 Failure handling

An invalid profile or an invalid Artifact impact section stops the command. Readiness does not pass when Verification, Acceptance, or the self-audit does not pass, when a review unit fails, or when an A, B, or blocking C finding is open.

D findings do not block by themselves, and an unresolved D cannot carry `blocks_readiness=true`. Category A must identify a current approved-ADC violation and a reachable failure, B a material unresolved ambiguity, C a new requirement, and D optional work outside current obligations.

No child result, unavailable child delegation, failed or unknown spawn/join, known implementation-context result, stale HEAD, malformed result, available mismatching binding, or same-HEAD no-progress retry blocks. The Skill reports `INDEPENDENT_SUBAGENT_UNAVAILABLE` or the exact stale/failure status; missing spawn/session, reviewer, or implementation-binding identifiers alone yield `LIMITED` confidence and do not block an otherwise valid child review. No second prompt to the implementation agent, human, or User Review fallback creates Independent Review PASS.

The same child reviews a HEAD that a fix changed ([REQ-GRD-008](../specs/runtime-spec.md#req-grd-008)). After Independent Review PASS, any missing/stale Phase, Binding, Verification, Acceptance, Self-Audit, or Required CI evidence blocks automatic progression. Only a complete current PASS set permits `delivery readiness`; only its PASS automatically starts `user-review start`. Starting User Review never records user approval. GitHub ambiguity fails closed. Atomic local replacements preserve the old verified bytes on failure.

Build/check mismatches identify drift without silently accepting edited generated output.

**GitHub comment trust enforcement (REQ-WF-008).** Partition public Issue/PR comments at the shared GitHub read boundary before interpreting marker syntax or feeding User Review. Validate stable actor ID, login, type, and exact repository/Issue/comment origin against GitHub direct/list/direct reads. Resolve the repository Owner from trusted repository metadata; for other human accounts use the repository collaborator-permission endpoint and accept only current `write`, `maintain`, or `admin`. `author_association` alone is not sufficient.

Bot/App control records need a separate explicit allowlist and verifiable App/installation identity plus effective repository permissions; no default Bot trust is granted. Reuse verified permission results within a single gate evaluation without extending trust across executions or after permission changes.

Apply the verified-role filter to the currently selected ADC pointer and its publication/ADC carriers, newly consumed typed workflow records, and feedback that can change or block User Review. A proven outsider's valid-looking or malformed sentinel/comment is skipped *before* parsing its control schema; the most recent eligible pointer remains authoritative. A malformed carrier from an eligible publisher, identity disagreement, revoked/unknown required permission, or unavailable authorization API is not silently downgraded to harmless discussion: a dependent gate fails closed with no mutation.

Do not scan unrelated superseded ADC bodies merely to revalidate author roles; immutable historical records and existing generation/binding/epoch compatibility rules are not rewritten. Owner-only approval and exact chat provenance still use their dedicated stronger verifier.

A feedback snapshot may retain outsider discussion for display and audit but must label it non-authoritative and exclude it from P-ASES blocker, approval, and transition calculations. A verified external/nonparticipant's PR conversation or review thread cannot cause P-ASES `CHANGES_REQUESTED` or a mandatory P-ASES question blocker; native GitHub branch policy or review-thread merge restrictions remain a separate boundary, not something P-ASES bypasses.

<a id="des-wf-005"></a>
<a id="des-wf-005-authorization-boundary-and-pr-handoff"></a>
<a id="7-des-wf-005-authorization-boundary-and-pr-handoff"></a>
## 8 DES-WF-005 Authorization boundary and PR handoff

The approved Issue contract is the authority for routine work through a review-ready PR. The implementation Skill retains ownership after local verification and invokes the delivery Skill for PR establishment and gates. A separate decision is reserved for material scope/architecture changes, ADC supersession, ambiguous ownership/base, destructive Git operations, merge/release, permission escalation, unrelated GitHub mutation, or an explicit request to stop.

A missing PR is an implementation blocker, not a reason to return a “next step.” Pending CI leaves the PR in place and reports blocked delivery. For ordinary Issues, `owner_authorization.py::ordinary_merge_details` binds the Issue-local PR_MERGE plan to one open non-draft same-repository PR, full HEAD, standalone `Closes #N` body, and body/title digests. The exact owner decision is published and verified against that Issue's own append-only history.

`cli._owner_merge_gate` re-evaluates the final delivery gates for the current target Issue/HEAD before one merge attempt. An ADC approval cannot imply PR_MERGE. A User Review approval covers the merge only under [REQ-APR-003](../specs/runtime-spec.md#req-apr-003). Ruleset/Admin operations remain distinct. The special routes of Issues #57 and #63 work only in the production repository ([DES-E2E-001](#des-e2e-001)).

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

`runtime/p_ases/gate_policy.py` owns a versioned gate decision alongside, not inside, `delivery.evaluate_readiness`. A `PASES_GATE_SELECTION_V1` Issue comment pins the selection. An Issue with a valid record keeps the Activation that the record names. Another Issue uses the newest verified Activation that became effective before the creation of the Issue. Without one, no gate is selected.

Only the closed Issues #26 to #32 in `puchinya/ai-agent-workflow` select `bootstrap-legacy-v1`; repository identity comparisons are case-insensitive. `delivery bootstrap-check` produced the results of this cohort. Its records stay readable, and no new operation uses them.

For legacy Issue-body ADC pointers, retain the original `## Agent Development Contract` block as the first journal record's predecessor anchor (or record `none` when absent); do not edit or delete the old anchor during migration.

`gate_policy.py` also reads the `PASES_ACTIVATION_V1` records of the migration parent #26 as history. It treats the V1 integration comment only as an envelope that names the typed Verification and Acceptance V2 comments. It verifies their complete direct/list/direct comment identities, reconstructs both referenced Actions runs through `parent_gate.py` on the Activation commit SHA and approved parent ADC, checks App ID 15368 and the fixed job/step/check sets, and verifies all six actual child merge SHAs are in that commit.

These comments must be unique and unedited (`created_at == updated_at`), attached to Issue #26, and authored by the repository owner's stable GitHub User identity. Identity equality includes ID, case-normalized login, type, body, timestamps, and canonical URLs while ignoring avatar/profile presentation fields. Every API error, deletion, duplicate, identity mismatch, or direct/list/direct change blocks.

<a id="des-wf-006"></a>
<a id="10-des-wf-006-human-review-and-final-delivery"></a>
<a id="des-wf-006-human-review-and-final-delivery"></a>
## 11 DES-WF-006 Human review and final delivery

For ordinary single/child Issues, new Readiness PASS is limited to `phase:verification`. Recalculation in `phase:user-review` is accepted only for a result whose exact subject and Readiness SHA match the immutable existing session. Before Readiness PASS or the first User Review session/snapshot/result write, the runtime validates the Issue kind, one `phase:*`, and no `attention:*`; malformed, unknown, or multiple attention labels fail closed. Attention observed at a gate blocks Readiness PASS and subsequent User Review evidence writes without clearing the label.

If attention appears after session creation, retain the session and stop before snapshot/result or Phase writes. User Review also validates the allowed Phase transition before creating local state: verification may create one session, user-review may resume only that exact session, and other phases fail closed. `sync` recovers a session in verification after interruption and preserves its original timestamp.

Immediately before the Phase update the runtime re-reads kind, phase, and attention; after a lost write response it confirms the complete intended label state and does not repeat a confirmed write. PENDING remains exit code 2; a host calls it `WAITING_USER_REVIEW_DECISION` only after verifying session, complete snapshot, and the GitHub `phase:user-review` label. CHANGES_REQUESTED advances to execution, and a separately triaged scope change advances to requirements. `issue advance` has no backward edge from verification. Only the explicit routes of [REQ-WF-001](../specs/workflow-spec.md#req-wf-001) leave it backward.

user_review.py owns the subject-bound human decision, immutable session start, and feedback snapshots. A child session binds the current ADC, PR HEAD, plan, and Readiness digest; older approvals and change requests cannot satisfy a newly started session. After an Independent Review PASS and all current Phase, Binding, Verification, Acceptance, Self-Audit, and Required CI evidence pass, the host runs `delivery readiness`; a PASS automatically starts `user-review start`.

No extra confirmation is needed to start this session, but the user's explicit exact-subject decision is still required to complete it. ChatGPT may be the Owner-selected User Review method for code review; this satisfies the method choice without demanding a duplicate code review, but the chat review alone is not the formal User Review approval record. Ordinary comments from verified workflow participants are questions; nonparticipant comments are visible nonblocking discussion.

The only comment-driven execution transition is the exact whole-body P-ASES-DECISION / P-ASES-HEAD pair from the authenticated human; inline comments must name their GitHub commit ID. `github.py` is the GitHub API boundary and uses only `gh`, paginating feedback and GraphQL review-thread state. Review history retains immutable snapshots and deletion tombstones. Review evaluation derives the owner from the trusted repository identity, PR author from the current PR, and read verifier from its authenticated GitHub client; the verifier may differ from the owner and never becomes approval evidence.

External reviewers can use native formal review. For a self-authored `solo_owner` PR, an ordinary Issue uses the V4 carrier with `operator_reported_cli_v1` ([DES-OAC-001](#des-oac-001)). V1 relay, V2 local-TTY, and V3 `chat_confirmed_gh_v1` records remain read-compatible. The record enters the complete feedback/thread evaluator; Final Delivery re-reads the carrier and snapshot. Formal self-approval remains invalid.

`integration.py` owns the parent child set, native dependency DAG, merged PR/Issue readback, main ancestry, and typed Integration Verification/Acceptance evidence. The current code is fixed to the closed parent Issue #26; [#146](https://github.com/puchinya/ai-agent-workflow/issues/146) decides the support of other parents.

`parent_gate.py` owns shared reconstruction of the evidence bundles of Issue #26 from GitHub Actions run, job, step, and Check Run APIs. The Issue comments are discoverable pointers and cannot prove execution on their own. The proof stays outside the named commit, while deletion or edit of a comment fails closed. The reader rejects caller-supplied PASS JSON even when all supplied artifact hashes match.

When it validates an issued parent Activation, `parent_gate.py` uses the exact run ID/attempt embedded in the referenced V2 evidence comment and the attempt-specific GitHub Actions run/jobs APIs; it verifies that attempt's workflow, event, branch, repository, SHA, jobs, steps, and Check Runs without comparing it to the latest attempt. If the historical attempt cannot be fetched or any API provenance is incomplete, it blocks with no comment/cache fallback.

Each Activation read emits a debug diagnostic with the GitHub API request count and cumulative client-observed latency; these metrics do not affect or skip evidence checks. The Issue evidence comment remains editable/deletable GitHub storage: exact comment ID/body/actor/repository/subject are double-read, detected mutation blocks, and no intrinsic immutability is claimed.

Parent User Review binds the ADC, the child merge pairs, and the Integration result digest; approval never activates, closes, or merges the parent.

The CLI performs phase transitions only after re-reading the Issue and confirming its current labels. An in-scope request returns the same Issue to execution; an explicitly triaged new scope returns it to requirements. `delivery finalize` never merges. For `Closes #N` it reads only. For `Refs #N` it can close the Issue one time.

<a id="issue-79-design-decisions-and-ownership"></a>
<a id="verification-rework-and-merge-decisions"></a>
## 12 Verification rework and merge decisions

<a id="des-f01-110"></a>
<a id="des-f01-110-issue-71-main-integration-gate-flow"></a>
<a id="614-des-f01-110-issue-71-main-integration-gate-flow"></a>
<a id="des-f01-110-main-integration-gate-flow"></a>
### 12.1 DES-F01-110 Main integration gate flow

The execution epoch keeps its frozen origin A while each authorized integration edge advances the PR's effective base. The first edge is validated from the existing PRBinding V4 to a new V6; a later edge is V6→V6 and names its exact predecessor proof. Canonical bytes of the other PRBinding versions remain unchanged, and main-integration evidence remains separate from Activation current-base proof. Each operation writes one Evidence V2 comment, PRBinding V6, then WorkCheckpoint V3, with exact readback between writes.

Every consumer uses the same current resolver for the latest proof while historical edges are checked only against their immutable references. Verification and later gates bind the latest proof digest. Path sets and digests derive from the exact current marker and Git facts; runtime does not pin final path counts. The operation does not change Phase or grant merge, Ruleset, Admin, Activation, or Issue-close authority.

<a id="des-f79-001"></a>
<a id="des-f79-001-dedicated-rework-transition"></a>
<a id="121-des-f79-001-dedicated-rework-transition"></a>
### 12.2 DES-F79-001 Dedicated rework transition
`verification_rework.verification_rework` owns the only typed backwards label replacement. The pure Phase graph remains conservative, and `phase_restart` continues to own the unrelated ADC-authorized execution-to-requirements path.

<a id="des-f79-002"></a>
<a id="des-f79-002-trusted-journal-and-recovery"></a>
<a id="122-des-f79-002-trusted-journal-and-recovery"></a>
### 12.3 DES-F79-002 Trusted journal and recovery
`read_rework_history` filters Issue comments by stable GitHub OWNER/COLLABORATOR author associations before treating markers as records; the current caller identity does not erase past executor history. Interrupted Intent recovery by an authorized successor records the successor's actual Applied author without rewriting the predecessor's Intent. Accepted entries require exact direct/list/direct readback and predecessor SHA. A pending Intent cannot be replaced; after an uncertain PUT the writer reads labels once, and only the identical after-state permits Applied recovery with no second PUT.

<a id="des-f79-003"></a>
<a id="des-f79-003-head-and-generation-gate"></a>
<a id="123-des-f79-003-head-and-generation-gate"></a>
### 12.4 DES-F79-003 Head and generation gate
`require_rework_progress`, invoked by ordinary execution-to-verification `advance`, rejects a pending current-ADC Intent and enforces descendant HEAD progress since the latest Applied. Every new HEAD must rebuild all mandatory checks and the native independent review. A generation has a maximum of three completed corrections.

<a id="des-f79-004"></a>
<a id="des-f79-004-review-classification-compatibility"></a>
<a id="124-des-f79-004-review-classification-compatibility"></a>
### 12.5 DES-F79-004 Review classification compatibility
Only V3 `ReviewFindingV3` accepts category D; it may not set `blocks_readiness`. A and B remain blocking and C is explicitly triaged. When all V3 units PASS and there are no blocking findings, a non-PASS verdict is invalid evidence (not a reason to block on D); the child must provide a consistent artifact. V1/V2 schema and serializer behavior are unchanged.

<a id="des-f79-005"></a>
<a id="des-f79-005-session-boundary"></a>
<a id="125-des-f79-005-session-boundary"></a>
### 12.6 DES-F79-005 Session boundary
The local immutable User Review session and canonical authenticated owner decision carriers block the verification correction; untrusted third-party reserved-marker text has no authority. Post-start edits remain governed by the separate CHANGES_REQUESTED path, never by an ordinary continuation or merged approval.

<a id="des-f79-006"></a>
<a id="des-f79-006-exact-merge-approval"></a>
<a id="126-des-f79-006-exact-merge-approval"></a>
### 12.7 DES-F79-006 Exact merge approval
`ordinary_merge_details` captures the PR's target base ref/SHA, method `merge`, head, closure association, title/body digests, and complete PR commit-list digest. The normal path requires the repository default branch; it validates every PR-title/commit closer against its sole Issue and checks GitHub's computed closing set plus target cross-references at planning and again before merge. Mismatched or unavailable closure evidence blocks rather than selecting another issue. Post-merge readback requires that Issue to be CLOSED, otherwise completion is blocked pending read-only recovery.

At plan creation `_owner_merge_gate` must pass Final Delivery and freeze its result and subject hashes. Authorization stays Issue-local. Machine PR_MERGE decisions are filtered from User Review feedback only after verified immutable owner decision history readback, while genuine feedback still invalidates a stale approval; before the one merge call the same gate, head and base are rechecked, with no blind retry on an uncertain response.

<a id="des-f79-007"></a>
<a id="des-f79-007-stable-document-and-package-boundary"></a>
<a id="127-des-f79-007-stable-document-and-package-boundary"></a>
### 12.8 DES-F79-007 Stable document and package boundary
`runtime/p_ases` owns authority; Skills orchestrate; three `dist/` packages are generated and checked. No new process engine, historical metadata rewrite or Activation dependency is introduced.

<a id="issue-81-standard-host-owner-authorization-design"></a>
<a id="owner-authorization-in-standard-hosts"></a>
## 13 Owner authorization in standard hosts

Owning Issue: [Issue #81](https://github.com/puchinya/ai-agent-workflow/issues/81)
Normative behavior: [Workflow specification, section 11](../specs/workflow-spec.md#owner-authorization-in-standard-hosts)
Runtime ownership: [Runtime design](runtime-design.md#issue-81-standard-host-owner-authorization-runtime)
Requirement traceability: REQ-OAC-001 and REQ-OAC-002 map to DES-OAC-001.

<a id="des-oac-001"></a>
<a id="des-oac-001-host-mediated-explicit-authorization"></a>
### 13.1 DES-OAC-001 Host-mediated explicit authorization

The standard-host Skill owns the interaction boundary. It shows the unchanged request of the plan, then waits for a direct and explicit owner response to that exact subject in the same conversation. On Claude Code the response is a button of the question dialog ([DES-APR-004](runtime-design.md#des-apr-004)). Only the agent that observed that response invokes the one-shot commit command. Host hooks record the presentation and the reply locally, and the command requires this record ([DES-GRD-001](runtime-design.md#des-grd-001)).

The CLI receives the canonical plan and operation subject files; it does not receive a chat transcript or a claimed role, source, or conversation identifier. Its decision carrier therefore records `operator_reported_cli_v1`, not host attestation. The Skill and both host adapters must state this limit and must not treat assistant output, a vague continuation, a file, or an external comment as approval.

The same interaction is available through the canonical Skills for Codex and Claude Code. Host packaging remains adapter-specific, but the scope shown to the owner and the CLI operation are the same. No additional server, resident host process, custom integration, owner TTY, manual GitHub comment, or user-entered SHA is introduced. Real-host behavior is measured independently per host and is not inferred from a mocked CLI test.

<a id="des-oac-005"></a>
<a id="des-oac-005-user-review-rework-orchestration"></a>
### 13.2 DES-OAC-005 User Review rework orchestration

`USER_REVIEW_REWORK` is a host mediated operator decision with a frozen exact plan. The plan captures the old User Review session and Readiness, the session ADC and PR HEAD, the current approved ADC pointer, current source HEAD, full pre-decision feedback digest, remediation target list, and scope digest. Remediation targets are restricted to owner-authored feedback created or last edited after the immutable session began; older comments remain bound as history, and an empty selection blocks planning. When the session already has an approval, the start is the creation time of that approval.

The standard Codex host presents those values and waits for a direct user approval before the one-shot V5 decision write. V5 records only `CHANGES_REQUESTED`; it is not User Review approval, merge authority, or general permission to change scope.

The host then runs `user-review sync` or `status` against the same session, Readiness, feedback snapshot, plan, and PR HEAD. The runtime reads the complete owner carrier history through one validator and all feedback surfaces. It permits a V5 as the first decision of the session or directly after a same-session V2/V3/V4 approval with identical repository/Issue/PR/owner/Readiness/ADC/HEAD subjects. It also permits an authorized V4 reconfirmation of an approval ([REQ-URR-001](../specs/runtime-spec.md#req-urr-001)).

Other pairs block. A valid current-session history without a carrier evaluates to `PENDING` when all other checks pass. V5 never becomes approval.

Edited/deleted feedback, subject drift, unresolved threads, incomplete reads, or new scope remain `BLOCKED`. Approval writers, resume, and Final Delivery still require the exact current-session V1–V4 approval. Only a fully matching V5 result permits the existing `user-review` to `execution` phase transition. All current-HEAD delivery gates are rebuilt after the resulting commit.

<a id="issue-86-successor-phase-receipt-lifecycle"></a>
<a id="successor-adc-phase-receipt-lifecycle"></a>
## 14 Successor ADC Phase receipt lifecycle

Owning Issue: [Issue #86](https://github.com/puchinya/ai-agent-workflow/issues/86)
Normative requirements: [REQ-F01-202](../specs/workflow-spec.md#req-f01-202), [REQ-RT-014](../specs/runtime-spec.md#req-rt-014)

The implementation ledger separates immutable ADC policy from concrete path additions. Before editing a path outside the ADC's exact initial set, the host prepares an append-only scope plan for that exact ADC generation, binding, branch, and basis HEAD. After commit, finalize proves the exact diff and appends the applied record. Verification, phase:verification, and Readiness consume only complete verified records; planned-only paths do not authorize changes.

A record can never change the requirement set, acceptance thresholds, security boundary, compatibility, non-goals, or protected exclusions.

Phase receipt recovery first proves historical progress from the newest valid predecessor generation, then appends current-subject receipts with exact HEAD and per-edge scope digest. A source or relevant record change creates a new receipt subject and invalidates only intersecting evidence. Old and partial receipts remain unchanged, exact retries do not write, and the Issue Phase label never moves backward.

Runtime design: [DES-F01-132](runtime-design.md#des-f01-132)

<a id="des-f01-132"></a>
<a id="successor-receipt-sequence"></a>
### 14.1 Successor receipt sequence

- Implementation modules for REQ-F01-202: `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/cli.py`.
- Implementation modules for REQ-RT-014: `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/cli.py`.

An ADC successor changes the subject of Phase receipts but does not undo a Phase the Issue has already reached. The runtime first verifies that the current ADC is approved and that the frozen Binding has appended that generation without changing its original base, branch, worktree, or initial HEAD. It then searches the verified pointer history backwards for the newest earlier generation with a complete valid receipt chain through the live Phase. Any intermediate generation with no chain is skipped; malformed, duplicated, edited, deleted, or conflicting history stops the operation.

The prior chain proves historical progress only. The runtime derives all completed edges for the current generation, binds each to its exact ADC comment/SHA, current Phase generation when present, and exact committed source SHA, then appends missing receipts in order. It leaves Phase labels and all previous comment bytes untouched. An exact retry is read-only; after a verified partial append, retry writes only the missing suffix. Normal issue advance still owns every label transition and requires the new current-generation receipt for its next edge.

<a id="issue-85-portable-exception-and-consumer-acceptance"></a>
<a id="portable-exceptions-and-consumer-acceptance"></a>
## 15 Portable exceptions and consumer acceptance

<a id="des-e2e-001"></a>
<a id="des-e2e-001-isolated-consumer-scenario"></a>
### 15.1 DES-E2E-001 Isolated consumer scenario

- Implementation modules for REQ-E2E-001: `runtime/p_ases/cli.py`; `runtime/p_ases/delivery.py`; `runtime/p_ases/owner_recovery.py`.

The Ruleset-skip V3 setup may use an explicit solo-owner review selection bound to the exact PR_MERGE plan. The CLI records the risk in the plan and uses the existing owner decision. Consumer Activation verifies that decision and the exact merge parents on readback. The normal independent-review route remains the default. The acceptance fixture is an isolated consumer/test repository with at least two ordinary Issue/PR pairs.

The scenario runner records each pair's repository ID, Issue and PR identities, approved ADC bytes, base/branch/HEAD, plan/decision digests, and remote readbacks in a canonical status artifact. It exercises ordinary Recovery, valid-pointer ADC comment repair, damaged-pointer rejection and separately authorized append-only repair, exception continuation, both completion outcomes, and ordinary Delivery. Destructive operations use disposable test data; each Activation setup/update and each exception merge/close is separately authorized for the exact plan and subject.

For a confirmed Ruleset policy-access failure, setup returns a question and persists the existing subject-bound checkpoint. A rejected Ruleset write is observed at the authenticated client boundary and requires an unchanged exact plan on readback. The host resumes with `--skip-ruleset` only after the user selects skip. Setup rechecks the checkpoint and live access failure or the unchanged plan before creating a V3 setup PR. The merged PR, trusted checks, the independent approval or the selected solo-owner review, and the authenticated merger authorize a V3 record with a skip reason and no managed-policy identifiers.

A consumer with `solo_owner` uses this V3 route, because the administrator session opens only for the production repository. V3 takes effect at record creation time. V1 and V2 history retain their original representations and validation.

`cli._solo_owner_identity` serves production and consumer Issues. For a consumer it resolves the Issue's Gate Selection to its exact Activation record and requires that record to select `solo_owner`; the live metadata, PR and profile checks are shared with production. The feedback reader resolves the same live owner, and `owner_authorization._read_history` verifies published owner decisions under that verified consumer identity. Ordinary and deferred merge metadata readers bind the same verified identity before an exact merge plan is built.

`_production_legacy_target` confines the historical Issue #57 and #63 routes to the production repository. `_merge_readback` checks the closed Issue against the repository bound by the approved plan. The V4 User Review carrier still rejects Issue numbers 57 and 63 in every repository, so a consumer Issue with either number remains blocked at approval.

Codex and Claude Code run the same normal Issue path from the canonical Skills. Each host reaches a fresh current-head Verification, Acceptance, Independent Review, Readiness, and exact PENDING User Review snapshot. Host provenance is recorded per run; one host's result cannot stand in for the other. The run never writes production Activation/Ruleset policy, attaches evidence to a closed historical Issue, or changes ordinary quality gates.

<a id="des-e2e-002"></a>
<a id="des-e2e-002-host-instruction-parity"></a>
### 15.2 DES-E2E-002 Host instruction parity

- Implementation modules for REQ-E2E-001: `runtime/p_ases/cli.py`; `runtime/p_ases/delivery.py`; `runtime/p_ases/owner_recovery.py`.

work-execution presents ordinary Retry, ordinary Recovery, exception continuation, and both completion plans with the exact gates, risk, paths, limit, and subject. It waits for the exact Owner response before calling the existing authorization flow; vague language and a previously approved plan do not authorize a changed subject. delivery-control keeps merge and Issue close as separate plan/decision/readback sequences and returns to normal gates after continuation. A no-merge completion records disposition and cannot report delivery.

Each host package carries its own adapter text and canonical Skills, generated by python tools/build_dist.py; package validation checks that none of the host copies silently broadens authority.

<a id="issue-61-issues-without-labels-design"></a>
<a id="issues-without-labels"></a>
## 16 Issues without labels

<a id="des-kind-001"></a>
<a id="des-kind-001-one-resolver-for-the-issue-kind"></a>
### 16.1 DES-KIND-001 One resolver for the Issue kind

- Implementation modules for REQ-KIND-001: `runtime/p_ases/phases.py`; `runtime/p_ases/github_snapshot.py`; `runtime/p_ases/issue_graph.py`.

`phases.resolve_issue_kind` is a pure function over one Issue row in the REST shape. It reads `parent_issue_url` and `sub_issues_summary.total`. GitHub omits `parent_issue_url` when an Issue has no parent, but it always sends `sub_issues_summary`. Therefore a missing summary means that the relation data is missing, and the function raises an error. The parent URL must name an Issue in the repository of the Issue.

Every other module passes the row that it already read. No module derives a kind from a label. The combined read of `github_snapshot.py` asks for `parent` and `subIssuesSummary` and converts them to the two REST fields. An Issue without a parent reports `parent_issue_url` as absent, so that the value needs no REST read.

`issue split` creates a child first and links it to the parent later. The body of the child contains the `PASES_CHILD_V1` marker. A row with this marker outside a code fence and without a parent is a child whose link is missing, and the function raises an error.

An additional request for the parent of an Issue was rejected. It adds a read to every command and needs its own rule for a 404 response.

<a id="des-kind-002"></a>
<a id="des-kind-002-labels-as-an-optional-assertion"></a>
### 16.2 DES-KIND-002 Labels as an optional assertion

- Implementation modules for REQ-KIND-002: `runtime/p_ases/phases.py`; `runtime/p_ases/cli.py`; `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/phase_restart.py`; `runtime/p_ases/phase_rework_lifecycle.py`; `runtime/p_ases/epoch_lifecycle.py`; `runtime/p_ases/current_epoch.py`; `runtime/p_ases/verification_rework.py`; `runtime/p_ases/main_integration.py`; `runtime/p_ases/owner_recovery.py`; `runtime/p_ases/issue_graph.py`.

The resolver compares the `kind:*` labels of the row with its result, so no caller can forget this check. `--kind` is compared with the result in the same way.

The records of a restart, a rework, an epoch reset, and a ready refresh contain complete label lists. Their validators accept no kind label or one valid kind label. The kind of the Issue is still recorded in the existing `issue_kind` field where the schema has one. A live label set must equal the recorded one, as before.

A phase write keeps every label except `phase:*` and `attention:*`. The Issue is resolved again directly before the write and in the readback, so a relation that changes in between stops the command.

<a id="des-kind-003"></a>
<a id="des-kind-003-missing-phase-label"></a>
### 16.3 DES-KIND-003 Missing phase label

- Implementation modules for REQ-KIND-003: `runtime/p_ases/phases.py`; `runtime/p_ases/cli.py`; `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/next_action.py`.

`phases.current_phase` returns `requirements` for a label list without a `phase:*` label. `phases.parse_phase_labels` stays strict. Validators of records, readbacks after a write, and commands for a later phase use the strict function.

A receipt is published before the transition that it permits. A receipt that leaves `requirements` is therefore normal for an Issue without a label and does not show progress. `phase_evidence.require_unstarted_issue` reads all comment pages in the same way as the ADC verification, so a check of an Issue with fewer than 100 comments sends no additional request. When the number of comments is a multiple of 100, the last page is full and cannot show a comment that arrived after the Issue was read. The function then reads the complete list with its next page.

It accepts the record types from before the first transition, the owner decisions `ADC_APPROVE`, `ADC_SUPERSEDE`, and `ADC_POINTER_REPAIR`, and receipts whose source is `requirements`. Every other comment that begins with a P-ASES marker stops the command. This is a list of accepted types, so a new record type stops the command until someone adds it.

When only a receipt that leaves `requirements` exists, a removed label cannot be told apart from a first transition. For a receipt to `specification` or `design`, the next `issue advance` sets the phase that the Issue was in, and the next receipt ends this state. No receipt follows a transition to `ready`. A receipt to `ready` is therefore accepted only while its `commit_sha40` is the current branch HEAD. The first commit after it makes the missing label an error.

One limit remains. An Issue that skipped `specification` and `design`, has no commit after its receipt to `ready`, and has no other P-ASES record looks unstarted when its label is removed. It can then repeat its transitions from `ready`. The records on the Issue do not contain the difference. A published Verification or Acceptance result ends this state. `delivery next` compares the receipt with the HEAD of the local checkout, so its result is correct only on the branch of the Issue. The commands that write also verify the branch.

If a commit is added between the receipt and its transition, the user must add `phase:requirements` before the next receipt.

The check does not read the author of a comment. A comment from another person can only stop the command, and the `phase:*` label ends that state.

<a id="des-kind-004"></a>
<a id="des-kind-004-ordinary-target-without-labels"></a>
### 16.4 DES-KIND-004 Ordinary target without labels

- Implementation modules for REQ-KIND-004: `runtime/p_ases/adc.py`; `runtime/p_ases/cli.py`; `runtime/p_ases/owner_consent.py`; `runtime/p_ases/owner_authorization.py`.

`adc.is_ordinary_issue_target` uses the resolver. It is true for a single or child Issue, false for a parent Issue and for the special routes, and it raises an error when the kind cannot be decided. The former predicate was false for an Issue without a kind label, and a caller could read this as "no owner decision needed". An error leaves no such result.
