<!-- agent-doc-type: specification -->
<!-- agent-doc-schema: 2 -->
# Runtime and CLI Specification

- Status: Approved
- Owning Issue: [Issue #7](https://github.com/puchinya/ai-agent-workflow/issues/7)
- Related design: [Runtime design](../design/runtime-design.md)
- Workflow invariants: [Portable Workflow Specification](workflow-spec.md)

<!-- contents:start -->
**Contents**
- [1 Purpose](#1-purpose)
- [2 Scope](#2-scope)
- [3 Normative requirements](#3-normative-requirements)
  - [3.1 REQ-RT-001 Project profile and context](#31-req-rt-001-project-profile-and-context)
  - [3.2 REQ-RT-002 Document validation](#32-req-rt-002-document-validation)
  - [3.3 REQ-RT-003 Feature branch bases](#33-req-rt-003-feature-branch-bases)
  - [3.4 REQ-RT-004 Implementation base resolution](#34-req-rt-004-implementation-base-resolution)
  - [3.5 REQ-RT-005 Implementation execution workspaces](#35-req-rt-005-implementation-execution-workspaces)
  - [3.6 REQ-RT-006 Review PR establishment](#36-req-rt-006-review-pr-establishment)
  - [3.7 REQ-RT-007 Implementation Contract bytes and storage](#37-req-rt-007-implementation-contract-bytes-and-storage)
  - [3.8 REQ-RT-008 Self-review and delivery](#38-req-rt-008-self-review-and-delivery)
  - [3.9 REQ-RT-009 Failure, logging, and cleanup](#39-req-rt-009-failure-logging-and-cleanup)
- [4 REQ-RT-010 Observable behavior](#4-req-rt-010-observable-behavior)
- [5 REQ-RT-011 Data and API formats](#5-req-rt-011-data-and-api-formats)
- [6 REQ-RT-012 Security and privacy](#6-req-rt-012-security-and-privacy)
- [7 REQ-RT-013 Error and boundary behavior](#7-req-rt-013-error-and-boundary-behavior)
- [8 REQ-RT-014 ADC scope preflight and Phase receipt reissue](#8-req-rt-014-adc-scope-preflight-and-phase-receipt-reissue)
- [9 Gate selection and Bootstrap compatibility](#9-gate-selection-and-bootstrap-compatibility)
- [10 Consumer Activation runtime contract](#10-consumer-activation-runtime-contract)
  - [10.1 REQ-F01-002 Activation locator](#101-req-f01-002-activation-locator)
  - [10.2 REQ-F01-004 Setup request and verification](#102-req-f01-004-setup-request-and-verification)
  - [10.3 REQ-F01-006 Historical Activation pin](#103-req-f01-006-historical-activation-pin)
  - [10.4 Runtime Ruleset management](#104-runtime-ruleset-management)
- [11 Verification rework and ordinary merge commands](#11-verification-rework-and-ordinary-merge-commands)
- [12 Owner authorization commands](#12-owner-authorization-commands)
- [13 Artifact roles of documentation paths](#13-artifact-roles-of-documentation-paths)
- [14 Execution epoch reset](#14-execution-epoch-reset)
- [15 Phase rework after a successor ADC](#15-phase-rework-after-a-successor-adc)
- [16 Main integration and effective-base evidence](#16-main-integration-and-effective-base-evidence)
- [17 Generic Owner Recovery plan and apply](#17-generic-owner-recovery-plan-and-apply)
- [18 Shared GitHub and Git object reads](#18-shared-github-and-git-object-reads)
  - [18.1 REQ-PERF-001 Immutable object reuse](#181-req-perf-001-immutable-object-reuse)
  - [18.2 REQ-PERF-002 Shared operation context and evidence identity](#182-req-perf-002-shared-operation-context-and-evidence-identity)
  - [18.3 REQ-PERF-003 Live-state and object-validation guarantees](#183-req-perf-003-live-state-and-object-validation-guarantees)
  - [18.4 REQ-PERF-004 Operation diagnostics and progress](#184-req-perf-004-operation-diagnostics-and-progress)
  - [18.5 REQ-PERF-005 Measured performance and evidence parity](#185-req-perf-005-measured-performance-and-evidence-parity)
  - [18.6 REQ-PERF-006 Shared reads within one verification pass](#186-req-perf-006-shared-reads-within-one-verification-pass)
  - [18.7 REQ-PERF-007 Verification passes for every slow operation](#187-req-perf-007-verification-passes-for-every-slow-operation)
  - [18.8 REQ-PERF-008 Read-name hints](#188-req-perf-008-read-name-hints)
  - [18.9 REQ-PERF-009 Operation inventory and targets](#189-req-perf-009-operation-inventory-and-targets)
  - [18.10 REQ-PERF-010 Combined reads of live GitHub state](#1810-req-perf-010-combined-reads-of-live-github-state)
  - [18.11 REQ-PERF-011 Read boundaries around writes](#1811-req-perf-011-read-boundaries-around-writes)
  - [18.12 REQ-PERF-012 Access counts and targets](#1812-req-perf-012-access-counts-and-targets)
- [19 Owner Exception and Recovery](#19-owner-exception-and-recovery)
  - [19.1 REQ-OEX-001 Separate action plans](#191-req-oex-001-separate-action-plans)
  - [19.2 REQ-OEX-002 Exact exception continuation](#192-req-oex-002-exact-exception-continuation)
  - [19.3 REQ-OEX-003 Separated exception completion](#193-req-oex-003-separated-exception-completion)
  - [19.4 REQ-REC-001 Independent read-only diagnostics](#194-req-rec-001-independent-read-only-diagnostics)
  - [19.5 REQ-ADC-001 Authorized append-only pointer repair](#195-req-adc-001-authorized-append-only-pointer-repair)
  - [19.6 REQ-JRN-001 Write-once recovery journals](#196-req-jrn-001-write-once-recovery-journals)
  - [19.7 REQ-INT-001 Successive Base Advance continuation](#197-req-int-001-successive-base-advance-continuation)
- [20 REQ-URR-001 Review reconfirmation](#20-req-urr-001-review-reconfirmation)
- [21 Process guards](#21-process-guards)
  - [21.1 REQ-GRD-001 Recorded approval order](#211-req-grd-001-recorded-approval-order)
  - [21.2 REQ-GRD-002 Scope check before commit and push](#212-req-grd-002-scope-check-before-commit-and-push)
  - [21.3 REQ-GRD-003 Early merge and Acceptance checks](#213-req-grd-003-early-merge-and-acceptance-checks)
  - [21.4 REQ-GRD-004 List of missing conditions](#214-req-grd-004-list-of-missing-conditions)
  - [21.5 REQ-GRD-005 No comment edits during User Review](#215-req-grd-005-no-comment-edits-during-user-review)
  - [21.6 REQ-GRD-006 Traceability in the contract before approval](#216-req-grd-006-traceability-in-the-contract-before-approval)
  - [21.7 REQ-GRD-007 No fixable problem is left behind](#217-req-grd-007-no-fixable-problem-is-left-behind)
  - [21.8 REQ-GRD-008 One reviewer for all reviews of an Issue](#218-req-grd-008-one-reviewer-for-all-reviews-of-an-issue)
- [22 Test evidence for each requirement](#22-test-evidence-for-each-requirement)
  - [22.1 REQ-TEV-001 Test map](#221-req-tev-001-test-map)
  - [22.2 REQ-TEV-002 Results of one test run](#222-req-tev-002-results-of-one-test-run)
  - [22.3 REQ-TEV-003 A requirement passes only with its own tests](#223-req-tev-003-a-requirement-passes-only-with-its-own-tests)
  - [22.4 REQ-TEV-004 Requirements of a test specification](#224-req-tev-004-requirements-of-a-test-specification)
- [23 Output of the reviewer](#23-output-of-the-reviewer)
  - [23.1 REQ-RVO-001 The reviewer writes the output](#231-req-rvo-001-the-reviewer-writes-the-output)
  - [23.2 REQ-RVO-002 The record belongs to the unchanged output](#232-req-rvo-002-the-record-belongs-to-the-unchanged-output)
  - [23.3 REQ-RVO-003 The result names the limits of its origin](#233-req-rvo-003-the-result-names-the-limits-of-its-origin)
- [24 Identifiers from records](#24-identifiers-from-records)
  - [24.1 REQ-AID-001 A command reads the identifiers from the records](#241-req-aid-001-a-command-reads-the-identifiers-from-the-records)
  - [24.2 REQ-AID-002 A difference stops and names its cause](#242-req-aid-002-a-difference-stops-and-names-its-cause)
  - [24.3 REQ-AID-003 The runtime calculates digests and forms](#243-req-aid-003-the-runtime-calculates-digests-and-forms)
  - [24.4 REQ-AID-004 The instructions need no copied identifier](#244-req-aid-004-the-instructions-need-no-copied-identifier)
- [25 One command from the Plan to Readiness](#25-one-command-from-the-plan-to-readiness)
  - [25.1 REQ-RUN-001 The Plan input comes from the traceability matrix](#251-req-run-001-the-plan-input-comes-from-the-traceability-matrix)
  - [25.2 REQ-RUN-002 One command runs the mechanical steps](#252-req-run-002-one-command-runs-the-mechanical-steps)
  - [25.3 REQ-RUN-003 The command stops for another role and continues later](#253-req-run-003-the-command-stops-for-another-role-and-continues-later)
  - [25.4 REQ-RUN-004 The actions are visible before and after the run](#254-req-run-004-the-actions-are-visible-before-and-after-the-run)
- [26 Approval requests](#26-approval-requests)
  - [26.1 REQ-APR-001 The owner can read the request](#261-req-apr-001-the-owner-can-read-the-request)
  - [26.2 REQ-APR-002 The owner can open the complete contract](#262-req-apr-002-the-owner-can-open-the-complete-contract)
  - [26.3 REQ-APR-003 The approval of User Review permits its merge](#263-req-apr-003-the-approval-of-user-review-permits-its-merge)
  - [26.4 REQ-APR-004 The owner answers with a button](#264-req-apr-004-the-owner-answers-with-a-button)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
- [REQ-RT-001](#req-rt-001) — 3.1 REQ-RT-001 Project profile and context
- [REQ-RT-002](#req-rt-002) — 3.2 REQ-RT-002 Document validation
- [REQ-RT-003](#req-rt-003) — 3.3 REQ-RT-003 Feature branch bases
- [REQ-RT-004](#req-rt-004) — 3.4 REQ-RT-004 Implementation base resolution
- [REQ-RT-005](#req-rt-005) — 3.5 REQ-RT-005 Implementation execution workspaces
- [REQ-RT-006](#req-rt-006) — 3.6 REQ-RT-006 Review PR establishment
- [REQ-RT-007](#req-rt-007) — 3.7 REQ-RT-007 Implementation Contract bytes and storage
- [REQ-RT-008](#req-rt-008) — 3.8 REQ-RT-008 Self-review and delivery
- [REQ-RT-009](#req-rt-009) — 3.9 REQ-RT-009 Failure, logging, and cleanup
- [REQ-RT-010](#req-rt-010) — 4 REQ-RT-010 Observable behavior
- [REQ-RT-011](#req-rt-011) — 5 REQ-RT-011 Data and API formats
- [REQ-RT-012](#req-rt-012) — 6 REQ-RT-012 Security and privacy
- [REQ-RT-013](#req-rt-013) — 7 REQ-RT-013 Error and boundary behavior
- [REQ-RT-014](#req-rt-014) — 8 REQ-RT-014 ADC scope preflight and Phase receipt reissue
- [REQ-F01-002](#req-f01-002) — 10.1 REQ-F01-002 Activation locator
- [REQ-F01-004](#req-f01-004) — 10.2 REQ-F01-004 Setup request and verification
- [REQ-F01-006](#req-f01-006) — 10.3 REQ-F01-006 Historical Activation pin
- [REQ-PERF-001](#req-perf-001) — 18.1 REQ-PERF-001 Immutable object reuse
- [REQ-PERF-002](#req-perf-002) — 18.2 REQ-PERF-002 Shared operation context and evidence identity
- [REQ-PERF-003](#req-perf-003) — 18.3 REQ-PERF-003 Live-state and object-validation guarantees
- [REQ-PERF-004](#req-perf-004) — 18.4 REQ-PERF-004 Operation diagnostics and progress
- [REQ-PERF-005](#req-perf-005) — 18.5 REQ-PERF-005 Measured performance and evidence parity
- [REQ-PERF-006](#req-perf-006) — 18.6 REQ-PERF-006 Shared reads within one verification pass
- [REQ-PERF-007](#req-perf-007) — 18.7 REQ-PERF-007 Verification passes for every slow operation
- [REQ-PERF-008](#req-perf-008) — 18.8 REQ-PERF-008 Read-name hints
- [REQ-PERF-009](#req-perf-009) — 18.9 REQ-PERF-009 Operation inventory and targets
- [REQ-PERF-010](#req-perf-010) — 18.10 REQ-PERF-010 Combined reads of live GitHub state
- [REQ-PERF-011](#req-perf-011) — 18.11 REQ-PERF-011 Read boundaries around writes
- [REQ-PERF-012](#req-perf-012) — 18.12 REQ-PERF-012 Access counts and targets
- [REQ-OEX-001](#req-oex-001) — 19.1 REQ-OEX-001 Separate action plans
- [REQ-OEX-002](#req-oex-002) — 19.2 REQ-OEX-002 Exact exception continuation
- [REQ-OEX-003](#req-oex-003) — 19.3 REQ-OEX-003 Separated exception completion
- [REQ-REC-001](#req-rec-001) — 19.4 REQ-REC-001 Independent read-only diagnostics
- [REQ-ADC-001](#req-adc-001) — 19.5 REQ-ADC-001 Authorized append-only pointer repair
- [REQ-JRN-001](#req-jrn-001) — 19.6 REQ-JRN-001 Write-once recovery journals
- [REQ-INT-001](#req-int-001) — 19.7 REQ-INT-001 Successive Base Advance continuation
- [REQ-URR-001](#req-urr-001) — 20 REQ-URR-001 Review reconfirmation
- [REQ-GRD-001](#req-grd-001) — 21.1 REQ-GRD-001 Recorded approval order
- [REQ-GRD-002](#req-grd-002) — 21.2 REQ-GRD-002 Scope check before commit and push
- [REQ-GRD-003](#req-grd-003) — 21.3 REQ-GRD-003 Early merge and Acceptance checks
- [REQ-GRD-004](#req-grd-004) — 21.4 REQ-GRD-004 List of missing conditions
- [REQ-GRD-005](#req-grd-005) — 21.5 REQ-GRD-005 No comment edits during User Review
- [REQ-GRD-006](#req-grd-006) — 21.6 REQ-GRD-006 Traceability in the contract before approval
- [REQ-GRD-007](#req-grd-007) — 21.7 REQ-GRD-007 No fixable problem is left behind
- [REQ-GRD-008](#req-grd-008) — 21.8 REQ-GRD-008 One reviewer for all reviews of an Issue
- [REQ-TEV-001](#req-tev-001) — 22.1 REQ-TEV-001 Test map
- [REQ-TEV-002](#req-tev-002) — 22.2 REQ-TEV-002 Results of one test run
- [REQ-TEV-003](#req-tev-003) — 22.3 REQ-TEV-003 A requirement passes only with its own tests
- [REQ-TEV-004](#req-tev-004) — 22.4 REQ-TEV-004 Requirements of a test specification
- [REQ-RVO-001](#req-rvo-001) — 23.1 REQ-RVO-001 The reviewer writes the output
- [REQ-RVO-002](#req-rvo-002) — 23.2 REQ-RVO-002 The record belongs to the unchanged output
- [REQ-RVO-003](#req-rvo-003) — 23.3 REQ-RVO-003 The result names the limits of its origin
- [REQ-AID-001](#req-aid-001) — 24.1 REQ-AID-001 A command reads the identifiers from the records
- [REQ-AID-002](#req-aid-002) — 24.2 REQ-AID-002 A difference stops and names its cause
- [REQ-AID-003](#req-aid-003) — 24.3 REQ-AID-003 The runtime calculates digests and forms
- [REQ-AID-004](#req-aid-004) — 24.4 REQ-AID-004 The instructions need no copied identifier
- [REQ-RUN-001](#req-run-001) — 25.1 REQ-RUN-001 The Plan input comes from the traceability matrix
- [REQ-RUN-002](#req-run-002) — 25.2 REQ-RUN-002 One command runs the mechanical steps
- [REQ-RUN-003](#req-run-003) — 25.3 REQ-RUN-003 The command stops for another role and continues later
- [REQ-RUN-004](#req-run-004) — 25.4 REQ-RUN-004 The actions are visible before and after the run
- [REQ-APR-001](#req-apr-001) — 26.1 REQ-APR-001 The owner can read the request
- [REQ-APR-002](#req-apr-002) — 26.2 REQ-APR-002 The owner can open the complete contract
- [REQ-APR-003](#req-apr-003) — 26.3 REQ-APR-003 The approval of User Review permits its merge
- [REQ-APR-004](#req-apr-004) — 26.4 REQ-APR-004 The owner answers with a button
<!-- heading-map:end -->


<a id="purpose"></a>
## 1 Purpose

Define observable behavior for the Python 3.10+ P-ASES runtime, invoked as `python -m p_ases <namespace> <verb>`. It is synchronous and one-shot. GitHub API I/O uses authenticated `gh api` through the runtime's GitHub boundary with argument arrays and structured JSON. Source repository operations use the existing Git boundary; Git fetch, push and remote-ref/object readback are the only GitHub-hosted transport exception and do not perform GitHub API state operations.

<a id="scope"></a>
## 2 Scope

The public CLI namespaces are `project`, `context`, `adc`, `issue`, `docs`, `work`, `pr`, `verification`, `acceptance`, `audit`, `user-review`, `delivery`, and `recovery`. Their verbs are defined by `python -m p_ases --help` and the canonical Skills.

The route set includes `project status`, `project guard install/status/uninstall`, `context show`, ADC validate/propose/publish/verify/restore, Issue validate-split/split/advance/integration-check/execution-epoch-restart inspect/apply/phase-epoch-rebaseline/phase-rework/verification-rework, docs validate/format, work base/branch/bind/recover, PR ensure, verification plan-form/plan/collect/validate/final/published, acceptance prepare/validate/publish/verify, audit self/independent, user-review start/sync/record/status, `recovery plan/apply`, and delivery next/run/readiness/final/finalize/parent/gate-policy/bootstrap-check/parent-evidence/parent-migrate-labels/consumer-activation-setup/consumer-activation-verify/consumer-activation-preflight/consumer-activation-ruleset-plan/consumer-activation-ruleset-apply/consumer-activation-admin-plan/consumer-activation-admin-apply/owner-authorize-plan/owner-authorize-confirm/owner-authorize-commit/owner-authorize-push/owner-authorize-resume.

The detailed command semantics retained in Sections 3.3–7 below are the explicitly legacy `agent-workflow` runtime specification. They preserve historical requirement identifiers for traceability; their retired command names, profile schema, and data contracts do not define the current P-ASES interface.

The commands `update-template` and `refresh-template-manifest` are forbidden. No module other than `github.py` may invoke `gh` directly. Every GitHub mutation uses JSON input files or structured fields, never shell interpolation of user payloads.

GitHub comment, review, check-run, and commit-status collections MUST paginate with explicit `page=N&per_page=100` GET requests until a selected page contains fewer than 100 items. The transport preserves API order and fails with `GitHubError` on malformed page shapes. Direct named-comment verification remains a single-ID fetch. Git lifecycle subprocesses are owned only by the `git` boundary, use argv arrays, and never pass through the trusted shell-hook boundary.

<a id="normative-requirements"></a>
## 3 Normative requirements

<a id="req-rt-001"></a>
<a id="req-rt-001-project-profile-and-context"></a>
### 3.1 REQ-RT-001 Project profile and context

`project status [--root PATH]` performs read-only profile validation. It reports a bounded `READY` or `UNAVAILABLE` result and never creates or repairs profile files.

`context show ISSUE [--root PATH] [--repo OWNER/NAME]` reads the current same-repository Issue, exact current ADC pointer and named comment, and any existing local execution binding. It reports current Issue/ADC/binding state without resolving a base, creating or updating a binding, switching branches, creating worktrees, changing labels, or mutating GitHub. Missing, closed, unapproved, stale, malformed, and unbound states are explicit bounded results.

A valid binding is summarized only by identity, digest, base/HEAD, branch, mode, and current state; local workspace paths and arbitrary environment data are not exposed.

<a id="req-rt-002"></a>
<a id="req-rt-002-document-validation"></a>
### 3.2 REQ-RT-002 Document validation

`docs validate [--root PATH]` validates canonical documentation structure, internal links, stable requirement/decision identifiers, and cross-document traceability. `docs format (--write|--check) [--root PATH]` deterministically numbers headings and refreshes generated contents maps; check mode reports drift without writing. Neither route fetches external links or performs semantic document migration.

<a id="req-rt-003"></a>
<a id="req-rt-003-feature-branch-bases"></a>
### 3.3 REQ-RT-003 Feature branch bases

`start-feature-branch N <description...> [--base-ref BRANCH] [--expected-base-sha SHA40]` uses the GitHub default branch when `--base-ref` is omitted. An explicit base must name an existing same-repository remote branch; a SHA cannot be supplied as the base branch. The runtime fetches and resolves `origin/<base-ref>`, then checks `--expected-base-sha` before any branch switch, cleanup, or hook. A new target branch starts directly at that fetched base. Existing current, local, and remote targets remain idempotent and are never rebased.

Results include `base_ref`, `base_sha`, `stacked`, and `creation_source` (`current`, `local`, `remote`, or `new`). A base SHA mismatch leaves the current branch and worktree unchanged.

<a id="req-rt-004"></a>
<a id="req-rt-004-implementation-base-resolution"></a>
### 3.4 REQ-RT-004 Implementation base resolution

`resolve-implementation-base ISSUE [--base-ref BRANCH] [--expected-base-sha SHA40] [--repo PATH]` resolves the exact base identity for a new Implementation Contract execution before host capability selection. It is owned by `execution.py` for orchestration, calls the approved-contract and profile validation boundaries, and delegates remote-ref validation/fetch only to `git.py`'s `fetch_base_ref`.

It requires a positive Issue number, Schema 2 profile, origin fetch repository matching the configured GitHub repository, an open same-repository non-PR Issue, the current approved Contract pointer and exact named comment bytes, a valid GitHub default branch, and a valid selected same-origin branch. Omitted `--base-ref` selects the GitHub default branch; an explicit value selects that branch. The resolver returns only Issue/repository identity, Contract comment ID/SHA, default/base refs, exact 40-character base SHA, and `stacked` (true exactly when base ref differs from default).

The successful JSON result has exactly this identity-only shape:

~~~json
{
  "issue": 20,
  "repository": "owner/repo",
  "contract_comment_id": 123,
  "contract_sha256": "<64 lowercase hex>",
  "default_base_ref": "main",
  "base_ref": "feature/100-base",
  "base_sha": "<40 lowercase hex>",
  "stacked": true
}
~~~

It does not require a clean worktree. Its only Git side effect is fetching the selected origin branch; it never switches or creates branches/worktrees, runs hooks, writes execution state, edits source, or mutates GitHub.

When supplied, `--expected-base-sha` must be exactly 40 lowercase hexadecimal characters and equal the fetched selected-base SHA. A syntax or value mismatch fails closed before host isolation or any branch/worktree/binding/hook/GitHub mutation. This expected-SHA check is used by later setup commands to detect remote advancement between resolution and binding; callers must restart resolution deliberately rather than silently adopt a newer tip. A valid existing binding skips this command and reuses its frozen base ref/SHA.

<a id="req-rt-005"></a>
<a id="req-rt-005-implementation-execution-workspaces"></a>
### 3.5 REQ-RT-005 Implementation execution workspaces

`WorkspaceIdentity` is read from Git metadata: the absolute worktree root, per-worktree git directory, common git directory, whether the checkout is linked, full HEAD SHA, and attached branch or null for detached HEAD. The runtime does not infer isolation from path names or scan sibling directories.

`prepare-implementation ISSUE [--base-ref BRANCH] [--expected-base-sha SHA40] --mode isolated|current [--supersede]` binds an execution after the host has selected the workspace and before source edits. It validates an open same-repository non-PR Issue, the byte-verified approved Contract pointer, Schema 2 profile, clean worktree, same-repository remote base, and local HEAD equal to the resolved base SHA. An expected SHA must match exactly. Isolated mode requires a linked worktree; current mode requires the attached configured Issue branch.

Canonical branch names use the configured prefix and slug rules and are frozen in the binding.

The former flat-runtime `recover-implementation-binding` API and its Schema 2 recovered binding are legacy documentation only; they are not implemented by the current `python -m p_ases work recover` route. Current `work recover` requires an already-existing authenticated immutable V1 binding and never reconstructs a missing binding from a PR, base ref, or current checkout. When the original tuple cannot be authenticated, it blocks with `BLOCKED_BINDING_PROVENANCE_MISSING` and makes no identity write.

**Historical, completed, and sealed for Issue #63 / PR #64:** the former recovery exception used the prospective `PASES_EXECUTION_ADOPTION_V1` path. Bootstrap code and tests were committed while the historical binding was missing, with no normal phase/QA/review/readiness PASS claimed before adoption.

After the bootstrap code was pushed and required checks passed on the exact final HEAD, the read-only `work adoption-plan 63` and distinct V3 `EXECUTION_ADOPTION` Owner decision preceded `work adoption-apply 63`, which appended Intent/Applied records and created the typed local epoch, attachment, and adopted PRBinding. The record carried `historical_binding_provenance=UNVERIFIED` and did not claim the original execution tuple. PR #64 is merged and Issue #63 is closed under the one-time development exception; do not replay these operations.

Other Issues continue to require an original binding and all ordinary gates.

**Historical Issue #63 adopted-epoch continuation:** the former `work adoption-refresh 63` route updated the PRBinding V3 bridge after verifying later ADC and Phase history. Its original ADC fields, adoption approval/journal, attachment, and first PRBinding remain immutable. Issue #63 is closed, and the Issue-specific refresh is no longer active. Keep these records read-only; do not traverse ADC predecessors or replay the refresh route.

The successful command returns exactly this bounded identity shape; the local workspace path and GitHub response bodies are excluded:

~~~json
{
  "issue": 24,
  "repository": "owner/repo",
  "contract_comment_id": 123,
  "contract_sha256": "<64 lowercase hex>",
  "pr": 25,
  "canonical_branch": "feature/24-example",
  "mode": "current",
  "base_ref": "main",
  "base_sha": "<40 lowercase hex>",
  "initial_head": "<40 lowercase hex>",
  "recovered_head": "<40 lowercase hex>",
  "recovered": true
}
~~~

The ignored local binding is `.agent-state/issues/N/execution.json`. A normal binding is Schema 1 with exactly `schema_version`, `issue`, `repository`, `contract_comment_id`, `contract_sha256`, `workspace_root`, `mode`, `base_ref`, `base_sha`, `initial_head`, and `canonical_branch`. A recovered continuation is Schema 2 with those fields plus exactly `recovery: {kind, pr, head_sha}` as defined above. Both forms are atomically written, never published, and are not evidence of host or session provenance.

Reuse requires the same Issue, repository, workspace root, mode, and current approved Contract; a recovered binding also requires the same canonical branch and recovered checkpoint to remain an ancestor of HEAD. Bindings remain valid after descendant commits without resetting HEAD or re-resolving the frozen base. A changed Contract is stale until explicit `--supersede`; supersession updates only the Contract comment ID and SHA.

For an isolated binding, the local branch may be host-owned or HEAD may be detached. The runtime never renames or switches that branch. `ensure-review-pr` uses the binding's `base_ref` as the PR base for both isolated and current bindings. A supplied `--base-ref` must match that frozen ref or the command fails before push, PR mutation, or label mutation. Without a binding, explicit/default base selection remains unchanged. For a bound execution, `base_sha` remains the frozen initial base commit: HEAD must contain it at handoff, while the selected remote base may have advanced.

The fetched selected remote base must also be an ancestor of HEAD under the existing publication checks; no automatic rebase or merge is performed. `ensure-review-pr` supplies the frozen canonical branch for isolated publication, and `git.py` pushes `HEAD` non-force to that branch. It retains clean-worktree, same-origin, selected-base ancestry, ahead-of-base, non-force, and remote-HEAD readback checks. A divergent remote branch fails without rebase or overwrite. Current-mode and unbound publication retain the existing attached configured-feature-branch check exactly.

`context show N` summarizes a valid binding only by repository/Issue identity, ADC comment ID and digest, base ref/SHA, worktree mode, initial HEAD, canonical branch, and current/stale state; it never exposes the workspace path or arbitrary environment data.

<a id="req-rt-006"></a>
<a id="req-rt-006-review-pr-establishment"></a>
### 3.6 REQ-RT-006 Review PR establishment

`ensure-review-pr N --body-file PATH [--title TITLE] [--base-ref BRANCH]` pushes the current Issue feature branch safely, creates or reuses exactly one open same-repository review PR, verifies its identity, replaces phase labels so only `phase:review` remains among them, and reads the final state back. It establishes the PR required by self-review; it does not prepare or publish self-review itself. Success JSON contains `issue`, `pr`, `pr_url`, `head_sha`, `head_branch`, `base_branch`, `created`, `reused`, `push`, and `phase_transition`.

A post-create phase failure returns a failed result with PR identity so a retry can reuse it.

The command requires a readable UTF-8 body file. Before any push or PR/Issue mutation, validate exactly one standalone association through `parse_issue_association`: default `Closes #N` for GitHub auto-close, or explicit `Refs #N` for deferred post-merge completion; reject wrong, duplicate or competing references. **Historical Issue #63 exception:** PR #64 used `Refs #63` for its former deferred-completion route; that PR is merged and #63 is closed under the one-time exception. This does not create an Issue-number-specific association rule for new work.

Also require a non-empty `## Verification` section and a non-empty `## Untested` section. The command never invents claims. Resolve repository, open same-repository non-PR Issue, repository default branch, selected base, current branch, and HEAD. Load the execution binding before selecting the publication base. A binding's `base_ref` is authoritative in current and isolated modes; a differing explicit `--base-ref` fails before push or any PR/label mutation. Without a binding, if base is omitted use the default branch; otherwise retain the explicit base.

An approved stacked branch passes the exact `base_ref` from `start-feature-branch`; never infer a different base.

Before push, require a clean worktree, the current configured Issue feature branch (or the frozen canonical publication branch in isolated mode), exactly one origin fetch URL and push URL both resolving to the same repository, no origin mirror-push configuration, and a publication target different from both the repository default branch and selected PR base in both modes. Also require a valid same-repository remote base and at least one commit ahead of that base with the base contained in the current branch history.

For a binding, require the frozen `base_sha` to be an ancestor of HEAD; do not require the remote base tip to equal it, since that branch may advance after implementation starts. GitHub reads may establish identity and default/base metadata, but all local preconditions must pass before network mutation. Push only HEAD to the selected target branch with argv-based Git, no force option, and no automatic tag following, then verify the remote branch SHA equals local HEAD. Push failure or mismatch prevents PR and phase mutation.

After verified push, query open PRs on the exact base and filter the exact head branch, including fork heads so cross-repository matches fail closed. Create one non-draft PR when none matches. Reuse exactly one matching same-repository PR; update its title/body only when the existing and requested association modes match and the payload differs. Fail closed for multiple matches, wrong/competing Issue associations, draft PRs, missing/cross-repository head identity, or invalid PR identity/state. Do not create duplicates, rewrite a conflicting PR, or convert a draft.

Verify head repository/ref/SHA, base repository/ref, open state, non-draft status, and the same parsed association mode after create/reuse. A repeated call reuses the same PR; a later HEAD may update the same branch/PR.

Only after a compatible PR exists, read the latest Issue labels, preserve every non-`phase:*` label, replace all phase labels with exactly `phase:review` in one `github.py` label-replacement call, and read back Issue and PR state. A failed transition reports the PR number and URL; retry reuses that PR. Successful repeated calls are idempotent. Pending Required Checks do not prevent PR creation. Existing exact-HEAD self-review and delivery gates remain unchanged; a new HEAD stales the old review and requires republishing.

| Condition | Required behavior |
|---|---|
| Missing/invalid body file, invalid/missing `Closes #N` or `Refs #N`, empty Verification/Untested | Fail before push, PR mutation, or label mutation. |
| Dirty worktree, default-branch execution, invalid Issue branch/origin/base, or no commit ahead | Fail before push and all GitHub mutation. |
| Push failure or remote HEAD mismatch | Fail before PR create/update and phase transition. |
| Multiple exact matches, conflicting Issue PR, draft PR, or fork/cross-repository head | Fail closed without PR update/create or label mutation. |
| PR created/reused but label replacement or readback fails | Return failure with PR identity; a retry reuses the same PR. |
| Required Checks pending after PR creation | PR establishment succeeds; overall delivery stays blocked. |

<a id="req-rt-007"></a>
<a id="req-rt-007-implementation-contract-bytes-and-storage"></a>
### 3.7 REQ-RT-007 Implementation Contract bytes and storage

The complete contract is one top-level comment on its owning Issue. The Issue body `## Implementation Contract` section contains only `Comment ID: <integer>`, `SHA-256: <64 lowercase hex>`, and `State: approved`. The comment first line is `<!-- agent-contract:v1 issue=N sha256=HEX bytes=DECIMAL -->`, followed by one blank line and the exact normalized UTF-8 payload bytes.

ADC requirement bullets preserve stable `REQ-N` and area-scoped `REQ-AREA-NNN` identifiers (for example, `REQ-WF-001`) for downstream specification/design/test traceability. Phase evidence does not infer a requirement or rewrite its identifier; before `ready`, every exact ADC requirement identifier must resolve through the canonical test/Oracle traceability matrix.

Input payloads are non-empty, valid UTF-8, NUL-free, free of obvious credential material, and at most 65,536 raw bytes. Before saving or publishing, the runtime recognizes a single `Reviewer Checklist` H2 and converts safe legacy formatting into the canonical block. It preserves every checkbox item's exact text and order and all bytes outside that H2. It inserts the required markers and approved introduction, and recognizes `Implementer MUST self-review every item.` as a legacy form of that introduction.

Duplicate/ambiguous headings, malformed items, missing items, or other prose in that H2 fail before GitHub mutation; the runtime never drops prose or invents checklist items. Normalization is deterministic and idempotent. The rendered comment including header is at most 65,536 characters and is rejected locally before a remote mutation if too large. Hashes and byte counts cover the normalized payload, which is the exact content stored in the mirror and published comment. Historical comments are read and restored byte-for-byte without normalization.

`save-implementation-contract N [path]` and `publish-implementation-contract N [--source PATH] [--supersede]` canonicalize safe Reviewer Checklist formatting before hashing or mirroring. Save reports whether normalization occurred. Publish validates Issue identity, reuses an identical pending/current comment, verifies the comment by ID and readback, and updates only the pointer section after an immediate body read; it reads the resulting body back. Same Issue/SHA is idempotent. A changed approved SHA requires explicit `--supersede` and leaves the old comment intact.

API uncertainty never changes a verified local mirror.

`restore-implementation-contract N [--replace-stale]` reads only the recorded comment by ID. It validates ownership, Issue association, size, SHA, and exact bytes before writing. A differing mirror fails unless replacement is explicit; replacement first saves a SHA-specific backup then uses temp-file plus atomic replace. An update failure leaves local verified state unchanged.

`verify-implementation-contract N` validates the local record, current pointer, and named source comment without listing unrelated comments.

`validate-implementation-contract-structure N PATH [--repo PATH]` is a separate, read-only preflight for new contracts authored from the canonical template. It reads only the explicit input path, using the same current-working-directory resolution for relative paths as contract source paths. The path must name an existing regular file. The command does not inspect or mutate Issue/PR state, write a mirror, invoke Git or `gh`, or contact a network.

The pure `validate_contract_structure(data: bytes, issue: int)` validator first calls `_prepare_contract_input`, thereby reusing the established payload bounds, UTF-8/NUL/credential checks, and safe in-memory Reviewer Checklist normalization. It then reuses `_contract_h2_headings` to inspect physical H2 headings while ignoring headings inside fenced code.

It requires exactly once and in order these titles: `1. Repository Baseline`, `2. Architecture Decisions`, `3. Exact Change Set`, `4. Implementation Outcomes`, `5. Required Runtime Semantics`, `6. Non-goals / Forbidden Changes`, `7. Concrete Tests`, `8. Verification`, `9. Reviewer Checklist`, and `10. Completion Report`. Each required section must contain non-whitespace text before the next physical H2; the strict canonical checklist block counts as content.

Duplicate, missing, out-of-order, malformed-numbered reserved-name, or empty required sections fail with a bounded section-specific error. Other nonreserved H2 headings are allowed and remain full-contract review units; H3 subdivisions are allowed. This structural H2 order is document format only; it does not impose an authoring or implementation timeline.

The preflight rejects unresolved double-braced uppercase snake-case authoring tokens anywhere in the normalized payload, including fenced code, without printing token contents. It does not normalize headings, whitespace, or other content and performs no semantic/NLP obligation analysis. Success JSON contains `valid`, `issue`, `normalized`, `section_count`, `sha256`, and `bytes` for the normalized would-be-published payload. Errors use `ContractError`, exit nonzero, and do not expose contract text or credentials. Repeated identical inputs have deterministic results.

For preflight only, a Reviewer Checklist containing either canonical marker must contain exactly one ordered begin/end pair. A marker-free legacy checkbox layout may still be safely normalized in memory. This distinction does not change the legacy save, publish, restore, or verify APIs.

This command is not a hard gate in save, publish, verify, restore, or supersession APIs. The requirements and implementation-contract Skills require this preflight before saving or publishing new contracts created from the canonical template. Historical approved comments and mirrors remain readable/restorable and are never rewritten or rehashed solely because they lack this section layout. Actual publication continues to bind the exact normalized bytes through the existing comment and pointer flow; a valid structure result does not approve architecture or assert full-contract review.

Pointer errors show this canonical block and prohibit appended prose:

```text
## Implementation Contract
Comment ID: <comment-id>
SHA-256: <sha256>
State: approved

Do not append prose to this block.
```

<a id="req-rt-008"></a>
<a id="req-rt-008-self-review-and-delivery"></a>
### 3.8 REQ-RT-008 Self-review and delivery

The effective Reviewer Checklist is the approved Contract's checklist items in source order as `C001...`, followed by Issue Reviewer Checklist items as `I001...`. A valid `AGENT_REVIEWER_CHECKLIST_V1` canonical block wins; otherwise only the narrow Markdown `Reviewer Checklist` H2 fallback matches. The Reviewer Checklist is a summary review surface, not a substitute for full-contract review.

Before saving or publishing a new contract, the runtime normalizes a recognizable legacy `Reviewer Checklist` H2 and then enforces the strict canonical block rule. This happens before any GitHub mutation. The normalizer performs only structural edits, preserves checklist item text/order and bytes outside the H2, and fails closed on ambiguous or unrelated prose. It is not a migration prerequisite for reading or restoring an already-approved contract: historical exact bytes remain readable and restorable without normalization or supersession.

The structural classifier is shared by normalization, authoring validation, and review-unit derivation and distinguishes an absent, strict-canonical, or legacy/non-canonical Reviewer Checklist H2. It ignores headings inside fenced code and does not infer prose semantics.

Checklist extraction retains the existing canonical-block precedence and narrow-heading fallback for historical contracts. A strict-canonical Reviewer Checklist H2 is excluded from `contract_sections`, because new publication validation guarantees that it contains no unique normative prose. A legacy/non-canonical Reviewer Checklist H2 remains readable and its complete exact-byte section is included as a contract review unit, even when its checklist items also appear in the checklist review layer. Thus historical prose cannot disappear from conformance coverage.

Contract review units are derived from the exact approved payload returned by the named contract parser, not from the Issue summary. Ignore H2 headings inside fenced code and preserve source order. Add preamble unit `P000` titled `Contract Preamble` only when non-whitespace bytes precede the first H2. Every non-checklist H2 gets `S001...`, including task-specific H2 sections. A Reviewer Checklist H2 is excluded only when the shared structural classifier identifies it as strict-canonical; otherwise the whole H2 is included as a contract review unit.

Do not hard-code standard section names or infer sentence-level obligations. `section_sha256` covers the exact original UTF-8 bytes of the unit, including its heading and line endings. Review records and comments include IDs, titles, hashes, results, and evidence, never contract section bodies.

New drafts and published reviews use schema version 2 and contain:

~~~json
{
  "schema_version": 2,
  "issue": 123,
  "pr": 456,
  "head": "<current-pr-head>",
  "contract_comment_id": 789,
  "contract_sha256": "<approved-contract-sha256>",
  "checklist_sha256": "<effective-checklist-sha256>",
  "contract_sections": [],
  "items": []
}
~~~

`contract_comment_id` identifies the named approved contract comment actually reviewed. `contract_sha256` reuses the exact SHA already verified through the canonical Issue pointer/comment. Each contract section has `id`, `title`, `section_sha256`, `result`, and non-empty concrete `evidence`; results are `pass`, `fail`, or `untested`. Contract `untested` evidence names the concrete unavailable verification or residual uncertainty; both `fail` and `untested` are valid publishable evidence that blocks delivery.

Missing, pending, malformed, duplicate, reordered, title-mismatched, or hash-mismatched units fail validation. Runtime enforces structure and identity, not semantic truth. For every section marked `pass`, the Skill requires section-specific evidence naming the important obligations checked, citing reproducible paths/symbols/diff facts/command results/API state, and explaining why the final implementation conforms. Generic evidence alone is insufficient for multi-obligation sections; runtime does not score evidence with NLP/LLM heuristics.

`prepare-self-review`, `validate-self-review`, `publish-self-review`, `validate-public-review`, and `delivery-check` treat current state as authoritative. Reviews bind exact PR HEAD, approved contract comment ID, contract SHA, unit IDs/order/titles/hashes, and checklist SHA/items. Any change makes a prepared/published v2 review stale, including a changed comment ID with the same SHA. Re-preparation reuses a draft only if Issue/PR identity and every bound identity are unchanged; otherwise it preserves a stale backup and creates a fresh pending v2 draft. Validation is side-effect free.

Publish v2 comments with metadata `<!-- agent-self-review:v2 issue=N pr=N head=HEAD contract_comment=ID contract=CONTRACT_SHA checklist=CHECKLIST_SHA -->`. The PR `## Agent Self-Review` pointer has `Comment ID`, payload `SHA-256`, `HEAD`, `Contract Comment ID`, `Contract SHA-256`, and `Checklist SHA-256`. Publication reads Issue and canonical contract pointer, fetches/verifies the named contract comment, reads PR HEAD, derives units/checklist, validates the local draft, then creates an immutable comment.

Immediately after creation it fetches the exact created comment through the single-ID `pull_comment(comment_id)` boundary and verifies the returned ID, PR `issue_url`, and exact submitted body. This named-comment GET readback is separate from the later race check. Only after it succeeds does publication re-read the Issue pointer and named contract, then PR HEAD, recompute contract/unit/checklist identities, update the pointer only when every identity matches, and read back the pointer.

If named-comment readback fails or any identity changed, publication fails, leaves the comment as immutable orphan evidence, and does not edit/delete it or point to it. Historical comments are never rewritten.

QA drafts use `.agent-state/issues/<issue>/qa-pr-<pr>.json` and bind the exact PR HEAD and approved contract comment ID/SHA. A `required` QA payload contains at least one named case with action, expected outcome, `pass|fail|untested` result, and concrete evidence. A `not_applicable` payload contains zero cases and a concrete reason. Pending, stale, malformed, oversized, or credential-bearing evidence cannot pass. `prepare-qa`, `validate-qa`, `publish-qa`, and `validate-public-qa` use an immutable named PR comment plus `## Agent QA` pointer and readback/race checks.

Pointer field keys are stripped before duplicate detection, and whitespace variants of a key are rejected. QA accepts only every case `pass` or a valid `not_applicable` record; `fail`, `untested`, and stale records block. QA is a separate gate and cannot substitute for either review.

Independent-review drafts use `.agent-state/issues/<issue>/pr-review-pr-<pr>.json` and bind exact HEAD, contract comment ID/SHA, contract review units, checklist SHA/items, findings, and a required `fresh_context: true` attestation. `prepare-pr-review`, `validate-pr-review`, `publish-pr-review`, and `validate-public-pr-review` publish immutable `Agent Independent Review` comments and pointers with named readback and race checks. Every contract unit and checklist item must be present with evidence. A/B findings block; D findings do not; C findings require an explicit boolean `blocking`.

The runtime validates this declaration and the artifact but cannot prove that a separate session or person supplied it. The `pr-review` Skill requires a new session/subagent or human reviewer; the implementation session must not author this artifact. No host-specific session API is assumed.

`validate-public-review` may parse structurally valid schema-v1 records for diagnostics; its result exposes schema version 1 and indicates full-contract conformance is absent. It does not upgrade v1. Delivery rejects v1 with explicit remediation equivalent to: `published self-review schema v1 has no full Implementation Contract conformance; regenerate and publish a schema v2 self-review with the current workflow`.

Handoff requires same-repository Issue/PR identity; open non-draft PR; `Closes #N`; Issue label `phase:review`; current Final Verification result `pass`; current exact-HEAD schema-v2 self-review; current QA result `pass` or valid `not_applicable`; current fresh-context-attested independent review with every contract unit `pass`, no checklist `fail`, and no blocking finding; filled Verification and Untested fields; schema-valid project profile allowing `initialized:false`; and every configured Required Check green on the current HEAD.

Self-review contract `fail` and `untested` both block; checklist `untested` remains non-blocking by itself. Independent review checklist `untested` does not block by itself. Final Verification `partial`/`empty`, QA `fail`/`untested`/pending, stale evidence, A/B/blocking-C findings, and untested/failing independent contract units block. Required Checks are evaluated after all evidence gates. The initial Issue/PR objects read by `delivery-check` are the evidence-validation snapshot.

After all evidence and checks are evaluated, final readback must preserve PR HEAD, exact PR body text, exact Issue body text, Issue/PR open/draft/merged state, and presence of `phase:review`; any difference blocks delivery. The approved contract is parsed again from the final Issue body as a defense-in-depth check. Any new PR commit invalidates all HEAD-bound evidence; contract supersession invalidates contract-bound evidence.

The repository self-host `.agent/project.json` configures four global `verify_final` commands in this order: `python -m compileall runtime tools tests`, `python -m unittest discover -s tests -p "test_*.py"`, `python tools/build_dist.py --check`, and `python tools/validate_dist.py`. Final Verification must execute all four successfully on the clean exact PR HEAD to pass; an empty or partial receipt remains non-passing.

Preserve checklist failure fields `review_failures` and `review_failure_count`; return at most ten checklist IDs with text truncated to 240 characters. Add `review_schema_version`, `contract_comment_id`, `contract_sha256`, `contract_review_failures`, `contract_review_failure_count`, and `contract_review_untested`/`contract_review_untested_count`. Return bounded summaries for Final Verification, QA, and Independent Review including current result, staleness, and finding/unit counts, without command bodies, evidence bodies, or contract text.

The failure and untested detail arrays are each capped at ten entries with bounded ID/title text only; counts report all affected sections and no contract body is emitted. Contract `untested` details identify incomplete conformance. No configured checks is a failure. App-scoped checks require the exact app; source-unrestricted or legacy checks may match a successful check-run or commit status. Check-run conclusions `success`, `skipped`, and `neutral` pass; commit statuses require `success`. Delivery reports `base_ref`, `default_base_ref`, and `stacked` for the PR.

**Historical #63/#64 route, now superseded by the one-time development exception:** PR #64 is merged and Issue #63 is closed. That close is not normal P-ASES Final Delivery success; unfinished Ruleset/Activation V2 work was transferred to Issue #71. The following text records the former deferred-close contract and is not an active route to replay.

Ordinary merged delivery with `Closes #N` requires a merged PR and GitHub-closed Issue; `delivery finalize` is read-only for this path. Issue #63 formerly used `Refs #63` and a deferred completion path: before merge, bind and re-read PR body, all commit messages, the planned merge request message, GitHub `closingIssuesReferences`, and Issue cross-reference metadata; reject any closer token, auto-close relation or incomplete read before the merge request.

The common detector covers GitHub's case-insensitive close/closes/closed, fix/fixes/fixed, and resolve/resolves/resolved forms, optional colons, and both `#N` and `OWNER/REPO#N`; repository-qualified references are compared to the target repository case-insensitively. The same detector is used again for merged PR and merge-commit readback. Merge PR #64 under the normal gates, then verify Issue #63 remains OPEN and report `MERGED_AWAITING_ISSUE_COMPLETION`.

Afterward, complete Activation V2 through its separate Setup PR, require the V2 record `created_at` to be later than the #64 merge, and re-read the current Ruleset/effective policy from a clean local default worktree at current main. `delivery finalize 63 64` then writes one exclusive local close intent, issues at most one `gh api` Issue PATCH, and performs direct/list/direct Issue-state readback. An ambiguous response with an existing intent permits read-only recovery only; it never repeats the PATCH or reopens an Issue.

Missing/stale Activation, policy drift, 403, unexpected prior closure, or uncertain metadata leaves the Issue open or returns BLOCKED. A PR affecting a generic component needs a concrete `Generic profile rationale:`.
For the current P-ASES Final Delivery route, ordinary Phase, Readiness, User Review, and owner merge checks do not query Ruleset inventory, managed ownership, `NOOP`, or effective policy. The `solo_owner` result uses `PASES_FINAL_DELIVERY_V3`, identifies `review_mode=solo_owner`, leaves `branch_protection_sha256` null, and binds the P-ASES gates it actually verified. Existing V1/V2 Final Delivery serialization and digests remain byte-for-byte compatible. External-reviewer V1 formal-review behavior remains unchanged.

Final Delivery readiness is not merge authorization; GitHub enforces its branch and merge constraints at merge time. The former normal-delivery `delivery finalize 63 64` route would have required verified Activation V2 and current effective policy before closing Issue #63; the actual close was the recorded development exception and did not establish normal Final Delivery success.
<a id="req-rt-009"></a>
<a id="req-rt-009-failure-logging-and-cleanup"></a>
### 3.9 REQ-RT-009 Failure, logging, and cleanup

Malformed profiles fail before hooks. Unknown scope never broadens. Subprocess failures retain the exit status and identify the command without secrets. GitHub identity/API ambiguity fails closed. Temporary payloads are removed on handled success/failure paths. Tokens and payload contents are never printed. Skipped targets and unexecuted platform tests are reported as unverified, not passed.

Branch cleanup and hooks occur only after a successful switch. Failures in these post-switch steps leave the current branch in place and report the failed stage; retries on that current target branch are non-destructive.

<a id="req-rt-010"></a>
<a id="req-rt-010-observable-behavior"></a>
## 4 REQ-RT-010 Observable behavior

Commands produce bounded JSON or explicitly described skip lines. They identify affected Issue, component, target, contract SHA, review HEAD, and gate result without printing payload content or credentials. Read-only commands never mutate Issue, PR, profile, or source documents.

<a id="req-rt-011"></a>
<a id="req-rt-011-data-and-api-formats"></a>
## 5 REQ-RT-011 Data and API formats

Schema-2 profile fields are `schema_version`, `initialized`, `project_name`, `components`, `branch`, `workspace`, `milestones`, and project `hooks`. `branch` contains `prefix`, `max_slug_length`, optional `cleanup_on_switch` (default `[]`), and `required_checks`. `branch.required_checks` is an array of names or `{name, app_id}` entries; an empty array prevents handoff. `workspace` contains only `isolation`, one of `auto|required|disabled`, defaulting to `auto` when omitted. `milestones` contains `mode` and `version_source`, with the legacy `enabled` compatibility mapping described above.

Each component declares `id`, `roots`, `stacks`, `application_types`, `targets`, and verification `hooks`; targets declare `id`, `runnable_on`, verification `hooks`, and optional `requirements`. Hook arrays contain command strings; project hooks may include `branch_switch`, while component and target hooks may not.

The canonical checklist block is delimited by the exact lines `<!-- AGENT_REVIEWER_CHECKLIST_V1 -->` and `<!-- /AGENT_REVIEWER_CHECKLIST_V1 -->`; valid Markdown checkbox items inside it take precedence over the narrow Markdown `Reviewer Checklist` H2 fallback. Safe normalization recognizes only legacy Markdown checkbox formatting in one recognizable checklist H2, preserving item text, order, and all bytes outside that H2. Bare Unicode `☐` items and plain numbered prose headings are not accepted substitutes for Markdown checklist syntax.

Issue-scoped local state lives below `.agent-state/issues/N/`. Contract state contains the exact payload and SHA metadata. Execution state contains only the binding fields defined above and is never published or used as host-provenance evidence. Self-review state records schema version, Issue, PR, HEAD, approved contract comment ID/SHA, ordered contract section identities/evidence, checklist SHA, and checklist item evidence. Temporary JSON/payload files are outside committed source and are removed after use.

<a id="req-rt-012"></a>
<a id="req-rt-012-security-and-privacy"></a>
## 6 REQ-RT-012 Security and privacy

Every P-ASES GitHub API read and write uses `gh` through `runtime/p_ases/github.py`; there is no connector, SDK, direct HTTP, curl, or UI-write path. Git repository operations use the existing Git boundary. Fetch, push, and remote-ref/object readback are the only GitHub-hosted transport exception and are limited to repository refs and objects; they do not replace `gh` for Issues, PRs, comments, checks, Actions, policy, Rulesets, merges, labels, or closure. JSON request bodies are serialized to stdin using `gh api --input -`, never placed in argv or logs.

Local contract and execution state is Issue-scoped and should remain uncommitted; temporary data is cleaned after use. Host worktree placement, access control, resume, and cleanup remain host-owned. `.worktreeinclude` is optional project-owned configuration for ignored files; no secrets or ignored files are inferred or copied.

<a id="req-rt-013"></a>
<a id="req-rt-013-error-and-boundary-behavior"></a>
## 7 REQ-RT-013 Error and boundary behavior

| Condition | Required behavior |
|---|---|
| Unsupported profile or malformed target requirements | Fail before output or any configured hook. |
| Conflicting auto-detected versions or duplicate/closed exact-title milestones | Fail before Issue milestone assignment; report `VERSION_AMBIGUOUS` for version conflicts. |
| Invalid explicit target milestone version | Fail before listing, creating, or assigning a Milestone. |
| Issue already assigned to a different Milestone | Fail before create/assign and report the current and requested titles when available. |
| Dirty worktree or invalid/non-open/foreign/PR Issue | Fail before any branch switch. |
| Dirty worktree/default-branch/no-ahead feature handoff | Fail before push and before PR/Issue mutation. |
| Push failure or remote HEAD mismatch | Fail before PR mutation and phase transition. |
| Conflicting/draft/fork/multiple matching PR | Fail closed without rewriting, converting, duplicating, or changing Issue phase. |
| PR exists but phase transition fails | Return PR identity and allow an idempotent retry. |
| Required Checks pending after PR establishment | Keep the PR and report delivery blocked, not complete. |
| Invalid/unknown base branch or mismatched expected base SHA | Fail before branch switch, cleanup, or hooks; preserve the current branch and worktree. |
| Invalid workspace policy or unknown workspace fields | Fail Schema 2 profile validation before output, hooks, or GitHub mutation. |
| Required isolation unavailable | Stop before source edits or binding creation. |
| Isolated mode on the main checkout, dirty initial workspace, wrong base SHA, or current mode off the configured Issue branch | Fail before writing the execution binding. |
| Execution binding belongs to another Issue, repository, or workspace | Fail closed without rebinding it. |
| Approved Contract changed after binding | Require explicit `--supersede`; preserve workspace, base, initial HEAD, and canonical branch. |
| Isolated review branch cannot fast-forward or remote readback differs | Fail without force push, rebase, rename, or branch cleanup. |
| Cleanup path escapes the repository | Reject the profile before Git mutation. |
| Cleanup or hook fails after a real switch | Keep the new branch, report current branch and failed stage, and do not rerun switch work on same-branch retry. |
| Missing/malformed Issue component list | Fail before hook execution or partial context output. |
| Current ADC is missing, unapproved, stale, or malformed during `context show` | Report the bounded invalid state without binding or other mutation. |
| Host/architecture/tool/capability mismatch | Skip only the target and report it unverified. |
| Contract hash, named comment identity, Issue, or mirror mismatch | Fail closed; preserve prior verified bytes. |
| Concurrent Issue body change | Stop, preserve unrelated sections, report unsupported concurrency. |
| Non-pass Final Verification; QA other than PASS/N/A; stale evidence; independent unit not PASS, checklist FAIL, or blocking A/B/C finding; absent/pending/failed Required Check | Fail handoff and return bounded gate summaries. |
| Premature merge finalization or unexpected phase label | Fail without label mutation. |
| Network/API/auth failure | Report exact command/stage and fail closed. |

<a id="req-rt-014"></a>
<a id="req-rt-014-adc-scope-preflight-and-phase-reissue"></a>
<a id="req-rt-014-adc-scope-preflight-and-phase-receipt-reissue"></a>
## 8 REQ-RT-014 ADC scope preflight and Phase receipt reissue

The public CLI exposes candidate and current-worktree ADC scope checks:

~~~sh
python -m p_ases adc preflight ISSUE --candidate PATH --root ROOT [--repo OWNER/REPO]
python -m p_ases adc preflight ISSUE --current-worktree --root ROOT [--repo OWNER/REPO]
python -m p_ases issue phase-reissue ISSUE --root ROOT [--repo OWNER/REPO]
python -m p_ases issue scope-record prepare ISSUE --plan FILE --root ROOT [--repo OWNER/REPO]
python -m p_ases issue scope-record finalize ISSUE --plan-comment-id ID|auto --root ROOT [--repo OWNER/REPO]
python -m p_ases issue scope-record verify ISSUE --root ROOT [--repo OWNER/REPO]
~~~

Candidate mode reads the exact ADC source bytes and the current committed traceability matrix. It emits bounded machine-readable PASS or BLOCKED JSON containing the Issue, candidate SHA-256, source HEAD, per-requirement mapping coverage, classified paths, missing-path reasons, and a deterministic report digest. It performs no file, GitHub, pointer, label, comment, or Phase write.

New requirement IDs without committed traceability rows use the candidate's explicit planned mapping; committed requirements must resolve every matching matrix row and all actual anchors, sources, and implementation modules.

Current-worktree mode reads the exact approved ADC and frozen ExecutionBinding, requires a clean unambiguous source tree, and compares every committed changed path from the immutable initial HEAD through current HEAD with the approved edit set. ADCs with an explicit Implementation change boundaries table add only the edit entries of a completely verified scope-record chain; legacy ADCs retain exact-path-only behavior. The same check runs before Verification accepts evidence, before the ordinary Issue advances to phase:verification, and during Readiness.

scope-record prepare validates the current approved ADC, binding, branch, exact clean basis HEAD, all completed scope entries against the effective map at that basis, boundary families, path classifications, and complete record predecessor before appending a V2 plan comment. The plan preauthorizes exact paths and roles; newly added core artifacts may become traceable in the planned evidence commit.

Finalize validates the complete effective REQ/artifact map, including earlier V1/V2 entries, against that exact evidence commit before it appends the Applied record, so an unlinked or ambiguous artifact cannot become effective. Finalize uses the exact current HEAD as its evidence commit. The plan basis must be its ancestor, the worktree must be clean, and the complete basis-to-HEAD changed-path set must equal the planned edit paths. Finalize also verifies the plan-before-commit timestamp, exact commit-to-plan trailers, and exact changed-path set.

Verify reads the entire append-only chain, checks the effective map at each V2 basis/evidence commit, and repeats those checks. Existing V1 scope comments remain immutable under their original historical structural rules; they are not retroactively checked against files at their old evidence commits. Their paths participate in effective mapping at a later exact basis, audit, or Phase subject when the committed traceability files resolve them. All three return bounded JSON; only prepare/finalize write technical comments, and none writes an Owner Decision, ADC pointer, Phase receipt, or label.

phase-reissue validates the open ordinary Issue, current approved ADC generation, exact Binding/branch/HEAD/current Phase, and complete ADC/Phase histories. For an ADC with implementation boundaries, it writes `PASES_PHASE_DECISION_V3` receipts with nullable restart identity, exact Binding SHA-256, exact source commit, and only the completed scope records relevant to each edge. It finds a complete valid earlier-generation chain proving that the Phase was reached and appends a fresh current-subject receipt chain.

V1/V2 receipts remain immutable historical evidence and do not satisfy a new V3 subject. Prior comments remain unchanged. A stale or partial chain for an earlier source subject does not satisfy the current subject; confirmed partial current-subject chains resume only their missing suffix. The command reports verified/appended comment IDs and never updates Issue labels.

| Condition | Result |
|---|---|
| Candidate map, traceability, anchor, test source, or module coverage is missing, duplicated, conflicting, or unsupported | Return BLOCKED before any authorization plan or publication write. |
| Authorization report or source HEAD changes between plan and publication | Reject the stale plan before publishing. |
| Approved edit/read-only declarations are ambiguous or changed paths exceed scope | Block Verification, phase:verification, and Readiness. |
| ADC, Binding, branch, HEAD, Phase, or prior history changes during receipt reissue | Stop before the next comment; preserve all existing labels and comments. |
| A scope plan is malformed, out of boundary, read-only, or based on stale/dirty state | Block before comment creation or before applying any authorization; preserve all labels and prior comments. |
| Finalize observes a changed path not listed as edit, a modified read-only path, or missing generated provenance | Do not append the applied record; the planned paths remain unauthorized. |
| No complete verified earlier-generation receipt chain exists | Fail closed; do not synthesize historical progress or write a receipt. |
| A confirmed current-generation receipt suffix already exists | Verify it and append only missing successors; exact retry performs no duplicate write. |

<a id="p-ases-bootstrap-commands"></a>
<a id="8-p-ases-bootstrap-commands"></a>
<a id="gate-selection-and-bootstrap-compatibility"></a>
## 9 Gate selection and Bootstrap compatibility

`python -m p_ases delivery gate-policy ISSUE` pins and reads the immutable gate selection for an Issue. Only Issues #26–#32 in `puchinya/ai-agent-workflow` select `bootstrap-legacy-v1`; repository identity is compared case-insensitively. A non-cohort Issue requires the current unique activation record and a GitHub `created_at` later than activation to select `p-ases-v1`. Pre-activation existing Issues and Issues without a valid activation return `UNDETERMINED`; the new router does not switch them to another gate. The command never changes phase labels.

`python -m p_ases delivery bootstrap-check ISSUE PR --unverified-host HOST` checks only child Issues #27–#32 in the fixed repository. It reads the current approved ADC and PR, verifies same-repository open/non-draft state, the approved base/head branch pair, current exact HEAD, and standalone `Closes #ISSUE`; it pins gate selection; it requires a clean local checkout at that exact PR head; then it runs bounded compile, full-unittest, distribution-build check, distribution validation, and `git diff --check` commands.

The checkout HEAD, branch, tracked/untracked/staged cleanliness is rechecked after local commands, after GitHub technical evidence collection, and immediately before publishing. It reads the current Actions workflow run and latest required Check Run for each configured check plus `pull-request-metadata`; only current-head completed/success observations with provenance count. Review inputs and review artifact readback do not participate in this technical gate. The legacy `--self-review-comment` and `--independent-review-comment` options remain accepted for compatibility and are ignored.

Missing technical evidence, unapproved ADC, stale subjects, fork/draft PR, skipped/neutral/failed checks, missing branch policy, dirty checkout, or API errors return `BOOTSTRAP_BLOCKED` with machine-readable reasons and nonzero exit status; complete technical evidence returns `BOOTSTRAP_TECHNICAL_READY` with exit status zero.

Base/head pairs are explicit per-Issue policy, not inferred from branch names or dependency labels. When an upstream PR is merged and a child PR base moves, the PR subject changes and old Bootstrap evidence is stale; update the fixed pair and regression tests before evaluating the new subject. A child without an approved pair remains `BOOTSTRAP_BLOCKED` until its pair is specified.

The independent context artifact uses a canonical `PASES_BOOTSTRAP_INDEPENDENT_CONTEXT_V1` Issue-comment body with fields `subject`, `reviewer_context_id`, `separate_context_confirmed: true`, and a non-empty `report`. The `PASES_BOOTSTRAP_INDEPENDENT_REVIEW_V1` record points to that comment permalink and includes the SHA-256 of the complete artifact body. The reviewer confirms the separate execution; the comment digest proves which report was read back, not the host or session identity.

If a fixed-cohort Issue still uses the legacy split marker (`child_adc_comment_id`, `child_adc_sha256`, `child_adc_comment_url`, and `child_key`) instead of a P-ASES pointer record, Bootstrap reads the exact named comment, validates its digest, repository, Issue, child key, and ADC schema, then re-reads the Issue marker. Because that legacy marker has no approval state, the result records the exact ADC subject but remains `BOOTSTRAP_BLOCKED`; Bootstrap does not publish a replacement ADC pointer or infer approval.

When migrating a legacy Issue-body ADC pointer to the append-only journal, retain the original `## Agent Development Contract` pointer block unchanged. The first journal record must name the legacy pointer Comment ID as its predecessor (or `none` when there was no legacy pointer). Do not delete or rewrite this anchor unless a separately approved migration format records its exact prior bytes and predecessor.

An exact subject binds repository, Issue, PR, ADC Comment ID/SHA, base ref/SHA, and head ref/SHA. Each result also binds a source digest of the Bootstrap evaluator, CLI, GitHub/ADC/Git/process/profile adapters; a tool update changes the result and appends a new attempt while the pinned gate selection stays fixed. Historical blocked V1 records without that digest remain readable as history, but cannot be treated as current readiness.

`PASES_BOOTSTRAP_REVIEW_V1` records are append-only, linked by attempt number and predecessor Comment ID; exact retry reuses the existing record, while different observations append a new record without editing history. New results set `review_mode=WAIVED_BOOTSTRAP`, represent technical success as `BOOTSTRAP_TECHNICAL_READY`, keep reviewer/context IDs null, verified review evidence empty, the separate-context flag false, and final-user-review eligibility false. The historic `BOOTSTRAP_REVIEW_READY` shape remains readable without automatic promotion.

Before publication and again after publication, the evaluator re-reads and compares the complete ADC pointer, unique pinned gate selection, PR number/state/draft, base and head repository/ref/SHA, and complete PR body including its standalone `Closes #N` association. If any field drifts after a record is written, a newer `BOOTSTRAP_BLOCKED` observation is appended and read back as the latest record. A publication/readback failure cannot produce a successful result.

Bootstrap technical readiness does not claim ordinary P-ASES readiness, any review or approval, merge permission, or Issue closure.

The Bootstrap evaluator may be newer than the PR being evaluated because it is introduced by a downstream migration PR. Run the evaluator from its own clean checkout and pass `--root` pointing to a separate clean checkout whose HEAD is the exact target PR HEAD. For example: `PYTHONPATH=<evaluator-checkout>/runtime python -m p_ases delivery bootstrap-check <issue> <pr> --repo <owner/name> --root <target-pr-checkout>`. The evaluator fingerprint comes from the evaluator checkout; local checks, branch/HEAD/cleanliness checks, and PR subject validation use the target checkout.

Do not copy downstream evaluator files into the target PR branch or report a result for any HEAD other than the target PR's current HEAD.

The activation reader accepts only a unique `PASES_ACTIVATION_V1` record with six closed child Issues, six merged PRs at the declared merge SHAs with exact `Closes #N` associations and repository-owner merge attribution, matching parent integration evidence (documentation/tests/16 Skills/distribution), and a separate `PASES_ACTIVATION_APPROVAL_V1` comment authored by the repository owner.

The legacy integration comment is only a pointer and digest envelope: its PASS fields and HTTPS URLs are not trusted until exactly one Verification V2 comment and one Acceptance V2 comment are read back and their referenced GitHub Actions run, job, step, and Check Run APIs are reconstructed on the activation commit SHA, approved parent ADC digest, and fixed trusted App ID 15368.

Issuance requires the latest successful run and attempt; historical Activation reads fetch the exact recorded run ID/attempt and its jobs through the attempt-specific GitHub Actions APIs, so later runs or attempts do not replace valid issuance-time evidence. If GitHub cannot return the pinned attempt or provenance, the record blocks without fallback. Each read records a debug diagnostic with the number of GitHub API requests and cumulative client-observed latency; metrics never bypass evidence checks. Child merge SHAs must be present in that activation commit.

Approval, activation, and referenced evidence comments require unique Issue #26 list entries and identical direct/list/direct snapshots of ID, body, creation/update timestamps, Issue/HTML/API URLs, and stable owner User ID/login/type; `created_at` must equal `updated_at`. Profile/avatar changes are ignored. Edits, deletions, duplicates, identity mismatches, or readback errors block. The current main branch must contain the activation commit, but advancing main after activation preserves a still-ancestral valid record.

Normal `delivery readiness`, Required Check trusted App-ID validation, and phase transitions are unchanged.

<a id="consumer-activation-runtime-contract"></a>
<a id="9-consumer-activation-runtime-contract"></a>
## 10 Consumer Activation runtime contract

<a id="req-f01-002"></a>
<a id="req-f01-002-activation-locator"></a>
<a id="91-req-f01-002-activation-locator"></a>
### 10.1 REQ-F01-002 Activation locator

`.agent/project.json` MAY contain only `activation: {"issue_number": N}` as its Activation locator. The positive Issue number must resolve to one marked Issue in the same repository. The locator is not activation evidence. Unknown or malformed profile data blocks before GitHub reads or label writes.

<a id="req-f01-004"></a>
<a id="req-f01-004-setup-request-and-verification"></a>
<a id="92-req-f01-004-setup-request-and-verification"></a>
### 10.2 REQ-F01-004 Setup request and verification

The required request is `P-ASESを有効化して。`. It creates or reuses the marked Activation Issue, proposes a default ADC only when none exists, writes the locator on a setup branch, and opens/reuses one exact setup PR. The setup branch may commit only the intended `.agent/project.json` change; before staging, Git must verify that no other staged, modified, or untracked path exists. After push, the worktree and exact remote commit must pass readback.

If PR creation fails after push, an exact one-parent, one-file branch matching the current subject remains resumable on retry; any drift or ambiguous PR state fails closed. When that branch exists only on the remote, the retry fetches its exact ref and verifies the fetched full SHA against the prior `ls-remote` observation before creating a local branch; all parent, diff, profile, clean-worktree, and remote-SHA checks still apply. No Activation is recorded before merge.

A trusted verifier requires the exact setup PR merged by the authenticated current repository admin, exact `.agent/project.json`, approved ADC, issuance-time trusted Required Check evidence pinned by exact Check Run IDs, and merge ancestry on the default branch before publishing approval and record comments. Each required check is selected from the latest matching Check Run created no later than the exact PR `merged_at`, ordered by `(created_at, Check Run ID)` so timestamp ties are deterministic.

That selected run must be completed successfully with `completed_at <= merged_at`; a pending or failed run at merge cannot be replaced by a later successful rerun. The record binds only these qualifying run IDs and timestamps, and historical reads revalidate those exact runs by ID.

<a id="req-f01-006"></a>
<a id="req-f01-006-historical-activation-pin"></a>
<a id="93-req-f01-006-historical-activation-pin"></a>
### 10.3 REQ-F01-006 Historical Activation pin

Phase validation resolves an existing Gate Selection to its exact historical Activation record, even after a successor Activation. Existing ADC, kind/phase labels, frozen work binding, receipts, and exact-subject checks remain mandatory.

<a id="94-runtime-ruleset-management"></a>
<a id="runtime-ruleset-management"></a>
### 10.4 Runtime Ruleset management

`delivery consumer-activation-preflight` is read-only. `consumer-activation-ruleset-plan --output PATH` requires a clean worktree and binds a canonical JSON plan to the committed profile, repository and owner IDs, default branch and current SHA, trusted check/App-ID pairs, current effective policy evidence, managed Ruleset identity/body, and open-PR impact. The plan includes the exact Ruleset payload, operation, blockers, and SHA-256.

`consumer-activation-ruleset-apply --plan PATH --approval-comment-id ID` revalidates the exact owner-authored, unedited two-line approval on Activation Issue #57, current repository/admin identity, all plan inputs, and readable policy sources before writing. A plan permits at most one repository Ruleset POST or PUT. After the write, runtime requires exact Ruleset detail and effective-policy readback before appending ownership evidence to #57. A lost or malformed response may be reconciled by exact fresh reads; an ambiguous state never triggers a second write or rollback.

HTTP 403 is unavailable evidence and never means unconfigured.

The internal `delivery consumer-activation-admin-plan` and `consumer-activation-admin-apply` continuations support only `isolated-gh-device`. A shared CLI/direct-runtime guard checks known Cloud, hosted, CI, SSH/remote markers, requires an interactive terminal with visible output, and requests explicit operator confirmation of local host control. Local Codex, local Claude Code, and owner-controlled local VMs use the same checks. This is an operational trust assumption, not cryptographic host attestation.

Device mode runs `gh auth login --hostname github.com --web --git-protocol https --insecure-storage` in a new private mode-0700 `GH_CONFIG_DIR` after the local challenge is visible, and strips all four ambient GitHub token variables from login and Admin API children. It never falls back to PAT, App, network-secret, ordinary saved `gh` auth, SDK, direct REST, or another writer. If local confirmation, device login, owner identity, repository Admin permission, or a complete policy source read fails, return blocked without policy writes.

Normal `gh` config remains unchanged; cleanup removes only the temporary directory and does not revoke the OAuth grant. Every Admin identity, permission, protection, Ruleset, and effective-policy read uses that same Admin client. Authentication does not supply the exact owner approval or authorize PR merge.

Consumer Activation and Issue #63 Owner operations retain their exact-scope V3 in-process chat confirmation. `PASES_OWNER_DECISION_V3` and `PASES_USER_REVIEW_DECISION_V3` use `chat_confirmed_gh_v1` to record operator-reported chat approval plus a GitHub-authenticated owner action; they do not prove a signed or cryptographically authenticated chat event. `approval_scope_sha256` binds the displayed scope but is not an attestation. The CLI cannot create V3 evidence. No vague continuation, assistant text, arbitrary JSON/file, or another chat without trusted transfer authorizes a write.

If a V3 host cannot provide the direct user-role event, report `CHAT_PROVENANCE_UNAVAILABLE` and make no V3 write. V1/V2 meanings and history remain unchanged. ADC, Ruleset, User Review, Setup PR merge, and PR #64 merge each have separate exact subjects; phase rebaseline remains automatic after approved ADC publication. Ordinary Issue V4 operator-reported CLI authorization is specified in §11 and does not alter those paths.

For `final_delivery.review_mode: solo_owner`, `consumer-activation-setup` and `consumer-activation-verify` use V2 setup, approval, and Activation records. V2 binds exact committed profile bytes, trusted Required Checks, Ruleset identity, and effective policy digest. V1 payload bytes and their `merged_at` effective time remain unchanged. Existing Gate Selections resolve through the strict Activation history prefix ending at their pinned record; new selection and successor issuance validate the full history.

<a id="issue-79-typed-correction-and-ordinary-merge-cli"></a>
<a id="10-issue-79-typed-correction-and-ordinary-merge-cli"></a>
<a id="verification-rework-and-ordinary-merge-commands"></a>
## 11 Verification rework and ordinary merge commands

For ordinary open same-repository Issues only, `python -m p_ases issue verification-rework ISSUE --repo OWNER/REPO --root ROOT --pr PR --plan PLAN.json --evidence FAIL.json --finding-id ID --reason TEXT` validates the current approved ADC, frozen worktree Binding, active Phase generation, open same-repository exact-head PR/base, canonical current Verification Plan plus complete normative requirement coverage and its Oracle/Test trace, and a matching unresolved V3 category-A or live-recomputed failed mandatory Verification receipt.

It refuses attention labels, prior User Review, B/C/D-only requests, a fourth correction, and incomplete/old-HEAD evidence. It records append-only `PASES_VERIFICATION_REWORK_INTENT_V1`, performs at most one complete-label replacement and records `PASES_VERIFICATION_REWORK_APPLIED_V1`. Unknown API outcomes are reconciled with direct/list/direct readback only. Untrusted public Issue comments do not constitute journal state. Existing authenticated collaborator records survive executor changes, including an unfinished Intent; original and successor authors remain separately evidenced.

`issue advance ISSUE verification` rejects an active pending correction Intent and requires a newer descendant commit after the latest Applied. Re-run all exact-HEAD technical gates without cross-HEAD caching before user review. A User Review session starts a separate authority boundary; the only later correction path is authenticated CHANGES_REQUESTED.

For ordinary `delivery owner-authorize-plan PR_MERGE`, supply `--target-issue`, `--pr`, `--head`, and current `--delivery-plan`, `--readiness`, `--verification`, `--acceptance`, `--self-audit`, `--independent-review`, and `--user-review-record` evidence, or `--target-issue` with `--from-records` in place of all the others ([REQ-AID-001](#req-aid-001)). Plan creation requires Final Delivery PASS and freezes its hash and subject plus the PR's base ref/SHA, title/body and merge method.

After the owner decision is published, its verified PR_MERGE carrier is not counted as a new user-review question; all actual feedback remains subject to exact-snapshot comparison. The merge needs its own plan. The owner approves it with the User Review whose request named this merge ([REQ-APR-003](#req-apr-003)), or separately; the final gate and base identity are rechecked before an at-most-once merge. Ordinary Issues use the V4 operator-reported CLI route in §11. #57/#63 retain their specialized flows.

<a id="issue-81-standard-host-owner-authorization-runtime"></a>
<a id="11-issue-81-standard-host-owner-authorization-runtime"></a>
<a id="owner-authorization-commands"></a>
## 12 Owner authorization commands

Owning Issue: [Issue #81](https://github.com/puchinya/ai-agent-workflow/issues/81)
Normative behavior: [Workflow specification, REQ-OAC-001–009](workflow-spec.md#issue-81-standard-host-owner-authorization)

For self-host Issue #81, `owner-authorize-plan USER_REVIEW_REWORK` distinguishes the immutable old session subject from the current ADC pointer, local bootstrap commit, and unchanged remote PR HEAD. The local commit must be the clean fixed-branch direct child of the exact old PR HEAD; its distribution mirrors, when required, must be produced by `python tools/build_dist.py`. Until exact plan approval, V5 readback, and `phase:execution` readback, no push is permitted. The push is issued at most once and followed by exact remote branch and PR-head reads.

A later invocation may report an already-pushed exact child as recovered after both refs confirm it; it does not push again.

If that exact V5 was already posted but the Phase write did not occur because the event was omitted from the typed evaluation snapshot, Issue #81 alone may use `USER_REVIEW_REWORK_RECOVERY`. Its plan binds the old plan and V5 comment/body/author/timestamps, old session/Readiness/feedback, current approved ADC, unchanged old remote PR HEAD, and the corrected direct-child source commit plus exact path/scope. Under ADC #7255561938, the plan also binds the sole allowed post-V5 feedback event, PR conversation comment #7253706085 (owner ID/type, created/updated time, body SHA-256, and URL).

Require exact direct/list/direct equality for this event, reject any other feedback drift, and include it with the old snapshot, the single original-plan PR review event carrying both remediation targets, and V5 in the full evaluation snapshot. The original feedback digest remains unchanged because that remediation review event is bound by the original plan and this comment is separately bound by the current ADC/recovery plan. A distinct direct approval permits one `PASES_USER_REVIEW_REWORK_RECOVERY_V1` `RECOVERY_AUTHORIZED` record.

Complete direct/list/direct readback is required before `user-review sync --recovery-plan` reevaluates the original V5 and performs the exact `user-review` to `execution` transition. This route never posts another V5 and never retries a possibly successful recovery decision or label write. Only after Phase readback may the same plan push that exact commit once. The recovery carrier is not a User Review result or merge authorization.

`delivery owner-authorize-plan OPERATION --output PATH` remains read-only and creates one canonical, create-only exact plan. For ordinary Issue plans, `ADC_APPROVE` binds the exact ADC bytes and requires no current pointer; `ADC_SUPERSEDE` binds the exact approved predecessor pointer and successor bytes. `USER_REVIEW` binds its exact session, readiness, ADC, PR HEAD, and prior complete feedback snapshot. `PR_MERGE` binds the exact PR HEAD, base, Final Delivery subject, and current Verification, Acceptance, Self-Audit, Independent Review, Required CI, and User Review evidence.

The output contains the request for the owner ([REQ-APR-001](#req-apr-001)).

After and only after the direct same-conversation approval described in REQ-OAC-001, `delivery owner-authorize-commit --plan PATH` consumes that plan and the same regular operation subject files used to build it. For a User Review or merge plan, `--from-records` finds them ([REQ-AID-001](#req-aid-001)). It requires the local approval record defined by [REQ-GRD-001](#req-grd-001). It accepts no consent flag, confirmation text, approval file, stdin consent, or claimed host/role/conversation fields.

The local record comes from host events or the owner's terminal and is not host attestation; the evidence channel therefore says `operator_reported_cli_v1` and makes no host-attestation claim.

For ordinary Issues, the Owner-decision record is a canonical `PASES_OWNER_DECISION_V4` comment on the target Issue. Its closed payload binds the repository and Issue, operation and exact subject digest, exact plan and operation-plan digests, approval-scope digest, optional PR/HEAD, configured owner ID, `operator_reported_cli_v1`, and predecessor comment ID.

User Review approval writes a separate canonical `PASES_USER_REVIEW_DECISION_V4` carrier on the target Issue, binding the exact review session, readiness, ADC, PR HEAD, feedback digest, plan, approval scope, owner ID, channel, and predecessor. `USER_REVIEW_REWORK` writes the dedicated V5 `CHANGES_REQUESTED` carrier with those historical session fields plus the current ADC pointer, source HEAD, remediation targets, and scope digest.

The fixed Issue #81 recovery writes `PASES_USER_REVIEW_REWORK_RECOVERY_V1` with `RECOVERY_AUTHORIZED`, binding the exact original V5 body digest and owner/timestamps, original plan and scope, corrected source, current ADC, old session/Readiness/feedback, and recovery-plan/scope digests. Neither V5 nor the recovery carrier can satisfy User Review approval or merge checks. V4/V5/recovery schemas are additive to V1/V2/V3 and do not reinterpret or rewrite those histories. #57 Ruleset/Activation and #63 legacy paths retain their existing carriers.

Immediately before each dependent write, the runtime rechecks repository/owner identity, authenticated GitHub actor, clean source HEAD, current Issue, exact plan and subject bytes, ADC pointer, Phase and Binding where required, and all existing operation-specific gates. ADC publication uses the existing ADC pointer writer. User Review sends the V4 decision through the existing exact-feedback evaluator. PR_MERGE invokes only the existing ordinary merge writer after Final Delivery PASS and an approval of this merge ([REQ-APR-003](#req-apr-003)). One plan writes one operation.

The decision carrier and each operation writer use at-most-once writes followed by exact direct/list/direct readback. If a response is ambiguous, `owner-authorize-resume` performs read-only reconciliation; it never repeats a possibly successful POST, pointer update, label update, or merge. A V5 rework decision is verified by `user-review sync/status`; only exact feedback and current subject readback may advance `user-review` to `execution`.

For bootstrap Issue #81, `owner-authorize-push` is limited to the exact approved `USER_REVIEW_REWORK` plan, its V5 decision, the execution-phase readback, and one clean direct-child commit; it pushes once without force and confirms both the branch ref and PR HEAD. If V5 is already present but the old Phase write did not happen, the separate `USER_REVIEW_REWORK_RECOVERY` plan/decision is verified by `user-review sync --recovery-plan`; the original V5 is not reposted. Recovery sync performs at most one exact label write after complete decision and V5 readback.

Recovery push requires that same exact plan, `RECOVERY_AUTHORIZED` record, execution-phase readback, and clean direct-child source. For ordinary PR_MERGE recovery, preserve open Issue V3 and #57/#63 paths. A canonical durable attempt intent must bind the exact plan and decision carrier; if GitHub shows that exact PR was merged by the configured owner at the authorized HEAD and its auto-close closed an ordinary target Issue, resume may read only the exact V4 decision and then must complete exact merge readback. This exception is read-only and does not authorize another merge attempt.

Without that intent and exact merged-PR evidence, closed-Issue owner-decision reads remain blocked. A #63 legacy `ADC_SUPERSEDE` plan with `target_issue_number=null` keeps its V3 result and status path. Missing or malformed history, duplicate or changed carriers, failed pagination, actor mismatch, scope drift, an untrusted Issue post, or any stale plan subject returns a bounded failure before the dependent operation. GitHub API reads and writes use only `gh` through `runtime/p_ases/github.py`; Git uses the existing boundary.

<a id="issue-71-local-v2-epoch"></a>
<a id="12-issue-71-epoch-2-predecessor-execution-records"></a>
<a id="artifact-roles-of-documentation-paths"></a>
## 13 Artifact roles of documentation paths

This section describes the historical epoch-2 migration. After the approved epoch-3 rebaseline in section 11, the epoch-2 V2 records remain immutable predecessor lineage and do not identify the current execution or Phase generation.

The original V2 execution epoch was a distinct identity, not an ExecutionBinding V1 row. Its GitHub Intent/Applied pair is durable historical lineage, and its local attachment was accepted only when the exact pair, ADC, branch, remote HEAD, and attachment digest matched. The initial epoch-2 Phase reader selected the V2 Applied comment ID and exact body digest. The current epoch-3 reader selects only the V3 active identity and Applied generation; PRBinding V4 and WorkCheckpoint V3 carry that active epoch digest for Readiness and Delivery.

Ordinary `work base/branch/bind/recover` cannot create or reconstruct either Issue #71 identity. Ordinary Issues continue to use ExecutionBinding V1, and Issue 63 continues to use its specialized adoption route.

The approved Artifact Impact Documents list is resolved by path root for Phase receipts: docs/specs paths are specification artifacts, docs/design paths are design artifacts, and docs/testing paths are test-oracle artifacts. docs/status paths remain status evidence and are not used as a Phase artifact role.

<a id="issue-71-epoch-3-phase-generation-and-rebaseline"></a>
<a id="13-issue-71-epoch-3-phase-generation-and-rebaseline"></a>
<a id="execution-epoch-reset"></a>
## 14 Execution epoch reset

issue phase-epoch-rebaseline 71 --root PATH is a dedicated, single-Issue bootstrap. It requires the exact approved ADC pointer and authorization marker, owner/repository/Issue identities, immutable predecessor records, exact frozen base, existing clean branch, absent remote branch, and exact full-label before-state. It appends an Intent, issues at most one complete-label replacement, verifies readback, appends the matching Applied record, and writes a canonical epoch identity plus workspace attachment. Recovery is read-only and never retries an ambiguous write.

This bootstrap cannot be used for another Issue or to recreate an ExecutionBinding.

For Issue #71, phase-evidence, current phase-generation lookup, and restart readers require the exact active epoch-3 identity and attachment. The Applied comment ID and body digest identify the active phase generation. The reader verifies the current ADC, complete Issue identity, branch/base lineage, local canonical files, and direct/list/direct Intent/Applied journal before issuing phase evidence. It does not select predecessor V1 Binding, epoch-2, READY, or Phase receipts as current. Ordinary Issues retain their V1 Binding route.

Issue #63’s sealed V1 adoption journal remains immutable compatibility evidence; its dedicated `phase_rebaseline.py` writer is retired, and active Phase operations use generic/current-only validation.

<a id="14-issue-71-successor-adc-phase-rework"></a>
<a id="phase-rework-after-a-successor-adc"></a>
## 15 Phase rework after a successor ADC

`issue phase-rework 71 --root PATH` applies or recovers the one approved verification-to-requirements transition. First application requires the five current-subject Verification Plan, Verification, Acceptance, Self-Audit, and Independent Review inputs; the command recomputes Review Readiness at the exact local/remote PR #75 HEAD before writing. It requires a clean descendant bootstrap of the fixed baseline and exact allowlist. The append-only Intent binds current ADC, Readiness, Issue, PR, epoch-origin and Phase identities.

The command performs at most one complete-label replacement and appends Applied only after exact readback. Recovery never resends an ambiguous write. The Applied comment becomes the active Phase generation; the epoch-3 digest and attachment remain rooted at their original ADC. No other Issue can use this route.

<a id="issue-71-main-integration-current-base"></a>
<a id="15-issue-71-main-integration-and-effective-base-evidence"></a>
<a id="main-integration-and-effective-base-evidence"></a>
## 16 Main integration and effective-base evidence

The Issue #71 execution epoch retains its original frozen origin A. Each current-ADC-authorized integration edge is represented by a separate immutable Evidence V2 comment and PRBinding V6; it does not rewrite the epoch, predecessor Binding, or Phase history. The first edge is V4→V6 and later edges are V6→V6, each naming the exact predecessor proof. The historical reader validates immutable edge references without reapplying the current ADC or live PR base; the current resolver validates only the latest proof against the live subject.

The evidence reader recomputes the current ADC marker, PR subject, ordered merge ancestry, tree, and canonical path-set digests from source facts. If PR ensure sees a base beyond the frozen origin, it validates immutable history first and delegates current-ADC Binding advancement to the integration writer; that writer validates the exact current ADC and live subject before appending. Strict current resolution remains required after the successor Binding is written, while frozen-base PR ensure continues to use strict history resolution up front.

The writer requires an active generic epoch, an open same-repository non-draft PR in execution or verification, no active User Review session for the exact PR HEAD, and a clean worktree. It creates the Evidence V2 comment once, reads it back directly and through the Issue comment list, appends the V6 Binding, then appends WorkCheckpoint V3. Each append is read back before the next step. Exact completed retries are read-only. A confirmed partial operation may append only its exact missing successor; ambiguous writes are never repeated.

After a completed operation, a current-ADC-authorized first-parent descendant may append a new V6 Binding and WorkCheckpoint for the same immutable evidence only after the current PR subject and exact evidence payload are revalidated; it never creates another evidence comment or changes the effective-base edge. The integration writer does not change Phase or create a normal Phase receipt.

For the Issue #71 continuation, the historical `PASES_MAIN_INTEGRATION_AUTH_V3` marker and its 83-path digest remain immutable evidence for the completed integration. The separate `PASES_MAIN_INTEGRATION_CONTINUATION_AUTH_V1` binds the approved current ADC and its 88-path artifact scope, direct predecessor ADC, existing Evidence V2, predecessor PRBinding V6, and live Issue/PR/base/branch/epoch/HEAD. It reuses the existing evidence and appends only the current ADC PRBinding V6 successor and WorkCheckpoint V3.

The continuation does not create another merge or evidence comment, change Phase, or mutate Issue state; the historical 83-path scope is never treated as the current 88-path allowlist.

The continuation marker is one canonical JSON object with an exact field set. Its operation ID is `SHA256(b"PASES_MAIN_INTEGRATION_CONTINUATION_AUTH_V1\0" + canonical_json(marker_without_operation_id))`. Before a local write, the reader verifies the current approved ADC pointer, exact 88-path artifact list, byte length and SHA of the owner-authored direct predecessor ADC through direct/list/direct reads, preservation of the predecessor's AUTH_V3 marker, the existing Evidence V2 through its pinned comment ID and digest, and the exact predecessor V6 Binding.

It then checks the active epoch, open Issue and PR, single deferred-close association, current base and branch refs, and the pinned observed HEAD. First-parent descendants from the predecessor Binding must reach the live clean PR HEAD; every commit is checked for deletions or renames, and all changed paths must remain inside the current ADC allowlist. The resolver accepts only the resulting current-ADC V6 Binding that still points to the immutable Evidence V2. An exact retry reuses an already written Binding or checkpoint; changed subjects fail closed before another write.

PR ensure, Verification, Acceptance, Readiness, Final Delivery, merge preflight, and User Review start share the same effective-base resolver. A base change beyond the latest authorized edge is rejected unless a later current ADC separately authorizes it. Activation current-base evidence remains a separate schema and route. Final Delivery V4 is additive; V1–V3 retain their prior canonical forms.

<a id="generic-owner-recovery-plan-and-apply"></a>
<a id="16-generic-owner-recovery-plan-and-apply"></a>
## 17 Generic Owner Recovery plan and apply

`python -m p_ases recovery plan ISSUE PR TARGET_PHASE --blocker TEXT --expires-at UTC --output PATH` performs a read-only snapshot and creates a canonical OWNER_RECOVERY authorization plan. It records exact available repository/Issue/PR/branch/HEAD/base/epoch/Phase/labels/current-ADC facts, blockers, allowed paths, target Phase, expiry, one-use limit, and prohibited operations. Planning does not require Verification, Acceptance, Review, or Readiness to pass; unavailable facts are explicit and unstable identity cannot authorize a write.

An invalid current ADC pointer or referenced body may be recorded as unavailable, but Recovery planning does not repair it.

`python -m p_ases recovery apply --plan PATH --approval-comment-id ID` revalidates the exact canonical plan, direct Owner Decision V4, subject and scope digests, expiry/use limit, clean workspace, current Issue/PR/ADC/epoch/branch/HEAD/base/Phase/labels, and target. If current ADC verification or active-epoch readback fails, apply blocks before writing an Intent, changing labels, or appending an Applied root. Recovery apply does not restore or supersede an invalid ADC pointer/body; that requires a separately authorized canonical ADC repair route.

The V4 decision may come from the in-process direct-chat channel (`operator_reported_chat_v1`, OWNER_RECOVERY only) or the standard-host operator channel (`operator_reported_cli_v1`); both bind the same plan, subject, scope and authenticated owner. A nonblocking OS lock serializes each operation ID across concurrent callers; a competing process stops before any GitHub write, and the kernel releases the lock if its holder exits. The current-epoch reader rejects every unmatched Recovery record by default.

Only the Recovery writer may read through one newest unmatched Intent when its operation ID exactly matches the locked plan; the pending Intent does not become the active root. It appends one Intent, performs at most one exact authorized phase-label transition, and appends one Applied root with direct/list/direct readback. Local attempt-state bytes are flushed before atomic replacement; POSIX also flushes the parent directory, while Windows uses `MoveFileExW` with `MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH`.

A complete operation is a read-only NOOP; uniquely evidenced partial completion resumes only its next missing step. Ambiguous writes are never retried. The result is `RECOVERY_AUTHORIZED` with quality status `NOT_RUN`; it is not a Phase receipt or Verification, Acceptance, Self-Audit, Independent Review, Readiness, or User Review PASS. It cannot authorize merge, Ruleset/Admin, Setup PR merge, Activation, Issue close, release, or tag push.

For every canonical ordinary Issue, the canonical `ADC_SUPERSEDE` route can repair a missing or changed named ADC comment when the current approved pointer journal itself is valid. A target must be an open same-repository non-PR Issue of kind single or child ([REQ-KIND-001](workflow-spec.md#req-kind-001)) and must not be a bootstrap Issue; the special #57/#63 routes remain separate.

The exact owner plan binds the approved predecessor pointer, complete direct/list/direct observations of its pointer record and named comment, the observed body digest/length or missing state, the exact successor ADC bytes, plan digest, and approval-scope digest. A separate exact `ADC_SUPERSEDE` Owner Decision is required. Before each publication step, the runtime rechecks the observation; it appends the successor ADC and pointer record through the existing writer and never edits or deletes damaged comments or pointer history.

Malformed, competing, edited, duplicated, incomplete, drifting, foreign-authored, or otherwise ineligible subjects block before publication. This route does not create an OWNER_RECOVERY root, change Phase labels, or grant a general force operation.

<a id="issue-88-immutable-object-reads-and-performance-regression-controls"></a>
<a id="issue-88-shared-immutable-git-object-reads-and-performance-regression-controls"></a>
<a id="shared-github-and-git-object-reads"></a>
## 18 Shared GitHub and Git object reads

Owning Issue: [Issue #88](https://github.com/puchinya/ai-agent-workflow/issues/88). Related design: [DES-PERF-001–005](../design/runtime-design.md#issue-88-immutable-object-reads-and-performance-regression-controls). Test Oracles: `ORA-PERF-001–005`.

Issue #88 reduces repeated GitHub reads of immutable Git objects during P-ASES gates while keeping each gate's live-state checks and evidence meaning intact. The requirements cover Readiness, Verification, Acceptance, Phase receipt reissue, and implementation-scope record validation.

<a id="req-perf-001"></a>
<a id="req-perf-001-immutable-object-reuse"></a>
### 18.1 REQ-PERF-001 Immutable object reuse

Within one command operation, after a repository-scoped immutable commit, tree, or blob object has been fetched and fully verified, another read of that same object through the shared context performs no additional network fetch. Reads of common trees and blobs are shared across paths and commits, and simultaneous requests for the same key share one in-flight fetch. Reuse is bounded by a finite cache. Failed, incomplete, or malformed responses are not retained as successful objects. Mutable refs are not cached.

<a id="req-perf-002"></a>
<a id="req-perf-002-shared-operation-context-and-evidence-identity"></a>
### 18.2 REQ-PERF-002 Shared operation context and evidence identity

Each in-scope command operation shares one immutable-object read context across its Readiness, Verification, Acceptance, Phase receipt, or scope-validation steps. Parsed requirement and traceability results may be reused only when the complete ADC digest, commit ID, effective-scope digest, artifact role, path, and scope cutoff all match. Evidence computed for one subject or gate cannot establish a PASS for a different subject or evidence basis.

<a id="req-perf-003"></a>
<a id="req-perf-003-live-state-and-object-validation-guarantees"></a>
### 18.3 REQ-PERF-003 Live-state and object-validation guarantees

Except for the sharing and local Git objects defined by [REQ-PERF-006](#req-perf-006) and [REQ-PERF-007](#req-perf-007), and the combined reads defined by [REQ-PERF-010](#req-perf-010) and [REQ-PERF-011](#req-perf-011), the optimization preserves every existing live read of mutable Issue, pull request, ADC pointer, comment history, permission, label, and branch HEAD state, including direct/list/direct comparison and readback around writes.

It preserves rejection of symlinks at every path level, submodules, non-regular leaves, path-identity and digest mismatches, truncated or malformed trees, cross-repository objects, and subject drift. The exact commit/path contents response is independently checked against the resolved regular tree entry before a path is cached. Cache reuse is confined to the same client and authentication configuration. GitHub read concurrency has a fixed upper bound of eight or fewer, respects rate-limit and Retry-After responses, and fails closed with a reason on timeout, permission failure, or API failure.

GitHub writes are not parallelized.

<a id="req-perf-004"></a>
<a id="req-perf-004-operation-diagnostics-and-progress"></a>
### 18.4 REQ-PERF-004 Operation diagnostics and progress

An in-scope command can report wall-clock duration, GitHub GET count by endpoint class, immutable-object cache hits and misses, Git subprocess count, and history-record count. Progress reports the processing stage and relevant target count. Diagnostics use stderr or an existing diagnostic channel without changing machine-readable stdout schemas and without including secrets or comment bodies.

<a id="req-perf-005"></a>
<a id="req-perf-005-measured-performance-and-evidence-parity"></a>
### 18.5 REQ-PERF-005 Measured performance and evidence parity

The implementation records before-and-after measurements from the same fixed #86-scale history fixture and environment, including immutable-object fetch count, total GitHub GET count, and wall-clock duration. An immutable-object fetch reduction of at least 80 percent is the target; the measured result and category breakdown are reported, with an explanation when the target is missed. No timing or reduction is claimed before measurement. On complete normal fixtures, gate verdicts, subjects, and evidence digests remain equal. Negative conditions retain their rejection outcomes and write counts.

Measurements use fixed fixtures; any live repository reads are read-only and do not alter Issue #86 or #85 history.

<a id="req-perf-006"></a>
<a id="req-perf-006-shared-reads-within-one-verification-pass"></a>
### 18.6 REQ-PERF-006 Shared reads within one verification pass

Phase receipt collection and Issue Phase advance may share an identical REST GET inside one read-only verification pass. Every mutable response used more than once is fetched again after the last check of that pass and compared with the shared response. Any difference, missing response, rate limit, or API failure blocks the pass. Only repository counters and push timestamps that do not identify a repository are left out of the comparison. A change that is reverted before the closing read is not detectable and is outside this guarantee.

A pass permits no GitHub write and never outlives its own evidence. The full check before a write and the readback after it are separate passes. A later pass may receive endpoint names from an earlier pass and fetch them again with at most eight parallel reads. It receives no response, except as defined by [REQ-PERF-011](#req-perf-011). Verification rules, verdicts, receipt schemas, receipt bytes, and approval boundaries do not change.

Within one CLI command, a repeated GET is still sent to GitHub, with the ETag of the body that the same client received for the same endpoint and authentication configuration. The client may return that body only when GitHub answers 304 to that request. Any other answer replaces or discards the held body. A failure, rate limit, missing header, or unrequested 304 never returns a held body. Bodies and ETags are kept in memory only and are not shared between clients or commands.

A command may read an exact commit, tree, or blob from its selected checkout instead of GitHub. The checkout origin must name the same repository, a remote-tracking branch must contain the commit, and each object's recomputed Git object ID must equal the requested SHA. The commit hash then authenticates the whole path to the blob. Any other case reads GitHub with the existing checks. Mutable state, including Issues, comments, approvals, labels, pull requests, and branch HEADs, is never read from local storage.

<a id="req-perf-007"></a>
<a id="req-perf-007-verification-passes-for-every-slow-operation"></a>
### 18.7 REQ-PERF-007 Verification passes for every slow operation

Every read-only check of a slow CLI operation runs in a verification pass as defined by [REQ-PERF-006](#req-perf-006). This covers Owner exceptions, Recovery, Owner Decision publication, ADC publication, epoch transitions, rework, main integration, User Review, pull request merge, and Issue closure. Inside one pass, an identical GitHub GET and an identical remote branch read each run once and are shared.

A shared mutable result that is used more than once is read again before the pass ends and compared. A remote branch SHA is mutable. After a merge, GitHub recomputes the mergeability and update time of the pull request. Only for a pull request that is already merged, these computed fields are left out of the comparison; its state, HEAD, base, and merge commit are compared. A difference, a missing result, or a failed read blocks the pass. A check that evaluates its evidence twice reads and compares every shared mutable result between the two evaluations.

A check that requires the GET-only client keeps that client unmodified, and its shared reads still go through it. A pass permits no GitHub write and no push, and no result crosses a write. Each operation keeps its separate complete check before the first write and its readback after every write. Write-once records and the rule against retrying an ambiguous write do not change. Direct/list/direct order applies as defined by [REQ-PERF-011](#req-perf-011).

<a id="req-perf-008"></a>
<a id="req-perf-008-read-name-hints"></a>
### 18.8 REQ-PERF-008 Read-name hints

An operation may save the names of its reads in the ignored `.p_ases/state/` directory of the selected checkout. A name is a repository-scoped GET endpoint or a remote branch ref. The file contains no response, SHA, verdict, approval, comment text, or credential. A later pass of the same check, in the same command and for the same Issue, may read these names first, with at most eight parallel REST reads. Names of other checks or commands are not used. A mutable result that was read early is read again before the pass ends, even when only one check used it.

The file is never evidence and grants no authority. A missing, malformed, oversized, or symlinked file, or a file for another repository, is ignored, and the operation reads normally. A name that no check uses has no effect on the verdict, also when its read fails. Failure to save the file does not change the result of the operation.

<a id="req-perf-009"></a>
<a id="req-perf-009-operation-inventory-and-targets"></a>
### 18.9 REQ-PERF-009 Operation inventory and targets

An inventory records every CLI operation that reads GitHub, with its wall time, GET count, repeated GET count, and the reason when it is not optimized. Measurements state the environment and whether writes were refused or simulated in memory.

For each operation measured as slow before this change, the targets are at most 50 percent of the former GET count and at most 45 seconds. A missed target is reported with its breakdown and is not reported as met. Verdicts, subjects, record bytes, and the kind and order of writes remain equal for the same input.

<a id="req-perf-010"></a>
<a id="req-perf-010-combined-reads-of-live-github-state"></a>
### 18.10 REQ-PERF-010 Combined reads of live GitHub state

A verification pass of a CLI command reads live GitHub state with combined GraphQL queries instead of one REST request per resource. This covers the repository, branch heads, Issues and their labels and comments, pull requests with their files, commits, and reviews, and check runs. The queries are read-only and use the existing transport in `github.py`.

A combined result is converted to the names, types, and values of the REST response, for the fields that the verifiers use. The converted value is equal to the REST value. A field that is not converted is never reported as absent: the runtime reads the REST resource, confirms that it agrees with the converted value, and returns its field, or the check fails. A check that uses a converted row as a whole, for example for a digest or a copy, receives the complete REST row. Two rows are equal when their converted fields are equal.

An error, a missing object, an author or commit that cannot be identified, a count that does not match, or an incomplete list makes that part of the result unusable. A list of comments with more than 100 entries is read to its end, and it is used only when every page reports the same count and the IDs are complete and in order. An unusable part is read through REST with the existing checks. A failed combined read is never treated as a missing resource and never as success.

The authenticated identity, collaborator permissions, branch protection, Rulesets, Actions jobs, commit comparisons, and every other resource outside the list above are read through REST.

<a id="req-perf-011"></a>
<a id="req-perf-011-read-boundaries-around-writes"></a>
### 18.11 REQ-PERF-011 Read boundaries around writes

A pass reads its state, verifies it, and then reads every mutable result that a check used once more and compares it. A difference, a missing result, or a failed read blocks the pass, and no dependent write follows. This closing read comes immediately before a write that depends on the pass. State is read anew after a write.

The values of a successful closing read may start the next pass of the same command, repository, and authentication configuration when no GitHub write and no push was attempted in between. The next pass reads and compares each value it uses again before it ends. An attempted write or push discards these values, whether it succeeds or not.

Clients with the same authentication configuration may receive these values from each other. Each client then performs its own closing read, under its own restrictions. A Git object and the comparison of two full commit SHAs cannot change. They are read once and shared until the next attempted write or push.

The checks before a write and the readback after it, including owner identity, owner decision, and Phase receipt checks, run inside passes. One combined read replaces the comparison between the list and the direct response of an existing comment. A comment that first appears after a write of the same command is also read directly through REST, and the list and direct responses must agree. An edit, a deletion, or a new comment is detected by the closing read.

A completed Actions job is read once per command. Its identity, result, and times must equal those of its check run, and every later pass reads that check run again. A change that is reverted before the closing read stays outside this guarantee.

<a id="req-perf-012"></a>
<a id="req-perf-012-access-counts-and-targets"></a>
### 18.12 REQ-PERF-012 Access counts and targets

A command can report its combined reads, their GraphQL cost, its REST GETs, and its reads that a combined result served. The status document records the REST GETs, the counted GETs, and the GraphQL requests and cost before and after the change for every operation listed in Issue #98, and for the other operations that read GitHub.

For each operation listed in Issue #98, the targets are at most 20 percent of the requests before Issue #96, with REST and GraphQL requests added together, and at most ten counted GETs. `delivery readiness` uses at most nine counted GETs. A missed target is reported with its breakdown. Verdicts, subjects, record bytes, and the kind and order of writes remain equal for the same input.

<a id="issue-85-owner-exception-and-recovery"></a>
<a id="owner-exception-and-recovery"></a>
## 19 Owner Exception and Recovery

This section adds bounded exception operations and independent recovery diagnostics to the generic P-ASES runtime. It does not change ordinary Retry, `recovery plan/apply`, Verification, Acceptance, Independent Review, Readiness, User Review, Final Delivery, or the existing PR merge gate. All routes select their live repository, Issue, PR, branch, HEAD, base, ADC generation, and evidence from validated records; they do not route by fixed Issue number or branch name.

<a id="req-oex-001"></a>
<a id="req-oex-001-separate-action-plans"></a>
### 19.1 REQ-OEX-001 Separate action plans

Continuation may be planned before a PR exists when the exact Issue, published branch, HEAD and base can be independently verified. The runtime checks the complete PR history for that branch. The Owner Decision binds the plan containing these refs. Completion and merge still require an existing PR.

Exception plans require a verified active execution epoch. A V1 ExecutionBinding or missing or invalid epoch cannot consume an exception through ordinary re-entry; planning blocks before any write. Restore the epoch or obtain separate authorization for a supported rebaseline or migration. A V1 Binding is never converted implicitly.

At any supported active lifecycle Phase, the runtime can present independently executable, read-only plans for ordinary Retry, ordinary Recovery, exception continuation, exception completion with merge, and exception completion without merge. Each plan identifies the exact repository/Issue/PR/branch/HEAD/base and ADC generation, requested action and target Phase where applicable, affected gates and their observed results, reason, residual risks, allowed paths, expiry or one-use limit, and prohibited operations.

Planning does not require Verification, Acceptance, Review, Readiness, or other quality gates to pass. A plan is a proposal and creates no authority or remote mutation. The existing ordinary Recovery plan retains its Phase-reentry meaning.

<a id="req-oex-002"></a>
<a id="req-oex-002-exact-exception-continuation"></a>
### 19.2 REQ-OEX-002 Exact exception continuation

An exception Intent records the time of its own publication, not the time of the approved plan. Approval may follow planning by any interval within the plan's expiry. A resumed operation keeps the `created_at` of its existing Intent.

Planning may observe a passing gate or no gates. A passing observation grants no waiver. After an authorized continuation, each descendant commit must remain within the exact allowed paths. A merge or an unlisted path requires new authorization. Required GitHub checks must match the configured App identity when one is specified.

When an explicitly authorized execution epoch marks prior Binding provenance `UNVERIFIED`, pre-epoch Phase receipts remain historical records. Reissue uses a verified complete chain from the active epoch and never treats those historical receipts as authority.

Consumer recovery and exception authorization resolves the repository and user owner IDs from GitHub and requires the Issue's verified Gate Selection before using them. The exact plan and decision bind those IDs. Production-only historical Issue restrictions apply only to the production repository. Exception path checks include both sides of a rename.

Quality evidence is evaluated for the current Issue, PR, ADC, HEAD and frozen Verification Plan. A current PASS cannot be waived. Valid FAIL, BLOCKED and CONCERNS results remain unmet and their record and subject digests are included in the plan. Historical results and invalid evidence are reported separately.

Applying an exception-continuation plan requires one authenticated repository Owner decision through the existing versioned exact-plan Owner Decision path. The decision binds the canonical plan digest, approval-scope digest, live subject, operation, target Phase, gates being waived, and allowed paths; it expires or is consumed after one use. Missing, indirect, wrong-actor, wrong-operation, reused, expired, changed, or drifted authorization fails before mutation. A successful operation emits a typed exception record and resumes the ordinary workflow at the plan's exact re-entry point.

Each waived gate remains `WAIVED` or `FAILED` in exception evidence and never becomes `PASS`; subsequent ordinary gates evaluate normally against the then-current subject. Historical ADCs, Bindings, Phase receipts, gate selections, reviews, and Owner decisions remain unchanged.

<a id="req-oex-003"></a>
<a id="req-oex-003-separated-exception-completion"></a>
### 19.3 REQ-OEX-003 Separated exception completion

Exception completion without merge records the exact PR disposition and residual risks, and does not report `DELIVERED`, User Review approval, or a normal quality PASS. Any PR close or Issue close is a separate operation with its own exact current-subject authorization.

Exception completion with merge requires a separate exact `PR_MERGE` Owner Decision bound to the repository, Issue, PR, branch, HEAD, base, unmet gates, risks, and follow-up record. It uses the existing GitHub merge endpoint and preserves repository permissions, branch protection, required checks, and mergeability requirements; no force merge or Admin override is permitted. Issue close requires a further distinct explicit authorization and a fresh readback proving that the authorized PR merge succeeded for the same subject.

A rejected write, ambiguous result, or subject drift blocks every later write; ambiguous merges are reconciled by reads and are never retried. The ordinary PR_MERGE plan and its full Final Delivery requirements remain unchanged.

<a id="req-rec-001"></a>
<a id="req-rec-001-independent-read-only-diagnostics"></a>
### 19.4 REQ-REC-001 Independent read-only diagnostics

A bounded recovery diagnostic remains available when ADC, Binding, active epoch, Verification, Acceptance, Independent Review, or Readiness evidence is missing, malformed, conflicting, or inaccessible. It probes independently readable sources and reports each item as verified, missing, invalid, conflicting, unavailable, or untrusted, with provenance and the smallest safe next Owner action when determinable. A failed normal validator cannot suppress the diagnostic.

Diagnosis does not write Issues, PRs, refs, policy, files, labels, or evidence, and does not infer approval, repair authority, or a quality result.

<a id="req-adc-001"></a>
<a id="req-adc-001-authorized-append-only-pointer-repair"></a>
### 19.5 REQ-ADC-001 Authorized append-only pointer repair

Preserve the existing `ADC_SUPERSEDE` repair for a valid approved pointer whose named ADC comment is missing or changed. Add a distinct exact-plan repair for a damaged or untrusted pointer journal only when the runtime can establish a stable same-repository Issue identity, complete direct/list/direct observations of the relevant pointer history, and a last independently verifiable approved anchor. The repair plan binds those observations, the exact proposed successor ADC bytes and digest, the replacement pointer, and the exact append-only repair record.

A separate authenticated Owner Decision authorizes this operation only. The writer rechecks the complete observation before each append, records durable intent, and verifies exact readback. Unknown identity, missing anchor, incomplete or competing history, unstable observations, candidate/scope drift, missing authorization, or ambiguous publication stops without claiming recovered approval. Existing comments and pointer history are never edited or deleted, and historical approval is never reconstructed.

<a id="req-jrn-001"></a>
<a id="req-jrn-001-write-once-recovery-journals"></a>
### 19.6 REQ-JRN-001 Write-once recovery journals

Every new remote write uses an operation-specific canonical plan, persistent append-only Intent/Applied evidence, a per-operation process lock, durable local attempt state, and direct/list/direct readback. An exact completed retry is a read-only `NOOP`. Only a uniquely proven partial operation may resume its next missing step. A possibly successful ambiguous write is reconciled by reads and never resent. Restart, concurrent process, exhausted retry budget, changed scope/subject/HEAD/base/ADC, and conflicting or duplicate records fail closed before dependent writes.

Merge, close, pointer repair, and exception receipt writes cannot be duplicated.

When both local execution epoch files are missing, `issue phase-epoch-rebaseline ISSUE --root PATH --restore-local` may recreate them from the published records. It requires exactly one owner-authored, unedited Intent/Applied pair whose list and direct reads agree. The pair must reproduce its own epoch ID and match the repository, Issue, branch and frozen base. Its origin ADC must belong to the verified chain of the current approved ADC. At least one published receipt of the active Phase generation must name the same binding digest, and no receipt of that generation may name another.

Restoration creates the two local files only. It never writes to GitHub, changes labels or starts another epoch, and an exact retry is `NOOP`. One missing file, a current V1 Binding, or a missing, duplicate, edited or mismatched record blocks. Quality evidence is not restored and must be collected again at the current HEAD.

<a id="req-int-001"></a>
<a id="req-int-001-successive-base-advance-continuation"></a>
### 19.7 REQ-INT-001 Successive Base Advance continuation

When the base advances before the first PR, the runtime may create and bind the PR only after verifying the frozen base is an ancestor of both the live base and the exact branch HEAD. The initial observed base and originating execution binding are recorded in a distinct PRBinding schema. This observation does not assert that the newer base is merged into the branch. A later base change requires separately verified continuation evidence. Historical bindings remain immutable.

The generic Base Advance continuation supports multiple successive approved ADC generations and PR HEADs while preserving every prior Evidence comment and its original bytes. It distinguishes the ADC generation that created immutable evidence from the exact direct-predecessor ADC that authorizes a continuation; it does not rewrite or reinterpret historical proof. Effective base, PR, branch, commit lineage, path allowlist, and current binding are verified from live records for each continuation.

Self-host recovery uses the same generic routes and cannot let a missing or broken gate approve its own repair. No Issue-specific exception or continuation writer is added.

<a id="req-urr-001"></a>
<a id="req-urr-001-review-reconfirmation"></a>
## 20 REQ-URR-001 Review reconfirmation

Reject owner plans that cannot pass publication preflight. After new feedback, keep the previous approval stale until a separately authorized, append-only reconfirmation binds the unchanged subject, preceding approval and complete current feedback. Reject replay, changed identity, unresolved threads, change requests, edited or deleted feedback and HEAD or ADC drift. Final Delivery must recheck the latest approval and full feedback.

For an in-scope rework decision, retain the prior approval and its unchanged feedback, and bind the complete current feedback including the new owner request. Reject missing or edited historical evidence and later unapproved changes.

Each reconfirmation must use feedback, plan and approval scope digests unused by any prior approval in the session. Compare the saved snapshot bound by the preceding approval with current events by identity and complete content. New events may share the approval timestamp. Missing or inconsistent saved evidence blocks reconfirmation.

Current change requests and unresolved threads from verified repository participants prevent approval during planning, reconfirmation and final evaluation. Apply REQ-WF-008 to verify the owner or a human with write, maintain or admin permission. Exclude verified nonparticipants from decision-like comments and approval authority. Fail closed when permission cannot be verified. Owner approval remains restricted to the owner. Native GitHub merge restrictions remain a separate gate.

External-reviewer mode retains formal evidence from the explicitly authenticated reviewer while excluding unrelated verified nonparticipants from feedback and thread decisions.

Exclude verified nonparticipants from reserved User Review carrier histories before parsing. Apply this boundary to approval, rework and recovery readers and publishers. Malformed eligible records and owner identity mismatches remain blocking.

For V3 skipped Ruleset setup, bind the existing separate PR_MERGE decision to the exact repository owner, Activation Issue, setup PR HEAD, base and PR content. The setup PR must leave the Activation Issue open. Verify trusted checks and an independent approval on the exact HEAD before merge. This path supports the verified consumer repository identity without changing the pinned V2 history.

<a id="issue-101-process-guards"></a>
<a id="process-guards"></a>
## 21 Process guards

These requirements stop procedural mistakes before they reach GitHub. They add to the existing approval, audit, and review gates and replace none of them.

<a id="req-grd-001"></a>
<a id="req-grd-001-recorded-approval-order"></a>
### 21.1 REQ-GRD-001 Recorded approval order

For an ordinary Issue, an owner decision is written only when the local records show this order: the plan was created, the exact plan was presented, and the owner's next message or the button of its dialog ([REQ-APR-004](#req-apr-004)) approved it. `delivery owner-authorize-plan` and the recovery plan commands register the plan and return the request for the owner ([REQ-APR-001](#req-apr-001)). The registration stores this text with the plan SHA and the approval-scope SHA.

It refuses a text that an earlier plan for the same Issue and operation already has, so each text belongs to exactly one plan.

The host reports the end of an answer and each message of the owner. When the agent finishes an answer, the answer counts as a presentation if it contains the complete, unchanged request text of exactly one registered plan. Only line ends and the spaces before them may differ. When the owner sends the next message in the same session, it counts as an approval if the whole message equals one of the existing approval phrases. A scheduled prompt or a subagent report can also arrive as a message, so no part of a longer text is accepted.

The runtime does not read the conversation file and does not store the text of a message. It stores the SHAs, a digest of the session identifier, digests of the two messages, and the times.

`delivery owner-authorize-commit` stops before any GitHub access when the record is missing, is incomplete, belongs to another plan, or cannot be verified. It also stops when an approval came before the presentation, after another answer, or after an answer with more than one plan. The error names the reason and the next step. No option or environment variable skips this check.

While a presented plan waits for a reply, an answer that does not present it is held back once, and the agent is told to present the plan again. A host with the question dialog also holds back a presentation as text ([REQ-APR-004](#req-apr-004)). This wait ends when the owner approves the plan, sends a rejection phrase, the source HEAD changes, or a newer plan for the same Issue and operation is registered.

When hooks are not available, the owner runs `delivery owner-authorize-confirm --plan PATH` in their own terminal. It shows the presentation, reads the reply, and records the approval. A rejection phrase ends the plan, as it does in a conversation. In a conversation it also withdraws every approval that the owner gave in the same conversation. This includes a recorded User Review whose merge is still open. A completed write does not change. A damaged local record does not stop the withdrawal of the others, and the hook reports it.

A rejection of a merge plan also withdraws the approval of the User Review that would permit this merge. The command refuses to run without an interactive terminal.

For an ordinary Issue, `adc publish --state approved` requires the matching owner decision for the exact ADC bytes. It stops when the Issue kind cannot be decided or a `kind:*` label contradicts it ([REQ-KIND-004](workflow-spec.md#req-kind-004)), so a wrong or missing label cannot hide this requirement. The existing special routes of this repository, Issues 57 and 63 and the bootstrap Issues, do not change. The schema and bytes of GitHub records do not change. These local records prevent procedural mistakes. They are not host attestation and do not stop deliberate falsification.

<a id="req-grd-002"></a>
<a id="req-grd-002-scope-check-before-commit-and-push"></a>
### 21.2 REQ-GRD-002 Scope check before commit and push

On a branch that is bound to a P-ASES Issue, a commit and a push stop when they contain a path outside the approved edit scope. Before a commit, every staged path is checked. Before a push, every path that differs between the start commit of the work and the pushed commit is checked. Both sides of a rename count. The check uses the same scope rules as the final scope audit.

The check reads only Git and a local scope snapshot. It does not read GitHub. The runtime writes the snapshot after `work bind`, `issue scope-record prepare`, `issue scope-record finalize`, and a successful `adc preflight --current-worktree`. The snapshot names the ADC SHA and the digest of the work binding. A missing, damaged, or outdated snapshot stops the commit and the push. The message lists the paths outside the scope, or the reason, and names the command that registers scope or refreshes the snapshot.

`project guard install`, `status`, and `uninstall` manage the two Git hooks. Installation never replaces a hook that P-ASES did not write, and it does not change a repository that uses `core.hooksPath`. Removal deletes only P-ASES hooks. A branch without a binding is not checked. When the runtime that the hook names no longer exists, a bound branch stops and an unbound branch continues.

A local hook can be skipped with `--no-verify`. The push check then finds the commit, and the existing scope audits in Verification and Readiness remain the last check.

`issue scope-record prepare` refuses a plan when it can show that `finalize` could never complete it. A planned specification, design, test specification, or test source needs a link in `docs/testing/traceability.md`. A planned runtime module needs an entry in the mapped design section. `prepare` also needs every other file that `finalize` checks, for example an approved module that does not exist yet. `finalize` accepts changes of the planned paths only, so everything else must already be in the basis commit.

When no evidence commit can pass, `prepare` stops before the first write to GitHub and names what to commit first. Planned files under `dist/` also need another planned edit that can change them, unless the committed `dist/` tree is outdated. An edit under `tests/`, `docs/status/`, or `docs/testing/` cannot do this. They also need the generator `tools/build_dist.py`. A plan with files under `dist/` must contain each generated file that is a copy of one planned file. The message names the files to add to the plan. A copy that stays the same when its file moves is not required.

This check assumes that each planned edit changes the copied content, so a plan for a change of only the file mode can be refused. `prepare` leaves every other case to `finalize`: a generated file that joins several files, a planned generated file that will not change, a plan that edits the generator, a missing copy in a plan with new files and with an edited input that has no copy, and a generator that does not accept the example. The checks of existing plans and applied records do not change.

<a id="req-grd-003"></a>
<a id="req-grd-003-early-merge-and-acceptance-checks"></a>
### 21.3 REQ-GRD-003 Early merge and Acceptance checks

`delivery readiness` does not pass when an ordinary merge plan could not be created for the same pull request. It uses the same function as the plan and checks the pull request body, title, base, commit messages, and the Issues that GitHub will close. For a pull request that closes its Issue later, the existing rule stays unchanged. The result schema does not change.

`acceptance prepare` fills the observations from stored evidence for the exact subject. For each required kind it writes the kind, the observed commit, the outcome, the reference, and the digest of the newest evidence. When no evidence exists, or when the newest evidence is ambiguous, the kind stays empty and is reported as missing. `acceptance validate` still checks every value.

<a id="req-grd-004"></a>
<a id="req-grd-004-list-of-missing-conditions"></a>
### 21.4 REQ-GRD-004 List of missing conditions

`delivery next ISSUE` lists the conditions between the current state and the merge of an ordinary Issue in the required order. It covers the Issue kind and phase, the ADC, the work binding, the Git hooks and the scope snapshot, traceability, the pull request and its binding, the `Closes` line, Verification, Acceptance, Self-Audit, Independent Review, Readiness, User Review, and the merge. Results count only for the current pull request HEAD.

Each condition is `SATISFIED`, `MISSING`, `WAITING`, or `UNKNOWN`, and it has a reason. A missing condition names the command or action that satisfies it. `WAITING` means that an earlier condition must be satisfied first. A state that cannot be read is `UNKNOWN` and never counts as satisfied. A step that needs the owner's approval is marked, and the command does not run it. The command writes nothing to GitHub or to the worktree. Its list is advice and does not replace any gate.

The Independent Review condition uses the `verdict` of the newest record. It is `SATISFIED` only for a V3 record with the verdict `PASS`. Another verdict is `MISSING`, the reason names it, and the next step asks for a fix in a new commit before another review. A V1 or V2 record is also `MISSING` for every verdict, because Readiness does not accept it. A damaged record is `UNKNOWN` when it names the current HEAD or is in a folder of the current HEAD. This also applies to the records of Verification, Acceptance, Self-Audit, and Readiness.

A record of another HEAD does not count, even when it cannot be read. When nothing shows the HEAD of a damaged record, and the Verification Plan file of the newest result is missing, the condition is also `UNKNOWN`. The Plan must then be stored again, or a new result must be made. When the newest records have the same file time and different results or Plans, the condition is `UNKNOWN`, because the file name does not show which one is newer. A new run or a new review must then make a new result, or the correct result must be recorded again. This also applies to the results of the User Review.

<a id="req-grd-005"></a>
<a id="req-grd-005-no-comment-edits-during-user-review"></a>
### 21.5 REQ-GRD-005 No comment edits during User Review

User Review stops when an existing comment is edited or deleted after the review started. The same pull request HEAD cannot start again. Therefore every report on the pull request and the Issue must be complete before `user-review start`. From that point until the merge, no existing comment on the pull request or the Issue may be edited or deleted. A new report is a new comment.

The Skills `user-review`, `delivery-control`, and `independent-review` give this procedure. The output of `user-review start` contains this notice when the command creates or resumes a review. When the command stops, its output contains the notice whenever the session of the requested review exists, wherever the command stopped. When the command could not find the requested review with `auto`, any User Review session of the Issue counts ([REQ-AID-002](#req-aid-002)). This includes a session that an earlier start saved, and a stop before the command knows the repository.

Without a session, also after a failed write, the output has no notice. `delivery next` shows it for the User Review session that has not started, for the User Review that waits for a decision, and for the merge.

The notice changes no gate, no saved record, and no GitHub request. P-ASES cannot prevent an edit that a person makes in GitHub. The existing checks still refuse an edited or deleted comment.

A damaged local record ends no command with an unhandled exception. This also applies to a value of a wrong type and to too many nested levels. A command that cannot continue because of the record stops with `BLOCKED` or an error message and exit status 2, and the message names an unexpected error type. `delivery next` still reports such a condition as `UNKNOWN` ([REQ-GRD-004](#req-grd-004)), and a damaged Readiness still counts as no session.

<a id="req-grd-006"></a>
<a id="req-grd-006-traceability-in-the-contract-before-approval"></a>
### 21.6 REQ-GRD-006 Traceability in the contract before approval

A contract that leads to `ready` names `docs/testing/traceability.md` in the Testing entry of its Artifact impact. This also applies when the work does not change that file. The contract template and the `adc-authoring` Skill state this rule.

`adc preflight --candidate` reads the Artifact impact in the same way as the `ready` gate. It returns `BLOCKED` when the contract declares test documents without the traceability matrix, or when the Artifact impact cannot be read. The message names the entry to correct. An owner plan that approves or supersedes a contract uses this preflight, so it stops before the owner is asked. A later scope record does not replace the entry in the contract.

A contract can declare Testing as `not applicable` or `unchanged` with a reason. The preflight does not block it. Its report contains a notice that a single or child Issue cannot enter `ready` with this contract, and the plan command prints the notice. The preflight does not read GitHub and therefore does not decide the Issue kind. Contracts that are already approved stay readable, and the `ready` gate keeps its own check.

<a id="req-grd-007"></a>
<a id="req-grd-007-no-fixable-problem-is-left-behind"></a>
### 21.7 REQ-GRD-007 No fixable problem is left behind

A finding of the Independent Review and a problem that is noticed during the work are fixed before User Review starts. This applies to every severity, also to an optional improvement (D), an unstable test, and a missing test. The cost of a new review or a new test run is not a reason to leave a problem.

A problem may stay only when this work cannot fix it. Examples are a missing permission, an external limit, and a decision that only the owner can make. A place outside the approved edit scope is not a reason by itself: record the change as the contract allows, or ask the owner for a wider contract. When the owner decides to use another Issue, the reason names that Issue. The implementation agent gives the reason to the reviewer. The reviewer checks it and writes it into the `description` of the finding after the text `Cannot be fixed in this work: `.

The text and the reason stand on a line of their own. Only spaces, tabs, and the marks of a list or a quotation (`-`, `*`, `>`) may precede the text. An empty reason and placeholders in angle brackets are no reason. A link in angle brackets is. The implementation agent does not edit a finding.

When all units pass and only findings remain that the work can fix, the reviewer returns `PASS` with these findings unresolved. This result is not recorded: the findings are fixed, and the same reviewer reviews the new HEAD ([REQ-GRD-008](#req-grd-008)). When the work cannot fix a finding, the same reviewer checks the reason and returns an amended result for the same HEAD.

`audit independent` refuses a result with the verdict `PASS` that contains an unresolved finding without this reason. The message names each finding and the two ways to continue: fix it and review the new HEAD, or let the reviewer write the reason. Nothing is recorded in this case.

The severity keeps its meaning. A D finding does not make a review fail and does not set `blocks_readiness`. The record formats do not change. Saved reviews stay readable, and Readiness does not apply this rule to them again. P-ASES cannot decide whether a reason is true. The reviewer and the owner decide that.

<a id="req-grd-008"></a>
<a id="req-grd-008-one-reviewer-for-all-reviews-of-an-issue"></a>
### 21.8 REQ-GRD-008 One reviewer for all reviews of an Issue

One subagent performs all Independent Reviews of an Issue. Its first review starts in a new context apart from the implementation. After a fix, the same subagent reviews the new HEAD. It keeps its `context_id`, reads the complete source diff again, not only the fix, checks each of its earlier findings, and returns a complete result for the new HEAD.

The host starts another reviewer only when the same subagent cannot continue, for example because its session ended or the host cannot send it another message. The new reviewer also starts apart from the implementation. It receives the earlier findings. The report of the review names the change of the reviewer and its cause.

The reviewer stays apart from the implementation. The implementation agent does not review its own work, and it gives the reviewer no verdict of its own. It sends the review inputs, the changes, the reasons for findings that the work cannot fix, and the earlier findings when the reviewer changes.

The runtime cannot observe which subagent the host uses, so it does not refuse a result of another reviewer. `delivery next` names the rule in the step for the Independent Review. The record formats and the result bound to one exact HEAD do not change.

<a id="issue-111-test-evidence-for-each-requirement"></a>
<a id="test-evidence-for-each-requirement"></a>
## 22 Test evidence for each requirement

<a id="req-tev-001"></a>
<a id="req-tev-001-test-map"></a>
### 22.1 REQ-TEV-001 Test map

A repository can keep `docs/testing/test-map.json` with the schema `PASES_TEST_MAP_V1`. It gives each test item (`TST-*`) exactly one state:

| State | Content | Evidence that counts |
|---|---|---|
| `mapped` | The names of the test functions | `test_results` ([REQ-TEV-002](#req-tev-002)) |
| `manual` | The reason why a person checks it | A Plan entry with a manual procedure |
| `migrating` | No names yet | The evidence that the Plan names, as before |

When the file exists, `verification plan` requires it as the source kind `test_map` and freezes its digest. The Plan must also freeze `docs/testing/traceability.md`. The Plan is refused when an entry does not fit the state of its test item, or when the map does not contain the item. For each requirement, the Plan must contain exactly the test items that the matrix links to it, so an entry cannot name another item. Every entry of a `manual` item names a manual procedure, and every entry of a `migrating` item names a command.

Only a `mapped` item can have both, beside its `test_results` evidence.

A new test item is `mapped` or `manual`. `migrating` is only for items that are older than the map. The Independent Review checks every change of the map: an item that moves to `migrating` or `manual`, a removed or replaced test name, and a deleted map. It also checks every change of the links between a requirement and its test items in the matrix. The runtime compares nothing with an earlier map.

`verification plan`, `verification validate`, and `verification final` list the requirements of the Plan by state in `test_evidence`. A requirement with several test items gets its weakest state: `migrating`, then `manual`, then `mapped`. In a repository without the file, every requirement is listed as `migrating`, and the evidence type `test_results` is refused, because that name is now reserved. Nothing else changes.

In this repository, the `test-oracle` traceability check requires the file. It fails when an item of the matrix has no state, when the map contains an unknown item, or when a mapped function is not defined in a test file that the matrix links for the item.

<a id="req-tev-002"></a>
<a id="req-tev-002-results-of-one-test-run"></a>
### 22.2 REQ-TEV-002 Results of one test run

One run of all tests gives one file with the schema `PASES_TEST_RESULTS_V1`. The file names the commit, the command, the environment, the time in UTC, the exit status, and the outcome of each executed test: `PASS`, `FAIL`, or `SKIPPED`. A test with a failed subtest is `FAIL`. An expected failure is `SKIPPED`, because it proves no requirement. Any test runner can write this format.

`verification collect --test-results FILE` is required for evidence of the type `test_results` and refused for other types. The observation must name the same digest, commit, command, environment, time, and exit status, whatever its outcome is. A file that does not match is refused. A matching file is stored without changes under its digest. Several requirements can use the same file, so the tests run once.

`tools/run_tests.py` writes the file for this repository. It runs every test once, at the same time in small groups. It uses at most six processes at the same time and never more than the computer has processors, because the tests share the computer with a review and other work. It starts only in a clean checkout, and it writes nothing when the commit or the checkout changes during the run. It fails when a test that it found has no result, when a group does not end, and when a subfolder contains a test file. The setup of a class or a module runs once for each group.

A local run of this tool takes the place of `python -m unittest discover -s tests -p "test_*.py"`, because both run the same tests. CI and the release check also use this tool, so a missing test, a group that stops early, and a group that does not end fail the check. Its output names each test that did not pass, and the number of tests with each outcome.

The file is reported by the person or agent who ran the tests, like other local evidence. The required CI checks stay a separate condition.

<a id="req-tev-003"></a>
<a id="req-tev-003-a-requirement-passes-only-with-its-own-tests"></a>
### 22.3 REQ-TEV-003 A requirement passes only with its own tests

For a mapped test item, Verification reads each mapped test in the stored results of the newest evidence. Verification is `FAIL` when a mapped test failed. When another test of the run failed, the exit status of the run is not zero, so no requirement that uses this run passes, as before. The reasons then name only the mapped tests that failed. It is `BLOCKED` when a mapped test was skipped or not executed, or when the results are missing, changed, or from another run or another HEAD. The reason names the test item and the test. The success of other tests does not replace a mapped test.

Acceptance and Readiness calculate Verification again, so the same rule applies to them.

The record formats `PASES_VERIFICATION_PLAN_V1`, `PASES_VERIFICATION_TRACE_V1`, `PASES_VERIFICATION_EVIDENCE_V1`, and the Verification result do not change. Saved records stay readable. In a repository with the map, a Plan that does not freeze the map cannot give a new `PASS`.

The map proves which tests ran. It does not prove that they check enough. The Independent Review compares the mapped tests with the Oracle.

<a id="req-tev-004"></a>
<a id="req-tev-004-requirements-of-a-test-specification"></a>
### 22.4 REQ-TEV-004 Requirements of a test specification

A Plan needs every requirement of the approved ADC and every requirement that starts a line, a heading, or a table row of a frozen specification or test specification. This set does not become smaller through the rules below.

At least one frozen test specification must cover a requirement of this set. There are two ways:

- The test specification declares a requirement: a line, heading, or table row starts with its `REQ-ID`.
- No test specification declares one, and the Plan freezes `docs/testing/traceability.md`. The matrix then links a required requirement to a test item, and a heading of a frozen test specification starts with the ID of that item. Section numbers before the ID do not count, also when there are several. A space, `:`, `|`, `(`, or the end of the line follows the ID. In this way, each frozen test specification must have such a heading for an item that the matrix links to some requirement.

The second way adds no requirement to the Plan, so a test specification with items of other requirements does not extend the work. A test item that occurs only in the text, in a list, in a link, in a code block, or in a comment is not enough. A test specification that covers another area does not take the place of the one that defines the test items of the changed requirements.

In all other cases `verification plan` stops before it stores a Plan. This includes a matrix that is missing, unreadable, or not valid UTF-8 text. The reason names the matrix, the test specifications, and the next step. Every command that reads a stored Plan applies the same rule. A source that changed or disappeared after the Plan stops that command earlier, as before. A Plan whose test specification declares a requirement works as before, and the Plan format and its digest do not change.

<a id="issue-113-output-of-the-reviewer"></a>
<a id="output-of-the-reviewer"></a>
## 23 Output of the reviewer

<a id="req-rvo-001"></a>
<a id="req-rvo-001-the-reviewer-writes-the-output"></a>
### 23.1 REQ-RVO-001 The reviewer writes the output

The reviewer writes its complete result into one JSON file with the schema `PASES_INDEPENDENT_REVIEW_CONTEXT_V2`. Nobody else writes or changes the verdict, the results of the checked items, the findings, the description of the session, the context ID, or the identifiers.

`audit review-form` writes a form for this file. The form contains the exact subject, the reviewed HEAD, the identity of the current implementation, and one row for each required item. It contains no verdict, no status, and no evidence, so an unfinished form is refused as a review. The command does not replace a file that has other content. The command output gives the text of each checklist item.

The reviewer completes the file and reports its SHA-256 digest with the result. The digest covers the bytes of the whole file.

The reviewer does not run a test or check again that CI or the local verification runs at the same HEAD. It reads the record and says in the description which checks it ran and which records it read. A checked item with the status `PASS` can name a file of test results only when the file belongs to the reviewed HEAD, its exit status is 0, and no test in it is `FAIL`. A file that is cut off or has wrong content is refused too when it has the fields of test results. `audit review-publish` and `audit independent` refuse the output otherwise, and name the item, the file, and the reason.

A skipped test does not stop them: the reviewer decides whether it matters. The runtime does not judge other evidence files, for example the log of a command.

<a id="req-rvo-002"></a>
<a id="req-rvo-002-the-record-belongs-to-the-unchanged-output"></a>
### 23.2 REQ-RVO-002 The record belongs to the unchanged output

`audit independent` requires the digest that the reviewer reported in `--output-sha256`. It stops when the file has another digest. It also stops when the repository, the Issue, the pull request, the HEAD, the contract, or the Plan in the file is not the current one, and it names the different fields. The pull request must be open, not a draft, and in the same repository. Its HEAD must be the reviewed HEAD, and its text must contain the valid link to the Issue. `audit review-form` and `audit review-publish` have the same conditions for the pull request.

`audit review-publish` publishes the output as one comment on the pull request. The runtime makes the comment from the file, so no person or agent copies the result. The comment contains the digests of the output and the subject, the verdict, the checked items with the names of their evidence files, all findings, the description of the session, and the confidence in the origin. Text of the reviewer appears literally. The command also publishes a result that is not `PASS`, and a `PASS` with unresolved findings that the work can fix.

`audit independent` still refuses the second one ([REQ-GRD-007](#req-grd-007)). All other checks are the same as for the record. The command refuses a comment that is longer than GitHub permits. Such a result can still be recorded without a publication. Both commands refuse an output that contains a control character or an incomplete Unicode character. Tabs and line ends are permitted. When the same output is already the newest result, the command returns the existing comment.

`audit independent` compares the output with the newest published result for the same subject. The complete comment must be the one that the runtime makes from the output. A difference stops the record, and the message names the comment. A new result for the same HEAD replaces an earlier one, and the replaced output cannot be recorded or published again. A published result for another subject does not take part. A newest result that cannot be read stops the record until the result is published again.

A comment that contains the first line of a result after spaces or at the start of another line also cannot be read. Only comments of an owner, a member, or a collaborator of the repository count, so another person cannot stop the work with a comment.

Publication stays optional. Without a published result, the output of the command says `NOT_PUBLISHED`, and the other checks stay the same. A comment that a person or an agent wrote in another way is not compared. All checks happen before the first local write.

<a id="req-rvo-003"></a>
<a id="req-rvo-003-the-result-names-the-limits-of-its-origin"></a>
### 23.3 REQ-RVO-003 The result names the limits of its origin

An equal digest and an equal comment show that the text did not change. They do not show who wrote the text, and they never raise the confidence. The confidence stays `LIMITED` when the host did not report one of the three identifiers ([REQ-F01-016](workflow-spec.md#req-f01-016)). `audit independent`, `audit review-publish`, and the published comment name the missing identifiers and these limits. With all three identifiers, they say that P-ASES did not verify them.

The reviewer and the implementation agent usually use the same GitHub account. A comment on the pull request therefore cannot show which of them wrote it. The reported digest also comes through the host. An implementation agent that replaces the file, the digest, and the comment together is not detected.

The comparison uses only the comments that exist at that time. A deleted comment, or a comment whose first line starts with other text or names another subject, does not take part. An earlier result can then become the newest one again, or the output says `NOT_PUBLISHED`.

The conditions for a passing review and for Readiness do not change. Missing identifiers alone do not block. The formats of the saved records do not change, and saved reviews of the formats V1, V2, and V3 stay readable.

<a id="identifiers-from-records"></a>
## 24 Identifiers from records

<a id="req-aid-001"></a>
<a id="req-aid-001-a-command-reads-the-identifiers-from-the-records"></a>
### 24.1 REQ-AID-001 A command reads the identifiers from the records

An identifier of a delivery is a value that the runtime, Git, or GitHub made: a commit SHA, a digest, a comment ID, or the path of a saved result. An agent does not type, copy, or calculate such a value when a saved record owns it.

The word `auto` after the Issue number replaces all of these arguments that stand together: the pull request, the HEAD, the Plan, and the saved results. Every `verification`, `acceptance`, `audit`, `delivery readiness`, `delivery final`, and `user-review` command that takes them accepts the word. `acceptance validate` takes it a second time for the Verification result. The word stands for the complete group, so a group never contains written and found values together. `./auto` names a file with this name.

`delivery finalize ISSUE auto` takes only the number of the recorded pull request, because this pull request is already merged. All saved PRBindings of the Issue must name the same pull request.

`delivery owner-authorize-plan` and `delivery owner-authorize-commit` accept `--from-records` for `USER_REVIEW`, `USER_REVIEW_REWORK`, and `PR_MERGE`. The plan command needs only `--target-issue`. `user-review sync` with `auto` and `--rework-plan` also finds the session and the feedback. `issue advance --phase-evidence-comment-id auto` takes the newest phase evidence for the same transition and the approved contract. `issue scope-record finalize --plan-comment-id auto` takes the newest scope plan of the Issue.

`work branch` and `work bind` accept `--base-sha auto`: a base that is already bound stays, and without a binding the remote branch names the base.

Each value has one source:

| Value | Source |
|---|---|
| Contract | the approved pointer of the Issue |
| Pull request | the PRBinding, compared with the open pull request on GitHub |
| HEAD | GitHub, compared with the local HEAD and the PRBinding |
| Plan | the only saved Plan for the contract whose frozen files still have the same bytes |
| Results | the newest saved result for the exact pull request, HEAD, contract, and Plan |
| Session, feedback, and User Review result | the records of the newest Readiness |

The command writes the values that it found as one JSON line to the error output. Its normal output does not change. The same records always give the same values. The search writes nothing and sends only read requests to GitHub.

A result is the newest one when it was recorded last. A result that is recorded again becomes the newest one, also when an equal result was saved before. An older `PASS` therefore never hides a later failure.

The values pass the same checks as written values. The search never passes a gate: a newest result that is not `PASS` is found and then refused by its gate. Written values stay permitted.

<a id="req-aid-002"></a>
<a id="req-aid-002-a-difference-stops-and-names-its-cause"></a>
### 24.2 REQ-AID-002 A difference stops and names its cause

The search stops when a value is missing, is not unique, or differs between its sources. It never chooses between two Plans, never takes an older result in place of a damaged or failed one, and never repairs a record. The command then ends with `BLOCKED` before its own work. A stopped `user-review start` still shows the comment notice when a User Review of the Issue has begun. A command of the `issue` namespace prints the reason instead.

The result contains `record_problem` with the identifier, its state, its source, the expected and the observed value, the next step, and whether a new approval is required. The states are:

| State | Meaning |
|---|---|
| `MISSING` | no record exists |
| `STALE` | a record exists, but it belongs to another repository, Issue, contract, pull request, HEAD, or Plan |
| `AMBIGUOUS` | more than one record fits |
| `INVALID` | a record was read, and its reader refused it; the reason says why |
| `UNREADABLE` | the source gave no usable answer, so the cause is unknown |
| `CHANGED_AFTER_APPROVAL` | the current value differs from the approved plan |
| `UNSUPPORTED` | the command cannot search for this operation |

An approved plan is never adapted. With `--from-records`, the commit first compares the pull request and the HEAD of the plan with the PRBinding and GitHub, and then the contract. A difference, and a result that disappeared after the approval, has the state `CHANGED_AFTER_APPROVAL`. A local commit or a local file that differs does not change what the owner approved, so it keeps its own state. Then the commit makes all checks that it makes for written files. A changed contract, HEAD, pull request, result, or feedback needs a new plan and a new approval.

<a id="req-aid-003"></a>
<a id="req-aid-003-the-runtime-calculates-digests-and-forms"></a>
### 24.3 REQ-AID-003 The runtime calculates digests and forms

`verification plan` adds the digest of a source to an Oracle or a test that names only `source_ref`. The source must be one of the frozen sources of the same input. `verification collect` calculates `output_sha256` from the file in `--test-results` or `--output-file` when the observation does not contain it. A digest that is present is compared and never replaced.

`audit self-form` writes the input of the self-audit with the exact subject and every required item, and without a result. An unfinished form is refused.

`audit fill-digests` completes each evidence reference that contains only a path in a self-audit input or in the output of a reviewer. Only the author of the file uses it, and a reviewer uses it before the digest is reported. A digest that is present is checked. The file cannot be its own evidence. When one reference is wrong, the command stops and the file keeps its bytes. When nothing is missing, the file also keeps its bytes. All digests cover the exact bytes of the file, so text in every language is supported.

The formats of saved records do not change, and the files of earlier deliveries stay readable. The explicit forms of the inputs give the same Plan and the same evidence.

<a id="req-aid-004"></a>
<a id="req-aid-004-the-instructions-need-no-copied-identifier"></a>
### 24.4 REQ-AID-004 The instructions need no copied identifier

The Skills, the list of `delivery next`, and the local commit check show `auto` and `--from-records` for each step that supports them. They do not tell an agent to copy a SHA between commands. An agent reports the values of a result from the output of the command.

These values are still passed by hand, for these reasons:

- `--output-sha256` of `audit independent` comes from the reviewer. A calculated value would hide a change of the output ([REQ-RVO-002](#req-rvo-002)).
- The comment IDs of Ruleset, Owner Recovery, and exception approvals name one decision of the owner. The same is true for `adc publish --supersede`. The usual route for a contract, `delivery owner-authorize-commit`, needs no ID.
- The comment IDs of Consumer Activation and of `bootstrap-check` belong to a setup before the first ordinary Issue.
- `issue scope-record prepare` prints the two lines for the commit message. The agent writes the commit message, so it copies these lines. `finalize` refuses a commit without them.
- `user-review record` is reserved for a host and always stops.
- The parent Integration commands and the finished procedures of single Issues keep their forms.
- The plan file of an owner approval is named by the path that the agent chose. Its content and the recorded approval are checked as before.
- The command, the environment, the time, and the outcome in an observation describe one run. The person or agent that ran it supplies them. `delivery run` writes this observation when it runs the command itself ([REQ-RUN-002](#req-run-002)). `verification collect` compares the command and the environment with the Plan, and a `PASS` with the test results when the Plan requires them.
- `issue verification-rework` names the failed evidence that permits the correction. An agent selects it on purpose. The pull request and the Plan belong to this evidence, and the command compares them with the current subject.
- The input file of `issue scope-record prepare` states in `basis_head_sha40` the commit on which the entries were planned. `prepare` refuses every value other than the current HEAD.
- `delivery owner-authorize-resume` takes the session, the Readiness, and the feedback snapshot of the approved plan. It only reconciles a write with an unclear result, and it compares the files with that plan.
- The input file of `issue split` names in `parent_adc_sha256` the parent contract that the owner approved. The command compares it with the approved parent.
- The optional `Predecessor ADC:` line is a part of the text of a contract. The author writes it, and the preflight compares it with the approved pointer.

P-ASES does not control the free text of a chat. It therefore does not guarantee that a SHA in such a text is correct. Only the records and the output of the commands count.

<a id="one-command-from-the-plan-to-readiness"></a>
## 25 One command from the Plan to Readiness

<a id="req-run-001"></a>
<a id="req-run-001-the-plan-input-comes-from-the-traceability-matrix"></a>
### 25.1 REQ-RUN-001 The Plan input comes from the traceability matrix

`verification plan-form ISSUE OUTPUT` writes the input of a Verification Plan, so an agent does not write a script for it. The traceability matrix names the specification, the Oracles, and the test items of each requirement. The form contains every requirement of each specification that contains a requirement of the contract. The expected behavior of an Oracle is the text under its heading.

The test map decides how each test item is shown. A mapped item needs `test_results` from the command in `--test-command`. An item with the state `manual` needs the procedure under its heading, and every other item needs `unit_suite`. `--check KIND=COMMAND` and `--manual-check KIND=PROCEDURE` add evidence of another kind, for example for Acceptance, for each requirement of the contract.

`--check-tests KIND=TEST[,TEST]` adds evidence of another kind without a second run: the named tests already run in `--test-command`. Each requirement of the contract needs at least one named test that the map lists for one of its test items. Each test item with a named test gets one entry, which has the command of all tests and names these tests. One run gives all records. The item keeps its own entry for `test_results`. A named test that failed, was skipped, or did not run, and results of another HEAD, therefore give no passing Verification.

A name that the map does not give to a requirement of the contract is refused. The author and the Independent Review decide whether the named tests really show this kind, for example whether they use the complete command.

`--environment` names the environment of all entries. The options are split into words as a POSIX shell does. The Plan needs the absolute path of the program, so a name is searched on the `PATH`, and `python` or `python3` is the interpreter that runs the form. A program that is not found, and a second check of the same kind with any of these options, are refused. A code block belongs to the text of an Oracle or a procedure, and a comment does not.

A requirement without an Oracle or a test item in the matrix, and an Oracle without text, stop the command. Nothing is written then. The form is an input and not a Plan: its author checks it and can change it. `verification plan` makes all its checks as for an input that was written by hand.

<a id="req-run-002"></a>
<a id="req-run-002-one-command-runs-the-mechanical-steps"></a>
### 25.2 REQ-RUN-002 One command runs the mechanical steps

`delivery run ISSUE` runs these steps in this order, for an ordinary Issue with an open pull request:

| Step | Action |
|---|---|
| State | Read the conditions of `delivery next` up to the `Closes` line. The Git hooks and the scope snapshot do not stop the command |
| Plan | Use the frozen Plan, or freeze the input of `--plan-input` |
| Evidence | Run each planned command once, and record the result for every entry that names it |
| Verification | Calculate the result. Save and publish it when it is `PASS` |
| Acceptance | Fill the input from the evidence for `--artifact-type`. Save the result, and publish it when it is `PASS` |
| Self-Audit | Check and save the form that the agent completed |
| Independent Review | Check and save the unchanged file of the reviewer from `--independent-review` and `--output-sha256` |
| Phase | Move the Issue to `verification` when the four results are `PASS` |
| Readiness | Read every gate again and save the result |

Each step calls the function of the separate command, with the same checks. The saved results and the published comments are the same bytes as those of the separate commands. The separate commands stay available. A Verification result that is not `PASS` appears only in the output, so a waiting check adds no comment. `verification final` still publishes each result when this is necessary.

A command runs only when `--environment` names its environment. The option is the statement of the agent that this machine is that environment. The checkout must be the clean HEAD of the pull request before and after the command. Git must therefore ignore the Plan input, the result file, and every other file that a command writes, for example below `.p_ases/`. The time and the outcome come from this run: exit status 0 is `PASS`, and every other status is `FAIL`. The saved output or the test results give the digest. A command for `test_results` names its result file with `--output`.

The file must belong to this run, this HEAD, this command, and this environment. A test runner that writes the name of its environment needs the same name as the Plan. When a mapped test failed or did not run, the `test_results` record is refused also after the exit status 0, and the command stops. The other records of this command keep the outcome of the exit status. A command gets at most 600 seconds. A command that gives no exit status or no valid result file records nothing and stops the run. The person or agent runs a longer command and records it with `verification collect`.

The command does not approve, review, start User Review, merge, or change a contract. It starts no subagent.

<a id="req-run-003"></a>
<a id="req-run-003-the-command-stops-for-another-role-and-continues-later"></a>
### 25.3 REQ-RUN-003 The command stops for another role and continues later

A step has the status `DONE`, `REUSED`, `NEEDED`, `BLOCKED`, `WOULD_RUN`, or `NOTHING_TO_DO`. `NEEDED` names a decision or a result that the command cannot make: the Plan input, a manual observation, a command of another environment, the artifact type, the self-audit, or the Independent Review. `BLOCKED` names a check or a saved result that did not pass, also a failed manual observation. Both have a next step. For a manual observation and for the self-audit, the command writes a form without a result into `.p_ases/runs/`. It never writes over a form.

The same command continues the work. It keeps no state of its own and reads the records again:

- Evidence counts only when the newest record of an entry is `PASS` for the exact HEAD, contract, and Plan, and when its test results still prove the mapped tests. When an entry has no such record, its command runs again, and the result is recorded for all entries of this command. A record that does not pass stays saved, and the output always states how many exist.
- The self-audit and the Independent Review count only for the exact HEAD, contract, and Plan, with the result `PASS` and with unchanged evidence files. A completed form is checked and saved only when it is newer than the newest saved self-audit, whatever the result of that one is. An old form therefore never replaces a newer failure.
- Verification, Acceptance, and Readiness are calculated again in each run, because the required checks and the records can change. An equal result is saved and published only once.

A failed or missing check is never passed over. When a planned command fails, the gates do not start. The phase and Readiness need all four results. When the Issue already has the phase `verification`, the next step of each `BLOCKED` step first names `issue verification-rework`, because a correction needs it before the first edit. A waiting required check does not hide that the self-audit and the review are needed.

The required CI, the local verification, and the Independent Review of one HEAD run at the same time, as the lifecycle standard `workflow/standards/lifecycle.md` states. The command saves a review that is `PASS` while a required check waits or failed. The step Verification of the command is then `BLOCKED`, also when a failed check makes the result `FAIL`. The phase, Readiness, and User Review do not start. When the check passes, the same command uses the saved review. A new HEAD needs all of them again.

When the command is interrupted, by the keyboard, by a termination request, or by a closed terminal, the running command of the Plan ends too. A signal that is already ignored stays ignored, so `nohup` works as usual. A forced end of `delivery run` itself cannot be handled. On Windows, a process that the planned command started and that ignores the break signal can stay. After User Review started, and for a closed or merged work, the command changes nothing. Its overall status is `READY` after a passing Readiness, `STOPPED` with the exit code 2, `PREVIEW`, or `NOTHING_TO_DO`.

<a id="req-run-004"></a>
<a id="req-run-004-the-actions-are-visible-before-and-after-the-run"></a>
### 25.4 REQ-RUN-004 The actions are visible before and after the run

`delivery run ISSUE --dry-run` shows each step, each planned command with its number of records, and each write to GitHub. It sends only read requests and writes no file. A step that depends on a later result shows the condition for its action.

A normal run names each step and each command on the error output before it starts. The result lists the steps with their seconds and their number of requests to GitHub, so a slow step is visible. The references of new comments stand under `writes`. An equal comment that existed before is not named there.

An agent still writes the text of the pull request. The runtime already publishes the results of Verification, Acceptance, and the review as comments, so a generated status text would be a second copy that can become old.

<a id="issue-130-approval-requests"></a>
<a id="approval-requests"></a>
## 26 Approval requests

Owning Issue: [Issue #130](https://github.com/puchinya/ai-agent-workflow/issues/130)

An owner decides about a change, its limits, and its effects. A digest does not help with this decision.

<a id="req-apr-001"></a>
<a id="req-apr-001-the-owner-can-read-the-request"></a>
### 26.1 REQ-APR-001 The owner can read the request

Each request names the work by its title and number, says what the approval does, and ends with the accepted replies. It shows no SHA and no operation name, and no comment ID outside the address of a link. The plan file and the output of the command keep these values, and every check still uses them. Each request has a number, which is unique for its Issue in one checkout. Two requests for the same Issue and operation therefore never have the same text.

The request for a contract and the request for User Review also show what changes, what stays the same, and what the owner should know. This text comes from one section of the contract or of the pull request text:

~~~md
## Approval summary

### What changes

- <one result for the user>

### What stays the same

- <one limit>

### What to know

- <one risk, one open question, or one fact that was not checked>
~~~

The titles can also be Japanese: `承認の要約`, `何が変わるか`, `変わらないこと`, and `知っておくこと`. Each part is a list. A part without content has the entry `- なし`. The first part must name a change. A missing, repeated, or empty part and other text stop the command. A SHA, a short SHA with a digit and a letter, a number with nine or more digits, and an operation name also stop it. In a text that comes from a record, the request replaces them with a placeholder.

The request for User Review adds the results of the saved records: the number of planned checks, the required checks of CI, the verdict of the Independent Review, the description of each finding that stays open, and a missing identifier of the reviewer. It states a pass only for a result that Readiness required. Requests for a rework, a recovery, or an exception show the facts of their plan.

`user-review start` checks the section in the pull request text and the data of the merge before it saves a session. After the start, a change of this text makes the Readiness invalid. For a User Review that began before this rule without the section, the request asks only for the result and says that the merge needs its own approval.

<a id="req-apr-002"></a>
<a id="req-apr-002-the-owner-can-open-the-complete-contract"></a>
### 26.2 REQ-APR-002 The owner can open the complete contract

The request for a contract has a link to its complete text. The link works on every device that can open GitHub. `adc propose ISSUE FILE` writes the text as a comment on the Issue. The comment starts with the statement that the contract is not approved. It is no carrier and no record: it has no record marker, sets no pointer, and shows no progress of the Issue, and no gate reads it as an approval. The command writes the same text only once and reads it back. It writes nothing for a closed Issue, an invalid contract, or a contract without the approval summary.

The contract is never committed to the Git repository for this purpose.

`delivery owner-authorize-plan` stops when no comment of a trusted publisher has exactly the bytes of the candidate. The plan names the comment. `delivery owner-authorize-commit` reads the comment again and stops when it is missing, was changed, or is another comment.

When the comment cannot be written, `--attach-contract` makes a request without a link. The command saves a copy of the exact bytes below `.p_ases/requests/`. The name of this file has the number of the request. The request names the file, and the output gives its path under `attachment`. The agent attaches this file to the request.

<a id="req-apr-003"></a>
<a id="req-apr-003-the-approval-of-user-review-permits-its-merge"></a>
### 26.3 REQ-APR-003 The approval of User Review permits its merge

In `solo_owner` mode, the request for User Review of an ordinary Issue says that the approval also merges the pull request and closes the Issue. The plan binds the state of the pull request that the merge needs: the HEAD, the base, the title, the text, the commits, the Issue that closes, and the merge method.

The merge still has its own plan, its own decision record, and all its checks. `delivery owner-authorize-commit` accepts the merge plan without another reply when the recorded approval belongs to a User Review plan with the same repository, Issue, pull request, and state. The output of `delivery owner-authorize-plan PR_MERGE` then has `approval_required: false` and no request. The decision record of this merge keeps its form. It can therefore rest on the approval of the User Review, and it does not prove that the owner saw a separate request for the merge.

All gates run again directly before the only merge attempt. A failed check, a new finding or comment, and a moved HEAD or base stop the merge.

In every other case the output has `approval_required: true`, and the merge needs its own approval. Examples are an approval whose request did not name the merge, a base that moved after the approval, a damaged approval record, and an approval that the owner withdrew with a rejection phrase before the merge. A rejection of the merge plan also withdraws the approval of the User Review. When the owner asks in other words to wait or to stop, the agent does not merge.

The Setup pull request of Consumer Activation, an exception merge, a Ruleset, a release, a tag, and the close of a parent Issue keep their own approval. The meaning of existing GitHub records does not change.

<a id="req-apr-004"></a>
<a id="req-apr-004-the-owner-answers-with-a-button"></a>
### 26.4 REQ-APR-004 The owner answers with a button

On a host with a question dialog whose answer reaches the hooks, the agent asks for every approval of a registered plan with this dialog. It shows the complete, unchanged request text and two buttons: `この計画を承認する` and `差し戻す`. The output of each plan command has the exact input of the dialog under `approval_question`. It is `null` when no approval is needed. Claude Code is such a host.

`RULESET_PLAN_APPLY` is the exception, because its request must show the plan SHA ([REQ-F01-015](workflow-spec.md#req-f01-015)), and the Skill also shows the diff; it uses the buttons for an approval without a registered plan. Before the dialog opens, the agent sends the owner each link and file that the request names.

Before the dialog opens, the runtime compares its input with the registered request. A dialog with the approval button opens only with exactly one active plan, its complete text, and the two buttons, and only at the source HEAD of the plan. A changed text, another question in the same dialog, and an answer that the agent wrote in advance stop it, and the agent gets the reason. While a plan waits for its approval, a dialog with another approval phrase as a button also does not open. Other dialogs do not change.

When the hook itself fails, the host can open the dialog without this check, and then its answer records no approval.

The answer counts only for the dialog with the same identifier, in the same session, and only for a plan that was not registered again after the dialog opened. The approval button, or an approval phrase that the owner types in the dialog, records the approval of this plan. When the answer also has another remark of the owner, it approves nothing. When the owner selected the approval and the runtime did not record it, the agent gets the reason.

The rejection button and a rejection phrase in the dialog have the effect of a rejection phrase in the conversation ([REQ-GRD-001](#req-grd-001)), also when the text or the record of the plan changed, and when another dialog opened after this one. Any other text, a closed dialog, and an answer without a recorded dialog approve nothing. A message that arrives while the dialog is open does not end it, unless it is a rejection phrase.

When the agent ends an answer and a presented plan still waits, this answer is held back, and the agent gets the exact input of the dialog. This also holds for an answer that shows the request only as text, shows more than one plan, or shows a plan of another source HEAD. The next answer is held back again only after the owner answered a dialog or a message arrived in the conversation. A report of a background task also counts as such a message. An open dialog alone does not count, because the host opens it without the owner.

So a session without the question dialog can end the answer with the request text, and a message of the owner approves it as before. When the owner asked to wait, the agent can end the answer too. Codex has no hook for its dialog, so it uses the text only.

An approval without a registered plan, for example of a release, a tag, a parent Issue, or the choice to skip the Ruleset, has no `approval_question`. The agent asks for it in the same dialog with its own button names that name the action. The runtime records no such answer, and the rules for this approval do not change.

The record keeps digests and times, and no text of an answer. A program that changes the hook events or the local records is outside this boundary, as for a message.
