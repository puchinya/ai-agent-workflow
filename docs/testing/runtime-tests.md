<!-- agent-doc-type: test-specification -->
<!-- agent-doc-schema: 2 -->
# Runtime and CLI Test Specification

- Status: Approved
- Owning specification: ../specs/

The CLI cases use the current P-ASES commands. A case for old records or for an internal function that no command calls is a regression condition. It gives no compatibility promise for a public command.

<!-- contents:start -->
**Contents**
- [1 Test purpose](#1-test-purpose)
- [2 Test conditions and oracles](#2-test-conditions-and-oracles)
  - [2.1 TST-RT-001 Project profile validation](#21-tst-rt-001-project-profile-validation)
    - [2.1.1 ORA-RT-001 Expected result](#211-ora-rt-001-expected-result)
  - [2.2 TST-RT-002 Context routing](#22-tst-rt-002-context-routing)
    - [2.2.1 ORA-RT-002 Expected result](#221-ora-rt-002-expected-result)
  - [2.3 TST-RT-003 Document owner validation](#23-tst-rt-003-document-owner-validation)
    - [2.3.1 ORA-RT-003 Expected result](#231-ora-rt-003-expected-result)
  - [2.4 TST-RT-004 Feature branch base selection](#24-tst-rt-004-feature-branch-base-selection)
    - [2.4.1 ORA-RT-004 Expected result](#241-ora-rt-004-expected-result)
  - [2.5 TST-RT-005 Expected base SHA mismatch](#25-tst-rt-005-expected-base-sha-mismatch)
    - [2.5.1 ORA-RT-005 Expected result](#251-ora-rt-005-expected-result)
  - [2.6 TST-RT-006 Workspace binding](#26-tst-rt-006-workspace-binding)
    - [2.6.1 ORA-RT-006 Expected result](#261-ora-rt-006-expected-result)
  - [2.7 TST-RT-007 Review PR retry/readback](#27-tst-rt-007-review-pr-retryreadback)
    - [2.7.1 ORA-RT-007 Expected result](#271-ora-rt-007-expected-result)
  - [2.8 TST-RT-008 Contract byte identity](#28-tst-rt-008-contract-byte-identity)
    - [2.8.1 ORA-RT-008 Expected result](#281-ora-rt-008-expected-result)
  - [2.9 TST-RT-009 Contract execution authority](#29-tst-rt-009-contract-execution-authority)
    - [2.9.1 ORA-RT-009 Expected result](#291-ora-rt-009-expected-result)
  - [2.10 TST-RT-010 Review and delivery evidence](#210-tst-rt-010-review-and-delivery-evidence)
    - [2.10.1 ORA-RT-010 Expected result](#2101-ora-rt-010-expected-result)
  - [2.11 TST-RT-011 Failure, logging, and cleanup](#211-tst-rt-011-failure-logging-and-cleanup)
    - [2.11.1 ORA-RT-011 Expected result](#2111-ora-rt-011-expected-result)
  - [2.12 TST-RT-012 Observable CLI results](#212-tst-rt-012-observable-cli-results)
    - [2.12.1 ORA-RT-012 Expected result](#2121-ora-rt-012-expected-result)
  - [2.13 TST-RT-013 Data and API formats](#213-tst-rt-013-data-and-api-formats)
    - [2.13.1 ORA-RT-013 Expected result](#2131-ora-rt-013-expected-result)
  - [2.14 TST-RT-014 Security and privacy](#214-tst-rt-014-security-and-privacy)
    - [2.14.1 ORA-RT-014 Expected result](#2141-ora-rt-014-expected-result)
  - [2.15 TST-RT-015 Error and boundary cases](#215-tst-rt-015-error-and-boundary-cases)
    - [2.15.1 ORA-RT-015 Fail-closed result](#2151-ora-rt-015-fail-closed-result)
  - [2.16 TST-RT-016 Effective branch-policy assessment](#216-tst-rt-016-effective-branch-policy-assessment)
    - [2.16.1 ORA-RT-016 Expected result](#2161-ora-rt-016-expected-result)
  - [2.17 TST-RT-017 Canonical plan and write boundary](#217-tst-rt-017-canonical-plan-and-write-boundary)
    - [2.17.1 ORA-RT-017 Expected result](#2171-ora-rt-017-expected-result)
  - [2.18 TST-RT-018 Temporary child-process credential isolation](#218-tst-rt-018-temporary-child-process-credential-isolation)
    - [2.18.1 ORA-RT-018 Expected result](#2181-ora-rt-018-expected-result)
  - [2.19 TST-RT-019 Exact chat approval, V3 history, and transport boundary](#219-tst-rt-019-exact-chat-approval-v3-history-and-transport-boundary)
    - [2.19.1 ORA-RT-019 Expected result](#2191-ora-rt-019-expected-result)
  - [2.20 TST-RT-020 Sealed execution adoption records](#220-tst-rt-020-sealed-execution-adoption-records)
    - [2.20.1 ORA-RT-020 Expected result](#2201-ora-rt-020-expected-result)
  - [2.21 TST-RT-021 Adopted epoch ADC successor refresh](#221-tst-rt-021-adopted-epoch-adc-successor-refresh)
    - [2.21.1 ORA-RT-021 Expected result](#2211-ora-rt-021-expected-result)
  - [2.22 TST-RT-022 Versioned Independent Review provenance confidence](#222-tst-rt-022-versioned-independent-review-provenance-confidence)
    - [2.22.1 ORA-RT-022 Expected result](#2221-ora-rt-022-expected-result)
  - [2.23 TST-RT-023 Independent Review result ingestion with optional host IDs](#223-tst-rt-023-independent-review-result-ingestion-with-optional-host-ids)
    - [2.23.1 ORA-RT-023 Expected result](#2231-ora-rt-023-expected-result)
  - [2.24 TST-RT-024 Strict Phase restart authorization parsing](#224-tst-rt-024-strict-phase-restart-authorization-parsing)
    - [2.24.1 ORA-RT-024 Expected result](#2241-ora-rt-024-expected-result)
  - [2.25 TST-RT-025 Local Admin guard](#225-tst-rt-025-local-admin-guard)
    - [2.25.1 ORA-RT-025 Expected result](#2251-ora-rt-025-expected-result)
  - [2.26 TST-RT-033 Exact verification rework and merge boundaries](#226-tst-rt-033-exact-verification-rework-and-merge-boundaries)
    - [2.26.1 ORA-RT-033 Expected result](#2261-ora-rt-033-expected-result)
  - [2.27 TST-RT-026 Execution epoch reset command](#227-tst-rt-026-execution-epoch-reset-command)
    - [2.27.1 ORA-RT-026 Expected result](#2271-ora-rt-026-expected-result)
  - [2.28 TST-RT-030 Combined ADC receipts and solo-owner identity](#228-tst-rt-030-combined-adc-receipts-and-solo-owner-identity)
    - [2.28.1 ORA-RT-030 Expected result](#2281-ora-rt-030-expected-result)
  - [2.29 TST-RT-031 Timestamp pins in a context read](#229-tst-rt-031-timestamp-pins-in-a-context-read)
    - [2.29.1 ORA-RT-031 Expected result](#2291-ora-rt-031-expected-result)
  - [2.30 TST-RT-032 Bounded and sanitized GitHub API child timeout](#230-tst-rt-032-bounded-and-sanitized-github-api-child-timeout)
    - [2.30.1 ORA-RT-032 Expected result](#2301-ora-rt-032-expected-result)
  - [2.31 TST-RT-035 Context results without a local path](#231-tst-rt-035-context-results-without-a-local-path)
    - [2.31.1 ORA-RT-035 Expected result](#2311-ora-rt-035-expected-result)
  - [2.32 TST-RT-036 Contract restore without loss](#232-tst-rt-036-contract-restore-without-loss)
    - [2.32.1 ORA-RT-036 Expected result](#2321-ora-rt-036-expected-result)
  - [2.33 TST-F01-205 Two approval comments of a Ruleset write](#233-tst-f01-205-two-approval-comments-of-a-ruleset-write)
    - [2.33.1 ORA-F01-205 Expected result](#2331-ora-f01-205-expected-result)
  - [2.34 TST-F01-206 List of administrator logins](#234-tst-f01-206-list-of-administrator-logins)
    - [2.34.1 ORA-F01-206 Expected result](#2341-ora-f01-206-expected-result)
  - [2.35 TST-F01-207 Close of an Issue after its Activation](#235-tst-f01-207-close-of-an-issue-after-its-activation)
    - [2.35.1 ORA-F01-207 Expected result](#2351-ora-f01-207-expected-result)
  - [2.36 TST-F01-208 Setup after the merge of its pull request](#236-tst-f01-208-setup-after-the-merge-of-its-pull-request)
    - [2.36.1 ORA-F01-208 Expected result](#2361-ora-f01-208-expected-result)
  - [2.37 TST-F01-209 Setting inventory in every Activation result](#237-tst-f01-209-setting-inventory-in-every-activation-result)
    - [2.37.1 ORA-F01-209 Expected result](#2371-ora-f01-209-expected-result)
  - [2.38 TST-RT-037 A different pull request text is reported](#238-tst-rt-037-a-different-pull-request-text-is-reported)
    - [2.38.1 ORA-RT-037 Expected result](#2381-ora-rt-037-expected-result)
- [3 Owner authorization runtime tests](#3-owner-authorization-runtime-tests)
  - [3.1 TST-OAC-002 Operator-reported trust boundary](#31-tst-oac-002-operator-reported-trust-boundary)
    - [3.1.1 ORA-OAC-002 Expected result](#311-ora-oac-002-expected-result)
  - [3.2 TST-OAC-003 Exact plan and live-subject validation](#32-tst-oac-003-exact-plan-and-live-subject-validation)
    - [3.2.1 ORA-OAC-003 Expected result](#321-ora-oac-003-expected-result)
  - [3.3 TST-OAC-004 V4 carriers and operation separation](#33-tst-oac-004-v4-carriers-and-operation-separation)
    - [3.3.1 ORA-OAC-004 Expected result](#331-ora-oac-004-expected-result)
  - [3.4 TST-OAC-005 At-most-once writes and recovery](#34-tst-oac-005-at-most-once-writes-and-recovery)
    - [3.4.1 ORA-OAC-005 Expected result](#341-ora-oac-005-expected-result)
  - [3.5 TST-OAC-008 Legacy recovery compatibility](#35-tst-oac-008-legacy-recovery-compatibility)
    - [3.5.1 ORA-OAC-008 Expected result](#351-ora-oac-008-expected-result)
  - [3.6 TST-OAC-013 Chat-only approval of an exception](#36-tst-oac-013-chat-only-approval-of-an-exception)
    - [3.6.1 ORA-OAC-013 Expected result](#361-ora-oac-013-expected-result)
  - [3.7 TST-OAC-014 Git commands only in the Git module](#37-tst-oac-014-git-commands-only-in-the-git-module)
    - [3.7.1 ORA-OAC-014 Expected result](#371-ora-oac-014-expected-result)
- [4 Main integration, Owner Recovery, and edit scope tests](#4-main-integration-owner-recovery-and-edit-scope-tests)
  - [4.1 TST-RT-034 Generic Owner Recovery CLI and write boundary](#41-tst-rt-034-generic-owner-recovery-cli-and-write-boundary)
    - [4.1.1 ORA-RT-034 Expected result](#411-ora-rt-034-expected-result)
  - [4.2 TST-OAC-011 Exact Owner Recovery decision scope](#42-tst-oac-011-exact-owner-recovery-decision-scope)
    - [4.2.1 ORA-OAC-011 Expected result](#421-ora-oac-011-expected-result)
  - [4.3 TST-F01-200 Candidate ADC path-closure preflight](#43-tst-f01-200-candidate-adc-path-closure-preflight)
    - [4.3.1 ORA-F01-200 Expected result](#431-ora-f01-200-expected-result)
  - [4.4 TST-F01-201 Editable/read-only classification and diff audit](#44-tst-f01-201-editableread-only-classification-and-diff-audit)
    - [4.4.1 ORA-F01-201 Expected result](#441-ora-f01-201-expected-result)
  - [4.5 TST-F01-203 ADC preflight and scope-gate CLI behavior](#45-tst-f01-203-adc-preflight-and-scope-gate-cli-behavior)
    - [4.5.1 ORA-F01-203 Expected result](#451-ora-f01-203-expected-result)
  - [4.6 TST-F01-204 Implementation-scope records](#46-tst-f01-204-implementation-scope-records)
    - [4.6.1 ORA-F01-204 Expected result](#461-ora-f01-204-expected-result)
- [5 Shared GitHub and Git object reads](#5-shared-github-and-git-object-reads)
  - [5.1 TST-PERF-001 Immutable object reuse and single-flight](#51-tst-perf-001-immutable-object-reuse-and-single-flight)
    - [5.1.1 ORA-PERF-001 Object fetch result](#511-ora-perf-001-object-fetch-result)
  - [5.2 TST-PERF-002 Operation sharing and evidence identity](#52-tst-perf-002-operation-sharing-and-evidence-identity)
    - [5.2.1 ORA-PERF-002 Shared context and subject isolation](#521-ora-perf-002-shared-context-and-subject-isolation)
  - [5.3 TST-PERF-003 Object safety and live-state boundaries](#53-tst-perf-003-object-safety-and-live-state-boundaries)
    - [5.3.1 ORA-PERF-003 Fail-closed parity](#531-ora-perf-003-fail-closed-parity)
  - [5.4 TST-PERF-004 Diagnostics and progress](#54-tst-perf-004-diagnostics-and-progress)
    - [5.4.1 ORA-PERF-004 Observable metrics without schema drift](#541-ora-perf-004-observable-metrics-without-schema-drift)
  - [5.5 TST-PERF-005 Fixed-history performance and verdict parity](#55-tst-perf-005-fixed-history-performance-and-verdict-parity)
    - [5.5.1 ORA-PERF-005 Measured reduction and unchanged evidence](#551-ora-perf-005-measured-reduction-and-unchanged-evidence)
  - [5.6 TST-PERF-006 Shared reads within one verification pass](#56-tst-perf-006-shared-reads-within-one-verification-pass)
    - [5.6.1 ORA-PERF-006 Changes block and writes stay separate](#561-ora-perf-006-changes-block-and-writes-stay-separate)
  - [5.7 TST-PERF-007 Verification passes for every slow operation](#57-tst-perf-007-verification-passes-for-every-slow-operation)
    - [5.7.1 ORA-PERF-007 Sharing keeps changes detectable](#571-ora-perf-007-sharing-keeps-changes-detectable)
  - [5.8 TST-PERF-008 Read-name hints](#58-tst-perf-008-read-name-hints)
    - [5.8.1 ORA-PERF-008 Names never become evidence](#581-ora-perf-008-names-never-become-evidence)
  - [5.9 TST-PERF-009 Operation inventory and targets](#59-tst-perf-009-operation-inventory-and-targets)
    - [5.9.1 ORA-PERF-009 Inventory is complete and honest](#591-ora-perf-009-inventory-is-complete-and-honest)
  - [5.10 TST-PERF-010 Combined reads](#510-tst-perf-010-combined-reads)
    - [5.10.1 ORA-PERF-010 Converted values equal REST](#5101-ora-perf-010-converted-values-equal-rest)
  - [5.11 TST-PERF-011 Read boundaries around writes](#511-tst-perf-011-read-boundaries-around-writes)
    - [5.11.1 ORA-PERF-011 No stale value reaches a write](#5111-ora-perf-011-no-stale-value-reaches-a-write)
  - [5.12 TST-PERF-012 Access counts and targets](#512-tst-perf-012-access-counts-and-targets)
    - [5.12.1 ORA-PERF-012 Counts are exact and unused reads are absent](#5121-ora-perf-012-counts-are-exact-and-unused-reads-are-absent)
- [6 Owner Exception and Recovery runtime tests](#6-owner-exception-and-recovery-runtime-tests)
  - [6.1 TST-OEX-001 Action plan separation](#61-tst-oex-001-action-plan-separation)
    - [6.1.1 ORA-OEX-001 Distinct read-only plans](#611-ora-oex-001-distinct-read-only-plans)
  - [6.2 TST-OEX-002 Exact one-time Owner Decision](#62-tst-oex-002-exact-one-time-owner-decision)
    - [6.2.1 ORA-OEX-002 Exact operation only](#621-ora-oex-002-exact-operation-only)
  - [6.3 TST-OEX-003 Separated exception completion](#63-tst-oex-003-separated-exception-completion)
    - [6.3.1 ORA-OEX-003 Merge and close remain separate](#631-ora-oex-003-merge-and-close-remain-separate)
  - [6.4 TST-REC-001 Diagnostics with broken gates](#64-tst-rec-001-diagnostics-with-broken-gates)
    - [6.4.1 ORA-REC-001 Independent read-only result](#641-ora-rec-001-independent-read-only-result)
  - [6.5 TST-ADC-001 Anchored pointer repair](#65-tst-adc-001-anchored-pointer-repair)
    - [6.5.1 ORA-ADC-001 No history rewrite](#651-ora-adc-001-no-history-rewrite)
  - [6.6 TST-JRN-001 Write-once fault injection](#66-tst-jrn-001-write-once-fault-injection)
    - [6.6.1 ORA-JRN-001 At-most-once side effects](#661-ora-jrn-001-at-most-once-side-effects)
- [7 TST-URR-001 Review reconfirmation and plan preflight](#7-tst-urr-001-review-reconfirmation-and-plan-preflight)
  - [7.1 ORA-URR-001 Reconfirmation outcomes](#71-ora-urr-001-reconfirmation-outcomes)
- [8 Process guards tests](#8-process-guards-tests)
  - [8.1 TST-GRD-001 Approval order](#81-tst-grd-001-approval-order)
    - [8.1.1 ORA-GRD-001 Only a recorded order permits a write](#811-ora-grd-001-only-a-recorded-order-permits-a-write)
  - [8.2 TST-GRD-002 Scope check before commit and push](#82-tst-grd-002-scope-check-before-commit-and-push)
    - [8.2.1 ORA-GRD-002 Paths outside the scope do not leave the machine](#821-ora-grd-002-paths-outside-the-scope-do-not-leave-the-machine)
  - [8.3 TST-GRD-003 Early merge and Acceptance checks](#83-tst-grd-003-early-merge-and-acceptance-checks)
    - [8.3.1 ORA-GRD-003 Readiness agrees with the merge plan](#831-ora-grd-003-readiness-agrees-with-the-merge-plan)
  - [8.4 TST-GRD-004 List of missing conditions](#84-tst-grd-004-list-of-missing-conditions)
    - [8.4.1 ORA-GRD-004 The list is complete and read-only](#841-ora-grd-004-the-list-is-complete-and-read-only)
  - [8.5 TST-GRD-005 Notice about comment edits](#85-tst-grd-005-notice-about-comment-edits)
    - [8.5.1 ORA-GRD-005 The notice appears before and during the review](#851-ora-grd-005-the-notice-appears-before-and-during-the-review)
  - [8.6 TST-GRD-006 Traceability in the contract before approval](#86-tst-grd-006-traceability-in-the-contract-before-approval)
    - [8.6.1 ORA-GRD-006 The gap stops the contract before approval](#861-ora-grd-006-the-gap-stops-the-contract-before-approval)
  - [8.7 TST-GRD-007 Unresolved findings need a reason](#87-tst-grd-007-unresolved-findings-need-a-reason)
    - [8.7.1 ORA-GRD-007 A finding without a reason is not recorded](#871-ora-grd-007-a-finding-without-a-reason-is-not-recorded)
  - [8.8 TST-GRD-008 The same reviewer reviews every HEAD](#88-tst-grd-008-the-same-reviewer-reviews-every-head)
    - [8.8.1 ORA-GRD-008 The texts and the next step name one reviewer](#881-ora-grd-008-the-texts-and-the-next-step-name-one-reviewer)
- [9 Test evidence tests](#9-test-evidence-tests)
  - [9.1 TST-TEV-001 Test map](#91-tst-tev-001-test-map)
    - [9.1.1 ORA-TEV-001 Each test item has one state](#911-ora-tev-001-each-test-item-has-one-state)
  - [9.2 TST-TEV-002 Results of one test run](#92-tst-tev-002-results-of-one-test-run)
    - [9.2.1 ORA-TEV-002 The file names what one run executed](#921-ora-tev-002-the-file-names-what-one-run-executed)
  - [9.3 TST-TEV-003 A requirement passes only with its own tests](#93-tst-tev-003-a-requirement-passes-only-with-its-own-tests)
    - [9.3.1 ORA-TEV-003 Other tests do not replace a mapped test](#931-ora-tev-003-other-tests-do-not-replace-a-mapped-test)
  - [9.4 TST-TEV-004 Requirements of a test specification](#94-tst-tev-004-requirements-of-a-test-specification)
    - [9.4.1 ORA-TEV-004 The frozen links decide the coverage](#941-ora-tev-004-the-frozen-links-decide-the-coverage)
- [10 Output of the reviewer tests](#10-output-of-the-reviewer-tests)
  - [10.1 TST-RVO-001 The reviewer writes the output](#101-tst-rvo-001-the-reviewer-writes-the-output)
    - [10.1.1 ORA-RVO-001 Only a completed form is a review](#1011-ora-rvo-001-only-a-completed-form-is-a-review)
  - [10.2 TST-RVO-002 The record belongs to the unchanged output](#102-tst-rvo-002-the-record-belongs-to-the-unchanged-output)
    - [10.2.1 ORA-RVO-002 A difference stops the record](#1021-ora-rvo-002-a-difference-stops-the-record)
  - [10.3 TST-RVO-003 The result names the limits of its origin](#103-tst-rvo-003-the-result-names-the-limits-of-its-origin)
    - [10.3.1 ORA-RVO-003 An equal digest does not raise the confidence](#1031-ora-rvo-003-an-equal-digest-does-not-raise-the-confidence)
- [11 Identifiers from records tests](#11-identifiers-from-records-tests)
  - [11.1 TST-AID-001 A command reads the identifiers from the records](#111-tst-aid-001-a-command-reads-the-identifiers-from-the-records)
    - [11.1.1 ORA-AID-001 Both forms give the same values](#1111-ora-aid-001-both-forms-give-the-same-values)
  - [11.2 TST-AID-002 A difference stops and names its cause](#112-tst-aid-002-a-difference-stops-and-names-its-cause)
    - [11.2.1 ORA-AID-002 A difference stops before the command](#1121-ora-aid-002-a-difference-stops-before-the-command)
  - [11.3 TST-AID-003 The runtime calculates digests and forms](#113-tst-aid-003-the-runtime-calculates-digests-and-forms)
    - [11.3.1 ORA-AID-003 A calculated digest equals the digest of the bytes](#1131-ora-aid-003-a-calculated-digest-equals-the-digest-of-the-bytes)
  - [11.4 TST-AID-004 The instructions need no copied identifier](#114-tst-aid-004-the-instructions-need-no-copied-identifier)
    - [11.4.1 ORA-AID-004 No instruction asks for a copied identifier](#1141-ora-aid-004-no-instruction-asks-for-a-copied-identifier)
- [12 One command from the Plan to Readiness tests](#12-one-command-from-the-plan-to-readiness-tests)
  - [12.1 TST-RUN-001 The Plan input comes from the traceability matrix](#121-tst-run-001-the-plan-input-comes-from-the-traceability-matrix)
    - [12.1.1 ORA-RUN-001 The form gives a complete Plan](#1211-ora-run-001-the-form-gives-a-complete-plan)
  - [12.2 TST-RUN-002 One command runs the mechanical steps](#122-tst-run-002-one-command-runs-the-mechanical-steps)
    - [12.2.1 ORA-RUN-002 Both ways give the same results](#1221-ora-run-002-both-ways-give-the-same-results)
  - [12.3 TST-RUN-003 The command stops for another role and continues later](#123-tst-run-003-the-command-stops-for-another-role-and-continues-later)
    - [12.3.1 ORA-RUN-003 A run continues and repeats nothing](#1231-ora-run-003-a-run-continues-and-repeats-nothing)
  - [12.4 TST-RUN-004 The actions are visible before and after the run](#124-tst-run-004-the-actions-are-visible-before-and-after-the-run)
    - [12.4.1 ORA-RUN-004 The preview writes nothing](#1241-ora-run-004-the-preview-writes-nothing)
- [13 Approval requests tests](#13-approval-requests-tests)
  - [13.1 TST-APR-001 The owner can read the request](#131-tst-apr-001-the-owner-can-read-the-request)
    - [13.1.1 ORA-APR-001 The request is complete and shows no SHA](#1311-ora-apr-001-the-request-is-complete-and-shows-no-sha)
  - [13.2 TST-APR-002 The owner can open the complete contract](#132-tst-apr-002-the-owner-can-open-the-complete-contract)
    - [13.2.1 ORA-APR-002 The link shows exactly the approved bytes](#1321-ora-apr-002-the-link-shows-exactly-the-approved-bytes)
  - [13.3 TST-APR-003 The approval of User Review permits its merge](#133-tst-apr-003-the-approval-of-user-review-permits-its-merge)
    - [13.3.1 ORA-APR-003 Only the named merge needs no other reply](#1331-ora-apr-003-only-the-named-merge-needs-no-other-reply)
  - [13.4 TST-APR-004 The owner answers with a button](#134-tst-apr-004-the-owner-answers-with-a-button)
    - [13.4.1 ORA-APR-004 Only the answer of the exact dialog approves the plan](#1341-ora-apr-004-only-the-answer-of-the-exact-dialog-approves-the-plan)
  - [13.5 TST-APR-005 A wrong or long summary is reported early](#135-tst-apr-005-a-wrong-or-long-summary-is-reported-early)
    - [13.5.1 ORA-APR-005 Every early check gives the reason](#1351-ora-apr-005-every-early-check-gives-the-reason)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
- [TST-RT-001](#tst-rt-001) — 2.1 TST-RT-001 Project profile validation
- [ORA-RT-001](#ora-rt-001) — 2.1.1 ORA-RT-001 Expected result
- [TST-RT-002](#tst-rt-002) — 2.2 TST-RT-002 Context routing
- [ORA-RT-002](#ora-rt-002) — 2.2.1 ORA-RT-002 Expected result
- [TST-RT-003](#tst-rt-003) — 2.3 TST-RT-003 Document owner validation
- [ORA-RT-003](#ora-rt-003) — 2.3.1 ORA-RT-003 Expected result
- [TST-RT-004](#tst-rt-004) — 2.4 TST-RT-004 Feature branch base selection
- [ORA-RT-004](#ora-rt-004) — 2.4.1 ORA-RT-004 Expected result
- [TST-RT-005](#tst-rt-005) — 2.5 TST-RT-005 Expected base SHA mismatch
- [ORA-RT-005](#ora-rt-005) — 2.5.1 ORA-RT-005 Expected result
- [TST-RT-006](#tst-rt-006) — 2.6 TST-RT-006 Workspace binding
- [ORA-RT-006](#ora-rt-006) — 2.6.1 ORA-RT-006 Expected result
- [TST-RT-007](#tst-rt-007) — 2.7 TST-RT-007 Review PR retry/readback
- [ORA-RT-007](#ora-rt-007) — 2.7.1 ORA-RT-007 Expected result
- [TST-RT-008](#tst-rt-008) — 2.8 TST-RT-008 Contract byte identity
- [ORA-RT-008](#ora-rt-008) — 2.8.1 ORA-RT-008 Expected result
- [TST-RT-009](#tst-rt-009) — 2.9 TST-RT-009 Contract execution authority
- [ORA-RT-009](#ora-rt-009) — 2.9.1 ORA-RT-009 Expected result
- [TST-RT-010](#tst-rt-010) — 2.10 TST-RT-010 Review and delivery evidence
- [ORA-RT-010](#ora-rt-010) — 2.10.1 ORA-RT-010 Expected result
- [TST-RT-011](#tst-rt-011) — 2.11 TST-RT-011 Failure, logging, and cleanup
- [ORA-RT-011](#ora-rt-011) — 2.11.1 ORA-RT-011 Expected result
- [TST-RT-012](#tst-rt-012) — 2.12 TST-RT-012 Observable CLI results
- [ORA-RT-012](#ora-rt-012) — 2.12.1 ORA-RT-012 Expected result
- [TST-RT-013](#tst-rt-013) — 2.13 TST-RT-013 Data and API formats
- [ORA-RT-013](#ora-rt-013) — 2.13.1 ORA-RT-013 Expected result
- [TST-RT-014](#tst-rt-014) — 2.14 TST-RT-014 Security and privacy
- [ORA-RT-014](#ora-rt-014) — 2.14.1 ORA-RT-014 Expected result
- [TST-RT-015](#tst-rt-015) — 2.15 TST-RT-015 Error and boundary cases
- [ORA-RT-015](#ora-rt-015) — 2.15.1 ORA-RT-015 Fail-closed result
- [TST-RT-016](#tst-rt-016) — 2.16 TST-RT-016 Effective branch-policy assessment
- [ORA-RT-016](#ora-rt-016) — 2.16.1 ORA-RT-016 Expected result
- [TST-RT-017](#tst-rt-017) — 2.17 TST-RT-017 Canonical plan and write boundary
- [ORA-RT-017](#ora-rt-017) — 2.17.1 ORA-RT-017 Expected result
- [TST-RT-018](#tst-rt-018) — 2.18 TST-RT-018 Temporary child-process credential isolation
- [ORA-RT-018](#ora-rt-018) — 2.18.1 ORA-RT-018 Expected result
- [TST-RT-019](#tst-rt-019) — 2.19 TST-RT-019 Exact chat approval, V3 history, and transport boundary
- [ORA-RT-019](#ora-rt-019) — 2.19.1 ORA-RT-019 Expected result
- [TST-RT-020](#tst-rt-020) — 2.20 TST-RT-020 Sealed execution adoption records
- [ORA-RT-020](#ora-rt-020) — 2.20.1 ORA-RT-020 Expected result
- [TST-RT-021](#tst-rt-021) — 2.21 TST-RT-021 Adopted epoch ADC successor refresh
- [ORA-RT-021](#ora-rt-021) — 2.21.1 ORA-RT-021 Expected result
- [TST-RT-022](#tst-rt-022) — 2.22 TST-RT-022 Versioned Independent Review provenance confidence
- [ORA-RT-022](#ora-rt-022) — 2.22.1 ORA-RT-022 Expected result
- [TST-RT-023](#tst-rt-023) — 2.23 TST-RT-023 Independent Review result ingestion with optional host IDs
- [ORA-RT-023](#ora-rt-023) — 2.23.1 ORA-RT-023 Expected result
- [TST-RT-024](#tst-rt-024) — 2.24 TST-RT-024 Strict Phase restart authorization parsing
- [ORA-RT-024](#ora-rt-024) — 2.24.1 ORA-RT-024 Expected result
- [TST-RT-025](#tst-rt-025) — 2.25 TST-RT-025 Local Admin guard
- [ORA-RT-025](#ora-rt-025) — 2.25.1 ORA-RT-025 Expected result
- [TST-RT-033](#tst-rt-033) — 2.26 TST-RT-033 Exact verification rework and merge boundaries
- [ORA-RT-033](#ora-rt-033) — 2.26.1 ORA-RT-033 Expected result
- [TST-RT-026](#tst-rt-026) — 2.27 TST-RT-026 Execution epoch reset command
- [ORA-RT-026](#ora-rt-026) — 2.27.1 ORA-RT-026 Expected result
- [TST-RT-030](#tst-rt-030) — 2.28 TST-RT-030 Combined ADC receipts and solo-owner identity
- [ORA-RT-030](#ora-rt-030) — 2.28.1 ORA-RT-030 Expected result
- [TST-RT-031](#tst-rt-031) — 2.29 TST-RT-031 Timestamp pins in a context read
- [ORA-RT-031](#ora-rt-031) — 2.29.1 ORA-RT-031 Expected result
- [TST-RT-032](#tst-rt-032) — 2.30 TST-RT-032 Bounded and sanitized GitHub API child timeout
- [ORA-RT-032](#ora-rt-032) — 2.30.1 ORA-RT-032 Expected result
- [TST-RT-035](#tst-rt-035) — 2.31 TST-RT-035 Context results without a local path
- [ORA-RT-035](#ora-rt-035) — 2.31.1 ORA-RT-035 Expected result
- [TST-RT-036](#tst-rt-036) — 2.32 TST-RT-036 Contract restore without loss
- [ORA-RT-036](#ora-rt-036) — 2.32.1 ORA-RT-036 Expected result
- [TST-F01-205](#tst-f01-205) — 2.33 TST-F01-205 Two approval comments of a Ruleset write
- [ORA-F01-205](#ora-f01-205) — 2.33.1 ORA-F01-205 Expected result
- [TST-F01-206](#tst-f01-206) — 2.34 TST-F01-206 List of administrator logins
- [ORA-F01-206](#ora-f01-206) — 2.34.1 ORA-F01-206 Expected result
- [TST-F01-207](#tst-f01-207) — 2.35 TST-F01-207 Close of an Issue after its Activation
- [ORA-F01-207](#ora-f01-207) — 2.35.1 ORA-F01-207 Expected result
- [TST-F01-208](#tst-f01-208) — 2.36 TST-F01-208 Setup after the merge of its pull request
- [ORA-F01-208](#ora-f01-208) — 2.36.1 ORA-F01-208 Expected result
- [TST-F01-209](#tst-f01-209) — 2.37 TST-F01-209 Setting inventory in every Activation result
- [ORA-F01-209](#ora-f01-209) — 2.37.1 ORA-F01-209 Expected result
- [TST-RT-037](#tst-rt-037) — 2.38 TST-RT-037 A different pull request text is reported
- [ORA-RT-037](#ora-rt-037) — 2.38.1 ORA-RT-037 Expected result
- [TST-OAC-002](#tst-oac-002) — 3.1 TST-OAC-002 Operator-reported trust boundary
- [ORA-OAC-002](#ora-oac-002) — 3.1.1 ORA-OAC-002 Expected result
- [TST-OAC-003](#tst-oac-003) — 3.2 TST-OAC-003 Exact plan and live-subject validation
- [ORA-OAC-003](#ora-oac-003) — 3.2.1 ORA-OAC-003 Expected result
- [TST-OAC-004](#tst-oac-004) — 3.3 TST-OAC-004 V4 carriers and operation separation
- [ORA-OAC-004](#ora-oac-004) — 3.3.1 ORA-OAC-004 Expected result
- [TST-OAC-005](#tst-oac-005) — 3.4 TST-OAC-005 At-most-once writes and recovery
- [ORA-OAC-005](#ora-oac-005) — 3.4.1 ORA-OAC-005 Expected result
- [TST-OAC-008](#tst-oac-008) — 3.5 TST-OAC-008 Legacy recovery compatibility
- [ORA-OAC-008](#ora-oac-008) — 3.5.1 ORA-OAC-008 Expected result
- [TST-OAC-013](#tst-oac-013) — 3.6 TST-OAC-013 Chat-only approval of an exception
- [ORA-OAC-013](#ora-oac-013) — 3.6.1 ORA-OAC-013 Expected result
- [TST-OAC-014](#tst-oac-014) — 3.7 TST-OAC-014 Git commands only in the Git module
- [ORA-OAC-014](#ora-oac-014) — 3.7.1 ORA-OAC-014 Expected result
- [TST-RT-034](#tst-rt-034) — 4.1 TST-RT-034 Generic Owner Recovery CLI and write boundary
- [ORA-RT-034](#ora-rt-034) — 4.1.1 ORA-RT-034 Expected result
- [TST-OAC-011](#tst-oac-011) — 4.2 TST-OAC-011 Exact Owner Recovery decision scope
- [ORA-OAC-011](#ora-oac-011) — 4.2.1 ORA-OAC-011 Expected result
- [TST-F01-200](#tst-f01-200) — 4.3 TST-F01-200 Candidate ADC path-closure preflight
- [ORA-F01-200](#ora-f01-200) — 4.3.1 ORA-F01-200 Expected result
- [TST-F01-201](#tst-f01-201) — 4.4 TST-F01-201 Editable/read-only classification and diff audit
- [ORA-F01-201](#ora-f01-201) — 4.4.1 ORA-F01-201 Expected result
- [TST-F01-203](#tst-f01-203) — 4.5 TST-F01-203 ADC preflight and scope-gate CLI behavior
- [ORA-F01-203](#ora-f01-203) — 4.5.1 ORA-F01-203 Expected result
- [TST-F01-204](#tst-f01-204) — 4.6 TST-F01-204 Implementation-scope records
- [ORA-F01-204](#ora-f01-204) — 4.6.1 ORA-F01-204 Expected result
- [TST-PERF-001](#tst-perf-001) — 5.1 TST-PERF-001 Immutable object reuse and single-flight
- [ORA-PERF-001](#ora-perf-001) — 5.1.1 ORA-PERF-001 Object fetch result
- [TST-PERF-002](#tst-perf-002) — 5.2 TST-PERF-002 Operation sharing and evidence identity
- [ORA-PERF-002](#ora-perf-002) — 5.2.1 ORA-PERF-002 Shared context and subject isolation
- [TST-PERF-003](#tst-perf-003) — 5.3 TST-PERF-003 Object safety and live-state boundaries
- [ORA-PERF-003](#ora-perf-003) — 5.3.1 ORA-PERF-003 Fail-closed parity
- [TST-PERF-004](#tst-perf-004) — 5.4 TST-PERF-004 Diagnostics and progress
- [ORA-PERF-004](#ora-perf-004) — 5.4.1 ORA-PERF-004 Observable metrics without schema drift
- [TST-PERF-005](#tst-perf-005) — 5.5 TST-PERF-005 Fixed-history performance and verdict parity
- [ORA-PERF-005](#ora-perf-005) — 5.5.1 ORA-PERF-005 Measured reduction and unchanged evidence
- [TST-PERF-006](#tst-perf-006) — 5.6 TST-PERF-006 Shared reads within one verification pass
- [ORA-PERF-006](#ora-perf-006) — 5.6.1 ORA-PERF-006 Changes block and writes stay separate
- [TST-PERF-007](#tst-perf-007) — 5.7 TST-PERF-007 Verification passes for every slow operation
- [ORA-PERF-007](#ora-perf-007) — 5.7.1 ORA-PERF-007 Sharing keeps changes detectable
- [TST-PERF-008](#tst-perf-008) — 5.8 TST-PERF-008 Read-name hints
- [ORA-PERF-008](#ora-perf-008) — 5.8.1 ORA-PERF-008 Names never become evidence
- [TST-PERF-009](#tst-perf-009) — 5.9 TST-PERF-009 Operation inventory and targets
- [ORA-PERF-009](#ora-perf-009) — 5.9.1 ORA-PERF-009 Inventory is complete and honest
- [TST-PERF-010](#tst-perf-010) — 5.10 TST-PERF-010 Combined reads
- [ORA-PERF-010](#ora-perf-010) — 5.10.1 ORA-PERF-010 Converted values equal REST
- [TST-PERF-011](#tst-perf-011) — 5.11 TST-PERF-011 Read boundaries around writes
- [ORA-PERF-011](#ora-perf-011) — 5.11.1 ORA-PERF-011 No stale value reaches a write
- [TST-PERF-012](#tst-perf-012) — 5.12 TST-PERF-012 Access counts and targets
- [ORA-PERF-012](#ora-perf-012) — 5.12.1 ORA-PERF-012 Counts are exact and unused reads are absent
- [TST-OEX-001](#tst-oex-001) — 6.1 TST-OEX-001 Action plan separation
- [ORA-OEX-001](#ora-oex-001) — 6.1.1 ORA-OEX-001 Distinct read-only plans
- [TST-OEX-002](#tst-oex-002) — 6.2 TST-OEX-002 Exact one-time Owner Decision
- [ORA-OEX-002](#ora-oex-002) — 6.2.1 ORA-OEX-002 Exact operation only
- [TST-OEX-003](#tst-oex-003) — 6.3 TST-OEX-003 Separated exception completion
- [ORA-OEX-003](#ora-oex-003) — 6.3.1 ORA-OEX-003 Merge and close remain separate
- [TST-REC-001](#tst-rec-001) — 6.4 TST-REC-001 Diagnostics with broken gates
- [ORA-REC-001](#ora-rec-001) — 6.4.1 ORA-REC-001 Independent read-only result
- [TST-ADC-001](#tst-adc-001) — 6.5 TST-ADC-001 Anchored pointer repair
- [ORA-ADC-001](#ora-adc-001) — 6.5.1 ORA-ADC-001 No history rewrite
- [TST-JRN-001](#tst-jrn-001) — 6.6 TST-JRN-001 Write-once fault injection
- [ORA-JRN-001](#ora-jrn-001) — 6.6.1 ORA-JRN-001 At-most-once side effects
- [TST-URR-001](#tst-urr-001) — 7 TST-URR-001 Review reconfirmation and plan preflight
- [ORA-URR-001](#ora-urr-001) — 7.1 ORA-URR-001 Reconfirmation outcomes
- [TST-GRD-001](#tst-grd-001) — 8.1 TST-GRD-001 Approval order
- [ORA-GRD-001](#ora-grd-001) — 8.1.1 ORA-GRD-001 Only a recorded order permits a write
- [TST-GRD-002](#tst-grd-002) — 8.2 TST-GRD-002 Scope check before commit and push
- [ORA-GRD-002](#ora-grd-002) — 8.2.1 ORA-GRD-002 Paths outside the scope do not leave the machine
- [TST-GRD-003](#tst-grd-003) — 8.3 TST-GRD-003 Early merge and Acceptance checks
- [ORA-GRD-003](#ora-grd-003) — 8.3.1 ORA-GRD-003 Readiness agrees with the merge plan
- [TST-GRD-004](#tst-grd-004) — 8.4 TST-GRD-004 List of missing conditions
- [ORA-GRD-004](#ora-grd-004) — 8.4.1 ORA-GRD-004 The list is complete and read-only
- [TST-GRD-005](#tst-grd-005) — 8.5 TST-GRD-005 Notice about comment edits
- [ORA-GRD-005](#ora-grd-005) — 8.5.1 ORA-GRD-005 The notice appears before and during the review
- [TST-GRD-006](#tst-grd-006) — 8.6 TST-GRD-006 Traceability in the contract before approval
- [ORA-GRD-006](#ora-grd-006) — 8.6.1 ORA-GRD-006 The gap stops the contract before approval
- [TST-GRD-007](#tst-grd-007) — 8.7 TST-GRD-007 Unresolved findings need a reason
- [ORA-GRD-007](#ora-grd-007) — 8.7.1 ORA-GRD-007 A finding without a reason is not recorded
- [TST-GRD-008](#tst-grd-008) — 8.8 TST-GRD-008 The same reviewer reviews every HEAD
- [ORA-GRD-008](#ora-grd-008) — 8.8.1 ORA-GRD-008 The texts and the next step name one reviewer
- [TST-TEV-001](#tst-tev-001) — 9.1 TST-TEV-001 Test map
- [ORA-TEV-001](#ora-tev-001) — 9.1.1 ORA-TEV-001 Each test item has one state
- [TST-TEV-002](#tst-tev-002) — 9.2 TST-TEV-002 Results of one test run
- [ORA-TEV-002](#ora-tev-002) — 9.2.1 ORA-TEV-002 The file names what one run executed
- [TST-TEV-003](#tst-tev-003) — 9.3 TST-TEV-003 A requirement passes only with its own tests
- [ORA-TEV-003](#ora-tev-003) — 9.3.1 ORA-TEV-003 Other tests do not replace a mapped test
- [TST-TEV-004](#tst-tev-004) — 9.4 TST-TEV-004 Requirements of a test specification
- [ORA-TEV-004](#ora-tev-004) — 9.4.1 ORA-TEV-004 The frozen links decide the coverage
- [TST-RVO-001](#tst-rvo-001) — 10.1 TST-RVO-001 The reviewer writes the output
- [ORA-RVO-001](#ora-rvo-001) — 10.1.1 ORA-RVO-001 Only a completed form is a review
- [TST-RVO-002](#tst-rvo-002) — 10.2 TST-RVO-002 The record belongs to the unchanged output
- [ORA-RVO-002](#ora-rvo-002) — 10.2.1 ORA-RVO-002 A difference stops the record
- [TST-RVO-003](#tst-rvo-003) — 10.3 TST-RVO-003 The result names the limits of its origin
- [ORA-RVO-003](#ora-rvo-003) — 10.3.1 ORA-RVO-003 An equal digest does not raise the confidence
- [TST-AID-001](#tst-aid-001) — 11.1 TST-AID-001 A command reads the identifiers from the records
- [ORA-AID-001](#ora-aid-001) — 11.1.1 ORA-AID-001 Both forms give the same values
- [TST-AID-002](#tst-aid-002) — 11.2 TST-AID-002 A difference stops and names its cause
- [ORA-AID-002](#ora-aid-002) — 11.2.1 ORA-AID-002 A difference stops before the command
- [TST-AID-003](#tst-aid-003) — 11.3 TST-AID-003 The runtime calculates digests and forms
- [ORA-AID-003](#ora-aid-003) — 11.3.1 ORA-AID-003 A calculated digest equals the digest of the bytes
- [TST-AID-004](#tst-aid-004) — 11.4 TST-AID-004 The instructions need no copied identifier
- [ORA-AID-004](#ora-aid-004) — 11.4.1 ORA-AID-004 No instruction asks for a copied identifier
- [TST-RUN-001](#tst-run-001) — 12.1 TST-RUN-001 The Plan input comes from the traceability matrix
- [ORA-RUN-001](#ora-run-001) — 12.1.1 ORA-RUN-001 The form gives a complete Plan
- [TST-RUN-002](#tst-run-002) — 12.2 TST-RUN-002 One command runs the mechanical steps
- [ORA-RUN-002](#ora-run-002) — 12.2.1 ORA-RUN-002 Both ways give the same results
- [TST-RUN-003](#tst-run-003) — 12.3 TST-RUN-003 The command stops for another role and continues later
- [ORA-RUN-003](#ora-run-003) — 12.3.1 ORA-RUN-003 A run continues and repeats nothing
- [TST-RUN-004](#tst-run-004) — 12.4 TST-RUN-004 The actions are visible before and after the run
- [ORA-RUN-004](#ora-run-004) — 12.4.1 ORA-RUN-004 The preview writes nothing
- [TST-APR-001](#tst-apr-001) — 13.1 TST-APR-001 The owner can read the request
- [ORA-APR-001](#ora-apr-001) — 13.1.1 ORA-APR-001 The request is complete and shows no SHA
- [TST-APR-002](#tst-apr-002) — 13.2 TST-APR-002 The owner can open the complete contract
- [ORA-APR-002](#ora-apr-002) — 13.2.1 ORA-APR-002 The link shows exactly the approved bytes
- [TST-APR-003](#tst-apr-003) — 13.3 TST-APR-003 The approval of User Review permits its merge
- [ORA-APR-003](#ora-apr-003) — 13.3.1 ORA-APR-003 Only the named merge needs no other reply
- [TST-APR-004](#tst-apr-004) — 13.4 TST-APR-004 The owner answers with a button
- [ORA-APR-004](#ora-apr-004) — 13.4.1 ORA-APR-004 Only the answer of the exact dialog approves the plan
- [TST-APR-005](#tst-apr-005) — 13.5 TST-APR-005 A wrong or long summary is reported early
- [ORA-APR-005](#ora-apr-005) — 13.5.1 ORA-APR-005 Every early check gives the reason
<!-- heading-map:end -->


<a id="test-purpose"></a>
## 1 Test purpose

Define reproducible conditions and expected results independently of implementation details.

<a id="test-conditions-and-oracles"></a>
## 2 Test conditions and oracles

<a id="tst-rt-001"></a>
<a id="tst-rt-001-project-profile-validation"></a>
### 2.1 TST-RT-001 Project profile validation

**Setup and action:** Run `project status` with a valid, missing, and malformed `.agent/project.json` profile; inspect repository files before and after each invocation.

<a id="ora-rt-001"></a>
<a id="ora-rt-001-expected-result"></a>
#### 2.1.1 ORA-RT-001 Expected result

The valid profile reports `READY`; missing or malformed profiles report `UNAVAILABLE` with nonzero status. No case creates, repairs, or rewrites profile state.

<a id="tst-rt-002"></a>
<a id="tst-rt-002-context-routing"></a>
### 2.2 TST-RT-002 Context routing

**Setup and action:** Run `context show` for open, closed, and missing Issues; approved, unapproved, stale, or unverifiable ADC pointers; and absent, valid, stale, or malformed frozen bindings.

<a id="ora-rt-002"></a>
<a id="ora-rt-002-expected-result"></a>
#### 2.2.1 ORA-RT-002 Expected result

Results expose bounded identity and digest fields without issue/comment bodies or workspace paths. Every case is read-only and does not re-resolve a frozen base or create a binding.

[ORA-RT-035](#ora-rt-035) gives the result for local paths.

<a id="tst-rt-003"></a>
<a id="tst-rt-003-document-owner-validation"></a>
### 2.3 TST-RT-003 Document owner validation

**Setup and action:** Run `docs validate` on valid, wrong-tree, missing, and malformed local document links, then run `docs format --check` on clean and drifted documents.

<a id="ora-rt-003"></a>
<a id="ora-rt-003-expected-result"></a>
#### 2.3.1 ORA-RT-003 Expected result

Valid docs pass; broken links and traceability fail with bounded errors. Format check reports drift without changing bytes.

<a id="tst-rt-004"></a>
<a id="tst-rt-004-feature-branch-base-selection"></a>
### 2.4 TST-RT-004 Feature branch base selection

**Setup and action:** Use `work base` and `work branch` with a valid same-repository base, then an invalid or foreign branch.

<a id="ora-rt-004"></a>
<a id="ora-rt-004-expected-result"></a>
#### 2.4.1 ORA-RT-004 Expected result

The exact selected ref is retained and an invalid selection is rejected before branch mutation.

<a id="tst-rt-005"></a>
<a id="tst-rt-005-expected-base-sha-mismatch"></a>
### 2.5 TST-RT-005 Expected base SHA mismatch

**Setup and action:** Advance the remote base after the caller records its expected full SHA.

<a id="ora-rt-005"></a>
<a id="ora-rt-005-expected-result"></a>
#### 2.5.1 ORA-RT-005 Expected result

Resolution fails closed and leaves the current branch, worktree, and binding untouched.

<a id="tst-rt-006"></a>
<a id="tst-rt-006-workspace-binding"></a>
### 2.6 TST-RT-006 Workspace binding

**Setup and action:** Use `work bind` and `work recover` with valid, mismatched, and stale binding subjects. Move the remote base after the binding, and run `work recover` again. Delete or omit the immutable ExecutionBinding file and invoke `work recover`; also provide only a current branch/base tuple with no independent evidence for the original initial HEAD.

<a id="ora-rt-006"></a>
<a id="ora-rt-006-expected-result"></a>
#### 2.6.1 ORA-RT-006 Expected result

A binding is created only for the validated clean workspace and exact base; existing valid bindings are reused.

`work recover` validates and checkpoints an existing immutable binding file; it never synthesizes a missing frozen tuple. It does not read a PR. A moved remote base blocks it, and the binding stays unchanged. Without independent evidence for the original base, branch, worktree, and initial HEAD, `work recover` blocks with a reason and never infers the identity from the current branch or `main`. The `work-checkpoint` Skill reports this case as `BLOCKED_BINDING_PROVENANCE_MISSING`; the runtime does not print that name.

<a id="tst-rt-007"></a>
<a id="tst-rt-007-review-pr-retryreadback"></a>
### 2.7 TST-RT-007 Review PR retry/readback

**Setup and action:** Simulate no candidate, one matching open PR, an ambiguous result, and a lost create response.

<a id="ora-rt-007"></a>
<a id="ora-rt-007-expected-result"></a>
#### 2.7.1 ORA-RT-007 Expected result

Creation is followed by exact API readback; retries reuse one matching PR and ambiguity never creates duplicates.

<a id="tst-rt-008"></a>
<a id="tst-rt-008-contract-byte-identity"></a>
### 2.8 TST-RT-008 Contract byte identity

**Setup and action:** Validate, publish, verify, and restore a bounded ADC payload with exact bytes and named comment readback. For ordinary Issues with different numbers, test the canonical ADC_SUPERSEDE repair path with a valid pointer journal and a missing or body-mismatched named ADC comment. Bind the complete direct/list/direct observation, successor bytes, plan digest, and approval-scope digest, then mutate the observation before publication and assert zero writes.

Also reject bootstrap targets and the special Issues #57 and #63 of this repository, contradicting or duplicate kind labels, undecided kinds, corrupt or competing pointer records, and changed owner/subject data before any write.

<a id="ora-rt-008"></a>
<a id="ora-rt-008-expected-result"></a>
#### 2.8.1 ORA-RT-008 Expected result

The approved comment ID/SHA and bytes match; invalid or changed pointer records fail before writes. An ordinary-Issue successor repair appends a new exact ADC and pointer record only after separate exact ADC_SUPERSEDE authorization and unchanged direct/list/direct observations; the old comment and pointer history remain untouched. Every ordinary Issue uses the same route, and the special and bootstrap Issues remain excluded.

[ORA-RT-036](#ora-rt-036) gives the result of a restore over a local file.

<a id="tst-rt-009"></a>
<a id="tst-rt-009-contract-execution-authority"></a>
### 2.9 TST-RT-009 Contract execution authority

**Setup and action:** Exercise a current approved ADC, a superseded ADC, and an unapproved ADC through context and work readiness routes.

<a id="ora-rt-009"></a>
<a id="ora-rt-009-expected-result"></a>
#### 2.9.1 ORA-RT-009 Expected result

Only the exact current approved ADC authorizes implementation work; no caller boolean substitutes for approval.

<a id="tst-rt-010"></a>
<a id="tst-rt-010-review-and-delivery-evidence"></a>
### 2.10 TST-RT-010 Review and delivery evidence

**Setup and action:** Supply current and stale Verification, Acceptance, self-Audit, independent review, User Review, and Required Check records to the delivery gate. Cover `solo_owner` and external-reviewer modes. For `solo_owner`, make Ruleset inventory/effective-policy endpoints fail with 403 or remain unimplemented and assert Final Delivery makes no call to them. Verify normal `PASES_FINAL_DELIVERY_V3` has a null branch-policy digest and exact User Review/Required Check evidence. Verify V1 and V2 payload hashes remain unchanged.

For external-reviewer mode, retain its formal GitHub review and legacy branch-protection behavior without reading Ruleset inventory. Exercise the owner merge gate with valid V1/V2/V3 results and reject malformed schema/evidence shapes. Activation tests separately retain strict failure for Ruleset/policy 403.

<a id="ora-rt-010"></a>
<a id="ora-rt-010-expected-result"></a>
#### 2.10.1 ORA-RT-010 Expected result

Delivery accepts only records bound to the same current PR HEAD and keeps missing or stale P-ASES gates visible. Ordinary Final Delivery does not read or require Ruleset state; solo-owner readiness is represented by V3 without a Ruleset-policy digest. The owner merge gate accepts valid V3 and legacy V1/V2 shapes, but GitHub remains the final branch/merge-policy enforcer. Activation retains strict Ruleset/policy verification and fails closed on 403. Final Delivery performs no merge.

<a id="tst-rt-011"></a>
<a id="tst-rt-011-failure-logging-and-cleanup"></a>
### 2.11 TST-RT-011 Failure, logging, and cleanup

**Setup and action:** Trigger process timeout, a command that cannot start, GitHub failure, and atomic-write failure.

<a id="ora-rt-011"></a>
<a id="ora-rt-011-expected-result"></a>
#### 2.11.1 ORA-RT-011 Expected result

Secrets are redacted, temporary files are cleaned, and prior verified state remains intact.

<a id="tst-rt-012"></a>
<a id="tst-rt-012-observable-cli-results"></a>
### 2.12 TST-RT-012 Observable CLI results

**Setup and action:** Run `python -m p_ases --help`, inspect all 13 namespaces, and submit malformed/incomplete namespaced route inputs.

<a id="ora-rt-012"></a>
<a id="ora-rt-012-expected-result"></a>
#### 2.12.1 ORA-RT-012 Expected result

All 13 namespaces are present, retired flat commands are absent, and invalid route inputs fail with nonzero status.

<a id="tst-rt-013"></a>
<a id="tst-rt-013-data-and-api-formats"></a>
### 2.13 TST-RT-013 Data and API formats

**Setup and action:** Round-trip supported JSON payloads and reject unknown required fields or malformed API shapes.

<a id="ora-rt-013"></a>
<a id="ora-rt-013-expected-result"></a>
#### 2.13.1 ORA-RT-013 Expected result

Canonical schemas round-trip deterministically; incomplete transport responses fail closed.

<a id="tst-rt-014"></a>
<a id="tst-rt-014-security-and-privacy"></a>
### 2.14 TST-RT-014 Security and privacy

**Setup and action:** Inspect logs and persisted runtime state after fake API failures and validation errors.

<a id="ora-rt-014"></a>
<a id="ora-rt-014-expected-result"></a>
#### 2.14.1 ORA-RT-014 Expected result

No credentials or Issue bodies are emitted, and local state stays scoped to its owner.

<a id="tst-rt-015"></a>
<a id="tst-rt-015-error-and-boundary-cases"></a>
### 2.15 TST-RT-015 Error and boundary cases

**Setup and action:** Submit missing, malformed, stale, wrong-repository, and ambiguous inputs to their public runtime commands.

<a id="ora-rt-015"></a>
<a id="ora-rt-015-fail-closed-result"></a>
#### 2.15.1 ORA-RT-015 Fail-closed result

Every invalid boundary returns a nonzero bounded error before an unrelated local or GitHub mutation.

<a id="tst-rt-016"></a>
<a id="tst-rt-016-effective-branch-policy-assessment"></a>
### 2.16 TST-RT-016 Effective branch-policy assessment

**Setup and action:** Feed `assess_branch_policy` branch, legacy protection, effective rules, and Ruleset detail fixtures for exact `solo_owner` and `external_reviewer` policies. Vary missing sources, HTTP 403/404, duplicate Ruleset IDs/rules, branch scope, enforcement, source, bypass actors, Required Check contexts and App IDs, approval count, and force-push rule. Include legacy approvals of one with a valid `solo_owner` Ruleset requiring zero.

<a id="ora-rt-016"></a>
<a id="ora-rt-016-expected-result"></a>
#### 2.16.1 ORA-RT-016 Expected result

Policy status distinguishes `VERIFIED`, `NOT_CONFIGURED`, `UNAVAILABLE`, `UNVERIFIED`, and `MISMATCH` without treating forbidden reads as missing settings. Required Checks compare exact context/App ID pairs. A known legacy approval requirement remains an independent constraint and conflicting legacy/Ruleset values produce `MISMATCH`.

<a id="tst-rt-017"></a>
<a id="tst-rt-017-canonical-plan-and-write-boundary"></a>
### 2.17 TST-RT-017 Canonical plan and write boundary

**Scope:** The Admin commands accept only this repository, its owner, and its Activation Issue #57.

**Setup and action:** Build plans from fake GitHub responses and validate canonical plan digest round trips. Mutate every bound identity/evidence field, including repository/owner IDs, configured Activation Issue, ADC generation, setup-branch commit/generation, profile ref/digest, predecessor, and policy evidence. Verify a V2 plan may consume only its exact remote setup-branch HEAD and that `apply_ruleset_plan` rejects a file changed after owner-decision verification.

Simulate one POST, one PUT, zero-write NOOP, process death after successful POST/PUT, exact retry recovery, an unowned same-name Ruleset without intent, lost responses, direct/list/direct approval mismatch, an old policy-bound open setup PR followed by a new branch/plan/PR generation, and corruption after an exact V2 applied-record prefix. Verify external-reviewer inventory marks solo-owner policy `UNSUPPORTED` but blocks missing required checks. Inspect the fake transport's complete request sequence.

<a id="ora-rt-017"></a>
<a id="ora-rt-017-expected-result"></a>
#### 2.17.1 ORA-RT-017 Expected result

Plan digests change when any bound input changes, including setup generation. Activation does not create a V2 setup PR before policy verification. If an existing proposal's immutable policy binding is stale, the old PR stays unchanged and a new setup branch, plan, and PR bind the current policy.

Only a fresh exact V3 `RULESET_PLAN_APPLY` owner decision plus the owner-authenticated two-line approval on Issue #57, each named by its own comment ID, can reach the single managed Ruleset writer. Only `delivery consumer-activation-admin-apply` calls that writer. `delivery consumer-activation-ruleset-apply` returns `ADMIN_AUTH_REQUIRED` when a change is needed, and it writes no Ruleset.

A durable intent recovers the same exact Ruleset and approval after process death without a second POST/PUT; without intent, an unowned same-name Ruleset is rejected. An exact owned policy performs no write and requires no write approval. Historical V2 verification reads only through its bound applied-record ID while new issuance validates the full history. External-reviewer V1 reports the complete inventory and cannot be ACTIVE with missing required checks. Every ambiguous write result performs reads only and never triggers a second POST/PUT or rollback.

<a id="tst-rt-018"></a>
<a id="tst-rt-018-temporary-child-process-credential-isolation"></a>
### 2.18 TST-RT-018 Temporary child-process credential isolation

**Setup and action:** Use fake `gh` children and a subprocess recorder to inspect every argument, environment mapping, output stream, and client state. Device auth is the only mode: fake successful and failed `gh auth login` calls, verify the exact argv, owner-local interactive confirmation, mode-0700 one-time `GH_CONFIG_DIR`, authenticated owner identity, later API use of the same directory, and cleanup on normal return, exception, SIGINT, and handled SIGTERM. Verify PAT and every unsupported auth mode block before login or client creation.

Vary all four standard/enterprise token variables and the parent `GH_CONFIG_DIR`; assert ambient tokens are removed from isolated children and parent/default `gh` state is byte-for-byte unchanged. Cover identity/admin mismatch, 401/403/429/5xx, incomplete reads, stale plan, remote marker, non-TTY, declined confirmation, and failed device login as zero Ruleset writes, plus ambiguous request recovery as read-only. Inspect `os.environ`, unrelated child environments, temporary files, logs, and object representation during and after the device session.

<a id="ora-rt-018"></a>
<a id="ora-rt-018-expected-result"></a>
#### 2.18.1 ORA-RT-018 Expected result

Only the `gh api` child process inside an active owner-verified device session receives Admin access through its private per-command `GH_CONFIG_DIR`, with ambient token variables removed. The normal parent `gh` environment, configuration, and unrelated children remain unchanged. PAT, App, Network-secret, ordinary credential, SDK, direct REST, and alternate writer routes are unavailable. The device OAuth token exists only in its private temporary GitHub CLI config while the session is active; cleanup removes that directory but does not revoke the GitHub-side grant.

Cloud, hosted, CI, SSH/remote, noninteractive, declined-confirmation, or unknown-control contexts block before Admin reads/writes. Normal return, API error, exception, SIGINT, and handled SIGTERM clear client bindings and remove only the private device config. Same-OS-user subprocesses are not a strong sandbox. Identity/admin mismatch, 401/403/429/5xx, incomplete read, stale plan, and unavailable device login cause zero Ruleset writes; an interrupted or ambiguous write follows durable-intent recovery and never triggers a second POST/PUT.

<a id="tst-rt-019"></a>
<a id="tst-rt-019-exact-chat-approval-v3-history-and-transport-boundary"></a>
### 2.19 TST-RT-019 Exact chat approval, V3 history, and transport boundary

**Setup and action:** Build owner decisions and User Review decisions of V1, V2, V3, and V4 in one predecessor chain. Bind the exact repository, Issue, operation, subject, plan SHA, approval-scope SHA, optional PR and HEAD, owner actor, channel, and immediate predecessor. Read each record directly, in the full list, and directly again. Compare the canonical bytes, the owner and repository IDs, the URLs, and the creation and update times.

Use a wrong actor or source, an unknown channel or field, a changed scope, a duplicate, a replay across versions, a stale subject, a missing page, an edit, a deletion, and a broken predecessor. Use text that only mentions a schema, and an unknown or malformed record at the carrier position.

Inspect every GitHub request. Check that no SDK, connector, or direct HTTP client is used. Check that Issues, PRs, comments, reviews, checks, Actions, Rulesets, merges, labels, and closure go through `gh` in `github.py`, and that request JSON goes to stdin. Check that repository fetch, push, and object reads use the Git boundary.

Run `delivery owner-authorize-commit` without a plan, with standard input, with a consent flag, and with a consent file. Lose the response of the decision POST. For the V3 grant code, use an exact approval, an unclear answer, assistant text, a wrong role, another conversation, and changed wording or scope.

For `RULESET_PLAN_APPLY`, use a canonical plan without blockers, its exact decision, and the two-line comment on Issue #57 of this repository. Vary the Issue, repository, actor, body, and plan, omit or repeat the comment, and return 403. Repeat with an exact owned policy.

For User Review, vary the session, Readiness, ADC, PR HEAD, feedback digest, plan, scope, and predecessor. Use valid old V4→V5 pairs and Recovery V1 control records, and run `start`, `sync`, and `status` for a new session without a decision. Then add one exact V4 decision of the current session, or one V5 decision. Save the result and run Final Delivery again.

For a merge, use a stale HEAD, a failed gate, a wrong PR, repository, or target, and an actor who is not the owner. Lose the merge response and resume.

<a id="ora-rt-019"></a>
<a id="ora-rt-019-expected-result"></a>
#### 2.19.1 ORA-RT-019 Expected result

Ordinary Issues write V4 decisions with the channel `operator_reported_cli_v1`. V1, V2, and V3 (`chat_confirmed_gh_v1`) decisions stay readable with unchanged bytes, and no command writes V3 for a new operation. A record reports an approval; it is not a signed proof of the chat. No flag, file, or standard input replaces the approval. Without a direct user message of the same conversation, the V3 grant code returns `CHAT_PROVENANCE_UNAVAILABLE` and writes nothing. Each commit reads the live subject and the authenticated owner again before its single append.

The owner, the repository, the GitHub actor, the URLs, the operation, and the predecessor are checked independently. The read-only verifier can be another account than the owner. Text that only mentions a schema is ignored, and an invalid record at the carrier position blocks. GitHub API access stays in `github.py`, with the Admin login of `admin_auth.py` as the only other `gh` call. No Git command replaces a GitHub API read.

A Ruleset write requires both the exact owner decision and the exact Issue #57 comment. Any difference or a 403 causes zero Ruleset writes, and an exact owned policy is a zero-write `NOOP`.

A User Review without a decision of the current session stays `PENDING`, keeps its session, and writes no approval or change request. One exact V4 decision gives `APPROVED`; a V5 decision never does. The decision must be created later than the session start.

The first decision in the history of the pull request names no predecessor, and each later one names the decision directly before it, also across sessions. The result is saved as `PASES_USER_REVIEW_RESULT_V2`. Feedback without that carrier must equal the bound digest, and no unresolved thread or later feedback may remain. Final Delivery reads the history and snapshot again and reproduces the exact result. Invalid or incomplete evidence is `BLOCKED`.

Each merge needs the exact plan and current gates of its HEAD, and the approval of one merge never permits another merge. A lost response is resolved only by reads, and no second decision or merge request is sent.

<a id="tst-rt-020"></a>
<a id="tst-rt-020-sealed-execution-adoption-records"></a>
### 2.20 TST-RT-020 Sealed execution adoption records

**Scope:** The adopted execution belongs only to the closed Issue #63 and its PR #64. Its records stay readable. The commands require that Issue to be open, so they stop, and no new operation can use them.

**Setup and action:** Use `tests/test_execution_adoption.py` and `tests/test_p_ases_cli.py`. Read a sealed adoption with its plan, owner decision, journal, epoch, attachment, and PRBinding. Change the operation ID, scope, order, owner decision, subject fields, Issue URLs, and comment times. Let the GitHub publication time differ from the time in the payload. Use a plan with an unknown, missing, or duplicate field, and apply an exact plan without its owner decision. Use unverified local files and a linked state folder. Retry an exact application, and lose a write response.

<a id="ora-rt-020"></a>
<a id="ora-rt-020-expected-result"></a>
#### 2.20.1 ORA-RT-020 Expected result

A valid record set reads as one Intent followed by one Applied, with `historical_binding_provenance=UNVERIFIED`. The base and the observed PR HEAD stay separate values. The payload time and the GitHub time are separate clocks, but the GitHub creation and update times must be equal. A changed or misordered record, an unverified local file, or a linked folder blocks before a write. An exact retry and a lost response are resolved by reads without a second POST. Ordinary V1 Bindings keep their bytes and their rules.

A plan with an unknown, missing, or duplicate field is refused. Without the exact owner decision, nothing is written. The saved plan must match its epoch. An adoption grants no User Review, Ruleset, Activation, or merge approval.

<a id="tst-rt-021"></a>
<a id="tst-rt-021-adopted-epoch-adc-successor-refresh"></a>
### 2.21 TST-RT-021 Adopted epoch ADC successor refresh

**Scope:** The adopted execution belongs only to the closed Issue #63 and its PR #64. Its records stay readable. The commands require that Issue to be open, so they stop, and no new operation can use them.

**Setup and action:** Use `tests/test_execution_adoption.py` and `tests/test_p_ases_cli.py`. Refresh an adopted epoch with an approved successor ADC, repeat it, and remove only the checkpoint. Run it without a successor, before the Phase generation of the successor is applied, and with another Issue number. Read the Phase evidence through the newest PRBinding.

<a id="ora-rt-021"></a>
<a id="ora-rt-021-expected-result"></a>
#### 2.21.1 ORA-RT-021 Expected result

The refresh appends one PRBinding V3 with the same adoption ID and one V2 checkpoint that names the unchanged epoch. A completed retry is `NOOP`. When only the checkpoint is missing, only the checkpoint is written. Another Issue number is refused before the refresh. The newest PRBinding gives the current ADC, and the epoch keeps its original ADC fields and bytes.

Before the Phase generation of the successor ADC is applied, verification reports `ADC_REFRESH_PENDING_PHASE_REBASELINE`. After that and before the refresh, it reports `ADC_REFRESH_REQUIRED`. Without a successor, the refresh is a `NOOP`, and a missing checkpoint history blocks. Only the refresh command can connect two ADC generations. An invalid, backward, edited, or drifted state blocks and changes no earlier record.

<a id="tst-rt-022"></a>
<a id="tst-rt-022-versioned-independent-review-provenance-confidence"></a>
### 2.22 TST-RT-022 Versioned Independent Review provenance confidence

**Setup and action:** Build V1, V2, and V3 Independent Review records for the same exact verification subject. Verify V1/V2 canonical bytes and digests remain unchanged. For V3, test all host IDs absent, each ID absent independently, all IDs present and matching, a mismatching available implementation binding, malformed IDs, and a spawn/reviewer identity equal to the implementation context.

Exercise exact review-unit coverage, missing/duplicate/unknown/non-PASS units, V3 read/write, exact-subject Readiness with `LIMITED` confidence and all other gates passing, stale subject, implementation-context reviewer, unresolved A/B finding, reviewer-designated blocking C, nonblocking unresolved C with a reason, and non-PASS verdict. Verify legacy V1/V2 remain readable but cannot satisfy current Readiness without child-authored review-unit coverage.

Test `audit independent` ingestion of an unchanged child-authored V2 context artifact with exact and incomplete unit sets, empty/partial/full canonical provenance, and typed C decisions.

<a id="ora-rt-022"></a>
<a id="ora-rt-022-expected-result"></a>
#### 2.22.1 ORA-RT-022 Expected result

V1/V2 records round-trip with their original schema, digest, and bytes. A valid joined-child V2 context with exact current review-unit coverage is persisted as `PASES_INDEPENDENT_REVIEW_V3`; missing host IDs yield `LIMITED`, a complete matching set yields `HIGH`, and missing IDs alone do not prevent Readiness PASS. The V3 artifact includes every required item exactly once with evidence and a typed C blocking decision.

Missing/duplicate/unknown/failed units, unresolved A/B findings, unresolved reviewer-designated blocking C findings, malformed IDs, an available binding mismatch, a known implementation-context identity, stale subject, failed/unknown child outcome, or non-PASS verdict remain non-passing. Legacy V1/V2 review records remain readable but do not establish complete child-authored coverage for current Readiness. V3 does not claim host authenticity or replace actual host spawn/join and child-result requirements.

<a id="tst-rt-023"></a>
<a id="tst-rt-023-independent-review-result-ingestion-with-optional-host-ids"></a>
### 2.23 TST-RT-023 Independent Review result ingestion with optional host IDs

**Setup and action:** Provide the runtime with an unchanged, child-authored V2 context artifact bound to the current repository, Issue, PR, approved ADC, HEAD, full diff, checklist, and test evidence. Include one `review_units` row for every ADC requirement and Reviewer Checklist ID, each with status and evidence references. Model a host that has actually spawned and joined a native child, then ingest valid results with all host IDs absent, each optional ID absent in turn, and all IDs available and matching.

Record the raw artifact bytes before and after ingestion, persisted V3 fields, confidence and missing-ID report, and Readiness result. Cross-check that the host lifecycle—not the runtime fixture—is exercised by [TST-UR-007](pases-lifecycle-tests.md#tst-ur-007) and [TST-UR-008](pases-lifecycle-tests.md#tst-ur-008). Also inject no child result, unknown spawn/join outcome, a known implementation-context identity, a mismatching available binding, malformed or stale evidence, missing/duplicate/extra/failed review units, reviewer-designated blocking C, and non-PASS verdict.

<a id="ora-rt-023"></a>
<a id="ora-rt-023-expected-result"></a>
#### 2.23.1 ORA-RT-023 Expected result

For a valid joined-child result, runtime ingestion accepts missing optional host IDs, preserves the raw result unchanged, stores `PASES_INDEPENDENT_REVIEW_V3` with `LIMITED` confidence and the complete child-authored review-unit set, and reports each missing ID. A complete matching set yields `HIGH`. Missing IDs do not mean the review was skipped; the host must still perform and verify the actual spawn, join, and child-result handoff as required by TST-UR-007/008. With all other exact-subject gates passing, `LIMITED` alone does not block Readiness.

No result, failed or unknown spawn/join, known implementation-context identity, mismatch, stale or malformed evidence, incomplete review-unit coverage, failed unit, unresolved blocking finding, or non-PASS verdict remains non-passing and cannot advance the lifecycle.

<a id="tst-rt-024"></a>
<a id="tst-rt-024-strict-phase-restart-authorization-parsing"></a>
### 2.24 TST-RT-024 Strict Phase restart authorization parsing

**Setup and action:** Parse the exact marker block from approved ADC byte fixtures. Exercise one valid canonical block and fenced, missing, duplicated, extra-field, duplicate-key, reordered/noncanonical JSON, wrong schema, wrong target, wrong transition, wrong application count, empty/overlong/control-character reason, stale pointer, and invalid UTF-8 cases. Confirm the parser binds the payload digest to the complete ADC digest and never scans technical Issue comments or arbitrary English prose for permission.

Verify the artifact-impact parser maps `Test Oracles and traceability:` to the same constrained test-oracle path validation as `Testing:`. Verify Phase Decision V1 bytes remain unchanged; history collection recognizes reserved V1/V2 decision markers and malformed restart marker candidates, including separated comment hyphens, blocks edited bodies, authenticates comment authors, and uses exact serializer bodies. With no restart marker, test that malformed reserved V1/V2 blocks fail, canonical orphan V2 fails, and valid V1-only history remains on the ordinary generation.

Historical V2 replay verification must reject nonexistent declared blobs, incorrect committed SHA-256 values, unauthorized skip reasons, and invalid READY traceability; load authorized skipped spec/design targets from the receipt commit; ignore unrelated test source links outside current requirement rows; and accept a genuine current-generation receipt chain.

<a id="ora-rt-024"></a>
<a id="ora-rt-024-expected-result"></a>
#### 2.24.1 ORA-RT-024 Expected result

Only one unique canonical marker outside fenced code in the current approved ADC yields a typed authorization. All malformed, ambiguous, stale, out-of-scope, or prose-only inputs fail closed before any GitHub write.

The existing phase artifact-impact parser also accepts `Test Oracles and traceability:` as the test-oracle role label. It maps to the same exact `docs/testing/` path validation as `Testing:` and does not alter document-role semantics. A restart Applied record activates `PASES_PHASE_DECISION_V2`; history collection recognizes reserved V1/V2 decision candidates and malformed restart marker candidates through direct/list/direct readback, including leading whitespace and separated comment hyphens, and rejects malformed, edited, or unauthored records.

Current-generation lookup performs the verified read even when its initial candidate set is empty, compares the initially enumerated candidate IDs/bodies with its verified readback, and blocks if evidence appears or disappears between those reads. With no restart record, malformed decision candidates and canonical orphan V2 fail closed while valid V1-only history remains compatible.

Before a later phase label can produce NOOP, every historical V2 receipt is rechecked against ADC-declared artifacts, the recorded commit's regular blobs and SHA-256 values, ADC skip reasons, and the READY traceability validator. Authorized skipped spec/design targets are read from that receipt commit; executable sources are fetched only for current ADC requirement rows. READY lookup binds V2 to the Applied ID and digest. The preceding V1 serializer remains byte-for-byte unchanged.

<a id="tst-rt-025"></a>
<a id="tst-rt-025-local-admin-guard"></a>
### 2.25 TST-RT-025 Local Admin guard

**Setup and action:** Use fake GitHub, Git, and Admin clients. Exercise all scoped CLI and direct-runtime live Activation/Ruleset entrypoints under local interactive Codex, local interactive Claude Code and an owner-controlled local VM with the same typed local-host confirmation, then under Cloud, hosted, CI, SSH/remote, noninteractive, declined confirmation and unknown contexts. Vary authenticated actor, repository Admin permission, current ADC, branch HEAD, and complete policy reads.

For Admin children inspect argv and environment for a fresh private GH_CONFIG_DIR and removal of all four ambient token names; inject 401, 403, 404 with incomplete and complete policy sources, 429, 5xx, malformed JSON and incomplete pagination. Attempt ordinary credential, PAT, App, network-secret, SDK, direct REST and second-writer fallbacks. Verify that the Ruleset plan and the setup PR need separate approvals. Record every GitHub method, Admin child, approval path and write.

<a id="ora-rt-025"></a>
<a id="2251-ora-rt-025-expected-result"></a>
<a id="ora-rt-025-expected-result"></a>
#### 2.25.1 ORA-RT-025 Expected result

Only the three owner-controlled local interactive contexts with explicit confirmation, the authenticated owner and a fully verified current Admin policy read proceed through the same guard. Cloud, hosted, CI, remote, noninteractive and unknown contexts stop before a write. Admin children use the isolated device config and receive none of the four ambient token variables; no fallback or alternate API writer is attempted. Incomplete reads and 401/403/429/5xx are unavailable.

A legacy-protection 404 is NOT_CONFIGURED only with complete consistent repository, actor, branch, effective-rule and Ruleset readback. A current exact plan and separate RULESET_PLAN_APPLY decision are required before the sole Ruleset writer; Setup PR merge requires separate exact-HEAD PR_MERGE authority. A missing approval, a stale subject, or any blocker yields zero Ruleset, PR, Activation, and Issue writes.

<a id="tst-rt-033"></a>
<a id="233-tst-rt-033-issue-79-exact-correction-and-merge-boundaries"></a>
<a id="tst-rt-033-exact-verification-rework-and-merge-boundaries"></a>
### 2.26 TST-RT-033 Exact verification rework and merge boundaries

**Setup and action:** Using `tests/test_verification_rework.py`, inject pending Intent after a successful label write, executor A/B handoff and successor recovery without a repeated PUT, repeated advance at the same HEAD, outsider comments (malformed rework and fake User Review markers), foreign Verification Plan digest/repository/ADC comment, missing normative Oracle/Test trace, synthetic FAIL without live check/evidence corroboration, wrong PR HEAD, three completed corrections, lost POST/PUT responses and changed Phase receipts.

Use `tests/test_issue79_generic_merge.py` to mutate a frozen target base and recomputed Final Delivery after plan approval; exercise the generic merge adapter without issuing a real remote merge. Use `tests/test_owner_authorization.py` for the setup PR of Issue #57 with a V3 decision, and for the fixed PR of Issue #63. Exercise `tests/test_review_triage.py` against V3/V2 finding schemas and the readiness blocking predicate.

<a id="ora-rt-033"></a>
<a id="2331-ora-rt-033-expected-result"></a>
<a id="ora-rt-033-expected-result"></a>
#### 2.26.1 ORA-RT-033 Expected result

Only a matching approved subject and trusted actor may add one rework Intent, one complete-label PUT and one Applied. A missing Applied forbids ordinary advance until exact recovery; no second PUT occurs after uncertainty. Existing sessions, expired HEAD, foreign evidence, and excess cycles block. Optional D never blocks by its severity; historical review bytes do not change. An authenticated owner PR_MERGE comment must not invalidate previously approved exact User Review feedback; an ordinary post-approval human question must.

A changed base/Final Delivery blocks ordinary PR merge before any attempt record or API mutation. Old merge records of the special Issues #57 and #63 stay readable.

The merge route of the Activation Issue #57 of this repository does not change. Its setup PR needs an exact V3 decision and the setup gate of the exact HEAD, and a V4 decision is refused. Only a setup plan that skips the Ruleset and an exception merge use a V4 decision. The route of Issue #63 accepts only PR #64 and needs an open Issue and an open PR. Both are closed, so the route sends no merge request.

<a id="tst-rt-026"></a>
<a id="226-tst-rt-026-issue-71-epoch-3-cli-and-generation-reader"></a>
<a id="tst-rt-026-execution-epoch-reset-command"></a>
### 2.27 TST-RT-026 Execution epoch reset command

**Setup and action:** Use `tests/test_p_ases_cli.py` and `tests/test_epoch_lifecycle.py`. Parse `issue phase-epoch-rebaseline`, and run it for two Issue numbers with one canonical reset marker in the current ADC. Repeat it with `--restore-local`.

Use a missing or duplicate marker, broken JSON, a stale ADC, a malformed local epoch or attachment, a wrong branch or base, and a duplicate or edited journal comment. Use a Phase receipt of an earlier generation. Check the exit status and the reason.

<a id="ora-rt-026"></a>
<a id="2261-ora-rt-026-expected-result"></a>
<a id="ora-rt-026-expected-result"></a>
#### 2.27.1 ORA-RT-026 Expected result

The command sends every Issue number to the same reset operation. The marker of the current ADC gives the authority, not the number. An invalid marker or subject returns `BLOCKED` with a reason and a nonzero status before a write. The command never selects a V1 Binding or an adopted execution as the new epoch. `--restore-local` writes nothing to GitHub. A receipt of an earlier generation is refused.

<a id="tst-rt-030"></a>
<a id="230-tst-rt-030-combined-adc-receipts-and-issue-71-user-review-identity"></a>
<a id="tst-rt-030-combined-adc-receipts-and-solo-owner-identity"></a>
### 2.28 TST-RT-030 Combined ADC receipts and solo-owner identity

**Setup and action:** Start User Review and create an owner authorization plan for an ordinary Issue in `solo_owner` mode. Vary the current ADC pointer, the profile, the owner, the verifier, the PR number, author, base, and HEAD, the Issue Phase, the session, Readiness, and feedback. Use a GitHub client that can write as the verifier.

Supply the same profile with LF and with CRLF line ends, with one bare CR, and with other changed content.

Executable tests: `tests/test_user_review_cli.py` and `tests/test_owner_authorization.py`.

<a id="ora-rt-030"></a>
<a id="2301-ora-rt-030-expected-result"></a>
<a id="ora-rt-030-expected-result"></a>
#### 2.28.1 ORA-RT-030 Expected result

Both commands use the exact current approved ADC and do not accept an older one. The verifier must be the dedicated read-only client, and its identity is never approval evidence. Each changed subject field blocks before a write. No rule depends on the Issue number.

LF and CRLF profiles have the same canonical SHA-256. The digest changes CRLF to LF and nothing else. A bare CR is rejected, and any other changed byte gives another digest.

<a id="tst-rt-031"></a>
<a id="231-tst-rt-031-issue-71-timestamp-continuation-context-read"></a>
<a id="tst-rt-031-timestamp-pins-in-a-context-read"></a>
### 2.29 TST-RT-031 Timestamp pins in a context read

**Setup and action:** Run `context show` for an Issue with an active epoch, a completed V3 rework, and a current approved ADC. Use an ADC with the compatible timestamp marker for V2 records ([ORA-F01-105](pases-lifecycle-tests.md#ora-f01-105)) and one without it.

Vary the current pointer, the predecessor declaration and its optional `(N bytes)` suffix, the origin identity, the event times, the labels, the branch, the PR, and the binding and checkpoint digests. Count the reads of older ADC bodies and all GitHub writes.

<a id="ora-rt-031"></a>
<a id="2311-ora-rt-031-expected-result"></a>
<a id="ora-rt-031-expected-result"></a>
#### 2.29.1 ORA-RT-031 Expected result

Only the exact current ADC comment, the immutable origin, valid event times, a supported Phase label, and the bound PR give a current state. Any mismatch gives a bounded blocked or stale state. The command reads no older ADC body and writes nothing. [ORA-RT-035](#ora-rt-035) gives the rule for local workspace paths.

<a id="tst-rt-032"></a>
<a id="232-tst-rt-032-bounded-and-sanitized-github-api-child-timeout"></a>
<a id="tst-rt-032-bounded-and-sanitized-github-api-child-timeout"></a>
### 2.30 TST-RT-032 Bounded and sanitized GitHub API child timeout

**Setup and action:** Mock both `GitHub.request()` and `GitHub._graphql()` `subprocess.run` calls to capture the timeout and raise `TimeoutExpired` containing synthetic token, query, variables, payload, stdout, and stderr text. Verify both children receive exactly the configured finite timeout; REST errors name only the HTTP method, validated endpoint, and timeout, while GraphQL errors name the operation and timeout. Ensure messages and chained exception output exclude all synthetic private text. Assert neither path retries.

Exercise a real helper process in a bounded subprocess test to confirm standard-library timeout handling terminates and reaps the child and returns promptly. The test observes the process from the parent, so its result does not depend on how fast the child starts. A child that ends by itself makes the test fail.

<a id="ora-rt-032"></a>
<a id="2321-ora-rt-032-expected-result"></a>
<a id="ora-rt-032-expected-result"></a>
#### 2.30.1 ORA-RT-032 Expected result

Every GitHub API child, including REST and GraphQL, has the fixed 30-second bound. Timeout becomes a sanitized `GitHubError`; no credential, payload, query, variables, stdout/stderr, timeout detail, or chained exception diagnostic escapes, and no request is blindly retried.

<a id="tst-rt-035"></a>
<a id="tst-rt-035-context-results-without-a-local-path"></a>
### 2.31 TST-RT-035 Context results without a local path

**Setup and action:** Use `tests/test_issue_phases.py` and `tests/test_cli_project_context.py`. Run `context show` for each state: bound, stale in the same workspace and in another one, bound elsewhere, active epoch, adopted epoch, not bound, and each failure. Let a failure contain the root path in the plain form and in the form with doubled backslashes.

<a id="ora-rt-035"></a>
<a id="ora-rt-035-expected-result"></a>
#### 2.31.1 ORA-RT-035 Expected result

No result contains the root path or the recorded workspace path. `STALE_BINDING` gives the correct value of `workspace_matches`. The other fields, the states, and the exit codes do not change, and no local record changes.

<a id="tst-rt-036"></a>
<a id="tst-rt-036-contract-restore-without-loss"></a>
### 2.32 TST-RT-036 Contract restore without loss

**Setup and action:** Use `tests/test_adc_intake.py`. Restore a published contract to a missing file, a file with the same bytes, and a file with other bytes, with and without `--replace`. Use an existing backup with the same bytes and with other bytes, a symbolic link, and a folder as the destination. Change the destination after the first read, create it after the check, and make the write of the backup and of the destination fail.

<a id="ora-rt-036"></a>
<a id="ora-rt-036-expected-result"></a>
#### 2.32.1 ORA-RT-036 Expected result

Only a missing file and an explicit replacement change the destination. A replacement has a verified backup with the old bytes. The same bytes give a success without a write. Every other case keeps the destination byte for byte, leaves no temporary file, and returns exit code 2 with a reason. `changed` and `backup` describe the writes correctly.

<a id="tst-f01-205"></a>
<a id="tst-f01-205-two-approval-comments-of-a-ruleset-write"></a>
### 2.33 TST-F01-205 Two approval comments of a Ruleset write

**Setup and action:** Use `tests/test_p_ases_cli.py`, `tests/test_issue_neutral_authority.py`, and `tests/test_ruleset_management.py` with a fake GitHub that has the V3 decision and the two-line approval in separate comments. Run `consumer-activation-admin-apply` from the CLI to the write request. Then omit each ID, exchange the IDs, and use another plan, another Issue, a V1 or V2 decision, and an edited or repeated comment.

<a id="ora-f01-205"></a>
<a id="ora-f01-205-expected-result"></a>
#### 2.33.1 ORA-F01-205 Expected result

The correct two IDs give one write request and an applied record with the ID of the two-line approval. Each other case gives the status of [REQ-F01-205](../specs/workflow-spec.md#req-f01-205) with exit code 2, no login, and no write. `consumer-activation-ruleset-apply` never writes. An unchanged Ruleset needs no approval.

<a id="tst-f01-206"></a>
<a id="tst-f01-206-list-of-administrator-logins"></a>
### 2.34 TST-F01-206 List of administrator logins

**Setup and action:** Use `tests/test_p_ases_cli.py`, and `tests/test_deferred_issue_close.py` for `delivery finalize`. Find every use of the name `temporary_admin_client` in the syntax tree of the runtime, and the operation that contains each call. Compare the calls with the table of the specification. Add a direct call and an indirect use in a copy of the source and compare again. Run the conditional operations with each value of their condition.

<a id="ora-f01-206"></a>
<a id="ora-f01-206-expected-result"></a>
#### 2.34.1 ORA-F01-206 Expected result

The calls and the table are equal, no other use exists, and each added use is found. Each conditional operation opens a session only when its condition is true.

<a id="tst-f01-207"></a>
<a id="tst-f01-207-close-of-an-issue-after-its-activation"></a>
### 2.35 TST-F01-207 Close of an Issue after its Activation

**Setup and action:** Run `delivery finalize` from the command line entry with a fake GitHub and several Issue numbers. Do not replace the proof functions. Replace only the administrator login, the local Git state, and the Ruleset reads. Use V2 and V3, this repository, and another repository for V3.

Then change one condition at a time: the user, the profile, the ADC, the Required Checks, main, the worktree, the review mode, the Ruleset, the Gate Selection, the creation time of the Issue, the time of the Activation, the state of the Issue, and the close intent. Use a parent Issue, an Issue whose kind cannot be decided, and the Activation Issue. Add each kind of exception record, an unreadable record, an incomplete comment list, and a merge commit with the sentence of an exception merge. Change the Activation directly before the close. Lose the response of the close. Move main after the close.

For V2, let the two policy reads differ, change only the applied record, use a login for another repository, and let each check of the local environment and of the login fail. Close the Issue during the proof. Use a closed Issue without a close time, and an intent that is not a JSON object.

<a id="ora-f01-207"></a>
<a id="ora-f01-207-expected-result"></a>
#### 2.35.1 ORA-F01-207 Expected result

V2 and V3 close the Issue with one request. V2 opens one login and reads the policy two times with it, and V3 opens none. The result and the intent of V3 have the reason of the skipped Ruleset and no Ruleset ID or digest. The intent of V2 keeps its fields.

Each changed condition gives `BLOCKED` with no close request. A condition that is known before the login gives no login. An exception of another pull request and a continuation do not block. The next step for an exception depends on the state. V1 and a missing record give `MERGED_AWAITING_ISSUE_COMPLETION` only for an open Issue without an intent. After the close, a moved main keeps `FINALIZED`. A lost response never causes a second request.

<a id="tst-f01-208"></a>
<a id="tst-f01-208-setup-after-the-merge-of-its-pull-request"></a>
### 2.36 TST-F01-208 Setup after the merge of its pull request

**Setup and action:** For V2 and V3, merge the setup pull request, move main, and run setup twice. Stop before the record in each place: only the ADC is approved, only the approval comment exists, and the record exists with an old checkpoint. Run setup again each time.

Make the checks fail: a temporary read error, a changed policy, a failed Required Check, a changed profile on main, and another unfinished approval. Use `--new-setup-pr` with a merged V2 pull request, without one, with `--skip-ruleset`, and with an approval comment. Change the ADC or the predecessor. Make the login fail before and after the record. Make one policy read fail after the record, and change the policy after the record.

Run setup again while the pull request is open, and let it stop at the plan, at the policy read, and at the login. Then merge the pull request. Damage the checkpoint before and after the record. Use a checkpoint of another ADC for V3. Verify a recorded pull request again while a newer setup has its own pull request. Merge the older one of two open pull requests. Use `--skip-ruleset` and `--new-setup-pr` when the skip needs a login.

<a id="ora-f01-208"></a>
<a id="ora-f01-208-expected-result"></a>
#### 2.36.1 ORA-F01-208 Expected result

Setup records the Activation without a new pull request, also after each early stop. The next setup adds no pull request and no record. Each failure adds neither. The checkpoint keeps the number of the V2 pull request, and the checkpoint of V3 does not change. After a temporary error the next setup records the Activation.

`--new-setup-pr` creates a pull request of a new generation, and it is refused in the other three cases. A changed ADC or predecessor does not continue the old pull request. A failed login keeps the checkpoint and does not offer to skip the Ruleset. A failed policy read after the record adds no pull request. A changed policy starts a new setup.

A stop while the pull request is open keeps its number, and setup records the pull request after the merge. A damaged checkpoint before the record gives `BLOCKED` with the path and the next step. After the record it does not matter when the policy is unchanged. A checkpoint of another ADC or of a newer setup stays unchanged, and setup then records the newer pull request. The older one of two open pull requests can be recorded, and setup adds nothing after it. The refused pair of options opens no login.

<a id="tst-f01-209"></a>
<a id="tst-f01-209-setting-inventory-in-every-activation-result"></a>
### 2.37 TST-F01-209 Setting inventory in every Activation result

**Setup and action:** Read the result of each end of setup for V1, V2, and V3, of a successful verify, and of each question about skipping the Ruleset. Include a failed login, an invalid profile, and a rejected Ruleset write.

<a id="ora-f01-209"></a>
<a id="ora-f01-209-expected-result"></a>
#### 2.37.1 ORA-F01-209 Expected result

Every result has the five settings with a state of [REQ-F01-209](../specs/workflow-spec.md#req-f01-209). A skipped Ruleset gives `SKIPPED` for the Ruleset and the effective policy. No unverified setting is `VERIFIED`.

<a id="tst-rt-037"></a>
<a id="tst-rt-037-a-different-pull-request-text-is-reported"></a>
### 2.38 TST-RT-037 A different pull request text is reported

Requirement: [REQ-RT-037](../specs/runtime-spec.md#req-rt-037). Design: [DES-RT-037](../design/runtime-design.md#des-rt-037).

**Setup and action:** Use `tests/test_owner_authorization.py` and `tests/test_pr_ensure.py`. Run `pr ensure` for an existing pull request with another title, another body, both, and only other line ends and outer white space. Repeat it in `phase:user-review`, in `phase:verification` with and without a session of this HEAD, and in `phase:execution` with the session of an earlier review.

<a id="ora-rt-037"></a>
<a id="ora-rt-037-expected-result"></a>
#### 2.38.1 ORA-RT-037 Expected result

Each difference gives `PR_TEXT_NEEDS_CHANGE`, the exit code 2, and a reason that names only the text that differs. The binding is saved, and no request writes to the pull request. Equal texts give the same `PR_READY` result as before. After the start of User Review, the reason names the rework and no change of the pull request. After a rework, it names `gh pr edit` again.

<a id="issue-81-standard-host-owner-authorization-runtime-tests"></a>
<a id="owner-authorization-runtime-tests"></a>
## 3 Owner authorization runtime tests

Specification: [REQ-OAC-002](../specs/workflow-spec.md#req-oac-002), [REQ-OAC-003](../specs/workflow-spec.md#req-oac-003), [REQ-OAC-004](../specs/workflow-spec.md#req-oac-004), [REQ-OAC-005](../specs/workflow-spec.md#req-oac-005), and [REQ-OAC-008](../specs/workflow-spec.md#req-oac-008). Design: [DES-OAC-001](../design/workflow-design.md#des-oac-001), [DES-OAC-002](../design/runtime-design.md#des-oac-002), [DES-OAC-003](../design/runtime-design.md#des-oac-003), [DES-OAC-004](../design/runtime-design.md#des-oac-004), and [DES-OAC-006](../design/runtime-design.md#des-oac-006).

<a id="tst-oac-002"></a>
<a id="tst-oac-002-operator-reported-trust-boundary"></a>
### 3.1 TST-OAC-002 Operator-reported trust boundary

**Setup and action:** Exercise CLI parser and owner-decision/User Review relay paths using `tests/test_owner_authorization.py`, `tests/test_owner_consent.py`, `tests/test_user_review_relay.py`, and `tests/test_user_review_cli.py`. Submit canonical V4 records with `operator_reported_cli_v1`; try assistant text, vague continuation, file or stdin consent, consent flags, claimed host/role/conversation fields, Issue comments, external posts, and unsupported evidence channels. Inspect accepted payloads, CLI errors, and the complete fake GitHub request sequence.

<a id="ora-oac-002"></a>
<a id="ora-oac-002-expected-result"></a>
#### 3.1.1 ORA-OAC-002 Expected result

The accepted V4 channel is `operator_reported_cli_v1`. `OWNER_RECOVERY` can also use `operator_reported_chat_v1` ([ORA-OAC-013](#ora-oac-013)), and the runtime never claims it proves chat source, role, or conversation identity. No arbitrary consent input is accepted. Rejections occur before the dependent GitHub write, and the error/evidence wording does not describe V4 as host-attested or cryptographically signed.

<a id="tst-oac-003"></a>
<a id="tst-oac-003-exact-plan-and-live-subject-validation"></a>
### 3.2 TST-OAC-003 Exact plan and live-subject validation

**Setup and action:** Use `tests/test_owner_authorization.py` and `tests/test_p_ases_cli.py` with canonical plans for ADC_APPROVE, ADC_SUPERSEDE, USER_REVIEW, and PR_MERGE. Mutate one bound input at a time: clean-worktree status, source HEAD, repository or configured owner, authenticated actor, plan bytes/digest, approval-scope digest, ADC pointer and ordinary-Issue repair observation, Phase, PR/base/HEAD, User Review session/feedback, or operation-specific gate. Inspect the fake transport and assert side-effect counts.

<a id="ora-oac-003"></a>
<a id="ora-oac-003-expected-result"></a>
#### 3.2.1 ORA-OAC-003 Expected result

Only a canonical plan whose local and live subjects still match can reach its operation handler. Each stale, mismatched, unauthorized, or incomplete input blocks before the dependent mutation; GitHub API requests remain routed through `github.py`, and Git operations remain routed through `git.py`.

**Note:** The Admin login in `admin_auth.py` is the one `gh` call outside `github.py`.

<a id="tst-oac-004"></a>
<a id="tst-oac-004-v4-carriers-and-operation-separation"></a>
### 3.3 TST-OAC-004 V4 carriers and operation separation

**Setup and action:** Use `tests/test_owner_authorization.py`, `tests/test_user_review_relay.py`, `tests/test_user_review.py`, `tests/test_final_delivery.py`, and `tests/test_p_ases_cli.py` to round-trip canonical owner and User Review V4/V5 carriers and their history readers. Cover ADC_APPROVE with no pointer, ADC_SUPERSEDE with an exact approved predecessor, USER_REVIEW with its exact session/readiness/ADC/HEAD/feedback subject, USER_REVIEW_REWORK with its exact current/historical subject and feedback, and PR_MERGE with exact Final Delivery inputs.

Verify rework planning selects only owner feedback created or last edited after the immutable session start, excludes the exact approval carrier, and blocks when no target remains. Verify a V4 User Review carrier passes the solo-owner Final Delivery gates, V5 cannot satisfy approval, and stale feedback blocks a change request. Mutate schema version, operation, target Issue, predecessor, actor, channel, plan/scope digest, and subject. Load V1/V2/V3/V4 fixtures and compare their original serialized bytes and decisions.

<a id="ora-oac-004"></a>
<a id="ora-oac-004-expected-result"></a>
#### 3.3.1 ORA-OAC-004 Expected result

Ordinary Issue decisions round-trip only as their designated V4 or V5 carrier with the exact operation subject and predecessor. V4 User Review binds its prior-feedback digest through final evaluation and remains eligible for the existing solo-owner Final Delivery gates. V5 records only `CHANGES_REQUESTED`, cannot satisfy approval, and requires the exact feedback digest. User Review/rework and PR_MERGE keep distinct plans and records. Only a User Review whose request named the merge also permits this merge ([ORA-APR-003](#ora-apr-003)); no other operation authorizes another.

V1/V2/V3/V4 fixtures preserve their bytes and historical meanings. Old records of the special Issues #57 and #63 are not reinterpreted.

<a id="tst-oac-005"></a>
<a id="tst-oac-005-at-most-once-writes-and-recovery"></a>
### 3.4 TST-OAC-005 At-most-once writes and recovery

**Setup and action:** Use `tests/test_owner_consent.py`, `tests/test_owner_authorization.py`, `tests/test_user_review_relay.py`, and `tests/test_p_ases_cli.py`. Count POST/PUT/merge calls for success, exact retry, duplicate plan, stale subject, duplicate/edited/deleted/gapped/replayed history, wrong actor, externally authored reserved owner-decision markers, direct/list/direct mismatch, and process interruption after a possibly successful write. A foreign-authored reserved marker must fail during preflight with zero dependent writes. Simulate a lost response and test read-only reconciliation.

For ordinary PR_MERGE, interrupt after the single merge attempt succeeds and closes its target Issue; resume with the exact canonical attempt intent and owner decision, then vary PR HEAD, merger identity, and presence of the attempt intent. Verify ADC and User Review writers retain their existing operation-specific readback.

<a id="ora-oac-005"></a>
<a id="ora-oac-005-expected-result"></a>
#### 3.4.1 ORA-OAC-005 Expected result

Each exact plan produces at most one operation attempt. Exact unique success is confirmed with direct/list/direct readback. Ambiguous results trigger reads only; no POST, PUT, or merge is repeated. A closed ordinary target Issue can be reconciled only from the exact canonical merge intent, matching V4 decision, and exact owner-merged PR HEAD; absent or inconsistent evidence blocks. Any other untrusted or inconsistent history, including an externally authored reserved owner-decision marker, blocks before the dependent write.

<a id="tst-oac-008"></a>
<a id="tst-oac-008-legacy-recovery-compatibility"></a>
### 3.5 TST-OAC-008 Legacy recovery compatibility

**Setup and action:** Use `tests/test_owner_authorization.py`, `tests/test_owner_consent.py`, `tests/test_user_review_relay.py`, and `tests/test_p_ases_cli.py`. Read the `PASES_USER_REVIEW_REWORK_RECOVERY_V1` record of Issue #81 in a complete history. Use a noncanonical record and a record of another subject.

Read a #63 `ADC_SUPERSEDE` plan with `target_issue_number=null` and verify its prior V3 result/status path without an ADC pointer probe or write. For PR_MERGE, create exact merge-attempt intent for #57, #63, and open ordinary Issues with legacy V3 decisions; inspect the reader schema/channel and status. Close an ordinary Issue only with an exact V4 decision, owner-merged PR HEAD, and matching canonical intent.

Mutate intent, target, actor, PR HEAD, issue state, decision version, scope, or direct/list/direct reads. Assert every recovery path performs zero GitHub writes and never repeats a merge.

<a id="ora-oac-008"></a>
<a id="ora-oac-008-expected-result"></a>
#### 3.5.1 ORA-OAC-008 Expected result

`PASES_USER_REVIEW_REWORK_RECOVERY_V1` stays readable only as an old record of Issue #81. It never gives an approval, and no new operation can use it. A malformed record or a record of another subject blocks.

The #63 null-target ADC plan remains V3 `AUTHORIZED` with its historical CLI result shape. #57/#63 and open ordinary PR_MERGE resumes keep the V3 reader/status behavior. Only a closed ordinary Issue uses V4 with the exact intent and owner-merged PR subject. Drift or incomplete history returns the existing blocked result. All tested resumes are read-only and issue zero POST, PUT, merge, or retry calls.

<a id="tst-oac-013"></a>
<a id="tst-oac-013-chat-only-approval-of-an-exception"></a>
### 3.6 TST-OAC-013 Chat-only approval of an exception

**Setup and action:** Use `tests/test_owner_recovery.py`, `tests/test_owner_authorization.py`, and `tests/test_owner_consent.py`. Give a correct chat grant for each exception operation to both in-process entries, also in a consumer repository. Put a chat-only exception decision in the comments and apply it before an application, after an Intent, and after an Applied record. Repeat with `OWNER_RECOVERY` and with the ordinary approval channel.

<a id="ora-oac-013"></a>
<a id="ora-oac-013-expected-result"></a>
#### 3.6.1 ORA-OAC-013 Expected result

Both entries refuse the exception operations with zero GitHub requests. No new application uses the decision, and no record changes. The decision history and an applied exception stay readable. `OWNER_RECOVERY` and the ordinary approval of an exception work as before.

<a id="tst-oac-014"></a>
<a id="tst-oac-014-git-commands-only-in-the-git-module"></a>
### 3.7 TST-OAC-014 Git commands only in the Git module

**Setup and action:** Use `tests/test_owner_authorization.py`. Find the runtime modules that can start a program, directly or through `process.py`. Search each of them, except `git.py`, for a Git command in any string. Add such a command to a copy of a module, and add a program start to another module. Read the profile of a commit through `current_base.py`, and repeat with a commit that has no profile.

<a id="ora-oac-014"></a>
<a id="ora-oac-014-expected-result"></a>
#### 3.7.1 ORA-OAC-014 Expected result

The modules that can start a program are the known ones. Only `git.py` has a Git command, except the fixed verification command in `gate_policy.py`. Each addition is found. The profile bytes equal the bytes in the commit. A missing profile stops the check.

<a id="main-integration-owner-recovery-and-edit-scope-tests"></a>
## 4 Main integration, Owner Recovery, and edit scope tests

[Owner authorization and main integration](pases-lifecycle-tests.md#owner-authorization-and-main-integration) defines the lifecycle Oracles of the main integration, the ADC repair, and the Recovery. These component tests cover them:

- `tests/test_main_integration.py` covers proof parsing, the separate path scopes of the historical and continuation markers, existing-evidence reuse, V6 Binding and checkpoint writes, exact retries, and zero-write failures.
- `tests/test_adc_intake.py`, `tests/test_owner_authorization.py`, and `tests/test_p_ases_cli.py` cover the ADC repair of an ordinary Issue, its exact plan and observation, and the excluded special and bootstrap Issues.
- `tests/test_checkpoint_schema.py` covers Binding and checkpoint compatibility.
- `tests/test_work_execution.py` and `tests/test_pr_ensure.py` cover the shared base resolver.
- `tests/test_verification_cli.py`, `tests/test_work_readiness_schema.py`, `tests/test_final_delivery.py`, and `tests/test_user_review_cli.py` cover the gates that bind the same proof.
- `tests/test_owner_recovery.py` and `tests/test_current_epoch.py` cover the timestamp pins, the Recovery plan and apply, its journal, the active root, and the separate quality state.
- `tests/test_current_base_advance.py` covers the Activation base transition and its own evidence schema.

<a id="tst-rt-034"></a>
<a id="234-tst-rt-034-generic-owner-recovery-cli-and-write-boundary"></a>
<a id="tst-rt-034-generic-owner-recovery-cli-and-write-boundary"></a>
### 4.1 TST-RT-034 Generic Owner Recovery CLI and write boundary

**Setup and action:** Use `tests/test_p_ases_cli.py`, `tests/test_owner_recovery.py`, `tests/test_owner_authorization.py`, and `tests/test_current_epoch.py`. Exercise the `recovery plan` and `recovery apply` parser and handlers with a current-ADC exact plan, a direct OWNER_RECOVERY decision, and an active epoch. Verify plan is read-only, apply validates exact subject/scope/actor/expiry, the CLI preserves `RECOVERY_AUTHORIZED` and `NOT_RUN`, and a completed retry reads as NOOP.

Vary wrong/missing approvals, current ADC/Phase/HEAD/label drift, malformed/duplicate journals, and attempted privilege escalation; count every GitHub write.

<a id="ora-rt-034"></a>
<a id="2341-ora-rt-034-expected-result"></a>
<a id="ora-rt-034-expected-result"></a>
#### 4.1.1 ORA-RT-034 Expected result

The CLI exposes only the generic one-use recovery path. Invalid or stale inputs block before mutation. A valid operation emits its exact recovery carrier and label transition with direct/list/direct readback; NOOP is read-only. Recovery cannot report a quality PASS or authorize merge, Ruleset/Admin, Setup PR merge, Activation, Issue close, release, or tag push.

<a id="tst-oac-011"></a>
<a id="37-tst-oac-011-exact-owner-recovery-decision-scope"></a>
<a id="tst-oac-011-exact-owner-recovery-decision-scope"></a>
### 4.2 TST-OAC-011 Exact Owner Recovery decision scope

Requirement: [REQ-OAC-011](../specs/workflow-spec.md#req-oac-011) and [REQ-OAC-012](../specs/workflow-spec.md#req-oac-012). Design: [DES-OAC-009](../design/runtime-design.md#des-oac-009).

**Setup and action:** Use `tests/test_owner_authorization.py`, `tests/test_owner_consent.py`, `tests/test_owner_recovery.py`, and `tests/test_p_ases_cli.py`. Create a canonical `OWNER_RECOVERY` plan, publish a V4 decision through the exact direct-chat and standard-host channels, then vary the plan SHA, subject digest, approval-scope digest, actor, channel, Issue, PR HEAD, paths, Phase target, expiry, and use count in the Owner Decision. Attempt merge, Ruleset/Admin, Setup PR, Activation, Issue close, release, and tag operations using only the Recovery decision.

<a id="ora-oac-011"></a>
<a id="371-ora-oac-011-expected-result"></a>
<a id="ora-oac-011-expected-result"></a>
#### 4.2.1 ORA-OAC-011 Expected result

Only a direct same-conversation V4 decision matching the exact canonical OWNER_RECOVERY plan, subject, and scope is accepted. The decision authorizes only the operation/paths/Phase/use/expiry in that plan; every other operation remains separately authorized and cannot use this carrier.
<a id="tst-f01-200"></a>
<a id="tst-f01-200-candidate-adc-path-closure-preflight"></a>
### 4.3 TST-F01-200 Candidate ADC path-closure preflight

Requirement: [REQ-F01-200](../specs/workflow-spec.md#req-f01-200). Design: [DES-F01-130](../design/runtime-design.md#des-f01-130).

**Setup and action:** Use tests/test_adc_intake.py and tests/test_p_ases_cli.py with a temporary repository tree, exact ADC candidate bytes, a committed traceability matrix, and a fake GitHub writer. Give one requirement multiple matching rows, then vary each specification/design/Oracle/test/source/module link, anchor, path class, candidate digest, and source HEAD. Include planned requirements with no committed rows, existing requirements with all rows present, missing module files, unsupported roots, and a source outside the repository.

<a id="ora-f01-200"></a>
<a id="ora-f01-200-expected-result"></a>
#### 4.3.1 ORA-F01-200 Expected result

The report contains the exact candidate SHA and source HEAD and the union of every matching row. A complete candidate passes; any missing or inconsistent committed dependency blocks. A planned requirement is accepted only from its explicit candidate map and its planned paths remain in the approved edit set. Every blocked candidate creates no Owner plan, comment, pointer, label, or phase write.

<a id="tst-f01-201"></a>
<a id="tst-f01-201-editableread-only-classification-and-diff-audit"></a>
### 4.4 TST-F01-201 Editable/read-only classification and diff audit

Requirement: [REQ-F01-201](../specs/workflow-spec.md#req-f01-201). Design: [DES-F01-131](../design/runtime-design.md#des-f01-131).

**Setup and action:** Use tests/test_adc_intake.py, tests/test_p_ases_cli.py, tests/test_verification_cli.py, and tests/test_final_delivery.py. Exercise exact candidate tables with a path omitted from Exact changes, a read-only path included in Exact changes, duplicates, conflicts, unsupported roots, and unclassified dependencies. For each scope-record role, test a matching path root and reject a generic role applied to runtime, tests, specification, design, or testing paths. Include a Design module declaration with an expected runtime path that is missing, malformed, or unparseable.

Read a legacy approved ADC containing explicit Exact changes and read-only Artifact impact declarations and assert its bytes remain unchanged. Create a binding and committed changes that are within scope, read-only, unclassified, deleted, or renamed; invoke the audit and each Verification/phase/Readiness gate.

<a id="ora-f01-201"></a>
<a id="ora-f01-201-expected-result"></a>
#### 4.4.1 ORA-F01-201 Expected result

Only the complete, disjoint approved edit set passes. Scope-record roles match their path type, and core traceability paths cannot be registered under an auxiliary role. A nonempty approved runtime-module map must equal the parseable set in its Design declarations. Legacy parsing uses only explicit immutable declarations. Any out-of-scope path or dirty/ambiguous source state blocks before Verification acceptance, phase:verification, or Readiness and performs no write.

<a id="tst-f01-203"></a>
<a id="tst-f01-203-adc-preflight-and-scope-gate-cli-behavior"></a>
### 4.5 TST-F01-203 ADC preflight and scope-gate CLI behavior

Requirement: [REQ-RT-014](../specs/runtime-spec.md#req-rt-014). Design: [DES-F01-130](../design/runtime-design.md#des-f01-130), [DES-F01-131](../design/runtime-design.md#des-f01-131), [DES-F01-132](../design/runtime-design.md#des-f01-132), and [DES-F01-133](../design/runtime-design.md#des-f01-133).

**Setup and action:** Use tests/test_p_ases_cli.py, tests/test_adc_intake.py, tests/test_issue_phases.py, tests/test_verification_cli.py, tests/test_final_delivery.py, and tests/test_distribution.py. Exercise both adc preflight modes and all three issue scope-record routes, stable bounded JSON and exit codes, exact argument combinations, report digest and source-HEAD staleness between owner plan and commit, and the shared audit before Verification, phase advancement, and Readiness. Count fake GitHub writes on every blocked path.

<a id="ora-f01-203"></a>
<a id="ora-f01-203-expected-result"></a>
#### 4.5.1 ORA-F01-203 Expected result

Candidate mode is read-only and reports exact bytes, source HEAD, map coverage, path classes, and missing reasons. Current-worktree mode binds the approved ADC and immutable Binding and consumes only completed verified scope records. Prepare/finalize append technical comments only after exact validation and direct/list/direct readback; verify is read-only. A stale report or any scope failure returns nonzero before dependent writes; a valid subject invokes the same audit at all three gates.

<a id="tst-f01-204"></a>
<a id="tst-f01-204-implementation-scope-records"></a>
### 4.6 TST-F01-204 Implementation-scope records

Requirement: [REQ-F01-203](../specs/workflow-spec.md#req-f01-203). Design: [DES-F01-133](../design/runtime-design.md#des-f01-133).

Verify finalization binds the exact current HEAD: require the full basis-to-HEAD diff to equal planned edit paths, reject unplanned later changes, and reject an unsupported historical evidence-head CLI option. Also require plan trailers and exact read-only preservation.

**Setup and action:** Use tests/test_adc_intake.py, tests/test_p_ases_cli.py, tests/test_distribution.py, tests/test_issue_phases.py, tests/test_phase_restart.py, tests/test_verification_cli.py, and tests/test_final_delivery.py. Validate canonical V1 historical and V2 new plan/applied schemas, exact ADC and Binding identity, clean basis and ancestry, REQ/role/path/class/reason fields, role-to-path constraints, and current publisher identity.

Verify that outsider valid/malformed markers are ignored, trusted malformed or edited records and unavailable/mismatched permissions fail closed, all direct/list/direct observations match, and writes check permission first. Validate all prior completed mappings at each V2 basis and every full mapping at evidence, including traceability/source links changed in the planned commit; reject unlinked and ambiguous evidence before Applied write.

Exercise the same read-only/edit mapping through approved current-worktree audit and Phase artifact collection, including V1 entries that become mapped at a later exact subject without rewriting their historical validation.

Verify every completed evidence commit is an ancestor of the exact current audit HEAD, reject divergent evidence and discontinuous chains, enforce permitted boundary families and protected exclusions, immutable plan timestamp and exact plan-ID/nonce trailers, exact committed-path equality, unchanged read-only paths, generated-output provenance, and predecessor/digest integrity. Exercise prepare/finalize/verify end to end, exact retries, and V3 reissue plus nullable/preexisting and post-restart generation-bound Phase decisions.

Include per-phase relevant-record digest changes, including auxiliary roles on the final ready edge.

<a id="ora-f01-204"></a>
<a id="ora-f01-204-expected-result"></a>
#### 4.6.1 ORA-F01-204 Expected result

Only complete verified applied records inside the immutable ADC boundary authorize added paths. A plan alone authorizes no changed path. Every trusted journal record has a verified owner/publisher identity and immutable, matching direct/list/direct observations; outsiders cannot poison history. Every artifact role matches its designated path type, and V2 core roles resolve to exact traceability targets at the evidence commit before Applied is written.

Read-only and edit mappings are reflected in current-worktree audit and Phase artifact collection; V1 paths retain historical structural validation. Every completed evidence commit is on the current audit HEAD's ancestry. Finalize succeeds only when the exact Git diff matches planned edit entries and read-only entries are unchanged. Any malformed history or subject drift blocks before an Applied technical comment; no Owner Decision, ADC pointer, Phase, or label write occurs.

Receipt digests change only for edges intersecting the modified REQ/artifact-role mapping, with auxiliary roles included on the final ready edge.

<a id="issue-88-immutable-object-reads-and-performance-regression-controls"></a>
<a id="issue-88-shared-immutable-git-object-reads-and-performance-regression-controls"></a>
<a id="shared-github-and-git-object-reads"></a>
## 5 Shared GitHub and Git object reads

The cases below use fake GitHub responses for object and history behavior. They do not write to a live Issue.

<a id="tst-perf-001"></a>
<a id="tst-perf-001-immutable-object-fetch-reuse-and-single-flight"></a>
<a id="tst-perf-001-immutable-object-reuse-and-single-flight"></a>
### 5.1 TST-PERF-001 Immutable object reuse and single-flight

Requirement: [REQ-PERF-001](../specs/runtime-spec.md#req-perf-001). Design: [DES-PERF-001](../design/runtime-design.md#des-perf-001).

**Setup and action:** Use tests/test_phase_evidence.py and tests/test_p_ases_cli.py with a fake request boundary that returns exact commit, tree, and blob objects. Read the same path twice, read multiple files sharing parent trees, and read the same tree/blob through commits that point to it. Issue simultaneous reads for one key, then exercise cache capacity, a failed blob response, a truncated tree, a changed object ID, and a different repository identity.

<a id="ora-perf-001"></a>
<a id="ora-perf-001-object-fetch-result"></a>
#### 5.1.1 ORA-PERF-001 Object fetch result

Within one context, each successful full repository/object-SHA key is fetched once; shared trees cause no additional network request, including concurrent same-key reads. The contents response of each commit and path is verified once, also when two commits contain the same blob; the blob is then held once. Separate repositories remain isolated. Failed or incomplete objects never become hits and can be fetched again after the failure is corrected. Eviction is bounded and may cause a later safe refetch.

<a id="tst-perf-002"></a>
<a id="tst-perf-002-operation-context-and-derived-evidence-identity"></a>
<a id="tst-perf-002-operation-sharing-and-evidence-identity"></a>
### 5.2 TST-PERF-002 Operation sharing and evidence identity

Requirement: [REQ-PERF-002](../specs/runtime-spec.md#req-perf-002). Design: [DES-PERF-002](../design/runtime-design.md#des-perf-002).

**Setup and action:** Use tests/test_phase_evidence.py, tests/test_adc_intake.py, tests/test_cli_work_readiness.py, and tests/test_verification_cli.py. Exercise Readiness, Verification, Acceptance, phase-reissue, and scope-record validation with the same immutable object through one command context. Repeat requirement and traceability parsing with an identical key, then vary one field at a time: ADC digest, commit, effective-scope digest, role, normalized path, and scope cutoff.

Change the current Issue/PR/ADC/HEAD subject between separate live observations while keeping immutable inputs constant.

<a id="ora-perf-002"></a>
<a id="ora-perf-002-shared-context-and-subject-isolation"></a>
#### 5.2.1 ORA-PERF-002 Shared context and subject isolation

Every in-scope path in one command receives the same reader context. Parsing is repeated for the caller's subject and cutoff. A live mutation or subject change is observed and cannot be turned into PASS by object reuse.

<a id="tst-perf-003"></a>
<a id="tst-perf-003-preserved-object-and-live-state-rejections"></a>
<a id="tst-perf-003-object-safety-and-live-state-boundaries"></a>
### 5.3 TST-PERF-003 Object safety and live-state boundaries

Requirement: [REQ-PERF-003](../specs/runtime-spec.md#req-perf-003). Design: [DES-PERF-003](../design/runtime-design.md#des-perf-003).

**Setup and action:** Use tests/test_phase_evidence.py, tests/test_adc_intake.py, and tests/test_p_ases_cli.py. Exercise symlinks at every tree level, a submodule, non-regular leaf modes, missing or duplicate path entries, blob digest mismatch, malformed commit/tree/blob IDs, truncated trees, cross-repository reads, and mutable refs. Exercise expired permission, edited/deleted comments, ADC pointer and HEAD drift, changed labels, ambiguous API responses, 403/429 rate-limit failures with and without a Retry-After value, and a same-key concurrent read batch. Count maximum active reads and every fake GitHub write.

<a id="ora-perf-003"></a>
<a id="ora-perf-003-fail-closed-parity"></a>
#### 5.3.1 ORA-PERF-003 Fail-closed parity

Unsafe or incomplete objects and changed live subjects remain rejected. A read respects a rate-limit response and its Retry-After value. A 403/429 failure stops with a reason and does not trigger a retry or a write. Active immutable reads never exceed eight. Negative-case rejection and write counts match the unoptimized path; the object cache never holds a live read, and live reads preserve their original direct/list/direct and pre/post-write boundaries.

**Note:** No automated test covers 429 or Retry-After on this path, and the runtime does not read the wait time ([#145](https://github.com/puchinya/ai-agent-workflow/issues/145)).

<a id="tst-perf-004"></a>
<a id="tst-perf-004-diagnostics-and-progress"></a>
### 5.4 TST-PERF-004 Diagnostics and progress

Requirement: [REQ-PERF-004](../specs/runtime-spec.md#req-perf-004). Design: [DES-PERF-004](../design/runtime-design.md#des-perf-004).

**Setup and action:** Use tests/test_cli_work_readiness.py, tests/test_p_ases_cli.py, and tests/test_phase_evidence.py. Send a known number of REST, GraphQL, and write requests. Repeat reads of one object, start Git subprocesses, and read a Phase history with one decision and no restart. Report one stage with a target count, and capture stdout and stderr separately. Put a secret-shaped token and a marked comment body in the inputs.

<a id="ora-perf-004"></a>
<a id="ora-perf-004-observable-metrics-without-schema-drift"></a>
#### 5.4.1 ORA-PERF-004 Observable metrics without schema drift

Diagnostics contain wall-clock time, endpoint-class GET counts, cache hits/misses, Git subprocess count, history count, and stage/target progress. Counts match the fake activity. Machine-readable stdout keeps its existing schema, and neither secrets nor comment bodies appear in stdout or stderr.

**Note:** No automated test puts a secret or a comment body in the inputs and checks the output, and none checks the counters for cache hits, cache misses, and GETs of each endpoint class ([#145](https://github.com/puchinya/ai-agent-workflow/issues/145)).

<a id="tst-perf-005"></a>
<a id="tst-perf-005-fixed-history-performance-and-verdict-parity"></a>
### 5.5 TST-PERF-005 Fixed-history performance and verdict parity

Requirement: [REQ-PERF-005](../specs/runtime-spec.md#req-perf-005). Design: [DES-PERF-005](../design/runtime-design.md#des-perf-005).

**Setup and action:** Use tests/test_phase_evidence.py, tests/test_adc_intake.py, tests/test_cli_work_readiness.py, and tests/test_verification_cli.py. Build one deterministic large fake history containing multiple ADC generations, effective scope records, and Phase receipts. Run the legacy readers and optimized context against the same fixtures and environment, and capture immutable-object fetches, total REST GETs by endpoint class, Git subprocesses, histories traversed, wall time, verdicts, subjects, evidence digests, and write counts. Run normal and negative cases.

The replay of the real gates runs only when `PASES_GATE_REPLAY_ROOT` names a local history fixture; the normal suite skips it. Report the measured before/after values and the 80 percent object-fetch target without treating elapsed time as a guarantee.

<a id="ora-perf-005"></a>
<a id="ora-perf-005-measured-reduction-and-unchanged-evidence"></a>
#### 5.5.1 ORA-PERF-005 Measured reduction and unchanged evidence

The fixture reports actual before/after counters and wall time. The optimized immutable-object fetch count is at least 80 percent lower for the fixed shared-object fixture; if a fixture subcase cannot reach that target, its count and reason are explicit. Every complete normal gate produces an equal verdict, subject, and evidence digest. Every negative case preserves its rejection and write count. No live Issue history is changed.

<a id="tst-perf-006"></a>
<a id="tst-perf-006-shared-reads-within-one-verification-pass"></a>
### 5.6 TST-PERF-006 Shared reads within one verification pass

Requirement: [REQ-PERF-006](../specs/runtime-spec.md#req-perf-006). Design: [DES-PERF-006](../design/runtime-design.md#des-perf-006).

**Setup and action:** Use tests/test_phase_evidence.py with an exact `GitHub` client over a recorded GET transport that counts calls and concurrency. Repeat reads inside one pass, then change the Issue body, label, comment count, branch HEAD, repository owner, or ADC pointer comment before the pass ends. Change repository counters separately. Fail a prefetch, a closing read, and an ordinary read. Attempt writes inside a pass. Change the Issue between the preflight and the check before publication. Separately, run clients against a fake `gh` that compares ETags itself.

Repeat unchanged and changed reads, then return a rate limit, 404, missing headers, invalid JSON, a transport failure, and an unrequested or mismatched 304. For local Git objects, use a real temporary repository with plain, CRLF, binary, and non-ASCII files. Change the origin, remove the remote-tracking branch, alter each object type, and request a symlink, a directory, and a missing path. Existing Phase and CLI tests cover unchanged verdicts and receipts.

<a id="ora-perf-006"></a>
<a id="ora-perf-006-changes-block-and-writes-stay-separate"></a>
#### 5.6.1 ORA-PERF-006 Changes block and writes stay separate

Repeated reads cause one shared GET and one closing GET. Each listed identity or state change blocks, and a counter-only change does not. A failed read is never reused as a result. No more than eight reads run at once. A later pass returns the current values. No write reaches the transport inside a pass or after a change between passes. The client is restored after success and failure. An unchanged read sends its ETag and returns an equal, separate value. A changed read returns the new value. No failure returns a held body, and authentication configurations and clients share no held body.

A published object with a matching hash needs no GitHub read. Every other local result falls back to GitHub, returns the exact GitHub bytes, and keeps the path rejections.

<a id="tst-perf-007"></a>
<a id="tst-perf-007-verification-passes-for-every-slow-operation"></a>
### 5.7 TST-PERF-007 Verification passes for every slow operation

Requirement: [REQ-PERF-007](../specs/runtime-spec.md#req-perf-007). Design: [DES-PERF-007](../design/runtime-design.md#des-perf-007).

**Setup and action:** Use an exact `GitHub` client over a recorded transport and a counted remote branch reader. Run Owner Decision publication, ADC publication and supersession, exception continuation and completion, merge, and Issue closure on fixed fixtures. Repeat identical GETs and branch reads in one pass. Change the Issue, a label, a comment, the ADC pointer, the owner, the pull request HEAD, or a remote branch during a pass, before its closing read, and between the last check and the first write. Attempt a GitHub write inside a pass. Fail a shared read and a closing read.

Run the existing tests of every listed module.

<a id="ora-perf-007"></a>
<a id="ora-perf-007-sharing-keeps-changes-detectable"></a>
#### 5.7.1 ORA-PERF-007 Sharing keeps changes detectable

Each identical read inside a pass runs once, plus one closing read when a mutable result was used more than once. Every listed change blocks with zero later writes. A write inside a pass never reaches the transport. The check before the first write returns current values and never an earlier response. After a merge, only the recomputed mergeability fields and update time of the merged pull request may differ. A renewed pass serves fresh values and blocks a change on either side of the renewal.

The GET-only client stays verified and unmodified during and after a pass, and its restrictions apply to the shared reads. A command prints one result, and prints it only after its reads were confirmed. Verdicts, subjects, record bytes, and the kind, number, and order of writes equal those of the unoptimized fixture.

<a id="tst-perf-008"></a>
<a id="tst-perf-008-read-name-hints"></a>
### 5.8 TST-PERF-008 Read-name hints

Requirement: [REQ-PERF-008](../specs/runtime-spec.md#req-perf-008). Design: [DES-PERF-008](../design/runtime-design.md#des-perf-008).

**Setup and action:** Save names from one operation and run it again. Then use a missing, malformed, oversized, and symlinked file, a file of another repository, names outside the repository prefix, and obsolete names whose reads fail. Make the state directory unwritable. Search the saved bytes for response values, SHAs, comment text, and tokens.

<a id="ora-perf-008"></a>
<a id="ora-perf-008-names-never-become-evidence"></a>
#### 5.8.1 ORA-PERF-008 Names never become evidence

A valid file only changes the order and concurrency of reads. At most eight reads run at once. A hinted mutable result that a check used is read again at close, so a change after the early read blocks. Every invalid file is ignored. No case changes the verdict, the error of a real check, or the write count. The saved bytes contain only the schema, the repository, the Issue number, the names of the checks, and the names of the reads.

<a id="tst-perf-009"></a>
<a id="tst-perf-009-operation-inventory-and-targets"></a>
### 5.9 TST-PERF-009 Operation inventory and targets

Requirement: [REQ-PERF-009](../specs/runtime-spec.md#req-perf-009). Design: [DES-PERF-009](../design/runtime-design.md#des-perf-009).

**Setup and action:** Record GET, repeated GET, prefetch, closing, and remote branch counts for a fixed fixture before and after the change. Compare the inventory with the CLI operations that can reach the GitHub client.

<a id="ora-perf-009"></a>
<a id="ora-perf-009-inventory-is-complete-and-honest"></a>
#### 5.9.1 ORA-PERF-009 Inventory is complete and honest

Counters equal the calls seen by the transport. Every such operation has a measurement or a reason. A missed target is listed with its breakdown. The GET count of the fixed Owner Decision fixture falls by at least 50 percent.

<a id="tst-perf-010"></a>
<a id="tst-perf-010-combined-reads"></a>
### 5.10 TST-PERF-010 Combined reads

Requirement: [REQ-PERF-010](../specs/runtime-spec.md#req-perf-010). Design: [DES-PERF-010](../design/runtime-design.md#des-perf-010).

**Setup and action:** Serve the same synthetic state through a fake REST and a fake GraphQL transport. Include labels whose creation order differs from their name order, bot authors whose REST login has a `[bot]` suffix or a different name, a deleted user, a renamed file, merged, conflicting, and draft pull requests, unfinished check runs, an empty body, and more than 100 comments. Read fields that are not converted. Compute a digest and a copy of a converted row, and compare it with other rows in both directions. Fill a field that REST omits, and compare the row again.

Return a pull request of a fork with the same branch name. Return errors, null objects, wrong counts, too many check suites, reviews in another order, repeated or missing pages, unknown enum values, and a timeout.

<a id="ora-perf-010"></a>
<a id="ora-perf-010-converted-values-equal-rest"></a>
#### 5.10.1 ORA-PERF-010 Converted values equal REST

Every converted value equals the value of the REST fixture, field by field and in the same order. An object that cannot be represented exactly is read through REST. A field that is not converted returns the REST value or fails; it is never reported as absent. The login of a bot always comes from REST. The digest and the copy equal those of the REST row. A field that was filled later counts in the comparison. No failure of a combined read becomes a success or a missing resource. Only read-only queries are sent, and refs appear only in variables.

<a id="tst-perf-011"></a>
<a id="tst-perf-011-read-boundaries-around-writes"></a>
### 5.11 TST-PERF-011 Read boundaries around writes

Requirement: [REQ-PERF-011](../specs/runtime-spec.md#req-perf-011). Design: [DES-PERF-011](../design/runtime-design.md#des-perf-011).

**Setup and action:** Change an Issue, its labels, a comment, the ADC pointer, a branch, a HEAD, or a permission during a pass, between two passes, immediately before the closing read, and before and after a write. Delete a comment. Attempt a write that fails, and a push. Publish a comment and return a different direct or list response for it. Use a second GET-only client after the first client, and change the state between them. Run the flows with the former and the new reads.

<a id="ora-perf-011"></a>
<a id="ora-perf-011-no-stale-value-reaches-a-write"></a>
#### 5.11.1 ORA-PERF-011 No stale value reaches a write

Each change blocks before the next dependent write. No value from before an attempted write or push is used after it. The one exception is a completed Actions job, which cannot change; its check run is read again. Values that start a later pass are read again and compared before that pass ends. A comment that appears after a write is read directly through REST. The second client reads each live value itself before its pass ends, and a comparison with a branch name is a live value. Verdicts, subjects, record bytes, and the kind, number, and order of writes equal those of the former reads.

<a id="tst-perf-012"></a>
<a id="tst-perf-012-access-counts-and-targets"></a>
### 5.12 TST-PERF-012 Access counts and targets

Requirement: [REQ-PERF-012](../specs/runtime-spec.md#req-perf-012). Design: [DES-PERF-012](../design/runtime-design.md#des-perf-012).

**Setup and action:** Replay fixed inputs and count REST and GraphQL requests at the transport. Run a check twice in one command and in two different commands. Compare the inventory with the CLI operations that can reach the GitHub client.

<a id="ora-perf-012"></a>
<a id="ora-perf-012-counts-are-exact-and-unused-reads-are-absent"></a>
#### 5.12.1 ORA-PERF-012 Counts are exact and unused reads are absent

Reported counters equal the requests seen by the transport. A check never reads names saved by another check or command. Every such operation has values or a reason, and a missed target has a breakdown. No recorded response of a private repository is committed.

<a id="issue-85-owner-exception-runtime-tests"></a>
<a id="owner-exception-and-recovery-runtime-tests"></a>
## 6 Owner Exception and Recovery runtime tests

The Oracles below are independent of runtime implementation. Exercise each mutating route with a fake GitHub transport that counts comments, label writes, merges, and closes; snapshot all local and remote state before each scenario.

<a id="tst-oex-001"></a>
<a id="tst-oex-001-action-plan-separation"></a>
### 6.1 TST-OEX-001 Action plan separation

Requirement: [REQ-OEX-001](../specs/runtime-spec.md#req-oex-001). Design: [DES-OEX-001](../design/runtime-design.md#des-oex-001).

**Setup and action:** Use tests/test_owner_recovery.py, tests/test_owner_authorization.py, and tests/test_p_ases_cli.py. For multiple active Phases, prepare an Issue/PR with at least one failed or unavailable quality gate. Request ordinary Retry, ordinary Recovery, exception continuation, completion with merge, and completion without merge plans. Compare each canonical plan's operation, exact subject, target Phase where applicable, gates and their states, reason, residual risks, allowed paths, expiry/use limit, and prohibited actions. Count all GitHub and Git writes during planning.

Also exercise continuation before PR creation using exact branch and base refs, and reject a branch with existing PR history. Use real evidence readers for current FAIL and CONCERNS, stale PASS, and current PASS. Exercise the real epoch reader after a label write interruption, an exact retry, a proven HEAD/base advance, and an unproven advance.

<a id="ora-oex-001"></a>
<a id="ora-oex-001-distinct-read-only-plans"></a>
#### 6.1.1 ORA-OEX-001 Distinct read-only plans

Each requested action has a distinct canonical operation and complete exact-scope plan even when normal gates are missing or failed. Planning changes no remote or local state and grants no authority. Ordinary Retry and Recovery preserve their previous meanings.

<a id="tst-oex-002"></a>
<a id="tst-oex-002-exact-one-time-owner-decision"></a>
### 6.2 TST-OEX-002 Exact one-time Owner Decision

Requirement: [REQ-OEX-002](../specs/runtime-spec.md#req-oex-002). Design: [DES-OEX-002](../design/runtime-design.md#des-oex-002).

**Setup and action:** Use tests/test_owner_recovery.py, tests/test_owner_authorization.py, tests/test_owner_consent.py, and tests/test_p_ases_cli.py. Create an exact exception plan and V4 Owner Decision, then vary Owner ID, operation, plan SHA, approval-scope SHA, Issue/PR, branch/HEAD/base/ADC, Phase, gate list, paths, expiry, and use count. Try an indirect response, a prior OWNER_RECOVERY decision, replay after one successful application, and a simultaneous second process. Verify the continuation record and then rerun ordinary gates for the new subject.

<a id="ora-oex-002"></a>
<a id="ora-oex-002-exact-operation-only"></a>
#### 6.2.1 ORA-OEX-002 Exact operation only

Only the authenticated Owner's direct, unexpired, unused decision for the exact plan, scope, and live subject passes before mutation. A successful result is typed EXCEPTION_CONTINUED; each unmet gate keeps its observed status in the record and never becomes `PASS`. The quality status is `NOT_RUN`, and no normal quality result changes. The next ordinary gate uses the current subject.

<a id="tst-oex-003"></a>
<a id="tst-oex-003-separated-exception-completion"></a>
### 6.3 TST-OEX-003 Separated exception completion

Requirement: [REQ-OEX-003](../specs/runtime-spec.md#req-oex-003). Design: [DES-OEX-003](../design/runtime-design.md#des-oex-003).

**Setup and action:** Use tests/test_final_delivery.py, tests/test_deferred_issue_close.py, tests/test_owner_authorization.py, and tests/test_p_ases_cli.py. Apply no-merge completion and verify it records PR disposition without merge/close. For merge completion, require a separate exact PR_MERGE decision; vary required checks, branch protection, mergeability, owner, HEAD/base, and exception record. Inject merge rejection, ambiguous response, and readback drift. Verify that Issue close needs a new ISSUE_CLOSE plan/decision and exact merged-PR readback; inject close rejection and ambiguity.

<a id="ora-oex-003"></a>
<a id="ora-oex-003-merge-and-close-remain-separate"></a>
#### 6.3.1 ORA-OEX-003 Merge and close remain separate

No-merge completion has no merge or close side effect. Merge requires its own exact current-subject PR_MERGE decision and still obeys GitHub policy/checks. Issue close occurs only after a separate decision and successful merge readback for the same authorized HEAD. Any denied, ambiguous, or drifted step prevents later writes; no operation reports DELIVERED or quality PASS.

<a id="tst-rec-001"></a>
<a id="tst-rec-001-diagnostics-with-broken-gates"></a>
### 6.4 TST-REC-001 Diagnostics with broken gates

Requirement: [REQ-REC-001](../specs/runtime-spec.md#req-rec-001). Design: [DES-REC-001](../design/runtime-design.md#des-rec-001).

**Setup and action:** Use tests/test_owner_recovery.py and tests/test_p_ases_cli.py. Independently remove, corrupt, duplicate, or make unavailable the ADC pointer/body, Binding, epoch, Verification, Acceptance, Independent Review, and Readiness inputs, including simultaneous failures. Run recovery diagnose and compare every source component, status, and provenance. Snapshot the Issue, PR, refs, policy, filesystem, labels, and all records before and after.

<a id="ora-rec-001"></a>
<a id="ora-rec-001-independent-read-only-result"></a>
#### 6.4.1 ORA-REC-001 Independent read-only result

Every probe reports verified, missing, invalid, conflicting, unavailable, or untrusted independently. One failed gate cannot hide another observation. The diagnostic changes no local or remote byte and never returns approval or PASS.

<a id="tst-adc-001"></a>
<a id="tst-adc-001-anchored-pointer-repair"></a>
### 6.5 TST-ADC-001 Anchored pointer repair

Requirement: [REQ-ADC-001](../specs/runtime-spec.md#req-adc-001). Design: [DES-ADC-001](../design/runtime-design.md#des-adc-001).

**Setup and action:** Use tests/test_adc_intake.py, tests/test_owner_authorization.py, and tests/test_owner_consent.py. Retain the valid-pointer missing/body-mismatch repairs. For pointer-journal damage, build a multi-record Issue history with one independently valid approved anchor and a damaged later record. Plan and authorize exact successor bytes; then test successful append-only repair, retry, missing anchor, wrong Owner, wrong candidate, incomplete/direct-list disagreement, concurrent competing record, observation drift before each append, and ambiguous publication response.

Snapshot all old comments and pointer bytes.

<a id="ora-adc-001"></a>
<a id="ora-adc-001-no-history-rewrite"></a>
#### 6.5.1 ORA-ADC-001 No history rewrite

Only a stable Issue with a complete observation and independently verified approved anchor can accept the separately authorized exact successor. Repair only appends comments: one repair record, the successor ADC, and its pointer record. It preserves every old comment byte, and a retry after an interruption writes only what is missing. No failed, ambiguous, incomplete, or drifting case writes or claims to restore a historical approval.

<a id="tst-jrn-001"></a>
<a id="tst-jrn-001-write-once-fault-injection"></a>
### 6.6 TST-JRN-001 Write-once fault injection

Requirement: [REQ-JRN-001](../specs/runtime-spec.md#req-jrn-001). Design: [DES-JRN-001](../design/runtime-design.md#des-jrn-001).

**Setup and action:** Use tests/test_owner_recovery.py, tests/test_adc_intake.py, tests/test_final_delivery.py, tests/test_deferred_issue_close.py, and tests/test_owner_consent.py. Inject process restart or transport failure immediately before and after Intent, ADC candidate, pointer/Applied record, merge, merge readback, close, and close readback. Test exact retry, each uniquely proven partial resume, ambiguous responses, duplicate records, exhausted retry, subject drift, and a real cross-process lock conflict. Count every remote mutation.

For exception re-entry, exercise a real V1 Binding without an epoch and require planning to block without writes. With a verified epoch, apply a pre-PR exception, run normal epoch PR ensure and read the frozen-binding gate. In the real Git main-integration history fixture, reject a mismatched projected epoch and fail if the history successor rereads the current epoch.

For epoch restoration, use tests/test_epoch_lifecycle.py with the real current-epoch reader. Remove both local files and restore them, then retry. Remove only one file, add a V1 Binding, and remove, duplicate, edit or reassign the published records. Change the branch, the ADC chain and the binding digest of an active receipt. Count remote mutations in every case.

<a id="ora-jrn-001"></a>
<a id="ora-jrn-001-at-most-once-side-effects"></a>
#### 6.6.1 ORA-JRN-001 At-most-once side effects

The exact completed retry is read-only NOOP. A uniquely verified partial operation performs only its next missing step. Every ambiguous, competing, stale, duplicate, or untrusted state blocks before another write; merge, close, ADC pointer, and receipt effects never duplicate.

Restored epoch files equal the lost files byte for byte, and the retry is NOOP. Every incomplete or mismatched case leaves the local files unchanged. Restoration performs no remote write.

<a id="tst-urr-001"></a>
<a id="tst-urr-001-review-reconfirmation-and-plan-preflight"></a>
## 7 TST-URR-001 Review reconfirmation and plan preflight

Requirement: [REQ-URR-001](../specs/runtime-spec.md#req-urr-001). Design: [DES-URR-001](../design/runtime-design.md#des-urr-001).

**Setup and action:** Exercise plan generation and publication preflight, exact predecessor chains, feedback drift and Final Delivery with typed carriers and fake GitHub.

Make three successive approvals, and replay the digest of each earlier approval. Add feedback on several surfaces in the same second. Remove, change, and delete saved events. Add owner feedback after an approval and start rework. Merge an ordinary auto-close PR and a deferred-close PR, and repeat each command.

Add change requests, unresolved threads, and reserved carriers from a verified collaborator and from a nonparticipant. Give one collaborator several events and count the permission lookups. Fail the permission lookup, and omit a thread author. Use an explicitly authenticated read-only reviewer in `external_reviewer` mode. Plan a V3 setup merge for a consumer repository, and change its HEAD and base. Then read back the PR that the owner merged.

Create owner plans from the command for a target Issue and a repository. Executable tests: `tests/test_user_review_cli.py` (permission lookups), `tests/test_consumer_activation.py` (setup plan and merge readback), and `tests/test_owner_authorization.py` (command target and repository).

<a id="ora-urr-001"></a>
<a id="ora-urr-001-reconfirmation-outcomes"></a>
### 7.1 ORA-URR-001 Reconfirmation outcomes

New feedback invalidates a prior approval. Only a new explicit approval for the unchanged subject and the current complete feedback permits delivery. Replay, an invalid predecessor, unresolved threads, edits, deletions, and identity drift remain blocked. An invalid plan fails before any write.

A V4 reconfirmation has its own plan and scope. It cannot use the digest of any earlier approval, and a rejection writes nothing. A missing, changed, or deleted saved event blocks. The plan, the publication, and the final gate each check the latest carrier and the saved snapshot.

After an approved review, new owner feedback can start ordinary rework. The prior approval and the saved events stay unchanged, and the V5 carrier is read back. Edited or later unapproved feedback is rejected.

An ordinary auto-close merge sends one exact-HEAD merge request without deferred-close commit metadata, and a repeated command only reads. The deferred-close path keeps its explicit commit metadata.

A change request or unresolved thread of a verified participant blocks planning, reconfirmation, and final evaluation. A comment or thread of a nonparticipant changes no saved review or delivery feedback. A failed permission lookup, a mismatched identity, or a missing thread author blocks. In `external_reviewer` mode, an explicitly authenticated read-only reviewer can approve.

A reserved carrier of a nonparticipant is ignored. A carrier of an eligible account that is not the owner, or an unknown permission, blocks before a write, and the predecessor chain of the owner stays valid.

A V3 setup merge works for a consumer repository. It binds the exact HEAD and base and requires trusted checks. It also requires an independent approval on the exact HEAD or the solo-owner review that the exact merge plan selects. It rejects an auto-close reference. The V2 setup keeps its identity restrictions.

The permission of each participant is read once for one check. An owner plan contains the target Issue and the repository of the command. After a V3 setup merge, the readback proves the exact HEAD, the approved details, and the merge by the owner, and the Activation Issue stays open.

<a id="issue-101-process-guards-tests"></a>
<a id="process-guards-tests"></a>
## 8 Process guards tests

<a id="tst-grd-001"></a>
<a id="tst-grd-001-approval-order"></a>
### 8.1 TST-GRD-001 Approval order

Requirement: [REQ-GRD-001](../specs/runtime-spec.md#req-grd-001). Design: [DES-GRD-001](../design/runtime-design.md#des-grd-001).

**Setup and action:** Send host events in the correct order and in each wrong order: an approval before the plan is presented, no presentation, a reply for another plan, two plans in one answer, two plans with an equal request text, another answer in between, a changed request text, a reply that only contains an approval phrase, a subagent report, pasted text, another session, a rejection followed by an approval, a damaged record, and a hook failure. Repeat the presentation after an interruption.

Run the terminal command with and without an interactive terminal, and reject a plan there after an approval. Read the request from outputs with and without Japanese letters. Publish an approved ADC with and without its owner decision, with wrong `kind:*` labels, and without labels.

<a id="ora-grd-001"></a>
<a id="ora-grd-001-only-a-recorded-order-permits-a-write"></a>
#### 8.1.1 ORA-GRD-001 Only a recorded order permits a write

The correct order permits exactly one owner decision with unchanged bytes. Every wrong order stops with no GitHub access, names the reason, and leaves no valid approval. An interrupted presentation is requested once and the owner replies only once. No text of a message is stored. The approved ADC of an ordinary single or child Issue is not published without its matching owner decision. This check does not apply to a draft ADC or to the ADC of a parent Issue.

<a id="tst-grd-002"></a>
<a id="tst-grd-002-scope-check-before-commit-and-push"></a>
### 8.2 TST-GRD-002 Scope check before commit and push

Requirement: [REQ-GRD-002](../specs/runtime-spec.md#req-grd-002). Design: [DES-GRD-002](../design/runtime-design.md#des-grd-002).

**Setup and action:** Create real temporary Git repositories. Commit added, changed, deleted, and renamed paths inside and outside the scope, generated files, and several commits. Skip the commit hook and push. Remove, damage, and outdate the snapshot, and rebind the work. Install over a foreign hook and with `core.hooksPath`, and remove the hooks. Remove the runtime. Work on an unbound branch. Use names with a space at the start or the end. Prepare scope plans whose trace link exists at the basis, is supplied by the plan, or can never be supplied.

Include an unrelated document, and a plan that can repair only one of two missing links. Include a fixed design whose module lists are on the lines after their labels. Plan generated files with every copy, with a missing copy of an existing and of a new file, with a missing copy beside a moved and beside a required file, and without a generator. Also plan a copy of an unplanned file, a deleted file, a moved file with and without a list of places, a file that becomes a folder, an input that changes every copy, a joined file, a changed generator, and a generator that fails.

Finalize the accepted plans.

<a id="ora-grd-002"></a>
<a id="ora-grd-002-paths-outside-the-scope-do-not-leave-the-machine"></a>
#### 8.2.1 ORA-GRD-002 Paths outside the scope do not leave the machine

Every path outside the scope stops the commit, and stops the push when the commit hook was skipped. The remote stays unchanged. The snapshot check and the final audit give the same result for the same paths. A foreign hook stays byte-identical. An unbound branch is never stopped. No check before a commit or push reads GitHub. A scope plan that cannot be finalized writes nothing to GitHub. A plan that supplies its own link is accepted. An incomplete plan of generated files names the files to add. A plan that `prepare` cannot decide is left to `finalize`.

<a id="tst-grd-003"></a>
<a id="tst-grd-003-early-merge-and-acceptance-checks"></a>
### 8.3 TST-GRD-003 Early merge and Acceptance checks

Requirement: [REQ-GRD-003](../specs/runtime-spec.md#req-grd-003). Design: [DES-GRD-003](../design/runtime-design.md#des-grd-003).

**Setup and action:** Evaluate Readiness with a missing or wrong closing line, another closing Issue in the title or a commit message, a base that is not the default branch, a deferred-close pull request, and an omitted merge check. Prepare Acceptance input with complete, missing, older, and ambiguous evidence for each artifact type.

<a id="ora-grd-003"></a>
<a id="ora-grd-003-readiness-agrees-with-the-merge-plan"></a>
#### 8.3.1 ORA-GRD-003 Readiness agrees with the merge plan

Readiness passes only when the merge plan function accepts the same pull request. The deferred-close result is unchanged. The prepared input passes `acceptance validate` without edits when the evidence is complete. Missing or ambiguous kinds stay empty and are reported. Readiness reads the repository, the commits, the closing Issues, and the references of the pull request once each.

<a id="tst-grd-004"></a>
<a id="tst-grd-004-list-of-missing-conditions"></a>
### 8.4 TST-GRD-004 List of missing conditions

Requirement: [REQ-GRD-004](../specs/runtime-spec.md#req-grd-004). Design: [DES-GRD-004](../design/runtime-design.md#des-grd-004).

**Setup and action:** Evaluate an Issue in each stage from missing labels to an open merge. Combine several missing conditions. Make each reader fail once. Record all requests and all files. Write real result records to files and read them with the real readers: all five kinds with `PASS`, V3 Independent Reviews with other verdicts and with a non-blocking finding, V1 and V2 Independent Reviews, an older and a newer Independent Review, a damaged one, and empty and cut ones that lost the HEAD. Cut a record of each kind.

Cut the only review in a folder that the name or a review context assigns to the HEAD. Repeat this without the Plan file of the newest review. Give two records and two User Review results the same file time, and then record one of the two records again. Put unreadable files and many reviews into a folder of another HEAD. Let a review of another HEAD contain the current HEAD as text.

<a id="ora-grd-004"></a>
<a id="ora-grd-004-the-list-is-complete-and-read-only"></a>
#### 8.4.1 ORA-GRD-004 The list is complete and read-only

All missing conditions appear in the required order with the command or action that satisfies them. A failed reader gives `UNKNOWN` and never `SATISFIED`. Owner steps are marked. No request other than a read is sent, and no file changes. With real records, a V3 Independent Review with `PASS` satisfies its condition and the later conditions are evaluated. Another verdict and the V1 and V2 records are `MISSING` with a reason and a next step. The next step after another verdict asks for a fix first.

The newest record decides, and a damaged record of the current HEAD is `UNKNOWN`, also when it lost the HEAD and an older record has `PASS`. A damaged or unreadable record of another HEAD changes nothing. Equal file times with different results or Plans are `UNKNOWN` for every name order, and with equal results they stay `SATISFIED`. The record that is recorded again decides, and the reason names this way. The number of reads grows linearly with the number of old reviews.

<a id="tst-grd-005"></a>
<a id="tst-grd-005-notice-about-comment-edits"></a>
### 8.5 TST-GRD-005 Notice about comment edits

Requirement: [REQ-GRD-005](../specs/runtime-spec.md#req-grd-005). Design: [DES-GRD-005](../design/runtime-design.md#des-grd-005).

**Setup and action:** Start a User Review, resume it, synchronize it, read its status, start one in a wrong phase, stop a start before and after it saves the session, stop a repeated start at each of its reads, and let the session write fail. Stop a start with expected and unexpected error types through the command entry point, and before the repository is known. Stop other commands with the error types of a damaged record. Damage the saved session, the saved feedback snapshot, the saved result, and the Plan. Name the repository in another letter case.

Use a Readiness file of another HEAD, a damaged one, and one that cannot be read. Read the saved records and count the GitHub requests. Evaluate `delivery next` with a missing session, a pending User Review, and an open merge. Read the three Skills in the source and in each host package.

<a id="ora-grd-005"></a>
<a id="ora-grd-005-the-notice-appears-before-and-during-the-review"></a>
#### 8.5.1 ORA-GRD-005 The notice appears before and during the review

A successful start or resume shows that existing comments must not be edited or deleted before the merge. A start that stops shows this too when the session exists, wherever it stops. `sync`, `status`, and a start without a session keep their output fields. This includes a failed session write, a Readiness file of another HEAD, and an unreadable one. A command that cannot continue because of a damaged record stops with status 2 and a reason, which names an unexpected error type. The saved records have no new field, and the requests are the same as before.

All three conditions of `delivery next` show the notice, and their names, order, and fields do not change. Each Skill tells the agent to finish the reports before the start and not to edit or delete comments after it. The three packages have the same text.

<a id="tst-grd-006"></a>
<a id="tst-grd-006-traceability-in-the-contract-before-approval"></a>
### 8.6 TST-GRD-006 Traceability in the contract before approval

Requirement: [REQ-GRD-006](../specs/runtime-spec.md#req-grd-006). Design: [DES-GRD-006](../design/runtime-design.md#des-grd-006).

**Setup and action:** Run the candidate preflight with real contract bytes in a real repository. Use a contract with test documents and no traceability matrix, one that names the matrix as not edited, one with a `Canonical` list, one with a skipped Testing entry, and one with an unreadable Artifact impact. Create the approval plan and the supersede plan for the first contract. Give the same contracts to the rule of the `ready` gate. Read the template and the `adc-authoring` Skill in the source and in each host package.

<a id="ora-grd-006"></a>
<a id="ora-grd-006-the-gap-stops-the-contract-before-approval"></a>
#### 8.6.1 ORA-GRD-006 The gap stops the contract before approval

The contract without the matrix is `BLOCKED`, and the message names `docs/testing/traceability.md` and the Testing entry. No approval plan is created and nothing is written to GitHub. The unreadable Artifact impact is also `BLOCKED`. The contract that names the matrix passes in both forms. The skipped Testing entry passes with a notice about `ready`. The preflight and the `ready` rule give the same decision for every contract with test documents. The preflight sends no GitHub request. The template and the Skill name the matrix, and the three packages have the same text.

<a id="tst-grd-007"></a>
<a id="tst-grd-007-unresolved-findings-need-a-reason"></a>
### 8.7 TST-GRD-007 Unresolved findings need a reason

Requirement: [REQ-GRD-007](../specs/runtime-spec.md#req-grd-007). Design: [DES-GRD-007](../design/runtime-design.md#des-grd-007).

**Setup and action:** Give `audit independent` a `PASS` result with one unresolved finding of each severity. Use a description without a reason, with an empty reason before another line, with a description that only quotes the text inside a sentence, with placeholders, with a link in angle brackets, and with a reason after a list mark. Repeat it with a resolved finding, with several findings, and with a verdict other than `PASS`. Read a saved review that has an unresolved D finding without a reason. Check long descriptions.

Read all Skills, the chat instruction template, and the host READMEs in the source and in each host package. Read the root READMEs, the workflow specification and design, and the lifecycle tests.

<a id="ora-grd-007"></a>
<a id="ora-grd-007-a-finding-without-a-reason-is-not-recorded"></a>
#### 8.7.1 ORA-GRD-007 A finding without a reason is not recorded

A `PASS` result with an unresolved A or B finding is refused, also with a reason. A `PASS` result with another unresolved finding that has no reason, an empty one, a quotation, or the placeholder is refused. The message names every such finding and both ways to continue, and no file is written. A result with a reason, and a result with resolved findings only, is recorded in the same format as before. A verdict other than `PASS` keeps its earlier result. The saved review stays readable. A long description is checked in a short time. No text limits the fixes to blocking findings.

The Skills of work execution, independent review, self-review, contract audit, and delivery control, the template, and the READMEs state the rule, and the three packages have the same text.

<a id="tst-grd-008"></a>
<a id="tst-grd-008-the-same-reviewer-reviews-every-head"></a>
### 8.8 TST-GRD-008 The same reviewer reviews every HEAD

Requirement: [REQ-GRD-008](../specs/runtime-spec.md#req-grd-008). Design: [DES-GRD-008](../design/runtime-design.md#des-grd-008).

**Setup and action:** Record a review with the same `context_id` for two HEADs. Evaluate `delivery next` without a review and with a review that did not pass. Read all Skills and the host READMEs in the source and in each host package, and the root READMEs, the workflow specification and design, and the lifecycle tests.

<a id="ora-grd-008"></a>
<a id="ora-grd-008-the-texts-and-the-next-step-name-one-reviewer"></a>
#### 8.8.1 ORA-GRD-008 The texts and the next step name one reviewer

Both reviews are recorded with the same `context_id`, each for its own HEAD. The next step for the Independent Review names the same reviewer, and the other fields do not change. No text asks for a new reviewer for each HEAD. The `independent-review` Skill names the complete diff, the earlier findings, and the only case for another reviewer. The three packages have the same text.

<a id="issue-111-test-evidence-tests"></a>
<a id="test-evidence-tests"></a>
## 9 Test evidence tests

<a id="tst-tev-001"></a>
<a id="tst-tev-001-test-map"></a>
### 9.1 TST-TEV-001 Test map

Requirement: [REQ-TEV-001](../specs/runtime-spec.md#req-tev-001). Design: [DES-TEV-001](../design/runtime-design.md#des-tev-001).

**Setup and action:** Parse correct and damaged maps. Create Plans with items of each state, with an entry that does not fit its state, with an item that the map does not contain, with another item than the matrix links, with only some of the linked items, without freezing the map, and in a repository without the map. Change the map after the Plan. Run the traceability check, and read the Skills and the standard in the source and in each host package. Use a missing item, an unknown item, a deleted or renamed test function, and a function in a file that the matrix does not link.

<a id="ora-tev-001"></a>
<a id="ora-tev-001-each-test-item-has-one-state"></a>
#### 9.1.1 ORA-TEV-001 Each test item has one state

Only a map that gives each item one state is accepted. A Plan that does not fit the map, or that does not freeze it, is refused, and no Plan is stored. A changed map makes the Plan stale. The output lists mapped, manual, and migrating requirements separately, and a requirement with several items has its weakest state. Without the map, a Plan is created as before and its requirements are migrating. A Plan that names another item or leaves out a linked one is refused. The traceability check names each item and function that does not agree.

The Skills and the standard state the rules for the map, and the three packages have the same text.

<a id="tst-tev-002"></a>
<a id="tst-tev-002-results-of-one-test-run"></a>
### 9.2 TST-TEV-002 Results of one test run

Requirement: [REQ-TEV-002](../specs/runtime-spec.md#req-tev-002). Design: [DES-TEV-002](../design/runtime-design.md#des-tev-002).

**Setup and action:** Run the tool on test files with passing, failing, and skipped tests, a skipped class, a class that skips itself in its setup, a test file in a subfolder, a group that does not end, failing and skipped subtests, an expected failure, an unexpected success, a failing class setup, an import error, and a process that stops early. Give different numbers of processors and processes. Read the workflows of CI and the release, and compare the tests of the earlier command with the tests of all groups. Start it in a changed checkout, and change the checkout during the run.

Collect one results file for two requirements. Collect with a damaged file, another digest, commit, command, environment, time, or exit status, without the file, and with the file for another evidence type.

<a id="ora-tev-002"></a>
<a id="ora-tev-002-the-file-names-what-one-run-executed"></a>
#### 9.2.1 ORA-TEV-002 The file names what one run executed

Each test has its real outcome, and no test that did not run is `PASS`. The run fails when a test fails or has no result, and when a test file is in a subfolder. No run uses more than six processes or more than the processors. CI runs each test of the earlier command once. The output names each test that did not pass. A changed checkout gives no file. Both requirements use one stored file with unchanged bytes. Each mismatch is refused, and no evidence is stored.

<a id="tst-tev-003"></a>
<a id="tst-tev-003-a-requirement-passes-only-with-its-own-tests"></a>
### 9.3 TST-TEV-003 A requirement passes only with its own tests

Requirement: [REQ-TEV-003](../specs/runtime-spec.md#req-tev-003). Design: [DES-TEV-003](../design/runtime-design.md#des-tev-003).

**Setup and action:** Evaluate a mapped requirement with results where its test passed, failed, was skipped, was renamed, or was deleted while the other tests passed. Remove and change the stored results. Use results of another HEAD. Evaluate a migrating and a manual requirement, and saved records from before the map. Calculate the digests of fixed records.

<a id="ora-tev-003"></a>
<a id="ora-tev-003-other-tests-do-not-replace-a-mapped-test"></a>
#### 9.3.1 ORA-TEV-003 Other tests do not replace a mapped test

Only the passing mapped test gives `PASS`. A failed one gives `FAIL` with its name, also when the run has the outcome `FAIL`, and every other case gives `BLOCKED` with the names of the item and the test. Migrating and manual requirements keep the earlier rule. Saved records are read as before, and their digests do not change.

<a id="tst-tev-004"></a>
<a id="tst-tev-004-requirements-of-a-test-specification"></a>
### 9.4 TST-TEV-004 Requirements of a test specification

Requirement: [REQ-TEV-004](../specs/runtime-spec.md#req-tev-004). Design: [DES-TEV-004](../design/runtime-design.md#des-tev-004).

**Setup and action:** Create Plans with a test specification that only has headings for its test items. Use headings with no, one, and two section numbers. Freeze the matrix, leave it out, link the items only to a requirement that the Plan does not need, remove the matrix, make it unreadable, damage its text, and name the items only in a paragraph, a list, a link, a code block, a comment, or a longer name. Add a second test specification without a linked item, and one whose items belong to another requirement. Leave out a requirement of the contract and one of the specification.

Use a test specification that declares its requirements, without a matrix and with a damaged one. Validate a stored Plan, also after the contract gets another requirement. Read the real documents of this repository with `distribution-tests.md` as the only test specification, and compare all items of the matrix with the headings.

<a id="ora-tev-004"></a>
<a id="ora-tev-004-the-frozen-links-decide-the-coverage"></a>
#### 9.4.1 ORA-TEV-004 The frozen links decide the coverage

A Plan is created when the matrix links an item with its own heading to a required requirement, and its required set is exactly the requirements of the contract and of the declaring sources. The stored Plan is read by the same rule: only the missing evidence stays open, and a requirement that the contract gets later is reported as missing. Each other case is refused, no Plan is stored, and the reason names the matrix, the test specification, and the next step. A second test specification without a linked item is refused by its own name, and one for another requirement is accepted.

A Plan without a required requirement is refused as before. A test specification that declares its requirements works without the matrix. With the real documents, `distribution-tests.md` alone is enough, and no requirement of another area is needed. Each item of the matrix has a heading in a real test specification.

<a id="issue-113-output-of-the-reviewer-tests"></a>
<a id="output-of-the-reviewer-tests"></a>
## 10 Output of the reviewer tests

<a id="tst-rvo-001"></a>
<a id="tst-rvo-001-the-reviewer-writes-the-output"></a>
### 10.1 TST-RVO-001 The reviewer writes the output

Requirement: [REQ-RVO-001](../specs/runtime-spec.md#req-rvo-001). Design: [DES-RVO-001](../design/runtime-design.md#des-rvo-001).

**Setup and action:** Write a form, record it and publish it without a result, complete it, and write the form again over the completed file. Call each command through the command line. Name test results of another commit, with a failed test, with another exit status, with a wrong format, and cut off as evidence of a passing and a failed item. Read the Skill in the source and in each host package.

<a id="ora-rvo-001"></a>
<a id="ora-rvo-001-only-a-completed-form-is-a-review"></a>
#### 10.1.1 ORA-RVO-001 Only a completed form is a review

The form contains the current subject, each required item once, and no result. An unfinished form is neither recorded nor published. A completed file keeps its bytes. Unfit test results never support a passing item, and nothing is then published or recorded. The Skill tells the reviewer to write, publish, and report the output, and tells the implementation agent not to change it. The Skills and the lifecycle standard start the checks of one HEAD together, and the review does not wait for the other checks.

<a id="tst-rvo-002"></a>
<a id="tst-rvo-002-the-record-belongs-to-the-unchanged-output"></a>
### 10.2 TST-RVO-002 The record belongs to the unchanged output

Requirement: [REQ-RVO-002](../specs/runtime-spec.md#req-rvo-002). Design: [DES-RVO-002](../design/runtime-design.md#des-rvo-002).

**Setup and action:** Record an unchanged output. Change the verdict, a finding, the list of findings, a checked item, the session text, and only the last byte, with and without a published result, and also with a newly calculated digest. Use each other field of the subject, an old HEAD, an edited comment, an amended result, an unreadable comment, a moved first line, a lost answer from GitHub, a deleted comment, comments and copies of outsiders, a failed review, text that looks like Markdown or a mention, a text that is too long, and control characters.

Publish a `PASS` with an unresolved finding that the work can fix. Use a digest in upper case and an incomplete one. Use a draft pull request and one without the link to the Issue.

<a id="ora-rvo-002"></a>
<a id="ora-rvo-002-a-difference-stops-the-record"></a>
#### 10.2.1 ORA-RVO-002 A difference stops the record

The unchanged output is stored with its exact bytes. Each change stops the record with the reason, and nothing is stored. With a published result, a new digest does not hide the change. A review for another pull request, HEAD, contract, or Plan is refused, and the field is named. Only the newest result of a repository member for the same subject is compared. The same output is published once. It is published again only when its comment was edited or deleted, or when an unreadable comment followed it. A replaced output is refused. A `PASS` with a fixable finding is published but not recorded.

Reviewer text appears literally. A draft pull request and a missing link to the Issue stop every command.

<a id="tst-rvo-003"></a>
<a id="tst-rvo-003-the-result-names-the-limits-of-its-origin"></a>
### 10.3 TST-RVO-003 The result names the limits of its origin

Requirement: [REQ-RVO-003](../specs/runtime-spec.md#req-rvo-003). Design: [DES-RVO-003](../design/runtime-design.md#des-rvo-003).

**Setup and action:** Publish and record an output with each identifier missing, with all missing, and with all present. Write and read a saved review of each format.

<a id="ora-rvo-003"></a>
<a id="ora-rvo-003-an-equal-digest-does-not-raise-the-confidence"></a>
#### 10.3.1 ORA-RVO-003 An equal digest does not raise the confidence

A missing identifier gives `LIMITED`, also when the digest and the comment are equal, and the result and the comment name it. They say that the digest and the account do not show the author. With all identifiers, the result is `HIGH` as before and says that they were not verified. Saved reviews of all three formats are read as before.

<a id="identifiers-from-records-tests"></a>
## 11 Identifiers from records tests

<a id="tst-aid-001"></a>
<a id="tst-aid-001-a-command-reads-the-identifiers-from-the-records"></a>
### 11.1 TST-AID-001 A command reads the identifiers from the records

Requirement: [REQ-AID-001](../specs/runtime-spec.md#req-aid-001). Design: [DES-AID-001](../design/runtime-design.md#des-aid-001).

**Setup and action:** Use complete records of one delivery. Run every command with `auto` and with the written values, and compare what the command receives. Do the same for the three approval operations and their commits. Add a failed newer result and a result of an older HEAD. Record failed, passed, and the same failed result in this order. Write the word too often, next to written values, as the value of an option, and as a file name. Find phase evidence among records of other contracts, Issues, repositories, and transitions. Bind a base with and without an earlier binding.

Finalize a scope plan and a merged pull request, also after a main integration.

<a id="ora-aid-001"></a>
<a id="ora-aid-001-both-forms-give-the-same-values"></a>
#### 11.1.1 ORA-AID-001 Both forms give the same values

Each command receives the same arguments in both forms, and the error output names the found values. Only read requests are sent, and no file changes. The result that was recorded last is taken with its status, and an older HEAD never takes part. A wrong number of words is a usage error. An option value and `./auto` stay ordinary text. The newest phase evidence of the exact transition and contract is passed to the existing check. A bound base stays, and otherwise the remote base is used.

<a id="tst-aid-002"></a>
<a id="tst-aid-002-a-difference-stops-and-names-its-cause"></a>
### 11.2 TST-AID-002 A difference stops and names its cause

Requirement: [REQ-AID-002](../specs/runtime-spec.md#req-aid-002). Design: [DES-AID-002](../design/runtime-design.md#des-aid-002).

**Setup and action:** Change one source at a time: the contract comment, the contract digest, the PRBinding, its Issue and repository, the local HEAD, the HEAD on GitHub, the state and branch of the pull request, a source file, the Plans, and the results. Damage records and make them unreadable. Remove each User Review file. Give two User Review results the same file time. Use the real readers with missing and unreadable files. Commit an approved plan with another pull request or HEAD, and change the pull request, the contract, and the results after the approval.

Stop a `user-review start` after the review began. Use an unsupported operation and mixed values.

<a id="ora-aid-002"></a>
<a id="ora-aid-002-a-difference-stops-before-the-command"></a>
#### 11.2.1 ORA-AID-002 A difference stops before the command

The command does not start, nothing is written, and the result is `BLOCKED`. `record_problem` names the identifier, the state, and the source, and for a HEAD also both values. Missing, stale, ambiguous, damaged, and unreadable records have different states. An older result never replaces a damaged one, and the file name never decides between two different results. Each state has a next step. A changed value after an approval requires a new approval, and a local difference does not. The stopped start still shows the comment notice.

<a id="tst-aid-003"></a>
<a id="tst-aid-003-the-runtime-calculates-digests-and-forms"></a>
### 11.3 TST-AID-003 The runtime calculates digests and forms

Requirement: [REQ-AID-003](../specs/runtime-spec.md#req-aid-003). Design: [DES-AID-003](../design/runtime-design.md#des-aid-003).

**Setup and action:** Create a Plan and evidence with and without the digests. Use a source that is not frozen, a wrong digest, no output file, and two output files. Write a self-audit form, record it without results, complete it, and record it. Complete references in an output with Japanese text, and use a missing file, an unsafe path, a symbolic link, a changed file, and the audit file itself. Stop the replacement of the file.

<a id="ora-aid-003"></a>
<a id="ora-aid-003-a-calculated-digest-equals-the-digest-of-the-bytes"></a>
#### 11.3.1 ORA-AID-003 A calculated digest equals the digest of the bytes

Both inputs give the same Plan digest and the same evidence digest. A wrong digest is refused and not replaced. The form contains the exact subject and each item once, and an unfinished form is refused. Only missing digests are added, other values stay, and after an error or without a missing digest the file keeps its bytes.

<a id="tst-aid-004"></a>
<a id="tst-aid-004-the-instructions-need-no-copied-identifier"></a>
### 11.4 TST-AID-004 The instructions need no copied identifier

Requirement: [REQ-AID-004](../specs/runtime-spec.md#req-aid-004). Design: [DES-AID-004](../design/runtime-design.md#des-aid-004).

**Setup and action:** Read the next step and the reason of each condition, and the command that a missing scope snapshot shows. Read the commands of the Skills in the source and in each host package, in the examples and inside the paragraphs, and the lifecycle standard.

<a id="ora-aid-004"></a>
<a id="ora-aid-004-no-instruction-asks-for-a-copied-identifier"></a>
#### 11.4.1 ORA-AID-004 No instruction asks for a copied identifier

Each example of a command that supports `auto` or `--from-records` uses it, and no example contains a place for a HEAD or a SHA of a base. No Skill tells an agent to pass the session or the feedback snapshot of a User Review, or the returned comment ID of a phase record. The parent integration step is the one exception: it passes the two comment IDs that its own commands returned. The list of `delivery next` and the local commit check have no SHA in their commands. The standard names the rule and the digest of the reviewer as the exception.

<a id="one-command-from-the-plan-to-readiness-tests"></a>
## 12 One command from the Plan to Readiness tests

<a id="tst-run-001"></a>
<a id="tst-run-001-the-plan-input-comes-from-the-traceability-matrix"></a>
### 12.1 TST-RUN-001 The Plan input comes from the traceability matrix

Requirement: [REQ-RUN-001](../specs/runtime-spec.md#req-run-001). Design: [DES-RUN-001](../design/runtime-design.md#des-run-001).

**Setup and action:** Make a form for a contract with one requirement, a mapped item, an item that is not mapped, and a manual item. Add a command and a manual check. Create the Plan from the unchanged form. Remove a row, an Oracle link, and the text of an Oracle, and give a command that cannot be split, an unknown program, and a kind twice. Use named tests of the run of all tests for another kind, and let one of them fail, skip, not run, or belong to another HEAD. Name a test without a link to the contract, and tests of two items of one requirement. Link two Oracles to one test item.

Put a code block and a comment into a procedure.

<a id="ora-run-001"></a>
<a id="ora-run-001-the-form-gives-a-complete-plan"></a>
#### 12.1.1 ORA-RUN-001 The form gives a complete Plan

The form contains each requirement of the changed specification once for each linked test item, with the evidence type of its state, the text of its Oracle, and the sources of the matrix. A requirement of another specification is not in it. The Plan is created without a change. An incomplete matrix or option is refused, and no file is written. Named tests need no second run and give a passing result only when they passed at this HEAD.

<a id="tst-run-002"></a>
<a id="tst-run-002-one-command-runs-the-mechanical-steps"></a>
### 12.2 TST-RUN-002 One command runs the mechanical steps

Requirement: [REQ-RUN-002](../specs/runtime-spec.md#req-run-002). Design: [DES-RUN-002](../design/runtime-design.md#des-run-002).

**Setup and action:** Deliver one Issue only with the form and the run, with real planned commands. Record the files and comments. Do the same steps with the separate commands for the same evidence. Let a command fail, let a mapped test fail or skip, and let it write no result, an old result, an invalid result, or the result of another HEAD, command, environment, or exit status. Cut its output. Plan one command in two environments, and name only one. Count the readings of GitHub for both ways. Change the checkout while a command runs.

<a id="ora-run-002"></a>
<a id="ora-run-002-both-ways-give-the-same-results"></a>
#### 12.2.1 ORA-RUN-002 Both ways give the same results

The run reaches Readiness, and each step is done once. All saved results and comments have the same bytes in both ways. One command gives the records of all its entries. Each faulty command stops the run before the gates and with its reason, and a changed checkout or a missing result records nothing. A command runs only in the named environment. The saved output is named in the reason. The run reads GitHub less often when one command gives several records.

<a id="tst-run-003"></a>
<a id="tst-run-003-the-command-stops-for-another-role-and-continues-later"></a>
### 12.3 TST-RUN-003 The command stops for another role and continues later

Requirement: [REQ-RUN-003](../specs/runtime-spec.md#req-run-003). Design: [DES-RUN-003](../design/runtime-design.md#des-run-003).

**Setup and action:** Stop at each step that needs another role, complete it, and run again. Interrupt the publication of a comment and a running command, also with a signal that is already ignored. Let a required check wait or fail, and complete the self-audit and the review before it passes. Change the HEAD, a source of the Plan, and the contract. Refuse the phase change and Readiness. Use a failed self-audit and review, a failure that is newer than the form, a failed manual observation, a wrong digest of the reviewer, a damaged form, and a changed evidence file.

Run after User Review started, and after the close and the merge.

<a id="ora-run-003"></a>
<a id="ora-run-003-a-run-continues-and-repeats-nothing"></a>
#### 12.3.1 ORA-RUN-003 A run continues and repeats nothing

Each stop names the missing result and the next step. A second run repeats no passing command and adds no comment. Nothing of an older HEAD, Plan, or contract is used, and no older pass replaces a newer failure. Each open condition of the start stops the run. A review that passes first is saved and used later, but opens nothing before the checks pass. The phase does not move without all four results, and a refused phase change or Readiness is not `READY`. In the phase `verification`, each stop names the rework command first.

An interrupted command does not continue alone, and an ignored signal stays ignored. After User Review started, nothing changes.

<a id="tst-run-004"></a>
<a id="tst-run-004-the-actions-are-visible-before-and-after-the-run"></a>
### 12.4 TST-RUN-004 The actions are visible before and after the run

Requirement: [REQ-RUN-004](../specs/runtime-spec.md#req-run-004). Design: [DES-RUN-004](../design/runtime-design.md#des-run-004).

**Setup and action:** Preview the run without a Plan, with a Plan, and with completed forms, and compare all files before and after. Run it normally and read the error output and the result.

<a id="ora-run-004"></a>
<a id="ora-run-004-the-preview-writes-nothing"></a>
#### 12.4.1 ORA-RUN-004 The preview writes nothing

The preview names each command and each write, and no file, comment, or phase changes. A normal run names each command before it starts. The result contains the seconds and the requests of each step, and the references of its new comments only.

<a id="issue-130-approval-request-tests"></a>
<a id="approval-requests-tests"></a>
## 13 Approval requests tests

<a id="tst-apr-001"></a>
<a id="tst-apr-001-the-owner-can-read-the-request"></a>
### 13.1 TST-APR-001 The owner can read the request

Requirement: [REQ-APR-001](../specs/runtime-spec.md#req-apr-001). Design: [DES-APR-001](../design/runtime-design.md#des-apr-001).

**Setup and action:** Read complete summaries in both languages and with both line ends. Remove, repeat, and empty each part, and add other text, a complete and a short SHA, a comment ID, and an operation name. Keep normal words, numbers, and wrapped lines. Write the request of every operation. Use a review with a closed finding, an open finding, and a missing identifier. Start User Review with a pull request text without the summary, and with data that cannot be merged. Write the request of a review that began without the summary.

<a id="ora-apr-001"></a>
<a id="ora-apr-001-the-request-is-complete-and-shows-no-sha"></a>
#### 13.1.1 ORA-APR-001 The request is complete and shows no SHA

Every request names the work, the effect, and the replies, and has no SHA and no operation name. An incomplete summary stops with the expected form, and no session is saved. The results equal the saved records. The description of an open finding and a missing identifier are visible, and a closed finding is not. [ORA-APR-005](#ora-apr-005) gives the result for long descriptions. A review without the summary asks only for the result.

<a id="tst-apr-002"></a>
<a id="tst-apr-002-the-owner-can-open-the-complete-contract"></a>
### 13.2 TST-APR-002 The owner can open the complete contract

Requirement: [REQ-APR-002](../specs/runtime-spec.md#req-apr-002). Design: [DES-APR-002](../design/runtime-design.md#des-apr-002).

**Setup and action:** Propose the same contract twice, after an unconfirmed write, on a closed Issue, and without the summary. Change the comment, its author, and its number before the plan and after the approval. Propose it as a person who cannot publish. Make a request with and without a link, and change the working file after the request.

<a id="ora-apr-002"></a>
<a id="ora-apr-002-the-link-shows-exactly-the-approved-bytes"></a>
#### 13.2.1 ORA-APR-002 The link shows exactly the approved bytes

One comment exists, and its text after the notice equals the bytes of the contract. Nothing is written for a refused contract. No plan exists without an equal comment or the explicit choice to attach the file. The attached copy keeps the bytes of its plan, and its name has the number of the request. A comment that changed after the request stops the publication. An Issue without a `phase:*` label stays in `requirements` after its proposal.

<a id="tst-apr-003"></a>
<a id="tst-apr-003-the-approval-of-user-review-permits-its-merge"></a>
### 13.3 TST-APR-003 The approval of User Review permits its merge

Requirement: [REQ-APR-003](../specs/runtime-spec.md#req-apr-003). Design: [DES-APR-003](../design/runtime-design.md#des-apr-003).

**Setup and action:** Approve a User Review that names the merge, and use the later merge plan. Change the HEAD, the pull request, the Issue, the repository, the base, and the title. Use an exception merge, an approval that did not name the merge, a withdrawn approval, a damaged approval record, and a User Review of a special Issue. Reject the merge plan in another conversation and in the terminal. Reject after several approvals in one conversation, also with a damaged plan, a plan in the older form, and a damaged session record.

Run the command from the approval to the merge, and change the pull request, a gate, and the approval before it.

<a id="ora-apr-003"></a>
<a id="ora-apr-003-only-the-named-merge-needs-no-other-reply"></a>
#### 13.3.1 ORA-APR-003 Only the named merge needs no other reply

The exact merge needs no other reply, its command returns no request, and the merge is requested exactly once. A change or a rejection after the approval makes no merge request. After a damaged approval, the merge can still get its own approval. Each other merge stops until the owner approves it. The list of the next steps says which case applies. The gates directly before the merge still run.

<a id="tst-apr-004"></a>
<a id="tst-apr-004-the-owner-answers-with-a-button"></a>
### 13.4 TST-APR-004 The owner answers with a button

Requirement: [REQ-APR-004](../specs/runtime-spec.md#req-apr-004). Design: [DES-APR-004](../design/runtime-design.md#des-apr-004).

**Setup and action:** Send the events of a dialog with the exact input of a plan and select each button, type an approval phrase, type another text, and close the dialog. Change the text, a button, and the number of questions, write an answer in advance, and show an ended or unknown plan. Send an answer with another identifier, from another session, without a recorded dialog, for a changed question, and twice. Add another remark to the approval, in the input and in the result of the tool. Reject in the first of two dialogs.

Send a message and a rejection while the dialog is open, also at another source HEAD and for a plan that is registered again. Reject in the dialog with a changed and a damaged plan. End an answer with the request as text, with two requests, and with a plan of another source HEAD, with and without the dialog of the host. Repeat this after it was held back, after an answered dialog, after a dialog that failed or returned nothing, and after a message. Use the program of the hook file and the output of the plan commands.

<a id="ora-apr-004"></a>
<a id="ora-apr-004-only-the-answer-of-the-exact-dialog-approves-the-plan"></a>
#### 13.4.1 ORA-APR-004 Only the answer of the exact dialog approves the plan

The approval button and a typed approval phrase each give one approval of exactly this plan. Every other answer, and every changed, old, or foreign event, gives none. A dialog that differs from the exact input does not open, and the reason names `approval_question`. A dialog with an approval phrase as a button does not open while a plan waits, and opens when no plan waits. Dialogs for other questions are not stopped. A selected approval that is not recorded returns a reason, also when an earlier approval of the same plan exists and when a record is damaged. A hook that runs twice returns none.

A rejection in the dialog withdraws the same approvals as a message. A host with the dialog never ends the first answer that asks with text only, and holds back again after each answered dialog and each message, but not after a dialog without an answer. Without the dialog, the results of a text request do not change. Each plan command that needs an approval returns the input of the dialog, and a permitted merge returns none. `delivery next` names the dialog. No text of an answer is stored.

<a id="tst-apr-005"></a>
<a id="tst-apr-005-a-wrong-or-long-summary-is-reported-early"></a>
### 13.5 TST-APR-005 A wrong or long summary is reported early

Requirement: [REQ-APR-005](../specs/runtime-spec.md#req-apr-005). Design: [DES-APR-005](../design/runtime-design.md#des-apr-005).

**Setup and action:** Use `tests/test_owner_authorization.py`, `tests/test_pr_ensure.py`, `tests/test_verification_cli.py`, and `tests/test_p_ases_cli.py`. Use a missing summary, a wrong form, a SHA, and a request with the exact limit and with one more character, also with emoji. Give them to `pr ensure`, `delivery run`, its preview, `user-review start`, `adc preflight --candidate`, `adc propose`, and the plan for a contract. Repeat the pull request commands in `external_reviewer` mode, without a readable profile, in the phase `verification`, and after the start of User Review. Compare the early length with every form of the real request. Use long and short descriptions of open findings. Make a plan for a pointer repair of a contract without a summary.

<a id="ora-apr-005"></a>
<a id="ora-apr-005-every-early-check-gives-the-reason"></a>
#### 13.5.1 ORA-APR-005 Every early check gives the reason

Each command gives the reason with the length and the limit, or with the wrong part. `delivery run` starts no planned command, records nothing, writes nothing to GitHub, and does not name the rework. `user-review start` saves no session, `adc propose` writes no comment, and no plan file exists. The exact limit passes everywhere. The preflight reads no GitHub data and gives the space that is left for the title, and the plan for a pointer repair does not need a summary.

No real request is longer than the early length. Long descriptions are replaced by their number, and `request_details` has each of them complete. With short descriptions, the request and the output are the same as before. The other mode and a started review give no reason for the summary.
