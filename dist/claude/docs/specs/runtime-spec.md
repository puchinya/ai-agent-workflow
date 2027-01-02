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
  - [3.2 REQ-RT-035 No workspace path in the context result](#32-req-rt-035-no-workspace-path-in-the-context-result)
  - [3.3 REQ-RT-002 Document validation](#33-req-rt-002-document-validation)
  - [3.4 REQ-RT-003 Feature branch bases](#34-req-rt-003-feature-branch-bases)
  - [3.5 REQ-RT-004 Implementation base resolution](#35-req-rt-004-implementation-base-resolution)
  - [3.6 REQ-RT-005 Implementation execution workspaces](#36-req-rt-005-implementation-execution-workspaces)
  - [3.7 REQ-RT-006 Review PR establishment](#37-req-rt-006-review-pr-establishment)
  - [3.8 REQ-RT-007 Implementation Contract bytes and storage](#38-req-rt-007-implementation-contract-bytes-and-storage)
  - [3.9 REQ-RT-036 Restore of a contract without loss](#39-req-rt-036-restore-of-a-contract-without-loss)
  - [3.10 REQ-RT-008 Self-review and delivery](#310-req-rt-008-self-review-and-delivery)
  - [3.11 REQ-RT-009 Failure, logging, and cleanup](#311-req-rt-009-failure-logging-and-cleanup)
  - [3.12 REQ-RT-037 A different pull request text is reported](#312-req-rt-037-a-different-pull-request-text-is-reported)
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
  - [26.5 REQ-APR-005 A wrong or long summary is reported early](#265-req-apr-005-a-wrong-or-long-summary-is-reported-early)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
- [REQ-RT-001](#req-rt-001) — 3.1 REQ-RT-001 Project profile and context
- [REQ-RT-035](#req-rt-035) — 3.2 REQ-RT-035 No workspace path in the context result
- [REQ-RT-002](#req-rt-002) — 3.3 REQ-RT-002 Document validation
- [REQ-RT-003](#req-rt-003) — 3.4 REQ-RT-003 Feature branch bases
- [REQ-RT-004](#req-rt-004) — 3.5 REQ-RT-004 Implementation base resolution
- [REQ-RT-005](#req-rt-005) — 3.6 REQ-RT-005 Implementation execution workspaces
- [REQ-RT-006](#req-rt-006) — 3.7 REQ-RT-006 Review PR establishment
- [REQ-RT-007](#req-rt-007) — 3.8 REQ-RT-007 Implementation Contract bytes and storage
- [REQ-RT-036](#req-rt-036) — 3.9 REQ-RT-036 Restore of a contract without loss
- [REQ-RT-008](#req-rt-008) — 3.10 REQ-RT-008 Self-review and delivery
- [REQ-RT-009](#req-rt-009) — 3.11 REQ-RT-009 Failure, logging, and cleanup
- [REQ-RT-037](#req-rt-037) — 3.12 REQ-RT-037 A different pull request text is reported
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
- [REQ-APR-005](#req-apr-005) — 26.5 REQ-APR-005 A wrong or long summary is reported early
<!-- heading-map:end -->


<a id="purpose"></a>
## 1 Purpose

Define observable behavior for the Python 3.10+ P-ASES runtime, invoked as `python -m p_ases <namespace> <verb>`. Each command is synchronous and runs once. GitHub API requests use authenticated `gh api` through the GitHub boundary, with argument arrays and structured JSON. Source repository operations use the Git boundary. Git fetch, push, and the readback of remote refs and objects are the only GitHub-hosted transport exception, and they perform no GitHub API state operation.

<a id="scope"></a>
## 2 Scope

The public CLI has 13 namespaces: `project`, `context`, `adc`, `issue`, `docs`, `work`, `pr`, `verification`, `acceptance`, `audit`, `user-review`, `delivery`, and `recovery`. `python -m p_ases --help` and the help of each namespace list the commands. The canonical Skills show when to use them.

No module other than `github.py` may invoke `gh` directly, with one exception: `admin_auth.py` runs the device login of an administrator ([Runtime Ruleset management](#runtime-ruleset-management)). Every GitHub mutation uses JSON through standard input or structured fields, never shell interpolation of user payloads.

GitHub comment, review, check-run, and commit-status collections MUST paginate with explicit `page=N&per_page=100` GET requests until a selected page contains fewer than 100 items. The transport preserves API order and fails with `GitHubError` on malformed page shapes. Direct named-comment verification remains a single-ID fetch.

Git lifecycle subprocesses are owned only by the `git` boundary and use argument arrays. Only `git.py` starts a Git command ([REQ-OAC-014](workflow-spec.md#req-oac-014)).

<a id="normative-requirements"></a>
## 3 Normative requirements

<a id="req-rt-001"></a>
<a id="req-rt-001-project-profile-and-context"></a>
### 3.1 REQ-RT-001 Project profile and context

`project status [--root PATH]` performs read-only profile validation. It reports a bounded `READY` or `UNAVAILABLE` result and never creates or repairs profile files.

`context show ISSUE [--root PATH] [--repo OWNER/NAME]` reads the current same-repository Issue, exact current ADC pointer and named comment, and any existing local execution binding. It reports current Issue/ADC/binding state without resolving a base, creating or updating a binding, switching branches, creating worktrees, changing labels, or mutating GitHub. Missing, closed, unapproved, stale, malformed, and unbound states are explicit bounded results.

A valid binding is summarized only by identity, digest, base/HEAD, branch, and current state; local workspace paths and arbitrary environment data are not exposed ([REQ-RT-035](#req-rt-035)).

<a id="req-rt-035"></a>
<a id="req-rt-035-no-workspace-path-in-the-context-result"></a>
### 3.2 REQ-RT-035 No workspace path in the context result

`context show` MUST NOT print an absolute path of the local workspace in any state.

- `BOUND` and `STALE_BINDING` have no `work_directory`. `ACTIVE_EPOCH` and `ADOPTED` have no `workspace_attachment`.
- `STALE_BINDING` has `workspace_matches` in `frozen_context`. Its value tells whether the recorded workspace is the current one.
- When the `reason` of a failure, or an error on standard error, contains the path of the root, the command prints `<workspace>` in its place. This includes the form with doubled backslashes that an operating system error uses on Windows.

The local records keep their format and their digests.

<a id="req-rt-002"></a>
<a id="req-rt-002-document-validation"></a>
### 3.3 REQ-RT-002 Document validation

`docs validate [--root PATH]` validates canonical documentation structure, internal links, stable requirement/decision identifiers, and cross-document traceability. `docs format (--write|--check) [--root PATH]` deterministically numbers headings and refreshes generated contents maps; check mode reports drift without writing. Neither route fetches external links or performs semantic document migration.

<a id="req-rt-003"></a>
<a id="req-rt-003-feature-branch-bases"></a>
### 3.4 REQ-RT-003 Feature branch bases

`work branch ISSUE --base-ref REF --base-sha SHA|auto --branch-ref REF` needs an open Issue with a current approved ADC and a clean worktree. It reads the remote base and stops when its SHA differs from `--base-sha`, before the branch changes.

The command switches to an existing local branch, or it creates the branch at the base SHA. Then it checks that HEAD contains the base, and it returns `READY`. It does not reset, rebase, clean up, or run hooks.

<a id="req-rt-004"></a>
<a id="req-rt-004-implementation-base-resolution"></a>
### 3.5 REQ-RT-004 Implementation base resolution

`work base ISSUE [--base-ref REF]` selects a base and writes nothing. Without a binding, it needs a clean worktree. It uses the default branch of the repository when `--base-ref` is absent. It reads the remote SHA without a fetch and returns `BASE_SELECTED` with the ref and the SHA.

With a binding, the command returns the frozen base with the status `FROZEN`. It returns `BLOCKED` when the remote base moved. A newer base is never adopted silently.

<a id="req-rt-005"></a>
<a id="req-rt-005-implementation-execution-workspaces"></a>
### 3.6 REQ-RT-005 Implementation execution workspaces

`work bind ISSUE --base-ref REF --base-sha SHA|auto --branch-ref REF` freezes the repository, the Issue, the ADC, the base, the branch, and the worktree before source edits. It needs an open Issue, a current approved ADC, and a clean worktree on the named branch. The branch cannot be `main`, `master`, or the base branch. HEAD must contain the base. The recorded initial HEAD is the frozen base commit.

The record is `.p_ases/state/N/execution-binding.json`. It is a history of rows, and it is written in one step under a lock. All rows have the same repository, Issue, base, branch, worktree, and initial HEAD. The record is never published, and it is not evidence of a host or a session.

A new approved ADC makes the binding stale until `work bind` runs again. The command then adds one row for this ADC and keeps the frozen fields, also when the remote base advanced. For the same ADC, `work bind` reads the remote base again and requires the frozen SHA. A binding of another repository, Issue, or worktree stops the command and stays unchanged.

`work recover ISSUE` checks an existing record against the repository, the Issue, the ADC, the worktree, the branch, and HEAD. It does not read the pull request. It returns `BLOCKED` when the remote base moved. It never creates or reconstructs a missing record from a pull request, a base ref, or the current checkout.

An execution epoch replaces this record. When epoch files or an adopted execution exist, `work base`, `work branch`, `work bind`, and `work recover` stop ([Execution epoch reset](#execution-epoch-reset)).

The host creates and removes worktrees and may own the local branch. The runtime does not rename a branch, and it performs no automatic rebase or merge.

Compatibility: `work adoption-plan`, `adoption-apply`, and `adoption-refresh` and the `PASES_EXECUTION_ADOPTION_V1` records belong only to Issue #63 and PR #64. This Issue is closed, so the commands always stop. The records stay readable and unchanged and cannot be used for new operations. Their `historical_binding_provenance=UNVERIFIED` states that the original execution is not proven.

<a id="req-rt-006"></a>
<a id="req-rt-006-review-pr-establishment"></a>
### 3.7 REQ-RT-006 Review PR establishment

`pr ensure ISSUE --branch-ref REF --base-ref REF --title TITLE --body-file PATH` creates or reuses the one pull request of the bound work. It needs a clean worktree on the bound branch and the frozen base ref. The remote branch must already have the local HEAD, because the command does not push.

The body has exactly one separate line `Closes #N` or `Refs #N` for this Issue. A wrong, second, or missing line stops the command before a write. `Closes #N` closes the Issue with the merge. `Refs #N` leaves it open for a later completion ([REQ-RT-008](#req-rt-008)).

The command uses the one open pull request with the exact base and head, or it creates one that is not a draft. It stops for a draft, a fork, a closed match, or more than one match. It never rewrites, converts, or duplicates a pull request. After a lost response it searches again and does not send a second request to create one.

After that, the command reads the pull request back and checks its repository, base, head, HEAD SHA, and state. It stores an immutable PRBinding and a checkpoint below `.p_ases/`. A later HEAD of the same branch uses the same pull request and adds a new PRBinding. The command changes no Issue label. It never changes the title or the body of an existing pull request, and it reports a difference ([REQ-RT-037](#req-rt-037)).

Required Checks that are pending do not stop this command. They stop the later gates.

When the base moved before the first pull request, the command records the proof that [REQ-INT-001](#req-int-001) defines. When the base moved later, it needs a verified Activation advance or, for an execution epoch, [main integration](#main-integration-and-effective-base-evidence).

| Condition | Required behavior |
|---|---|
| Missing or unreadable body file, or a wrong Issue association | Stop before any GitHub write. |
| Dirty worktree, another branch, or another base ref than the bound one | Stop before any GitHub write. |
| The remote branch differs from the local HEAD | Stop before a pull request is created. |
| Several matches, a closed match, a draft, or a fork | Stop without a change. |
| The pull request exists, but the readback or the local record fails | Report the failure. The same command uses the existing pull request. |

<a id="req-rt-007"></a>
<a id="req-rt-007-implementation-contract-bytes-and-storage"></a>
### 3.8 REQ-RT-007 Implementation Contract bytes and storage

The ADC is one top-level comment on its Issue. Its body is the exact bytes of the ADC. A separate `PASES_ADC_POINTER_V1` comment names the comment ID, the SHA-256, the byte length, the predecessor, and the state `draft` or `approved`. Each new pointer is added to this journal. Old comments and pointers stay unchanged.

ADC requirement bullets preserve stable `REQ-N` and area-scoped `REQ-AREA-NNN` identifiers (for example, `REQ-WF-001`) for downstream specification/design/test traceability. Phase evidence does not infer a requirement or rewrite its identifier; before `ready`, every exact ADC requirement identifier must resolve through the canonical test/Oracle traceability matrix.

`adc validate ISSUE PATH` accepts UTF-8 text without NUL or credential material. The text has one title, the required sections, unique requirement IDs, and a checklist of Markdown checkboxes. The command changes no byte and writes nothing. A valid structure does not approve the contract.

`adc publish` needs an open Issue. It adds the exact bytes as a comment, reads the comment back, and then adds and reads back the pointer. The same ADC with the same state is idempotent. An approved ADC needs the approval of the owner ([REQ-GRD-001](#req-grd-001)). A changed approved ADC also needs `--supersede`, and the old comment stays. A changed or competing pointer stops the command.

`adc verify` reads the pointer and its named comment and compares the Issue, the byte length, the SHA, and the exact bytes. It does not accept another comment in its place.

`adc restore` makes this check first and then writes the destination without loss of a local change ([REQ-RT-036](#req-rt-036)).

Older Issues hold their pointer in an `## Agent Development Contract` block of the Issue body. The runtime can read this block. When such an Issue starts the journal, keep the block unchanged. The first journal record names the Comment ID of the old pointer as its predecessor, or `none` when there was no old pointer. Do not delete or rewrite the block unless a separately approved migration format records its exact prior bytes and predecessor.

<a id="req-rt-036"></a>
<a id="req-rt-036-restore-of-a-contract-without-loss"></a>
### 3.9 REQ-RT-036 Restore of a contract without loss

`adc restore ISSUE PATH` MUST verify the contract on GitHub before it reads the destination.

| Destination | Result |
|---|---|
| It does not exist | The command creates it, with its parent folders. It never overwrites a file that appears after the check. |
| It has the same bytes | The command succeeds and writes nothing. |
| It has other bytes | The command changes nothing, stops with exit code 2, and names `--replace`. |
| It has other bytes, and the caller gives `--replace` | The command saves a backup, verifies it, and then replaces the file in one step. |
| It is a symbolic link or not a regular file | The command stops. |

The backup is in the same folder. Its name is `NAME.DIGEST.bak`, where `DIGEST` is the first 12 characters of the SHA-256 of the old bytes. The command writes the backup to a temporary file, verifies it, and then gives it its name, so an interruption leaves no incomplete backup. An existing backup with the same bytes is used again. An existing file with that name and other bytes stops the command.

Immediately before the replacement, the command reads the destination again and stops when it changed. Every failure leaves the local file unchanged. The command does not delete a backup.

The result keeps the status `RESTORED`. `changed` tells whether the command wrote the destination, and `backup` is the path of the backup or null. The reason of a stop goes to standard error.

<a id="req-rt-008"></a>
<a id="req-rt-008-self-review-and-delivery"></a>
### 3.10 REQ-RT-008 Self-review and delivery

`delivery readiness` passes only when these records pass for the same Issue, pull request, HEAD, ADC, and Plan: Verification, Acceptance, the self-audit, and the V3 Independent Review. Verification and Acceptance must be published on the Issue. The Issue must be in `verification`, or in `user-review` with the exact existing session and its passing Readiness. It must have no `attention:*` label. An unaccepted dependency stops Readiness.

The self-audit gives one result with evidence for each requirement and each checklist item of the current ADC. The Independent Review gives one result for each required unit. Every result must be `PASS`. An open A or B finding, or a C finding that the reviewer marked as blocking, stops Readiness. The records contain IDs, results, and evidence references, and no text of the contract. They prove structure and identity, not semantic truth.

Required Checks are part of Verification. Each one is the newest run on the HEAD from the trusted App, and only the conclusion `success` passes. A profile without Required Checks cannot pass. A new commit, a new ADC, or a new Plan makes every earlier record stale.

`delivery final` calculates Readiness again and compares it with the saved record. It also needs an approved User Review with unchanged feedback, and a pull request that GitHub can merge. It reads the live state again at the end and stops on any difference. Its result names the base ref. It does not merge, and it is not merge authorization. GitHub enforces its branch and merge constraints at merge time.

Ordinary Phase, Readiness, User Review, and owner merge checks do not query the Ruleset inventory, managed ownership, `NOOP`, or the effective policy. A `solo_owner` result identifies `review_mode=solo_owner`, leaves `branch_protection_sha256` null, and binds the P-ASES gates that were actually verified. The `external_reviewer` mode also needs the formal GitHub review and the branch protection.

`PASES_FINAL_DELIVERY_V1` is the basic record. V2 adds an Activation advance, V3 the `solo_owner` mode, V4 main integration, and V5 the proof of a base that moved before the first pull request. Existing serialization and digests of each version stay byte-for-byte compatible.

`delivery finalize ISSUE PR` needs a merged pull request whose merge commit is in the default branch. For `Closes #N`, it only reads, and GitHub must have closed the Issue.

For `Refs #N`, `delivery finalize` closes the Issue only when the latest Activation record has schema V2 or V3 and became effective after the merge. [REQ-F01-207](workflow-spec.md#req-f01-207) defines the order of the checks, the Issues that stay open, and the results. For V2 it opens the administrator login only after every other check passed, and then reads the Ruleset and the effective policy. For V3 it opens no login and reports the Ruleset as skipped. Both need a clean local default worktree at the current main.

The command stores one exclusive close intent, sends at most one close request, and reads the Issue state directly, in the list, and directly again. After an unclear response, it only reads the state. It never repeats the request and never reopens an Issue.

Before the merge of a pull request with `Refs #N`, its title, body, and commit messages, the planned merge message, and its GitHub links must contain no closing reference. The detector covers the forms of close, fix, and resolve, in any case and with an optional colon, and both `#N` and `OWNER/REPO#N`. An incomplete read stops the merge. `delivery finalize` repeats this check for the merged pull request and the merge commit.

<a id="req-rt-009"></a>
<a id="req-rt-009-failure-logging-and-cleanup"></a>
### 3.11 REQ-RT-009 Failure, logging, and cleanup

An invalid profile stops a command that needs it before any work. An unknown scope never becomes broader. Commands run other programs without a shell. The runner of Plan and gate commands has a time limit and an output limit, and it replaces given secrets in the output. A failed GitHub request names its method and endpoint. Tokens and payload contents are never printed.

When a GitHub identity or result is unclear, the command stops, or it reads the state again. It does not repeat a write that may have succeeded. Local records are replaced in one step, so a failed write keeps the earlier record, and its temporary file is removed. Skipped targets and unexecuted platform tests are reported as unverified, not passed.

<a id="req-rt-037"></a>
<a id="req-rt-037-a-different-pull-request-text-is-reported"></a>
### 3.12 REQ-RT-037 A different pull request text is reported

`pr ensure` compares the title and the body of an existing pull request with `--title` and the content of `--body-file`. Before the comparison, it makes the line ends equal and ignores white space at the start and the end of the complete text.

When the title or the body differs, the status is `PR_TEXT_NEEDS_CHANGE` instead of `PR_READY`, and the exit code is 2. `reasons` names what differs and how to correct it. The PRBinding and the checkpoint are saved as for `PR_READY`, because they do not contain these texts. When both are equal, the result does not change.

The command never writes the title or the body of an existing pull request. The correction depends on the state:

| State | Correction that the reason names |
|---|---|
| Before User Review starts | Change the pull request with `gh pr edit`, or correct the title or the file. Then run the same command again. |
| After User Review started | Do not change the pull request. Use the title and the body that it has now. A necessary change needs an approved rework (`USER_REVIEW_REWORK`). |

User Review started when the Issue has `phase:user-review`, or when it has `phase:verification` and a local User Review session of this HEAD exists. A rework returns the Issue to an earlier phase, so the first row applies again.

For an Issue with an execution epoch, a difference still stops the command.

<a id="req-rt-010"></a>
<a id="req-rt-010-observable-behavior"></a>
## 4 REQ-RT-010 Observable behavior

Most commands print one JSON object with a status. A stopped command returns a nonzero exit status and gives its reasons. A stop of the `verification`, `acceptance`, `work`, `pr`, `audit`, `delivery`, `recovery`, and `user-review` namespaces is JSON with the status `BLOCKED`. In the other namespaces, an error can also be one line on standard error.

The output identifies the affected Issue, contract SHA, HEAD, and gate result where they apply, without credentials. Read-only commands never mutate Issue, PR, profile, or source documents.

<a id="req-rt-011"></a>
<a id="req-rt-011-data-and-api-formats"></a>
## 5 REQ-RT-011 Data and API formats

`.agent/project.json` uses schema version 2 with `initialized: true`. It has `project_name`, `components`, `branch`, `workspace`, `milestones`, and `hooks`. Optional fields are `activation`, with only `issue_number`, and `final_delivery`, with only `review_mode`. Unknown fields, duplicate keys, and symbolic links are rejected.

`branch` has exactly `prefix`, `max_slug_length`, `cleanup_on_switch`, and `required_checks`. Each required check is an object with a `name` and an optional `trusted_app_id`. The final gates need the App ID of every check and at least one check.

The runtime checks only the type of `components`, `workspace`, `milestones`, and `hooks`. It does not run these hooks and does not use the content.

A contract checklist consists of Markdown checkbox items. Bare Unicode `☐` items and plain numbered prose headings are not accepted substitutes.

Local records are below `.p_ases/`, and the records of one Issue are in folders with its number. They hold identities, digests, and results. They are not committed, and a local execution record is never host-provenance evidence.

<a id="req-rt-012"></a>
<a id="req-rt-012-security-and-privacy"></a>
## 6 REQ-RT-012 Security and privacy

Every P-ASES GitHub API read and write uses `gh` through `runtime/p_ases/github.py`; there is no connector, SDK, direct HTTP, curl, or UI-write path. The only other caller of `gh` is the device login in `admin_auth.py`. JSON request bodies are serialized to stdin using `gh api --input -`, never placed in argv or logs.

Git repository operations use the existing Git boundary. Fetch, push, and remote-ref/object readback are the only GitHub-hosted transport exception and are limited to repository refs and objects; they do not replace `gh` for Issues, PRs, comments, checks, Actions, policy, Rulesets, merges, labels, or closure.

Local records are Issue-scoped and should remain uncommitted. Host worktree placement, access control, resume, and cleanup remain host-owned. `.worktreeinclude` is optional project-owned configuration for ignored files; no secrets or ignored files are inferred or copied.

<a id="req-rt-013"></a>
<a id="req-rt-013-error-and-boundary-behavior"></a>
## 7 REQ-RT-013 Error and boundary behavior

| Condition | Required behavior |
|---|---|
| The profile is missing or invalid | `project status` returns `UNAVAILABLE` and changes nothing. |
| The Issue is closed, or the ADC is missing, not approved, stale, or invalid | `context show` reports that state without a mutation. Work commands stop. |
| The worktree is dirty | `work branch`, `work bind`, `work recover`, and `pr ensure` stop. `work base` stops when no binding exists. |
| The base branch is unknown, or the remote base differs from the given SHA | Stop before the branch changes. |
| The binding belongs to another repository, Issue, or worktree | Stop and keep the binding. |
| A new ADC is approved after the binding | Run `work bind` again. The frozen fields stay. |
| The remote base moved after the binding | `work recover` returns `BLOCKED`. No rebase occurs. |
| The remote branch differs from the local HEAD | `pr ensure` stops before it creates a pull request. |
| The pull request is a draft, a fork, closed, or one of several matches | Stop without a change. |
| The ADC comment differs from its pointer, its Issue, or its digest | Stop. Publish and restore write nothing. |
| A Required Check is missing, pending, or not `success` | Verification does not pass. |
| Evidence does not pass, or it belongs to another HEAD, ADC, or Plan | Readiness does not pass and gives its reasons. |
| `delivery finalize` runs before the merge | Stop without a change. |
| A GitHub request fails, or its response is invalid | Stop, and give the method and the endpoint. |
| A target cannot run on this host | Report it as unverified, not as passed. |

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

`python -m p_ases delivery gate-policy ISSUE` pins and reads the immutable gate selection for an Issue. An existing selection names one exact historical Activation record and does not change later. A new `p-ases-v1` selection uses the newest verified consumer Activation of the repository that became effective before the Issue was created ([REQ-F01-006](#req-f01-006)).

An Issue without such an Activation returns `UNDETERMINED`, and the runtime does not switch it to another gate. The command never changes phase labels.

Compatibility: Issues #26–#32 in `puchinya/ai-agent-workflow` select `bootstrap-legacy-v1`. They are the closed migration to P-ASES. Their `PASES_BOOTSTRAP_REVIEW_V1`, `PASES_BOOTSTRAP_INDEPENDENT_REVIEW_V1`, `PASES_BOOTSTRAP_INDEPENDENT_CONTEXT_V1`, and `PASES_ACTIVATION_V1` records stay readable and unchanged. `delivery bootstrap-check` accepts only Issues #27–#32. These records and this command cannot be used for new operations. They never give ordinary P-ASES readiness, a review, an approval, merge permission, or Issue closure.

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

If PR creation fails after push, an exact one-parent, one-file branch matching the current subject remains resumable on retry; any drift or ambiguous PR state fails closed. When that branch exists only on the remote, the retry fetches its exact ref and verifies the fetched full SHA against the prior `ls-remote` observation before creating a local branch. All parent, diff, profile, clean-worktree, and remote-SHA checks still apply. No Activation is recorded before merge.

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

The Ruleset commands work only for the Activation of this repository. They are bound to the repository ID and the owner ID of `puchinya/ai-agent-workflow` and to Activation Issue #57. Another repository can skip the Ruleset ([REQ-E2E-001](workflow-spec.md#req-e2e-001)).

`delivery consumer-activation-preflight` is read-only. `consumer-activation-ruleset-plan --output PATH` requires a clean worktree and binds a canonical JSON plan to the committed profile, repository and owner IDs, default branch and current SHA, trusted check/App-ID pairs, current effective policy evidence, managed Ruleset identity/body, and open-PR impact. The plan includes the exact Ruleset payload, operation, blockers, and SHA-256.

`consumer-activation-ruleset-apply --plan PATH --owner-decision-comment-id ID --approval-comment-id ID` verifies an unchanged Ruleset and returns `VERIFIED`; this needs no approval. When a write is necessary, it verifies both approvals ([REQ-F01-205](workflow-spec.md#req-f01-205)). Then it returns `ADMIN_AUTH_REQUIRED` with exit code 2 and writes nothing.

`consumer-activation-admin-apply` makes the change. It takes the same two comment IDs and verifies both approvals before the administrator login. Before writing, it revalidates the exact, unedited two-line approval of the owner on Activation Issue #57, the current repository and admin identity, all plan inputs, and readable policy sources. A plan permits at most one repository Ruleset POST or PUT. After the write, the runtime requires exact Ruleset detail and effective-policy readback before it appends ownership evidence to #57. A lost or malformed response may be reconciled by exact fresh reads; an ambiguous state never triggers a second write or rollback.

HTTP 403 is unavailable evidence and never means unconfigured.

Every command that needs the administrator login ([REQ-F01-206](workflow-spec.md#req-f01-206)) supports only `isolated-gh-device`. A shared CLI/direct-runtime guard checks known Cloud, hosted, CI, SSH/remote markers, requires an interactive terminal with visible output, and requests explicit operator confirmation of local host control. Local Codex, local Claude Code, and owner-controlled local VMs use the same checks. This is an operational trust assumption, not cryptographic host attestation.

Device mode runs `gh auth login --hostname github.com --web --git-protocol https --insecure-storage` in a new private mode-0700 `GH_CONFIG_DIR` after the local challenge is visible, and strips all four ambient GitHub token variables from login and Admin API children. It never falls back to PAT, App, network-secret, ordinary saved `gh` auth, SDK, direct REST, or another writer. If local confirmation, device login, owner identity, repository Admin permission, or a complete policy source read fails, return blocked without policy writes.

Normal `gh` config remains unchanged; cleanup removes only the temporary directory and does not revoke the OAuth grant. Every Admin identity, permission, protection, Ruleset, and effective-policy read uses that same Admin client. Authentication does not supply the exact owner approval or authorize PR merge.

Compatibility: the Activation of this repository and Issue #63 use `PASES_OWNER_DECISION_V3` and `PASES_USER_REVIEW_DECISION_V3` with the channel `chat_confirmed_gh_v1`. These records report a chat approval together with a GitHub-authenticated owner action. They do not prove a signed or cryptographically authenticated chat event, and `approval_scope_sha256` binds the displayed scope but is not an attestation. Ordinary Issues cannot use them. They use the V4 route in [Owner authorization commands](#owner-authorization-commands).

The CLI cannot create V3 evidence. If a host cannot provide the direct user-role event, the V3 integration reports `CHAT_PROVENANCE_UNAVAILABLE` and writes nothing. No vague continuation, assistant text, arbitrary JSON or file, or another chat without trusted transfer authorizes a write. V1/V2 meanings and history remain unchanged. ADC, Ruleset, User Review, and Setup PR merge each have separate exact subjects.

For `final_delivery.review_mode: solo_owner`, `consumer-activation-setup` and `consumer-activation-verify` use V2 setup, approval, and Activation records. V2 binds exact committed profile bytes, trusted Required Checks, Ruleset identity, and effective policy digest. When the owner chose to skip the Ruleset, they use V3 records instead. V3 binds the same profile and checks, names the reason for the skip, and contains no policy evidence.

V2 Activations become effective when their record is created. V1 payload bytes and their `merged_at` effective time remain unchanged. Existing Gate Selections resolve through the strict Activation history prefix ending at their pinned record; new selection and successor issuance validate the full history.

<a id="issue-79-typed-correction-and-ordinary-merge-cli"></a>
<a id="10-issue-79-typed-correction-and-ordinary-merge-cli"></a>
<a id="verification-rework-and-ordinary-merge-commands"></a>
## 11 Verification rework and ordinary merge commands

For ordinary open same-repository Issues only, `python -m p_ases issue verification-rework ISSUE --repo OWNER/REPO --root ROOT --pr PR --plan PLAN.json --evidence FAIL.json --finding-id ID --reason TEXT` records one correction.

The command validates the current approved ADC, the frozen worktree Binding, the active Phase generation, and the open same-repository pull request with its exact HEAD and base. It also validates the canonical current Verification Plan, its complete normative requirement coverage, and its Oracle/Test trace. It needs a matching unresolved V3 category-A finding or a live-recomputed failed mandatory Verification receipt.

It refuses attention labels, prior User Review, B/C/D-only requests, a fourth correction, and incomplete/old-HEAD evidence. It records append-only `PASES_VERIFICATION_REWORK_INTENT_V1`, performs at most one complete-label replacement and records `PASES_VERIFICATION_REWORK_APPLIED_V1`. Unknown API outcomes are reconciled with direct/list/direct readback only. Untrusted public Issue comments do not constitute journal state. Existing authenticated collaborator records survive executor changes, including an unfinished Intent; original and successor authors remain separately evidenced.

`issue advance ISSUE verification` rejects an active pending correction Intent and requires a newer descendant commit after the latest Applied. Re-run all exact-HEAD technical gates without cross-HEAD caching before user review. A User Review session starts a separate authority boundary; the only later correction path is authenticated CHANGES_REQUESTED.

For ordinary `delivery owner-authorize-plan PR_MERGE`, supply `--target-issue`, `--pr`, `--head`, and current `--delivery-plan`, `--readiness`, `--verification`, `--acceptance`, `--self-audit`, `--independent-review`, and `--user-review-record` evidence, or `--target-issue` with `--from-records` in place of all the others ([REQ-AID-001](#req-aid-001)). Plan creation requires Final Delivery PASS and freezes its hash and subject plus the PR's base ref/SHA, title/body and merge method.

After the owner decision is published, its verified PR_MERGE carrier is not counted as a new user-review question; all actual feedback remains subject to exact-snapshot comparison. The merge needs its own plan. The owner approves it with the User Review whose request named this merge ([REQ-APR-003](#req-apr-003)), or separately; the final gate and base identity are rechecked before an at-most-once merge. Ordinary Issues use the V4 operator-reported CLI route in [Owner authorization commands](#owner-authorization-commands).

<a id="issue-81-standard-host-owner-authorization-runtime"></a>
<a id="11-issue-81-standard-host-owner-authorization-runtime"></a>
<a id="owner-authorization-commands"></a>
## 12 Owner authorization commands

The normative behavior is in the [Workflow specification, Owner authorization in standard hosts](workflow-spec.md#owner-authorization-in-standard-hosts).

`delivery owner-authorize-plan OPERATION --output PATH` remains read-only and creates one canonical, create-only exact plan. For ordinary Issue plans, `ADC_APPROVE` binds the exact ADC bytes and requires no current pointer; `ADC_SUPERSEDE` binds the exact approved predecessor pointer and successor bytes. `USER_REVIEW` binds its exact session, readiness, ADC, PR HEAD, and prior complete feedback snapshot. `PR_MERGE` binds the exact PR HEAD, base, Final Delivery subject, and current Verification, Acceptance, Self-Audit, Independent Review, Required CI, and User Review evidence.

`USER_REVIEW_REWORK` binds one current exact subject: the session, its Readiness and ADC, the current ADC pointer, the PR HEAD, the source HEAD, the complete feedback before the decision, and the remediation targets. The output of each plan contains the request for the owner ([REQ-APR-001](#req-apr-001)).

After and only after the direct same-conversation approval described in [REQ-OAC-001](workflow-spec.md#req-oac-001), `delivery owner-authorize-commit --plan PATH` consumes that plan and the same regular operation subject files used to build it. For a User Review or merge plan, `--from-records` finds them ([REQ-AID-001](#req-aid-001)). It requires the local approval record defined by [REQ-GRD-001](#req-grd-001). It accepts no consent flag, confirmation text, approval file, stdin consent, or claimed host/role/conversation fields.

The local record comes from host events or the owner's terminal and is not host attestation; the evidence channel therefore says `operator_reported_cli_v1` and makes no host-attestation claim.

For ordinary Issues, the Owner-decision record is a canonical `PASES_OWNER_DECISION_V4` comment on the target Issue. Its closed payload binds the repository and Issue, operation and exact subject digest, exact plan and operation-plan digests, approval-scope digest, optional PR/HEAD, configured owner ID, `operator_reported_cli_v1`, and predecessor comment ID.

V4 covers the operations `ADC_APPROVE`, `ADC_SUPERSEDE`, `ADC_POINTER_REPAIR`, `PR_MERGE`, `ISSUE_CLOSE`, `OWNER_RECOVERY`, `OWNER_EXCEPTION_CONTINUE`, and `OWNER_EXCEPTION_COMPLETE`.

User Review approval writes a separate canonical `PASES_USER_REVIEW_DECISION_V4` carrier on the target Issue, binding the exact review session, readiness, ADC, PR HEAD, feedback digest, plan, approval scope, owner ID, channel, and predecessor. `USER_REVIEW_REWORK` writes the dedicated V5 `CHANGES_REQUESTED` carrier with those historical session fields plus the current ADC pointer, source HEAD, remediation targets, and scope digest. V5 cannot satisfy User Review approval or merge checks. V4 and V5 are additive to V1/V2/V3 and do not reinterpret or rewrite those histories.

Immediately before each dependent write, the runtime rechecks repository/owner identity, authenticated GitHub actor, clean source HEAD, current Issue, exact plan and subject bytes, ADC pointer, Phase and Binding where required, and all existing operation-specific gates.

ADC publication uses the existing ADC pointer writer. It does not move the Phase. User Review sends the V4 decision through the existing exact-feedback evaluator. PR_MERGE invokes only the existing ordinary merge writer after Final Delivery PASS and an approval of this merge ([REQ-APR-003](#req-apr-003)). One plan writes one operation.

The decision carrier and each operation writer use at-most-once writes followed by exact direct/list/direct readback. If a response is ambiguous, `owner-authorize-resume` performs read-only reconciliation; it never repeats a possibly successful POST, pointer update, label update, or merge. A V5 rework decision is verified by `user-review sync/status`; only exact feedback and current subject readback may advance `user-review` to `execution`.

For the recovery of an ordinary PR_MERGE, a canonical durable attempt intent must bind the exact plan and decision carrier. If GitHub shows that exact PR was merged by the configured owner at the authorized HEAD and its auto-close closed an ordinary target Issue, resume may read only the exact V4 decision and then must complete exact merge readback. This exception is read-only and does not authorize another merge attempt. Without that intent and exact merged-PR evidence, closed-Issue owner-decision reads remain blocked.

Missing or malformed history, duplicate or changed carriers, failed pagination, actor mismatch, scope drift, an untrusted Issue post, or any stale plan subject returns a bounded failure before the dependent operation. GitHub API reads and writes use only `gh` through `runtime/p_ases/github.py`; Git uses the existing boundary.

Compatibility: `USER_REVIEW_REWORK_RECOVERY`, `user-review sync --recovery-plan`, and `delivery owner-authorize-push` belong only to Issue #81 and PR #82. This Issue is closed, so these commands always stop. Their `PASES_USER_REVIEW_REWORK_RECOVERY_V1` record stays readable and unchanged. It is not a User Review result or merge authorization, and it cannot be used for new operations. The V1–V3 records of Issues #57 and #63 also stay readable.

<a id="issue-71-local-v2-epoch"></a>
<a id="12-issue-71-epoch-2-predecessor-execution-records"></a>
<a id="artifact-roles-of-documentation-paths"></a>
## 13 Artifact roles of documentation paths

Phase receipts resolve the approved Artifact Impact Documents list by path root. `docs/specs` paths are specification artifacts, `docs/design` paths are design artifacts, and `docs/testing` paths are test-oracle artifacts. `docs/status` paths remain status evidence and are not used as a Phase artifact role.

<a id="issue-71-epoch-3-phase-generation-and-rebaseline"></a>
<a id="13-issue-71-epoch-3-phase-generation-and-rebaseline"></a>
<a id="execution-epoch-reset"></a>
## 14 Execution epoch reset

`issue phase-epoch-rebaseline ISSUE --root PATH` (alias `epoch-reset`) starts a new execution epoch for an ordinary Issue. The current approved ADC must contain exactly one `PASES_EXECUTION_EPOCH_RESET_AUTH_V1` marker, and the marker permits one application. It binds the repository, the Issue, the owner, the base, the branch, and the exact labels before and after the change. The reset moves the Issue from `ready`, `execution`, or `verification` to `requirements`.

The command needs an open Issue, a clean branch whose remote ref equals the local HEAD, and a base that is an ancestor of this HEAD. It refuses an Issue that already has an ExecutionBinding V1, and it never creates one.

It appends one Intent, replaces the complete labels at most once, reads them back, and appends the matching Applied record. Then it writes one epoch origin and one workspace attachment below `.p_ases/`. Each write has a write-once attempt marker. An ambiguous write is never repeated, and an existing Intent or Applied record stops a second reset. `--restore-local` follows [REQ-JRN-001](#req-jrn-001).

For an Issue with an epoch, phase evidence, the current Phase generation, and restart readers require the exact active epoch and its attachment. The comment ID and the body digest of the Applied record identify the active Phase generation. The reader verifies the current ADC, the complete Issue identity, the branch and base lineage, the local canonical files, and the direct/list/direct Intent/Applied journal. It never selects an older Binding, epoch, or Phase receipt as current. PRBinding and WorkCheckpoint carry the digest of the active epoch for Readiness and Delivery.

Compatibility: `issue phase-rebaseline` is an alias of `issue phase-restart`. The V1 adoption journal of Issue #63 and the V2 epoch records of Issue #71 stay readable and unchanged as evidence. They cannot be used for new operations. `phase_rebaseline.py` still contains the old writer, but no command calls it.

<a id="14-issue-71-successor-adc-phase-rework"></a>
<a id="phase-rework-after-a-successor-adc"></a>
## 15 Phase rework after a successor ADC

`issue phase-rework ISSUE --root PATH` returns an ordinary Issue from `verification` to `requirements` when its current approved ADC contains one `PASES_PHASE_REWORK_AUTH_V1` marker. The marker binds the Issue, the owner, the base, the branch, the pull request and its HEAD, the active epoch, and the exact labels. It permits one application.

The command needs the active epoch, the open pull request at the exact HEAD, and no User Review session. It requires the current Verification Plan, Verification, Acceptance, Self-Audit, and Independent Review, and it recomputes Readiness before the Intent. The append-only Intent binds the current ADC, Readiness, Issue, PR, and epoch.

The command performs at most one complete-label replacement and appends Applied only after exact readback. The Applied comment becomes the active Phase generation; the epoch digest and attachment remain rooted at their original ADC. A completed rework returns `NOOP`. After an interrupted attempt, the command stops. It never resends an ambiguous write.

<a id="issue-71-main-integration-current-base"></a>
<a id="15-issue-71-main-integration-and-effective-base-evidence"></a>
<a id="main-integration-and-effective-base-evidence"></a>
## 16 Main integration and effective-base evidence

An execution epoch retains its original frozen base. Each integration edge that a current ADC authorizes is represented by a separate immutable Evidence V2 comment and PRBinding V6; it does not rewrite the epoch, predecessor Binding, or Phase history. The first edge is V4→V6 and later edges are V6→V6, each naming the exact predecessor proof. The historical reader validates immutable edge references without reapplying the current ADC or live PR base; the current resolver validates only the latest proof against the live subject.

The evidence reader recomputes the current ADC marker, PR subject, ordered merge ancestry, tree, and canonical path-set digests from source facts. If PR ensure sees a base beyond the frozen origin, it validates immutable history first and delegates current-ADC Binding advancement to the integration writer; that writer validates the exact current ADC and live subject before appending. Strict current resolution remains required after the successor Binding is written, while frozen-base PR ensure continues to use strict history resolution up front.

The writer requires an active epoch, an open same-repository non-draft PR in execution or verification, no active User Review session for the exact PR HEAD, and a clean worktree. It creates the Evidence V2 comment once, reads it back directly and through the Issue comment list, appends the V6 Binding, then appends WorkCheckpoint V3. Each append is read back before the next step. Exact completed retries are read-only. A confirmed partial operation may append only its exact missing successor; ambiguous writes are never repeated.

After a completed operation, a current-ADC-authorized first-parent descendant may append a new V6 Binding and WorkCheckpoint for the same immutable evidence only after the current PR subject and exact evidence payload are revalidated; it never creates another evidence comment or changes the effective-base edge. The integration writer does not change Phase or create a normal Phase receipt.

When a successor ADC continues a completed integration, its `PASES_MAIN_INTEGRATION_CONTINUATION_AUTH_V1` marker binds the approved current ADC and its artifact scope, the direct predecessor ADC, the existing Evidence V2, the predecessor PRBinding V6, and the live Issue, PR, base, branch, epoch, and HEAD. The runtime reuses the existing evidence and appends only the PRBinding V6 successor for the current ADC and a WorkCheckpoint V3. It does not create another merge or evidence comment, change Phase, or mutate Issue state.

The continuation marker of the current ADC states its own path scope, path count, and digest. The scope of an earlier `PASES_MAIN_INTEGRATION_AUTH_V3` marker stays evidence for the earlier integration only and never becomes the current edit allowlist.

The continuation marker is one canonical JSON object with an exact field set. Its operation ID is `SHA256(b"PASES_MAIN_INTEGRATION_CONTINUATION_AUTH_V1\0" + canonical_json(marker_without_operation_id))`. Before a local write, the reader verifies the current approved ADC pointer and its exact artifact list. It reads the owner-authored direct predecessor ADC through direct/list/direct reads, and checks its byte length, its SHA, and its preserved AUTH_V3 marker. It also verifies the existing Evidence V2 through its pinned comment ID and digest, and the exact predecessor V6 Binding.

It then checks the active epoch, open Issue and PR, single deferred-close association, current base and branch refs, and the pinned observed HEAD. First-parent descendants from the predecessor Binding must reach the live clean PR HEAD; every commit is checked for deletions or renames, and all changed paths must remain inside the current ADC allowlist. The resolver accepts only the resulting current-ADC V6 Binding that still points to the immutable Evidence V2. An exact retry reuses an already written Binding or checkpoint; changed subjects fail closed before another write.

PR ensure, Verification, Acceptance, Readiness, Final Delivery, merge preflight, and User Review start share the same effective-base resolver. A base change beyond the latest authorized edge is rejected unless a later current ADC separately authorizes it. Activation current-base evidence remains a separate schema and route. Final Delivery V4 is additive; the other versions retain their canonical forms. PRBinding V7 and Final Delivery V5 carry the base proof of a first pull request ([REQ-INT-001](#req-int-001)).

<a id="generic-owner-recovery-plan-and-apply"></a>
<a id="16-generic-owner-recovery-plan-and-apply"></a>
## 17 Generic Owner Recovery plan and apply

`python -m p_ases recovery plan ISSUE PR TARGET_PHASE --blocker TEXT --expires-at UTC --output PATH` performs a read-only snapshot and creates a canonical OWNER_RECOVERY authorization plan. It records exact available repository/Issue/PR/branch/HEAD/base/epoch/Phase/labels/current-ADC facts, blockers, allowed paths, target Phase, expiry, one-use limit, and prohibited operations. Planning does not require Verification, Acceptance, Review, or Readiness to pass; unavailable facts are explicit and unstable identity cannot authorize a write.

An invalid current ADC pointer or referenced body may be recorded as unavailable, but Recovery planning does not repair it.

`python -m p_ases recovery apply --plan PATH --approval-comment-id ID` revalidates the exact canonical plan, direct Owner Decision V4, subject and scope digests, expiry/use limit, clean workspace, current Issue/PR/ADC/epoch/branch/HEAD/base/Phase/labels, and target. If current ADC verification or active-epoch readback fails, apply blocks before writing an Intent, changing labels, or appending an Applied root. Recovery apply does not restore or supersede an invalid ADC pointer/body; that requires a separately authorized canonical ADC repair route.

The V4 decision may come from the in-process direct-chat channel (`operator_reported_chat_v1`, OWNER_RECOVERY only, [REQ-OAC-013](workflow-spec.md#req-oac-013)) or the standard-host operator channel (`operator_reported_cli_v1`); both bind the same plan, subject, scope and authenticated owner.

A nonblocking OS lock serializes each operation ID across concurrent callers; a competing process stops before any GitHub write, and the kernel releases the lock if its holder exits. The current-epoch reader rejects every unmatched Recovery record by default.

Only the Recovery writer may read through one newest unmatched Intent when its operation ID exactly matches the locked plan; the pending Intent does not become the active root. It appends one Intent, performs at most one exact authorized phase-label transition, and appends one Applied root with direct/list/direct readback. Local attempt-state bytes are flushed before atomic replacement; POSIX also flushes the parent directory, while Windows uses `MoveFileExW` with `MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH`.

A complete operation is a read-only NOOP; uniquely evidenced partial completion resumes only its next missing step. Ambiguous writes are never retried. The result is `RECOVERY_AUTHORIZED` with quality status `NOT_RUN`; it is not a Phase receipt or Verification, Acceptance, Self-Audit, Independent Review, Readiness, or User Review PASS. It cannot authorize merge, Ruleset/Admin, Setup PR merge, Activation, Issue close, release, or tag push.

For every canonical ordinary Issue, the canonical `ADC_SUPERSEDE` route can repair a missing or changed named ADC comment when the current approved pointer journal itself is valid. A target must be an open same-repository non-PR Issue of kind single or child ([REQ-KIND-001](workflow-spec.md#req-kind-001)). Issues #57 and #63 and the bootstrap Issues of this repository are excluded.

The exact owner plan binds the approved predecessor pointer, complete direct/list/direct observations of its pointer record and named comment, the observed body digest/length or missing state, the exact successor ADC bytes, plan digest, and approval-scope digest. A separate exact `ADC_SUPERSEDE` Owner Decision is required. Before each publication step, the runtime rechecks the observation; it appends the successor ADC and pointer record through the existing writer and never edits or deletes damaged comments or pointer history.

Malformed, competing, edited, duplicated, incomplete, drifting, foreign-authored, or otherwise ineligible subjects block before publication. This route does not create an OWNER_RECOVERY root, change Phase labels, or grant a general force operation.

<a id="issue-88-immutable-object-reads-and-performance-regression-controls"></a>
<a id="issue-88-shared-immutable-git-object-reads-and-performance-regression-controls"></a>
<a id="shared-github-and-git-object-reads"></a>
## 18 Shared GitHub and Git object reads

These requirements reduce repeated GitHub reads of immutable Git objects and live state while keeping each gate's live-state checks and evidence meaning intact. They cover Readiness, Verification, Acceptance, Phase receipt reissue, implementation-scope record validation, and the slow operations that [REQ-PERF-007](#req-perf-007) names. The design is in [Runtime design](../design/runtime-design.md#issue-88-immutable-object-reads-and-performance-regression-controls).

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

A change of these reads is measured before and after with the same fixed history fixture and environment. The measurement includes the immutable-object fetch count, the total GitHub GET count, and the wall-clock duration. An immutable-object fetch reduction of at least 80 percent against unshared reads is the target. The measured result and category breakdown are reported, with an explanation when the target is missed. No timing or reduction is claimed before measurement.

On complete normal fixtures, gate verdicts, subjects, and evidence digests remain equal. Negative conditions retain their rejection outcomes and write counts. Live repository reads for a measurement are read-only and do not alter the history of an Issue.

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

For each operation that was slow before the shared passes, the targets are at most 50 percent of the former GET count and at most 45 seconds. A missed target is reported with its breakdown and is not reported as met. Verdicts, subjects, record bytes, and the kind and order of writes remain equal for the same input.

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

A command can report its combined reads, their GraphQL cost, its REST GETs, and its reads that a combined result served. The [access record](https://github.com/puchinya/ai-agent-workflow/blob/main/docs/status/issue-98-minimal-github-access.md) lists the measured operations. It gives the REST GETs, the counted GETs, and the GraphQL requests and cost before and after the combined reads for each of them and for the other operations that read GitHub.

For each measured operation in that list, the targets are at most 20 percent of the requests without shared passes and combined reads, with REST and GraphQL requests added together, and at most ten counted GETs. `delivery readiness` uses at most nine counted GETs. A missed target is reported with its breakdown. Verdicts, subjects, record bytes, and the kind and order of writes remain equal for the same input.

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

Each waived gate keeps its observed status in the exception evidence and never becomes `PASS`, and the quality status is `NOT_RUN`; subsequent ordinary gates evaluate normally against the then-current subject. Historical ADCs, Bindings, Phase receipts, gate selections, reviews, and Owner decisions remain unchanged.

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

For V3 skipped Ruleset setup, bind the existing separate PR_MERGE decision to the exact repository owner, Activation Issue, setup PR HEAD, base and PR content. The setup PR must leave the Activation Issue open. Verify trusted checks before the merge, and an independent approval on the exact HEAD or the solo-owner review that the plan selects ([REQ-E2E-001](workflow-spec.md#req-e2e-001)). This path supports the verified consumer repository identity without changing the pinned V2 history.

After the merge of a setup PR, `delivery consumer-activation-setup` continues with this PR and records the Activation ([REQ-F01-208](workflow-spec.md#req-f01-208)). For V3, use `--skip-ruleset` again. `--new-setup-pr` gives up a merged V2 setup PR that cannot be verified and starts a new setup.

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

For an ordinary Issue, `adc publish --state approved` requires the matching owner decision for the exact ADC bytes. It stops when the Issue kind cannot be decided or a `kind:*` label contradicts it ([REQ-KIND-004](workflow-spec.md#req-kind-004)), so a wrong or missing label cannot hide this requirement. The older routes of Issues #57 and #63 and of the bootstrap Issues in this repository do not change, and no other Issue can use them.

The schema and bytes of GitHub records do not change. These local records prevent procedural mistakes. They are not host attestation and do not stop deliberate falsification.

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

`adc preflight --candidate` reads the Artifact impact in the same way as the `ready` gate. It returns `BLOCKED` when the contract declares test documents without the traceability matrix, or when the Artifact impact cannot be read. The message names the entry to correct. The command also checks the approval summary ([REQ-APR-005](#req-apr-005)). An owner plan that approves or supersedes a contract uses this preflight, so it stops before the owner is asked. A later scope record does not replace the entry in the contract.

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
| State | Read the conditions of `delivery next` up to the `Closes` line. The Git hooks and the scope snapshot do not stop the command. Then check the request for the owner ([REQ-APR-005](#req-apr-005)) |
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

A step has the status `DONE`, `REUSED`, `NEEDED`, `BLOCKED`, `WOULD_RUN`, or `NOTHING_TO_DO`. `NEEDED` names a decision or a result that the command cannot make: the Plan input, a manual observation, a command of another environment, the artifact type, the self-audit, the Independent Review, or a correction of the approval summary in the pull request text. `BLOCKED` names a check or a saved result that did not pass, also a failed manual observation. Both have a next step. For a manual observation and for the self-audit, the command writes a form without a result into `.p_ases/runs/`. It never writes over a form.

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

`delivery run ISSUE --dry-run` shows each step, each planned command with its number of records, and each write to GitHub. It sends only read requests and writes no file. A step that depends on a later result shows the condition for its action. A wrong approval summary is shown as the only step after the state, as in a normal run.

A normal run names each step and each command on the error output before it starts. The result lists the steps with their seconds and their number of requests to GitHub, so a slow step is visible. The references of new comments stand under `writes`. An equal comment that existed before is not named there.

An agent still writes the text of the pull request. The runtime already publishes the results of Verification, Acceptance, and the review as comments, so a generated status text would be a second copy that can become old.

<a id="issue-130-approval-requests"></a>
<a id="approval-requests"></a>
## 26 Approval requests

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

The request for User Review adds the results of the saved records: the number of planned checks, the required checks of CI, the verdict of the Independent Review, the description of each finding that stays open ([REQ-APR-005](#req-apr-005) gives the rule for long descriptions), and a missing identifier of the reviewer. It states a pass only for a result that Readiness required. Requests for a rework, a recovery, or an exception show the facts of their plan.

`user-review start` checks the section in the pull request text, the length of the request, and the data of the merge before it saves a session. [REQ-APR-005](#req-apr-005) defines the earlier checks and the length. After the start, a change of this text makes the Readiness invalid. For a User Review that began before this rule without the section, the request asks only for the result and says that the merge needs its own approval.

<a id="req-apr-002"></a>
<a id="req-apr-002-the-owner-can-open-the-complete-contract"></a>
### 26.2 REQ-APR-002 The owner can open the complete contract

The request for a contract has a link to its complete text. The link works on every device that can open GitHub. `adc propose ISSUE FILE` writes the text as a comment on the Issue. The comment starts with the statement that the contract is not approved. It is no carrier and no record: it has no record marker, sets no pointer, and shows no progress of the Issue, and no gate reads it as an approval. The command writes the same text only once and reads it back. It writes nothing for a closed Issue, an invalid contract, a contract without the approval summary, or a request that is too long ([REQ-APR-005](#req-apr-005)).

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

`RULESET_PLAN_APPLY` is the exception, because its request must show the plan SHA ([REQ-F01-015](workflow-spec.md#req-f01-015)), and the Skill also shows the diff; it uses the buttons for an approval without a registered plan. Before the dialog opens, the agent sends the owner each link and file that the request names, and each text under `request_details` ([REQ-APR-005](#req-apr-005)).

Before the dialog opens, the runtime compares its input with the registered request. A dialog with the approval button opens only with exactly one active plan, its complete text, and the two buttons, and only at the source HEAD of the plan. A changed text, another question in the same dialog, and an answer that the agent wrote in advance stop it, and the agent gets the reason. While a plan waits for its approval, a dialog with another approval phrase as a button also does not open. Other dialogs do not change.

When the hook itself fails, the host can open the dialog without this check, and then its answer records no approval.

The answer counts only for the dialog with the same identifier, in the same session, and only for a plan that was not registered again after the dialog opened. The approval button, or an approval phrase that the owner types in the dialog, records the approval of this plan. When the answer also has another remark of the owner, it approves nothing. When the owner selected the approval and the runtime did not record it, the agent gets the reason.

The rejection button and a rejection phrase in the dialog have the effect of a rejection phrase in the conversation ([REQ-GRD-001](#req-grd-001)), also when the text or the record of the plan changed, and when another dialog opened after this one. Any other text, a closed dialog, and an answer without a recorded dialog approve nothing. A message that arrives while the dialog is open does not end it, unless it is a rejection phrase.

When the agent ends an answer and a presented plan still waits, this answer is held back, and the agent gets the exact input of the dialog. This also holds for an answer that shows the request only as text, shows more than one plan, or shows a plan of another source HEAD. The next answer is held back again only after the owner answered a dialog or a message arrived in the conversation. A report of a background task also counts as such a message. An open dialog alone does not count, because the host opens it without the owner.

So a session without the question dialog can end the answer with the request text, and a message of the owner approves it as before. When the owner asked to wait, the agent can end the answer too. Codex has no hook for its dialog, so it uses the text only.

An approval without a registered plan, for example of a release, a tag, a parent Issue, or the choice to skip the Ruleset, has no `approval_question`. The agent asks for it in the same dialog with its own button names that name the action. The runtime records no such answer, and the rules for this approval do not change.

The record keeps digests and times, and no text of an answer. A program that changes the hook events or the local records is outside this boundary, as for a message.

<a id="req-apr-005"></a>
<a id="req-apr-005-a-wrong-or-long-summary-is-reported-early"></a>
### 26.5 REQ-APR-005 A wrong or long summary is reported early

A wrong approval summary and a request that is too long are reported before the Independent Review.

**Length.** A request that comes from an approval summary has at most 1,900 characters. The runtime counts UTF-16 units, so an emoji counts as two. The question dialog of Claude Code refuses a longer text and names its limit only as about 2,000 characters. The lower value keeps a margin. The reason gives the current length and the limit, and says to shorten the summary.

Some values are not known at the time of an early check. The check uses their longest form:

- five digits for the number of checks and for the number of the request, twelve digits for a comment ID, and three digits for the number of open findings;
- the longer one of `ADC_APPROVE` and `ADC_SUPERSEDE`, of a link and an attached file, and of a review with and without a missing identifier.

A request that passed the check in `pr ensure`, `delivery run`, or `adc propose` therefore stays within the limit, as long as the numbers stay in this range and the title of the Issue, the summary, and the required checks do not change.

**Pull request.** These checks apply to an ordinary Issue in `solo_owner` mode. They read the current text on GitHub.

| Command | Result for a wrong summary or a request that is too long |
|---|---|
| `pr ensure` | `PR_TEXT_NEEDS_CHANGE` with the exit code 2 and the reason, as in [REQ-RT-037](#req-rt-037). After User Review started, it does not check the summary, because the text cannot change any more. |
| `delivery run` | The step `approval-request` has the status `NEEDED`, and no later step starts. The result is `STOPPED`, or `PREVIEW` with `--dry-run`. Without a problem, the output has no such step. |
| `user-review start` | The command stops before it saves a session. |

When the project profile cannot be read, `pr ensure` says under `reasons` that it did not check the summary. Without another problem, the status stays `PR_READY` and the exit code 0. `delivery run` is `BLOCKED` in this case.

**Contract.**

| Command | Result |
|---|---|
| `adc preflight --candidate` | A wrong summary is in `blockers`. The command does not read GitHub, so it counts the request without the title of the Issue. When no title fits, this is in `blockers`. When fewer than 256 characters are left for the title, `notices` gives their number. This check is for a new approval or a replacement. `ADC_POINTER_REPAIR` does not need it, and the message says so. |
| `adc propose` | It counts the request with the title of the Issue and stops before it writes a comment. |
| `delivery owner-authorize-plan` for `ADC_APPROVE` and `ADC_SUPERSEDE` | It counts the exact request and stops before it writes a plan. |

**Long findings.** When the descriptions of open findings make the request for User Review too long, the request gives their number instead, and says that the agent sent the descriptions in the conversation before it. The output of the plan command then has the complete descriptions from the saved review under `request_details`, without a cut or a replacement. The agent sends them to the owner before the dialog opens. Otherwise the request and the output do not change.

A request without an approval summary, for example for an exception or a recovery, has no such check. After User Review started, a length does not stop the request.
