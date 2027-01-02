<!-- agent-doc-type: design -->
<!-- agent-doc-schema: 2 -->
# Runtime and CLI Design

- Status: Approved
- Owning Issue: [Issue #7](https://github.com/puchinya/ai-agent-workflow/issues/7)
- Related specification: [Runtime and CLI Specification](../specs/runtime-spec.md)

<!-- contents:start -->
**Contents**
- [1 Context and goals](#1-context-and-goals)
- [2 Requirements traceability](#2-requirements-traceability)
- [3 DES-RT-001 Architecture](#3-des-rt-001-architecture)
- [4 DES-RT-002 Data flow and ownership](#4-des-rt-002-data-flow-and-ownership)
  - [4.1 DES-RT-035 Context result without a local path](#41-des-rt-035-context-result-without-a-local-path)
  - [4.2 DES-RT-036 Contract restore with a backup](#42-des-rt-036-contract-restore-with-a-backup)
  - [4.3 DES-RT-003 Implementation-base resolution ownership](#43-des-rt-003-implementation-base-resolution-ownership)
  - [4.4 DES-RT-004 Workspace binding and publication](#44-des-rt-004-workspace-binding-and-publication)
  - [4.5 DES-RT-005 Review-PR establishment sequence](#45-des-rt-005-review-pr-establishment-sequence)
  - [4.6 DES-RT-037 Comparison of the pull request text](#46-des-rt-037-comparison-of-the-pull-request-text)
- [5 DES-RT-006 Failure handling](#5-des-rt-006-failure-handling)
- [6 Migration gate policy](#6-migration-gate-policy)
- [7 DES-F01 Consumer Activation setup](#7-des-f01-consumer-activation-setup)
  - [7.1 DES-F01-001 Repository-scoped migration routing](#71-des-f01-001-repository-scoped-migration-routing)
  - [7.2 DES-F01-002 Activation locator and setup](#72-des-f01-002-activation-locator-and-setup)
  - [7.3 DES-F01-003 Verified activation evidence](#73-des-f01-003-verified-activation-evidence)
  - [7.4 DES-F01-004 Admin merge as approval](#74-des-f01-004-admin-merge-as-approval)
  - [7.5 DES-F01-005 Work eligibility](#75-des-f01-005-work-eligibility)
  - [7.6 DES-F01-006 Historical Activation pin](#76-des-f01-006-historical-activation-pin)
  - [7.7 DES-F01-007 Successor Activation](#77-des-f01-007-successor-activation)
- [8 Alternatives considered](#8-alternatives-considered)
- [9 Verification rework and merge boundaries](#9-verification-rework-and-merge-boundaries)
- [10 Owner authorization runtime](#10-owner-authorization-runtime)
  - [10.1 DES-OAC-002 Exact-plan and live-subject gates](#101-des-oac-002-exact-plan-and-live-subject-gates)
  - [10.2 DES-OAC-003 Versioned and separated decision carriers](#102-des-oac-003-versioned-and-separated-decision-carriers)
  - [10.3 DES-OAC-004 Single-use write and read-only recovery](#103-des-oac-004-single-use-write-and-read-only-recovery)
  - [10.4 DES-OAC-006 Compatibility-preserving recovery](#104-des-oac-006-compatibility-preserving-recovery)
  - [10.5 DES-OAC-009 Generic Owner Recovery authority](#105-des-oac-009-generic-owner-recovery-authority)
  - [10.6 DES-OAC-013 Refusal of chat-only exception approvals](#106-des-oac-013-refusal-of-chat-only-exception-approvals)
  - [10.7 DES-OAC-014 Git calls only in the Git module](#107-des-oac-014-git-calls-only-in-the-git-module)
- [11 Main integration runtime](#11-main-integration-runtime)
  - [11.1 DES-F01-111 Current ADC marker validation](#111-des-f01-111-current-adc-marker-validation)
  - [11.2 DES-F01-112 Read-only integration evidence validation](#112-des-f01-112-read-only-integration-evidence-validation)
  - [11.3 DES-F01-113 Create-only evidence writer](#113-des-f01-113-create-only-evidence-writer)
  - [11.4 DES-F01-114 Shared effective-base consumers](#114-des-f01-114-shared-effective-base-consumers)
  - [11.5 DES-F01-115 Checkpoint, Verification, and delivery binding](#115-des-f01-115-checkpoint-verification-and-delivery-binding)
  - [11.6 DES-F01-116 Forward base-advance boundary](#116-des-f01-116-forward-base-advance-boundary)
  - [11.7 DES-F01-117 Current-base resolution](#117-des-f01-117-current-base-resolution)
  - [11.8 DES-F01-118 Write boundary and Issue neutrality](#118-des-f01-118-write-boundary-and-issue-neutrality)
  - [11.9 DES-F01-119 Marker-derived path scope](#119-des-f01-119-marker-derived-path-scope)
  - [11.10 DES-F01-120 Lifecycle order](#1110-des-f01-120-lifecycle-order)
  - [11.11 DES-F01-121 Read-only Recovery planning](#1111-des-f01-121-read-only-recovery-planning)
  - [11.12 DES-F01-122 Exact Recovery authorization and revalidation](#1112-des-f01-122-exact-recovery-authorization-and-revalidation)
  - [11.13 DES-F01-123 Append-only Recovery journal](#1113-des-f01-123-append-only-recovery-journal)
  - [11.14 DES-F01-124 Recovery root and quality separation](#1114-des-f01-124-recovery-root-and-quality-separation)
  - [11.15 DES-F01-127 Ordinary-Issue ADC predecessor repair](#1115-des-f01-127-ordinary-issue-adc-predecessor-repair)
  - [11.16 DES-F01-128 Historical and current integration scope](#1116-des-f01-128-historical-and-current-integration-scope)
  - [11.17 DES-F01-129 Direct-predecessor pins and canonical Recovery](#1117-des-f01-129-direct-predecessor-pins-and-canonical-recovery)
  - [11.18 DES-F01-130 ADC scope preflight](#1118-des-f01-130-adc-scope-preflight)
  - [11.19 DES-F01-131 Approved edit-scope audit](#1119-des-f01-131-approved-edit-scope-audit)
  - [11.20 DES-F01-132 Successor ADC Phase receipt reissue](#1120-des-f01-132-successor-adc-phase-receipt-reissue)
  - [11.21 DES-F01-133 Append-only implementation-scope records](#1121-des-f01-133-append-only-implementation-scope-records)
- [12 Shared GitHub and Git object reads](#12-shared-github-and-git-object-reads)
  - [12.1 Context and goals](#121-context-and-goals)
  - [12.2 Requirements traceability](#122-requirements-traceability)
  - [12.3 DES-PERF-001 Verified object cache and path traversal](#123-des-perf-001-verified-object-cache-and-path-traversal)
  - [12.4 DES-PERF-002 Command context propagation and derived evidence](#124-des-perf-002-command-context-propagation-and-derived-evidence)
  - [12.5 DES-PERF-003 Live reads, validation, and bounded failure behavior](#125-des-perf-003-live-reads-validation-and-bounded-failure-behavior)
  - [12.6 DES-PERF-004 Operation diagnostics and progress](#126-des-perf-004-operation-diagnostics-and-progress)
  - [12.7 DES-PERF-005 Same-fixture comparison and parity](#127-des-perf-005-same-fixture-comparison-and-parity)
  - [12.8 Alternatives considered](#128-alternatives-considered)
  - [12.9 Specification impact](#129-specification-impact)
  - [12.10 DES-PERF-006 Shared reads within one verification pass](#1210-des-perf-006-shared-reads-within-one-verification-pass)
  - [12.11 DES-PERF-007 Verification passes for every slow operation](#1211-des-perf-007-verification-passes-for-every-slow-operation)
  - [12.12 DES-PERF-008 Read-name hints](#1212-des-perf-008-read-name-hints)
  - [12.13 DES-PERF-009 Operation inventory and targets](#1213-des-perf-009-operation-inventory-and-targets)
  - [12.14 DES-PERF-010 Combined reads](#1214-des-perf-010-combined-reads)
  - [12.15 DES-PERF-011 Command state and closing reads](#1215-des-perf-011-command-state-and-closing-reads)
  - [12.16 DES-PERF-012 Access measurement](#1216-des-perf-012-access-measurement)
- [13 Owner Exception and Recovery](#13-owner-exception-and-recovery)
  - [13.1 DES-OEX-001 Action plan types](#131-des-oex-001-action-plan-types)
  - [13.2 DES-OEX-002 Exact Owner application and quality separation](#132-des-oex-002-exact-owner-application-and-quality-separation)
  - [13.3 DES-OEX-003 Separated completion, merge, and close](#133-des-oex-003-separated-completion-merge-and-close)
  - [13.4 DES-REC-001 Independent diagnostic probes](#134-des-rec-001-independent-diagnostic-probes)
  - [13.5 DES-ADC-001 Anchored pointer-journal repair](#135-des-adc-001-anchored-pointer-journal-repair)
  - [13.6 DES-JRN-001 Durable at-most-once journal](#136-des-jrn-001-durable-at-most-once-journal)
  - [13.7 DES-INT-001 Cumulative Base Advance evidence](#137-des-int-001-cumulative-base-advance-evidence)
- [14 DES-URR-001 Review reconfirmation](#14-des-urr-001-review-reconfirmation)
- [15 Process guards design](#15-process-guards-design)
  - [15.1 DES-GRD-001 Recorded approval order](#151-des-grd-001-recorded-approval-order)
  - [15.2 DES-GRD-002 Scope snapshot and Git hooks](#152-des-grd-002-scope-snapshot-and-git-hooks)
  - [15.3 DES-GRD-003 Early merge and Acceptance checks](#153-des-grd-003-early-merge-and-acceptance-checks)
  - [15.4 DES-GRD-004 List of missing conditions](#154-des-grd-004-list-of-missing-conditions)
  - [15.5 DES-GRD-005 No comment edits during User Review](#155-des-grd-005-no-comment-edits-during-user-review)
  - [15.6 DES-GRD-006 Traceability in the contract before approval](#156-des-grd-006-traceability-in-the-contract-before-approval)
  - [15.7 DES-GRD-007 No fixable problem is left behind](#157-des-grd-007-no-fixable-problem-is-left-behind)
  - [15.8 DES-GRD-008 One reviewer for all reviews of an Issue](#158-des-grd-008-one-reviewer-for-all-reviews-of-an-issue)
- [16 Test evidence design](#16-test-evidence-design)
  - [16.1 DES-TEV-001 Test map](#161-des-tev-001-test-map)
  - [16.2 DES-TEV-002 Results of one test run](#162-des-tev-002-results-of-one-test-run)
  - [16.3 DES-TEV-003 A requirement passes only with its own tests](#163-des-tev-003-a-requirement-passes-only-with-its-own-tests)
  - [16.4 DES-TEV-004 Requirements of a test specification](#164-des-tev-004-requirements-of-a-test-specification)
- [17 Output of the reviewer design](#17-output-of-the-reviewer-design)
  - [17.1 DES-RVO-001 The reviewer writes the output](#171-des-rvo-001-the-reviewer-writes-the-output)
  - [17.2 DES-RVO-002 The record belongs to the unchanged output](#172-des-rvo-002-the-record-belongs-to-the-unchanged-output)
  - [17.3 DES-RVO-003 The result names the limits of its origin](#173-des-rvo-003-the-result-names-the-limits-of-its-origin)
- [18 Identifiers from records design](#18-identifiers-from-records-design)
  - [18.1 DES-AID-001 A command reads the identifiers from the records](#181-des-aid-001-a-command-reads-the-identifiers-from-the-records)
  - [18.2 DES-AID-002 A difference stops and names its cause](#182-des-aid-002-a-difference-stops-and-names-its-cause)
  - [18.3 DES-AID-003 The runtime calculates digests and forms](#183-des-aid-003-the-runtime-calculates-digests-and-forms)
  - [18.4 DES-AID-004 The instructions need no copied identifier](#184-des-aid-004-the-instructions-need-no-copied-identifier)
- [19 One command from the Plan to Readiness design](#19-one-command-from-the-plan-to-readiness-design)
  - [19.1 DES-RUN-001 The Plan input comes from the traceability matrix](#191-des-run-001-the-plan-input-comes-from-the-traceability-matrix)
  - [19.2 DES-RUN-002 One command runs the mechanical steps](#192-des-run-002-one-command-runs-the-mechanical-steps)
  - [19.3 DES-RUN-003 The command stops for another role and continues later](#193-des-run-003-the-command-stops-for-another-role-and-continues-later)
  - [19.4 DES-RUN-004 The actions are visible before and after the run](#194-des-run-004-the-actions-are-visible-before-and-after-the-run)
- [20 Approval requests](#20-approval-requests)
  - [20.1 DES-APR-001 The owner can read the request](#201-des-apr-001-the-owner-can-read-the-request)
  - [20.2 DES-APR-002 The owner can open the complete contract](#202-des-apr-002-the-owner-can-open-the-complete-contract)
  - [20.3 DES-APR-003 The approval of User Review permits its merge](#203-des-apr-003-the-approval-of-user-review-permits-its-merge)
  - [20.4 DES-APR-004 The owner answers with a button](#204-des-apr-004-the-owner-answers-with-a-button)
  - [20.5 DES-APR-005 A wrong or long summary is reported early](#205-des-apr-005-a-wrong-or-long-summary-is-reported-early)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
- [DES-RT-001](#des-rt-001) — 3 DES-RT-001 Architecture
- [DES-RT-002](#des-rt-002) — 4 DES-RT-002 Data flow and ownership
- [DES-RT-035](#des-rt-035) — 4.1 DES-RT-035 Context result without a local path
- [DES-RT-036](#des-rt-036) — 4.2 DES-RT-036 Contract restore with a backup
- [DES-RT-003](#des-rt-003) — 4.3 DES-RT-003 Implementation-base resolution ownership
- [DES-RT-004](#des-rt-004) — 4.4 DES-RT-004 Workspace binding and publication
- [DES-RT-005](#des-rt-005) — 4.5 DES-RT-005 Review-PR establishment sequence
- [DES-RT-037](#des-rt-037) — 4.6 DES-RT-037 Comparison of the pull request text
- [DES-RT-006](#des-rt-006) — 5 DES-RT-006 Failure handling
- [DES-F01-001](#des-f01-001) — 7.1 DES-F01-001 Repository-scoped migration routing
- [DES-F01-002](#des-f01-002) — 7.2 DES-F01-002 Activation locator and setup
- [DES-F01-003](#des-f01-003) — 7.3 DES-F01-003 Verified activation evidence
- [DES-F01-004](#des-f01-004) — 7.4 DES-F01-004 Admin merge as approval
- [DES-F01-005](#des-f01-005) — 7.5 DES-F01-005 Work eligibility
- [DES-F01-006](#des-f01-006) — 7.6 DES-F01-006 Historical Activation pin
- [DES-F01-007](#des-f01-007) — 7.7 DES-F01-007 Successor Activation
- [DES-OAC-002](#des-oac-002) — 10.1 DES-OAC-002 Exact-plan and live-subject gates
- [DES-OAC-003](#des-oac-003) — 10.2 DES-OAC-003 Versioned and separated decision carriers
- [DES-OAC-004](#des-oac-004) — 10.3 DES-OAC-004 Single-use write and read-only recovery
- [DES-OAC-006](#des-oac-006) — 10.4 DES-OAC-006 Compatibility-preserving recovery
- [DES-OAC-009](#des-oac-009) — 10.5 DES-OAC-009 Generic Owner Recovery authority
- [DES-OAC-013](#des-oac-013) — 10.6 DES-OAC-013 Refusal of chat-only exception approvals
- [DES-OAC-014](#des-oac-014) — 10.7 DES-OAC-014 Git calls only in the Git module
- [DES-F01-111](#des-f01-111) — 11.1 DES-F01-111 Current ADC marker validation
- [DES-F01-112](#des-f01-112) — 11.2 DES-F01-112 Read-only integration evidence validation
- [DES-F01-113](#des-f01-113) — 11.3 DES-F01-113 Create-only evidence writer
- [DES-F01-114](#des-f01-114) — 11.4 DES-F01-114 Shared effective-base consumers
- [DES-F01-115](#des-f01-115) — 11.5 DES-F01-115 Checkpoint, Verification, and delivery binding
- [DES-F01-116](#des-f01-116) — 11.6 DES-F01-116 Forward base-advance boundary
- [DES-F01-117](#des-f01-117) — 11.7 DES-F01-117 Current-base resolution
- [DES-F01-118](#des-f01-118) — 11.8 DES-F01-118 Write boundary and Issue neutrality
- [DES-F01-119](#des-f01-119) — 11.9 DES-F01-119 Marker-derived path scope
- [DES-F01-120](#des-f01-120) — 11.10 DES-F01-120 Lifecycle order
- [DES-F01-121](#des-f01-121) — 11.11 DES-F01-121 Read-only Recovery planning
- [DES-F01-122](#des-f01-122) — 11.12 DES-F01-122 Exact Recovery authorization and revalidation
- [DES-F01-123](#des-f01-123) — 11.13 DES-F01-123 Append-only Recovery journal
- [DES-F01-124](#des-f01-124) — 11.14 DES-F01-124 Recovery root and quality separation
- [DES-F01-127](#des-f01-127) — 11.15 DES-F01-127 Ordinary-Issue ADC predecessor repair
- [DES-F01-128](#des-f01-128) — 11.16 DES-F01-128 Historical and current integration scope
- [DES-F01-129](#des-f01-129) — 11.17 DES-F01-129 Direct-predecessor pins and canonical Recovery
- [DES-F01-130](#des-f01-130) — 11.18 DES-F01-130 ADC scope preflight
- [DES-F01-131](#des-f01-131) — 11.19 DES-F01-131 Approved edit-scope audit
- [DES-F01-132](#des-f01-132) — 11.20 DES-F01-132 Successor ADC Phase receipt reissue
- [DES-F01-133](#des-f01-133) — 11.21 DES-F01-133 Append-only implementation-scope records
- [DES-PERF-001](#des-perf-001) — 12.3 DES-PERF-001 Verified object cache and path traversal
- [DES-PERF-002](#des-perf-002) — 12.4 DES-PERF-002 Command context propagation and derived evidence
- [DES-PERF-003](#des-perf-003) — 12.5 DES-PERF-003 Live reads, validation, and bounded failure behavior
- [DES-PERF-004](#des-perf-004) — 12.6 DES-PERF-004 Operation diagnostics and progress
- [DES-PERF-005](#des-perf-005) — 12.7 DES-PERF-005 Same-fixture comparison and parity
- [DES-PERF-006](#des-perf-006) — 12.10 DES-PERF-006 Shared reads within one verification pass
- [DES-PERF-007](#des-perf-007) — 12.11 DES-PERF-007 Verification passes for every slow operation
- [DES-PERF-008](#des-perf-008) — 12.12 DES-PERF-008 Read-name hints
- [DES-PERF-009](#des-perf-009) — 12.13 DES-PERF-009 Operation inventory and targets
- [DES-PERF-010](#des-perf-010) — 12.14 DES-PERF-010 Combined reads
- [DES-PERF-011](#des-perf-011) — 12.15 DES-PERF-011 Command state and closing reads
- [DES-PERF-012](#des-perf-012) — 12.16 DES-PERF-012 Access measurement
- [DES-OEX-001](#des-oex-001) — 13.1 DES-OEX-001 Action plan types
- [DES-OEX-002](#des-oex-002) — 13.2 DES-OEX-002 Exact Owner application and quality separation
- [DES-OEX-003](#des-oex-003) — 13.3 DES-OEX-003 Separated completion, merge, and close
- [DES-REC-001](#des-rec-001) — 13.4 DES-REC-001 Independent diagnostic probes
- [DES-ADC-001](#des-adc-001) — 13.5 DES-ADC-001 Anchored pointer-journal repair
- [DES-JRN-001](#des-jrn-001) — 13.6 DES-JRN-001 Durable at-most-once journal
- [DES-INT-001](#des-int-001) — 13.7 DES-INT-001 Cumulative Base Advance evidence
- [DES-URR-001](#des-urr-001) — 14 DES-URR-001 Review reconfirmation
- [DES-GRD-001](#des-grd-001) — 15.1 DES-GRD-001 Recorded approval order
- [DES-GRD-002](#des-grd-002) — 15.2 DES-GRD-002 Scope snapshot and Git hooks
- [DES-GRD-003](#des-grd-003) — 15.3 DES-GRD-003 Early merge and Acceptance checks
- [DES-GRD-004](#des-grd-004) — 15.4 DES-GRD-004 List of missing conditions
- [DES-GRD-005](#des-grd-005) — 15.5 DES-GRD-005 No comment edits during User Review
- [DES-GRD-006](#des-grd-006) — 15.6 DES-GRD-006 Traceability in the contract before approval
- [DES-GRD-007](#des-grd-007) — 15.7 DES-GRD-007 No fixable problem is left behind
- [DES-GRD-008](#des-grd-008) — 15.8 DES-GRD-008 One reviewer for all reviews of an Issue
- [DES-TEV-001](#des-tev-001) — 16.1 DES-TEV-001 Test map
- [DES-TEV-002](#des-tev-002) — 16.2 DES-TEV-002 Results of one test run
- [DES-TEV-003](#des-tev-003) — 16.3 DES-TEV-003 A requirement passes only with its own tests
- [DES-TEV-004](#des-tev-004) — 16.4 DES-TEV-004 Requirements of a test specification
- [DES-RVO-001](#des-rvo-001) — 17.1 DES-RVO-001 The reviewer writes the output
- [DES-RVO-002](#des-rvo-002) — 17.2 DES-RVO-002 The record belongs to the unchanged output
- [DES-RVO-003](#des-rvo-003) — 17.3 DES-RVO-003 The result names the limits of its origin
- [DES-AID-001](#des-aid-001) — 18.1 DES-AID-001 A command reads the identifiers from the records
- [DES-AID-002](#des-aid-002) — 18.2 DES-AID-002 A difference stops and names its cause
- [DES-AID-003](#des-aid-003) — 18.3 DES-AID-003 The runtime calculates digests and forms
- [DES-AID-004](#des-aid-004) — 18.4 DES-AID-004 The instructions need no copied identifier
- [DES-RUN-001](#des-run-001) — 19.1 DES-RUN-001 The Plan input comes from the traceability matrix
- [DES-RUN-002](#des-run-002) — 19.2 DES-RUN-002 One command runs the mechanical steps
- [DES-RUN-003](#des-run-003) — 19.3 DES-RUN-003 The command stops for another role and continues later
- [DES-RUN-004](#des-run-004) — 19.4 DES-RUN-004 The actions are visible before and after the run
- [DES-APR-001](#des-apr-001) — 20.1 DES-APR-001 The owner can read the request
- [DES-APR-002](#des-apr-002) — 20.2 DES-APR-002 The owner can open the complete contract
- [DES-APR-003](#des-apr-003) — 20.3 DES-APR-003 The approval of User Review permits its merge
- [DES-APR-004](#des-apr-004) — 20.4 DES-APR-004 The owner answers with a button
- [DES-APR-005](#des-apr-005) — 20.5 DES-APR-005 A wrong or long summary is reported early
<!-- heading-map:end -->


<a id="context-and-goals"></a>
## 1 Context and goals

The CLI must be easy to run from a consumer checkout, fakeable in tests, and safe when GitHub or local state is uncertain. Python 3.10+ standard library supplies filesystem, hashing, process, and JSON support. There is no MCP server, dependency service, or daemon.

The interface is `python -m p_ases <namespace> <verb>`. The `--help` output of each command lists its options.

<a id="requirements-traceability"></a>
## 2 Requirements traceability

| Requirement | Design consequence |
|---|---|
| [REQ-RT-001](../specs/runtime-spec.md#req-rt-001) | `profile.py` validates the profile. `cli.py` reads the Issue, the ADC, and the local identity. |
| [REQ-RT-003](../specs/runtime-spec.md#req-rt-003), [REQ-RT-004](../specs/runtime-spec.md#req-rt-004) | `work.py` selects the base and the branch through `git.py`. |
| [REQ-RT-005](../specs/runtime-spec.md#req-rt-005) | `execution.py` owns the binding record. `work.py` checks the worktree before and after the write. |
| [REQ-RT-006](../specs/runtime-spec.md#req-rt-006) | `work.py` owns the pull request and its binding. |
| [REQ-RT-007](../specs/runtime-spec.md#req-rt-007) | `adc.py` owns the ADC comment, the pointer, and the restore. |
| [REQ-RT-008](../specs/runtime-spec.md#req-rt-008) | `verification.py`, `acceptance.py`, and `audits.py` own the evidence. `delivery.py` combines it. |
| [REQ-RT-009](../specs/runtime-spec.md#req-rt-009), [REQ-RT-012](../specs/runtime-spec.md#req-rt-012) | `github.py`, `git.py`, and `process.py` are the boundaries to other programs. |
| [REQ-F01-197](../specs/workflow-spec.md#req-f01-197) | [DES-F01-127](#des-f01-127): Share one ordinary-Issue target predicate and exact repair observation across ADC planning and publication. |
| [REQ-F01-198](../specs/workflow-spec.md#req-f01-198) | [DES-F01-128](#des-f01-128): Keep immutable historical integration evidence separate from current-ADC Binding continuation. |
| [REQ-F01-199](../specs/workflow-spec.md#req-f01-199) | [DES-F01-129](#des-f01-129): Read timestamp pins from the direct predecessor and use the existing runtime Recovery authority. |
| [REQ-F01-200](../specs/workflow-spec.md#req-f01-200) | [DES-F01-130](#des-f01-130): Bind a read-only path-closure report to exact ADC approval bytes and source HEAD. |
| [REQ-F01-201](../specs/workflow-spec.md#req-f01-201) | [DES-F01-131](#des-f01-131): Enforce the immutable binding's complete diff against the approved edit set. |
| [REQ-F01-202](../specs/workflow-spec.md#req-f01-202) | [DES-F01-132](#des-f01-132): Rebuild receipts only for the live ADC after validating a prior complete phase chain. |
| [REQ-F01-203](../specs/workflow-spec.md#req-f01-203) | [DES-F01-133](#des-f01-133): Validate append-only scope plans and applied records inside immutable ADC boundaries. |
| [REQ-RT-014](../specs/runtime-spec.md#req-rt-014) | [DES-F01-130](#des-f01-130): Expose candidate scope preflight and bind its report to ADC authorization. |
| [REQ-RT-014](../specs/runtime-spec.md#req-rt-014) | [DES-F01-131](#des-f01-131): Expose current-worktree scope audit to Verification, phase, and Readiness gates. |
| [REQ-RT-014](../specs/runtime-spec.md#req-rt-014) | [DES-F01-132](#des-f01-132): Expose append-only current-generation receipt reissue. |
| [REQ-RT-014](../specs/runtime-spec.md#req-rt-014) | [DES-F01-133](#des-f01-133): Expose prepare, finalize, and verify scope-record commands. |

<a id="des-rt-001"></a>
<a id="des-rt-001-runtime-module-architecture"></a>
<a id="des-rt-001-architecture"></a>
## 3 DES-RT-001 Architecture

`cli.py` parses the commands and prints the results. `profile.py` validates the project profile. `adc.py` owns the ADC. `execution.py` and `work.py` own the binding, the branch, the pull request, and the checkpoints. `phases.py` and `phase_evidence.py` own the phases and their receipts.

`verification.py`, `acceptance.py`, and `audits.py` own the evidence records. `delivery.py` and `user_review.py` own the final gates. `documents.py` and `document_format.py` own the documentation checks. `context.py` has only a typed record of the current work.

`github.py`, `git.py`, and `process.py` call other programs. Domain modules receive the GitHub client, so tests can replace it. GitHub functions return parsed JSON or raise an error with the operation; they do not print response data.

The dependency direction is CLI -> domain modules -> injected GitHub/process boundaries. Pure validators do not make network calls. Runtime code never imports files from the reference repository.

<a id="des-rt-002"></a>
<a id="des-rt-002-data-flow-and-ownership"></a>
## 4 DES-RT-002 Data flow and ownership

1. Read the arguments and find the repository root.
2. Read the Issue, the approved ADC, and the local identity that the command needs.
3. Build the exact subject and check every condition.
4. Make one change.
5. Read the result back and compare it with the plan.
6. Store the local record in one step.

When an execution epoch exists, `current_epoch.py` reads its fixed origin and the current approved ADC. All Issues use this reader. Its view combines the unchanged epoch digest with the current pointer and the active Phase Applied record. `issue phase-rework` uses it for one authorized label change from `verification` to `requirements`.

<a id="des-rt-035"></a>
<a id="des-rt-035-context-result-without-a-local-path"></a>
### 4.1 DES-RT-035 Context result without a local path

- Implementation modules for REQ-RT-035: `runtime/p_ases/cli.py`.

`context show` builds its result from the identity, the digests, and the Git state. One function prints every result of this command and replaces the root path in a `reason`. It replaces the plain form and the form with doubled backslashes.

<a id="des-rt-036"></a>
<a id="des-rt-036-contract-restore-with-a-backup"></a>
### 4.2 DES-RT-036 Contract restore with a backup

- Implementation modules for REQ-RT-036: `runtime/p_ases/adc.py`; `runtime/p_ases/cli.py`.

`adc.py::restore_adc` writes each new file to a temporary file in the same folder, flushes it, and reads it back. A new destination and a backup get their names through a hard link, which fails when the name exists. Like the other writers of the runtime, this needs a file system with hard links. Only the replacement of an existing destination uses `os.replace`.

The name of the backup contains the digest of its bytes, so a repeated command does not overwrite an earlier backup.

<a id="des-rt-003"></a>
<a id="des-rt-003-implementation-base-resolution-ownership"></a>
### 4.3 DES-RT-003 Implementation-base resolution ownership

`cli.py` selects the base ref and prints the result. `work.resolve_base` compares the expected SHA. `git.remote_branch_sha` reads the remote SHA and fetches nothing. An existing binding keeps its frozen base.

<a id="des-rt-004"></a>
<a id="des-rt-004-workspace-binding-and-publication"></a>
### 4.4 DES-RT-004 Workspace binding and publication

`execution.py` stores the binding as a history of rows. All rows have the same frozen fields, and only the ADC fields differ. `work.bind_work` checks the worktree before and after the write. The runtime selects an epoch, an adopted record, or a binding from the stored files, not from the Issue number.

`work recover` needs an existing valid binding. An open pull request alone cannot recreate a missing base, worktree, or initial HEAD. Records of earlier executions stay readable and unchanged.

The host owns worktrees. The runtime does not create or remove them.

Compatibility: `execution_adoption.py` reads the adoption epoch of Issue #63 and PR #64. This Issue is closed, so the adoption commands always stop. The records cannot be used for new operations.

<a id="des-rt-005"></a>
<a id="des-rt-005-review-pr-establishment-sequence"></a>
### 4.5 DES-RT-005 Review-PR establishment sequence

`work.ensure_pull_request` checks the binding, the worktree, and the remote HEAD. It searches the exact base and head, then reuses or creates one pull request. It reads the pull request back, adds a PRBinding to the forward-only history, and stores a checkpoint.

When the base moved, it needs the proof of the first pull request or of a verified Activation advance. An Issue with an epoch uses the effective base of [DES-F01-114](#des-f01-114). No step changes the Phase or merges the pull request. [DES-RT-037](#des-rt-037) compares the texts after that.

<a id="des-rt-037"></a>
<a id="des-rt-037-comparison-of-the-pull-request-text"></a>
### 4.6 DES-RT-037 Comparison of the pull request text

- Implementation modules for REQ-RT-037: `runtime/p_ases/cli.py`.

`cli.py` compares the texts after `work.ensure_pull_request` returned, so the binding of a HEAD never depends on them. An automatic update was rejected. It could overwrite a correction of the owner on GitHub, and after the start of User Review it would make the Readiness invalid.

The condition for a started User Review is one function, which `delivery run` also uses. The session file alone is not enough, because it stays after a rework.

<a id="des-rt-006"></a>
<a id="des-rt-006-failure-handling"></a>
## 5 DES-RT-006 Failure handling

All GitHub API I/O is invoked as `gh api` through `github.py`; JSON bodies use stdin with `--input -`, never command arguments or temporary payload files. Git repository operations use the existing Git boundary with argv arrays. Fetch, push, and remote-ref/object readback are the only GitHub-hosted transport exception and operate only on repository refs/objects; GitHub API state remains behind `gh`. Direct HTTP, SDK, connector and UI writes are excluded. The environment owns normal authentication; isolated Admin children receive only their private config/token context.

Issue identifiers, repository owner/name, remote refs, expected SHAs, returned comment/PR associations, hashes, and lengths are checked before success. Atomic writes preserve previous verified data on ordinary failures.

<a id="migration-gate-policy"></a>
## 6 Migration gate policy

For an ordinary Issue, `gate_policy.py` selects the gate from the newest verified consumer Activation ([DES-F01-005](#des-f01-005)) and pins it as `PASES_GATE_SELECTION_V1`. `cli.py` runs this selection as `delivery gate-policy`. The selection does not permit a merge.

Compatibility: `gate_policy.py` also contains the fixed cohort of Issues #26–#32, the Bootstrap subjects, results, and review artifacts, and the command `delivery bootstrap-check`. These Issues are closed. Their records stay readable and unchanged, and they cannot be used for new operations. The ordinary review gates do not read them.

<a id="des-f01-consumer-activation-setup"></a>
## 7 DES-F01 Consumer Activation setup

<a id="des-f01-001"></a>
<a id="des-f01-001-repository-scoped-migration-routing"></a>
### 7.1 DES-F01-001 Repository-scoped migration routing

The fixed migration route requires both the exact P-ASES repository and its approved #26–#32 cohort. Other repositories use the consumer path even when their Issue numbers overlap.

<a id="des-f01-002"></a>
<a id="des-f01-002-activation-locator-and-setup"></a>
### 7.2 DES-F01-002 Activation locator and setup

`profile.py` accepts the optional `activation.issue_number` locator, with no policy or approval fields. The setup CLI validates the local profile before GitHub API calls, resolves one stable Issue marker in the active repository, and uses the existing ADC journal to publish a proposed default Activation ADC only when the Issue has none. It adds the Issue number to `.agent/project.json` on a dedicated branch and opens/reuses a PR. Git stages only that path after checking there are no other staged, modified, or untracked paths.

A pushed setup branch is accepted on retry only when it is a direct child of the same default-branch SHA, changes exactly `.agent/project.json`, and contains the expected profile bytes. If only the remote branch exists, read its exact SHA with `ls-remote`, fetch only that branch ref, compare the fetched commit SHA with the observation, and then create the local branch from that fetched commit. Re-run parent, diff, profile-byte, clean-worktree, and remote-SHA validation after the fetch.

The generated Required Check list is empty when no project profile exists; an administrator must configure trusted Required Checks in the PR before merge. Empty or untrusted checks can never activate.

<a id="des-f01-003"></a>
<a id="des-f01-003-verified-activation-evidence"></a>
### 7.3 DES-F01-003 Verified activation evidence

The post-merge verifier reconstructs the exact setup PR, its sole `.agent/project.json` change, and the latest matching trusted App-ID Check Run for each required name on the PR HEAD as of `merged_at`. A run is eligible only when its `created_at <= merged_at`; order candidates by `(created_at, Check Run ID)` to resolve equal creation timestamps. The selected run must be completed successfully and have `completed_at <= merged_at`. A latest run that was failed or still pending at merge blocks Activation even when a later retry succeeds.

A draft ADC is promoted through the append-only ADC publication API only after that merge is verified. Approval and Activation comments bind proposal and approved ADC IDs/digests, SHA-256 of canonical `{"issue_number": N}`, setup PR ID/number, merge SHA/time, merger ID/login/type, predecessor record ID, and each qualifying Check Run ID with its issuance-time identity, result, and timestamps. Later history reads fetch those exact runs by ID, verify the pinned result and that completion was no later than the recorded merge, and do not require a unique current run per name.

For a V1 record, the verified PR `merged_at` is the effective Activation time. A V2 or V3 record becomes effective when it is created ([REQ-F01-011](../specs/workflow-spec.md#req-f01-011)). Comment timestamps remain part of immutable history validation.

<a id="des-f01-004"></a>
<a id="des-f01-004-admin-merge-as-approval"></a>
### 7.4 DES-F01-004 Admin merge as approval

Only an exact setup PR merge by a current repository admin approves policy. The post-merge verifier independently reconstructs the PR, project profile, ADC, trusted Required Checks, and default-branch ancestry before publishing evidence; setup and verification do not change Issue labels or authorization outside the recorded policy.

<a id="des-f01-005"></a>
<a id="des-f01-005-work-eligibility"></a>
### 7.5 DES-F01-005 Work eligibility

`delivery gate-policy` reads the profile locator only after local schema validation. For a new selection, it chooses the latest verified Activation whose effective time is strictly earlier than the same-repository non-PR Issue creation time. For an Issue with a valid existing Gate Selection, it resolves and reuses that exact historical Activation even after a successor. Existing Issues are not relabeled.

<a id="des-f01-006"></a>
<a id="des-f01-006-historical-activation-pin"></a>
### 7.6 DES-F01-006 Historical Activation pin

Consumer `PASES_GATE_SELECTION_V1` records the Activation Issue number, record Comment ID, and record digest. Gate-policy re-reads the Issue's unique selection and validates the exact record from the full append-only chain before returning it; phase validation resolves the same historical record even after a successor Activation.

<a id="des-f01-007"></a>
<a id="des-f01-007-successor-activation"></a>
### 7.7 DES-F01-007 Successor Activation

Changing the Activation ADC or locator requires a successor setup PR and admin merge. Removing the locator blocks new Gate Selections; restoring it requires a successor. Existing records and selections are not edited.

<a id="alternatives-considered"></a>
<a id="7-alternatives-considered"></a>
## 8 Alternatives considered

- One module for all tasks would couple profile, GitHub, and review logic. Focused modules make fake transports and focused tests possible.
- A general HTTP client would need a new credential boundary. The existing authenticated `gh api` transport is explicit and testable.
- GitHub mutations carry user data as structured JSON over stdin and never interpolate payloads into a shell command.

<a id="issue-79-verification-correction-and-merge-boundaries"></a>
<a id="verification-rework-and-merge-boundaries"></a>
## 9 Verification rework and merge boundaries

The sole verification-to-execution correction writer is `runtime/p_ases/verification_rework.py`; it is not a general Phase graph back edge. A frozen current `VerificationPlan`, the ADC, Binding and Phase generation plus an exact failed subject authorize Intent creation; a stable GitHub OWNER/COLLABORATOR association and authenticated actor ID are required for each interpreted journal carrier, including historic participants after handoff. Untrusted marker comments are ignored prior to parsing. Canonical Intent and Applied bodies and predecessor hashes are direct/list/direct readback-checked.

The complete label update is attempted once only, and loss of its response cannot cause a second PUT. Any pending Intent prevents ordinary advance; recovery of an after-state must verify the full canonical Plan/Oracle/Test trace and live-recomputed failing mandatory Evidence before appending Applied, with a successor's own authenticated actor ID if the original executor changed. The next verification requires a new descendant commit and fresh evidence.

Ordinary owner merge plans use `owner_authorization.ordinary_merge_details`. `cli._owner_merge_gate` runs before creating the plan, then again before the single merge request; the plan binds the Final Delivery digest/subject, branch and base SHA, title/body hashes and `merge` method. Before calling GitHub, compare the live base and HEAD against the approved plan. After merge, verify the intended target branch and the exact merged PR. A changed target or ambiguous result fails closed.

Authenticated append-only PR_MERGE machine decision comments are excluded from the User Review human-feedback digest only after owner history verification; unrelated human or forged comments are not excluded. The GitHub merge API accepts an expected head SHA but does not provide an atomic expected-base-SHA condition; post-merge base readback detects a target ref mismatch, but changes exactly between the last base read and the merge request cannot be prevented with that API alone.

<a id="issue-81-standard-host-owner-authorization-runtime"></a>
<a id="owner-authorization-runtime"></a>
## 10 Owner authorization runtime

The normative behavior is in the [Runtime specification, Owner authorization commands](../specs/runtime-spec.md#owner-authorization-commands). The workflow orchestration is in [DES-OAC-001](workflow-design.md#des-oac-001).

<a id="des-oac-002"></a>
<a id="des-oac-002-exact-plan-and-live-subject-gates"></a>
### 10.1 DES-OAC-002 Exact-plan and live-subject gates

`owner_authorization.py` remains the owner of immutable authorization plans and their operation-specific scope digests; `cli.py` only parses the exact plan and subject paths and dispatches the existing operation handler. Commit validation proceeds from local identity to live authority: require a clean source worktree and exact source HEAD; reparse and hash the canonical plan and operation inputs; verify repository and configured owner IDs plus the authenticated GitHub actor; then reconstruct the current Issue, ADC pointer, Phase, PR, User Review, and operation gate relevant to that plan.

The plan and its approval-scope digest must match the displayed scope. Any stale or incomplete subject blocks before its dependent write. All GitHub API calls remain in `github.py`, and Git ref/object operations remain in `git.py`.

<a id="des-oac-003"></a>
<a id="des-oac-003-versioned-and-separated-decision-carriers"></a>
### 10.2 DES-OAC-003 Versioned and separated decision carriers

Ordinary Issue decisions use a closed `PASES_OWNER_DECISION_V4` carrier on the target Issue. It serves `ADC_APPROVE`, `ADC_SUPERSEDE`, `ADC_POINTER_REPAIR`, `PR_MERGE`, `ISSUE_CLOSE`, `OWNER_RECOVERY`, `OWNER_EXCEPTION_CONTINUE`, and `OWNER_EXCEPTION_COMPLETE`. `USER_REVIEW` uses the distinct `PASES_USER_REVIEW_DECISION_V4` carrier on its target Issue.

`USER_REVIEW_REWORK` uses a separate V5 `CHANGES_REQUESTED` carrier bound to the old session/Readiness/ADC/HEAD, current ADC pointer/source HEAD, complete feedback digest, remediation targets, and scope.

The evaluation snapshot keeps the exact verified V5 Issue-comment event. Only this control event is excluded from the feedback digest.

Direct/list/direct checks compare the canonical comment fields and the stable identity of the author: ID, login, and type. Presentation metadata such as `avatar_url` is not identity.

Remediation targets are only owner-authored feedback created or last edited after the immutable session began; the complete digest still binds older feedback as history, and the exact approval carrier is excluded from targets. Plan creation blocks when this selection is empty. Each reader verifies canonical payload, repository and Issue identity, exact plan/scope, configured owner, `operator_reported_cli_v1` channel, and predecessor identity. `ADC_APPROVE` is valid only with no current ADC pointer; `ADC_SUPERSEDE` pins the exact approved predecessor.

User Review binds its exact session, Readiness, ADC, PR HEAD, and feedback snapshot. PR merge binds its exact PR HEAD/base and current Final Delivery evidence. A carrier grants only its named operation.

Version dispatch is additive. V1/V2/V3/V4 schemas, bytes, and readers retain their existing meanings. The specialized histories of Issues #57 and #63 stay readable and cannot be used for new operations.

One complete-history validator owns schema, actor, origin, direct/list/direct, predecessor, replay, and immutable-subject checks for approval and rework readers. In one session, only a V4 approval or a V5 request may directly follow an APPROVED V2, V3, or V4 record. Its repository/Issue/PR/owner/Readiness/ADC/HEAD fields must be identical. A later V4 approval also needs new feedback, plan, and scope digests ([DES-URR-001](#des-urr-001)). Any other repeated decision or any subject drift fails closed. A valid history with no current-session carrier yields no approval.

In `solo_owner` mode, the evaluator reports `PENDING` only when every other exact-subject, identity, feedback, and thread check passes, and otherwise remains `BLOCKED`. V5 is accepted only by the explicit rework reader and can never satisfy the User Review approval reader; approval writers, resume, and Final Delivery require an exact current-session V1–V4 approval.

<a id="des-oac-004"></a>
<a id="des-oac-004-single-use-write-and-read-only-recovery"></a>
### 10.3 DES-OAC-004 Single-use write and read-only recovery

Each exact plan can authorize one operation at most once. The writer rechecks live state immediately before mutation, performs the existing operation-specific write once, and verifies the decision and resulting operation record through direct/list/direct readback. A timeout or ambiguous response enters read-only reconciliation. For ordinary PR_MERGE, resume may read a closed target Issue only when a canonical durable attempt intent binds the exact plan and owner decision and the exact PR HEAD already reads back as merged by the configured owner; it then validates the full merge result.

This permits recovery when GitHub auto-closes the target Issue after a successful merge. Without that intent and merged-PR evidence, a closed Issue remains blocked. If the exact unique result cannot be established, the command blocks; it never repeats a possibly successful comment POST, label PUT, ADC publication, or merge. Duplicate, edited, deleted, gapped, replayed, wrong-actor, and wrong-subject history fails closed.

The data path is the same for standard Codex and Claude Code: host Skills present approval; the CLI supplies a bounded canonical plan and operation files; `github.py` transports GitHub API requests; and existing operation-specific modules own publication or merge. Host smoke evidence remains separate from unit tests, and a missing host observation is recorded as NOT RUN.

<a id="des-oac-006"></a>
<a id="des-oac-006-compatibility-preserving-recovery"></a>
### 10.4 DES-OAC-006 Compatibility-preserving recovery

The old operation subject and the live Issue state select the recovery schema. `resume_authorization` keeps the result path of the `ADC_SUPERSEDE` records of Issue #63, which have no target. It does not force the V4 schema on the records of Issues #57 and #63 or on an open ordinary Issue with a V3 PR_MERGE attempt.

Recovery of a closed ordinary Issue selects V4 and asks the existing owner-decision reader to verify the canonical intent, current exact plan/scope, owner-merged PR HEAD, and full direct/list/direct carrier history. Recovery is read-only in every case.

A failed or incomplete read returns the existing blocked result and never issues a second write.

<a id="des-oac-009"></a>
<a id="des-oac-009-generic-owner-recovery-authority"></a>
### 10.5 DES-OAC-009 Generic Owner Recovery authority

`OWNER_RECOVERY` uses the existing Owner Decision V4 plan and commit path. Planning performs reads only and snapshots the exact available Issue, PR, branch, local/remote HEAD, base, active epoch, Phase, complete labels, current ADC, blockers, allowed paths, target Phase, expiry, one-use limit, and prohibited operations. It does not treat missing Verification, Acceptance, Review, or Readiness as a reason to refuse planning. Applying requires a direct Owner Decision for the canonical plan, then re-reads the current subject and active epoch before any comment or label write.

Any drift or unavailable identity blocks.

The operation journal uses one derived operation ID and append-only Intent/Applied comments. A nonblocking OS lock on that operation ID serializes local writers across processes; a competing apply fails before remote mutation, and process exit releases the lock while durable attempt state remains. A durable local attempt state is written before each remote mutation. Every write is followed by exact direct/list/direct readback.

Ordinary epoch reads reject unmatched Recovery records; the locked apply path may admit only its exact newest pending Intent while resuming, without changing the active root. A complete matching operation returns a read-only NOOP; a uniquely verified partial operation may continue only at its next missing step. A possibly successful ambiguous POST/PUT is never retried. Recovery evidence is authority/status evidence only and cannot satisfy a normal Phase receipt or quality gate.

<a id="des-oac-013"></a>
<a id="des-oac-013-refusal-of-chat-only-exception-approvals"></a>
### 10.6 DES-OAC-013 Refusal of chat-only exception approvals

- Implementation modules for REQ-OAC-013: `runtime/p_ases/cli.py`; `runtime/p_ases/owner_authorization.py`; `runtime/p_ases/owner_consent.py`.

Both in-process entries refuse the two exception operations before the code that reads GitHub, including the decorator that verifies the owner of a consumer repository. The writer of V4 decisions also refuses the channel. `read_verified_owner_decision` refuses it for a new application.

The parser of the comments still accepts the channel. A refusal in the parser would make the other decisions of the same Issue unreadable. The reader of applied exceptions in `current_epoch.py` does not change.

<a id="des-oac-014"></a>
<a id="des-oac-014-git-calls-only-in-the-git-module"></a>
### 10.7 DES-OAC-014 Git calls only in the Git module

- Implementation modules for REQ-OAC-014: `runtime/p_ases/current_base.py`.

`current_base.py` reads the profile of a commit with `git.py::activation_profile_bytes_at_commit`. A test fixes the list of the modules that can start a program. It also finds a Git command in a string of such a module outside `git.py`.

<a id="issue-71-main-integration-runtime"></a>
<a id="main-integration-runtime"></a>
## 11 Main integration runtime

The main integration implementation is a generic epoch operation. It keeps the frozen origin separate from the current PR base, validates one exact current ADC marker, records the A→B merge once, and exposes a shared read-only effective-base resolver to the existing lifecycle gates.

<a id="des-f01-111"></a>
<a id="des-f01-111-current-adc-marker-validation"></a>
### 11.1 DES-F01-111 Current ADC marker validation

Read only the directly verified current approved ADC. Require one canonical PASES_MAIN_INTEGRATION_AUTH_V3 marker with exact keys, repository/Issue/epoch/base/PR/branch/predecessor/merge/tree/path-set values, authorized start HEAD, descendant policy, and edit allowlist. Bind the current ADC comment ID and SHA, marker digest, and operation ID into the new Evidence V2. Reject missing, duplicate, stale, or unknown fields; earlier marker bodies remain immutable history and are not parsed as current authorization.

<a id="des-f01-112"></a>
<a id="des-f01-112-read-only-integration-evidence-validation"></a>
### 11.2 DES-F01-112 Read-only integration evidence validation

The validator reconstructs live GitHub, Git, epoch, PRBinding, and worktree facts. Historical proof validation follows each exact evidence-comment reference, predecessor Binding, and Git facts. ADC comment IDs/SHA-256 values and marker digests remain opaque provenance fields; this validation does not fetch or parse a superseded ADC body or marker and never reapplies its authorization to historical commits.

Current operation authorization uses the current approved ADC marker, while the resolver checks the newest proof against the live PR subject. A continuation also reads the predecessor ADC that its marker pins ([DES-F01-128](#des-f01-128)).

Ordered merge parents, tree identity, Issue association, predecessor continuity, and canonical sorted-unique upstream/integrated path digests are recomputed from immutable comments, Bindings, and Git objects. Validation performs no writes.

<a id="des-f01-113"></a>
<a id="des-f01-113-create-only-evidence-writer"></a>
### 11.3 DES-F01-113 Create-only evidence writer

Before writing, require an active generic epoch, the existing unique OPEN non-draft same-repository PR, execution or verification Phase, no User Review session for the exact PR HEAD, and a clean worktree. Create the Evidence V2 Issue comment once and verify direct/list/direct equality. Only then append and read back PRBinding V6, followed by WorkCheckpoint V3. A full retry is read-only. Partial recovery can append only the exact missing successor after the earlier subject is independently confirmed; uncertainty never causes a repeated POST.

If the same current operation already has immutable Evidence V2 and its V6 Binding, a later exact-authorized first-parent descendant can append another V6 Binding and checkpoint for that evidence after the full current ADC/PR/path/payload validation; the operation ID, evidence comment, and effective-base edge remain unchanged.

<a id="des-f01-114"></a>
<a id="des-f01-114-shared-effective-base-consumers"></a>
### 11.4 DES-F01-114 Shared effective-base consumers

One validator resolves the effective base for PR ensure, PRBinding history and successor checks, Verification, Acceptance, Readiness, Final Delivery, merge preflight, and User Review start. It compares the live PR base and current HEAD ancestry with the append-only evidence chain. A caller cannot independently infer or cache a different base.

When PR ensure sees a base beyond the frozen epoch origin, it first validates immutable Binding/evidence history without requiring a historical Binding to already name the current ADC; the main-integration writer then validates the exact current ADC and live subject before it appends the current-ADC Binding. Frozen-base PR ensure continues to require the strict current resolver before proceeding.

<a id="des-f01-115"></a>
<a id="des-f01-115-checkpoint-verification-and-delivery-binding"></a>
### 11.5 DES-F01-115 Checkpoint, Verification, and delivery binding

WorkCheckpoint V3 records both the latest proof and Binding digests in its generic artifact list. Verification and Readiness use existing generic evidence digest fields. Final Delivery V4 binds the effective base plus the latest proof digest. Final Delivery V5 binds the effective base plus the base proof of the first pull request. V1–V3 serializer output and Activation-specific fields are preserved.

<a id="des-f01-116"></a>
<a id="des-f01-116-forward-base-advance-boundary"></a>
### 11.6 DES-F01-116 Forward base-advance boundary

Each edge requires its own marker in the then-current approved ADC. The initial edge is V4→V6; a later edge is V6→V6 and names its exact predecessor proof. The current AUTH_V3 marker authorizes only its declared A→B edge. A changed main ref, PR base, Phase, or merge result does not broaden that authorization.

<a id="des-f01-117"></a>
<a id="des-f01-117-current-base-resolution"></a>
### 11.7 DES-F01-117 Current-base resolution

Keep the frozen epoch origin as A. Derive the effective PR base from the live PR base ref, current PRBinding, verified main-integration evidence, and current HEAD ancestry. Do not change the Activation-only current_base.py implementation or use its evidence schema for this transition.

<a id="des-f01-118"></a>
<a id="des-f01-118-write-boundary-and-issue-neutrality"></a>
### 11.8 DES-F01-118 Write boundary and Issue neutrality

The shared implementation has no Issue-number special case. All identity, ancestry, worktree, exact-HEAD User Review session, evidence uniqueness, and allowlist checks complete before the first write. A wrong subject or ambiguous state blocks without POST, label update, or Binding/Checkpoint append.

<a id="des-f01-119"></a>
<a id="des-f01-119-path-scope-and-final-diff-counts"></a>
<a id="des-f01-119-marker-derived-path-scope"></a>
### 11.9 DES-F01-119 Marker-derived path scope

Only paths in the exact current ADC allowlist are accepted, and every changed path must be a subset of that allowlist. Runtime validation derives sorted path arrays and digests from the current marker and Git facts; it does not pin a fixed file count or final diff count. Generated mirrors are created only by the distribution builder. Rename or deletion outside the declared policy blocks delivery.

<a id="des-f01-120"></a>
<a id="des-f01-120-path-scope-and-lifecycle-order"></a>
<a id="des-f01-120-lifecycle-order"></a>
### 11.10 DES-F01-120 Lifecycle order

Preserve the active epoch and existing Phase/history records. The integration writer itself does not change Phase or issue a normal receipt. After required local and hosted checks, publish fresh exact-subject Verification, Acceptance, Self-Audit, independent review, and Readiness evidence in the prescribed order; then start User Review as PENDING. No merge or privileged operation is part of the integration.

<a id="des-f01-121"></a>
<a id="des-f01-121-read-only-recovery-planning"></a>
### 11.11 DES-F01-121 Read-only Recovery planning

The generic `recovery plan` command collects the current available Issue, PR, repository, branch, local and remote HEAD, base, active epoch, Phase, complete label set, and current ADC facts. It records blockers, allowed repository-relative paths, the intended lifecycle Phase, expiry, one-use limit, and prohibited operations in a canonical owner plan. Planning is read-only with respect to GitHub and source files; unavailable facts are explicit and do not grant write authority.

In particular, an invalid current ADC pointer or referenced body may be recorded as unavailable, but this plan does not repair that ADC state.

<a id="des-f01-122"></a>
<a id="des-f01-122-exact-recovery-authorization-and-revalidation"></a>
### 11.12 DES-F01-122 Exact Recovery authorization and revalidation

`recovery apply` consumes the exact canonical OWNER_RECOVERY plan and a direct same-conversation Owner Decision V4. Before mutation it verifies plan and scope digests, actor, expiry, one-use bound, allowed operation, clean workspace, unchanged live Issue/PR/ADC/epoch/branch/HEAD/base/Phase/labels, and the exact target Phase. If the current ADC cannot be validated, active-epoch readback fails and apply stops before the Intent, label update, or Applied root. This route does not restore or supersede a corrupt ADC pointer/body; that case needs a separately authorized canonical ADC repair route.

It performs no operation outside the plan and does not bypass GitHub permissions or any normal quality gate.

The ADC predecessor repair route follows the canonical ordinary-target predicate shared with Owner V4 ([DES-F01-127](#des-f01-127)). It first verifies the current pointer journal and direct/list/direct snapshots of the pointer record and named ADC comment. The exact owner plan records the pointer tuple plus observed comment body digest/length or a fully read-back missing-comment state, along with exact successor bytes, plan digest, and scope digest. An exact `ADC_SUPERSEDE` decision authorizes only that subject.

The append-only publication writer rechecks the snapshot before its transaction marker, candidate comment, and pointer commit; any drift blocks. Malformed, competing, duplicate, incomplete, or non-owner records remain hard failures. The route never edits historical comments, changes Phase, creates a Recovery root, or becomes a general force path.

<a id="des-f01-123"></a>
<a id="des-f01-123-append-only-recovery-journal"></a>
### 11.13 DES-F01-123 Append-only Recovery journal

Each operation derives a stable ID from its exact plan and scope and writes one Intent followed by at most one authorized label transition and one Applied record. Before each remote write, local state records that the attempt is being made. The state bytes are flushed before replacement; POSIX flushes the parent directory after rename, while Windows uses `MoveFileExW` with `MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH` because directory handles cannot be opened through the POSIX fsync path there. Direct/list/direct readback confirms every remote record and the complete label set.

A complete operation is a read-only NOOP; a confirmed partial operation advances only its missing step. Ambiguous writes never repeat, and the attempt journal is retained.

<a id="des-f01-124"></a>
<a id="des-f01-124-recovery-root-and-quality-separation"></a>
### 11.14 DES-F01-124 Recovery root and quality separation

The Recovery Applied carrier is an explicit current-epoch reader input for a new active start. It preserves the epoch origin, historical Binding, and old Phase receipts while identifying the exact authorized Phase re-entry; it does not mint a normal Phase receipt or reconstruct a Binding. `RECOVERY_AUTHORIZED` and `NOT_RUN` remain separate from Verification, Acceptance, Self-Audit, Independent Review, Readiness, and User Review PASS. All later quality evidence binds the current exact subject.

<a id="des-f01-127"></a>
<a id="des-f01-127-ordinary-issue-adc-predecessor-repair"></a>
### 11.15 DES-F01-127 Ordinary-Issue ADC predecessor repair

`is_ordinary_issue_target` is the shared target predicate for Owner V4 and ADC repair. Repair planning and publication require an open same-repository non-PR Issue of kind single or child ([DES-KIND-004](workflow-design.md#des-kind-004)). Issues #57 and #63 and the bootstrap Issues of this repository are excluded.

A read-only direct/list/direct observation binds the valid owner-authored pointer record and the missing or mismatched named ADC comment. Candidate bytes, predecessor tuple, observation, plan digest, and approval-scope digest are revalidated before the separately authorized publication.

No invalid, drifting, incomplete, foreign, or ambiguous observation reaches a write.

<a id="des-f01-128"></a>
<a id="des-f01-128-historical-and-current-integration-scope"></a>
### 11.16 DES-F01-128 Historical and current integration scope

A `PASES_MAIN_INTEGRATION_AUTH_V3` marker of an earlier ADC and its path digest describe only the completed integration edge. A separate `PASES_MAIN_INTEGRATION_CONTINUATION_AUTH_V1` marker binds the current approved ADC and states its own path scope, path count, and digest. The continuation reuses the existing Integration Evidence V2, appends only a current PRBinding V6 successor and WorkCheckpoint, and does not create another merge, evidence comment, Phase transition, or Issue mutation. The historical marker and evidence remain byte-for-byte unchanged.

`main_integration.py` parses the continuation as one canonical JSON object with an exact schema and recomputed operation ID. It resolves the direct predecessor ADC by owner-authored direct/list/direct readback and verifies its exact byte length, SHA, and unchanged historical AUTH_V3 marker. It resolves the pinned Evidence V2 and V6 Binding without publishing new evidence.

The live subject check rereads the approved ADC, epoch, Issue, PR, base, and branch, confirms the single deferred-close association, and proves that the pinned observed HEAD lies on the first-parent chain from the predecessor Binding to the clean current PR HEAD. Per-commit name-status checks reject any deletion or rename; the complete changed-path set must be a subset of the exact path allowlist of the current ADC. The writer then appends one current-ADC V6 Binding and one matching checkpoint; retries read back and reuse exact records, while drift blocks before another append.

<a id="des-f01-129"></a>
<a id="des-f01-129-direct-predecessor-pins-and-canonical-recovery"></a>
### 11.17 DES-F01-129 Direct-predecessor pins and canonical Recovery

A successor ADC inherits timestamp pins only byte for byte from its direct predecessor. No reader goes back to an older ADC for them. Recovery uses `recovery plan` and `recovery apply` with a separate `OWNER_RECOVERY` decision, and creates no Phase receipt or quality PASS. Historical bootstrap and Recovery records, the epoch, and Phase receipts are read-only.

<a id="des-f01-130"></a>
<a id="des-f01-130-adc-scope-preflight"></a>
### 11.18 DES-F01-130 ADC scope preflight

`adc_preflight.py` owns candidate-map parsing, traceability closure, path classification, and deterministic report construction. `adc.py` owns ADC section structure and exact bytes; it does not read the repository matrix. The preflight reads every matching traceability row for every declared REQ, validates local paths and anchors, and unions repeated rows before comparing them with the candidate Requirement path map.

A new REQ without a committed row is represented by the explicit candidate mapping; later READY validation remains responsible for its committed anchors, sources, and rows.

- Implementation modules for REQ-F01-200: `runtime/p_ases/adc.py`; `runtime/p_ases/adc_preflight.py`; `runtime/p_ases/cli.py`; `runtime/p_ases/owner_authorization.py`.
- Implementation modules for REQ-RT-014: `runtime/p_ases/adc_preflight.py`; `runtime/p_ases/cli.py`.

For a new candidate, the preflight report binds repository, Issue, candidate SHA-256, source HEAD, requirement/path coverage, classifications, and blockers. owner-authorize-plan stores its report digest and source HEAD in the immutable ADC_APPROVE or ADC_SUPERSEDE plan. owner-authorize-commit recomputes the report from the same regular source file and rejects any digest or HEAD drift before publishing either the Owner Decision or ADC. GitHub operations remain in github.py, and commit/ref/diff reads remain in git.py.

The canonical ADC template carries a per-REQ Requirement path map and one Path impact classification per path. Each runtime-affecting Design entry names its implementation modules so an existing design can be compared with the candidate. The declaration parser requires the resolved module set to equal the approved map; unparseable or empty declarations cannot satisfy a nonempty map.

Compatibility never rewrites old approval bytes: a legacy candidate/approved ADC without those tables gets an edit set from its Exact changes section and read-only dependencies only from explicit read-only Artifact impact declarations. Ambiguous legacy text blocks.

<a id="des-f01-131"></a>
<a id="des-f01-131-approved-edit-scope"></a>
<a id="des-f01-131-approved-edit-scope-audit"></a>
### 11.19 DES-F01-131 Approved edit-scope audit

The same preflight module derives the approved edit set from the current exact ADC. Candidate tables must classify every declared path once, and their edit paths must close over Exact changes. Historical ADC parsing stays immutable and uses the explicit legacy fallback. It does not infer editable paths from narrative or treat a generic Artifact impact as permission to edit.

- Implementation modules for REQ-F01-201: `runtime/p_ases/adc_preflight.py`; `runtime/p_ases/cli.py`.
- Implementation modules for REQ-RT-014: `runtime/p_ases/adc_preflight.py`; `runtime/p_ases/cli.py`.

Current-worktree mode verifies the exact live ADC and ExecutionBinding, requires a clean worktree, and asks the Git boundary for all committed changed paths from initial_head_sha to the exact current HEAD. It rejects unsupported roots, unsafe paths, deletions or renames that cannot be represented within the approved set, and every read-only/unclassified/unapproved path. One shared CLI check runs before Verification acceptance, before the phase:verification label transition, and during Readiness. It is read-only and does not alter phase or evidence state.

Each implementation-scope artifact role is bound to its permitted path root. Core specification, design, Oracle, test-source, and runtime-module paths also resolve into their matching effective traceability maps; auxiliary roles cannot substitute for those mappings. Verified auxiliary entries remain in the per-REQ effective artifact map.

<a id="des-f01-132"></a>
<a id="des-f01-132-successor-phase-receipt-reissue"></a>
<a id="des-f01-132-successor-adc-phase-receipt-reissue"></a>
### 11.20 DES-F01-132 Successor ADC Phase receipt reissue

phase_evidence.py owns issue phase-reissue and the canonical append/readback path. For ADCs with implementation boundaries, V3 receipts carry a nullable Phase-generation identity, immutable Binding SHA-256, source commit, and per-edge scope-record digest. V1/V2 receipts continue to parse as immutable historical evidence and cannot satisfy a new V3 subject. Each receipt generation is keyed by its exact ADC, Phase generation, Binding digest, source commit, and per-edge scope-record digest. A receipt from an earlier source commit remains immutable history and cannot satisfy the current subject.

The reader validates old generations without requiring their commit to equal current HEAD, but it requires the current chain to match the complete current subject. A fresh source subject may therefore append a complete replacement chain while a confirmed partial chain for that same subject resumes only its missing suffix.

phase_restart.py accepts ordinary V3 receipts with a null Phase-restart identity and requires post-restart V3 receipts to reference the exact earlier Applied generation and current Binding. Historical scope validation uses the immutable Phase comment ID as its cutoff so records appended later cannot rewrite an earlier receipt's meaning.

The resolver checks earlier approved ADC generations newest to oldest. Each candidate chain is validated against that generation's exact ADC and each historical Phase Decision's immutable commit/artifact snapshot. The newest complete chain through the live Phase is the proof that advancement already occurred; gaps in intermediate successor generations do not count as corruption, while malformed or conflicting history blocks. The old chain is never presented as current evidence.

- Implementation modules for REQ-F01-202: `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/phase_restart.py`; `runtime/p_ases/cli.py`.
- Implementation modules for REQ-RT-014: `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/cli.py`.

The writer derives the completed edges from the current ADC impact and live Phase, then appends the current-subject chain in predecessor order. For each edge it hashes only completed scope records whose REQ/artifact-role mapping intersects the artifacts covered by that edge; the final ready edge binds every verified role for its covered REQs, including auxiliary implementation artifacts. It re-reads the full subject before every missing append, uses direct/list/direct readback, and verifies exact retries without writes. No label mutation or prior-comment edit/delete path is called.

<a id="des-f01-133"></a>
<a id="des-f01-133-append-only-implementation-scope-records"></a>
### 11.21 DES-F01-133 Append-only implementation-scope records

`implementation_scope.py` owns the canonical plan/applied payloads, append-only history walk, and prepare/finalize/verify operations. `adc.py` provides immutable contract bytes, `adc_preflight.py` parses path-family boundaries and audits the complete worktree diff, and `cli.py` exposes the exact routes. GitHub comment transport and Git reads remain behind the existing `github.py` and `git.py` boundaries.

- Implementation modules for REQ-F01-203: `runtime/p_ases/adc.py`; `runtime/p_ases/adc_preflight.py`; `runtime/p_ases/implementation_scope.py`; `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/cli.py`; `runtime/p_ases/github.py`; `runtime/p_ases/git.py`.
- Implementation modules for REQ-RT-014: `runtime/p_ases/adc_preflight.py`; `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/cli.py`.

The V2 plan binds repository and stable Issue identity, ADC comment/SHA, execution-binding digest and generation, branch, exact basis HEAD, predecessor record ID/digest, sorted entries, and an unpredictable nonce. Before append, new entries must match their role/path type and ADC boundary; all completed entries are revalidated against the exact basis. New core role entries resolve through the exact evidence commit's traceability matrix and Design implementation-module declarations before an Applied record can be written.

History verification repeats effective-map checks at each V2 record's basis and evidence commit. Each entry has one approved REQ, artifact role, exact normalized repository path, edit/read-only class, and reason. Every role is restricted to its path type; specification/design/Oracle/test-source/runtime-module roles must resolve through their matching traceability targets, while auxiliary roles cannot classify those core paths. Paths are matched against the ADC's bounded families and protected exclusions.

Exact ADC classifications and every earlier read-only entry take precedence; no record can promote them. Plan comments require direct/list/direct identity verification, stable Issue identity, immutable author/body timestamps, and a currently verified Owner/publisher author; verified nonpublishers are ignored before parsing, while malformed trusted records and unavailable permission evidence fail closed. Writers verify the authenticated publisher before posting.

Existing V1 comments remain immutable under their original historical structural rules; their paths resolve into the effective map at a later exact basis or evidence commit when the then-current traceability files link them.

Finalize uses the clean current HEAD as the evidence commit; an earlier commit cannot be selected. It requires the basis to be an ancestor of current HEAD and equality between the full Git changed-path set since the basis and planned edit paths. Every evidence commit must postdate the immutable GitHub plan timestamp and end with exact `PASES-Scope-Plan` and `PASES-Scope-Nonce` trailers, binding the commit to values first returned after plan publication. Read-only entries are proven unchanged. Generated paths require the exact configured builder and a clean generated-output check.

The V2 applied payload binds its plan comment/digest, exact evidence commit, observed changed paths, and resulting chain digest. A dangling plan is never permission to edit; an ambiguous write requires read-only reconciliation.

Current-worktree audit unions exact initial edit paths with only fully applied record entries. It verifies that every completed evidence commit is on the current audit HEAD's ancestry and that basis/evidence commits form one continuous chain from the immutable Binding start. Effective traceability validation combines the ADC with all completed entries at the exact current HEAD. Phase artifact collection uses the same effective map at the exact receipt commit.

Historical V1 record comments keep their original structural checks at their immutable evidence commits; their entries resolve against traceability at a later basis, audit, or receipt subject when the committed files link them. The audit validates the full history and all changed paths before Verification, phase:verification, or Readiness. Per-edge Phase receipt digests include only record entries whose REQ and artifact role intersect that edge's committed specification, design, or test/Oracle evidence; the final ready edge includes auxiliary roles for each covered REQ.

Legacy ADCs without a boundary table use only their immutable Exact changes and explicit read-only declarations.

<a id="issue-88-immutable-object-reads-and-performance-regression-controls"></a>
<a id="issue-88-shared-immutable-git-object-reads-and-performance-regression-controls"></a>
<a id="shared-github-and-git-object-reads"></a>
## 12 Shared GitHub and Git object reads

The specification is in the [Runtime specification](../specs/runtime-spec.md#issue-88-shared-immutable-git-object-reads-and-performance-regression-controls). The Oracles and tests are in `docs/testing/runtime-tests.md`.

<a id="context-and-goals-1"></a>
### 12.1 Context and goals

Readiness, Verification, Acceptance, Phase receipt reissue, and scope-record validation need the same immutable commits, trees, and blobs. One command-scoped object reader shares only verified immutable objects and derived requirement/traceability parses. Current Issue/PR/ADC/comment/permission/label/HEAD reads keep their own observation boundaries. `github.py` is the sole transport for these reads, and `git.py` is the Git subprocess boundary.

<a id="requirements-traceability-1"></a>
### 12.2 Requirements traceability

| Requirement | Design | Independent Oracle and test owner |
|---|---|---|
| [REQ-PERF-001](../specs/runtime-spec.md#req-perf-001) | [DES-PERF-001](#des-perf-001) | `ORA-PERF-001`; `TST-PERF-001` |
| [REQ-PERF-002](../specs/runtime-spec.md#req-perf-002) | [DES-PERF-002](#des-perf-002) | `ORA-PERF-002`; `TST-PERF-002` |
| [REQ-PERF-003](../specs/runtime-spec.md#req-perf-003) | [DES-PERF-003](#des-perf-003) | `ORA-PERF-003`; `TST-PERF-003` |
| [REQ-PERF-004](../specs/runtime-spec.md#req-perf-004) | [DES-PERF-004](#des-perf-004) | `ORA-PERF-004`; `TST-PERF-004` |
| [REQ-PERF-005](../specs/runtime-spec.md#req-perf-005) | [DES-PERF-005](#des-perf-005) | `ORA-PERF-005`; `TST-PERF-005` |
| [REQ-PERF-006](../specs/runtime-spec.md#req-perf-006) | [DES-PERF-006](#des-perf-006) | `ORA-PERF-006`; `TST-PERF-006` |
| [REQ-PERF-007](../specs/runtime-spec.md#req-perf-007) | [DES-PERF-007](#des-perf-007) | `ORA-PERF-007`; `TST-PERF-007` |
| [REQ-PERF-008](../specs/runtime-spec.md#req-perf-008) | [DES-PERF-008](#des-perf-008) | `ORA-PERF-008`; `TST-PERF-008` |
| [REQ-PERF-009](../specs/runtime-spec.md#req-perf-009) | [DES-PERF-009](#des-perf-009) | `ORA-PERF-009`; `TST-PERF-009` |
| [REQ-PERF-010](../specs/runtime-spec.md#req-perf-010) | [DES-PERF-010](#des-perf-010) | `ORA-PERF-010`; `TST-PERF-010` |
| [REQ-PERF-011](../specs/runtime-spec.md#req-perf-011) | [DES-PERF-011](#des-perf-011) | `ORA-PERF-011`; `TST-PERF-011` |
| [REQ-PERF-012](../specs/runtime-spec.md#req-perf-012) | [DES-PERF-012](#des-perf-012) | `ORA-PERF-012`; `TST-PERF-012` |

<a id="des-perf-001"></a>
<a id="des-perf-001-verified-object-cache-and-path-traversal"></a>
### 12.3 DES-PERF-001 Verified object cache and path traversal

`immutable_object_reads.py` owns an operation-scoped reader over the existing `GitHub` instance. It uses `GitHub.request("GET", endpoint)` for immutable-object endpoints and does not create a second transport. Cache identity includes the canonical repository identity, client authentication boundary, object kind, and complete lowercase object SHA or exact verified path. A shared LRU bounds entries and retained payload size.

For a commit SHA, the reader validates the returned commit SHA and root tree SHA. For a tree SHA, it validates the response shape, non-truncated status, unique child names, object type, mode, and full object SHA before retaining entries. Path traversal requires every parent to be a `040000` tree and the leaf to be a regular `100644` or `100755` blob. It rejects missing or duplicate names, malformed identities, symlinks, submodules, and non-file leaves. The existing contents endpoint independently resolves the exact commit and path.

Its decoded Git blob digest must match the tree entry before the verified path is cached. Callers outside an active object reader use the unshared `regular_blob_sha_at_ref` and `regular_content_at_ref`.

Each object key has one in-flight fetch shared by concurrent callers. A semaphore caps distinct concurrent GitHub reads at eight. Only complete verified successes are retained; exceptions and malformed or truncated responses release waiters with a failure and leave the cache empty for that key. Immutable object reads accept only full commit/object IDs; mutable refs never reach the cache.

- Implementation modules for REQ-PERF-001: `runtime/p_ases/github.py`; `runtime/p_ases/immutable_object_reads.py`.

<a id="des-perf-002"></a>
<a id="des-perf-002-command-context-propagation-and-derived-evidence"></a>
### 12.4 DES-PERF-002 Command context propagation and derived evidence

The CLI opens one read operation and binds its reader to the GitHub client passed through the call graph. Nested phase, scope, and preflight operations reuse that context. The context restores the client at command exit. The context ends with the command, so objects cannot leak into a later command or another repository.

Requirement and traceability parse results are keyed by the complete ADC SHA-256, commit SHA, effective-scope SHA-256, role, normalized path, and scope cutoff. A cache hit supplies the same parsed artifact for the same tuple only. It never caches a verdict, readiness result, Phase decision, or mutable GitHub observation; each caller constructs and verifies its own current subject and evidence digest.

- Implementation modules for REQ-PERF-002: `runtime/p_ases/immutable_object_reads.py`; `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/implementation_scope.py`; `runtime/p_ases/adc_preflight.py`; `runtime/p_ases/cli.py`.

<a id="des-perf-003"></a>
<a id="des-perf-003-live-reads-validation-and-bounded-failure-behavior"></a>
### 12.5 DES-PERF-003 Live reads, validation, and bounded failure behavior

The object context is used only for commit/tree/blob content reads. Issue, PR, ADC pointer and named comment, complete comment history, authenticated identity/permission, labels, branches, mutable refs, and HEAD are read through the current live code paths each time their existing gate requires them. Direct/list/direct comparisons, immediately-before-write validation, post-write readback, external participant filtering, and ambiguity reconciliation are unchanged. No write is parallelized.

The object reader repeats the path/mode/blob-digest checks before caching. It does not use a recursive tree response, so truncation is rejected rather than interpreted as a complete tree. A GitHub error or rate-limit response fails the operation closed; the immutable reader does not retry a failed key or launch additional work after the failed batch. The caller receives a bounded reason and can retry only after the service's applicable wait interval.

- Implementation modules for REQ-PERF-003: `runtime/p_ases/github.py`; `runtime/p_ases/immutable_object_reads.py`; `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/implementation_scope.py`; `runtime/p_ases/adc_preflight.py`.

<a id="des-perf-004"></a>
<a id="des-perf-004-operation-diagnostics-and-progress"></a>
### 12.6 DES-PERF-004 Operation diagnostics and progress

`operation_metrics.py` owns a command-scoped diagnostics context. It records monotonic wall time, REST GET counts grouped by endpoint class, immutable-object hit/miss counts, Git subprocess launches observed for the active command, and history records processed. Endpoint labels omit object identifiers and query values. The existing `GitHub.request` instance is observed and then called unchanged; Git calls remain initiated only through the existing `git.py` boundary. Cache counters are reported by the object reader and history counters by the owning parser.

Set `PASES_OPERATION_DIAGNOSTICS=1` to emit stage and target counts and the final summary to stderr. Machine-readable stdout is unchanged. Neither progress nor metrics includes request bodies, tokens, secrets, or comment text. Disabled diagnostics leave command output unchanged.

- Implementation modules for REQ-PERF-004: `runtime/p_ases/github.py`; `runtime/p_ases/git.py`; `runtime/p_ases/immutable_object_reads.py`; `runtime/p_ases/operation_metrics.py`; `runtime/p_ases/cli.py`.

<a id="des-perf-005"></a>
<a id="des-perf-005-same-fixture-comparison-and-parity"></a>
### 12.7 DES-PERF-005 Same-fixture comparison and parity

A deterministic fixture supplies multiple ADC generations, scope records, and Phase receipts to the unshared and shared read paths. The fixture runs both readers against the same fake transport, input records, and measurement environment. It models receipt evidence checks rather than a complete live command. The comparison reports object fetches, total REST GETs by endpoint class, Git subprocesses, history rows, and wall time. Wall time is an observed value rather than a guaranteed duration.

A result below the 80 percent object-fetch target is reported with its endpoint and object-type breakdown rather than hidden by timing or other request reductions.

The same fixture compares each gate verdict, evidence subject, and digest on both paths. Focused negative cases assert rejection and write-count parity for unsafe tree modes, malformed/truncated objects, repository mismatch, scope cutoff drift, live permission/comment/pointer/HEAD drift, and ambiguous API outcomes. These cases use a fake GitHub boundary and write nothing to a live repository. The shared reads change no gate outcome or approval rule.

- Implementation modules for REQ-PERF-005: `runtime/p_ases/github.py`; `runtime/p_ases/git.py`; `runtime/p_ases/immutable_object_reads.py`; `runtime/p_ases/operation_metrics.py`; `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/implementation_scope.py`; `runtime/p_ases/adc_preflight.py`; `runtime/p_ases/cli.py`.

<a id="alternatives-considered-1"></a>
### 12.8 Alternatives considered

- A process-global object cache was rejected because a later command could accidentally reuse data across repository identities, ADC generations, or evidence subjects.
- Recursive tree lookup was rejected because a truncated GitHub tree could be mistaken for a complete path map; non-recursive verified tree objects are cached by their exact SHA instead.
- A second transport or subprocess path was rejected. The reader calls the existing GitHub request boundary, while metrics observe calls.
- A third-party asynchronous client was rejected because it would add a new transport and dependency to the synchronous standard-library runtime.

<a id="specification-impact"></a>
### 12.9 Specification impact

The shared reads change only internal object-read reuse and diagnostics. They preserve the externally selected gate, evidence subject, verdict, and write boundaries defined by REQ-PERF-001–005.

<a id="des-perf-006"></a>
<a id="des-perf-006-shared-reads-within-one-verification-pass"></a>
### 12.10 DES-PERF-006 Shared reads within one verification pass

`verification_read_pass` in `phase_evidence.py` replaces `request` on the exact `GitHub` instance for the duration of one pass. It stores each successful GET by endpoint, returns a separate copy to every caller, and refuses other methods. On normal completion it re-reads all mutable endpoints used more than once, with at most eight workers, and compares them. An exception inside the pass propagates without a closing read. The original `request` is always restored. A nested pass joins the outer pass. Restricted clients and test doubles are left unchanged.

GraphQL queries do not use this boundary and are never shared.

`_collect_payload` runs in one pass. Publication runs it twice: the preflight, then the complete check before the POST. The second run prefetches the endpoint names of the first run in parallel. Issue Phase advance uses the same structure for its preflight, its check before the label PUT, and its readback. The final Issue read before each write stays outside the pass.

Sharing at the request boundary was chosen over passing verified epochs between functions. It leaves every verification rule in place, and it also covers the repeated Activation history reads.

`conditional_reads` in `github.py` is active for one CLI command. A client created inside it adds `--include` to each GET and sends `If-None-Match` when it holds a body for the same endpoint and authentication configuration. GitHub does not count an authorized 304 against the primary rate limit, so before-and-after checks and closing reads stay live without using it up. Each held body is parsed again for every caller. The total held size is limited to 64 MiB. Writes, GraphQL queries, and clients created outside a command use the unchanged argument list.

`github.py` remains the only module that starts `gh`.

`LocalObjects` in `immutable_object_reads.py` reads raw commits, tree listings, and blobs through the existing `run_git` boundary and recomputes each object ID. The text conversion of `git.py` can alter some bytes, such as CRLF or binary content; the hash then differs and the reader uses GitHub. `cli.py` selects the checkout once per command. No cache directory is created, because the checkout already stores these objects by hash. Saved copies of mutable responses were rejected: a local file could then stand in for an Owner approval.

- Implementation modules for REQ-PERF-006: `runtime/p_ases/github.py`; `runtime/p_ases/immutable_object_reads.py`; `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/cli.py`.

<a id="des-perf-007"></a>
<a id="des-perf-007-verification-passes-for-every-slow-operation"></a>
### 12.11 DES-PERF-007 Verification passes for every slow operation

`verification_reads.py` owns the pass, and `phase_evidence.py` imports it. The pass stores GitHub GETs by endpoint and remote branch SHAs by root, remote, and ref. `shared_remote_branch_sha` returns the pass value, or calls `remote_branch_sha` in `git.py` when no pass is active. The closing read covers both kinds.

A read-only verifier enters a pass through the `verified_reads` decorator. A verifier called inside another pass joins it. Functions that write are never decorated; they contain separate passes between their writes. A local plan file is written only after its pass has closed. The final pull request read after a merge stays outside a pass, because that write cannot be repeated or undone. Owner Decision publication has two passes: the live subject with plan reconstruction, and the last complete check before the POST. The second pass never receives a response from the first.

ADC publication has one pass before each of its writes and one for the final readback: the predecessor check, the marker search, the check after the marker, the candidate readback with the journal check, and the pointer readback. The commands that publish read the Owner Decision and the current ADC in one pass before it, and `verify_adc` runs in a pass after it. The pointer repair route writes its local attempt journal between its first reads, so there each inspection has its own pass.

A check that evaluates its evidence twice, such as Readiness, User Review, and Final Delivery, calls `renew_verification_reads` between the two evaluations. The call reads every live result again, compares it, and serves the second evaluation from these fresh values. The same call runs before a local result is saved. A change between the evaluations therefore blocks.

User Review, its rework and rework recovery, and Final Delivery require `ReadOnlyGitHub`, whose instance must stay unmodified. `shared_read_client` first verifies that client. It then returns a separate client for the pass, whose REST and GraphQL reads still go through the GET-only client. Checks that demand the GET-only type receive the original client. A client whose methods were replaced keeps its own unshared reads. Readiness and Final Delivery print their result only after the pass has closed, so a failed closing read yields one BLOCKED result and never a PASS before it.

Sharing at the request boundary leaves each domain verifier and its rules unchanged. Per-operation caches were rejected because each would need its own invalidation rule.

- Implementation modules for REQ-PERF-007: `runtime/p_ases/verification_reads.py`; `runtime/p_ases/cli.py`; `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/owner_recovery.py`; `runtime/p_ases/owner_authorization.py`; `runtime/p_ases/current_epoch.py`; `runtime/p_ases/consumer_activation.py`; `runtime/p_ases/work.py`; `runtime/p_ases/current_base.py`; `runtime/p_ases/main_integration.py`; `runtime/p_ases/execution_adoption.py`; `runtime/p_ases/epoch_lifecycle.py`; `runtime/p_ases/phase_rebaseline.py`; `runtime/p_ases/phase_restart.py`; `runtime/p_ases/phase_rework_lifecycle.py`; `runtime/p_ases/verification_rework.py`; `runtime/p_ases/user_review_relay.py`; `runtime/p_ases/delivery.py`; `runtime/p_ases/adc.py`; `runtime/p_ases/implementation_scope.py`.

<a id="des-perf-008"></a>
<a id="des-perf-008-read-name-hints"></a>
### 12.12 DES-PERF-008 Read-name hints

`cli.py` opens one name scope per command. `verification_reads.py` keeps one set of names for each check that starts an outer pass. A check without its own set starts from the names of the other checks of the same Issue, so a plan also prepares its approval and apply commands. Only a pass that closed successfully replaces its set. At command exit the sets are written to `.p_ases/state/read-names/issue-<number>.json`, with the repository name, through an atomic replace. The file is written only when the checkout already has `.p_ases/state/`.

The loader accepts only bounded, well-formed names inside the same repository prefix and rejects a name that contains a commit SHA. A failed hint is discarded, and any failure other than 404 stops the remaining hints. The real check then performs its own read and reports its own error.

An early read could otherwise hide a change that happens before its check runs. Every hinted mutable result therefore takes part in the closing read, also after a single use.

Saving responses was rejected, because a local file could then stand in for an Owner approval.

- Implementation modules for REQ-PERF-008: `runtime/p_ases/verification_reads.py`; `runtime/p_ases/cli.py`.

<a id="des-perf-009"></a>
<a id="des-perf-009-operation-inventory-and-targets"></a>
### 12.13 DES-PERF-009 Operation inventory and targets

`operation_metrics.py` counts GETs, repeated GETs, prefetched GETs, closing reads, and remote branch reads. The status document holds the inventory and the before and after values. Measurements use the same consumer Issue, input, and machine. Writes are refused, or simulated above the transport, so that no live history changes.

- Implementation modules for REQ-PERF-009: `runtime/p_ases/operation_metrics.py`; `runtime/p_ases/verification_reads.py`; `runtime/p_ases/cli.py`.

<a id="des-perf-010"></a>
<a id="des-perf-010-combined-reads"></a>
### 12.14 DES-PERF-010 Combined reads

`github_snapshot.py` receives the REST endpoint names that a pass needs and returns the values it could answer. It plans one query from these names: the repository, each branch ref, each Issue with its labels and comments, each pull request with its files, commits, reviews, and the check runs of its HEAD, the check runs of a named commit, and the list of pull requests. All names and refs are passed as GraphQL variables. `issueOrPullRequest` serves the comments of a pull request conversation. Further pages of comments are read with the cursor of the first page.

Each converter returns a `MappedRow`, a dictionary with the REST names of the converted fields. The query asks for labels in the order of their creation, and check runs are sorted by descending ID. Both are the REST order. A REST response of the same kind is reduced to the same fields, so that both routes give equal values and can be compared. Reading a field that was not converted calls the REST resource of that row. A field that REST omits for this kind of object, such as `pull_request` on an Issue, is known to be absent.

Iteration, copying, and serialization of a `MappedRow` use the complete REST row. Equality compares the converted fields.

A bot keeps its ID and type, but its login is not converted. REST appends `[bot]` to the login of most bots and reports a different name for others, such as Copilot, and GraphQL does not show which applies. Reading that login uses REST.

A converter refuses an object that it cannot represent exactly. This includes a missing author, an empty Issue or pull request body, which REST can report as null, an open pull request without a computed merge commit, and a list that exceeds its limit. The pass then reads this name through REST. After a failed query, the command uses REST only.

A second set of verification rules for a combined closing read was rejected. The converters avoid it: verifiers and their rules stay unchanged and receive REST-shaped values. Saved responses remain rejected.

- Implementation modules for REQ-PERF-010: `runtime/p_ases/github_snapshot.py`; `runtime/p_ases/verification_reads.py`; `runtime/p_ases/consumer_activation.py`.

<a id="des-perf-011"></a>
<a id="des-perf-011-command-state-and-closing-reads"></a>
### 12.15 DES-PERF-011 Command state and closing reads

`cli.py` opens one command state in `verification_reads.py`. Combined reads are active only inside it, and only when REST and GraphQL use the same transport. A pass reads the saved names of the same command and check in one combined read. A name that is not known yet is read together with the related state of the same Issue or pull request. The closing read and `renew_verification_reads` read all used mutable names again. GraphQL queries of the verifiers are shared inside the pass and take part in the closing read.

After a successful closing read the command state keeps the fresh values for the next pass of the same repository and authentication configuration. `operation_metrics.py` observes each `gh` and `git` process before it starts, through the audit event of `subprocess.Popen`. An API method other than GET, any other use of `gh`, or a push discards the values, whichever client or module starts it. The runtime sends GraphQL queries only and has no GraphQL mutation. The command state also notes which comments were seen before the last write. A direct read of any other comment goes to REST.

Completed jobs, Git objects, and comparisons of two full commit SHAs are kept per authentication configuration. `command_reader` returns one GET-only client per command and repository, so that its conditional requests can match earlier responses. A client whose methods were replaced is not returned.

`consumer_activation.py` reads each completed job once and compares it with its check run in every pass. `owner_recovery.py` uses the result of a check again when the same check with the same arguments would follow without a write between them. `owner_consent.py` verifies the consumer owner identity in one pass and reads an owner decision back in one pass. `owner_authorization.py` checks the plan identity and the User Review subject in passes. `phase_evidence.py` combines its last check before a receipt is written, and the readback of that receipt, in one pass each.

- Implementation modules for REQ-PERF-011: `runtime/p_ases/verification_reads.py`; `runtime/p_ases/owner_recovery.py`; `runtime/p_ases/consumer_activation.py`; `runtime/p_ases/cli.py`; `runtime/p_ases/owner_consent.py`; `runtime/p_ases/owner_authorization.py`; `runtime/p_ases/phase_evidence.py`.

<a id="des-perf-012"></a>
<a id="des-perf-012-access-measurement"></a>
### 12.16 DES-PERF-012 Access measurement

`operation_metrics.py` counts combined reads, their cost, and served names next to the existing REST counters. Repeated comparisons replay recorded responses on the local machine. A live measurement runs once per operation with the final runtime, with writes refused or simulated above the transport. Recorded responses of private repositories stay outside the repository.

- Implementation modules for REQ-PERF-012: `runtime/p_ases/operation_metrics.py`; `runtime/p_ases/verification_reads.py`; `runtime/p_ases/cli.py`.

<a id="issue-85-owner-exception-and-recovery"></a>
<a id="owner-exception-and-recovery"></a>
## 13 Owner Exception and Recovery

This design adds generic, exact-subject recovery operations to the existing P-ASES boundaries. owner_recovery.py owns plan construction, evidence records, process locking, durable local attempts, and independent diagnostic aggregation. owner_authorization.py and owner_consent.py own the existing canonical plan and versioned Owner Decision path. adc.py owns pointer observation, validation, and append-only publication. main_integration.py owns cumulative effective-base evidence. delivery.py owns merge and Issue-close preflights and writes. context.py and cli.py expose read-only diagnosis and one-shot commands.

GitHub transport remains in github.py; Git reads/writes remain in git.py.

<a id="des-oex-001"></a>
<a id="des-oex-001-action-plan-types"></a>
### 13.1 DES-OEX-001 Action plan types

Before PR creation, the continuation subject contains the published branch, HEAD and base. The runtime checks repository identity and the complete PR history for the branch. It records the absence of a PR explicitly and uses the existing V4 decision for the plan digest.

- Implementation modules for REQ-OEX-001: `runtime/p_ases/owner_recovery.py`; `runtime/p_ases/cli.py`.

Action plans reuse the canonical P-ASES owner-plan envelope and exact repository/Issue/PR/branch/HEAD/base/ADC subject. They use distinct operations for ordinary Recovery, exception continuation, exception disposition, PR merge, and Issue close. Continuation details bind the exact target Phase, waived gates and observed gate states, rationale, residual risk, allowed paths, expiry, and one-use limit. Completion details bind the chosen merge/no-merge result and PR disposition.

A plan builder reads the live subject and current gate evidence but never requires a quality PASS and never writes a remote record. A plan digest only identifies the proposal; it is not approval.

<a id="des-oex-002"></a>
<a id="des-oex-002-exact-owner-application-and-quality-separation"></a>
### 13.2 DES-OEX-002 Exact Owner application and quality separation

The diagnostic reader validates each record and its frozen plan sources. Continuation classifies the current verdict and pins the subject and record digests. The epoch reader verifies historical refs using Git ancestry and PRBinding history when a PR advances. It passes the validated epoch origin to the history reader to avoid recursive verification.

The PRBinding successor verifier receives the same validated epoch from the history reader. It checks the epoch identity against the successor before validating main-integration evidence. External callers without a projected epoch still read the current epoch. Exception planning rejects an unavailable epoch before writing: V1 re-entry does not read exception receipts, so a separate migration or rebaseline must establish a supported epoch first.

- Implementation modules for REQ-OEX-002: `runtime/p_ases/owner_recovery.py`; `runtime/p_ases/owner_authorization.py`; `runtime/p_ases/owner_consent.py`; `runtime/p_ases/current_epoch.py`.

Exception continuation uses the V4 Owner Decision operation OWNER_EXCEPTION_CONTINUE with the channel `operator_reported_cli_v1` ([DES-OAC-013](#des-oac-013)). It does not reuse OWNER_RECOVERY or infer a decision from text, labels, draft state, or earlier approvals. Its plan SHA, approval-scope SHA, Issue/PR identity, current HEAD/base/ADC, target Phase, waived gates, and allowed paths are re-read immediately before the first write. The writer uses a separately typed append-only Intent/Applied pair and a per-operation nonblocking lock.

The Applied record says EXCEPTION_CONTINUED; each waived gate keeps its observed status, and the quality status is NOT_RUN. The existing current-epoch reader may use this record only as an explicit new execution start and never as a Verification, Acceptance, Review, Readiness, User Review, or Delivery result. Subsequent ordinary gates bind the current subject.

<a id="des-oex-003"></a>
<a id="des-oex-003-separated-completion-merge-and-close"></a>
### 13.3 DES-OEX-003 Separated completion, merge, and close

- Implementation modules for REQ-OEX-003: `runtime/p_ases/delivery.py`; `runtime/p_ases/owner_authorization.py`.

No-merge completion records the exact PR disposition and residual risks under one OWNER_EXCEPTION_COMPLETE decision and performs no merge or Issue-close write. A merge completion first records the exact exception disposition, then builds a separate generic PR_MERGE plan that names the exception record and unmet gates. The exception-specific merge variant never satisfies or weakens ordinary Final Delivery.

It revalidates live PR mergeability, repository permissions, current branch protection, required checks, repository/Issue association, branch, HEAD, and base before one existing GitHub merge call. GitHub remains the authority for its required-check and protection enforcement; force merge and Admin override are unavailable.

Issue close has its own ISSUE_CLOSE plan and V4 decision. It binds the exact successful merge result and is created only after a fresh readback proves that the same PR merged at the authorized HEAD. Close records durable intent before one GitHub close call, then verifies the complete closed Issue state. A denied, ambiguous, or changed merge/close stops dependent writes. A no-merge completion cannot close the Issue through this route. The existing normal merge preflight and Final Delivery remain unchanged.

<a id="des-rec-001"></a>
<a id="des-rec-001-independent-diagnostic-probes"></a>
### 13.4 DES-REC-001 Independent diagnostic probes

- Implementation modules for REQ-REC-001: `runtime/p_ases/owner_recovery.py`; `runtime/p_ases/cli.py`.

recovery diagnose returns a versioned read-only result whose components are independently bounded probes: GitHub Issue/PR identity, ADC pointer journal and named body, local Binding, active epoch, Verification, Acceptance, Independent Review, and Readiness. Each component catches its own unavailable, malformed, conflicting, or untrusted input and emits a status plus provenance; one failed normal validator cannot abort the other probes. The result suggests a next Owner action only when its target and evidence are stable.

Diagnostic code cannot call write methods, materialize or repair files, or produce a success/quality verdict.

<a id="des-adc-001"></a>
<a id="des-adc-001-anchored-pointer-journal-repair"></a>
### 13.5 DES-ADC-001 Anchored pointer-journal repair

- Implementation modules for REQ-ADC-001: `runtime/p_ases/adc.py`; `runtime/p_ases/owner_authorization.py`; `runtime/p_ases/owner_consent.py`.

The existing valid-pointer/missing-or-edited-comment ADC_SUPERSEDE route remains unchanged. A separate ADC_POINTER_REPAIR V4 plan starts with a complete immutable observation of the Issue, all pointer and publication records, named ADC comments, and stable repository/Issue identities. The scanner validates the uninterrupted pointer-history prefix and selects only its last independently verified approved pointer as the anchor. It records the exact malformed, missing, competing, or changed journal bytes/digests in the repair scope; it never treats that damaged state as authority.

The repair plan includes the exact new successor ADC bytes, digest and byte length, the anchor identity, the full observation digest, the proposed active pointer, and a one-use approval scope. Under an exact Owner Decision, adc.py rechecks the full observation before each step; it appends a durable repair Intent, the successor ADC comment, and a PASES_ADC_POINTER_REPAIR_V1 record that names the anchor, observed damage, candidate, Owner Decision, and replacement pointer.

The normal pointer reader accepts a repaired generation only when this record is unique, complete, append-only, and its decision and live observation revalidate. It preserves the damaged history as evidence and never edits the Issue body or old comments. Missing anchor, unstable identity, incomplete snapshots, competing candidates, any drift, or ambiguous writes stop without publication or reconstructed approval.

<a id="des-jrn-001"></a>
<a id="des-jrn-001-durable-at-most-once-journal"></a>
### 13.6 DES-JRN-001 Durable at-most-once journal

- Implementation modules for REQ-JRN-001: `runtime/p_ases/owner_recovery.py`; `runtime/p_ases/adc.py`; `runtime/p_ases/delivery.py`.

Every new write derives its operation ID from the canonical plan, exact subject, and scope. The nonblocking process lock covers reconciliation and all writes for that operation. A durable local stage is flushed before each remote attempt; each comment and complete label set receives exact direct/list/direct readback. Retries recognize only a unique prior exact record or one unambiguously missing next step. A transport error after a possible POST/PUT/merge/close triggers reads only.

Another process, expired plan, stale subject, duplicate/edited record, exhausted retry, or unknown partial state returns a bounded blocked result with no dependent mutation. An operation that has completed returns read-only NOOP.

`epoch_lifecycle.py` owns restoration of missing local epoch files. It rebuilds the origin from the published Applied record with the same projection used by a new reset. `current_epoch.read_current_epoch` then runs its complete live validation on that candidate before any file is created. The verified ADC history proves the origin ADC, and the published receipts of the active generation independently confirm the origin digest. Two exclusive file creations follow, with a final readback through the ordinary reader.

The default reset route keeps refusing any published epoch, so restoration is always an explicit choice.

<a id="des-int-001"></a>
<a id="des-int-001-cumulative-base-advance-evidence"></a>
### 13.7 DES-INT-001 Cumulative Base Advance evidence

- Implementation modules for REQ-INT-001: `runtime/p_ases/main_integration.py`; `runtime/p_ases/current_base.py`; `runtime/p_ases/work.py`; `runtime/p_ases/checkpoint.py`.

For a first PR whose base advanced before PR creation, work.py verifies the frozen base is an ancestor of both the live base and the branch HEAD, and that the exact remote refs and clean checkout agree. PRBinding V7 records the initially observed base and the immutable originating execution binding and HEAD. Its proof is revalidated against the original binding history and live PR; it does not claim the branch contains the newer base. Later HEAD and ADC successors retain the original proof. A further base change requires a separately verified continuation and otherwise blocks.

GitHub merge protection remains authoritative.

Each authorized continuation is one append-only edge from the latest verified PR Binding and direct-predecessor ADC to the next effective base and exact current PR HEAD. Historical Evidence remains pinned to the ADC that created it; a later ADC is only the continuation authority and cannot rewrite the evidence's original digest or predecessor. The resolver verifies every edge's exact repository/Issue/PR, ADC comment/body, operation marker, base ancestry, branch, first-parent path set, current ref, and resulting Binding/Checkpoint before accepting the new effective base.

Multiple successor ADCs and HEADs form a validated generic chain, with no Issue-number branch. A repair of this runtime is reviewed against the stable predecessor contract and tests; the runtime path being repaired cannot authorize its own change.

For an authenticated execution epoch, Phase Decisions and implementation-scope records bind the immutable epoch digest instead of a missing legacy ExecutionBinding. The current ADC, Issue, branch, and workspace are verified by the epoch reader. Scope records retain the same append-only chain and commit ancestry checks. A present but invalid epoch must fail closed without falling back to a legacy binding.

<a id="des-urr-001"></a>
<a id="des-urr-001-review-reconfirmation"></a>
## 14 DES-URR-001 Review reconfirmation

The CLI supplies complete target identities to shared read-only plan validation. Owner authorization validates the exact plan before writes. The review relay verifies append-only predecessor links and the review evaluator compares the latest approved feedback with the live complete snapshot. Final Delivery consumes the same evaluation.

- Implementation modules for REQ-URR-001: `runtime/p_ases/cli.py`; `runtime/p_ases/owner_authorization.py`; `runtime/p_ases/user_review.py`; `runtime/p_ases/user_review_relay.py`.

For an ordinary Issue, a separately approved V4 record may follow the latest
approval in the same immutable session. The predecessor, unchanged subject,
distinct feedback, plan and approval-scope digests are checked on readback.
The plan binds the complete feedback including the preceding carrier. Before
publication the live snapshot must preserve the prior approved feedback and
contain no unresolved threads, edits, deletions or verified participant change requests. The
publication writer checks the expected predecessor again. Existing V1–V5
records remain readable. For ordinary rework, verify the prior approval against its saved snapshot, then bind the complete current snapshot separately. Exclude only the new decision carrier when rechecking the approved rework snapshot.

The relay checks each reconfirmation against every earlier approval in the session, both before publication and during history readback. The CLI resolves the saved snapshot by the preceding approval's feedback digest and validates its content and subject. The evaluator compares those saved events with the live snapshot by channel and ID, preserving their complete values. This permits additions in the same second across feedback surfaces. Missing evidence or changed events blocks the plan.

The CLI verifies approval authority using the repository owner identity and the collaborator permission boundary in REQ-WF-008. Unknown permission fails closed. Active unresolved threads require matching comment identities and block when they contain a verified participant or explicitly authenticated external reviewer. Feedback from verified nonparticipants is excluded from the snapshot and blocking decisions. External review includes the explicitly authenticated reviewer even when that reviewer has read-only repository access. Verified participants' current change requests remain blocking.

External-reviewer mode retains the complete formal-review snapshot. Historical snapshots remain immutable and reconfirmation compares their exact events with current feedback.

The shared User Review carrier reader verifies publisher permission before parsing reserved records. It excludes verified nonparticipants and applies direct/list/direct identity checks to eligible records for approval, rework and recovery. Eligible collaborators cannot publish owner decisions. Unknown permission and malformed eligible records fail closed, including truncated JSON or duplicate keys containing Unicode-escaped reserved markers.

Feedback collection records the verified participant events. Subsequent reads preserve that historical snapshot and merge it with the newly verified events. A later permission downgrade cannot remove an already recorded event from the approval baseline. Reconfirmation checks every event bound by the prior approval and requires new feedback from a current participant. Older snapshots without historical permission evidence remain subject to the same conservative preservation rule.

The V3 setup merge scope is derived from the live marked Activation Issue and same-repository setup PR. The existing PR_MERGE owner-decision route binds the PR content and base, rechecks required checks and the selected review, and verifies the owner merge readback. It does not require a prior consumer Activation record for this bootstrap operation.

<a id="issue-101-process-guards-design"></a>
<a id="process-guards-design"></a>
## 15 Process guards design

| Requirement | Design | Verification |
|---|---|---|
| [REQ-GRD-001](../specs/runtime-spec.md#req-grd-001) | [DES-GRD-001](#des-grd-001) | `ORA-GRD-001`; `TST-GRD-001` |
| [REQ-GRD-002](../specs/runtime-spec.md#req-grd-002) | [DES-GRD-002](#des-grd-002) | `ORA-GRD-002`; `TST-GRD-002` |
| [REQ-GRD-003](../specs/runtime-spec.md#req-grd-003) | [DES-GRD-003](#des-grd-003) | `ORA-GRD-003`; `TST-GRD-003` |
| [REQ-GRD-004](../specs/runtime-spec.md#req-grd-004) | [DES-GRD-004](#des-grd-004) | `ORA-GRD-004`; `TST-GRD-004` |
| [REQ-GRD-005](../specs/runtime-spec.md#req-grd-005) | [DES-GRD-005](#des-grd-005) | `ORA-GRD-005`; `TST-GRD-005` |
| [REQ-GRD-006](../specs/runtime-spec.md#req-grd-006) | [DES-GRD-006](#des-grd-006) | `ORA-GRD-006`; `TST-GRD-006` |
| [REQ-GRD-007](../specs/runtime-spec.md#req-grd-007) | [DES-GRD-007](#des-grd-007) | `ORA-GRD-007`; `TST-GRD-007` |
| [REQ-GRD-008](../specs/runtime-spec.md#req-grd-008) | [DES-GRD-008](#des-grd-008) | `ORA-GRD-008`; `TST-GRD-008` |

<a id="des-grd-001"></a>
<a id="des-grd-001-recorded-approval-order"></a>
### 15.1 DES-GRD-001 Recorded approval order

`approval_order.py` owns the local records below `.p_ases/state/approval-order/`: one registration and one approval per plan, and one state file per session. Files are replaced atomically and carry their own digest. A file that does not verify is treated as missing for an approval and as an error for the operator.

The hook entry point reads one JSON object from standard input. It finds the checkout from the working directory of the event and returns without a write when no plan is registered there. `Stop` searches the answer for the stored request text and sets the presented plan of the session or clears it. `UserPromptSubmit` always clears it, and first writes the approval when the message matches. This order makes an approval possible only directly after a presentation. An open question dialog is stored separately and is not cleared by a message ([DES-APR-004](#des-apr-004)).

A hook failure ends with a non-blocking error, so a message is never lost and no approval appears.

`write_authorization_plan` in `owner_authorization.py` remains a plain writer. The CLI registers the plan after it. `authorize_operator_reported_plan` requires an approval check from its caller and calls it before the first GitHub access, so no caller can reach the write without a decision about the order. `capture_direct_chat_confirmation` and the hook share one phrase set. `cli.py` adds the request to the plan output, adds the terminal command, and requires the owner decision before an approved ADC is published.

- Implementation modules for REQ-GRD-001: `runtime/p_ases/approval_order.py`; `runtime/p_ases/owner_authorization.py`; `runtime/p_ases/cli.py`.

<a id="des-grd-002"></a>
<a id="des-grd-002-scope-snapshot-and-git-hooks"></a>
### 15.2 DES-GRD-002 Scope snapshot and Git hooks

`adc_preflight.py` resolves the approved scope into one value and applies it with one function. The final audit and the local check both use this function. `commit_guard.py` stores the resolved value with the ADC identity, the binding digest, and digests of the local identity files. The offline check compares these files with the stored digests and then applies the shared function to the paths from Git.

A planned scope record that is not finalized yet counts as part of the snapshot, because its commit must be possible. The final audit still requires the finalized record.

For a new plan, `implementation_scope.py` builds an example of the best possible evidence commit. Planned edits contain every link and module line that they could supply, and all other files keep their basis content. The validation function of `finalize` then checks this example. When a trace row must link an unchanged document, each different kind of anchor in that document is tried. The anchors are compared by the module lists that `adc_preflight.module_declarations` reads, which is also the function of the check, so a list on the line after its label counts.

If no example passes, no real commit can pass. For planned files under `dist/`, the generator of the basis runs in temporary copies of the basis, and the worktree does not change. In the first run, each planned input has its own number of added first lines and one added last line. A generated file that gets exactly these lines is a copy of that input and must be in the plan. A run with an example text for each planned new file finds the copies of new files.

Before a plan with new files is refused, one further run for each old file with a missing copy removes this file and puts the same text into the new files of the same type. A copy that stays belongs to a file that can move, and it is not required. When the copy does not stay, or the generator cannot run without the old file, the copy is required. An edited input without a copy can be a list of places, so the plan then decides where a file moves, and no missing copy of an old file is reported. Another run that fails decides nothing.

An example cannot prove that no edit changes a planned generated file, so `prepare` does not refuse such a file. This rule belongs to `prepare` only. Reading the history keeps its former rule, so valid earlier chains stay valid.

The Git hook is a short shell file that starts the module with an isolated Python interpreter. It holds the paths of the interpreter and the runtime. The push hook reads the ref lines from Git and checks each pushed commit of a bound branch. Deleted refs and tags are ignored.

- Implementation modules for REQ-GRD-002: `runtime/p_ases/commit_guard.py`; `runtime/p_ases/adc_preflight.py`; `runtime/p_ases/implementation_scope.py`; `runtime/p_ases/cli.py`.

<a id="des-grd-003"></a>
<a id="des-grd-003-early-merge-and-acceptance-checks"></a>
### 15.3 DES-GRD-003 Early merge and Acceptance checks

`cli.py` calls `ordinary_merge_details` without Final Delivery digests during Readiness, inside the existing final reads. `delivery.py` receives the outcome and refuses PASS when an auto-close pull request of an ordinary Issue has no successful merge check. An omitted check is a blocker, so a future caller cannot forget it.

The Acceptance input is filled from `read_evidence_set`, which already verifies every record of the exact subject. The selection rule for the newest record equals the rule in Verification.

- Implementation modules for REQ-GRD-003: `runtime/p_ases/delivery.py`; `runtime/p_ases/cli.py`; `runtime/p_ases/owner_authorization.py`.

<a id="des-grd-004"></a>
<a id="des-grd-004-list-of-missing-conditions"></a>
### 15.4 DES-GRD-004 List of missing conditions

`next_action.py` evaluates an ordered list of conditions. Each condition is one function that returns its status, its reason, and its next step. The functions call existing readers and never a gate that writes. An exception in one function gives `UNKNOWN` for that condition only. All GitHub reads share one read pass with a GET-only client. `cli.py` supplies the readers that it owns.

Verification, Acceptance, Self-Audit, and Readiness records have a `status`. Independent Review records have a `verdict` instead, so that condition evaluates the record itself and does not use the shared `status` check. It requires the V3 type, as Readiness does. The reader already rejects a V3 record that has the verdict `PASS` and an unresolved blocking finding, so the condition does not repeat this check. The complete check of the review units stays in Readiness. The list also does not compare the Verification Plan digest of any result; Readiness compares the complete subject.

A record is normally read only when its bytes name the current HEAD. A record without the HEAD is also read when its folder belongs to the current HEAD, because one folder holds the records of one exact subject. The name of the folder shows this for every saved Plan, and another record in the folder shows it without a Plan file. Thus a cut record is refused, and an older record cannot decide in its place. A cut or unreadable file in a folder of another HEAD has no effect.

When neither the name nor a record shows the HEAD of its folder, the newest result decides only when its own Plan file exists. Two newest records with equal file times and different results or Plans give `UNKNOWN`, because the file name does not show which one is newer. The same rule applies to the User Review results and to the records that `auto` and `--from-records` find. Each folder is read once, so the reads grow with the number of files.

- Implementation modules for REQ-GRD-004: `runtime/p_ases/next_action.py`; `runtime/p_ases/cli.py`.

<a id="des-grd-005"></a>
<a id="des-grd-005-no-comment-edits-during-user-review"></a>
### 15.5 DES-GRD-005 No comment edits during User Review

`user_review.py` holds the text of the notice, because it owns the rule that refuses an edited comment. `cli.py` adds the text as `comment_notice` to the output of `user-review start` after the evaluation succeeds. When a start stops, `cli.py` computes the session path from the local Readiness file and looks for the session. The place where the start stopped does not matter: the handler of the command and the last handler of the CLI use the same function.

The handler of the command, also for the rework and recovery options, catches every exception, because a damaged local record can raise any type. It names an unexpected type in the reason. The last handler of the CLI also catches the types that a damaged record raises in the other commands, and both handlers use the same text. When the command stopped before it knew the repository, the Readiness file names it.

`read_readiness` in `delivery.py` and the session and snapshot readers in `user_review.py` report a damaged file, also one with a value of a wrong type or with too many nested levels, as their own error type. A Readiness file that cannot be read, or that belongs to another repository, Issue, pull request, or HEAD, counts as no session. This step reads no GitHub data. Without a session, the blocked output has no notice. The saved result, the feedback snapshot, and their digests do not contain the field.

`next_action.py` puts the same text in the `next_step` of the missing session, and in the `reason` of the pending User Review and the open merge. The names, the order, and the fields of the conditions stay the same. The Skills give the procedure in their own words, because an agent reads them before it runs a command.

- Implementation modules for REQ-GRD-005: `runtime/p_ases/user_review.py`; `runtime/p_ases/next_action.py`; `runtime/p_ases/cli.py`; `runtime/p_ases/delivery.py`.

<a id="des-grd-006"></a>
<a id="des-grd-006-traceability-in-the-contract-before-approval"></a>
### 15.6 DES-GRD-006 Traceability in the contract before approval

`phase_evidence.py` owns the parser of the Artifact impact and the rule that `ready` needs the traceability matrix. One function decides whether a set of test documents satisfies the rule. The `ready` gate calls it with the documents of the contract and its scope records. A second function applies the parser and the same rule to a contract that is not approved yet.

`adc_preflight.py` calls the second function in `candidate_preflight`. The import is local to the function, because `phase_evidence.py` already imports from `adc_preflight.py` in the same way. A problem becomes a blocker. A declared skip of Testing becomes an entry in the `notices` list of the report. The list is empty for other contracts and is part of the report digest, so a plan and its publication must see the same notices.

The approval plan, the check before its write, and an approved publication already call `candidate_preflight`. No caller needs a second check. `cli.py` prints the notices to the standard error output when it creates a plan.

- Implementation modules for REQ-GRD-006: `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/adc_preflight.py`; `runtime/p_ases/cli.py`.

<a id="des-grd-007"></a>
<a id="des-grd-007-no-fixable-problem-is-left-behind"></a>
### 15.7 DES-GRD-007 No fixable problem is left behind

`audits.py` holds the text that introduces a reason and the function that finds unresolved findings without one. It reads the description line by line, so its time grows with the length only. A line that starts with the text, after optional spaces, tabs, and list or quotation marks, gives a reason when a letter or a digit follows on the same line. Placeholders in angle brackets are removed first, but a link in angle brackets stays. The function looks at all severities.

`audit independent` in `cli.py` calls the function for the verdict `PASS`. It calls it after the existing checks and before the first write, so the existing errors and their order stay the same, and a refused result leaves no file. The function that reads a saved review and the Readiness evaluation do not call it, because an older record has no reason and must stay readable.

A result with another verdict is recorded without this check. Its findings are fixed next, and the same reviewer reviews the new HEAD.

- Implementation modules for REQ-GRD-007: `runtime/p_ases/audits.py`; `runtime/p_ases/cli.py`.

<a id="des-grd-008"></a>
<a id="des-grd-008-one-reviewer-for-all-reviews-of-an-issue"></a>
### 15.8 DES-GRD-008 One reviewer for all reviews of an Issue

The Skills hold the procedure, because only the host starts a subagent and sends it messages. The `independent-review` Skill describes how the same subagent continues and when another one starts. The other Skills and the host READMEs name the rule in one sentence.

`next_action.py` names the same reviewer in the step for the Independent Review. It adds no condition and no read. `audits.py` and `cli.py` already accept the same `context_id` for several HEADs, because each record is bound to its own subject.

- Implementation modules for REQ-GRD-008: `runtime/p_ases/next_action.py`.

<a id="issue-111-test-evidence-design"></a>
<a id="test-evidence-design"></a>
## 16 Test evidence design

| Requirement | Design | Verification |
|---|---|---|
| [REQ-TEV-001](../specs/runtime-spec.md#req-tev-001) | [DES-TEV-001](#des-tev-001) | `ORA-TEV-001`; `TST-TEV-001` |
| [REQ-TEV-002](../specs/runtime-spec.md#req-tev-002) | [DES-TEV-002](#des-tev-002) | `ORA-TEV-002`; `TST-TEV-002` |
| [REQ-TEV-003](../specs/runtime-spec.md#req-tev-003) | [DES-TEV-003](#des-tev-003) | `ORA-TEV-003`; `TST-TEV-003` |
| [REQ-TEV-004](../specs/runtime-spec.md#req-tev-004) | [DES-TEV-004](#des-tev-004) | `ORA-TEV-004`; `TST-TEV-004` |

<a id="des-tev-001"></a>
<a id="des-tev-001-test-map"></a>
### 16.1 DES-TEV-001 Test map

`test_evidence.py` parses the map, compares it with the Plan, and lists the states. It reads no file. `cli.py` reads the map and the matrix from their fixed paths, and both are frozen in the Plan. The links of the matrix decide which test items a requirement needs. The Plan accepts the optional source kind `test_map`, so the existing source check binds the map to the Plan digest and detects every later change.

The map is a separate JSON file, because the matrix is a Markdown table for people and its cells already hold several links. `tools/validate_pases_traceability.py` compares the map with the matrix and reads the names of the test functions from the source, without running it.

- Implementation modules for REQ-TEV-001: `runtime/p_ases/test_evidence.py`; `runtime/p_ases/verification_plan.py`; `runtime/p_ases/cli.py`.

<a id="des-tev-002"></a>
<a id="des-tev-002-results-of-one-test-run"></a>
### 16.2 DES-TEV-002 Results of one test run

The evidence record has the field `output_sha256`. For the type `test_results`, this is the digest of the results file. The record format does not change, and the Verification result binds the file through the evidence digest. The file is stored as `.p_ases/test-results/<Issue>/<digest>.json`.

`tools/run_tests.py` starts one process for each group of at most 24 tests. Few test files hold most of the time, so one process for each file would wait for the longest file. Each process starts Python and imports the runtime again. With groups of eight tests, this was about a third of the work, and groups of 24 tests needed about 9 percent less processor time in one measurement. The distribution tests build files in the checkout and run alone at the end. The same tool runs in CI: one process for all tests took ten minutes on Windows, which was almost the whole time of CI.

The package install of CI leaves the folder `runtime/p_ases.egg-info`, so Git ignores it. The limit of six processes also applies to a given `--jobs`. The tool reads the commit and the state of the checkout through `git.py`.

- Implementation modules for REQ-TEV-002: `runtime/p_ases/test_evidence.py`; `runtime/p_ases/cli.py`.

<a id="des-tev-003"></a>
<a id="des-tev-003-a-requirement-passes-only-with-its-own-tests"></a>
### 16.3 DES-TEV-003 A requirement passes only with its own tests

`evaluate_evidence` selects the newest evidence as before. When that evidence has the type `test_results`, it also judges the mapped tests, for every outcome, so the reasons name the tests. The outcome of the record still counts, so this can only add reasons. `verification collect` uses the same function and refuses a `PASS` that the file does not support. `evaluate_evidence` checks the stored bytes again, so a record that was written in another way gives no `PASS`.

- Implementation modules for REQ-TEV-003: `runtime/p_ases/test_evidence.py`; `runtime/p_ases/verification.py`; `runtime/p_ases/cli.py`.

<a id="des-tev-004"></a>
<a id="des-tev-004-requirements-of-a-test-specification"></a>
### 16.4 DES-TEV-004 Requirements of a test specification

Most test specifications use the IDs of Oracles and test items in their headings and leave the requirement links to the matrix. The runtime therefore reads the links that the Plan already freezes, and the documents need no second list of requirements that can become different.

`cli.py` collects the required set as before. It reads the matrix only when no test specification declares a requirement, so a repository that declares them sees no change. `test_evidence.py` finds the test items in the headings outside code blocks and comments, and reuses the reader of the matrix links. The result only answers whether a test specification covers a required requirement; it is never added to the required set. `_load_plan` uses the same function, so a saved Plan is judged by the same rule.

- Implementation modules for REQ-TEV-004: `runtime/p_ases/test_evidence.py`; `runtime/p_ases/cli.py`.

<a id="issue-113-output-of-the-reviewer-design"></a>
<a id="output-of-the-reviewer-design"></a>
## 17 Output of the reviewer design

| Requirement | Design | Verification |
|---|---|---|
| [REQ-RVO-001](../specs/runtime-spec.md#req-rvo-001) | [DES-RVO-001](#des-rvo-001) | `ORA-RVO-001`; `TST-RVO-001` |
| [REQ-RVO-002](../specs/runtime-spec.md#req-rvo-002) | [DES-RVO-002](#des-rvo-002) | `ORA-RVO-002`; `TST-RVO-002` |
| [REQ-RVO-003](../specs/runtime-spec.md#req-rvo-003) | [DES-RVO-003](#des-rvo-003) | `ORA-RVO-003`; `TST-RVO-003` |

<a id="des-rvo-001"></a>
<a id="des-rvo-001-the-reviewer-writes-the-output"></a>
### 17.1 DES-RVO-001 The reviewer writes the output

The existing input format already contains everything that the reviewer decides, so it stays. The missing part was a way to start it without the implementation agent: the subject digests and the item IDs are long, and agents copied them by script. `cli.py` writes the form from the same function that later checks the result. Empty values make an unfinished form invalid without a new state.

The rule for test results stands in the function that reads the output for both commands, so a wrong record is neither published nor saved. It looks at the schema in the file and not at the file name. A file that cannot be read as JSON is recognized by its field names. A failed item may name a failed run, because this run is its reason.

- Implementation modules for REQ-RVO-001: `runtime/p_ases/cli.py`.

<a id="des-rvo-002"></a>
<a id="des-rvo-002-the-record-belongs-to-the-unchanged-output"></a>
### 17.2 DES-RVO-002 The record belongs to the unchanged output

`cli.py` reads the file once and uses these bytes for the digest, the checks, and the saved copy. One function reads and checks the output for both commands, so a published result has passed the checks of the record. The only exception is the check for unresolved findings without a reason, which belongs to the record. `audits.py` renders the comment from the checked review. It has no access to GitHub. The same output always gives the same comment, so the comparison needs no parser for the visible text, and it also finds a change of the visible text.

The first line carries the two digests, and only this line is parsed. A search over the line starts finds a moved first line, and such a comment counts as unreadable. Reviewer text stands in a code block whose fence is longer than every run of backticks in the text. It therefore cannot mention an account or change the layout.

The existing function for evidence comments searches for an equal comment of any author and any age. This is wrong here: a copy of an outsider must not count, and an unreadable newest comment needs a new one. The publication therefore decides from the newest results of members, posts at most once, and reads the comments again. This also finds a comment whose answer from GitHub was lost. Each command reads the pull request once more, and the record also reads its comments. All requests use the existing functions of `github.py`.

- Implementation modules for REQ-RVO-002: `runtime/p_ases/audits.py`; `runtime/p_ases/cli.py`; `runtime/p_ases/next_action.py`.

<a id="des-rvo-003"></a>
<a id="des-rvo-003-the-result-names-the-limits-of-its-origin"></a>
### 17.3 DES-RVO-003 The result names the limits of its origin

`audits.py` makes the list of limits from the identifiers of the record. The digest and the comparison are no input of this function or of the confidence. The record already contains the digest of the output as `context_artifact_sha256`, so its format does not change.

A signature or a separate account could show the author. Both need credentials that the host must give to the reviewer only, so they are not part of this work.

- Implementation modules for REQ-RVO-003: `runtime/p_ases/audits.py`; `runtime/p_ases/cli.py`.

<a id="identifiers-from-records-design"></a>
## 18 Identifiers from records design

| Requirement | Design | Verification |
|---|---|---|
| [REQ-AID-001](../specs/runtime-spec.md#req-aid-001) | [DES-AID-001](#des-aid-001) | `ORA-AID-001`; `TST-AID-001` |
| [REQ-AID-002](../specs/runtime-spec.md#req-aid-002) | [DES-AID-002](#des-aid-002) | `ORA-AID-002`; `TST-AID-002` |
| [REQ-AID-003](../specs/runtime-spec.md#req-aid-003) | [DES-AID-003](#des-aid-003) | `ORA-AID-003`; `TST-AID-003` |
| [REQ-AID-004](../specs/runtime-spec.md#req-aid-004) | [DES-AID-004](#des-aid-004) | `ORA-AID-004`; `TST-AID-004` |

<a id="des-aid-001"></a>
<a id="des-aid-001-a-command-reads-the-identifiers-from-the-records"></a>
### 18.1 DES-AID-001 A command reads the identifiers from the records

`record_refs.py` finds values and has no other task. It has no access to GitHub or Git of its own: the CLI gives it the existing readers and a client that can only read. The command line is expanded before it is parsed, so each command still has its usual arguments, and no gate knows the word `auto`. One table names the arguments of each command. After the search, the command runs as if the values had been written. This keeps one path for both forms and keeps all later readbacks, which also find a change between the search and the use.

The pull request number comes from the PRBinding, so one request reads the pull request. A search by branch would need another one. `delivery finalize` needs only the number, and after the merge nothing can prove again that a main integration is current. It therefore reads the number directly from the saved PRBindings, which all name the same pull request. The search also reads the approved contract, which each command reads again for its own check. The Plan is chosen by the bytes of its sources and not by its time, because an older Plan can be the correct one again after a revert.

`newest_record` of `next_action.py` already finds the newest result for the exact HEAD and stops at a damaged one, so both use it. "Newest" is the time of the file. Results have the name of their content, so saving an equal result again left the old time. Each way in which the CLI saves a result now renews the time, which needs no change of the record format.

An expanded argument is a marker that no command line can contain. A path with the name `auto` therefore never looks like a value to find.

One shared object for all identifiers was rejected. It would be a second copy of values that the records already own.

- Implementation modules for REQ-AID-001: `runtime/p_ases/record_refs.py`; `runtime/p_ases/cli.py`; `runtime/p_ases/phase_evidence.py`; `runtime/p_ases/implementation_scope.py`.

<a id="des-aid-002"></a>
<a id="des-aid-002-a-difference-stops-and-names-its-cause"></a>
### 18.2 DES-AID-002 A difference stops and names its cause

Each comparison has an expected value, an observed value, and a source, so the error can name all three. A read that failed is separated from a record that is absent, because only the second one has a known next step. The readers wrap an error in their own type, so the search looks for the first error behind it. Two matching Plans stop the search: they can contain different tests, and the newest one is not always the intended one.

For a commit, the values of the approved plan are the expected ones, and the current values are only compared with them. This comparison comes before the comparison of the records with each other. Otherwise a new HEAD would look like an old record that `pr ensure` can correct. The digests in the approved plan then protect the files. The search therefore cannot move an approval to a new subject.

- Implementation modules for REQ-AID-002: `runtime/p_ases/record_refs.py`; `runtime/p_ases/cli.py`.

<a id="des-aid-003"></a>
<a id="des-aid-003-the-runtime-calculates-digests-and-forms"></a>
### 18.3 DES-AID-003 The runtime calculates digests and forms

The runtime reads the same files for its checks, so it can calculate the digests without a new trust. A missing field is filled, but a wrong one is never corrected, because a wrong digest can show that a file changed.

`audit fill-digests` is a separate command, so `audit independent` still receives the unchanged output of the reviewer. It checks every reference before it writes, and it replaces the file in one step. The saved formats need no new version.

- Implementation modules for REQ-AID-003: `runtime/p_ases/cli.py`.

<a id="des-aid-004"></a>
<a id="des-aid-004-the-instructions-need-no-copied-identifier"></a>
### 18.4 DES-AID-004 The instructions need no copied identifier

`next_action.py` prints the short forms, and the Skills show the same forms. `commit_guard.py` shows the rebind command with `--base-sha auto`, which keeps the bound base. The rule and its exceptions stand in the specification, and the lifecycle standard contains one short rule with a link to the independent-review Skill.

- Implementation modules for REQ-AID-004: `runtime/p_ases/next_action.py`; `runtime/p_ases/commit_guard.py`.

<a id="one-command-from-the-plan-to-readiness-design"></a>
## 19 One command from the Plan to Readiness design

| Requirement | Design | Verification |
|---|---|---|
| [REQ-RUN-001](../specs/runtime-spec.md#req-run-001) | [DES-RUN-001](#des-run-001) | `ORA-RUN-001`; `TST-RUN-001` |
| [REQ-RUN-002](../specs/runtime-spec.md#req-run-002) | [DES-RUN-002](#des-run-002) | `ORA-RUN-002`; `TST-RUN-002` |
| [REQ-RUN-003](../specs/runtime-spec.md#req-run-003) | [DES-RUN-003](#des-run-003) | `ORA-RUN-003`; `TST-RUN-003` |
| [REQ-RUN-004](../specs/runtime-spec.md#req-run-004) | [DES-RUN-004](#des-run-004) | `ORA-RUN-004`; `TST-RUN-004` |

<a id="des-run-001"></a>
<a id="des-run-001-the-plan-input-comes-from-the-traceability-matrix"></a>
### 19.1 DES-RUN-001 The Plan input comes from the traceability matrix

`plan_form.py` turns matrix rows into Plan entries and reads no GitHub state and no project file itself: the CLI gives it the readers. It only searches the `PATH` for a program.

The form is a separate file, and `delivery run` does not make it silently. The Plan decides what is tested, so its author must be able to read and change it before it is frozen. The commands come from options and not from a new project setting, because the evidence for Acceptance differs between Issues.

`--check-tests` needs no new field in a Plan or a record. Its entry stands next to the `test_results` entry of the same test item, and the existing rule for mapped tests proves the named ones. A test name that the map does not contain would have no such proof, so it is refused. Both entries have the same command and environment, so `delivery run` starts it once.

- Implementation modules for REQ-RUN-001: `runtime/p_ases/plan_form.py`; `runtime/p_ases/cli.py`.

<a id="des-run-002"></a>
<a id="des-run-002-one-command-runs-the-mechanical-steps"></a>
### 19.2 DES-RUN-002 One command runs the mechanical steps

`delivery_run.py` contains the order of the steps and the rule for usable evidence. `cli.py` gives it the functions of the separate commands and reads the JSON result that each one prints. There is no second calculation of a result, so the two ways cannot differ. Each function also keeps its readbacks before and after a write. The check of the request for the owner comes directly after the state, before a planned command can start ([DES-APR-005](#des-apr-005)).

Two functions got an addition. The gate of `verification final` can leave out a result that is not `PASS`, and the input of Acceptance can get its digest as its name. Two different inputs therefore never meet in one file. `verification collect` and the run share the function that checks and saves one observation. The run reads the pull request once before and once after all records of one command, and not once for each record. It drops earlier read values first, because a command can run for minutes and an unrelated comment can arrive.

Planned commands run through `process.py`, without a shell, with a time limit and a limit for the output. They run one after another. The Plan does not state that two commands are independent, and a test suite already uses several processors.

The runtime cannot know whether the machine is the environment of an entry. `--environment` keeps this statement with the agent, as in an observation that an agent writes.

- Implementation modules for REQ-RUN-002: `runtime/p_ases/delivery_run.py`; `runtime/p_ases/cli.py`.

<a id="des-run-003"></a>
<a id="des-run-003-the-command-stops-for-another-role-and-continues-later"></a>
### 19.3 DES-RUN-003 The command stops for another role and continues later

A file with the progress was rejected. It would be a second source next to the records, and a stop between two writes could leave it wrong. Every record already names its exact subject, so the next step follows from the records.

A wrong approval summary is `NEEDED` and not `BLOCKED`. Its correction changes no file of the work, and `BLOCKED` would name `issue verification-rework` in the phase `verification`.

Only the evidence, the self-audit, and the review are reused, because their work is slow or belongs to another role. The gates are calculated again: this is cheap, finds a changed check, and repairs an old result without a special case. The time of a form is compared with the newest saved result and not only with a passing one. Publication was already safe to repeat, because it searches for the equal comment first.

The Independent Review does not wait for the required checks in the runtime. The lifecycle standard gives the order of the work.

The folder in `.p_ases/runs/` has the digest of the subject as its name. A new HEAD therefore gets new forms. `process.py` now ends its command when the caller is interrupted: it first sends the soft signal to the group, waits for one second, and then forces the end. A termination request and a closed terminal count as an interruption. A forced kill of the process cannot be handled.

- Implementation modules for REQ-RUN-003: `runtime/p_ases/delivery_run.py`; `runtime/p_ases/process.py`; `runtime/p_ases/next_action.py`; `runtime/p_ases/cli.py`.

<a id="des-run-004"></a>
<a id="des-run-004-the-actions-are-visible-before-and-after-the-run"></a>
### 19.4 DES-RUN-004 The actions are visible before and after the run

The preview follows the same path as the run, and each step stops before its action. It cannot know a result that does not exist yet, so it states the condition. The seconds and the requests come from the existing command diagnostics.

- Implementation modules for REQ-RUN-004: `runtime/p_ases/delivery_run.py`; `runtime/p_ases/cli.py`.

<a id="issue-130-approval-requests"></a>
<a id="approval-requests"></a>
## 20 Approval requests

| Requirement | Design | Test |
|---|---|---|
| [REQ-APR-001](../specs/runtime-spec.md#req-apr-001) | [DES-APR-001](#des-apr-001) | `ORA-APR-001`; `TST-APR-001` |
| [REQ-APR-002](../specs/runtime-spec.md#req-apr-002) | [DES-APR-002](#des-apr-002) | `ORA-APR-002`; `TST-APR-002` |
| [REQ-APR-003](../specs/runtime-spec.md#req-apr-003) | [DES-APR-003](#des-apr-003) | `ORA-APR-003`; `TST-APR-003` |
| [REQ-APR-004](../specs/runtime-spec.md#req-apr-004) | [DES-APR-004](#des-apr-004) | `ORA-APR-004`; `TST-APR-004` |
| [REQ-APR-005](../specs/runtime-spec.md#req-apr-005) | [DES-APR-005](#des-apr-005) | `ORA-APR-005`; `TST-APR-005` |

<a id="des-apr-001"></a>
<a id="des-apr-001-the-owner-can-read-the-request"></a>
### 20.1 DES-APR-001 The owner can read the request

`approval_request.py` reads the summary and writes the text. It reads no file and no GitHub data, so the same facts always give the same text. `cli.py` collects the facts through the existing record search. The author writes the summary, because the runtime cannot say in plain words what a change means. The Independent Review and the owner see the same section. The runtime writes every result, because an author could state a pass that no record has. [DES-APR-005](#des-apr-005) describes the length of the text.

The earlier rule searched an answer for two SHAs. The registration now stores the request text, and the rule searches for this text. This binds the reply to what the owner read, which two SHAs did not do. A new plan for the same Issue and operation ends the older one. Two plans can have equal facts, for example after a new commit with the same summary. The number of the request keeps their texts different, and the registration refuses an equal text. An old text therefore never approves a newer plan.

- Implementation modules for REQ-APR-001: `runtime/p_ases/approval_request.py`; `runtime/p_ases/approval_order.py`; `runtime/p_ases/cli.py`.

<a id="des-apr-002"></a>
<a id="des-apr-002-the-owner-can-open-the-complete-contract"></a>
### 20.2 DES-APR-002 The owner can open the complete contract

A draft publication was rejected, because it sets a pointer and the first approval requires that none exists. A file in the repository was rejected by the owner. A comment on the Issue needs no new permission and opens on a phone. `owner-authorize-plan` stays read-only, so the write is a command of its own. The comment has no `PASES_` marker, because the phase check reads a comment with such a marker as a record of started work, and no carrier reader finds the comment. `adc propose` checks the length before the write ([DES-APR-005](#des-apr-005)).

- Implementation modules for REQ-APR-002: `runtime/p_ases/adc.py`; `runtime/p_ases/owner_authorization.py`; `runtime/p_ases/cli.py`.

<a id="des-apr-003"></a>
<a id="des-apr-003-the-approval-of-user-review-permits-its-merge"></a>
### 20.3 DES-APR-003 The approval of User Review permits its merge

`merge_scope_sha256` is the digest of `ordinary_merge_details` without the values of Final Delivery, which do not exist before the approval. The User Review plan carries it, so the plan SHA and the approval scope cover it. An older plan has no such value and permits no merge. `require_recorded_approval` first checks the merge plan itself, so a rejected or replaced plan stops. When the plan has no approval of its own, the function looks for an approved User Review plan with the same value.

Both paths use one function that verifies an approval, so a damaged record counts as none and the merge can still get its own approval. A rejection reads the approvals of the session, because one session can hold more than one unused approval. The writer and the merge function do not change, so every gate, the decision record, and the single merge attempt stay. `delivery next` reads the same local record to say whether an approval is needed.

- Implementation modules for REQ-APR-003: `runtime/p_ases/approval_order.py`; `runtime/p_ases/owner_authorization.py`; `runtime/p_ases/next_action.py`; `runtime/p_ases/cli.py`.

<a id="des-apr-004"></a>
<a id="des-apr-004-the-owner-answers-with-a-button"></a>
### 20.4 DES-APR-004 The owner answers with a button

Two other ways were examined. The reply button of the desktop app sends its text as a message, so the earlier rule accepts it. But it belongs to one app and is not always visible on a phone. A request in the chat with a short dialog below it was rejected, because the hook cannot prove that the owner saw the chat text before the answer. The dialog therefore holds the complete text. A measurement on Claude Code showed this order: `PreToolUse` with the input of the agent, then the dialog, then `PostToolUse` with the same `tool_use_id` and the selected answer.

An answer that the agent wrote in advance is visible in `PreToolUse`, so the dialog is refused there.

`approval_question` builds the input, and `_same_question` compares a dialog with it. `record_question` stores the plan, a digest of the `tool_use_id`, and the time in the session record under `asked`. `record_selection` takes this entry only for the same identifier. It looks for a rejection first and without reading the plan, so a damaged or changed plan cannot hide it. For an approval it checks the text again and accepts no other field with a value, because the host can return a free answer of the owner next to the selected button.

It reads both the input and the result of the tool, because the host returns the answer in both. A rejection in a dialog that is not the recorded one is found through its complete text. A selected approval without a record returns a reason as additional context, so the agent does not run the command. A damaged record gives the same reason, and the error also goes to standard error. The reply and the dialog share `_decide`, so a rejection withdraws the same approvals on both ways and also ends an open dialog. The approval record names its channel `host_question`.

The session record has a new schema, and a session record of the older schema counts as empty, so an open request is shown again. Approval records keep their schema.

The Claude hook file passes `dialog` to the hook program. Only then `Stop` asks for the dialog, because another host could not open it. `Stop` holds an answer back and sets `held` in the session record. The flag of the host for a continued answer is not used here, because it can stay set after the owner answered a dialog. A dialog with an answer and a message clear `held`. `PreToolUse` does not clear it, because a dialog can fail without the owner, and then the agent and the hook could repeat without end.

The answer after the hold may be text, so a session without the tool can still get an approval.

`delivery next` names `approval_question` in each step that needs an approval: the contract, User Review, and the merge.

- Implementation modules for REQ-APR-004: `runtime/p_ases/approval_order.py`; `runtime/p_ases/approval_request.py`; `runtime/p_ases/next_action.py`; `runtime/p_ases/cli.py`.

<a id="des-apr-005"></a>
<a id="des-apr-005-a-wrong-or-long-summary-is-reported-early"></a>
### 20.5 DES-APR-005 A wrong or long summary is reported early

`approval_request.py` writes the longest possible request with the same functions as the real one, and counts it. A separate estimate could become different from the real text. The early check reads the text on GitHub and not the local file, because the request uses the text on GitHub.

`pr ensure` reports a wrong summary and does not stop before it creates the pull request. A project in `external_reviewer` mode needs no summary, and one rule for a new and an existing pull request is enough.

`adc_preflight.py` adds the result for the summary to the report of the command and calculates the digest of the report again. The preflight inside the owner plan does not have this addition. A plan for `ADC_POINTER_REPAIR` can name an older contract without a summary, and a plan that already exists must still be usable. The plan binds the digest of its own report, so its check does not change. The preflight still reads no GitHub data, and therefore it gives the space that is left for the title.

A cut in the description of a finding was rejected, because it can change the meaning. A link to the comment of the review was rejected too, because this comment is optional.

- Implementation modules for REQ-APR-005: `runtime/p_ases/approval_request.py`; `runtime/p_ases/adc_preflight.py`; `runtime/p_ases/delivery_run.py`; `runtime/p_ases/cli.py`.
