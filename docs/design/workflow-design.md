<!-- agent-doc-type: design -->
<!-- agent-doc-schema: 2 -->
# Portable Workflow Design

- Status: Issue #63 is OPEN at `phase:requirements`. Current approved ADC comment #6471580482 has SHA-256 `22ec1585a11d9a791eaf9b0e89baf604775e5168b3f5844a290485a7aab5d218`; its Phase V2 Intent/Applied pair is #6472026312/#6472411402. The V3 recovery generations remain #6469356263/#6469538910 and #6469619562/#6470070164. PR #64 HEAD immediately before this documentation update was `5d1267f1ba436d3681ea261372aca6ea084a757e`; it had no current-head Independent Review V2, Readiness PASS, or User Review record. These changes require fresh exact-HEAD evidence.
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
- [6 DES-WF-003 Workspace execution flow](#6-des-wf-003-workspace-execution-flow)
- [7 DES-WF-004 Failure handling](#7-des-wf-004-failure-handling)
- [8 DES-WF-005 Authorization boundary and PR handoff](#8-des-wf-005-authorization-boundary-and-pr-handoff)
- [9 Alternatives considered](#9-alternatives-considered)
- [10 Migration gate routing](#10-migration-gate-routing)
- [11 DES-WF-006 Human review and final delivery](#11-des-wf-006-human-review-and-final-delivery)
- [12 Issue #79 — design decisions and ownership](#12-issue-79-design-decisions-and-ownership)
  - [12.1 DES-F79-001 Dedicated rework transition](#121-des-f79-001-dedicated-rework-transition)
  - [12.2 DES-F79-002 Trusted journal and recovery](#122-des-f79-002-trusted-journal-and-recovery)
  - [12.3 DES-F79-003 Head and generation gate](#123-des-f79-003-head-and-generation-gate)
  - [12.4 DES-F79-004 Review classification compatibility](#124-des-f79-004-review-classification-compatibility)
  - [12.5 DES-F79-005 Session boundary](#125-des-f79-005-session-boundary)
  - [12.6 DES-F79-006 Exact merge approval](#126-des-f79-006-exact-merge-approval)
  - [12.7 DES-F79-007 Stable document and package boundary](#127-des-f79-007-stable-document-and-package-boundary)
- [13 Issue #81 — standard-host Owner authorization](#13-issue-81-standard-host-owner-authorization)
  - [13.1 DES-OAC-001 Host-mediated explicit authorization](#131-des-oac-001-host-mediated-explicit-authorization)
  - [13.2 DES-OAC-005 User Review rework orchestration](#132-des-oac-005-user-review-rework-orchestration)
  - [13.3 Self-host bootstrap sequencing](#133-self-host-bootstrap-sequencing)
  - [13.4 Issue #81 recovery sequence](#134-issue-81-recovery-sequence)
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
- [DES-WF-003](#des-wf-003) — 6 DES-WF-003 Workspace execution flow
- [DES-WF-004](#des-wf-004) — 7 DES-WF-004 Failure handling
- [DES-WF-005](#des-wf-005) — 8 DES-WF-005 Authorization boundary and PR handoff
- [DES-WF-006](#des-wf-006) — 11 DES-WF-006 Human review and final delivery
- [DES-F79-001](#des-f79-001) — 12.1 DES-F79-001 Dedicated rework transition
- [DES-F79-002](#des-f79-002) — 12.2 DES-F79-002 Trusted journal and recovery
- [DES-F79-003](#des-f79-003) — 12.3 DES-F79-003 Head and generation gate
- [DES-F79-004](#des-f79-004) — 12.4 DES-F79-004 Review classification compatibility
- [DES-F79-005](#des-f79-005) — 12.5 DES-F79-005 Session boundary
- [DES-F79-006](#des-f79-006) — 12.6 DES-F79-006 Exact merge approval
- [DES-F79-007](#des-f79-007) — 12.7 DES-F79-007 Stable document and package boundary
- [DES-OAC-001](#des-oac-001) — 13.1 DES-OAC-001 Host-mediated explicit authorization
- [DES-OAC-005](#des-oac-005) — 13.2 DES-OAC-005 User Review rework orchestration
<!-- heading-map:end -->


<a id="context-and-goals"></a>
## 1 Context and goals

The workflow must feel consistent in three agent hosts while respecting each host's plugin format. The source remains repository-owned Markdown, standards, and a standard-library Python CLI. Host packages are deterministic projections of that source, not separate authoring trees.

Goals are explicit Issue authority, progressive context loading, reliable local verification, exact-byte records, independent review evidence, and reproducible delivery gates. The current product exposes 16 Skills and the `python -m p_ases` namespace CLI; no remote service or persistent runtime process is introduced.

Legacy design note: detailed procedures below that still mention the former flat CLI or ten-Skill execution sequence are historical Agent Workflow behavior. The current interface and Skill inventory are defined by `python -m p_ases --help`, the README, and `workflow/skills/`.

<a id="requirements-traceability"></a>
## 2 Requirements traceability

| Requirement | Design consequence |
|---|---|
| One semantic owner per rule | Workflow phase policy lives in this specification; CLI data and failure semantics live in the [Runtime specification](../specs/runtime-spec.md). |
| Sixteen host-portable Skills | The exact canonical inventory lives under `workflow/skills/`; the distribution builder copies it unchanged. |
| Compact context routing | The runtime emits validated paths and identifiers rather than document contents. |
| Review is evidence, not approval | Self-review and independent-review records bind claims to contract units, checklist, and exact PR HEAD. The host must spawn and join a fresh native child even when optional host IDs are unavailable; those IDs affect recorded confidence, not whether the review runs. Runtime context-ID validation does not authenticate the host session. |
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
4. Contract, receipt, QA, and review payloads are validated locally before GitHub mutations. New contract input with a recognizable legacy Reviewer Checklist H2 is structurally normalized before its exact payload SHA is computed; item text/order and bytes outside the checklist remain unchanged, and ambiguous prose fails closed. Historical approved bytes remain readable and restorable unchanged. Final Verification requires a clean worktree and exact local/PR HEAD equality, then publishes only command identities and hashes. Self-review binds the named approved contract ID and verified SHA, derives exact-byte section identities, and keeps contract conformance separate from checklist review. QA remains a separate HEAD/contract-bound result. A dedicated fresh host-native subagent authors Independent Review after reading the exact subject, complete approved Contract, checklist, full diff, and tests. The host owns spawn/join/cancel and provenance; the runtime does not spawn agent binaries or treat distinct context IDs as proof of host identity. The parent ingests the child's unedited result through the existing audit route. Each immutable comment is read back by exact ID before its pointer is changed; a failed readback or changed state leaves orphan evidence.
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

Issue #63 delivery runs in two stages: implementation; exact successor ADC publication and new-generation Phase receipts; PR #64's current-HEAD CI, independent review, User Review, ordinary Final Delivery and separate exact-HEAD `PR_MERGE`; merge PR #64 with standalone `Refs #63` and verify Issue #63 remains OPEN; then complete Consumer Activation V2 and its separately reviewed/merged Setup PR; verify the V2 record, `created_at`, Ruleset ID and effective policy; finally close #63 once through a durable close intent and direct/list/direct Issue readback. Final Delivery's P-ASES evidence includes exact HEAD/ADC/Binding/Phase, Verification, Acceptance, Self-Audit, fresh Independent Review, User Review, trusted Required Checks, PR identity and mergeability. For `solo_owner`, the normal `PASES_FINAL_DELIVERY_V3` explicitly has no branch-policy digest; V1/V2 stored result bytes and hashes remain unchanged. Final Delivery and owner merge gates do not read Rulesets or require a managed/effective policy. GitHub enforces its native branch/merge constraints at merge time and a rejection blocks without bypass or retry. This deferred association is limited to #63; ordinary PRs keep standalone `Closes #N` and normal GitHub auto-close behavior. The shared closing-reference detector recognizes case-insensitive GitHub close/closes/closed, fix/fixes/fixed, and resolve/resolves/resolved forms with optional colons and supports both `#N` and `OWNER/REPO#N`; repository-qualified references are compared against the target repository case-insensitively. The #64 merge preflight applies this detector to PR title/body, all commits and the planned merge message, then also checks GitHub `closingIssuesReferences` and Issue cross-reference metadata. Any auto-close token/relation or incomplete read blocks; merge and merged-commit readbacks use the same detector. Activation `ACTIVE` is post-merge completion evidence and does not gate the earlier #64 merge; its `created_at` must be later than the #64 merge. PR #62 later reuses the shared branch-policy and profile APIs without changing its #60 ADC or closing association. Before User Review readiness, the host starts and joins one dedicated fresh native Independent Review subagent and obtains its actual result. The child authors the raw context artifact and the parent ingests it unchanged. The V2 review record reports `HIGH` when all spawn/session, reviewer, and implementation-binding identifiers are available and match, or `LIMITED` when any are unavailable. Missing identifiers alone do not block an actual fresh child review or Readiness. No child result, failed or unknown spawn/join, known same-context result, stale HEAD, malformed result, available mismatching binding, or blocking finding blocks. A complete current PASS set triggers one automatic User Review session start; that pending session is not an approval.

`ExecutionBinding` uses the current nine-field row, including `branch_ref`, either as a single record or inside the append-only history wrapper. The prior eight-field form is outside the supported contract and may be rejected by read/resume commands; callers must not assume compatibility, branch inference, migration, or automatic rewrite. At `ready`, a linked test source file must already exist in the branch commit, but it may be a failing scaffold awaiting implementation; the receipt binds its path and bytes without claiming a test pass. Execution may extend that source, and later verification establishes the outcome.

After `issue advance` attempts its label PUT, both a normal response and an error/lost response take the same readback path. The runtime checks Issue number, repository URL, non-PR/open identity, unchanged body and complete intended label set, including kind, phase, and attention. Ordinary Issues also revalidate the current approved ADC pointer and comment generation. Any mismatch returns `BLOCKED` and states that the PUT may already have applied; the runtime does not roll labels back or retry automatically.

The kind labels share the P-ASES color `c5def5`: `kind:single` has description `P-ASES Issue kind: single`, `kind:child` has description `P-ASES Issue kind: child`, and the existing `kind:parent` definition remains migration-owned. `issue_graph.py` owns only the two child initialization definitions: `kind:child` (`c5def5`, `P-ASES Issue kind: child`) and `phase:requirements` (`0e8a16`, `Workflow phase: requirements`). It checks repository definitions before creating a child, creates missing definitions with exact readback, then creates the child with those labels and existing `enhancement`. Existing children must already have one `kind:child`, one valid phase, and at most one attention label. Fixed legacy Bootstrap children #27–#32 are read without automatic relabeling. A create response lost after GitHub writes is recovered only when one exact child marker can be read back.

The structural Contract preflight is a separate local flow: the CLI reads the explicit source path, `contracts.py` reuses `_prepare_contract_input` and `_contract_h2_headings`, and bounded JSON reports the normalized payload identity. It neither writes a mirror nor contacts GitHub. The implementation Skill invokes it before saving or publishing new contracts created from the canonical template; legacy contract APIs and historical reads do not depend on it.

<a id="des-f01-014"></a>
### 5.7 DES-F01-014 Activation-scoped administrator session

`admin_auth.py::temporary_admin_client` defaults to `isolated-gh-device`. Each explicit Activation Admin command runs `gh auth login --hostname github.com --web --git-protocol https --insecure-storage` in its own child with a new mode-0700 `GH_CONFIG_DIR`; ambient token variables are removed from login and API child environments. A runner-managed PTY may show the device URL/code for owner browser authentication and does not require an owner-local TTY. If the runner cannot display the challenge, fail with `ADMIN_DEVICE_LOGIN_UNAVAILABLE` without fallback. PAT mode is a nonstandard explicit fallback that requires a trusted owner-local TTY. Both modes preserve normal `gh` config, and authentication is not approval.

The isolated config is deleted best-effort on exit, errors, SIGINT, and handled SIGTERM; that does not revoke the GitHub OAuth grant. The PAT override and isolated config are passed only to their scoped `gh` children. No token is written to arguments, logs, JSON, artifacts, chat, or parent `os.environ`; same-OS-user subprocesses are not a strong sandbox. Before an Admin write, the selected authenticated client verifies owner/repository IDs, owner login, `permissions.admin=true`, collaborator `admin`, and complete legacy protection, Ruleset, and effective-policy reads. A 403 is unavailable. Admin-plan writes only a local canonical blocker-free plan. Admin-apply validates the exact plan and distinct approval, then reuses the single existing Ruleset writer, durable intent, and readback.

<a id="des-f01-015"></a>
### 5.8 DES-F01-015 Chat-confirmed decisions and separated operations

`owner_consent.py` preserves V1 delegated and V2 owner-local-TTY semantics and adds V3 `chat_confirmed_gh_v1` records. V3 means operator-reported direct same-conversation user approval followed by an authenticated GitHub owner action. It does not provide an independent broker, signed chat, or cryptographic user-role provenance. `approval_scope_sha256` binds the exact presentation and is not a signature. The chat host must provide a real direct user-role event; otherwise the path blocks as `CHAT_PROVENANCE_UNAVAILABLE` and does not write. The standard route has no owner-local approval TTY, SHA retyping, GitHub UI, `--approved`, or file-based consent. CLI `owner-authorize-commit` fails closed; only the in-process chat integration passes an ephemeral typed grant to the writer.

`owner_authorization.py` builds and revalidates a canonical exact-scope plan, verifies the configured owner actor and current subject, appends once through the `GitHub` adapter, and performs complete direct/list/direct readback. V3 binds repository/Issue/operation/subject, plan and approval-scope digests, optional PR/HEAD, owner ID, channel, and predecessor. V1/V2 history remains append-only and unchanged. GitHub API reads and writes stay in `github.py` and invoke only `gh`; JSON request bodies use stdin. Repository refs and Git objects use the existing Git boundary for fetch/push/readback. No connector, SDK, direct HTTP, or UI write is accepted.

History collection recognizes owner decisions only when the body starts with the exact owner-decision HTML marker prefix, and recognizes User Review decisions from the top-level JSON `schema`. Unknown or malformed carrier-shaped records block; ordinary contract prose that mentions schema names is ignored. This keeps unrelated Issue comments out of the append-only carrier chain without weakening validation of actual records.

The four operation classes are separate: ADC_SUPERSEDE binds exact successor bytes and current approved predecessor then uses the existing ADC publisher and automatic #63 Phase Intent/Applied route; RULESET_PLAN_APPLY binds the exact plan and additionally verifies the existing exact two-line #57 approval before the single Ruleset writer; USER_REVIEW uses a dedicated V3 carrier bound to session, Readiness, ADC, HEAD, feedback and plan scope and enters the existing full evaluator; Setup PR and #64 each use independent exact-HEAD PR_MERGE decisions. The GitHub read verifier is a transport identity distinct from the pinned repository owner and PR author. It never supplies owner identity or approval authority. Final Delivery repeats User Review carrier and snapshot reads. Merge gates, durable intent and read-only recovery remain unchanged.

`phase_rebaseline.py` validates the complete approved ADC pointer chain from the pinned baseline. The original V1 Intent/Applied pair remains the historical evidence for the first physical `ready -> requirements` label update and is checked against that pair even after the current pointer advances. Both publicly published V1 payloads include `executor_user_id`; validation requires it to match the stable GitHub User author and the paired Applied author to match the Intent author. A separate backward-compatibility form may omit the optional field; that form uses the stable GitHub User author and still requires the Applied author to match the Intent author. The two exact incomplete #63 ADC edges authorized by the current ADC use V3 pairs under DES-F01-018. All ordinary later ADC generations use V2 pairs linked to the immediately preceding Applied ID and payload digest. V2 `adopt_existing_requirements` binds the current Issue body digest and complete sorted labels, requires `requirements` and `kind:single`, and never calls the label writer. Before Applied is appended, the runtime re-reads full carrier history, current Issue state, and the approved ADC generation. A partial Intent recovers only by appending its exact matching Applied record. Gaps, stale pointers, body/label drift, duplicates, or altered history block; completed generations return read-only `NOOP`.

For a new approved ADC publication, the shared `validate_approval_ready_adc` check is run from owner-plan preview, chat-confirmed commit, `publish_adc`, and direct CLI publication before the first write. It checks final title/header/status and, for a successor, exact equality between the candidate's declared predecessor Issue/comment/SHA and the currently verified approved pointer. It never rewrites bytes after approval. `parse_adc` and `verify_adc_generation` remain structural/history readers so a prior immutable approved pointer whose body contains draft-only text remains readable; draft publication is unchanged.

<a id="des-f01-018"></a>
<a id="des-f01-018-exact-phase-evidence-recovery"></a>
<a id="des-f01-016"></a>
### 5.9 DES-F01-016 Native Independent Review execution and confidence

The host owns the review lifecycle. Once the exact current subject and review inputs are ready, it starts one dedicated fresh native child, waits for that child to finish, and collects the child's own result. Missing host-reported spawn/session, reviewer, or implementation-binding identifiers do not suppress this lifecycle. The child emits `PASES_INDEPENDENT_REVIEW_CONTEXT_V2`: one evidence-backed `review_units` row for every current ADC requirement ID and Reviewer Checklist ID, plus typed finding rows with `blocks_readiness`. The host records every identifier it can supply and passes the child's result unchanged to the runtime. A complete matching identity set yields `HIGH`; missing optional identifiers yield `LIMITED` and are listed. The runtime never infers that a child ran from IDs or from an artifact alone.

The child's result must bind the current repository, Issue, PR, approved ADC, HEAD, full diff, checklist, and test evidence. Runtime compares the child-authored review-unit IDs against the exact current required set. Missing, duplicate, unknown, or failed units prevent PASS. `PASES_INDEPENDENT_REVIEW_V3` persists those unit results and C blocking flags; unresolved A/B findings block by severity, while unresolved C findings block when the child explicitly sets `blocks_readiness=true`. No child result, failed or unknown spawn/join, same-context identity, stale or malformed result, available binding mismatch, incomplete checklist, non-PASS verdict, unresolved A/B finding, or blocking C finding remains blocking. Missing IDs alone do not block a valid joined child's result. Independent Review remains a required gate before Readiness and the User Review handoff; confidence describes provenance completeness and does not replace performing the review. V1/V2 bytes and readers remain unchanged for historical inspection, but cannot satisfy current Readiness without V3 coverage. Verification, Acceptance, Self-Audit, CI, User Review, Final Delivery, and merge gates otherwise remain unchanged.

<a id="des-f01-018"></a>
### 5.10 DES-F01-018 Exact Phase evidence recovery

The V3 Phase receipt path is a one-time recovery for exactly the two approved #63 ADC edges enumerated by REQ-F01-018. V1 and V2 histories remain immutable and retain their original validation rules. Each V3 pair is chained to the immediately preceding Applied comment ID and canonical payload digest, and binds the exact predecessor/successor ADC IDs and digests, Issue body digest, complete sorted labels, operation, phases, and authenticated executor. The `execution -> requirements` edge may issue one label PUT only when the live phase is exactly `execution`; the following `requirements -> requirements` edge records the existing full label set and performs no label write. The current ADC generation and every later ordinary successor use V2. Before and after each append or label mutation, the runtime verifies exact Issue/ADC/history state. Lost responses are resolved by readback, never by replaying a confirmed label write; out-of-scope edges, gaps, mismatches, duplicates, or edits block.

<a id="des-f01-031"></a>
### 5.11 DES-F01-031 Generic ADC-authorized Phase rebaseline

The ordinary restart path is separate from `phase_rebaseline.py`'s Issue #63 flow. `issue phase-restart ISSUE` verifies the exact current approved ADC and parses one canonical `PASES_PHASE_RESTART_AUTHORIZATION_V1` block outside code fences. It accepts only an open `kind:single` or `kind:child` Issue at `phase:execution`, with a matching current ExecutionBinding generation and the exact `execution -> requirements` declaration. No Issue number, SHA, title, or prose sentence is embedded in the generic policy.

The operation serializes canonical Intent and Applied comment records. Intent is persisted and read back before the final live-state recheck. The sole full-label update is permitted only while the complete label set still matches the planned before-state. Applied is written only after exact after-state readback. Each carrier is verified by complete direct/list/direct snapshots, stable GitHub User identity, exact Issue/repository URLs, immutable created/updated timestamp, and byte-identical body. Restart history discovery retains malformed/edited reserved marker candidates even when bounded comment punctuation/whitespace edits (including separated hyphens) change their first line; ordinary prose mentions outside a header are ignored. These candidates block rather than disappear from the journal. Lost responses are reconciled by reads and cannot cause a second update. There is no atomic GitHub ETag/CAS guarantee for the label endpoint; the workflow assumes one P-ASES writer and blocks on any observed competing state.

An Applied record defines the active Phase generation for its exact ADC and Binding. Existing V1 phase decisions need no schema rewrite. While a restart Applied record is active, new phase receipts use `PASES_PHASE_DECISION_V2` and bind the Applied comment ID and exact body digest; V1 serialization stays byte-identical. The reader recognizes the reserved plain-text `PASES_PHASE_DECISION_V*` marker family, parses only canonical V1/V2 bodies, and verifies recognized history direct/list/direct against the authenticated GitHub User. A malformed edited header remains a history candidate and blocks the operation. Generation lookup compares the initial candidate IDs/bodies with the later verified history, blocking an edit or deletion between reads. With no restart marker, generation lookup parses every reserved Decision candidate before returning: malformed candidates and canonical V2 without an Applied predecessor block, while valid V1-only history preserves the pre-restart route. The current approved ADC, current Binding, and matching restart Applied record are revalidated at each later phase transition. Old decisions remain historical and cannot satisfy the restarted generation even when they name the same ADC. A completed restart replay is a NOOP only at its exact after-label snapshot or when an unbroken same-generation V2 chain explains the live labels. Each receipt in that chain is revalidated read-only against ADC-declared paths, authorized skip reasons, regular branch blobs and SHA-256 values at the receipt commit, and normal READY traceability constraints; linked documents for authorized skipped specification/design roles are fetched from that same historical commit, while executable sources are loaded only for current ADC requirement rows. Existing path, anchor, skip, allowlist, committed-blob, digest, and source checks remain authoritative; later working-tree state is not used to invent historical evidence. A later execution label also requires READY proof revalidation. For a later authorized restart, the predecessor is the newest valid Applied or Phase Decision event; a later decision therefore supersedes an older Applied event as the immediate predecessor. An incomplete restart Intent from any prior ADC generation blocks all further Phase operations. If no restart record exists for a normal execution, the ordinary ADC/Binding generation remains active. A later successor ADC requires its own authorized generation and cannot inherit the prior restart authority.

The exact approved ADC is the only authorization for a single rebaseline. Intent/Applied receipts are technical records. The typed authorization marker is one-shot, current-pointer-bound, and has a fixed transition pair and `max_applications=1`; absent, duplicate, edited, stale, malformed, or mismatched markers block before writes. Issue #63 remains routed to its specialized V1/V2/V3 implementation unchanged.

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

Issue and PR remain the user-facing identities. One implementation writer owns an execution; corrections reuse the same host workspace and binding, including its frozen base ref/SHA. On a new execution, native isolation is eligible only when the host can start the workspace at the exact selected base SHA; `auto` otherwise falls back to the current checkout and `required` blocks before edits. The host owns worktree creation, resume, access control, and cleanup. For Independent Review, the host must spawn and join a dedicated fresh native subagent and obtain its actual result. In `PASES_INDEPENDENT_REVIEW_CONTEXT_V2`, the child records `context_id`, every exact current requirement/checklist ID in `review_units`, evidence references for each unit, and typed C-finding blocking decisions. Its `provenance` string may contain compact canonical JSON for host `spawn_session_id`, `reviewer_id`, and `implementation_binding_id`. The parent checks every available identifier against host metadata and the current binding before passing the untouched artifact to `audit independent`; the CLI checks exact unit coverage and persists `PASES_INDEPENDENT_REVIEW_V3`, preserving the raw artifact digest and deriving implementation context from the binding. All available matching identifiers yield `HIGH` provenance confidence; any unavailable identifier yields `LIMITED`. Missing identifiers alone do not block a completed valid child review. The child authors its raw result; the parent does not edit findings, review units, verdict, context ID, or provenance. The runtime never shells out to another coding-agent binary, exposes a spawn API, creates raw automatic sibling worktrees, copies secrets, or routes work globally. A distinct context ID alone is not host provenance.

The host Skills and adapters own the single orchestration sequence; there is no persistent parallel phase state machine. After ADC approval/rebaseline and exact Binding, the host establishes the specification/design/Oracle artifacts and receipts, enters `ready` and `execution`, and implements at the exact current HEAD. While still in `execution`, it completes current Verification, Acceptance, Self-Audit, and a fresh Independent Review. Blocking A/B findings and reviewer-designated blocking C findings are fixed before phase advancement and require a new HEAD and new child review. Missing host identifiers lower provenance confidence but do not block an otherwise valid review. Only after every prerequisite passes does the host run `issue advance ... verification`, then `delivery readiness`, then `user-review start`. The runtime independently prevents ordinary single/child readiness PASS outside `verification`, except identical-session recomputation in `user-review`; it checks Issue phase before User Review creates local session or feedback evidence. User Review CLI kind is derived from the Issue's unique valid `kind:*` label when `--kind` is omitted; an explicit value must match, and malformed or duplicate kind labels block before writes. A matching session written before an interrupted Phase update is resumed by `sync` without changing `started_at`, followed by the ordinary Phase update/readback. `PENDING` with verified session, feedback snapshot, and `phase:user-review` is normal waiting, not failure or approval. Once `verification` is reached, the ordinary `advance` graph still has no backward edge. The separate `runtime/p_ases/verification_rework.py::verification_rework` command verifies an exact-HEAD unresolved A finding or failing Verification result, current ADC/Binding/PR and committed Phase generation, and the absence of an existing User Review session. It appends one immutable Intent, applies at most one complete-label `verification → execution` update, and appends one Applied record. Journal history is direct/list/direct verified and chained by predecessor digest; errors and ambiguous PUTs do not blindly retry. Three successful corrections per ADC generation are allowed; a subsequent `execution → verification` requires a new descendant HEAD (`require_rework_progress`). Old evidence remains historical only, and each new HEAD needs fresh QA, CI and native child review. C/D findings alone do not authorize this transition.

The one-time Issue #63 / PR #64 adoption is a separate prospective origin, not a repair of missing history. Bootstrap implementation is permitted before adoption; after the final bootstrap HEAD is pushed and exact-HEAD Required Checks pass, the host emits the full deterministic plan, obtains one V3 `EXECUTION_ADOPTION` Owner decision for that exact plan and PR HEAD, and calls the explicit apply/readback route. It records `historical_binding_provenance=UNVERIFIED`, preserves the selected base SHA separately from the observed PR start HEAD, and creates only an adopted epoch plus a physical workspace attachment and first PRBinding. The journal payload's canonical UTC `created_at` is captured before POST; GitHub's immutable carrier `created_at` and `updated_at` are separate persistence timestamps and need not be equal to the payload timestamp. An absent or invalid original tuple never becomes an ordinary `ExecutionBinding`. Before adoption, no ordinary Phase receipts, Verification, Acceptance, Self-Audit, Independent Review, Readiness, or User Review PASS may be produced. After adoption, the host resumes the usual requirements→specification→design→ready→execution lifecycle and all ordinary QA/Review/User Review gates. The exact adoption approval does not authorize User Review, Ruleset writes, Activation, or merge.

The adopted epoch is the immutable execution origin, while the latest PRBinding is the generation-specific authority. For the single adopted #63/#64 execution, a new approved ADC must first form a complete forward chain from the epoch ADC and have its own completed V2 Phase pair. A dedicated `work adoption-refresh 63` then appends one PRBinding V3 preserving adoption ID, Issue, PR, frozen base and branch while binding the current ADC and exact current PR HEAD; its V2 checkpoint retains the original epoch SHA. Before that append, normal verification blocks as `ADC_REFRESH_REQUIRED`; before the current generation's Applied receipt it blocks as `ADC_REFRESH_PENDING_PHASE_REBASELINE`. The operation revalidates the immutable remote adoption history and all local/remote ancestry immediately before its create-only append. If only the checkpoint is absent on retry, it appends that one artifact; if both records exist, it is a zero-write NOOP. `work recover` never refreshes, and `pr ensure` can only append a same-current-generation HEAD row. No generic adoption journal or V1 Binding migration is introduced.

Git cleanliness sees untracked content in the main checkout. Claude Code’s default `.claude/worktrees/` location is nested under that checkout, but host settings or `WorktreeCreate` hooks can place worktrees elsewhere. Project-owned ignore rules are therefore guidance and configuration, not runtime host-path inference or a universal preflight. This does not change host-owned worktree lifecycle or PR gates. If a local original binding is lost, an exact PR continuation by itself is not evidence for that original base, worktree, or initial HEAD. The current runtime blocks `work recover` without an authenticated binding. Only the distinct one-time Issue #63 / PR #64 adoption route above can create a prospective epoch after final-HEAD CI and a separate typed Owner decision; normal executions do not receive this exception. Durable remote anchors and workspace reattachment for ordinary new work remain a separate follow-up.

<a id="des-wf-004"></a>
<a id="des-wf-004-failure-handling"></a>
<a id="6-des-wf-004-failure-handling"></a>
## 7 DES-WF-004 Failure handling

Malformed profiles and Document impact declarations fail closed before hooks or scoped validation. Unknown selected components and invalid doc selectors never broaden scope. Host or target requirement mismatches skip commands and remain unverified. Self-review contract `fail`/`untested`, checklist `fail`, Final Verification other than PASS, QA other than PASS/N/A, independent contract units not all PASS, independent checklist `fail`, and blocking A/B/C findings block handoff. Independent D findings and checklist `untested` remain non-blocking by themselves; unresolved D cannot carry `blocks_readiness=true`. Category A must identify a current approved-ADC violation and a reachable failure, B a material unresolved ambiguity, C a new requirement, and D optional work outside current obligations. No child result, unavailable child delegation, failed or unknown spawn/join, known same-context result, stale HEAD, malformed result, available mismatching binding, or same-HEAD no-progress retry blocks as `INDEPENDENT_SUBAGENT_UNAVAILABLE` or the exact stale/failure status; missing spawn/session, reviewer, or implementation-binding identifiers alone yield `LIMITED` confidence and do not block an otherwise valid child review. No same-agent, human, or User Review fallback creates Independent Review PASS. Fixes that change HEAD require a fresh child. After Independent Review PASS, any missing/stale Phase, Binding, Verification, Acceptance, Self-Audit, or Required CI evidence blocks automatic progression. Only a complete current PASS set permits `delivery readiness`; only its PASS automatically starts `user-review start`. Starting User Review never records user approval. Legacy schema-v1 self-reviews remain diagnostic-only. GitHub ambiguity fails closed. Atomic local replacements preserve the old verified bytes on failure. Build/check mismatches identify drift without silently accepting edited generated output.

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

For ordinary single/child Issues, new Readiness PASS is limited to `phase:verification`. Recalculation in `phase:user-review` is accepted only for a result whose exact subject and Readiness SHA match the immutable existing session. Before Readiness PASS or the first User Review session/snapshot/result write, the runtime validates one exact `kind:*`, one `phase:*`, and no `attention:*`; malformed, unknown, or multiple attention labels fail closed. Attention observed at a gate blocks Readiness PASS and subsequent User Review evidence writes without clearing the label. If attention appears after session creation, retain the session and stop before snapshot/result or Phase writes. User Review also validates the allowed Phase transition before creating local state: verification may create one session, user-review may resume only that exact session, and other phases fail closed. `sync` recovers a session in verification after interruption and preserves its original timestamp. Immediately before the Phase update the runtime re-reads kind, phase, and attention; after a lost write response it confirms the complete intended label state and does not repeat a confirmed write. PENDING remains exit code 2; a host calls it `WAITING_USER_REVIEW_DECISION` only after verifying session, complete snapshot, and the GitHub `phase:user-review` label. CHANGES_REQUESTED advances to execution, and a separately triaged scope change advances to requirements. No implicit rework edge leaves verification.

user_review.py owns the subject-bound human decision, immutable session start, and feedback snapshots. A child session binds the current ADC, PR HEAD, plan, and Readiness digest; older approvals and change requests cannot satisfy a newly started session. After a fresh Independent Review PASS and all current Phase, Binding, Verification, Acceptance, Self-Audit, and Required CI evidence pass, the host runs `delivery readiness`; a PASS automatically starts `user-review start`. No extra confirmation is needed to start this session, but the user's explicit exact-subject decision is still required to complete it. ChatGPT may be the Owner-selected User Review method for code review; this satisfies the method choice without demanding a duplicate code review, but the chat review alone is not the formal User Review approval record. Ordinary comments are questions. The only comment-driven execution transition is the exact whole-body P-ASES-DECISION / P-ASES-HEAD pair from the authenticated human; inline comments must name their GitHub commit ID. `github.py` is the only network boundary and uses only `gh`, paginating feedback and GraphQL review-thread state. Review history retains immutable snapshots and deletion tombstones. Review evaluation derives the owner from pinned repository authority, PR author from the current PR, and read verifier from its authenticated GitHub client; the verifier may differ from the owner and never becomes approval evidence. External reviewers can use native formal review. For a self-authored `solo_owner` PR, V1 relay and V2 local-TTY records remain read-compatible; V3 `chat_confirmed_gh_v1` binds an operator-reported direct same-chat user approval to exact session, Readiness, ADC, HEAD, feedback, plan and scope. It is not a host signature. If the chat host cannot supply a direct user-role event, approval blocks. The typed V3 record enters the ordinary complete feedback/thread evaluator; Final Delivery re-reads the carrier and snapshot. Formal self-approval remains invalid.

`integration.py` owns the fixed parent child set, native dependency DAG, merged PR/Issue readback, main ancestry, and typed Integration Verification/Acceptance evidence. `parent_gate.py` owns shared reconstruction of these evidence bundles from GitHub Actions run, job, step, and Check Run APIs; the #26 comments are discoverable pointers/cache and cannot prove execution on their own. This resolves Git's self-reference conflict by keeping proof outside the named commit, while deletion or edit fails closed. `delivery parent-evidence <issue> <kind> <run-id>` reconstructs new evidence from those API records and requires the latest matching run and attempt on exact main. New Verification requires all four configured matrix jobs, App ID 15368, and successful compile, committed/generated distribution checks, unit tests, documentation validation, distribution build/validation, generated-path stability, and committed-diff whitespace steps. New Acceptance requires the latest exact-main `parent-integration.yml` workflow_dispatch run and successful specification/design/test-oracle traceability, exact 16-Skill package, generated-distribution consistency, and distribution validation. Each referenced job Check Run URL must name the same repository and resolve to that App's completed/success Check Run on the exact SHA. The reader rejects caller-supplied PASS JSON even when all supplied artifact hashes match. When validating an already-issued Activation, `parent_gate.py` uses the exact run ID/attempt embedded in the referenced V2 evidence comment and the attempt-specific GitHub Actions run/jobs APIs; it verifies that attempt's workflow, event, branch, repository, SHA, jobs, steps, and Check Runs without comparing it to the latest attempt. If the historical attempt cannot be fetched or any API provenance is incomplete, it blocks with no comment/cache fallback. Thus retries do not erase valid historical evidence while issuance still rejects stale results. Each Activation read emits a debug diagnostic with the GitHub API request count and cumulative client-observed latency; these metrics do not affect or skip evidence checks. Since parent #26 predates ADC pointer journals, the shared module obtains its pinned ADC digest and source declaration from the approved child #31 ADC and verifies the pinned migration-contract source. The Issue evidence comment remains editable/deletable GitHub storage: exact comment ID/body/actor/repository/subject are double-read, detected mutation blocks, and no intrinsic immutability is claimed. The dedicated parent-label migration remains read-only by default and mutates labels only under explicit `--apply`; parent delivery never applies it implicitly. After Integration PASS, parent User Review binds the ADC, six child merge pairs, and Integration result digest; approval never activates, closes, or merges the parent.

The CLI performs phase transitions only after re-reading the Issue and confirming its current labels. An in-scope request returns the same Issue to execution; an explicitly triaged new scope returns it to requirements. Finalize is a readback command and has no merge or close mutation. Parent final delivery remains blocked until child Integration and the separate parent review/activation gates are satisfied.

<a id="issue-79-design-decisions-and-ownership"></a>
## 12 Issue #79 — design decisions and ownership

<a id="des-f79-001"></a>
<a id="des-f79-001-dedicated-rework-transition"></a>
### 12.1 DES-F79-001 Dedicated rework transition
`verification_rework.verification_rework` owns the only typed backwards label replacement. The pure Phase graph remains conservative, and `phase_restart` continues to own the unrelated ADC-authorized execution-to-requirements path.

<a id="des-f79-002"></a>
<a id="des-f79-002-trusted-journal-and-recovery"></a>
### 12.2 DES-F79-002 Trusted journal and recovery
`read_rework_history` filters Issue comments by stable GitHub OWNER/COLLABORATOR author associations before treating markers as records; the current caller identity does not erase past executor history. Interrupted Intent recovery by an authorized successor records the successor's actual Applied author without rewriting the predecessor's Intent. Accepted entries require exact direct/list/direct readback and predecessor SHA. A pending Intent cannot be replaced; after an uncertain PUT the writer reads labels once, and only the identical after-state permits Applied recovery with no second PUT.

<a id="des-f79-003"></a>
<a id="des-f79-003-head-and-generation-gate"></a>
### 12.3 DES-F79-003 Head and generation gate
`require_rework_progress`, invoked by ordinary execution-to-verification `advance`, rejects a pending current-ADC Intent and enforces descendant HEAD progress since the latest Applied. Every new HEAD must rebuild all mandatory checks and fresh native independent review. A generation has a maximum of three completed corrections.

<a id="des-f79-004"></a>
<a id="des-f79-004-review-classification-compatibility"></a>
### 12.4 DES-F79-004 Review classification compatibility
Only V3 `ReviewFindingV3` accepts category D; it may not set `blocks_readiness`. A and B remain blocking and C is explicitly triaged. When all V3 units PASS and there are no blocking findings, a non-PASS verdict is invalid evidence (not a reason to block on D); the child must provide a consistent artifact. V1/V2 schema and serializer behavior are unchanged.

<a id="des-f79-005"></a>
<a id="des-f79-005-session-boundary"></a>
### 12.5 DES-F79-005 Session boundary
The local immutable User Review session and canonical authenticated owner decision carriers block the verification correction; untrusted third-party reserved-marker text has no authority. Post-start edits remain governed by the separate CHANGES_REQUESTED path, never by an ordinary continuation or merged approval.

<a id="des-f79-006"></a>
<a id="des-f79-006-exact-merge-approval"></a>
### 12.6 DES-F79-006 Exact merge approval
`ordinary_merge_details` captures the PR's target base ref/SHA, method `merge`, head, closure association, title/body digests, and complete PR commit-list digest. The normal path requires the repository default branch; it validates every PR-title/commit closer against its sole Issue and checks GitHub's computed closing set plus target cross-references at planning and again before merge. Mismatched or unavailable closure evidence blocks rather than selecting another issue. Post-merge readback requires that Issue to be CLOSED, otherwise completion is blocked pending read-only recovery. At plan creation `_owner_merge_gate` must pass Final Delivery and freeze its result and subject hashes. Authorization stays Issue-local. Machine PR_MERGE decisions are filtered from User Review feedback only after verified immutable owner decision history readback, while genuine feedback still invalidates a stale approval; before the one merge call the same gate, head and base are rechecked, with no blind retry on an uncertain response. Only #57/#63 retain specialized paths.

<a id="des-f79-007"></a>
<a id="des-f79-007-stable-document-and-package-boundary"></a>
### 12.7 DES-F79-007 Stable document and package boundary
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

The standard-host Skill owns the interaction boundary. It renders the complete read-only plan identity and effects, then waits for a direct and explicit owner response to that exact subject in the same conversation. Only the agent that observed that response invokes the one-shot commit command. The CLI receives the canonical plan and operation subject files; it does not receive a chat transcript or a claimed role, source, or conversation identifier. Its decision carrier therefore records `operator_reported_cli_v1`, not host attestation. The Skill and both host adapters must state this limit and must not treat assistant output, a vague continuation, a file, or an external comment as approval.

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
