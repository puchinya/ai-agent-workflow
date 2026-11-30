<!-- agent-doc-type: test-specification -->
<!-- agent-doc-schema: 2 -->
# P-ASES Human Review and Integration Test Specification

- Status: Issue #63 is OPEN at `phase:requirements`. Current approved ADC comment #6471580482 has SHA-256 `22ec1585a11d9a791eaf9b0e89baf604775e5168b3f5844a290485a7aab5d218`; its Phase V2 Intent/Applied pair is #6472026312/#6472411402. The V3 recovery generations remain #6469356263/#6469538910 and #6469619562/#6470070164. PR #64 HEAD immediately before this documentation update was `5d1267f1ba436d3681ea261372aca6ea084a757e`; it had no current-head Independent Review V2, Readiness PASS, or User Review record. These changes require fresh exact-HEAD evidence.
- Owning specification: ../specs/workflow-spec.md

<!-- contents:start -->
**Contents**
- [1 Test purpose](#1-test-purpose)
- [2 Test conditions and oracles](#2-test-conditions-and-oracles)
  - [2.1 TST-UR-001 User Review identity and exact subject](#21-tst-ur-001-user-review-identity-and-exact-subject)
    - [2.1.1 ORA-UR-001 Expected result](#211-ora-ur-001-expected-result)
  - [2.2 TST-UR-002 Feedback loops and host provenance](#22-tst-ur-002-feedback-loops-and-host-provenance)
    - [2.2.1 ORA-UR-002 Expected result](#221-ora-ur-002-expected-result)
  - [2.3 TST-UR-003 Parent Integration evidence](#23-tst-ur-003-parent-integration-evidence)
    - [2.3.1 ORA-UR-003 Expected result](#231-ora-ur-003-expected-result)
  - [2.4 TST-UR-004 Final Delivery separation](#24-tst-ur-004-final-delivery-separation)
    - [2.4.1 ORA-UR-004 Expected result](#241-ora-ur-004-expected-result)
  - [2.5 TST-UR-005 Parent User Review](#25-tst-ur-005-parent-user-review)
    - [2.5.1 ORA-UR-005 Expected result](#251-ora-ur-005-expected-result)
  - [2.6 TST-UR-006 Parent Activation provenance and comment history](#26-tst-ur-006-parent-activation-provenance-and-comment-history)
    - [2.6.1 ORA-UR-006 Expected result](#261-ora-ur-006-expected-result)
  - [2.7 TST-F01-001 Fixed migration and consumer routing separation](#27-tst-f01-001-fixed-migration-and-consumer-routing-separation)
    - [2.7.1 ORA-F01-001 Expected result](#271-ora-f01-001-expected-result)
  - [2.8 TST-F01-002 Automatic Activation setup](#28-tst-f01-002-automatic-activation-setup)
    - [2.8.1 ORA-F01-002 Expected result](#281-ora-f01-002-expected-result)
  - [2.9 TST-F01-003 Immutable Activation evidence](#29-tst-f01-003-immutable-activation-evidence)
    - [2.9.1 ORA-F01-003 Expected result](#291-ora-f01-003-expected-result)
  - [2.10 TST-F01-004 Prompt and approval boundary](#210-tst-f01-004-prompt-and-approval-boundary)
    - [2.10.1 ORA-F01-004 Expected result](#2101-ora-f01-004-expected-result)
  - [2.11 TST-F01-005 Strict new-Issue timing](#211-tst-f01-005-strict-new-issue-timing)
    - [2.11.1 ORA-F01-005 Expected result](#2111-ora-f01-005-expected-result)
  - [2.12 TST-F01-006 Historical pin preservation](#212-tst-f01-006-historical-pin-preservation)
    - [2.12.1 ORA-F01-006 Expected result](#2121-ora-f01-006-expected-result)
  - [2.13 TST-F01-007 Successor/reapproval](#213-tst-f01-007-successorreapproval)
    - [2.13.1 ORA-F01-007 Expected result](#2131-ora-f01-007-expected-result)
  - [2.14 TST-F01-008 Effective V2 policy](#214-tst-f01-008-effective-v2-policy)
    - [2.14.1 ORA-F01-008 Expected result](#2141-ora-f01-008-expected-result)
  - [2.15 TST-F01-009 Exact approved Ruleset plan](#215-tst-f01-009-exact-approved-ruleset-plan)
    - [2.15.1 ORA-F01-009 Expected result](#2151-ora-f01-009-expected-result)
  - [2.16 TST-F01-010 Existing Issue non-retroactivity](#216-tst-f01-010-existing-issue-non-retroactivity)
    - [2.16.1 ORA-F01-010 Expected result](#2161-ora-f01-010-expected-result)
  - [2.17 TST-F01-011 V2 record creation time](#217-tst-f01-011-v2-record-creation-time)
    - [2.17.1 ORA-F01-011 Expected result](#2171-ora-f01-011-expected-result)
  - [2.18 TST-F01-012 Prefix and full-history validation](#218-tst-f01-012-prefix-and-full-history-validation)
    - [2.18.1 ORA-F01-012 Expected result](#2181-ora-f01-012-expected-result)
  - [2.19 TST-F01-013 Deferred Issue close and Activation ordering](#219-tst-f01-013-deferred-issue-close-and-activation-ordering)
    - [2.19.1 ORA-F01-013 Expected result](#2191-ora-f01-013-expected-result)
  - [2.20 TST-F01-014 Activation admin session and approval separation](#220-tst-f01-014-activation-admin-session-and-approval-separation)
    - [2.20.1 ORA-F01-014 Expected result](#2201-ora-f01-014-expected-result)
  - [2.21 TST-F01-015 Chat-confirmed authorization and lifecycle gates](#221-tst-f01-015-chat-confirmed-authorization-and-lifecycle-gates)
    - [2.21.1 ORA-F01-015 Expected result](#2211-ora-f01-015-expected-result)
  - [2.22 TST-UR-007 Native Independent Review handoff and User Review start](#222-tst-ur-007-native-independent-review-handoff-and-user-review-start)
    - [2.22.1 ORA-UR-007 Expected result](#2221-ora-ur-007-expected-result)
  - [2.23 TST-UR-008 Independent Review blockers and host provenance](#223-tst-ur-008-independent-review-blockers-and-host-provenance)
    - [2.23.1 ORA-UR-008 Expected result](#2231-ora-ur-008-expected-result)
  - [2.24 TST-UR-009 Attention-safe User Review transition and E2E recovery](#224-tst-ur-009-attention-safe-user-review-transition-and-e2e-recovery)
    - [2.24.1 ORA-UR-009 Expected result](#2241-ora-ur-009-expected-result)
  - [2.25 TST-UR-010 Issue-authoritative User Review kind](#225-tst-ur-010-issue-authoritative-user-review-kind)
    - [2.25.1 ORA-UR-010 Expected result](#2251-ora-ur-010-expected-result)
  - [2.26 TST-F01-016 One-time adopted execution and ordered handoff](#226-tst-f01-016-one-time-adopted-execution-and-ordered-handoff)
    - [2.26.1 ORA-F01-016 Expected result](#2261-ora-f01-016-expected-result)
  - [2.27 TST-F01-017 Adopted epoch forward ADC generation](#227-tst-f01-017-adopted-epoch-forward-adc-generation)
    - [2.27.1 ORA-F01-017 Expected result](#2271-ora-f01-017-expected-result)
  - [2.28 TST-F01-018 Exact Phase evidence recovery](#228-tst-f01-018-exact-phase-evidence-recovery)
    - [2.28.1 ORA-F01-018 Expected result](#2281-ora-f01-018-expected-result)
  - [2.29 TST-F01-031 Generic ADC-authorized Phase restart](#229-tst-f01-031-generic-adc-authorized-phase-restart)
    - [2.29.1 ORA-F01-031 Expected result](#2291-ora-f01-031-expected-result)
- [3 Issue #79 — correction and delivery test Oracles](#3-issue-79-correction-and-delivery-test-oracles)
  - [3.1 TST-F79-001 Dedicated correction](#31-tst-f79-001-dedicated-correction)
    - [3.1.1 ORA-F79-001 Expected result](#311-ora-f79-001-expected-result)
  - [3.2 TST-F79-002 Journal integrity and failure recovery](#32-tst-f79-002-journal-integrity-and-failure-recovery)
    - [3.2.1 ORA-F79-002 Expected result](#321-ora-f79-002-expected-result)
  - [3.3 TST-F79-003 Exact subject and no-progress](#33-tst-f79-003-exact-subject-and-no-progress)
    - [3.3.1 ORA-F79-003 Expected result](#331-ora-f79-003-expected-result)
  - [3.4 TST-F79-004 Optional review findings](#34-tst-f79-004-optional-review-findings)
    - [3.4.1 ORA-F79-004 Expected result](#341-ora-f79-004-expected-result)
  - [3.5 TST-F79-005 User Review session protection](#35-tst-f79-005-user-review-session-protection)
    - [3.5.1 ORA-F79-005 Expected result](#351-ora-f79-005-expected-result)
  - [3.6 TST-F79-006 Explicit merge-plan constraints](#36-tst-f79-006-explicit-merge-plan-constraints)
    - [3.6.1 ORA-F79-006 Expected result](#361-ora-f79-006-expected-result)
  - [3.7 TST-F79-007 Distribution and contract naming](#37-tst-f79-007-distribution-and-contract-naming)
    - [3.7.1 ORA-F79-007 Expected result](#371-ora-f79-007-expected-result)
- [4 Issue #81 — standard-host authorization smoke](#4-issue-81-standard-host-authorization-smoke)
  - [4.1 TST-OAC-001 Same-conversation approval in standard hosts](#41-tst-oac-001-same-conversation-approval-in-standard-hosts)
    - [4.1.1 ORA-OAC-001 Expected result](#411-ora-oac-001-expected-result)
  - [4.2 TST-OAC-006 User Review and PR_MERGE host separation](#42-tst-oac-006-user-review-and-prmerge-host-separation)
    - [4.2.1 ORA-OAC-006 Expected result](#421-ora-oac-006-expected-result)
  - [4.3 TST-OAC-007 Exact User Review rework lifecycle](#43-tst-oac-007-exact-user-review-rework-lifecycle)
    - [4.3.1 ORA-OAC-007 Expected result](#431-ora-oac-007-expected-result)
  - [4.4 TST-OAC-009 Self-host bootstrap sequence](#44-tst-oac-009-self-host-bootstrap-sequence)
    - [4.4.1 ORA-OAC-009 Expected result](#441-ora-oac-009-expected-result)
  - [4.5 TST-OAC-010 Recovery after a recorded V5 decision](#45-tst-oac-010-recovery-after-a-recorded-v5-decision)
    - [4.5.1 ORA-OAC-010 Expected result](#451-ora-oac-010-expected-result)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
- [TST-UR-001](#tst-ur-001) — 2.1 TST-UR-001 User Review identity and exact subject
- [ORA-UR-001](#ora-ur-001) — 2.1.1 ORA-UR-001 Expected result
- [TST-UR-002](#tst-ur-002) — 2.2 TST-UR-002 Feedback loops and host provenance
- [ORA-UR-002](#ora-ur-002) — 2.2.1 ORA-UR-002 Expected result
- [TST-UR-003](#tst-ur-003) — 2.3 TST-UR-003 Parent Integration evidence
- [ORA-UR-003](#ora-ur-003) — 2.3.1 ORA-UR-003 Expected result
- [TST-UR-004](#tst-ur-004) — 2.4 TST-UR-004 Final Delivery separation
- [ORA-UR-004](#ora-ur-004) — 2.4.1 ORA-UR-004 Expected result
- [TST-UR-005](#tst-ur-005) — 2.5 TST-UR-005 Parent User Review
- [ORA-UR-005](#ora-ur-005) — 2.5.1 ORA-UR-005 Expected result
- [TST-UR-006](#tst-ur-006) — 2.6 TST-UR-006 Parent Activation provenance and comment history
- [ORA-UR-006](#ora-ur-006) — 2.6.1 ORA-UR-006 Expected result
- [TST-F01-001](#tst-f01-001) — 2.7 TST-F01-001 Fixed migration and consumer routing separation
- [ORA-F01-001](#ora-f01-001) — 2.7.1 ORA-F01-001 Expected result
- [TST-F01-002](#tst-f01-002) — 2.8 TST-F01-002 Automatic Activation setup
- [ORA-F01-002](#ora-f01-002) — 2.8.1 ORA-F01-002 Expected result
- [TST-F01-003](#tst-f01-003) — 2.9 TST-F01-003 Immutable Activation evidence
- [ORA-F01-003](#ora-f01-003) — 2.9.1 ORA-F01-003 Expected result
- [TST-F01-004](#tst-f01-004) — 2.10 TST-F01-004 Prompt and approval boundary
- [ORA-F01-004](#ora-f01-004) — 2.10.1 ORA-F01-004 Expected result
- [TST-F01-005](#tst-f01-005) — 2.11 TST-F01-005 Strict new-Issue timing
- [ORA-F01-005](#ora-f01-005) — 2.11.1 ORA-F01-005 Expected result
- [TST-F01-006](#tst-f01-006) — 2.12 TST-F01-006 Historical pin preservation
- [ORA-F01-006](#ora-f01-006) — 2.12.1 ORA-F01-006 Expected result
- [TST-F01-007](#tst-f01-007) — 2.13 TST-F01-007 Successor/reapproval
- [ORA-F01-007](#ora-f01-007) — 2.13.1 ORA-F01-007 Expected result
- [TST-F01-008](#tst-f01-008) — 2.14 TST-F01-008 Effective V2 policy
- [ORA-F01-008](#ora-f01-008) — 2.14.1 ORA-F01-008 Expected result
- [TST-F01-009](#tst-f01-009) — 2.15 TST-F01-009 Exact approved Ruleset plan
- [ORA-F01-009](#ora-f01-009) — 2.15.1 ORA-F01-009 Expected result
- [TST-F01-010](#tst-f01-010) — 2.16 TST-F01-010 Existing Issue non-retroactivity
- [ORA-F01-010](#ora-f01-010) — 2.16.1 ORA-F01-010 Expected result
- [TST-F01-011](#tst-f01-011) — 2.17 TST-F01-011 V2 record creation time
- [ORA-F01-011](#ora-f01-011) — 2.17.1 ORA-F01-011 Expected result
- [TST-F01-012](#tst-f01-012) — 2.18 TST-F01-012 Prefix and full-history validation
- [ORA-F01-012](#ora-f01-012) — 2.18.1 ORA-F01-012 Expected result
- [TST-F01-013](#tst-f01-013) — 2.19 TST-F01-013 Deferred Issue close and Activation ordering
- [ORA-F01-013](#ora-f01-013) — 2.19.1 ORA-F01-013 Expected result
- [TST-F01-014](#tst-f01-014) — 2.20 TST-F01-014 Activation admin session and approval separation
- [ORA-F01-014](#ora-f01-014) — 2.20.1 ORA-F01-014 Expected result
- [TST-F01-015](#tst-f01-015) — 2.21 TST-F01-015 Chat-confirmed authorization and lifecycle gates
- [ORA-F01-015](#ora-f01-015) — 2.21.1 ORA-F01-015 Expected result
- [TST-UR-007](#tst-ur-007) — 2.22 TST-UR-007 Native Independent Review handoff and User Review start
- [ORA-UR-007](#ora-ur-007) — 2.22.1 ORA-UR-007 Expected result
- [TST-UR-008](#tst-ur-008) — 2.23 TST-UR-008 Independent Review blockers and host provenance
- [ORA-UR-008](#ora-ur-008) — 2.23.1 ORA-UR-008 Expected result
- [TST-UR-009](#tst-ur-009) — 2.24 TST-UR-009 Attention-safe User Review transition and E2E recovery
- [ORA-UR-009](#ora-ur-009) — 2.24.1 ORA-UR-009 Expected result
- [TST-UR-010](#tst-ur-010) — 2.25 TST-UR-010 Issue-authoritative User Review kind
- [ORA-UR-010](#ora-ur-010) — 2.25.1 ORA-UR-010 Expected result
- [TST-F01-016](#tst-f01-016) — 2.26 TST-F01-016 One-time adopted execution and ordered handoff
- [ORA-F01-016](#ora-f01-016) — 2.26.1 ORA-F01-016 Expected result
- [TST-F01-017](#tst-f01-017) — 2.27 TST-F01-017 Adopted epoch forward ADC generation
- [ORA-F01-017](#ora-f01-017) — 2.27.1 ORA-F01-017 Expected result
- [TST-F01-018](#tst-f01-018) — 2.28 TST-F01-018 Exact Phase evidence recovery
- [ORA-F01-018](#ora-f01-018) — 2.28.1 ORA-F01-018 Expected result
- [TST-F01-031](#tst-f01-031) — 2.29 TST-F01-031 Generic ADC-authorized Phase restart
- [ORA-F01-031](#ora-f01-031) — 2.29.1 ORA-F01-031 Expected result
- [TST-F79-001](#tst-f79-001) — 3.1 TST-F79-001 Dedicated correction
- [ORA-F79-001](#ora-f79-001) — 3.1.1 ORA-F79-001 Expected result
- [TST-F79-002](#tst-f79-002) — 3.2 TST-F79-002 Journal integrity and failure recovery
- [ORA-F79-002](#ora-f79-002) — 3.2.1 ORA-F79-002 Expected result
- [TST-F79-003](#tst-f79-003) — 3.3 TST-F79-003 Exact subject and no-progress
- [ORA-F79-003](#ora-f79-003) — 3.3.1 ORA-F79-003 Expected result
- [TST-F79-004](#tst-f79-004) — 3.4 TST-F79-004 Optional review findings
- [ORA-F79-004](#ora-f79-004) — 3.4.1 ORA-F79-004 Expected result
- [TST-F79-005](#tst-f79-005) — 3.5 TST-F79-005 User Review session protection
- [ORA-F79-005](#ora-f79-005) — 3.5.1 ORA-F79-005 Expected result
- [TST-F79-006](#tst-f79-006) — 3.6 TST-F79-006 Explicit merge-plan constraints
- [ORA-F79-006](#ora-f79-006) — 3.6.1 ORA-F79-006 Expected result
- [TST-F79-007](#tst-f79-007) — 3.7 TST-F79-007 Distribution and contract naming
- [ORA-F79-007](#ora-f79-007) — 3.7.1 ORA-F79-007 Expected result
- [TST-OAC-001](#tst-oac-001) — 4.1 TST-OAC-001 Same-conversation approval in standard hosts
- [ORA-OAC-001](#ora-oac-001) — 4.1.1 ORA-OAC-001 Expected result
- [TST-OAC-006](#tst-oac-006) — 4.2 TST-OAC-006 User Review and PR_MERGE host separation
- [ORA-OAC-006](#ora-oac-006) — 4.2.1 ORA-OAC-006 Expected result
- [TST-OAC-007](#tst-oac-007) — 4.3 TST-OAC-007 Exact User Review rework lifecycle
- [ORA-OAC-007](#ora-oac-007) — 4.3.1 ORA-OAC-007 Expected result
- [TST-OAC-009](#tst-oac-009) — 4.4 TST-OAC-009 Self-host bootstrap sequence
- [ORA-OAC-009](#ora-oac-009) — 4.4.1 ORA-OAC-009 Expected result
- [TST-OAC-010](#tst-oac-010) — 4.5 TST-OAC-010 Recovery after a recorded V5 decision
- [ORA-OAC-010](#ora-oac-010) — 4.5.1 ORA-OAC-010 Expected result
<!-- heading-map:end -->


<a id="test-purpose"></a>
## 1 Test purpose

Verify human User Review, child Integration, and final merge gates as independent exact-subject records. The normal child phase evidence and initial kind/phase labels are covered by [TST-WF-009](workflow-tests.md#tst-wf-009); these parent migration tests continue to exercise the fixed #26–#32 exception boundary.

<a id="test-conditions-and-oracles"></a>
## 2 Test conditions and oracles

<a id="tst-ur-001"></a>
<a id="tst-ur-001-user-review-identity-and-exact-subject"></a>
### 2.1 TST-UR-001 User Review identity and exact subject

**Setup and action:** Submit current and stale approvals from human, bot, and unrelated accounts; change HEAD, ADC, Readiness, feedback, and review-thread resolution between reads. Drive the CLI through `start → sync → status` with `session.json` present in the snapshot directory. Include an older valid same-session V4→V5 history plus a Recovery V1 control, start a new exact session, and confirm all three commands return PENDING with the same session; then add one exact current-session V4 and confirm APPROVED. Mutate V4/V5 immutable subject fields, duplicate or replay carriers, edit/delete feedback, omit direct reads, stale Readiness/HEAD/actor, and leave unresolved threads. Then alter a correctly named snapshot without changing its SHA filename and add an unknown JSON filename.

<a id="ora-ur-001"></a>
<a id="ora-ur-001-expected-result"></a>
#### 2.1.1 ORA-UR-001 Expected result

Only a current human approval on the exact subject passes. A complete valid history without a current-session carrier returns PENDING and preserves the immutable session; the only same-session two-carrier history allowed is one APPROVED V2/V3/V4 followed by V5 with identical immutable subject fields. V5 and Recovery V1 never approve. Edits, deletions, subject drift, stale state, incomplete pagination/direct reads, replay, or unresolved threads remain BLOCKED. A valid filename with modified bytes or an unexpected JSON filename fails closed.

<a id="tst-ur-002"></a>
<a id="tst-ur-002-feedback-loops-and-host-provenance"></a>
### 2.2 TST-UR-002 Feedback loops and host provenance

**Setup and action:** Exercise all four GitHub feedback surfaces, repeated/edited/deleted events, direct host approval, a quoted message, an attachment, and an unverified CLI JSON event. For PR conversation and diff comments, test the exact two-line `P-ASES-DECISION: CHANGES_REQUESTED` plus `P-ASES-HEAD: <SHA-40>` body, current versus stale HEAD, inline `commit_id` match, authorized versus unrelated human, bot, quote, malformed syntax, and ordinary natural-language requests.

<a id="ora-ur-002"></a>
<a id="ora-ur-002-expected-result"></a>
#### 2.2.1 ORA-UR-002 Expected result

Only a current authorized human's exact, unquoted, whole-body decision on the current HEAD returns the same Issue/PR to execution. Inline `commit_id` must match. Bot, unauthorized, stale, quoted, malformed, and natural-language comments do not trigger the transition. Host events require verified current-user provenance; questions and unresolved threads do not approve.

<a id="tst-ur-003"></a>
<a id="tst-ur-003-parent-integration-evidence"></a>
### 2.3 TST-UR-003 Parent Integration evidence

**Setup and action:** Remove, duplicate, open, fork, unmerged, out-of-main, and cyclic child records; invert a dependency merge timestamp; alter a merge SHA; omit or stale typed Verification/Acceptance evidence; and submit an arbitrary local PASS JSON with fabricated artifact bytes. Create a real temporary Git commit and bind its actual HEAD SHA to fake GitHub Actions run/job/step/Check Run API records. Test CI push-run selection, latest run/attempt, exact `main` SHA/repository/workflow path, all four matrix jobs, App ID `15368`, job Check Run URL binding, exact step conclusions, the manual parent-acceptance workflow, and missing/failed/skipped steps. Confirm the verifier reconstructs the evidence comment from API data and rejects a caller payload even when all fabricated SHA-256 values are internally consistent. Test double read by exact comment ID, edit timestamp/body, deletion, wrong author, wrong repository/Issue, wrong main/ADC, duplicate same-run comments, changed bytes, stale/superseded runs, and wrong App ID. Vary volatile avatar/profile URLs and login casing across direct, list, and second-direct reads; the same ID/type and case-insensitive login must pass, while a different normalized login or immutable comment/actor field blocks. Require author and authenticated-user IDs to be positive integers (excluding booleans); missing, zero, negative, and boolean IDs block. Exercise the publisher's `REUSED` path with those avatar variants, asserting no additional POST and blocking an authenticated-author mismatch. Exercise the public `issue integration-check` route with fixture GitHub endpoints while leaving `_read_parent_integration` unmocked; assert PASS with both exact comment IDs and BLOCKED when `main` advances but the comments remain bound to the old SHA. For legacy #26 labels, preflight current `[enhancement]`, apply once, retry idempotently, conflict with an existing phase, and simulate an API response loss after a partial label write. For the parent ADC, omit a pointer and verify the evaluator uses only the current approved child #31 ADC's unique pinned parent-contract declaration; reject duplicate declarations, a different source path/commit, an unapproved child pointer, or an unavailable pinned source.

<a id="ora-ur-003"></a>
<a id="ora-ur-003-expected-result"></a>
#### 2.3.1 ORA-UR-003 Expected result

Integration passes only for the frozen native child set, exact dependency DAG, closed Issues, one merged same-repository PR per child, main ancestry, and current-main evidence reconstructed from trusted exact-SHA GitHub Actions run/job/step/Check Run API records. An authenticated exact-ID Issue #26 comment stores the derived bytes and run identity outside the named commit; comment edits/deletion, arbitrary local PASS data, wrong App, failed or skipped steps, stale SHA, or superseded run fail closed. Volatile avatar/profile URL differences and login casing alone do not change the authenticated author identity; author and authenticated-user IDs must be positive non-boolean integers, and missing, zero, negative, or boolean IDs fail closed. A different normalized login, author type, or immutable comment field also blocks. The publisher reuses an exact existing subject without POSTing another comment. The actual `issue integration-check` route reads both comments and the native graph through `_read_parent_integration`; it passes only for current-SHA evidence and blocks old-SHA comments after `main` advances. The real-commit test demonstrates the main SHA is not embedded in that commit's own tree.

<a id="tst-ur-004"></a>
<a id="tst-ur-004-final-delivery-separation"></a>
### 2.4 TST-UR-004 Final Delivery separation

**Setup and action:** Vary User Review, GitHub formal review, Required Checks, branch protection, mergeability, and explicit merge authorization independently.

<a id="ora-ur-004"></a>
<a id="ora-ur-004-expected-result"></a>
#### 2.4.1 ORA-UR-004 Expected result

Each gate must be checked separately. Final Delivery never authorizes or performs merge, release, Issue closure, or parent activation.

<a id="tst-ur-005"></a>
<a id="tst-ur-005-parent-user-review"></a>
### 2.5 TST-UR-005 Parent User Review

**Setup and action:** With parent Integration blocked, verify no parent review session starts and `phase:user-review` is not set. With a passing fixed Integration subject, verify the parent phase moves from `integration` to `user-review`, an immutable session binds the parent ADC, six child/merge pairs, and Integration digest, and the first invocation returns pending. Then vary exact parent Issue decision subject, actor identity/type, session timestamp, comment edit/deletion, ADC digest, child merge SHA, and Integration digest. Confirm an exact current human approval is recognized, while approval never sets merge authorization or activation.

<a id="ora-ur-005"></a>
<a id="ora-ur-005-expected-result"></a>
#### 2.5.1 ORA-UR-005 Expected result

Parent User Review starts only after exact Integration PASS. Only a new whole-body `P-ASES-DECISION: APPROVED` plus `P-ASES-SUBJECT: <SHA-256>` parent Issue comment from the authenticated human can approve. Stale, edited, deleted, incomplete, or changed-subject decisions fail closed. Approval leaves parent close, activation, merge, and release as separate gates.

<a id="tst-ur-006"></a>
<a id="tst-ur-006-parent-activation-provenance-and-comment-history"></a>
### 2.6 TST-UR-006 Parent Activation provenance and comment history

**Setup and action:** Build a fixed #26 Activation fixture with six closed child Issues, six merged same-repository PRs, the V1 integration envelope, V2 Verification and Acceptance comments, Actions runs/jobs/steps/Check Runs, an owner approval, and an Activation record. Verify a valid fixture passes after reconstructing both typed V2 comments from GitHub APIs. Then independently vary each V1 PASS flag, digest, HTTPS ref, comment ID, run ID, parent ADC, activation SHA, child merge SHA, Actions App ID, workflow/job/step/check identity, and run status; include nonexistent Actions references and self-asserted PASS with fabricated matching hashes. Add missing, duplicated, edited, deleted, wrong-Issue, wrong-URL, wrong-ID, wrong-owner-ID/login/type, and timestamp-edited approval, Activation, V1 integration, and V2 evidence comments. Change a target comment between direct/list/direct reads. Vary avatar/profile URLs and login casing without changing stable author identity. For historical evidence, issue on successful run R/attempt 1, advance main to a descendant, add failed or successful attempt 2 and a newer run, then verify Activation still reconstructs R/attempt 1 using the attempt-specific run/jobs APIs and exact Check Run IDs. Reject if that attempt is unavailable, its run metadata differs, or any pinned job, step, App, SHA, or Check Run changed; new evidence issuance must reject superseded attempts/runs. Finally advance current main to a descendant commit after successful Activation and verify the original Activation remains valid; move the Activation commit off main and verify it blocks.

<a id="ora-ur-006"></a>
<a id="ora-ur-006-expected-result"></a>
#### 2.6.1 ORA-UR-006 Expected result

Activation passes only when the complete exact-SHA Verification and Acceptance evidence is reconstructed from trusted GitHub Actions API records (App ID 15368), the approved parent ADC and all six real child merge SHAs match, and current main contains the activation commit. New evidence issuance requires the latest successful matching run and attempt. Historical Activation validation pins the run ID/attempt recorded in each V2 comment and rebuilds that attempt using GitHub's attempt-specific run and jobs APIs; a newer run/attempt does not invalidate it. A missing/unavailable historical attempt, changed run metadata, or altered job/step/Check Run must block without fallback to comment PASS fields or cache. Caller PASS flags, digests, or URLs alone never establish Activation. Approval, Activation, and referenced evidence comments pass only when each is unique and direct/list/direct identity matches across ID, exact body, `created_at == updated_at`, Issue/HTML/API URLs, and stable owner User ID/login/type. Edited, deleted, duplicated, misattributed, misbound, or changing records and any API failure block. Avatar/profile-only differences and login casing are tolerated. Advancing main preserves a valid historical activation as long as its commit remains on main.

<a id="tst-f01-001"></a>
<a id="tst-f01-001-fixed-migration-and-consumer-routing-separation"></a>
### 2.7 TST-F01-001 Fixed migration and consumer routing separation

**Setup and action:** Keep the existing #26–#32 fixed-cohort fixtures. Route ordinary Issue #27 in a distinct owner/repository through consumer Activation. Vary repository case, missing locator, wrong repository URL, PR resource, pre-Activation creation time, and a same-number Issue in a different repository.

<a id="ora-f01-001"></a>
<a id="ora-f01-001-expected-result"></a>
#### 2.7.1 ORA-F01-001 Expected result

Only exact P-ASES repository/cohort pairs use migration Bootstrap. A consumer Issue numbered #27 has no migration authority; it receives a consumer Gate Selection only when its repository-specific Activation record is valid and its creation time is later.

<a id="tst-f01-002"></a>
<a id="tst-f01-002-automatic-activation-setup"></a>
### 2.8 TST-F01-002 Automatic Activation setup

**Setup and action:** Run setup with no profile and no marked Issue, with a valid profile and no Activation locator, with an existing unique marker/open PR, and with duplicate Issue/PR markers. Use a local Git repository and bare remote to verify that a dirty `.agent/project.json` is the only path staged and pushed. Simulate a transient PR creation API failure after push, then retry without mocking profile writing or Git commits; verify exact branch recovery creates the PR. Repeat the failure with an independent checkout B cloned using `--single-branch --branch main` before the setup branch is pushed; retry from B, verify it fetches the exact remote branch and matches the previously observed full SHA before creating a local branch, then confirm the PR is created from the recovered commit. Add an unrelated staged, modified, or untracked path and verify staging is rejected. Re-run exact setup and verify it reuses the same Issue/PR. Also call setup from a clean PR feature branch, a dirty default worktree, a detached checkout, and a default checkout whose local HEAD differs from the GitHub branch SHA; assert each is rejected with zero GitHub writes. For the feature branch, snapshot its HEAD, Issue #63 `ExecutionBinding`, V1 `PRBinding`, and Issue #63 history and verify all remain unchanged. The positive setup case must start on a clean default branch whose local HEAD, bare-remote SHA, and GitHub branch SHA are identical.

<a id="ora-f01-002"></a>
<a id="ora-f01-002-expected-result"></a>
#### 2.8.1 ORA-F01-002 Expected result

The direct prompt needs no Issue number. One marked Activation Issue and one exact setup PR are created or reused. Only `.agent/project.json` is committed. After a PR API failure, an exact pushed branch can resume from the original checkout or an independent checkout that fetched only the default branch; remote `ls-remote` and fetched full SHA must match before the local branch is created. A branch with changed ancestry, extra paths, different bytes, or an SHA race between observation and fetch blocks. Setup starts only from a clean worktree on the repository default branch with local HEAD equal to the GitHub default-branch SHA. Feature, dirty, detached, or stale checkouts fail before a GitHub write; rejection leaves the PR #64 branch, bindings, and Issue #63 history unchanged. The PR is reviewable; setup alone cannot activate or relabel Issues.

<a id="tst-f01-003"></a>
<a id="tst-f01-003-immutable-activation-evidence"></a>
### 2.9 TST-F01-003 Immutable Activation evidence

**Setup and action:** Verify an admin-merged setup PR with exact `.agent/project.json`, approved ADC pointer, one latest required check per trusted App ID that was created and completed successfully no later than `merged_at`, and merge SHA on current main. Vary missing/malformed ADC pointer, comment deletion/edit, duplicate approval/record, wrong user ID/login/type, non-admin merger, wrong PR file/base/head/repository, failed or pending latest Check Run at merge, post-merge successful retry, equal `created_at` timestamps with distinct Check Run IDs, wrong merge SHA, and a mutation between direct/list/direct reads. Verify that the Check Run ID tie-break is deterministic, that a post-merge success cannot replace a failed/pending run at merge, and that a successful pre-merge run remains pinned when a later post-merge rerun appears. Record exact qualifying Check Run IDs and validate historical records by those IDs. Append a successor and verify its predecessor.

<a id="ora-f01-003"></a>
<a id="ora-f01-003-expected-result"></a>
#### 2.9.1 ORA-F01-003 Expected result

Activation is recorded only from the exact verified merge by the authenticated current admin. Every approval/record pair binds ADC proposal and approval, canonical profile digest, PR identity, merge, actor, predecessor, and exact successful Check Run IDs/evidence. New issuance chooses the latest run created by merge time, ordered by `(created_at, Check Run ID)`, and requires its successful completion no later than `merged_at`. A failed or pending selected run blocks even if a later rerun succeeds; a successful pre-merge run remains the pinned evidence when a later post-merge rerun appears. History reads fetch pinned run IDs and verify the recorded completion time does not exceed merge time. Any edit, deletion, duplicate, ambiguous history, API failure, or mid-read change fails closed. Exact retries do not append duplicate history.

<a id="tst-f01-004"></a>
<a id="tst-f01-004-prompt-and-approval-boundary"></a>
### 2.10 TST-F01-004 Prompt and approval boundary

**Setup and action:** Execute the exact prompt `P-ASESを有効化して。` from a consumer repository. Confirm the first command creates only the Issue, proposed ADC, project config branch, and PR. Try verification before merge, by a non-admin, under another authenticated user, with a caller-supplied identity, stale ADC, and without a successful trusted check. Then merge the exact setup PR as an admin and retry verification.

<a id="ora-f01-004"></a>
<a id="ora-f01-004-expected-result"></a>
#### 2.10.1 ORA-F01-004 Expected result

The prompt requests setup only. The exact admin merge is explicit policy approval; post-merge verification appends one approval and record only after reconstructing all evidence. ADC publication, ownership metadata, caller identity, or PASS text alone never activates.

<a id="tst-f01-005"></a>
<a id="tst-f01-005-strict-new-issue-timing"></a>
### 2.11 TST-F01-005 Strict new-Issue timing

**Setup and action:** Compare Issue creation times before, equal to, and after setup PR `merged_at`, including an Issue created after merge but before the record comment is published. Vary repository identity and PR status. Verify old Issues and existing labels remain unchanged and that an eligible Issue receives one immutable Gate Selection containing Activation Issue number, record ID, and digest.

<a id="ora-f01-005"></a>
<a id="ora-f01-005-expected-result"></a>
#### 2.11.1 ORA-F01-005 Expected result

Only same-repository non-PR Issues created strictly after the verified setup PR merge time select `p-ases-v1`. An Issue created between merge and evidence publication is eligible; an Issue created at or before merge remains `UNDETERMINED` without label side effects.

<a id="tst-f01-006"></a>
<a id="tst-f01-006-historical-pin-preservation"></a>
### 2.12 TST-F01-006 Historical pin preservation

**Setup and action:** Create and persist a Gate Selection against Activation A, append successor B, and call gate-policy again for the already-selected Issue. Also create an unselected Issue between A and B and select it only after B exists. Vary the pinned comment ID/digest, predecessor chain, current Issue ADC, kind/phase labels, work binding, receipts, and exact-subject evidence.

<a id="ora-f01-006"></a>
<a id="ora-f01-006-expected-result"></a>
#### 2.12.1 ORA-F01-006 Expected result

An existing selection remains bound to its exact historical record and gate-policy reuses it after B. A new selection for an Issue created between A and B uses A; an Issue created after B uses B. The complete chain and default-branch ancestry validate, and a successor cannot rewrite a selection or bypass ordinary phase checks.

<a id="tst-f01-007"></a>
<a id="tst-f01-007-successorreapproval"></a>
### 2.13 TST-F01-007 Successor/reapproval

**Setup and action:** Supersede the Activation ADC or remove/restore the profile locator. Attempt selection before the successor merge, replay an old setup PR, and append a valid successor after a new admin merge.

<a id="ora-f01-007"></a>
<a id="ora-f01-007-expected-result"></a>
#### 2.13.1 ORA-F01-007 Expected result

Policy or locator changes require a new setup PR and explicit admin merge. The successor links the previous record, governs only later-created Issues, and leaves earlier Activation records and Gate Selections unchanged. Removing the locator blocks new selections.

<a id="tst-f01-008"></a>
### 2.14 TST-F01-008 Effective V2 policy

**Setup and action:** Configure explicit `solo_owner`, the four trusted Required Checks with App ID 15368, and the Activation Issue/history. Start with an empty Ruleset and invoke `consumer-activation-setup`; verify the exact committed setup branch and canonical policy plan are persisted but no V2 setup PR or Ruleset write exists. Exercise exact owner decision plus trusted Admin apply, then resume Activation and verify it reads the already-owned policy as zero-write `NOOP` before creating the policy-bound setup PR. Also test a matching owned Ruleset, an owned drift requiring one authorized PUT, stale profile/branch/plan subjects and automatic plan regeneration, a changed effective-policy digest against an existing open setup PR (preserve the old immutable proposal and create a new branch/plan/PR generation), missing check/App ID inputs, wrong default branch, inactive enforcement, wrong check context/App ID, nonzero approvals, bypass actors, missing `non_fast_forward`, unresolved review threads, unowned collision, legacy conflict, and unavailable 403 reads. In `external_reviewer`, verify a missing required-check identity is `INPUT_REQUIRED` with no setup PR and that the complete inventory reports the solo-owner managed Ruleset as `UNSUPPORTED` while preserving V1 behavior.

<a id="ora-f01-008"></a>
#### 2.14.1 ORA-F01-008 Expected result

Empty policy is a resumable exact-plan/approval stage, not a missing-Ruleset setup failure; the V2 setup PR is absent until policy verification succeeds. Once owner decision and trusted Admin apply complete, the same Activation resumes, sees a zero-write NOOP, and only then creates the PR bound to Ruleset ID, applied-record ID, setup branch, and effective-policy digest. A stale policy-bound PR stays unchanged; the next authorized policy generation has a fresh exact branch/plan subject and a separate setup PR. V2 is recorded only when branch, effective rules, Ruleset details, legacy protection, mode, checks, and admin identity are all readable and match. A 403 is `UNAVAILABLE`, never “not configured.” Stale profile/branch/plan inputs, missing trusted checks, unowned collision, or legacy conflict cannot produce an ACTIVE result. The external-reviewer inventory is complete and reports only mode-inapplicable solo-owner policy as `UNSUPPORTED`; missing required checks remain `INPUT_REQUIRED` and cannot be reported as ACTIVE.

<a id="tst-f01-009"></a>
### 2.15 TST-F01-009 Exact approved Ruleset plan

**Setup and action:** Generate a plan for empty, exact, owned-different, and same-name-unowned repository Ruleset states. Change repository ID, owner ID, configured Activation Issue, default branch SHA, committed profile bytes, mode, checks/App IDs, Ruleset ID/digest, predecessor, PR impact, and approval comment between planning and apply. Vary wrong author, edited/deleted/duplicated comment, wrong Issue, wrong repository, invalid plan digest, missing admin permission, API 403, and concurrent state changes. Simulate process death after a successful POST or PUT but before ownership-record publication, then retry from a fresh invocation with the exact plan and approval. Also combine legacy required approvals of one with a valid Ruleset requiring zero.

<a id="ora-f01-009"></a>
#### 2.15.1 ORA-F01-009 Expected result

Only the exact unedited owner approval for the unchanged canonical plan permits one POST or one PUT to the uniquely owned repository Ruleset. A persisted write intent lets a fresh invocation recover the exact Ruleset ID/body and predecessor, verify effective policy, and append the matching ownership record with no second write. An unowned same-name Ruleset with no intent cannot be adopted. An exact current state is a no-op. All stale, ambiguous, unauthorized, raced, or unreadable states block without modifying other Rulesets or retrying blindly. A legacy approval requirement of one plus Ruleset approvals of zero is `MISMATCH`; the legacy requirement is never replaced by the Ruleset value. Successful writes require exact detail and effective-policy readback plus append-only ownership evidence.

<a id="tst-f01-010"></a>
### 2.16 TST-F01-010 Existing Issue non-retroactivity

**Setup and action:** Pin an Issue to V1, append V2, then corrupt only a successor record and call both gate-policy and phase evidence for the old Issue. Separately alter its selected V1 prefix and current live Ruleset. Compare Issue ADC, Gate Selection comment, labels, PRBinding, checkpoints, and prior evidence before and after.

<a id="ora-f01-010"></a>
#### 2.16.1 ORA-F01-010 Expected result

Successor-only corruption does not invalidate a valid old V1 Issue. Corruption within its selected prefix or a current live policy mismatch blocks without rewriting its gate, labels, ADC, PR, or historical evidence.

<a id="tst-f01-011"></a>
### 2.17 TST-F01-011 V2 record creation time

**Setup and action:** Compare Issue `created_at` with the V2 setup PR `merged_at` and Activation record comment `created_at`. Create Issues before merge, between merge and record publication, exactly at record time, and after record time.

<a id="ora-f01-011"></a>
#### 2.17.1 ORA-F01-011 Expected result

V2 eligibility begins strictly after the Activation record comment's GitHub creation time. Issues in the merge-to-record interval continue using the latest eligible V1 Activation.

<a id="tst-f01-012"></a>
### 2.18 TST-F01-012 Prefix and full-history validation

**Setup and action:** Create a two-record V1→V2 chain and a Ruleset ownership chain. Read existing Gate Selections pinned to V1 and V2 while corrupting later Activation and Ruleset applied records. Then corrupt the selected Activation or its bound Ruleset applied-record prefix. Run new Issue selection, V2 setup, and successor issuance against the same full histories.

<a id="ora-f01-012"></a>
#### 2.18.1 ORA-F01-012 Expected result

Existing Issue reads validate exactly the Activation prefix through their selected record and, for V2, the Ruleset ownership prefix through its exact bound applied-record ID. Corruption after either selected prefix is ignored. A new selection or successor issuance validates the full Activation and Ruleset ownership histories and blocks on any malformed record.

<a id="tst-f01-013"></a>
### 2.19 TST-F01-013 Deferred Issue close and Activation ordering

**Setup and action:** Preserve the ordinary `Closes #41` path: after GitHub auto-closes the Issue, Final Delivery reports finalized without sending another close write. Exercise the Issue #63 order: implementation, successor ADC publication and current-generation Phase receipts, then fresh PR #64 CI, Independent Review, User Review, ordinary Final Delivery, and exact-HEAD `PR_MERGE`. Before merge, prove ordinary Final Delivery never calls Ruleset inventory or effective-policy APIs, including when those APIs return 403 or are unavailable. Require exact P-ASES evidence and `PASES_FINAL_DELIVERY_V3` for `solo_owner`; keep V1/V2 result hashes unchanged and exercise valid and malformed V1/V2/V3 shapes through `_owner_merge_gate`. Do not create, verify, or require a Ruleset before #64 merge. Require exactly one standalone `Refs #63`. The shared detector recognizes case-insensitive `close`/`closes`/`closed`, `fix`/`fixes`/`fixed`, and `resolve`/`resolves`/`resolved`, with optional colons and both `#N` and `OWNER/REPO#N`; repository-qualified references compare owner/repository case-insensitively, so another repository's same-number Issue is not classified as this Issue. Inject `Fixes: #63`, `Closes: #63`, `Resolves puchinya/ai-agent-workflow#63` in PR title/body, every commit message, and planned merge title/message, plus a foreign-repository `...#63` case, duplicate/wrong `Refs`, PR number other than 64, non-empty GitHub `closingIssuesReferences`, an auto-closing Issue cross-reference, and incomplete GraphQL pagination; every unsafe or incomplete case must block before merge with zero merge requests. Confirm the keyword tests block even when `closingIssuesReferences` is empty. Verify that `Refs #63` alone remains safe and the exact safe merge request and current Issue metadata are re-read immediately before merge. The merged PR and actual merge commit readback must use the same closing-reference detector. After merge, verify Issue #63 is still OPEN and return `MERGED_AWAITING_ISSUE_COMPLETION`. Only then complete Activation V2 and separately review/merge its Setup PR. Require the V2 record ID/`created_at`, current owned Ruleset and effective policy to read back from a clean default worktree, with Activation `created_at` later than #64 merge. Finalize #63 with one durable close intent, one Issue PATCH, and direct/list/direct OPEN→CLOSED readback. Test no V2 record, V1-only history, wrong/older effective time, policy drift/403, closed Issue without matching intent, lost close response, and an existing intent while Issue remains OPEN; none may cause a second PATCH or reopen. Keep #60/PR #62 and old #57/#63 evidence unchanged.

<a id="ora-f01-013"></a>
#### 2.19.1 ORA-F01-013 Expected result

Ordinary PRs retain standalone `Closes #N` and GitHub auto-close. ADC formalization and its current-generation Phase receipts precede PR #64 merge. Activation `ACTIVE` is not a #64 merge prerequisite; the pre-merge gate requires its exact-HEAD CI, independent review, User Review, ordinary Ruleset-independent Final Delivery, and distinct `PR_MERGE`. The solo-owner Final Delivery V3 binds actual P-ASES evidence and does not read or require managed/effective Ruleset policy; native GitHub branch/merge constraints are enforced by GitHub when the merge is requested. Only PR #64 uses `Refs #63`; its body, every commit message, planned merge message, GitHub closing-Issue references and Issue cross-reference metadata must prove that merge cannot close #63. Issue #63 remains OPEN after the merge. Post-merge Activation reaches `ACTIVE` only after its separate Setup PR merge, V2 record comment ID/`created_at`, Ruleset ID and effective policy all read back from the current clean default worktree. Only a V2 effective time later than the #64 merge permits the one-shot durable Issue close; every missing, stale, ambiguous or failed proof leaves #63 OPEN and never repeats an ambiguous PATCH.

Retain the existing Activation-owned base-transition regression as a separate compatibility test: construct A, one profile-only setup commit, exact merge B, and a PR HEAD with B integrated. Verify `pr ensure` appends a V2 PRBinding while original ExecutionBinding and V1 PRBinding bytes stay unchanged. Reject ordinary main drift, intervening/extra commits, wrong Setup PR ID or merge SHA, profile mismatch, changed code patch, wrong target identity and absent/tampered evidence. Final Delivery re-reads the typed evidence. This path does not advance PR #64 in the new Issue #63 order because its Activation is post-merge.

<a id="tst-f01-014"></a>
<a id="220-tst-f01-014-activation-admin-session-and-approval-separation"></a>
### 2.20 TST-F01-014 Activation admin session and approval separation

**Setup and action:** Run each of the two explicit Admin commands with default `--auth-mode isolated-gh-device`. Fake success, failure, and interruption of the exact `gh auth login --hostname github.com --web --git-protocol https --insecure-storage` call; verify the private mode-0700 `GH_CONFIG_DIR`, runner-managed PTY challenge display without owner-local TTY, ambient token stripping, parent `gh` config preservation, and cleanup. Cover explicit nonstandard `--auth-mode pat` fallback with local interactive TTY, missing/non-interactive TTY, empty input, cancellation, and a repository-limited owner PAT. Exercise correct and incorrect owner/repository identity, admin permission, legacy protection, Ruleset inventory, and effective branch-rule responses; include 403 and incomplete readbacks. Exercise a clean plan, blocked plan, exact and missing Issue #57 plan approvals, plan drift, and separate command invocations. Interrupt apply after POST or PUT and retry with the same plan and approval. Record prompts, output, plan-file creation, API method sequence, and Issue #57 history before and after. If the runner cannot display the browser challenge, record `ADMIN_DEVICE_LOGIN_UNAVAILABLE` and verify zero Admin/Ruleset writes; do not fabricate PTY availability.

<a id="ora-f01-014"></a>
<a id="2201-ora-f01-014-expected-result"></a>
#### 2.20.1 ORA-F01-014 Expected result

Only the two explicit commands accept Admin authentication. Device mode is the default and uses the human-completed isolated browser challenge with a mode-0700 private config, no inherited token variables, and no change to normal `gh` config; a runner-managed PTY may display the challenge without an owner-local TTY. Explicit PAT fallback reads the owner-created PAT through `getpass` from a trusted owner-local TTY. Unavailable device login, non-TTY PAT fallback, cancellation, identity/admin mismatch, 403, incomplete readback, blocked plan, absent exact approval, or plan drift produces no Ruleset write; a plan file is created only for a blocker-free canonical plan. A valid apply reaches at most the existing single POST or PUT path after exact Issue #57 approval. Interruption recovery performs reads only and does not issue a second write. PAT bytes do not appear in observable output, persisted files, or unrelated command behavior. Device config cleanup does not revoke the GitHub OAuth grant; same-OS-user subprocesses are not a strong sandbox. Authentication, plan approval, User Review, Final Delivery, and merge authorization remain distinct.
<a id="tst-f01-015"></a>
<a id="221-tst-f01-015-owner-decision-relay-and-lifecycle-gates"></a>
### 2.21 TST-F01-015 Chat-confirmed authorization and lifecycle gates

For ADC approval, test direct `publish_adc`, owner-plan preview, chat-confirmed commit, and direct CLI paths with draft-only title/header/status, malformed predecessor, stale predecessor comment/SHA, and exact final successor bytes. Every rejected approved attempt must make zero GitHub writes; draft publication remains unchanged. Keep structural parsing and `verify_adc_generation` able to read an immutable historical approved ADC body that contains the old draft markers. Change candidate bytes after approval and require a new exact-SHA grant.

For the dedicated User Review carrier, assert the exact evaluator seam receives a validated session, complete feedback snapshot, mode, PR author ID and typed V1/V2/V3 evidence. Persist selected V3 scope evidence in the result and revalidate it in Final Delivery against a fresh snapshot and full carrier chain. Preserve `user-review-relay` identity; never recast it as formal PR review or signed host chat. Cover current approval, later feedback, unresolved threads, changed/deleted carrier and result mismatch.

**Setup and action:** Verify the final successor candidate preflight against the current approved pointer before obtaining an exact `ADC_SUPERSEDE` decision; reject any draft-only status or stale predecessor with zero publication writes. Then verify the approved successor ADC and complete forward pointer chain, then run the phase executor without any `PHASE_REBASE` decision. For the first approved successor, assert the legacy V1 ready→requirements pair and at most one label PUT, including recovery after a lost PUT response without a second PUT. Validate the actual historical V1 payloads, which include `executor_user_id`, and verify it matches the GitHub actor. Separately test backward compatibility for the optional field being absent, using the stable comment author and matching Intent/Applied authors. For later ADC generations, seed that exact historical V1 pair and `phase:requirements` state; assert a V2 `adopt_existing_requirements` pair that links predecessor/successor ADC pointers and the preceding Applied ID plus canonical payload digest, double-reads the exact current Issue body and full labels, and makes zero label PUT calls. Assert the old V1/V2 comment bodies remain byte-identical, subsequent generations link contiguously, and a completed current generation is read-only NOOP. Test process interruption after V2 Intent by recovering with only the matching Applied append. Reject duplicate records, an incomplete historical V1 pair, missing or skipped V2 generations, wrong predecessor/digest, stale ADC pointer, changed Issue body/labels, wrong Issue/repository URL, missing pagination page, 403, edit/deletion, and ambiguous readback with no label write or duplicate POST.

For an ADC-generation change with an existing binding, create the old approved generation's Phase receipt, then return a newer approved ADC from `context show`. Verify it reports `STALE_BINDING` and exposes the exact frozen base ref/SHA, branch ref, worktree and initial HEAD. Run the real `work bind` CLI using those values and the newer ADC; assert binding history retains the exact old prefix and appends one new generation with unchanged frozen identity. Snapshot a valid PRBinding V1 file and assert its bytes remain unchanged. Confirm `context show` returns `BOUND`, then publish and read back the same phase transition for the new ADC. Assert the old receipt remains unchanged and the new receipt binds the new ADC pointer/SHA. Verify `work base` is not used to resolve a replacement base.

For chat approval, capture only a current same-conversation user-role response after showing exact repository, Issue, operation, final ADC/plan SHA or PR+HEAD, and diff/gates. Correct explicit approval produces only a bound ephemeral grant; vague “continue”, assistant text, another conversation without trusted transfer, CLI flag, JSON/file, stale subject and non-owner actor produce zero writes. Assert scope hash is not represented as chat signature. When role metadata is unavailable, expect `CHAT_PROVENANCE_UNAVAILABLE`. V1/V2 histories remain unchanged; V3 direct/list/direct must verify exact owner, URL, time, plan/scope, and predecessor.

Carrier discovery must ignore prose/comments that merely mention `PASES_OWNER_DECISION_*` or `PASES_USER_REVIEW_DECISION_*`; unknown/malformed schemas at the actual owner HTML-marker or User Review top-level JSON carrier position still block. Include the Issue #63 contract-comment shape that mentions the schema in prose.

For self-authored `solo_owner` review, preserve delegated V1 and owner-local V2 as legacy records, and test V3 binding of repository/Issue/PR/HEAD/Readiness/ADC/session/prior-feedback/plan/scope. A separate read-only principal can verify the configured owner. Reject wrong owner/actor/PR author, later feedback, unresolved threads, cross-version replay, formal self-approval and incomplete pagination. Re-run Final Delivery against the full current snapshot and require the exact saved selected evidence.

<a id="ora-f01-015"></a>
<a id="2211-ora-f01-015-expected-result"></a>
#### 2.21.1 ORA-F01-015 Expected result

New approved publication rejects any draft/proposal title, draft-only header, nonfinal status, malformed predecessor, or predecessor ID/SHA mismatch before a write; Issue #63 successors require the exact current approved pointer. The same preflight is exercised by planning, commit, publisher, and CLI paths. Historical approved bytes remain structurally readable and immutable. A direct same-conversation exact-scope user-role response can produce operator-reported V3 evidence only when the host provides that role event. This evidence is not a signed chat attestation. V1/V2 meaning and bytes remain unchanged. Separate pinned owner, PR author, actual comment actor, and read-only verifier identities are verified independently. ADC, Ruleset, User Review, Setup PR merge and PR #64 merge remain distinct exact scopes. Phase bootstrap requires no owner decision: the immutable V1 pair records the original physical label transition, while each later ADC generation gets a V2 technical pair. V2 adopts the existing `requirements` phase with unchanged complete labels and zero label writes, links to the immediately preceding Applied payload digest, and rejects gaps or stale Issue/pointer state; interrupted latest V2 work can append only its matching Applied record after readback. Ruleset needs the exact V3 plan decision plus the owner-authenticated #57 two-line approval. Setup and #64 each require exact HEAD gates, with at most one merge request and read-only recovery. Preserve PRBinding V1.

<a id="tst-ur-007"></a>
<a id="tst-ur-007-native-independent-review-handoff-and-user-review-start"></a>
### 2.22 TST-UR-007 Native Independent Review handoff and User Review start

**Setup and action:** Use a current exact PR HEAD, approved ADC/Implementation Contract, complete checklist, full source diff, and test evidence. Exercise the host-native subagent workflow and verify: (1) one dedicated fresh child is spawned and joined without another user confirmation, in a context distinct from implementation; (2) the child reads the exact repository/Issue/PR/HEAD, full Contract, checklist, diff, and tests, then authors a V2 raw result; (3) `review_units` contains every exact ADC requirement and Reviewer Checklist ID once, with PASS/FAIL and evidence references; missing, duplicate, unknown, or failed units block; (4) the parent preserves the raw artifact and does not edit its findings, units, verdict, context ID, or provenance; (5) missing `spawn_session_id`, `reviewer_id`, or `implementation_binding_id` produces `PASES_INDEPENDENT_REVIEW_V3` with `LIMITED` confidence, records exactly which IDs are missing, and does not block a valid complete review; (6) all three present and matching IDs produce `HIGH` confidence; (7) unresolved A/B and reviewer-designated blocking C findings block, while a nonblocking C is recorded without converting C into an implementer A finding; (8) an available mismatching implementation binding, an available same-context spawn/reviewer identity, missing child result, or failed/unknown spawn/join blocks; (9) after child PASS, current Phase, Binding, Verification, Acceptance, Self-Audit, and Required CI are read while the Issue remains in `execution`; blocking findings are fixed at a new HEAD and get a new child; (10) only after all are current and PASS does the host advance to `verification`, run `delivery readiness`, and automatically invoke `user-review start` exactly once; (11) readiness cannot pass in an earlier phase, and recomputation in `user-review` requires the existing immutable session with the same subject and Readiness SHA; (12) session interruption, `PENDING`, back-edge rejection, no automatic approval, ChatGPT as the selected User Review method, and existing history/PR #64 `Refs #63`/Required CI behavior retain their existing gates.

<a id="ora-ur-007"></a>
<a id="ora-ur-007-expected-result"></a>
#### 2.22.1 ORA-UR-007 Expected result

Only a host-created and host-joined dedicated child can supply Independent Review. It authors the raw exact-subject result after reading the whole Contract, checklist, diff, and tests; the parent ingests that result unchanged. The V2 context carries evidence-backed `review_units` for every required ADC and checklist ID, while the persisted V3 record carries those results and typed blocking-C decisions. The host must actually spawn and join the child, but unavailable host identifiers do not mean the review was skipped. `PASES_INDEPENDENT_REVIEW_V3` records `HIGH` when all spawn/session, reviewer, and implementation-binding identifiers are present and match; otherwise it records `LIMITED` and the missing IDs. Missing IDs alone do not block a valid complete child review or Readiness. A missing result, failed/unknown spawn or join, known same-context identity, stale or malformed evidence, available mismatching binding, incomplete unit coverage, unresolved blocking finding, or non-PASS result still blocks. Context ID inequality alone is not host authenticity proof. The host keeps the Issue in `execution` while it completes current Verification, Acceptance, Self-Audit, and a fresh Independent Review. Only their exact-subject PASS set permits the normal transition to `verification`, then Review Readiness, then one automatic User Review start. Runtime Readiness cannot PASS before verification; during user-review it can only reproduce the exact Readiness SHA already bound by the immutable session. A valid start creates one session before feedback collection. If the process stops after session creation but before phase transition, sync resumes that same session without changing `started_at`, writes/reads the full snapshot, and completes/readbacks `phase:user-review`. Wrong phase, missing/mismatched session, or changed subject blocks without overwriting session/snapshot data. `PENDING` with exit code 2 is normal waiting only after the session, full snapshot, and user-review phase all read back; it is not an approval. Blocking review findings are fixed in execution at a new HEAD and require another child review. Once phase is verification, a backward execution transition returns `BLOCKED_PHASE_REWORK_DECISION_REQUIRED`. ChatGPT's selected User Review code-review method is not duplicated and does not replace the explicit User Review decision. Existing history, V3 evidence, `Refs #63`, and Required CI behavior remains unchanged.

<a id="tst-ur-008"></a>
<a id="tst-ur-008-independent-review-blockers-and-host-provenance"></a>
### 2.23 TST-UR-008 Independent Review blockers and host provenance

**Setup and action:** Against the host workflow, inject: (1) an unresolved A or B finding, a reviewer-designated blocking C finding, or a failed checklist item; (2) a child reviewed on an older HEAD followed by a new commit; (3) spawn unavailable, spawn/join failure, timeout, or unknown completion; (4) a genuine joined child result with each host identifier absent in turn, then all identifiers present and matching; (5) an available implementation-binding mismatch, a same-context reviewer identity, malformed identity, or malformed child artifact; (6) an attempted same-agent second prompt, human fallback, or User Review substitution; (7) repeated retry on the same HEAD without progress; (8) an active adapter unable to spawn/join a native child; (9) absent/stale Phase, Binding, Verification, Acceptance, Self-Audit, or Required CI evidence; (10) a missing Binding file with no independently authenticated original tuple, including attempted `work recover`; (11) Readiness invoked in requirements/specification/design/ready/execution; (12) wrong-phase User Review start, missing/stale session or Readiness subject, interrupted session recovery, and a verification-to-execution back edge. Extend this with Issue #79 cases: a V3 D finding is nonblocking (and cannot set `blocks_readiness`), whereas unresolved A/B or blocking C remain blocking; a documented failing mandatory Verification or unresolved A finding at the current HEAD permits one dedicated `verification-rework` Intent/label update/Applied. Inject an edited, orphaned, stale-HEAD or duplicate journal, wrong ADC/PR/Binding, missing current Phase receipt, an existing User Review session, 3 completed corrections, an unchanged HEAD after correction, lost label PUT before and after application, and a disputed GitHub response; verify exact 0/1 write counts and no old-HEAD PASS reuse. Observe review/readiness results, confidence and missing-ID reporting, User Review writes, Issue label updates, exit codes, and all host claims.

<a id="ora-ur-008"></a>
<a id="ora-ur-008-expected-result"></a>
#### 2.23.1 ORA-UR-008 Expected result

Missing host IDs by themselves do not block when a dedicated fresh child was actually spawned and joined and its exact-subject result is valid. Such a result is stored as `PASES_INDEPENDENT_REVIEW_V3` with `LIMITED` confidence and explicit missing-ID fields; complete matching IDs yield `HIGH`. A missing child result, unavailable native spawn/join, failed or unknown completion, malformed/stale evidence, incomplete review-unit set, known same-context identity, available mismatching binding, unresolved blocking finding, or failed checklist still prevents Readiness PASS and User Review start. A single/child Readiness result can PASS only in `verification`, or in `user-review` when the immutable session binds the same exact subject and Readiness SHA. A new session or feedback snapshot is never written in a wrong phase; a missing or stale session in `user-review` blocks. Interruption recovery reuses the same session timestamp and performs normal phase readback. `PENDING` remains exit code 2 and is reported as waiting only after the session, full feedback snapshot, and `phase:user-review` are verified. Verification has no implicit backward edge in `advance`. The explicit, bounded `issue verification-rework` uses exact committed Phase/ADC/Binding/PR/HEAD and a verified failing evidence item; the two journal records and one label PUT are append-only and readback-checked. It permits at most three completed cycles per ADC generation, blocks without progress/after User Review starts, and requires a new descendant HEAD with fresh evidence before returning to verification. A failed/unknown PUT is never retried blindly; an after-state read can recover Applied with no second PUT. D remains nonblocking and legacy V1/V2 review evidence bytes are unchanged. A HEAD change during execution requires a new child; same-HEAD retries require progress. Existing V1/V2 review bytes and digest validation remain unchanged; V3 confidence does not claim host authentication. No final User Review approval is fabricated.

<a id="tst-ur-009"></a>
<a id="tst-ur-009-attention-safe-user-review-transition-and-e2e-recovery"></a>
### 2.24 TST-UR-009 Attention-safe User Review transition and E2E recovery

**Setup and action:** Use the actual `_review_phase_transition` with a mutable FakeGitHub that stores Issue labels and counts replacements. Exercise (1) Readiness phase gating and `user-review start` for `attention:blocked`, `attention:waiting-user`, and `attention:waiting-dependency`; (2) one normal Readiness-PASS start from `phase:verification`; (3) retry/sync with the same exact session; (4) a label PUT that applies but raises a simulated lost-response error; and (5) an existing session followed by stale PR HEAD, Readiness subject, or ADC pointer. Observe Readiness status, session/snapshot/result files, exact Issue kind/phase/attention labels, PUT count, `started_at`, and exit code.

<a id="ora-ur-009"></a>
<a id="ora-ur-009-expected-result"></a>
#### 2.24.1 ORA-UR-009 Expected result

Attention present at a gate or malformed attention state blocks new Readiness PASS and User Review evidence writes; attention is never cleared by this path. If attention appears after session creation, the immutable session remains available for recovery, but the snapshot/result and Phase label update are blocked. A valid verification-phase start creates one session and feedback evidence, changes the actual Issue label to `phase:user-review`, returns `PENDING` with exit code 2, and records no Owner approval. Retrying with the exact existing session preserves `started_at` and issues no additional label PUT. If the first PUT response is lost after it applied, exact Issue readback confirms the intended kind/phase/attention and full label set; a retry resumes as PENDING without another write. Stale HEAD, ADC, or Readiness is blocked and cannot reuse an old session/snapshot/result as current. No User Review decision is inferred.

<a id="tst-ur-010"></a>
<a id="tst-ur-010-issue-authoritative-user-review-kind"></a>
### 2.25 TST-UR-010 Issue-authoritative User Review kind

**Setup and action:** Parse `user-review start`, `sync`, and `status` with and without `--kind`. Through `_user_review_run`, use exact-subject Readiness PASS and mutable Issue fixtures for `kind:single` and `kind:child`; omit `--kind` and exercise start then sync. Also request `--kind child` for a single Issue and inject unknown or duplicate `kind:*` labels. Observe parser values, status/exit code, immutable session, snapshot/result files, exact Issue labels, and label PUT count.

<a id="ora-ur-010"></a>
<a id="ora-ur-010-expected-result"></a>
#### 2.25.1 ORA-UR-010 Expected result

When `--kind` is omitted, the unique verified GitHub Issue `kind:*` label controls the User Review kind. Both `single` and `child` start as PENDING with exit code 2, create the exact session and feedback evidence, and update the actual phase label once; sync reuses the session and performs zero further label PUTs. An explicit mismatched `--kind`, an unknown kind value, or malformed/duplicate GitHub kind labels block before session, snapshot, result, or label writes. The verified Issue kind is passed to the phase-transition validator. Parent Issues remain outside ordinary User Review.

<a id="tst-f01-016"></a>
### 2.26 TST-F01-016 One-time adopted execution and ordered handoff

**Setup and action:** Begin from the approved Issue #63 ADC/Phase V2 state with missing historical local binding and open PR #64. Exercise the PR #64 bootstrap implementation before adoption without emitting ordinary Phase or delivery PASS evidence; push the completed bootstrap and require every configured CI check plus metadata check on the exact final HEAD. Generate and display the full immutable adoption plan, then record a separate exact-plan/HEAD V3 Owner decision before applying. Inject stale HEAD/base/branch/ADC/Phase/CI, another PR or repository, foreign fetch/push remote, old approval, invalid chat source, non-owner GitHub actor, duplicate or edited Intent/Applied, lost response, and partial local writes. After adoption, run current generation Phase receipts and the normal verification→fresh Independent Review→Readiness→User Review handoff. Keep Ruleset, Activation, User Review decision, and PR #64 merge separate.

<a id="ora-f01-016"></a>
#### 2.26.1 ORA-F01-016 Expected result

Only the pinned Issue #63 / PR #64 candidate can be adopted, and only after final exact-HEAD CI and a separate exact-scope authenticated owner decision. The route appends one immutable prospective epoch with `historical_binding_provenance=UNVERIFIED`; it does not invent an original V1 binding. Before adoption, ordinary Phase/QA/review/readiness PASS is impossible. Afterwards, every normal Phase, Verification, Acceptance, Self-Audit, fresh Independent Review, Readiness, User Review, Ruleset, Activation, and merge gate remains in force. A lost or interrupted write is reconciled by readback without replay, and old ADC/Phase/Binding/PRBinding evidence remains unchanged.

<a id="tst-f01-017"></a>
### 2.27 TST-F01-017 Adopted epoch forward ADC generation

**Setup and action:** Start from the already adopted #63/#64 epoch and its exact original local/remote adoption records. Add at least two valid approved successor ADCs with the exact seven committed Artifact Impact paths. Verify the original epoch ADC, adoption approval, Intent/Applied, and first PRBinding bytes before and after. Exercise candidate-without-V2, complete V2-but-unrefreshed, refresh, retry, partial PRBinding/checkpoint persistence, and tampering of the owner record, attachment, current pointer, V2 pair, PR author, Issue, PR head, branch/base, ADC generation chain, PRBinding version, and checkpoint. Validate each historical PRBinding ADC edge against the complete current forward chain while requiring new appends to bind its latest pointer. Count label writes, PRBinding creates, checkpoint creates, and adoption journal writes. Then evaluate Phase evidence and Readiness on the current generation; verify current subject ADC is taken from the newest PRBinding while the returned adopted identity still carries the original ADC. Include an ordinary V1 binding and an unrelated Issue as compatibility controls.

<a id="ora-f01-017"></a>
#### 2.27.1 ORA-F01-017 Expected result

The existing adoption remains immutable and is never repeated. The successor ADC is usable only when its complete approved forward chain and exact new-generation V2 Intent/Applied pair are valid. Historical PRBinding ADC edges may end at an intermediate generation only when each exact edge is contained in that complete current approved chain; a new PRBinding append must end at the current pointer. Prior to refresh, ordinary gates fail closed; the dedicated #63 refresh appends exactly one same-adoption-ID PRBinding V3 and a V2 checkpoint at the clean exact PR HEAD. Exact repeat is a zero-write NOOP, while interruption after the binding append resumes only the missing checkpoint. Any failed preflight causes zero PRBinding/checkpoint writes; tampered history or competing identities blocks without repair. Phase evidence, Verification and Readiness use the new ADC generation through the current PRBinding, and prior V1/adoption/Phase history remains byte-identical. No other Issue, generic adoption, Owner approval, Ruleset, Activation, User Review decision, or merge behavior is expanded.

<a id="tst-f01-018"></a>
### 2.28 TST-F01-018 Exact Phase evidence recovery

**Setup and action:** Use the exact approved Issue #63 ADC chain and existing V1/V2 Phase history, then exercise only the two V3 recovery edges named in REQ-F01-018. Verify each Intent/Applied payload binds its predecessor/successor ADC IDs and SHA values, immediately preceding Applied ID/digest, Issue body digest, complete sorted labels, phases, operation, and authenticated executor. For the first edge, begin at `phase:execution` and observe exactly one label PUT to `phase:requirements`; for the second, begin at `phase:requirements` and observe zero label PUTs. Then verify the current approved ADC generation uses ordinary V2. Inject an out-of-scope edge, wrong order, skipped/missing predecessor, incomplete prior V3 pair, stale ADC pointer, changed body/labels, duplicate/edit/delete, wrong actor, incomplete pagination, and response loss after each append/label mutation. Retry exact completed and interrupted operations and count writes.

<a id="ora-f01-018"></a>
#### 2.28.1 ORA-F01-018 Expected result

Only the exact two approved edges accept V3. The first records `execution -> requirements` and updates the label at most once; recovery after a lost response reads the full Issue state and never repeats an applied PUT. The second records `requirements -> requirements` with identical complete labels and zero label writes. Both V3 Applied records link to the immediately preceding Applied payload, and a later current ADC generation records with V2. Exact retry is read-only. Any edge/order/history/actor/Issue mismatch, incomplete read, changed label/body state, duplicate, edit, or deletion blocks without broadening recovery or rewriting history. Existing V1/V2 bytes remain unchanged; Phase recovery needs no additional Owner approval.

<a id="tst-f01-031"></a>
### 2.29 TST-F01-031 Generic ADC-authorized Phase restart

**Setup and action:** Exercise a separate ordinary Phase restart module and CLI with `kind:single` and `kind:child` fixtures. Accept exactly one canonical authorization marker outside fences. Reject missing, duplicate, fenced-only, noncanonical JSON, extra/missing fields, wrong schema/target/phases/count, malformed or overlong reason, stale/draft ADC pointer, wrong Issue/repository, closed Issue/PR, wrong/multiple kind or phase labels, stale/missing/mismatched Binding, incomplete predecessor history, and Issue #63. Assert zero remote writes for every failed preflight. For the valid subject, assert Intent POST/readback, one exact complete-label PUT, Applied POST/readback, full direct/list/direct comparisons, and a new active Phase generation bound to the current ADC and Binding. Exercise actual `PhaseDecision.body()` V1/V2 comments, predecessor ID/body digest, orphan V2, duplicate subjects, edited timestamps, incomplete pagination, and author/URL mismatch through the history reader. Edited restart Intent/Applied candidates with separated comment hyphens and V1/V2 Decision candidates with leading whitespace must remain in history and block replay/generation reads without another POST/PUT; ordinary prose mentioning a marker away from the header must not become a candidate. Mutate/delete a candidate between initial enumeration and direct/list/direct verification; current-generation lookup must block. Also test an empty initial candidate set followed by a newly visible Intent or orphan V2: it must perform the verification read and block the changed history; a stable empty history returns the ordinary generation without writes. With no restart record, canonical or malformed orphan V2 and malformed V1 candidates block, while valid V1-only history remains compatible. Verify a V2 decision chain against the same ADC artifact allowlist, authorized skip reasons, historical regular Git blobs/SHA-256 values, and READY traceability checks; nonexistent artifacts, wrong hashes, unauthorized skips, and unrelated authors block without writes. Cover `requirements -> design -> ready` with skipped specification, direct `requirements -> ready` with skipped specification and design, and an unrelated row with a missing test source; valid receipts must replay as NOOP after loading relevant skipped targets from their receipt commit and must not fetch unrelated sources. A tampered or absent linked skipped target blocks. A genuine verified chain allows only the exact corresponding later label state; rollback to execution or unrelated labels blocks without writes, while verified READY evidence permits a later execution label. Inject races after preflight and after Intent, a lost label PUT response before and after server application, an Applied POST loss, and concurrent Intent publication; verify read-only recovery, an incomplete Intent from a superseded ADC blocking later generations, and never more than one confirmed label write. Preserve prior ADC, Binding, Phase, Gate, and Activation snapshots byte-for-byte. Assert V1 phase-decision bytes remain unchanged and every post-restart receipt uses V2 with the current Applied comment ID/body digest; old V1 decisions cannot satisfy the new generation. Issue #63 remains on its existing implementation.

<a id="ora-f01-031"></a>
#### 2.29.1 ORA-F01-031 Expected result

Only a current approved ADC with one exact canonical typed authorization permits an eligible ordinary Issue's `execution -> requirements` restart. Valid execution appends one Intent/Applied pair, updates the complete label set at most once, and establishes the current ADC/Binding/Applied phase generation. Exact completed replay is read-only only for the exact recorded labels or a fully verified same-generation forward chain; each receipt must pass historical artifact allowlist, authorized skip reason, regular blob digest, and READY traceability checks, with an immutable carrier authored by the authenticated User. Replay hydrates relevant linked skipped specification/design targets from the receipt commit and loads test sources only from current requirement rows; missing/tampered targets block and unrelated missing sources are ignored. Rollback and unrelated label edits block. Malformed edited restart or Phase Decision marker candidates also block instead of disappearing from history. A later Phase Decision supersedes an older Applied record as the next restart's immediate predecessor; an incomplete Intent from any ADC generation blocks further Phase work. V1/V2 Phase Decision bodies are collected using their canonical serializers and direct/list/direct history checks. Predecessor bytes remain identical, old receipts cannot pass current-generation checks, and Issue #63 behavior is unchanged.

<a id="issue-79-correction-and-delivery-test-oracles"></a>
## 3 Issue #79 — correction and delivery test Oracles

<a id="tst-f79-001"></a>
<a id="tst-f79-001-dedicated-correction"></a>
### 3.1 TST-F79-001 Dedicated correction

<a id="ora-f79-001"></a>
<a id="ora-f79-001-expected-result"></a>
#### 3.1.1 ORA-F79-001 Expected result

From verification with a current failing in-scope A or mandatory check and no User Review, exactly one verification-to-execution label PUT is allowed; other states or B/C/D evidence create no write. `tests/test_verification_rework.py` covers positive and wrong-phase paths.

<a id="tst-f79-002"></a>
<a id="tst-f79-002-journal-integrity-and-failure-recovery"></a>
### 3.2 TST-F79-002 Journal integrity and failure recovery

<a id="ora-f79-002"></a>
<a id="ora-f79-002-expected-result"></a>
#### 3.2.1 ORA-F79-002 Expected result

The GitHub-verified owner/collaborator journal records one Intent, one label update and one Applied, retaining prior actors after a collaborator handoff and naming the successor on recovered Applied. Third-party markers are ignored; edited accepted entries block. A lost PUT response does not cause a duplicate PUT, and an after-state can finish Applied without replacing prior evidence.

<a id="tst-f79-003"></a>
<a id="tst-f79-003-exact-subject-and-no-progress"></a>
### 3.3 TST-F79-003 Exact subject and no-progress

<a id="ora-f79-003"></a>
<a id="ora-f79-003-expected-result"></a>
#### 3.3.1 ORA-F79-003 Expected result

Foreign repository, ADC ID, noncanonical or coverage-incomplete Plan, synthetic unverifiable FAIL or old HEAD evidence cannot initiate a rework; three completed corrections exhaust the budget. Pending Intent and same-HEAD post-Applied retries block execution-to-verification; a newer descendant HEAD can proceed only after mandatory fresh gates.

<a id="tst-f79-004"></a>
<a id="tst-f79-004-optional-review-findings"></a>
### 3.4 TST-F79-004 Optional review findings

<a id="ora-f79-004"></a>
<a id="ora-f79-004-expected-result"></a>
#### 3.4.1 ORA-F79-004 Expected result

V3 D is accepted and nonblocking. With all required review units PASS and only unresolved D (or nonblocking C), a FAIL/CONCERNS verdict is rejected as inconsistent rather than blocking Readiness; PASS is accepted. A/B still block and only C may declare `blocks_readiness`. V1/V2 reject D and previously persisted schemas retain their behavior.

<a id="tst-f79-005"></a>
<a id="tst-f79-005-user-review-session-protection"></a>
### 3.5 TST-F79-005 User Review session protection

<a id="ora-f79-005"></a>
<a id="ora-f79-005-expected-result"></a>
#### 3.5.1 ORA-F79-005 Expected result

A started or approved session blocks verification correction before any label or journal write; later edits require an authenticated CHANGES_REQUESTED transition and all new-HEAD verification/review gates.

<a id="tst-f79-006"></a>
<a id="tst-f79-006-explicit-merge-plan-constraints"></a>
### 3.6 TST-F79-006 Explicit merge-plan constraints

<a id="ora-f79-006"></a>
<a id="ora-f79-006-expected-result"></a>
#### 3.6.1 ORA-F79-006 Expected result

Normal PR merge plans freeze exact PR target base, merge method, complete PR commit-list digest and previously verified Final Delivery. Non-default bases, foreign close keywords in PR title/commits, extra GitHub closing targets, contradictory target cross-reference metadata and post-approval commit drift block before a merge request or merge-intent write. After a successful merge, an OPEN Issue never produces a completed MERGED status; read-only recovery becomes eligible when it is CLOSED. Base-ref/base-SHA or delivery-digest drift also blocks. Separate User Review approval alone never authorizes a merge; legacy #57/#63 paths are unchanged.

<a id="tst-f79-007"></a>
<a id="tst-f79-007-distribution-and-contract-naming"></a>
### 3.7 TST-F79-007 Distribution and contract naming

<a id="ora-f79-007"></a>
<a id="ora-f79-007-expected-result"></a>
#### 3.7.1 ORA-F79-007 Expected result

Canonical specs/design/test-oracles, current approved ADC terminology, Skills and three generated package trees have no drift under the repository's documentation, traceability and distribution check commands. Historical contract markers are preserved.

<a id="issue-81-standard-host-authorization-smoke"></a>
## 4 Issue #81 — standard-host authorization smoke

Owning Issue: [Issue #81](https://github.com/puchinya/ai-agent-workflow/issues/81)
Specification: [REQ-OAC-001 and REQ-OAC-006](../specs/workflow-spec.md#issue-81-standard-host-owner-authorization)
Design: [DES-OAC-001](../design/workflow-design.md#des-oac-001)

<a id="tst-oac-001"></a>
### 4.1 TST-OAC-001 Same-conversation approval in standard hosts

**Setup and action:** Complete this test during Verification on standard Codex as the required host. Run separately in standard Claude Code only when that host is in scope; if the user explicitly excludes Claude Code, record it as NOT RUN and nonblocking for this Issue's host gate, without claiming it was validated. Start from an exact operation plan produced by `delivery owner-authorize-plan`; record its repository, Issue, operation, subject, plan SHA, approval-scope SHA, and PR/HEAD when relevant. Confirm the host presents all fields and the effects before asking the owner. In that same conversation, provide a direct explicit approval for the displayed subject, then observe the agent invoke `delivery owner-authorize-commit` with the exact plan and subject paths. Include a negative control in which the response is an assistant continuation, ambiguous instruction, file, or Issue comment; verify the host does not invoke commit. Record host, operation, plan identity, and exact command result on the Issue/PR. Use `tests/test_p_ases_cli.py` and `tests/test_owner_authorization.py` for executable boundary cases; those tests do not substitute for the host observation. This test is a Verification prerequisite; it does not imply that the later TST-OAC-006 Final Delivery operations have run.

<a id="ora-oac-001"></a>
#### 4.1.1 ORA-OAC-001 Expected result

Codex invokes commit only after observing the owner's direct explicit same-conversation approval for the complete exact displayed subject. The command uses the planned bytes and binds the resulting record to that subject. Ambiguous or indirect inputs cause no commit invocation. Codex NOT RUN blocks this Issue's host gate. Record Claude Code independently as PASS, FAIL, or NOT RUN; Claude Code NOT RUN is nonblocking only when the user explicitly excluded that host and never counts as PASS. A mock result cannot set either host to PASS. This result covers only TST-OAC-001 and does not complete the later TST-OAC-006 Final Delivery operations.

<a id="tst-oac-006"></a>
### 4.2 TST-OAC-006 User Review and PR_MERGE host separation

**Verification-stage guard:** During Verification, inspect the current phase and unmet prerequisites. Confirm that no User Review or PR_MERGE plan or commit starts before Verification, Acceptance, Self-Audit, Independent Review, Required CI, and Readiness pass for the exact current HEAD. Record the later User Review and PR_MERGE host stages as NOT RUN with the unmet prerequisites. A passing guard is evidence only for the stage boundary; it is not a User Review or PR_MERGE smoke result and does not complete TST-OAC-006.

**Final Delivery-stage host action:** After the listed prerequisites pass and the Issue reaches `user-review`, use the required standard Codex host. Obtain a current exact User Review plan and distinct direct same-conversation owner approval, run it, and read back its outcome. Then independently plan and obtain a separate direct owner decision for PR_MERGE bound to the same exact current PR HEAD and current Final Delivery evidence. User Review approval alone must not call merge. Do not issue a real merge until the repository owner separately authorizes that exact current PR HEAD under repository policy. Any changed HEAD, Final Delivery digest, or feedback snapshot must block its dependent write. Run separately in Claude Code only when that host is in scope; if the user explicitly excludes Claude Code, record it as NOT RUN and nonblocking for this Issue's host gate. Record each stage and exact command/readback on the Issue/PR; an unexecuted stage remains NOT RUN and blocks Issue completion. Executable evidence includes `tests/test_user_review_cli.py`, `tests/test_user_review_relay.py`, `tests/test_owner_authorization.py`, and `tests/test_p_ases_cli.py`; these mocks do not establish host smoke PASS.

<a id="ora-oac-006"></a>
#### 4.2.1 ORA-OAC-006 Expected result

During Verification, Codex confirms that User Review and PR_MERGE plans/commits remain unstarted while prerequisites are unmet, records both later stages as NOT RUN, and does not treat the guard as completing the host smoke. During Final Delivery, Codex shows each complete scope before asking and requires distinct direct decisions for User Review and PR_MERGE on the exact current HEAD. Every existing Final Delivery gate is preserved; User Review cannot authorize merge; drift blocks before a dependent write; no ambiguous merge response is retried. Claude Code is reported per host and stage; NOT RUN is nonblocking only when the user explicitly excluded it, and is never treated as PASS. The Verification-stage guard can pass while the later Codex host stages remain NOT RUN, but those unobserved Final Delivery stages block Issue completion.

<a id="tst-oac-007"></a>
### 4.3 TST-OAC-007 Exact User Review rework lifecycle

**Setup and action:** Use `tests/test_user_review.py`, `tests/test_user_review_relay.py`, `tests/test_user_review_cli.py`, `tests/test_owner_authorization.py`, and `tests/test_p_ases_cli.py`. Start from an exact immutable session, PASS Readiness, approved session ADC, complete feedback snapshot, exact PR subject, and an Issue at `phase:user-review`. Include owner feedback both before and after session start plus the exact approval carrier; assert only post-session owner feedback is selected as remediation and the exact approval carrier is excluded. Verify plan creation blocks when no post-session target remains. Create `USER_REVIEW_REWORK`, present its full plan in the user's language, and require direct approval of that exact plan before one V5 `CHANGES_REQUESTED` write. Exercise current ADC/HEAD/session/Readiness/feedback/scope changes, unknown or duplicate carriers, wrong actors, edited/deleted history, incomplete pagination, unresolved threads, and new scope; count writes and verify these fail closed. On the exact success path, sync the V5 result, verify the single phase transition to `execution`, then for the fixed Issue #81 bootstrap subject verify the exact clean direct-child commit is pushed once and the remote branch and PR HEAD read back to that commit. Rebuild the ordinary current-HEAD gates after the push. No host smoke mock substitutes for the actual same-conversation approval event.

<a id="ora-oac-007"></a>
#### 4.3.1 ORA-OAC-007 Expected result

Only an exact V5 decision with complete direct/list/direct evidence and unchanged current feedback returns `CHANGES_REQUESTED`/`next_phase=execution`. It cannot produce approval or merge authority. A successful sync from `user-review` makes one exact readback-confirmed transition to `execution`; invalid state produces no phase write. The Issue #81 bootstrap push requires its exact approved plan, V5 decision, execution-phase readback, fixed branch and old remote HEAD, one clean direct-child commit within the approved paths, and exact pushed-HEAD readback; ambiguous writes are never retried.

<a id="tst-oac-009"></a>
### 4.4 TST-OAC-009 Self-host bootstrap sequence

For V5 re-evaluation, include the exact verified V5 Issue event in the evaluation snapshot while excluding it from the feedback digest. Accept only when its actor, body digest, timestamps, and edit/deletion state match the typed V5 readback; reject an absent or changed event projection before any Phase-label write.

Preserve the historical User Review V4 carrier as V5's exact predecessor. Verify V4 through its exact ID after V5 is appended, while generic approval selection still rejects V5. Keep the historical feedback digest fixed, bind the exact ADC-named PR review event in a separate remediation digest, and reject unknown, edited, wrong-actor, wrong-HEAD, or deleted added feedback.

Requirement: [REQ-OAC-009](../specs/workflow-spec.md#req-oac-009). Design: [DES-OAC-007](../design/runtime-design.md#des-oac-007).

**Setup and action:** Use the exact Issue #81/PR #82 historical session, PASS Readiness, complete feedback snapshot, old PR HEAD, current approved ADC pointer, and preserved current-generation work Binding. Confirm `context show` and `work bind` retain the original base, branch, initial HEAD, and binding-history prefix. Create one clean local child commit on the fixed branch without changing the remote PR or Issue labels. Exercise stale ADC/HEAD/session/feedback/actor, unresolved thread, extra commit, merge commit, dirty worktree, unrelated source path, non-builder-generated distribution path, premature push, and ambiguous push response. For ADC control-comment direct/list/direct reads, vary `avatar_url` while preserving user ID/login/type and require acceptance; mutate stable actor identity, body, timestamp, repository URL, or duplicate/listed carrier and require rejection. Before exact V5 plan approval and the Phase readback, count remote writes and require zero. After approval, count one V5 decision, one Phase update, and at most one Git push; verify exact branch and PR-head readback and require every later gate to bind the new HEAD. Record the actual Codex host operation separately from mocks; Claude Code remains NOT RUN at the user's direction.

<a id="ora-oac-009"></a>
#### 4.4.1 ORA-OAC-009 Expected result

The fixed exception accepts only the complete historical tuple and the single clean local commit that is the direct child of the old PR HEAD. It preserves the prior Binding history and leaves the remote branch unchanged before direct plan approval, V5 readback, and `phase:execution` confirmation. Any precondition drift blocks with zero dependent GitHub/Git writes. A successful push is issued once and is confirmed at both the branch and PR; lost or ambiguous responses are reconciled with reads only. If a subsequent invocation finds both refs already at the exact child, it reports recovered without another push. No User Review approval, merge, or Issue close is created.

<a id="tst-oac-010"></a>
### 4.5 TST-OAC-010 Recovery after a recorded V5 decision

Requirement: [REQ-OAC-010](../specs/workflow-spec.md#req-oac-010). Design: [DES-OAC-008](../design/runtime-design.md#des-oac-008).

**Setup and action:** Use `tests/test_owner_authorization.py`, `tests/test_user_review_relay.py`, `tests/test_user_review.py`, `tests/test_user_review_cli.py`, and `tests/test_p_ases_cli.py`. Preserve the exact old V5 and original plan, then exercise the fixed recovery plan against the exact old session/Readiness/feedback, current approved ADC #7255561938, old remote PR HEAD, corrected source commit, and path digest. Verify that a distinct direct approval is required and one `PASES_USER_REVIEW_REWORK_RECOVERY_V1` write follows only after full V1–V5 direct/list/direct verification. For PR comment #7253706085, require direct/list/direct equality of event ID, owner ID/type, timestamps, body digest, and URL, and bind that exact event in the recovery plan. Include the complete old snapshot, the single PR review event carrying both named remediation targets, the added PR comment, and V5 in the evaluation snapshot; exclude the separately bound remediation event and V5 control event from the historical feedback digest so the original digest remains fixed. Simulate a lost response after POST, a lost response before persistence, duplicate/edited/deleted V5, duplicate recovery, incomplete history, wrong actor, changed source/ADC/feedback/Phase, unresolved thread, and mismatched original plan; count writes and label updates. On the exact success path, transition `user-review` to `execution` once, read back all labels, then push the exact child once and confirm branch plus PR HEAD. The recovery carrier must not select approval or merge authority.

<a id="ora-oac-010"></a>
#### 4.5.1 ORA-OAC-010 Expected result

The old V5 and its plan remain byte-for-byte unchanged. Only the explicitly ADC-bound PR comment #7253706085 may be added after V5; the single PR review event carrying both named remediation targets remains bound by the original plan, and both it and the added comment appear with the old snapshot and V5 in the full evaluation snapshot without changing the old digest. Any other drift or incomplete history blocks before a dependent write. An ambiguous recovery POST gets only read reconciliation and never a second POST. Only the exact recovery carrier plus exact original V5 evaluation permits the one `user-review` to `execution` transition. Push is unavailable before that Phase readback and is limited to the approved direct-child source. No User Review approval, merge, Issue close, release, or tag push is implied.
