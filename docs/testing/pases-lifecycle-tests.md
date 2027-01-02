<!-- agent-doc-type: test-specification -->
<!-- agent-doc-schema: 2 -->
# P-ASES Human Review and Integration Test Specification

- Status: Approved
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
  - [2.28 TST-F01-031 Generic ADC-authorized Phase restart](#228-tst-f01-031-generic-adc-authorized-phase-restart)
    - [2.28.1 ORA-F01-031 Expected result](#2281-ora-f01-031-expected-result)
  - [2.29 TST-F01-038 Missing Binding provenance and historical V2 migration](#229-tst-f01-038-missing-binding-provenance-and-historical-v2-migration)
    - [2.29.1 ORA-F01-038 Expected result](#2291-ora-f01-038-expected-result)
  - [2.30 TST-F01-042 Current-epoch reader isolation](#230-tst-f01-042-current-epoch-reader-isolation)
    - [2.30.1 ORA-F01-042 Expected result](#2301-ora-f01-042-expected-result)
  - [2.31 TST-F01-043 Local eligibility parity](#231-tst-f01-043-local-eligibility-parity)
    - [2.31.1 ORA-F01-043 Expected result](#2311-ora-f01-043-expected-result)
  - [2.32 TST-F01-044 Isolated device authentication and Admin reads](#232-tst-f01-044-isolated-device-authentication-and-admin-reads)
    - [2.32.1 ORA-F01-044 Expected result](#2321-ora-f01-044-expected-result)
  - [2.33 TST-F01-045 Separate Ruleset and PR merge approvals](#233-tst-f01-045-separate-ruleset-and-pr-merge-approvals)
    - [2.33.1 ORA-F01-045 Expected result](#2331-ora-f01-045-expected-result)
  - [2.34 TST-F01-071 One-shot migration and read-only recovery](#234-tst-f01-071-one-shot-migration-and-read-only-recovery)
    - [2.34.1 ORA-F01-071 Expected result](#2341-ora-f01-071-expected-result)
  - [2.35 TST-F01-073 Readiness identity evidence paths](#235-tst-f01-073-readiness-identity-evidence-paths)
    - [2.35.1 ORA-F01-073 Expected result](#2351-ora-f01-073-expected-result)
  - [2.36 TST-F01-098 Current ADC pointer and direct predecessor validation](#236-tst-f01-098-current-adc-pointer-and-direct-predecessor-validation)
    - [2.36.1 ORA-F01-098 Expected result](#2361-ora-f01-098-expected-result)
  - [2.37 TST-F01-099 Exact approved historical commit segment map](#237-tst-f01-099-exact-approved-historical-commit-segment-map)
    - [2.37.1 ORA-F01-099 Expected result](#2371-ora-f01-099-expected-result)
  - [2.38 TST-F01-102 Verification-phase post-rework label validation](#238-tst-f01-102-verification-phase-post-rework-label-validation)
    - [2.38.1 ORA-F01-102 Expected result](#2381-ora-f01-102-expected-result)
  - [2.39 TST-F01-103 Batched ADC journal snapshots and drift rejection](#239-tst-f01-103-batched-adc-journal-snapshots-and-drift-rejection)
    - [2.39.1 ORA-F01-103 Expected result](#2391-ora-f01-103-expected-result)
  - [2.40 TST-F01-104 V3 phase rework preserves V2 and is one-shot](#240-tst-f01-104-v3-phase-rework-preserves-v2-and-is-one-shot)
    - [2.40.1 ORA-F01-104 Expected result](#2401-ora-f01-104-expected-result)
  - [2.41 TST-F01-105 Uniform V2 and V3 event/publication window](#241-tst-f01-105-uniform-v2-and-v3-eventpublication-window)
    - [2.41.1 ORA-F01-105 Expected result](#2411-ora-f01-105-expected-result)
  - [2.42 TST-F01-106 Continuation phase labels follow the approved graph](#242-tst-f01-106-continuation-phase-labels-follow-the-approved-graph)
    - [2.42.1 ORA-F01-106 Expected result](#2421-ora-f01-106-expected-result)
  - [2.43 TST-F01-107 Immutable V3 origin ancestry and NOOP reconciliation](#243-tst-f01-107-immutable-v3-origin-ancestry-and-noop-reconciliation)
    - [2.43.1 ORA-F01-107 Expected result](#2431-ora-f01-107-expected-result)
  - [2.44 TST-F01-108 Marker-derived direct-child continuation boundary](#244-tst-f01-108-marker-derived-direct-child-continuation-boundary)
    - [2.44.1 ORA-F01-108 Expected result](#2441-ora-f01-108-expected-result)
  - [2.45 TST-F01-109 Versioned generic continuation-marker reader](#245-tst-f01-109-versioned-generic-continuation-marker-reader)
    - [2.45.1 ORA-F01-109 Expected result](#2451-ora-f01-109-expected-result)
  - [2.46 TST-F01-110 Command-local ADC history-session reuse](#246-tst-f01-110-command-local-adc-history-session-reuse)
    - [2.46.1 ORA-F01-110 Expected result](#2461-ora-f01-110-expected-result)
  - [2.47 TST-F01-111 Phase-rework history-session write boundaries](#247-tst-f01-111-phase-rework-history-session-write-boundaries)
    - [2.47.1 ORA-F01-111 Expected result](#2471-ora-f01-111-expected-result)
- [3 Verification rework and delivery](#3-verification-rework-and-delivery)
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
- [4 Owner authorization and main integration](#4-owner-authorization-and-main-integration)
  - [4.1 TST-OAC-001 Same-conversation approval in standard hosts](#41-tst-oac-001-same-conversation-approval-in-standard-hosts)
    - [4.1.1 ORA-OAC-001 Expected result](#411-ora-oac-001-expected-result)
  - [4.2 TST-OAC-007 Exact User Review rework lifecycle](#42-tst-oac-007-exact-user-review-rework-lifecycle)
    - [4.2.1 ORA-OAC-007 Expected result](#421-ora-oac-007-expected-result)
  - [4.3 TST-F01-112 PRBinding V4–V6 and checkpoint compatibility](#43-tst-f01-112-prbinding-v4v6-and-checkpoint-compatibility)
    - [4.3.1 ORA-F01-112 Expected result](#431-ora-f01-112-expected-result)
  - [4.4 TST-F01-113 Exact current authorization marker](#44-tst-f01-113-exact-current-authorization-marker)
    - [4.4.1 ORA-F01-113 Expected result](#441-ora-f01-113-expected-result)
  - [4.5 TST-F01-114 Read-only A-to-B evidence validation](#45-tst-f01-114-read-only-a-to-b-evidence-validation)
    - [4.5.1 ORA-F01-114 Expected result](#451-ora-f01-114-expected-result)
  - [4.6 TST-F01-115 Create-only writer recovery](#46-tst-f01-115-create-only-writer-recovery)
    - [4.6.1 ORA-F01-115 Expected result](#461-ora-f01-115-expected-result)
  - [4.7 TST-F01-116 Effective-base resolver at every lifecycle caller](#47-tst-f01-116-effective-base-resolver-at-every-lifecycle-caller)
    - [4.7.1 ORA-F01-116 Expected result](#471-ora-f01-116-expected-result)
  - [4.8 TST-F01-117 Generic Verification and delivery evidence](#48-tst-f01-117-generic-verification-and-delivery-evidence)
    - [4.8.1 ORA-F01-117 Expected result](#481-ora-f01-117-expected-result)
  - [4.9 TST-F01-118 Reject unauthorized forward base movement](#49-tst-f01-118-reject-unauthorized-forward-base-movement)
    - [4.9.1 ORA-F01-118 Expected result](#491-ora-f01-118-expected-result)
  - [4.10 TST-F01-119 Effective-base readback and Activation separation](#410-tst-f01-119-effective-base-readback-and-activation-separation)
    - [4.10.1 ORA-F01-119 Expected result](#4101-ora-f01-119-expected-result)
  - [4.11 TST-F01-120 Issue-neutral preflight and zero-write failures](#411-tst-f01-120-issue-neutral-preflight-and-zero-write-failures)
    - [4.11.1 ORA-F01-120 Expected result](#4111-ora-f01-120-expected-result)
  - [4.12 TST-F01-121 Marker-derived path allowlist and final diff arrays](#412-tst-f01-121-marker-derived-path-allowlist-and-final-diff-arrays)
    - [4.12.1 ORA-F01-121 Expected result](#4121-ora-f01-121-expected-result)
  - [4.13 TST-F01-122 Exact-head gate order through pending User Review](#413-tst-f01-122-exact-head-gate-order-through-pending-user-review)
    - [4.13.1 ORA-F01-122 Expected result](#4131-ora-f01-122-expected-result)
  - [4.14 TST-F01-123 Read-only generic Recovery planning](#414-tst-f01-123-read-only-generic-recovery-planning)
    - [4.14.1 ORA-F01-123 Expected result](#4141-ora-f01-123-expected-result)
  - [4.15 TST-F01-124 Exact Recovery approval and drift rejection](#415-tst-f01-124-exact-recovery-approval-and-drift-rejection)
    - [4.15.1 ORA-F01-124 Expected result](#4151-ora-f01-124-expected-result)
  - [4.16 TST-F01-125 At-most-once Recovery journal and resume](#416-tst-f01-125-at-most-once-recovery-journal-and-resume)
    - [4.16.1 ORA-F01-125 Expected result](#4161-ora-f01-125-expected-result)
  - [4.17 TST-F01-126 Recovery root and quality-gate separation](#417-tst-f01-126-recovery-root-and-quality-gate-separation)
    - [4.17.1 ORA-F01-126 Expected result](#4171-ora-f01-126-expected-result)
  - [4.18 TST-F01-129 Ordinary-Issue ADC predecessor repair](#418-tst-f01-129-ordinary-issue-adc-predecessor-repair)
    - [4.18.1 ORA-F01-129 Expected result](#4181-ora-f01-129-expected-result)
  - [4.19 TST-F01-130 Historical and current integration scope](#419-tst-f01-130-historical-and-current-integration-scope)
    - [4.19.1 ORA-F01-130 Expected result](#4191-ora-f01-130-expected-result)
  - [4.20 TST-F01-131 Direct-predecessor pins and canonical Recovery](#420-tst-f01-131-direct-predecessor-pins-and-canonical-recovery)
    - [4.20.1 ORA-F01-131 Expected result](#4201-ora-f01-131-expected-result)
- [5 Cumulative Base Advance continuation](#5-cumulative-base-advance-continuation)
  - [5.1 TST-INT-001 Successive ADC and HEAD edges](#51-tst-int-001-successive-adc-and-head-edges)
    - [5.1.1 ORA-INT-001 Historical Evidence remains immutable](#511-ora-int-001-historical-evidence-remains-immutable)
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
- [TST-F01-031](#tst-f01-031) — 2.28 TST-F01-031 Generic ADC-authorized Phase restart
- [ORA-F01-031](#ora-f01-031) — 2.28.1 ORA-F01-031 Expected result
- [TST-F01-038](#tst-f01-038) — 2.29 TST-F01-038 Missing Binding provenance and historical V2 migration
- [ORA-F01-038](#ora-f01-038) — 2.29.1 ORA-F01-038 Expected result
- [TST-F01-042](#tst-f01-042) — 2.30 TST-F01-042 Current-epoch reader isolation
- [ORA-F01-042](#ora-f01-042) — 2.30.1 ORA-F01-042 Expected result
- [TST-F01-043](#tst-f01-043) — 2.31 TST-F01-043 Local eligibility parity
- [ORA-F01-043](#ora-f01-043) — 2.31.1 ORA-F01-043 Expected result
- [TST-F01-044](#tst-f01-044) — 2.32 TST-F01-044 Isolated device authentication and Admin reads
- [ORA-F01-044](#ora-f01-044) — 2.32.1 ORA-F01-044 Expected result
- [TST-F01-045](#tst-f01-045) — 2.33 TST-F01-045 Separate Ruleset and PR merge approvals
- [ORA-F01-045](#ora-f01-045) — 2.33.1 ORA-F01-045 Expected result
- [TST-F01-071](#tst-f01-071) — 2.34 TST-F01-071 One-shot migration and read-only recovery
- [ORA-F01-071](#ora-f01-071) — 2.34.1 ORA-F01-071 Expected result
- [TST-F01-073](#tst-f01-073) — 2.35 TST-F01-073 Readiness identity evidence paths
- [ORA-F01-073](#ora-f01-073) — 2.35.1 ORA-F01-073 Expected result
- [TST-F01-098](#tst-f01-098) — 2.36 TST-F01-098 Current ADC pointer and direct predecessor validation
- [ORA-F01-098](#ora-f01-098) — 2.36.1 ORA-F01-098 Expected result
- [TST-F01-099](#tst-f01-099) — 2.37 TST-F01-099 Exact approved historical commit segment map
- [ORA-F01-099](#ora-f01-099) — 2.37.1 ORA-F01-099 Expected result
- [TST-F01-102](#tst-f01-102) — 2.38 TST-F01-102 Verification-phase post-rework label validation
- [ORA-F01-102](#ora-f01-102) — 2.38.1 ORA-F01-102 Expected result
- [TST-F01-103](#tst-f01-103) — 2.39 TST-F01-103 Batched ADC journal snapshots and drift rejection
- [ORA-F01-103](#ora-f01-103) — 2.39.1 ORA-F01-103 Expected result
- [TST-F01-104](#tst-f01-104) — 2.40 TST-F01-104 V3 phase rework preserves V2 and is one-shot
- [ORA-F01-104](#ora-f01-104) — 2.40.1 ORA-F01-104 Expected result
- [TST-F01-105](#tst-f01-105) — 2.41 TST-F01-105 Uniform V2 and V3 event/publication window
- [ORA-F01-105](#ora-f01-105) — 2.41.1 ORA-F01-105 Expected result
- [TST-F01-106](#tst-f01-106) — 2.42 TST-F01-106 Continuation phase labels follow the approved graph
- [ORA-F01-106](#ora-f01-106) — 2.42.1 ORA-F01-106 Expected result
- [TST-F01-107](#tst-f01-107) — 2.43 TST-F01-107 Immutable V3 origin ancestry and NOOP reconciliation
- [ORA-F01-107](#ora-f01-107) — 2.43.1 ORA-F01-107 Expected result
- [TST-F01-108](#tst-f01-108) — 2.44 TST-F01-108 Marker-derived direct-child continuation boundary
- [ORA-F01-108](#ora-f01-108) — 2.44.1 ORA-F01-108 Expected result
- [TST-F01-109](#tst-f01-109) — 2.45 TST-F01-109 Versioned generic continuation-marker reader
- [ORA-F01-109](#ora-f01-109) — 2.45.1 ORA-F01-109 Expected result
- [TST-F01-110](#tst-f01-110) — 2.46 TST-F01-110 Command-local ADC history-session reuse
- [ORA-F01-110](#ora-f01-110) — 2.46.1 ORA-F01-110 Expected result
- [TST-F01-111](#tst-f01-111) — 2.47 TST-F01-111 Phase-rework history-session write boundaries
- [ORA-F01-111](#ora-f01-111) — 2.47.1 ORA-F01-111 Expected result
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
- [TST-OAC-007](#tst-oac-007) — 4.2 TST-OAC-007 Exact User Review rework lifecycle
- [ORA-OAC-007](#ora-oac-007) — 4.2.1 ORA-OAC-007 Expected result
- [TST-F01-112](#tst-f01-112) — 4.3 TST-F01-112 PRBinding V4–V6 and checkpoint compatibility
- [ORA-F01-112](#ora-f01-112) — 4.3.1 ORA-F01-112 Expected result
- [TST-F01-113](#tst-f01-113) — 4.4 TST-F01-113 Exact current authorization marker
- [ORA-F01-113](#ora-f01-113) — 4.4.1 ORA-F01-113 Expected result
- [TST-F01-114](#tst-f01-114) — 4.5 TST-F01-114 Read-only A-to-B evidence validation
- [ORA-F01-114](#ora-f01-114) — 4.5.1 ORA-F01-114 Expected result
- [TST-F01-115](#tst-f01-115) — 4.6 TST-F01-115 Create-only writer recovery
- [ORA-F01-115](#ora-f01-115) — 4.6.1 ORA-F01-115 Expected result
- [TST-F01-116](#tst-f01-116) — 4.7 TST-F01-116 Effective-base resolver at every lifecycle caller
- [ORA-F01-116](#ora-f01-116) — 4.7.1 ORA-F01-116 Expected result
- [TST-F01-117](#tst-f01-117) — 4.8 TST-F01-117 Generic Verification and delivery evidence
- [ORA-F01-117](#ora-f01-117) — 4.8.1 ORA-F01-117 Expected result
- [TST-F01-118](#tst-f01-118) — 4.9 TST-F01-118 Reject unauthorized forward base movement
- [ORA-F01-118](#ora-f01-118) — 4.9.1 ORA-F01-118 Expected result
- [TST-F01-119](#tst-f01-119) — 4.10 TST-F01-119 Effective-base readback and Activation separation
- [ORA-F01-119](#ora-f01-119) — 4.10.1 ORA-F01-119 Expected result
- [TST-F01-120](#tst-f01-120) — 4.11 TST-F01-120 Issue-neutral preflight and zero-write failures
- [ORA-F01-120](#ora-f01-120) — 4.11.1 ORA-F01-120 Expected result
- [TST-F01-121](#tst-f01-121) — 4.12 TST-F01-121 Marker-derived path allowlist and final diff arrays
- [ORA-F01-121](#ora-f01-121) — 4.12.1 ORA-F01-121 Expected result
- [TST-F01-122](#tst-f01-122) — 4.13 TST-F01-122 Exact-head gate order through pending User Review
- [ORA-F01-122](#ora-f01-122) — 4.13.1 ORA-F01-122 Expected result
- [TST-F01-123](#tst-f01-123) — 4.14 TST-F01-123 Read-only generic Recovery planning
- [ORA-F01-123](#ora-f01-123) — 4.14.1 ORA-F01-123 Expected result
- [TST-F01-124](#tst-f01-124) — 4.15 TST-F01-124 Exact Recovery approval and drift rejection
- [ORA-F01-124](#ora-f01-124) — 4.15.1 ORA-F01-124 Expected result
- [TST-F01-125](#tst-f01-125) — 4.16 TST-F01-125 At-most-once Recovery journal and resume
- [ORA-F01-125](#ora-f01-125) — 4.16.1 ORA-F01-125 Expected result
- [TST-F01-126](#tst-f01-126) — 4.17 TST-F01-126 Recovery root and quality-gate separation
- [ORA-F01-126](#ora-f01-126) — 4.17.1 ORA-F01-126 Expected result
- [TST-F01-129](#tst-f01-129) — 4.18 TST-F01-129 Ordinary-Issue ADC predecessor repair
- [ORA-F01-129](#ora-f01-129) — 4.18.1 ORA-F01-129 Expected result
- [TST-F01-130](#tst-f01-130) — 4.19 TST-F01-130 Historical and current integration scope
- [ORA-F01-130](#ora-f01-130) — 4.19.1 ORA-F01-130 Expected result
- [TST-F01-131](#tst-f01-131) — 4.20 TST-F01-131 Direct-predecessor pins and canonical Recovery
- [ORA-F01-131](#ora-f01-131) — 4.20.1 ORA-F01-131 Expected result
- [TST-INT-001](#tst-int-001) — 5.1 TST-INT-001 Successive ADC and HEAD edges
- [ORA-INT-001](#ora-int-001) — 5.1.1 ORA-INT-001 Historical Evidence remains immutable
<!-- heading-map:end -->


<a id="test-purpose"></a>
## 1 Test purpose

Verify human User Review, child Integration, and final merge gates as independent exact-subject records. [TST-WF-009](workflow-tests.md#tst-wf-009) covers the normal child phase evidence.

The parent tests in this document use the fixed Issues #26–#32. They keep the old records of those Issues readable. They do not give a route for a new operation.

<a id="test-conditions-and-oracles"></a>
## 2 Test conditions and oracles

<a id="tst-ur-001"></a>
<a id="tst-ur-001-user-review-identity-and-exact-subject"></a>
### 2.1 TST-UR-001 User Review identity and exact subject

**Setup and action:** Submit current and stale approvals from human, bot, and unrelated accounts; change HEAD, ADC, Readiness, feedback, and review-thread resolution between reads. Drive the CLI through `start → sync → status` with `session.json` present in the snapshot directory. Include an older valid same-session V4→V5 history plus a Recovery V1 control, start a new exact session, and confirm all three commands return PENDING with the same session; then add one exact current-session V4 and confirm APPROVED.

Mutate V4/V5 immutable subject fields, duplicate or replay carriers, edit/delete feedback, omit direct reads, stale Readiness/HEAD/actor, and leave unresolved threads. Then alter a correctly named snapshot without changing its SHA filename and add an unknown JSON filename.

<a id="ora-ur-001"></a>
<a id="ora-ur-001-expected-result"></a>
#### 2.1.1 ORA-UR-001 Expected result

Only a current human approval on the exact subject passes. A complete valid history without a current-session carrier returns PENDING and preserves the immutable session; the only same-session two-carrier history allowed is one APPROVED V2/V3/V4 followed by V5 with identical immutable subject fields. V5 and Recovery V1 never approve. Edits, deletions, subject drift, stale state, incomplete pagination/direct reads, replay, or unresolved threads remain BLOCKED. A valid filename with modified bytes or an unexpected JSON filename fails closed.

<a id="tst-ur-002"></a>
<a id="tst-ur-002-feedback-loops-and-host-provenance"></a>
### 2.2 TST-UR-002 Feedback loops and host provenance

**Setup and action:** Exercise all four GitHub feedback surfaces, repeated/edited/deleted events, direct host approval, a quoted message, an attachment, and an unverified CLI JSON event. For PR conversation and diff comments, test the exact two-line `P-ASES-DECISION: CHANGES_REQUESTED` plus `P-ASES-HEAD: <SHA-40>` body, current versus stale HEAD, inline `commit_id` match, authorized versus unrelated human, bot, quote, malformed syntax, and ordinary natural-language requests.

For a public PR, add external accounts with `read`, `triage`, or no permission and valid-looking two-line decisions or unresolved questions/threads; vary `author_association` independently from live repository permission and fail the permission API. Compare their handling with a verified write-capable participant.

<a id="ora-ur-002"></a>
<a id="ora-ur-002-expected-result"></a>
#### 2.2.1 ORA-UR-002 Expected result

Only a current authorized human's exact, unquoted, whole-body decision on the current HEAD returns the same Issue/PR to execution. Inline `commit_id` must match. Bot, unauthorized, stale, quoted, malformed, and natural-language comments do not trigger the transition. Verified nonparticipant comments and threads are visible nonblocking discussion: they neither transition the workflow nor create required P-ASES feedback blockers, even when their syntax imitates a control record. Trusted-participant questions and threads remain subject to normal review completeness checks.

An unknown permission read blocks acceptance of the affected control input with zero state changes, rather than granting authority based on `author_association`. Host events require verified current-user provenance; questions and unresolved threads do not approve.

<a id="tst-ur-003"></a>
<a id="tst-ur-003-parent-integration-evidence"></a>
### 2.3 TST-UR-003 Parent Integration evidence

**Scope:** The parent commands accept only the parent Issue #26, which is closed, so they cannot pass for a new operation. [Issue #146](https://github.com/puchinya/ai-agent-workflow/issues/146) decides how another parent Issue completes.

**Setup and action:** Remove, duplicate, open, fork, unmerged, out-of-main, and cyclic child records; invert a dependency merge timestamp; alter a merge SHA; omit or stale typed Verification/Acceptance evidence; and submit an arbitrary local PASS JSON with fabricated artifact bytes. Create a real temporary Git commit and bind its actual HEAD SHA to fake GitHub Actions run/job/step/Check Run API records.

Test CI push-run selection, latest run/attempt, exact `main` SHA/repository/workflow path, all four matrix jobs, App ID `15368`, job Check Run URL binding, exact step conclusions, the manual parent-acceptance workflow, and missing/failed/skipped steps. Confirm the verifier reconstructs the evidence comment from API data and rejects a caller payload even when all fabricated SHA-256 values are internally consistent.

Test double read by exact comment ID, edit timestamp/body, deletion, wrong author, wrong repository/Issue, wrong main/ADC, duplicate same-run comments, changed bytes, stale/superseded runs, and wrong App ID. Vary volatile avatar/profile URLs and login casing across direct, list, and second-direct reads; the same ID/type and case-insensitive login must pass, while a different normalized login or immutable comment/actor field blocks. Require author and authenticated-user IDs to be positive integers (excluding booleans); missing, zero, negative, and boolean IDs block.

Exercise the publisher's `REUSED` path with those avatar variants, asserting no additional POST and blocking an authenticated-author mismatch. Exercise the public `issue integration-check` route with fixture GitHub endpoints while leaving `_read_parent_integration` unmocked; assert PASS with both exact comment IDs and BLOCKED when `main` advances but the comments remain bound to the old SHA. For legacy #26 labels, preflight current `[enhancement]`, apply once, retry idempotently, conflict with an existing phase, and simulate an API response loss after a partial label write.

For the parent ADC, omit a pointer and verify the evaluator uses only the current approved child #31 ADC's unique pinned parent-contract declaration; reject duplicate declarations, a different source path/commit, an unapproved child pointer, or an unavailable pinned source.

<a id="ora-ur-003"></a>
<a id="ora-ur-003-expected-result"></a>
#### 2.3.1 ORA-UR-003 Expected result

Integration passes only for the frozen native child set, exact dependency DAG, closed Issues, one merged same-repository PR per child, main ancestry, and current-main evidence reconstructed from trusted exact-SHA GitHub Actions run/job/step/Check Run API records. An authenticated exact-ID Issue #26 comment stores the derived bytes and run identity outside the named commit; comment edits/deletion, arbitrary local PASS data, wrong App, failed or skipped steps, stale SHA, or superseded run fail closed.

Volatile avatar/profile URL differences and login casing alone do not change the authenticated author identity; author and authenticated-user IDs must be positive non-boolean integers, and missing, zero, negative, or boolean IDs fail closed. A different normalized login, author type, or immutable comment field also blocks. The publisher reuses an exact existing subject without POSTing another comment.

The actual `issue integration-check` route reads both comments and the native graph through `_read_parent_integration`; it passes only for current-SHA evidence and blocks old-SHA comments after `main` advances. The real-commit test demonstrates the main SHA is not embedded in that commit's own tree.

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

**Scope:** The parent commands accept only the parent Issue #26, which is closed, so they cannot pass for a new operation. [Issue #146](https://github.com/puchinya/ai-agent-workflow/issues/146) decides how another parent Issue completes.

**Setup and action:** With parent Integration blocked, verify no parent review session starts and `phase:user-review` is not set. With a passing fixed Integration subject, verify the parent phase moves from `integration` to `user-review`, an immutable session binds the parent ADC, six child/merge pairs, and Integration digest, and the first invocation returns pending. Then vary exact parent Issue decision subject, actor identity/type, session timestamp, comment edit/deletion, ADC digest, child merge SHA, and Integration digest.

Confirm an exact current human approval is recognized, while approval never sets merge authorization or activation.

<a id="ora-ur-005"></a>
<a id="ora-ur-005-expected-result"></a>
#### 2.5.1 ORA-UR-005 Expected result

Parent User Review starts only after exact Integration PASS. Only a new whole-body `P-ASES-DECISION: APPROVED` plus `P-ASES-SUBJECT: <SHA-256>` parent Issue comment from the authenticated human can approve. Stale, edited, deleted, incomplete, or changed-subject decisions fail closed. Approval leaves parent close, activation, merge, and release as separate gates.

<a id="tst-ur-006"></a>
<a id="tst-ur-006-parent-activation-provenance-and-comment-history"></a>
### 2.6 TST-UR-006 Parent Activation provenance and comment history

**Scope:** `PASES_ACTIVATION_V1` is the old Activation record of the parent Issue #26. The runtime reads it. No command publishes it for a new operation.

**Setup and action:** Build a fixed #26 Activation fixture with six closed child Issues, six merged same-repository PRs, the V1 integration envelope, V2 Verification and Acceptance comments, Actions runs/jobs/steps/Check Runs, an owner approval, and an Activation record. Verify a valid fixture passes after reconstructing both typed V2 comments from GitHub APIs.

Then independently vary each V1 PASS flag, digest, HTTPS ref, comment ID, run ID, parent ADC, activation SHA, child merge SHA, Actions App ID, workflow/job/step/check identity, and run status; include nonexistent Actions references and self-asserted PASS with fabricated matching hashes. Add missing, duplicated, edited, deleted, wrong-Issue, wrong-URL, wrong-ID, wrong-owner-ID/login/type, and timestamp-edited approval, Activation, V1 integration, and V2 evidence comments. Change a target comment between direct/list/direct reads.

Vary avatar/profile URLs and login casing without changing stable author identity. For historical evidence, issue on successful run R/attempt 1, advance main to a descendant, add failed or successful attempt 2 and a newer run, then verify Activation still reconstructs R/attempt 1 using the attempt-specific run/jobs APIs and exact Check Run IDs. Reject if that attempt is unavailable, its run metadata differs, or any pinned job, step, App, SHA, or Check Run changed; new evidence issuance must reject superseded attempts/runs.

Finally advance current main to a descendant commit after successful Activation and verify the original Activation remains valid; move the Activation commit off main and verify it blocks.

<a id="ora-ur-006"></a>
<a id="ora-ur-006-expected-result"></a>
#### 2.6.1 ORA-UR-006 Expected result

Activation passes only when the complete exact-SHA Verification and Acceptance evidence is reconstructed from trusted GitHub Actions API records (App ID 15368), the approved parent ADC and all six real child merge SHAs match, and current main contains the activation commit. New evidence issuance requires the latest successful matching run and attempt. Historical Activation validation pins the run ID/attempt recorded in each V2 comment and rebuilds that attempt using GitHub's attempt-specific run and jobs APIs; a newer run/attempt does not invalidate it.

A missing/unavailable historical attempt, changed run metadata, or altered job/step/Check Run must block without fallback to comment PASS fields or cache. Caller PASS flags, digests, or URLs alone never establish Activation. Approval, Activation, and referenced evidence comments pass only when each is unique and direct/list/direct identity matches across ID, exact body, `created_at == updated_at`, Issue/HTML/API URLs, and stable owner User ID/login/type. Edited, deleted, duplicated, misattributed, misbound, or changing records and any API failure block.

Avatar/profile-only differences and login casing are tolerated. Advancing main preserves a valid historical activation as long as its commit remains on main.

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

**Setup and action:** Run setup with no profile and no marked Issue, with a valid profile and no Activation locator, with an existing unique marker/open PR, and with duplicate Issue/PR markers. Use a local Git repository and bare remote to verify that a dirty `.agent/project.json` is the only path staged and pushed. Simulate a transient PR creation API failure after push, then retry without mocking profile writing or Git commits; verify exact branch recovery creates the PR.

Repeat the failure with an independent checkout B cloned using `--single-branch --branch main` before the setup branch is pushed; retry from B, verify it fetches the exact remote branch and matches the previously observed full SHA before creating a local branch, then confirm the PR is created from the recovered commit. Add an unrelated staged, modified, or untracked path and verify staging is rejected. Re-run exact setup and verify it reuses the same Issue/PR.

Also call setup from a clean PR feature branch, a dirty default worktree, a detached checkout, and a default checkout whose local HEAD differs from the GitHub branch SHA; assert each is rejected with zero GitHub writes. For the feature branch, snapshot its HEAD, `ExecutionBinding`, V1 `PRBinding`, and Issue comments and verify that all remain unchanged. The positive setup case must start on a clean default branch whose local HEAD, bare-remote SHA, and GitHub branch SHA are identical.

<a id="ora-f01-002"></a>
<a id="ora-f01-002-expected-result"></a>
#### 2.8.1 ORA-F01-002 Expected result

The direct prompt needs no Issue number. One marked Activation Issue and one exact setup PR are created or reused. Only `.agent/project.json` is committed. After a PR API failure, an exact pushed branch can resume from the original checkout or an independent checkout that fetched only the default branch; remote `ls-remote` and fetched full SHA must match before the local branch is created. A branch with changed ancestry, extra paths, different bytes, or an SHA race between observation and fetch blocks.

Setup starts only from a clean worktree on the repository default branch with local HEAD equal to the GitHub default-branch SHA. Feature, dirty, detached, or stale checkouts fail before a GitHub write; rejection leaves the feature branch, its bindings, and its Issue history unchanged. The PR is reviewable; setup alone cannot activate or relabel Issues.

<a id="tst-f01-003"></a>
<a id="tst-f01-003-immutable-activation-evidence"></a>
### 2.9 TST-F01-003 Immutable Activation evidence

**Setup and action:** Verify an admin-merged setup PR with exact `.agent/project.json`, approved ADC pointer, one latest required check per trusted App ID that was created and completed successfully no later than `merged_at`, and merge SHA on current main.

Vary missing/malformed ADC pointer, comment deletion/edit, duplicate approval/record, wrong user ID/login/type, non-admin merger, wrong PR file/base/head/repository, failed or pending latest Check Run at merge, post-merge successful retry, equal `created_at` timestamps with distinct Check Run IDs, wrong merge SHA, and a mutation between direct/list/direct reads. Verify that the Check Run ID tie-break is deterministic, that a post-merge success cannot replace a failed/pending run at merge, and that a successful pre-merge run remains pinned when a later post-merge rerun appears.

Record exact qualifying Check Run IDs and validate historical records by those IDs. Append a successor and verify its predecessor.

<a id="ora-f01-003"></a>
<a id="ora-f01-003-expected-result"></a>
#### 2.9.1 ORA-F01-003 Expected result

Activation is recorded only from the exact verified merge by the authenticated current admin. Every approval/record pair binds ADC proposal and approval, canonical profile digest, PR identity, merge, actor, predecessor, and exact successful Check Run IDs/evidence. New issuance chooses the latest run created by merge time, ordered by `(created_at, Check Run ID)`, and requires its successful completion no later than `merged_at`. A failed or pending selected run blocks even if a later rerun succeeds; a successful pre-merge run remains the pinned evidence when a later post-merge rerun appears.

History reads fetch pinned run IDs and verify the recorded completion time does not exceed merge time. Any edit, deletion, duplicate, ambiguous history, API failure, or mid-read change fails closed. Exact retries do not append duplicate history.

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
<a id="tst-f01-008-effective-v2-policy"></a>
### 2.14 TST-F01-008 Effective V2 policy

**Setup and action:** Configure explicit `solo_owner`, the four trusted Required Checks with App ID 15368, and the Activation Issue/history. Start with an empty Ruleset and invoke `consumer-activation-setup`; verify the exact committed setup branch and canonical policy plan are persisted but no V2 setup PR or Ruleset write exists. Exercise exact owner decision plus trusted Admin apply, then resume Activation and verify it reads the already-owned policy as zero-write `NOOP` before creating the policy-bound setup PR.

Also test a matching owned Ruleset, an owned drift requiring one authorized PUT, stale profile/branch/plan subjects and automatic plan regeneration, a changed effective-policy digest against an existing open setup PR (preserve the old immutable proposal and create a new branch/plan/PR generation), missing check/App ID inputs, wrong default branch, inactive enforcement, wrong check context/App ID, nonzero approvals, bypass actors, missing `non_fast_forward`, unresolved review threads, unowned collision, legacy conflict, and unavailable 403 reads.

In `external_reviewer`, verify a missing required-check identity is `INPUT_REQUIRED` with no setup PR and that the complete inventory reports the solo-owner managed Ruleset as `UNSUPPORTED` while preserving V1 behavior.

Test the choice to skip the Ruleset in `solo_owner`. Return HTTP 403 for the Ruleset access, run setup, and then run it again with the skip option. Repeat with another blocker, with restored access, and after the setup PR merge without a successful check, and with neither an independent approval nor the solo-owner review.

<a id="ora-f01-008"></a>
<a id="ora-f01-008-expected-result"></a>
#### 2.14.1 ORA-F01-008 Expected result

Empty policy is a resumable exact-plan/approval stage, not a missing-Ruleset setup failure; the V2 setup PR is absent until policy verification succeeds. Once owner decision and trusted Admin apply complete, the same Activation resumes, sees a zero-write NOOP, and only then creates the PR bound to Ruleset ID, applied-record ID, setup branch, and effective-policy digest. A stale policy-bound PR stays unchanged; the next authorized policy generation has a fresh exact branch/plan subject and a separate setup PR.

V2 is recorded only when branch, effective rules, Ruleset details, legacy protection, mode, checks, and admin identity are all readable and match. A 403 is `UNAVAILABLE`, never “not configured.” Stale profile/branch/plan inputs, missing trusted checks, unowned collision, or legacy conflict cannot produce an ACTIVE result. The external-reviewer inventory is complete and reports only mode-inapplicable solo-owner policy as `UNSUPPORTED`; missing required checks remain `INPUT_REQUIRED` and cannot be reported as ACTIVE.

The owner can skip the Ruleset only while GitHub returns HTTP 403 for it. Setup first returns `RULESET_SKIP_DECISION_REQUIRED` and creates no PR. After the explicit choice, setup creates a V3 setup PR, reports the Ruleset as `SKIPPED`, and claims no verified policy. The merge of that PR still needs its Required Checks, and an independent approval on the exact HEAD or the solo-owner review that the exact merge plan selects ([REQ-E2E-001](../specs/workflow-spec.md#req-e2e-001)).

<a id="tst-f01-009"></a>
<a id="tst-f01-009-exact-approved-ruleset-plan"></a>
### 2.15 TST-F01-009 Exact approved Ruleset plan

**Setup and action:** Use the Activation of this repository; the Admin commands accept only this repository, its owner, and its Activation Issue #57.

Generate a plan for empty, exact, owned-different, and same-name-unowned repository Ruleset states. Change repository ID, owner ID, configured Activation Issue, default branch SHA, committed profile bytes, mode, checks/App IDs, Ruleset ID/digest, predecessor, PR impact, and approval comment between planning and apply. Vary wrong author, edited/deleted/duplicated comment, wrong Issue, wrong repository, invalid plan digest, missing admin permission, API 403, and concurrent state changes.

Simulate process death after a successful POST or PUT but before ownership-record publication, then retry from a fresh invocation with the exact plan and approval. Also combine legacy required approvals of one with a valid Ruleset requiring zero.

<a id="ora-f01-009"></a>
<a id="ora-f01-009-expected-result"></a>
#### 2.15.1 ORA-F01-009 Expected result

Only the V3 owner decision and the exact unedited two-line approval for the unchanged canonical plan together permit one POST or one PUT to the uniquely owned repository Ruleset. A persisted write intent lets a fresh invocation recover the exact Ruleset ID/body and predecessor, verify effective policy, and append the matching ownership record with no second write. An unowned same-name Ruleset with no intent cannot be adopted. An exact current state is a no-op. All stale, ambiguous, unauthorized, raced, or unreadable states block without modifying other Rulesets or retrying blindly.

A legacy approval requirement of one plus Ruleset approvals of zero is `MISMATCH`; the legacy requirement is never replaced by the Ruleset value. Successful writes require exact detail and effective-policy readback plus append-only ownership evidence.

<a id="tst-f01-010"></a>
<a id="tst-f01-010-existing-issue-non-retroactivity"></a>
### 2.16 TST-F01-010 Existing Issue non-retroactivity

**Setup and action:** Pin an Issue to V1, append V2, then corrupt only a successor record and call both gate-policy and phase evidence for the old Issue. Separately alter its selected V1 prefix and current live Ruleset. Compare Issue ADC, Gate Selection comment, labels, PRBinding, checkpoints, and prior evidence before and after.

<a id="ora-f01-010"></a>
<a id="ora-f01-010-expected-result"></a>
#### 2.16.1 ORA-F01-010 Expected result

Successor-only corruption does not invalidate a valid old V1 Issue. Corruption within its selected prefix or a current live policy mismatch blocks without rewriting its gate, labels, ADC, PR, or historical evidence.

<a id="tst-f01-011"></a>
<a id="tst-f01-011-v2-record-creation-time"></a>
### 2.17 TST-F01-011 V2 record creation time

**Setup and action:** Compare Issue `created_at` with the V2 setup PR `merged_at` and Activation record comment `created_at`. Create Issues before merge, between merge and record publication, exactly at record time, and after record time.

<a id="ora-f01-011"></a>
<a id="ora-f01-011-expected-result"></a>
#### 2.17.1 ORA-F01-011 Expected result

V2 eligibility begins strictly after the Activation record comment's GitHub creation time. Issues in the merge-to-record interval continue using the latest eligible V1 Activation.

<a id="tst-f01-012"></a>
<a id="tst-f01-012-prefix-and-full-history-validation"></a>
### 2.18 TST-F01-012 Prefix and full-history validation

**Setup and action:** Create a two-record V1→V2 chain and a Ruleset ownership chain. Read existing Gate Selections pinned to V1 and V2 while corrupting later Activation and Ruleset applied records. Then corrupt the selected Activation or its bound Ruleset applied-record prefix. Run new Issue selection, V2 setup, and successor issuance against the same full histories.

<a id="ora-f01-012"></a>
<a id="ora-f01-012-expected-result"></a>
#### 2.18.1 ORA-F01-012 Expected result

Existing Issue reads validate exactly the Activation prefix through their selected record and, for V2, the Ruleset ownership prefix through its exact bound applied-record ID. Corruption after either selected prefix is ignored. A new selection or successor issuance validates the full Activation and Ruleset ownership histories and blocks on any malformed record.

<a id="tst-f01-013"></a>
<a id="tst-f01-013-deferred-issue-close-and-activation-ordering"></a>
### 2.19 TST-F01-013 Deferred Issue close and Activation ordering

**Setup and action:** For an ordinary PR with `Closes #N`, let GitHub close the Issue after the merge. Verify that `delivery finalize` reports the result and sends no close write. Make the Ruleset and effective-policy APIs return 403 or become unavailable, and verify that Final Delivery never calls them. Give the merge gate valid and malformed Final Delivery records of V1, V2, and V3.

For a PR with exactly one standalone `Refs #N`, use different Issue numbers. Merge the PR, and then vary the Activation history: no V2 record, only V1 records, a V3 record that skipped the Ruleset, a V2 record that is older than the merge, policy drift, and a 403 response. Also close the Issue without a matching intent, lose the close response, and keep an intent while the Issue stays OPEN. Count every Issue PATCH.

Test the closing-reference detector with `close`/`closes`/`closed`, `fix`/`fixes`/`fixed`, and `resolve`/`resolves`/`resolved` in any letter case, with an optional colon, and with `#N` and `OWNER/REPO#N`. Put them in the PR title and body, every commit message, and the planned merge message. Include the same number in another repository, duplicate or wrong `Refs`, a non-empty `closingIssuesReferences`, an auto-closing cross-reference, and incomplete GraphQL pages.

For the Activation base transition, construct base A, one profile-only setup commit, its merge B, and a PR HEAD that contains B. Then vary the setup PR, the merge SHA, the profile bytes, the code patch, the target identity, and the evidence.

Executable tests: `tests/test_generic_deferred_delivery.py`, `tests/test_deferred_issue_close.py`, `tests/test_final_delivery.py`, `tests/test_p_ases_cli.py`, and `tests/test_current_base_advance.py`.

<a id="ora-f01-013"></a>
<a id="ora-f01-013-expected-result"></a>
#### 2.19.1 ORA-F01-013 Expected result

An ordinary PR keeps a standalone `Closes #N`, and GitHub closes the Issue. Final Delivery binds the P-ASES evidence of the exact HEAD. It does not read or require a Ruleset or an effective policy; GitHub applies its own branch and merge rules at the merge. V1 and V2 Final Delivery records keep their bytes and digests. The merge gate refuses a record with a malformed shape.

Any Issue can use `Refs #N`; no rule depends on the Issue number. Before the merge, the PR body, all commit messages, the planned merge message, and the GitHub closing metadata must prove that the merge cannot close the Issue. A closing reference, a wrong association, or an incomplete read blocks with zero merge requests. The detector compares the repository name without letter case, so the same number in another repository is a different Issue.

After the merge, the Issue stays OPEN with `MERGED_AWAITING_ISSUE_COMPLETION` until the latest Activation record has schema V2 and a verified policy. The Activation must become `ACTIVE` after the merge. Then P-ASES writes one durable close intent, sends one PATCH, and reads back the CLOSED state. An older Activation, or an Issue that closed without the matching intent, is `BLOCKED`. An ambiguous PATCH is never repeated.

For a valid Activation base transition, `pr ensure` appends a V2 PRBinding and keeps the original ExecutionBinding and V1 PRBinding bytes. Ordinary main drift, an extra commit, a wrong setup PR or merge SHA, a profile mismatch, a changed code patch, a wrong target, or changed evidence is rejected.

**Note:** Two limits prevent this close from the command line today. An Activation that skipped the Ruleset has schema V3. Also, the command opens the administrator session of the policy check only for Issue #63, so another Issue stops with `BLOCKED` today; the tests replace this check. [Issue #144](https://github.com/puchinya/ai-agent-workflow/issues/144) decides the correction.

<a id="tst-f01-014"></a>
<a id="220-tst-f01-014-activation-admin-session-and-approval-separation"></a>
<a id="tst-f01-014-activation-admin-session-and-approval-separation"></a>
### 2.20 TST-F01-014 Activation admin session and approval separation

**Setup and action:** Use the Activation of this repository. Run `consumer-activation-admin-plan` and `consumer-activation-admin-apply` with default `--auth-mode isolated-gh-device`. Fake success, failure, and interruption of the exact `gh auth login --hostname github.com --web --git-protocol https --insecure-storage` call; verify a local interactive confirmation, private mode-0700 `GH_CONFIG_DIR`, ambient token stripping, parent `gh` config preservation, owner identity readback, and cleanup. Verify PAT and all other auth modes block before login/client creation.

Exercise correct and incorrect owner/repository identity, admin permission, legacy protection, Ruleset inventory, and effective branch-rule responses; include 401/403/429/5xx, malformed data, incomplete pages, and complete/incomplete 404 readbacks. Exercise a clean plan, blocked plan, exact and missing Issue #57 plan approvals, plan drift, and separate command invocations. Interrupt apply after POST or PUT and retry with the same plan and approval. Record prompts, output, plan-file creation, API method sequence, and Issue #57 history before and after.

Cloud/hosted/CI/SSH/remote/noninteractive/unconfirmed contexts must stop before Admin reads or writes; no credential fallback is permitted.

<a id="ora-f01-014"></a>
<a id="2201-ora-f01-014-expected-result"></a>
<a id="ora-f01-014-expected-result"></a>
#### 2.20.1 ORA-F01-014 Expected result

The Admin commands accept only this repository, its owner, and its Activation Issue #57. Only the operations of [REQ-F01-206](../specs/workflow-spec.md#req-f01-206) request Admin authentication, and only through the isolated browser-device route in the owner-confirmed local interactive session. The private config has mode 0700, no inherited token variables, and does not change normal `gh` config. PAT, App, Network-secret, ordinary credentials, SDK, direct REST, and alternate writers are rejected.

Unavailable local confirmation/device login, identity/admin mismatch, 401/403/429/5xx, malformed or incomplete readback, blocked plan, absent exact approval, or plan drift produces no Ruleset write; a plan file is created only for a blocker-free canonical plan. A valid apply reaches at most the existing single POST or PUT path after exact Issue #57 approval. Interruption recovery performs reads only and does not issue a second write. Device config cleanup does not revoke the GitHub OAuth grant; same-OS-user subprocesses are not a strong sandbox.

Authentication, plan approval, User Review, Final Delivery, and merge authorization remain distinct.
<a id="tst-f01-015"></a>
<a id="221-tst-f01-015-owner-decision-relay-and-lifecycle-gates"></a>
<a id="tst-f01-015-chat-confirmed-authorization-and-lifecycle-gates"></a>
### 2.21 TST-F01-015 Chat-confirmed authorization and lifecycle gates

**Setup and action:** For ADC approval, test the direct publisher, the owner-plan preview, the owner commit, and the CLI publication. Use a draft-only title, header, or status, a malformed predecessor, a stale predecessor comment or SHA, and exact final successor bytes. Change the candidate bytes after the approval. Publish an approved successor and verify that the publication does not change the Phase. Keep an immutable approved ADC that contains old draft words readable.

For a new ADC with an existing binding, run `context show` and verify `STALE_BINDING` with the exact frozen base ref and SHA, branch ref, and initial HEAD, and with `workspace_matches` true. Run `work bind` in the same worktree with those values and the new ADC. Verify that the binding history keeps its exact old prefix, that the PRBinding bytes stay unchanged, and that `context show` returns `BOUND`. Then publish the same Phase transition for the new ADC.

For an ordinary Issue, run the V4 route: create the exact plan, present it, and commit after a direct approval in the same conversation. Read V1, V2, and V3 records as old records. For the V3 grant code, use an unclear answer, assistant text, a missing user role, a stale subject, and an actor who is not the owner.

For carrier discovery, use text that only mentions `PASES_OWNER_DECISION_*` or `PASES_USER_REVIEW_DECISION_*`. Then put an unknown or malformed schema at the real carrier position.

For a self-authored `solo_owner` review, give the evaluator a validated session, the complete feedback snapshot, the mode, the PR author ID, and the typed evidence. Use a separate read-only verifier. Vary the owner, actor, PR author, later feedback, unresolved threads, a cross-version replay, a formal self-approval, and incomplete pages. Run Final Delivery again against the current snapshot and the full carrier chain.

<a id="ora-f01-015"></a>
<a id="2211-ora-f01-015-expected-result"></a>
<a id="ora-f01-015-expected-result"></a>
#### 2.21.1 ORA-F01-015 Expected result

A draft or proposal title, a draft-only header, a nonfinal status, a malformed predecessor, or a wrong predecessor ID or SHA blocks an approved publication before a write. The plan, the commit, the publisher, and the CLI use the same check. Changed candidate bytes need a new approval of the exact SHA. Old approved bytes stay readable and unchanged.

A new ADC makes the old binding `STALE_BINDING`. `work bind` appends one generation with the same frozen identity and never resolves a new base. The old Phase receipt stays unchanged, and the new receipt binds the new ADC.

Ordinary Issues use V4 decisions. V1, V2, and V3 decisions stay readable with their original bytes and meaning. No command writes a V3 decision for a new operation. Without a user role, the V3 grant code returns `CHAT_PROVENANCE_UNAVAILABLE`; for an unclear answer, it returns `CHAT_CONFIRMATION_REQUIRED`. No record is a signed proof of the chat.

Text that only mentions a schema is not a carrier. An unknown or malformed schema at the carrier position blocks. The pinned owner, the PR author, the comment actor, and the read-only verifier are checked independently. Approvals of an ADC, a Ruleset plan, a User Review, and a merge each bind their own exact scope. Final Delivery accepts only the exact saved evidence. An ambiguous write is resolved only by a read.

<a id="tst-ur-007"></a>
<a id="tst-ur-007-native-independent-review-handoff-and-user-review-start"></a>
### 2.22 TST-UR-007 Native Independent Review handoff and User Review start

**Setup and action:** Use a current exact PR HEAD, approved ADC/Implementation Contract, complete checklist, full source diff, and test evidence. Exercise the host-native subagent workflow and verify:

1. One dedicated child is spawned and joined without another user confirmation, in a context distinct from implementation.
2. The child reads the exact repository, Issue, PR, HEAD, full Contract, checklist, diff, and tests, and then authors a V2 raw result.
3. `review_units` contains every exact ADC requirement and Reviewer Checklist ID once, with PASS/FAIL and evidence references. Missing, duplicate, unknown, or failed units block.
4. The parent preserves the raw artifact. It does not edit its findings, units, verdict, context ID, or provenance.
5. A missing `spawn_session_id`, `reviewer_id`, or `implementation_binding_id` produces `PASES_INDEPENDENT_REVIEW_V3` with `LIMITED` confidence. The record names the missing IDs, and a valid complete review is not blocked.
6. All three present and matching IDs produce `HIGH` confidence.
7. Unresolved A/B and reviewer-designated blocking C findings block. A nonblocking C is recorded with a reason ([ORA-GRD-007](runtime-tests.md#ora-grd-007)) and does not become an implementer A finding.
8. An available mismatching implementation binding, an available implementation-context spawn or reviewer identity, a missing child result, or a failed or unknown spawn/join blocks.
9. After the child PASS, current Phase, Binding, Verification, Acceptance, Self-Audit, and Required CI are read while the Issue remains in `execution`. Every finding that the work can fix is fixed at a new HEAD, which the same child reviews.
10. Only after all are current and PASS does the host advance to `verification`, run `delivery readiness`, and automatically invoke `user-review start` exactly once.
11. Readiness cannot pass in an earlier phase. Recomputation in `user-review` requires the existing immutable session with the same subject and Readiness SHA.
12. Session interruption, `PENDING`, back-edge rejection, no automatic approval, ChatGPT as the selected User Review method, both PR association forms, and Required CI keep their gates.

<a id="ora-ur-007"></a>
<a id="ora-ur-007-expected-result"></a>
#### 2.22.1 ORA-UR-007 Expected result

Only a host-created and host-joined dedicated child can supply Independent Review. It authors the raw exact-subject result after reading the whole Contract, checklist, diff, and tests; the parent ingests that result unchanged. The V2 context carries evidence-backed `review_units` for every required ADC and checklist ID, while the persisted V3 record carries those results and typed blocking-C decisions. The host must actually spawn and join the child, but unavailable host identifiers do not mean the review was skipped.

`PASES_INDEPENDENT_REVIEW_V3` records `HIGH` when all spawn/session, reviewer, and implementation-binding identifiers are present and match; otherwise it records `LIMITED` and the missing IDs. Missing IDs alone do not block a valid complete child review or Readiness. A missing result, failed/unknown spawn or join, known implementation-context identity, stale or malformed evidence, available mismatching binding, incomplete unit coverage, unresolved blocking finding, or non-PASS result still blocks. Context ID inequality alone is not host authenticity proof.

The host keeps the Issue in `execution` while it completes current Verification, Acceptance, Self-Audit, and a current Independent Review. Only their exact-subject PASS set permits the normal transition to `verification`, then Review Readiness, then one automatic User Review start. Runtime Readiness cannot PASS before verification; during user-review it can only reproduce the exact Readiness SHA already bound by the immutable session. A valid start creates one session before feedback collection.

If the process stops after session creation but before phase transition, sync resumes that same session without changing `started_at`, writes/reads the full snapshot, and completes/readbacks `phase:user-review`. Wrong phase, missing/mismatched session, or changed subject blocks without overwriting session/snapshot data. `PENDING` with exit code 2 is normal waiting only after the session, full snapshot, and user-review phase all read back; it is not an approval. Every review finding that the work can fix is fixed in execution at a new HEAD, which the same child reviews.

Once phase is verification, a backward execution transition returns `BLOCKED_PHASE_REWORK_DECISION_REQUIRED`. ChatGPT's selected User Review code-review method is not duplicated and does not replace the explicit User Review decision. Older review records, both PR association forms, and Required CI keep their rules.

<a id="tst-ur-008"></a>
<a id="tst-ur-008-independent-review-blockers-and-host-provenance"></a>
### 2.23 TST-UR-008 Independent Review blockers and host provenance

**Setup and action:** Against the host workflow, inject:

1. An unresolved A or B finding, a reviewer-designated blocking C finding, or a failed checklist item.
2. A child review of an older HEAD followed by a new commit.
3. An unavailable spawn, a spawn or join failure, a timeout, or an unknown completion.
4. A genuine joined child result with each host identifier absent in turn, then with all identifiers present and matching.
5. An available implementation-binding mismatch, an implementation-context reviewer identity, a malformed identity, or a malformed child artifact.
6. A second prompt to the implementation agent, a human fallback, or a User Review substitution.
7. A repeated retry on the same HEAD without progress.
8. An active adapter that cannot spawn or join a native child.
9. Absent or stale Phase, Binding, Verification, Acceptance, Self-Audit, or Required CI evidence.
10. A missing Binding file with no independently authenticated original tuple, including an attempted `work recover`.
11. Readiness in requirements, specification, design, ready, or execution.
12. A wrong-phase User Review start, a missing or stale session or Readiness subject, an interrupted session recovery, and a verification-to-execution back edge.

Also test a V3 D finding with a reason, and a failing mandatory Verification or an unresolved A finding at the current HEAD that starts one `issue verification-rework`.

For the rework journal, inject an edited, orphaned, stale-HEAD, or duplicate record, a wrong ADC, PR, or Binding, and a missing current Phase receipt. Also inject an existing User Review session, three completed corrections, an unchanged HEAD after a correction, a label PUT that is lost before and after it applies, and a disputed GitHub response. Verify exact 0/1 write counts and no reuse of a PASS from an old HEAD.

Observe the review and Readiness results, the confidence and missing-ID reports, User Review writes, Issue label updates, exit codes, and all host claims.

<a id="ora-ur-008"></a>
<a id="ora-ur-008-expected-result"></a>
#### 2.23.1 ORA-UR-008 Expected result

Missing host IDs by themselves do not block when a dedicated child was actually spawned and joined and its exact-subject result is valid. Such a result is stored as `PASES_INDEPENDENT_REVIEW_V3` with `LIMITED` confidence and explicit missing-ID fields; complete matching IDs yield `HIGH`. A missing child result, unavailable native spawn/join, failed or unknown completion, malformed/stale evidence, incomplete review-unit set, known implementation-context identity, available mismatching binding, unresolved blocking finding, or failed checklist still prevents Readiness PASS and User Review start.

A single/child Readiness result can PASS only in `verification`, or in `user-review` when the immutable session binds the same exact subject and Readiness SHA. A new session or feedback snapshot is never written in a wrong phase; a missing or stale session in `user-review` blocks. Interruption recovery reuses the same session timestamp and performs normal phase readback. `PENDING` remains exit code 2 and is reported as waiting only after the session, full feedback snapshot, and `phase:user-review` are verified. Verification has no implicit backward edge in `advance`.

The explicit, bounded `issue verification-rework` uses exact committed Phase/ADC/Binding/PR/HEAD and a verified failing evidence item; the two journal records and one label PUT are append-only and readback-checked. It permits at most three completed cycles per ADC generation, blocks without progress/after User Review starts, and requires a new descendant HEAD with fresh evidence before returning to verification. A failed/unknown PUT is never retried blindly; an after-state read can recover Applied with no second PUT.

D remains nonblocking by its severity, a new `PASS` record needs a reason for it ([ORA-GRD-007](runtime-tests.md#ora-grd-007)), and legacy V1/V2 review evidence bytes are unchanged. The same child reviews a HEAD that changed during execution ([ORA-GRD-008](runtime-tests.md#ora-grd-008)); same-HEAD retries require progress. V3 confidence does not claim host authentication. No final User Review approval is fabricated.

<a id="tst-ur-009"></a>
<a id="tst-ur-009-attention-safe-user-review-transition-and-e2e-recovery"></a>
### 2.24 TST-UR-009 Attention-safe User Review transition and E2E recovery

**Setup and action:** Use the actual `_review_phase_transition` with a mutable FakeGitHub that stores Issue labels and counts replacements. Exercise (1) Readiness phase gating and `user-review start` for `attention:blocked`, `attention:waiting-user`, and `attention:waiting-dependency`; (2) one normal Readiness-PASS start from `phase:verification`; (3) retry/sync with the same exact session; (4) a label PUT that applies but raises a simulated lost-response error; and (5) an existing session followed by stale PR HEAD, Readiness subject, or ADC pointer.

Observe Readiness status, session/snapshot/result files, exact Issue kind/phase/attention labels, PUT count, `started_at`, and exit code.

<a id="ora-ur-009"></a>
<a id="ora-ur-009-expected-result"></a>
#### 2.24.1 ORA-UR-009 Expected result

Attention present at a gate or malformed attention state blocks new Readiness PASS and User Review evidence writes; attention is never cleared by this path. If attention appears after session creation, the immutable session remains available for recovery, but the snapshot/result and Phase label update are blocked. A valid verification-phase start creates one session and feedback evidence, changes the actual Issue label to `phase:user-review`, returns `PENDING` with exit code 2, and records no Owner approval.

Retrying with the exact existing session preserves `started_at` and issues no additional label PUT. If the first PUT response is lost after it applied, exact Issue readback confirms the intended kind/phase/attention and full label set; a retry resumes as PENDING without another write. Stale HEAD, ADC, or Readiness is blocked and cannot reuse an old session/snapshot/result as current. No User Review decision is inferred.

<a id="tst-ur-010"></a>
<a id="tst-ur-010-issue-authoritative-user-review-kind"></a>
### 2.25 TST-UR-010 Issue-authoritative User Review kind

**Setup and action:** Parse `user-review start`, `sync`, and `status` with and without `--kind`. Through `_user_review_run`, use exact-subject Readiness PASS and mutable Issue fixtures for `kind:single` and `kind:child`; omit `--kind` and exercise start then sync. Also request `--kind child` for a single Issue and inject unknown or duplicate `kind:*` labels. Observe parser values, status/exit code, immutable session, snapshot/result files, exact Issue labels, and label PUT count.

<a id="ora-ur-010"></a>
<a id="ora-ur-010-expected-result"></a>
#### 2.25.1 ORA-UR-010 Expected result

When `--kind` is omitted, the native relations of the GitHub Issue control the User Review kind. Both `single` and `child` start as PENDING with exit code 2, create the exact session and feedback evidence, and update the actual phase label once; sync reuses the session and performs zero further label PUTs. An explicit mismatched `--kind`, an unknown kind value, or malformed/duplicate GitHub kind labels block before session, snapshot, result, or label writes. The verified Issue kind is passed to the phase-transition validator. Parent Issues remain outside ordinary User Review.

<a id="tst-f01-016"></a>
<a id="tst-f01-016-one-time-adopted-execution-and-ordered-handoff"></a>
### 2.26 TST-F01-016 One-time adopted execution and ordered handoff

**Scope:** The adopted execution belongs only to the closed Issue #63 and its PR #64. Its records stay readable. The adoption commands require that Issue to be open, so they stop, and no new operation can use them.

**Setup and action:** Use the fixtures in `tests/test_execution_adoption.py`. Plan an adoption with an unknown, missing, or duplicate field, and with no owner decision. Use a dirty or linked local state and a changed or misordered journal record. Apply one exact approved plan, retry it, and lose a write response.

<a id="ora-f01-016"></a>
<a id="ora-f01-016-expected-result"></a>
#### 2.26.1 ORA-F01-016 Expected result

Only one exact owner decision permits the recorded adoption. The epoch records `historical_binding_provenance=UNVERIFIED` and never invents an original Binding. Without the decision, no adoption record is written. An exact retry only reads, and a lost response is resolved without a second POST. Older ADC, Phase, and Binding records stay unchanged. The adoption gives no PASS for any later gate.

<a id="tst-f01-017"></a>
<a id="tst-f01-017-adopted-epoch-forward-adc-generation"></a>
### 2.27 TST-F01-017 Adopted epoch forward ADC generation

**Scope:** This is the forward-ADC part of the adopted execution in [TST-F01-016](#tst-f01-016). It has the same compatibility limit.

**Setup and action:** Start from an existing adopted epoch, and supply a current approved successor ADC with its Applied record. Run the refresh, repeat it, and remove only the new checkpoint. Also run it without a successor. Read the Phase evidence of the adopted epoch.

<a id="ora-f01-017"></a>
<a id="ora-f01-017-expected-result"></a>
#### 2.27.1 ORA-F01-017 Expected result

The refresh never repeats the adoption. It appends one PRBinding V3 and one V2 checkpoint, and an exact repeat writes nothing. If only the checkpoint is missing, the refresh appends only the checkpoint. Without a successor, the refresh only reads. The Phase evidence takes the current ADC from the newest PRBinding, and the adopted identity keeps its original ADC.

<a id="tst-f01-031"></a>
<a id="tst-f01-031-generic-adc-authorized-phase-restart"></a>
### 2.28 TST-F01-031 Generic ADC-authorized Phase restart

**Setup and action:** Exercise the generic ordinary Phase restart module and CLI with `kind:single` and `kind:child` fixtures. Accept exactly one canonical authorization marker outside fences. Accept an Issue with no `kind:*` label. Reject missing, duplicate, fenced-only, noncanonical JSON, extra/missing fields, wrong schema/target/phases/count, malformed or overlong reason, stale/draft ADC pointer, wrong Issue/repository, closed Issue/PR, wrong/multiple kind or phase labels, stale/missing/mismatched Binding, and incomplete current operation history.

A closed Issue fails in the preflight. Run `issue phase-rebaseline` and verify that it is an alias of `issue phase-restart` with no rule for an Issue number. Assert zero remote writes for every failed preflight. For the valid subject, assert Intent POST/readback, one exact complete-label PUT, Applied POST/readback, full direct/list/direct comparisons, and a new active Phase generation bound to the current ADC and Binding.

Exercise actual `PhaseDecision.body()` V1/V2 comments, predecessor ID/body digest, orphan V2, duplicate subjects, edited timestamps, incomplete pagination, and author/URL mismatch through the history reader. Edited restart Intent/Applied candidates with separated comment hyphens and V1/V2 Decision candidates with leading whitespace must remain in history and block replay/generation reads without another POST/PUT; ordinary prose mentioning a marker away from the header must not become a candidate.

Mutate/delete a candidate between initial enumeration and direct/list/direct verification; current-generation lookup must block. Also test an empty initial candidate set followed by a newly visible Intent or orphan V2: it must perform the verification read and block the changed history; a stable empty history returns the ordinary generation without writes. With no restart record, canonical or malformed orphan V2 and malformed V1 candidates block, while valid V1-only history remains compatible.

Verify a V2 decision chain against the same ADC artifact allowlist, authorized skip reasons, historical regular Git blobs/SHA-256 values, and READY traceability checks; nonexistent artifacts, wrong hashes, unauthorized skips, and unrelated authors block without writes. Cover `requirements -> design -> ready` with skipped specification, direct `requirements -> ready` with skipped specification and design, and an unrelated row with a missing test source; valid receipts must replay as NOOP after loading relevant skipped targets from their receipt commit and must not fetch unrelated sources.

A tampered or absent linked skipped target blocks. A genuine verified chain allows only the exact corresponding later label state; rollback to execution or unrelated labels blocks without writes, while verified READY evidence permits a later execution label. Inject races after preflight and after Intent, a lost label PUT response before and after server application, an Applied POST loss, and concurrent Intent publication; verify read-only recovery, an incomplete Intent from a superseded ADC blocking later generations, and never more than one confirmed label write.

Preserve prior ADC, Binding, Phase, Gate, and Activation snapshots byte-for-byte. Assert V1 phase-decision bytes remain unchanged and every post-restart receipt uses V2 with the current Applied comment ID/body digest; old V1 decisions cannot satisfy the new generation. No command calls the writer in `phase_rebaseline.py`.

<a id="ora-f01-031"></a>
<a id="ora-f01-031-expected-result"></a>
#### 2.28.1 ORA-F01-031 Expected result

Only a current approved ADC with one exact canonical typed authorization permits an eligible ordinary Issue's `execution -> requirements` restart. Valid execution appends one Intent/Applied pair, updates the complete label set at most once, and establishes the current ADC/Binding/Applied phase generation.

Exact completed replay is read-only only for the exact recorded labels or a fully verified same-generation forward chain; each receipt must pass historical artifact allowlist, authorized skip reason, regular blob digest, and READY traceability checks, with an immutable carrier authored by the authenticated User. Replay hydrates relevant linked skipped specification/design targets from the receipt commit and loads test sources only from current requirement rows; missing/tampered targets block and unrelated missing sources are ignored. Rollback and unrelated label edits block.

Malformed edited restart or Phase Decision marker candidates also block instead of disappearing from history. A later Phase Decision supersedes an older Applied record as the next restart's immediate predecessor; an incomplete Intent from any ADC generation blocks further Phase work. V1/V2 Phase Decision bodies are collected using their canonical serializers and direct/list/direct history checks. Predecessor bytes remain identical, and old receipts cannot pass current-generation checks.

<a id="tst-f01-038"></a>
<a id="tst-f01-038-missing-binding-provenance-and-historical-v2-migration"></a>
### 2.29 TST-F01-038 Missing Binding provenance and historical V2 migration

**Setup and action:** Remove the ExecutionBinding file of an Issue and run `work recover`. Then start a new epoch from an approved ADC with a current reset marker, and read the epoch record. Also keep a V1 Binding in place and try to start an epoch.

Executable tests: `tests/test_epoch_lifecycle.py` and `tests/test_current_epoch.py`.

<a id="ora-f01-038"></a>
<a id="ora-f01-038-expected-result"></a>
#### 2.29.1 ORA-F01-038 Expected result

A missing Binding is never reconstructed from the current Git state or from a digest. The new epoch is a separate identity, and it records `historical_binding_provenance=UNVERIFIED`. It creates no V1 Binding. An existing V1 Binding blocks the new epoch before a write. Older records stay unchanged.

<a id="tst-f01-042"></a>
<a id="tst-f01-042-current-epoch-reader-isolation"></a>
### 2.30 TST-F01-042 Current-epoch reader isolation

**Setup and action:** Exercise the Phase evidence, `pr ensure`, PR history, Readiness, Verification, review, and delivery readers with current-epoch receipts, a PRBinding V4 or later, and a `PASES_WORK_CHECKPOINT_V3` checkpoint. Then use receipts of an earlier generation, a missing or wrong epoch digest, mixed adoption and Binding fields, a wrong generation digest, a missing or edited attachment, a stale ADC, and a wrong branch, base, or HEAD.

For `pr ensure`, use both standalone association forms, `Closes #N` and `Refs #N`. Read the PR back and compare its body. Use malformed, multiple, and mismatched associations. Run `work base`, `work branch`, `work bind`, and `work recover` in a workspace without an epoch.

<a id="ora-f01-042"></a>
<a id="ora-f01-042-expected-result"></a>
#### 2.30.1 ORA-F01-042 Expected result

All readers accept only the current epoch and its current generation. A receipt of an earlier generation, a mixed identity, a wrong digest, or a stale subject blocks before the dependent operation. Both association forms are valid, and the PR body stays unchanged. A malformed, multiple, or mismatched association blocks before a Binding write. The ordinary `work` commands never create or reconstruct an epoch.

<a id="tst-f01-043"></a>
<a id="tst-f01-043-local-eligibility-parity"></a>
### 2.31 TST-F01-043 Local eligibility parity

**Setup and action:** Run every live Activation and Admin CLI/direct-runtime entrypoint under identical local interactive Codex, Claude Code, and owner-controlled VM fixtures, including the typed operator confirmation. Also vary noninteractive, missing confirmation, Cloud, hosted, CI, SSH/remote, and unknown-control contexts. Do not use agent-name environment markers as proof. Record API methods and writes.

<a id="ora-f01-043"></a>
<a id="ora-f01-043-expected-result"></a>
#### 2.31.1 ORA-F01-043 Expected result

Codex, Claude Code, and an owner-controlled VM pass the same local check when the session is interactive and the operator confirms it. The name of the agent is not proof. Every noninteractive, unconfirmed, Cloud, hosted, CI, SSH, remote, or unknown context stops before an Admin read or write.

<a id="tst-f01-044"></a>
<a id="tst-f01-044-isolated-device-authentication-and-admin-reads"></a>
### 2.32 TST-F01-044 Isolated device authentication and Admin reads

**Setup and action:** Use fake gh children to verify a fresh mode-0700 GH_CONFIG_DIR, ambient-token removal and cleanup. Confirm isolated-gh-device is the only accepted route. Inject owner/repository mismatch, missing admin permission, 401/403/429/5xx, malformed/incomplete pages, and consistent/unavailable 404 reads. Observe credential fallback attempts and all writes.

<a id="ora-f01-044"></a>
<a id="ora-f01-044-expected-result"></a>
#### 2.32.1 ORA-F01-044 Expected result

Only `isolated-gh-device` is accepted. The child uses a new private `GH_CONFIG_DIR` with mode 0700 and no inherited token, and the directory is removed after the command. A wrong owner, repository, or permission blocks. A 401, 403, 429, or 5xx response, malformed data, or an incomplete page means unavailable, never absent. Only a complete, consistent 404 reads as not configured. The command never tries another credential and writes nothing in a blocked case.

<a id="tst-f01-045"></a>
<a id="tst-f01-045-separate-ruleset-and-pr-merge-approvals"></a>
### 2.33 TST-F01-045 Separate Ruleset and PR merge approvals

**Setup and action:** Exercise blocker-free and stale Ruleset plans with no, wrong, stale, exact-plan and unavailable-chat provenance decisions. Exercise Setup PR merge with absent, stale and exact-HEAD PR_MERGE decisions. Count Ruleset and merge writes.

<a id="ora-f01-045"></a>
<a id="ora-f01-045-expected-result"></a>
#### 2.33.1 ORA-F01-045 Expected result

The Ruleset plan and the setup PR merge each need their own exact current approval. One approval never covers the other. A missing, wrong, or stale approval, or an unavailable user role, causes zero Ruleset writes and zero merge requests. An exact approval permits at most one write of its own operation.

<a id="tst-f01-071"></a>
<a id="tst-f01-071-one-shot-migration-and-read-only-recovery"></a>
### 2.34 TST-F01-071 One-shot migration and read-only recovery

**Setup and action:** Give an ordinary Issue an approved ADC with one canonical `PASES_EXECUTION_EPOCH_RESET_AUTH_V1` marker. Run the epoch reset for two different Issue numbers, and run `issue phase-epoch-rebaseline` and its retry. Count the GitHub writes and read the local epoch and attachment files.

Before the first write, use a missing or duplicate marker, a duplicate JSON key, broken or noncanonical JSON, and a wrong Issue or field. Also use a duplicate `kind:*` label, an `attention:*` label, a changed Issue body, owner, or ADC pointer, an existing V1 Binding, a pending Intent on an earlier comment page, and a comment that appears during the scan. After the first write, interrupt the operation at each step, lose a POST or PUT response, and make a readback fail.

For `--restore-local`, remove both local files, remove only one, and change a published record. Also advance the new generation with a receipt of an earlier generation.

Executable tests: `tests/test_epoch_lifecycle.py`, `tests/test_phase_restart.py`, and `tests/test_p_ases_cli.py`.

<a id="ora-f01-071"></a>
<a id="ora-f01-071-expected-result"></a>
#### 2.34.1 ORA-F01-071 Expected result

One valid operation writes one Intent, one complete label replacement to `phase:requirements`, and one Applied record. Then it writes the epoch and attachment files, which match the GitHub records. No rule depends on the Issue number. A valid existing epoch returns `NOOP` with zero writes.

Every invalid marker, record, or subject stops before the first write. An interrupted or ambiguous write is never repeated. A receipt of an earlier generation cannot advance the new generation.

`--restore-local` writes nothing to GitHub. It restores both files byte for byte from the published records, and it requires that both files are missing. A missing, duplicate, changed, or foreign record blocks the restore.

**Note:** No automated test makes a readback of the epoch reset fail ([#145](https://github.com/puchinya/ai-agent-workflow/issues/145)).

<a id="tst-f01-073"></a>
<a id="tst-f01-073-readiness-identity-evidence-paths"></a>
### 2.35 TST-F01-073 Readiness identity evidence paths

**Setup and action:** Run Readiness with an active epoch, with an ordinary V1 Binding, and with the sealed adopted epoch of Issue #63. Verify that each reported identity path exists and was validated as the active identity. Then remove or change the epoch, attachment, Binding, or adoption file. Put a V1 Binding next to an active epoch.

<a id="ora-f01-073"></a>
<a id="ora-f01-073-expected-result"></a>
#### 2.35.1 ORA-F01-073 Expected result

The persisted files select the identity, not the Issue number. An epoch reports the epoch and attachment files. Without an epoch, an adoption reports the adoption and attachment files. Otherwise, Readiness reports the V1 Binding. An active epoch and a V1 Binding cannot exist together. A missing, linked, or inactive file prevents a PASS and is never replaced with an old reference.

<a id="tst-f01-098"></a>
<a id="tst-f01-098-current-adc-pointer-and-direct-predecessor-validation"></a>
### 2.36 TST-F01-098 Current ADC pointer and direct predecessor validation

**Setup and action:** Create a current approved ADC pointer that names a current comment with the exact Issue identity, UTF-8 byte length, and SHA-256. Insert many older and unrelated ADC comments. Exercise `verify_adc` with a changed current body, a conflicting newest pointer, a malformed pointer, a draft pointer, a wrong repository or Issue, and a stale current state. Fail the ordinary read when it reads an older ADC body or calls a forward-chain verifier.

Inject later comments from external read, triage, and none-permission authors. Put exact valid-looking pointers, transactions, and ADC content, and malformed reserved sentinels in them. Vary the collaborator-permission results, author IDs, owner and write permissions, and unknown or revoked permissions. Count all GitHub writes.

For a new candidate ADC, put `Predecessor ADC: Issue #N comment #M, SHA-256 <64 lowercase hex>` before the first `##` heading. Publish candidates without the line, with an exact line, with two lines, and with a malformed line. Vary the Issue, comment ID, and SHA-256. Declare a predecessor when no current pointer exists. Add `(N bytes)` with the exact length of the current pointer, with a wrong length, with another suffix, and without a current pointer.

Run the generic epoch reset for two different Issue IDs. Executable tests: `tests/test_adc_intake.py`, `tests/test_current_epoch.py`, `tests/test_epoch_lifecycle.py`.

<a id="ora-f01-098"></a>
<a id="ora-f01-098-expected-result"></a>
#### 2.36.1 ORA-F01-098 Expected result

Only the comment that the newest approved pointer names is validated. Changed body, pointer, or subject blocks without a read of an older ADC. Old comments stay unchanged, and an ordinary read does not validate them.

The `Predecessor ADC:` line is optional. When it is present, exactly one line must have the canonical form and match the Issue, comment ID, and SHA-256 of the direct current pointer. The `(N bytes)` suffix is optional and must equal the byte length of that pointer. A second line, a malformed line, or a predecessor without a current pointer blocks before publication.

Verified nonparticipant markers, valid-looking ADC bodies, and malformed reserved sentinels are excluded from the control journal and do not invalidate the current pointer. They stay available as ordinary discussion.

The same rules apply to every Issue number. A trusted malformed pointer or an uncertain role check blocks with zero writes. A publisher with write permission cannot bypass the separate Owner approval, and a revoked publisher has no authority for a new publication.

<a id="tst-f01-099"></a>
<a id="tst-f01-099-exact-approved-historical-commit-segment-map"></a>
### 2.37 TST-F01-099 Exact approved historical commit segment map

**Setup and action:** Bind one current operation to its base, branch, and start HEAD. Change the local HEAD, the remote HEAD, the branch, and the base ancestry independently. For a main integration, also add a merge parent, a commit that is not a first-parent descendant, and a path outside the allowlist of the current marker. Add unrelated old ADCs and commit segments.

Executable tests: `tests/test_epoch_lifecycle.py`, `tests/test_phase_rework_lifecycle.py`, and `tests/test_main_integration.py`.

<a id="ora-f01-099"></a>
<a id="ora-f01-099-expected-result"></a>
#### 2.37.1 ORA-F01-099 Expected result

Only the current approved marker and the live Git identity authorize the operation. A stale or unexpected commit boundary blocks before a write. An old map of commit segments never gives authority. The checks of the merge parents, the first-parent chain, and the path allowlist belong to the main integration.

<a id="tst-f01-102"></a>
<a id="tst-f01-102-verification-phase-post-rework-label-validation"></a>
### 2.38 TST-F01-102 Verification-phase post-rework label validation

**Setup and action:** Read an epoch with a completed rework while the Issue is at each supported Phase, including `phase:verification`. Use labels with and without `kind:*` and with other labels such as `enhancement`. Then use an unknown phase, duplicate phase labels, duplicate `kind:*` labels, and a `kind:*` label that contradicts the GitHub relations. Count GitHub label writes.

<a id="ora-f01-102"></a>
<a id="ora-f01-102-expected-result"></a>
#### 2.38.1 ORA-F01-102 Expected result

Every supported Phase, including `phase:verification`, is a normal state for the reader. `kind:*` and other labels are optional. An unknown or duplicate phase label, or a duplicate or contradicting kind label, blocks. The reader writes no label.

<a id="tst-f01-103"></a>
<a id="tst-f01-103-batched-adc-journal-snapshots-and-drift-rejection"></a>
### 2.39 TST-F01-103 Batched ADC journal snapshots and drift rejection

**Setup and action:** Exercise current-only ADC verification against synthetic short and million-comment Issue histories while holding the latest pointer and current ADC constant. Assert no growth in historical ADC body reads. Inject conflicting current pointers, wrong digest or draft state and require fail-closed results without a complete-history fallback.

Verify separately that one-shot remote operation-journal duplication checks remain active: the first epoch-reset scan must stream every page (without full-history materialization), reject an old pending Intent on an earlier page and refuse a comment-count drift before the first POST. Test the bounded post-origin phase-rework lookup separately; an epoch without a prior origin must not use a recent-page-only absence check.

<a id="ora-f01-103"></a>
<a id="ora-f01-103-expected-result"></a>
#### 2.39.1 ORA-F01-103 Expected result

Current ADC reads are independent of superseded ADC-generation count. Changed current identity or draft state blocks. This does not remove the separate anti-replay checks for an operation's own Intent/Applied journal.

<a id="tst-f01-104"></a>
<a id="tst-f01-104-v3-phase-rework-preserves-v2-and-is-one-shot"></a>
### 2.40 TST-F01-104 V3 phase rework preserves V2 and is one-shot

**Setup and action:** Give an ordinary Issue at `phase:verification` an active epoch and a current ADC with one canonical `PASES_PHASE_REWORK_AUTH_V1` marker. Run `issue phase-rework`, and then retry it. Use different Issue numbers.

Before the first write, omit one of the five inputs: the plan, Verification, Acceptance, Self-Audit, and Independent Review. Use an ADC without the marker, a stale ADC, epoch, HEAD, or PR, an `attention:*` label, duplicate `kind:*` labels, and an existing User Review session. Change the Readiness result between its first and second calculation. Change the Issue body, the owner, or the comment count before the Intent.

Put more than one page of old comments before the epoch origin, remove the origin, and add a newer incomplete V3 Intent. Lose the response of the label PUT. Keep old V1 and V2 records in the history.

Executable tests: `tests/test_phase_rework_lifecycle.py` and `tests/test_p_ases_cli.py`.

<a id="ora-f01-104"></a>
<a id="ora-f01-104-expected-result"></a>
#### 2.40.1 ORA-F01-104 Expected result

One valid operation writes one V3 Intent, one complete label replacement to `phase:requirements`, and one Applied record. A retry of a complete pair is `NOOP` with zero writes. No rule depends on the Issue number, and the PR association is not an authorization.

The first application requires all five inputs. A partial set stops before a write. Readiness is calculated twice before the Intent, and both results must be the same `PASS`. It is not calculated again after the Intent.

A missing marker, a stale subject, a missing origin, or a pending Intent blocks with zero writes. The scan stops at the epoch origin and does not read the full Issue history. An ambiguous PUT is never repeated. Old V1 and V2 records stay unchanged and give no authority.

<a id="tst-f01-105"></a>
<a id="tst-f01-105-uniform-v2-and-v3-eventpublication-window"></a>
### 2.41 TST-F01-105 Uniform V2 and V3 event/publication window

**Setup and action:** Give the production timestamp reader the V2 and V3 Intent and Applied schemas. Use an event time that is 0 and 300 seconds before the GitHub publication time. Then use −1 and 301 seconds, a missing time, an offset such as `+00:00`, and a form without `T`.

Read V3 records of any Issue without a timestamp marker. Then use a current ADC whose `PASES_ISSUE71_PHASE_REWORK_TIMESTAMP_CONTINUATION_V2` marker pins the ID and digest of each record. Record which comments are read.

<a id="ora-f01-105"></a>
<a id="ora-f01-105-expected-result"></a>
#### 2.41.1 ORA-F01-105 Expected result

All four schemas accept only 0 to 300 seconds, and both limits are valid. Both times must be canonical UTC times that end in `Z`. An invalid time blocks.

The reader checks V3 records for every Issue. It accepts V2 records after the origin only when the current ADC pins their exact IDs and digests. The marker name contains an old Issue number for compatibility; the check does not use that number. A new operation writes no V2 record. Existing record bytes stay unchanged, and the check writes nothing.

<a id="tst-f01-106"></a>
<a id="tst-f01-106-continuation-phase-labels-follow-the-approved-graph"></a>
### 2.42 TST-F01-106 Continuation phase labels follow the approved graph

**Setup and action:** Start the gates of an ordinary Issue at each Phase label. Request Readiness before `phase:verification`, request a Phase transition without its predecessor evidence, and use `phase:integration`, a malformed or duplicate phase label, and a wrong branch or PR. Count GitHub writes.

<a id="ora-f01-106"></a>
<a id="ora-f01-106-expected-result"></a>
#### 2.42.1 ORA-F01-106 Expected result

The fixed Phase graph and the gate order decide the next step. An ADC marker cannot add a Phase or an edge. A label outside the graph, a missing predecessor, or a changed subject blocks without a write.

<a id="tst-f01-107"></a>
<a id="tst-f01-107-immutable-v3-origin-ancestry-and-noop-reconciliation"></a>
### 2.43 TST-F01-107 Immutable V3 origin ancestry and NOOP reconciliation

**Setup and action:** Seed the local V3 origin and workspace attachment, the origin Applied comment that they address directly, and the current Phase Intent and Applied records. Read the active epoch.

Change each referenced ID, digest, author, Issue, branch, and base independently. After the origin, add an Intent without an Applied record, a duplicate Intent or Applied record, a wrong order, a wrong epoch, and a malformed record header. Remove the origin from the newest comment pages. Change the comment count or the current ADC pointer during the read. Add an unrelated old ADC chain.

Executable tests: `tests/test_current_epoch.py` and `tests/test_phase_rework_lifecycle.py`.

<a id="ora-f01-107"></a>
<a id="ora-f01-107-expected-result"></a>
#### 2.43.1 ORA-F01-107 Expected result

Only the exact origin, its attachment, and the directly bound Intent and Applied records establish the active epoch. The state after the origin must contain no rework record or exactly one complete matching pair. An unfinished Intent, a duplicate, a wrong identity or order, a missing origin, a malformed header, or a changed comment count blocks with zero writes. The reader does not search an old ADC for the origin. A complete exact state returns `NOOP` with zero writes.

<a id="tst-f01-108"></a>
<a id="tst-f01-108-marker-derived-direct-child-continuation-boundary"></a>
### 2.44 TST-F01-108 Marker-derived direct-child continuation boundary

**Setup and action:** Use a main integration continuation marker with an exact predecessor HEAD and path allowlist. Accept a first-parent descendant whose paths are in the allowlist. Independently change the predecessor HEAD, the remote HEAD, the parent order, the path list, its count, and its digest. Add a rename or deletion, an unlisted path, and an unsorted path list. Then request receipts and gates at the new HEAD.

Executable tests: `tests/test_main_integration.py`.

<a id="ora-f01-108"></a>
<a id="ora-f01-108-expected-result"></a>
#### 2.44.1 ORA-F01-108 Expected result

Every commit follows the first-parent chain from the marked predecessor, the live PR HEAD matches, and every changed path is in the allowlist. Any other boundary blocks before evidence is written. Receipts and gates of the new HEAD run in their normal order and stop at the first missing or failed prerequisite.

<a id="tst-f01-109"></a>
<a id="tst-f01-109-versioned-generic-continuation-marker-reader"></a>
### 2.45 TST-F01-109 Versioned generic continuation-marker reader

**Setup and action:** Parse the typed markers of the current ADC for an epoch reset, a Phase rework, and a main integration. Use different repositories, Issues, epochs, PRs, HEADs, and allowlists. Use an unknown schema, noncanonical JSON, a duplicate field, a stale pointer, and a changed path.

Executable tests: `tests/test_phase_rework_lifecycle.py`, `tests/test_epoch_lifecycle.py`, and `tests/test_main_integration.py`.

<a id="ora-f01-109"></a>
<a id="ora-f01-109-expected-result"></a>
#### 2.45.1 ORA-F01-109 Expected result

The schema of the exact current marker selects its parser. An Issue number does not select it. An older marker gives no current authority. An unknown, stale, ambiguous, or mismatched marker blocks with zero writes.

<a id="tst-f01-110"></a>
<a id="tst-f01-110-command-local-adc-history-session-reuse"></a>
### 2.46 TST-F01-110 Command-local ADC history-session reuse

**Setup and action:** Call nested active-epoch, Phase evidence, PRBinding, and owner readers with one exact current approved ADC. Vary the client, repository, Issue, current pointer, and the live PR and HEAD state. Count the reads of older ADC bodies.

<a id="ora-f01-110"></a>
<a id="ora-f01-110-expected-result"></a>
#### 2.46.1 ORA-F01-110 Expected result

The readers share the current ADC only for the same client, repository, Issue, and pointer. A changed pointer ends the sharing. A cache miss in an ordinary read does not start a check of older ADC generations. Live subjects and operation journals are always read again at the write boundary.

A receipt reissue, an epoch restore, a scope record, and the reconciliation of a session before rework verify earlier ADC generations. A main integration continuation reads the direct predecessor that its marker pins.

<a id="tst-f01-111"></a>
<a id="tst-f01-111-phase-rework-history-session-write-boundaries"></a>
### 2.47 TST-F01-111 Phase-rework history-session write boundaries

**Setup and action:** Run the epoch reset and the Phase rework with a current approved marker. Force pointer drift, an ambiguous POST or PUT, a missing Applied record, and a partial local state. Count all writes, and fail the ordinary path when it verifies an older ADC.

Executable tests: `tests/test_epoch_lifecycle.py` and `tests/test_phase_rework_lifecycle.py`.

<a id="ora-f01-111"></a>
<a id="ora-f01-111-expected-result"></a>
#### 2.47.1 ORA-F01-111 Expected result

A state-changing operation validates the current ADC and subject at its write boundary, and it reads its own records back directly. Stale, ambiguous, incomplete, or conflicting evidence stops without another write. An ordinary operation does not verify older ADC bodies. [ORA-F01-110](#ora-f01-110) names operations that do.

<a id="issue-79-correction-and-delivery-test-oracles"></a>
<a id="verification-rework-and-delivery"></a>
## 3 Verification rework and delivery

<a id="tst-f79-001"></a>
<a id="tst-f79-001-dedicated-correction"></a>
### 3.1 TST-F79-001 Dedicated correction

**Setup and action:** Use `tests/test_verification_rework.py`. Run `issue verification-rework` at `phase:verification` with a failing mandatory check or an unresolved A finding. Repeat it in another Phase and with only B, C, or D findings. Count label and comment writes.

<a id="ora-f79-001"></a>
<a id="ora-f79-001-expected-result"></a>
#### 3.1.1 ORA-F79-001 Expected result

From verification with a current failing in-scope A or mandatory check and no User Review, exactly one verification-to-execution label PUT is allowed; other states or B/C/D evidence create no write. `tests/test_verification_rework.py` covers positive and wrong-phase paths.

<a id="tst-f79-002"></a>
<a id="tst-f79-002-journal-integrity-and-failure-recovery"></a>
### 3.2 TST-F79-002 Journal integrity and failure recovery

**Setup and action:** Use `tests/test_verification_rework.py`. Lose the label PUT response before and after it applies, and remove the Applied record. Edit a journal entry, hand the work over to another collaborator, and add marker comments from a third party.

<a id="ora-f79-002"></a>
<a id="ora-f79-002-expected-result"></a>
#### 3.2.1 ORA-F79-002 Expected result

The GitHub-verified owner/collaborator journal records one Intent, one label update and one Applied, retaining prior actors after a collaborator handoff and naming the successor on recovered Applied. Third-party markers are ignored; edited accepted entries block. A lost PUT response does not cause a duplicate PUT, and an after-state can finish Applied without replacing prior evidence.

<a id="tst-f79-003"></a>
<a id="tst-f79-003-exact-subject-and-no-progress"></a>
### 3.3 TST-F79-003 Exact subject and no-progress

**Setup and action:** Use `tests/test_verification_rework.py`. Vary the repository, ADC comment, Plan, evidence, and HEAD. Run three corrections, try a fourth, and retry on the same HEAD. Then push a descendant HEAD.

<a id="ora-f79-003"></a>
<a id="ora-f79-003-expected-result"></a>
#### 3.3.1 ORA-F79-003 Expected result

Foreign repository, ADC ID, noncanonical or coverage-incomplete Plan, synthetic unverifiable FAIL or old HEAD evidence cannot initiate a rework; three completed corrections exhaust the budget. Pending Intent and same-HEAD post-Applied retries block execution-to-verification; a newer descendant HEAD can proceed only after mandatory fresh gates.

<a id="tst-f79-004"></a>
<a id="tst-f79-004-optional-review-findings"></a>
### 3.4 TST-F79-004 Optional review findings

**Setup and action:** Use the Independent Review schema and Readiness tests in `tests/test_work_readiness.py`. Submit V3 findings of each severity, with and without a reason, and V1 and V2 records.

<a id="ora-f79-004"></a>
<a id="ora-f79-004-expected-result"></a>
#### 3.4.1 ORA-F79-004 Expected result

V3 D is accepted and nonblocking. With all required review units PASS and only unresolved D (or nonblocking C), a FAIL/CONCERNS verdict is rejected as inconsistent rather than blocking Readiness; PASS is accepted when each of these findings has a reason ([ORA-GRD-007](runtime-tests.md#ora-grd-007)). A/B still block and only C may declare `blocks_readiness`. V1/V2 reject D and previously persisted schemas retain their behavior.

<a id="tst-f79-005"></a>
<a id="tst-f79-005-user-review-session-protection"></a>
### 3.5 TST-F79-005 User Review session protection

**Setup and action:** Use `tests/test_verification_rework.py`. Start the rework while a User Review session exists. Add a User Review decision from an account without authority.

<a id="ora-f79-005"></a>
<a id="ora-f79-005-expected-result"></a>
#### 3.5.1 ORA-F79-005 Expected result

A started or approved session blocks verification correction before any label or journal write; later edits require an authenticated CHANGES_REQUESTED transition and all new-HEAD verification/review gates.

<a id="tst-f79-006"></a>
<a id="tst-f79-006-explicit-merge-plan-constraints"></a>
### 3.6 TST-F79-006 Explicit merge-plan constraints

**Setup and action:** Use `tests/test_issue79_generic_merge.py`. Create a merge plan for an ordinary Issue, and then change the target base, title, commits, closing metadata, HEAD, or Final Delivery. Read the PR and the Issue after the merge.

<a id="ora-f79-006"></a>
<a id="ora-f79-006-expected-result"></a>
#### 3.6.1 ORA-F79-006 Expected result

Normal PR merge plans freeze exact PR target base, merge method, complete PR commit-list digest and previously verified Final Delivery. Non-default bases, foreign close keywords in PR title/commits, extra GitHub closing targets, contradictory target cross-reference metadata and post-approval commit drift block before a merge request or merge-intent write. After a successful merge, an OPEN Issue never produces a completed MERGED status; read-only recovery becomes eligible when it is CLOSED. Base-ref/base-SHA or delivery-digest drift also blocks.

A User Review approval permits a merge only when its request named that merge ([REQ-APR-003](../specs/runtime-spec.md#req-apr-003)). Every merge keeps its own exact plan and `PR_MERGE` decision record, and any other merge also needs its own approval.

<a id="tst-f79-007"></a>
<a id="tst-f79-007-distribution-and-contract-naming"></a>
### 3.7 TST-F79-007 Distribution and contract naming

**Setup and action:** Run the documentation, traceability, and distribution checks of the repository.

<a id="ora-f79-007"></a>
<a id="ora-f79-007-expected-result"></a>
#### 3.7.1 ORA-F79-007 Expected result

Canonical specs/design/test-oracles, current approved ADC terminology, Skills and three generated package trees have no drift under the repository's documentation, traceability and distribution check commands. Historical contract markers are preserved.

<a id="issue-81-standard-host-authorization-smoke"></a>
<a id="owner-authorization-and-main-integration"></a>
## 4 Owner authorization and main integration

Specification: [REQ-OAC-001 and REQ-OAC-006](../specs/workflow-spec.md#req-oac-001). Design: [DES-OAC-001](../design/workflow-design.md#des-oac-001).

<a id="tst-oac-001"></a>
<a id="tst-oac-001-same-conversation-approval-in-standard-hosts"></a>
### 4.1 TST-OAC-001 Same-conversation approval in standard hosts

**Setup and action:** This is an observation of a real host. Complete it during Verification in each host that the contract names, and record each host separately. When the user excludes a host, record it as NOT RUN.

Start from an exact operation plan of `delivery owner-authorize-plan`. Record its repository, Issue, operation, subject, plan SHA, approval-scope SHA, and the PR and HEAD when relevant. Confirm that the host presents the complete request of the plan before it asks the owner ([REQ-APR-001](../specs/runtime-spec.md#req-apr-001)). In the same conversation, give a direct explicit approval of the displayed subject. Observe that the agent runs `delivery owner-authorize-commit` with the exact plan and subject paths.

Confirm that the host hooks recorded the presentation and the reply. Commit must stop when the reply came before the presentation ([TST-GRD-001](runtime-tests.md#tst-grd-001)). As negative controls, use an assistant continuation, an unclear instruction, a file, and an Issue comment.

Record the host, operation, plan identity, and exact command result on the Issue or PR. `tests/test_p_ases_cli.py` and `tests/test_owner_authorization.py` cover the executable boundary cases. They do not replace the host observation.

<a id="ora-oac-001"></a>
<a id="ora-oac-001-expected-result"></a>
#### 4.1.1 ORA-OAC-001 Expected result

The agent runs commit only after the owner's direct explicit approval of the complete displayed subject in the same conversation. The command uses the planned bytes and binds the record to that subject. An unclear or indirect input causes no commit.

Each host has its own result: PASS, FAIL, or NOT RUN. A mock result never gives a PASS, and NOT RUN never counts as PASS. A host that the contract requires blocks while it is NOT RUN. A host that the user excluded does not block.

An approval record proves only that the operator reported the approval. It does not independently prove the chat event or its speaker.

<a id="tst-oac-007"></a>
<a id="tst-oac-007-exact-user-review-rework-lifecycle"></a>
### 4.2 TST-OAC-007 Exact User Review rework lifecycle

**Setup and action:** Use `tests/test_user_review.py`, `tests/test_user_review_relay.py`, `tests/test_user_review_cli.py`, `tests/test_owner_authorization.py`, and `tests/test_p_ases_cli.py`. Start from an exact immutable session, a PASS Readiness, a complete feedback snapshot, an exact PR subject, and an Issue at `phase:user-review`. Include owner feedback before and after the session start, a control comment, and feedback of another person.

Create a `USER_REVIEW_REWORK` plan, present it, and approve that exact plan before one V5 `CHANGES_REQUESTED` write. Repeat without feedback after the session start, and with an existing V4 approval in the same session. Then vary the current ADC, remote HEAD, local HEAD, session, Readiness, feedback, scope, carriers, actors, comment history, pages, and unresolved threads. Count the writes.

Change only presentation data such as `avatar_url` between two reads, and then change the author ID. Remove or change the V5 event in the evaluation snapshot. Sync the exact V5 result.

<a id="ora-oac-007"></a>
<a id="ora-oac-007-expected-result"></a>
#### 4.2.1 ORA-OAC-007 Expected result

The session ADC must equal the current ADC. The session HEAD, the remote PR HEAD, and the local HEAD must be equal. Only owner feedback after the session start, or after the earlier approval, becomes a remediation target. Control comments are excluded, and a plan without a target blocks.

Only an exact V5 decision with unchanged feedback returns `CHANGES_REQUESTED` with `next_phase=execution`. It never gives an approval or merge authority. An earlier V4 approval in the same session stays unchanged as the exact predecessor of V5. The sync makes one label transition from `user-review` to `execution` and reads it back. An invalid state writes no Phase, and an ambiguous write is never repeated.

Presentation data such as `avatar_url` is not part of the identity. The verified V5 event stays in the evaluation snapshot, and only that control event is excluded from the feedback digest. A missing or changed event is rejected before a label write.

<a id="tst-f01-112"></a>
<a id="276-tst-f01-112-prbinding-v5-and-checkpoint-compatibility"></a>
<a id="tst-f01-112-prbinding-v4v6-and-checkpoint-compatibility"></a>
### 4.3 TST-F01-112 PRBinding V4–V6 and checkpoint compatibility

Requirement: [REQ-F01-180](../specs/workflow-spec.md#req-f01-180). Design: [DES-F01-110](../design/workflow-design.md#des-f01-110).

**Setup and action:** Use tests/test_checkpoint_schema.py and tests/test_main_integration.py. Load canonical PRBinding V1–V5 fixtures and compare bytes and digests, then round-trip V6 with frozen base A, effective base B, epoch digest, and exactly one main-integration proof. Mutate or omit each new proof field; compare WorkCheckpoint V3 generic artifact lists across the exact Binding and proof digests.

<a id="ora-f01-112"></a>
<a id="2761-ora-f01-112-expected-result"></a>
<a id="ora-f01-112-expected-result"></a>
#### 4.3.1 ORA-F01-112 Expected result

Legacy Binding bytes remain unchanged. V6 accepts only the exact epoch-bound effective base and one typed proof; malformed, missing, mixed Activation/main, or mismatched proof data is rejected. PRBinding V7 adds the proof of an initial base advance ([ORA-INT-001](#ora-int-001)). Checkpoint V3 references the exact evidence and Binding digests.

<a id="tst-f01-113"></a>
<a id="277-tst-f01-113-exact-current-authorization-marker"></a>
<a id="tst-f01-113-exact-current-authorization-marker"></a>
### 4.4 TST-F01-113 Exact current authorization marker

Requirement: [REQ-F01-181](../specs/workflow-spec.md#req-f01-181). Design: [DES-F01-111](../design/runtime-design.md#des-f01-111).

**Setup and action:** Use tests/test_main_integration.py with the exact current ADC and its marker. Vary marker count, JSON key order/encoding, unknown and missing fields, ADC pointer/body/SHA, Issue, repository, epoch, PR, branch, base, predecessor Binding, and marker digest.

<a id="ora-f01-113"></a>
<a id="2771-ora-f01-113-expected-result"></a>
<a id="ora-f01-113-expected-result"></a>
#### 4.4.1 ORA-F01-113 Expected result

Only one canonical marker from the directly verified current ADC with every exact authorized value passes. Historical or duplicate markers never grant current authority, and mismatches cause no write.

<a id="tst-f01-114"></a>
<a id="278-tst-f01-114-read-only-a-to-b-evidence-validation"></a>
<a id="tst-f01-114-read-only-a-to-b-evidence-validation"></a>
### 4.5 TST-F01-114 Read-only A-to-B evidence validation

Requirement: [REQ-F01-182](../specs/workflow-spec.md#req-f01-182). Design: [DES-F01-112](../design/runtime-design.md#des-f01-112).

**Setup and action:** Use tests/test_main_integration.py and tests/test_current_base_advance.py. Validate exact A→B→C proofs while direct reads of superseded ADC comment IDs are forbidden; keep historical ADC IDs/SHA-256 values and marker digests as opaque references. Vary evidence identity/digest, predecessor Binding/reference, parent order, ancestry, tree, upstream/integrated path arrays, live PR base/branch/association, current ADC pointer, and duplicate evidence. Track fake GitHub writes around every failure.

<a id="ora-f01-114"></a>
<a id="2781-ora-f01-114-expected-result"></a>
<a id="ora-f01-114-expected-result"></a>
#### 4.5.1 ORA-F01-114 Expected result

The exact historical proof validates from immutable evidence/Binding references and Git facts without directly reading or parsing superseded ADC bodies. A continuation writer also reads the one direct predecessor ADC that the current marker pins, and the source ADC of the evidence when it is different. Current writer authority remains bound to the current ADC marker. Any stale, competing, ambiguous, or malformed subject fails read-only before evidence, Binding, or checkpoint writes.

<a id="tst-f01-115"></a>
<a id="279-tst-f01-115-create-only-writer-recovery"></a>
<a id="tst-f01-115-create-only-writer-recovery"></a>
### 4.6 TST-F01-115 Create-only writer recovery

Requirement: [REQ-F01-183](../specs/workflow-spec.md#req-f01-183). Design: [DES-F01-113](../design/runtime-design.md#des-f01-113).

**Setup and action:** Use tests/test_main_integration.py to inject failure after evidence comment creation, after PRBinding V6 append, and after WorkCheckpoint V3 append. Exercise direct/list/direct readback, complete exact retry, exact partial recovery, competing comment, stale local record, and lost POST response while counting every write.

Also complete one A→B operation, advance to a current-ADC-authorized first-parent descendant within the exact allowlist, then rerun the writer and verify that it appends only a V6 Binding and checkpoint for the same evidence without posting another comment.

<a id="ora-f01-115"></a>
<a id="2791-ora-f01-115-expected-result"></a>
<a id="ora-f01-115-expected-result"></a>
#### 4.6.1 ORA-F01-115 Expected result

A complete retry is read-only. Only a confirmed exact partial result may continue with the next missing append. A validated authorized descendant may receive an append-only V6 Binding and checkpoint for the same immutable evidence, while a changed operation, effective base, evidence payload, or unauthorized descendant blocks. Ambiguous, duplicated, or changed evidence blocks and never repeats a possibly successful write.

<a id="tst-f01-116"></a>
<a id="280-tst-f01-116-effective-base-resolver-at-every-lifecycle-caller"></a>
<a id="tst-f01-116-effective-base-resolver-at-every-lifecycle-caller"></a>
### 4.7 TST-F01-116 Effective-base resolver at every lifecycle caller

Requirement: [REQ-F01-184](../specs/workflow-spec.md#req-f01-184). Design: [DES-F01-114](../design/runtime-design.md#des-f01-114).

**Setup and action:** Use tests/test_main_integration.py, tests/test_work_execution.py, tests/test_pr_ensure.py, tests/test_verification_cli.py, tests/test_work_readiness_schema.py, tests/test_final_delivery.py, and tests/test_user_review_cli.py. For each caller, vary current PR base, branch/HEAD, latest V6 proof, current ADC, and checkpoint/Binding references; verify each uses the common resolver.

For public `ensure_epoch_pull_request`, start from immutable integration evidence and a persisted V6 Binding under approved ADC X, then expose its exact approved successor ADC Y with the same operation marker at an advanced base. Exercise same HEAD and an authorized descendant HEAD; require the writer to append Y's Binding/checkpoint, retain the existing Evidence V2 without another comment or merge, and make strict history resolution pass afterward. Also verify stale/wrong current ADC and mismatched history still fail before any append.

<a id="ora-f01-116"></a>
<a id="2801-ora-f01-116-expected-result"></a>
<a id="ora-f01-116-expected-result"></a>
#### 4.7.1 ORA-F01-116 Expected result

Every caller accepts the same exact effective base and proof digest. At an advanced base, public PR ensure may defer only the latest historical Binding's current-ADC equality check to the writer; the writer must validate the current approved ADC and exact live subject before appending a successor, after which strict history resolution succeeds. Missing, stale, wrong-subject, or inconsistent proof blocks that caller before its dependent operation.

<a id="tst-f01-117"></a>
<a id="281-tst-f01-117-generic-verification-and-delivery-evidence"></a>
<a id="tst-f01-117-generic-verification-and-delivery-evidence"></a>
### 4.8 TST-F01-117 Generic Verification and delivery evidence

Requirement: [REQ-F01-185](../specs/workflow-spec.md#req-f01-185). Design: [DES-F01-115](../design/runtime-design.md#des-f01-115).

**Setup and action:** Use tests/test_checkpoint_schema.py, tests/test_verification_cli.py, tests/test_work_readiness_schema.py, and tests/test_final_delivery.py. Assert Verification and Readiness use the generic evidence digest. Assert Final Delivery V4 binds B and the exact proof digest, and re-run V1–V3 fixtures to compare their canonical serialized bytes.

<a id="ora-f01-117"></a>
<a id="2811-ora-f01-117-expected-result"></a>
<a id="ora-f01-117-expected-result"></a>
#### 4.8.1 ORA-F01-117 Expected result

Current gates include the exact main proof and effective base. Final Delivery V5 binds the proof of an initial base advance. V1–V3 Final Delivery records remain byte-compatible and Activation proof fields are not reused for main integration.

<a id="tst-f01-118"></a>
<a id="282-tst-f01-118-reject-unauthorized-forward-base-movement"></a>
<a id="tst-f01-118-reject-unauthorized-forward-base-movement"></a>
### 4.9 TST-F01-118 Reject unauthorized forward base movement

Requirement: [REQ-F01-186](../specs/workflow-spec.md#req-f01-186). Design: [DES-F01-116](../design/runtime-design.md#des-f01-116).

**Setup and action:** Use tests/test_main_integration.py and tests/test_current_base_advance.py. Accept only the approved A→B transition. Change the live base to C or provide a distinct second merge without a current marker, then test the explicitly typed next-transition path with its own exact approval fixture.

<a id="ora-f01-118"></a>
<a id="2821-ora-f01-118-expected-result"></a>
<a id="ora-f01-118-expected-result"></a>
#### 4.9.1 ORA-F01-118 Expected result

The existing A→B marker never authorizes B→C. B→C is accepted only with a distinct exact current marker and proof; all other attempts stop before writes.

<a id="tst-f01-119"></a>
<a id="283-tst-f01-119-effective-base-readback-and-activation-separation"></a>
<a id="tst-f01-119-effective-base-readback-and-activation-separation"></a>
### 4.10 TST-F01-119 Effective-base readback and Activation separation

Requirement: [REQ-F01-187](../specs/workflow-spec.md#req-f01-187). Design: [DES-F01-117](../design/runtime-design.md#des-f01-117).

**Setup and action:** Use tests/test_main_integration.py, tests/test_current_base_advance.py, and tests/test_work_execution.py. Vary PR base-ref readback, evidence history, current Binding, and HEAD ancestry. Verify the Activation-only current_base.py route and its existing evidence fixture remain unchanged.

<a id="ora-f01-119"></a>
<a id="2831-ora-f01-119-expected-result"></a>
<a id="ora-f01-119-expected-result"></a>
#### 4.10.1 ORA-F01-119 Expected result

The effective base is derived from the live PR subject and exact main-integration chain while frozen A remains unchanged. Stale ancestry or missing proof blocks. Activation behavior and schema are unchanged.

<a id="tst-f01-120"></a>
<a id="284-tst-f01-120-issue-neutral-preflight-and-zero-write-failures"></a>
<a id="tst-f01-120-issue-neutral-preflight-and-zero-write-failures"></a>
### 4.11 TST-F01-120 Issue-neutral preflight and zero-write failures

Requirement: [REQ-F01-188](../specs/workflow-spec.md#req-f01-188). Design: [DES-F01-118](../design/runtime-design.md#des-f01-118).

**Setup and action:** Use tests/test_main_integration.py and tests/test_pr_ensure.py. Run the same operation through generic Issue numbers. Vary repository, PR, branch, base, parent order, tree, path set, prior Binding, duplicate proof, dirty worktree, and active User Review; count comment, Binding, and checkpoint writes.

<a id="ora-f01-120"></a>
<a id="2841-ora-f01-120-expected-result"></a>
<a id="ora-f01-120-expected-result"></a>
#### 4.11.1 ORA-F01-120 Expected result

No Issue number is specially authorized. Every invalid or ambiguous subject blocks before the first write. The exact active generic subject proceeds through the common implementation.

<a id="tst-f01-121"></a>
<a id="285-tst-f01-121-exact-path-allowlist-and-final-diff-counts"></a>
<a id="tst-f01-121-marker-derived-path-allowlist-and-final-diff-arrays"></a>
### 4.12 TST-F01-121 Marker-derived path allowlist and final diff arrays

Requirement: [REQ-F01-189](../specs/workflow-spec.md#req-f01-189). Design: [DES-F01-119](../design/runtime-design.md#des-f01-119).

**Setup and action:** Parse the current marker's exact path allowlist and compare Git name-status lists against it. Verify sorted-unique paths and recomputed digests for each current and final base-to-PR diff against the count/digest values in that marker, without embedding fixed counts in runtime or test logic. Run the distribution builder in check mode after generated mirrors are produced.

<a id="ora-f01-121"></a>
<a id="2851-ora-f01-121-expected-result"></a>
<a id="ora-f01-121-expected-result"></a>
#### 4.12.1 ORA-F01-121 Expected result

Every changed path is inside the exact current ADC allowlist. The path arrays and digests are recomputed from current marker and Git facts and match its expected final arrays; implementation and tests do not hard-code those counts. A renamed or deleted path outside policy and any outside-allowlist change blocks before delivery.

<a id="tst-f01-122"></a>
<a id="286-tst-f01-122-exact-head-gate-order-through-pending-user-review"></a>
<a id="tst-f01-122-exact-head-gate-order-through-pending-user-review"></a>
### 4.13 TST-F01-122 Exact-head gate order through pending User Review

Requirement: [REQ-F01-190](../specs/workflow-spec.md#req-f01-190). Design: [DES-F01-120](../design/runtime-design.md#des-f01-120).

**Setup and action:** Use the current approved ADC, epoch, PR HEAD, fresh Verification, Acceptance, Self-Audit, independent review, and Readiness. Reject old HEAD evidence. Start User Review only after all current-head gates pass and inspect the new session and Issue phase.

<a id="ora-f01-122"></a>
<a id="2861-ora-f01-122-expected-result"></a>
<a id="ora-f01-122-expected-result"></a>
#### 4.13.1 ORA-F01-122 Expected result

All successful gate subjects identify one current ADC, epoch, and exact PR HEAD. User Review starts PENDING only after Readiness and independent review pass; it does not imply approval or merge.

<a id="tst-f01-123"></a>
<a id="tst-f01-123-read-only-generic-recovery-planning"></a>
### 4.14 TST-F01-123 Read-only generic Recovery planning

Requirement: [REQ-F01-191](../specs/workflow-spec.md#req-f01-191). Design: [DES-F01-121](../design/runtime-design.md#des-f01-121).

**Setup and action:** Use `tests/test_owner_recovery.py` and the `recovery plan` CLI route. Supply a live single/child Issue and same-repository open non-draft PR with a deferred-close association. Include unavailable optional facts and failing/missing normal quality gates. Inspect the canonical plan for exact available repository/Issue/PR/branch/HEAD/base/epoch/Phase/labels/ADC facts, blockers, path scope, target, expiry, use count, prohibited operations, and `NOT_RUN` quality state. Count GitHub writes and inspect whether any Verification/Acceptance/Review/Readiness evaluator was called.

No test map target covers a live plan. For a manual check, run one read-only plan against the exact current Issue/PR/HEAD with a target Phase different from the live Issue phase. Capture its canonical JSON, check the listed live facts and `NOT_RUN` state, then confirm that Issue labels, PR HEAD, and GitHub comments did not change.

<a id="ora-f01-123"></a>
<a id="ora-f01-123-expected-result"></a>
#### 4.14.1 ORA-F01-123 Expected result

Planning performs zero GitHub writes and does not call quality evaluators. Available identities and blockers are captured exactly, unavailable facts are explicit, paths are canonical, and an unstable target cannot produce a usable write plan.

<a id="tst-f01-124"></a>
<a id="tst-f01-124-exact-recovery-approval-and-drift-rejection"></a>
### 4.15 TST-F01-124 Exact Recovery approval and drift rejection

Requirement: [REQ-F01-192](../specs/workflow-spec.md#req-f01-192). Design: [DES-F01-122](../design/runtime-design.md#des-f01-122).

**Setup and action:** Use `tests/test_owner_recovery.py`, `tests/test_owner_authorization.py`, and `tests/test_owner_consent.py`. Apply plans with missing, indirect, stale, wrong-subject, wrong-scope, expired, or wrong-actor Owner Decisions. Then change each live Issue/PR/ADC/epoch/branch/HEAD/base/Phase/label field and the target phase/path scope before applying an otherwise exact plan.

Include a malformed current ADC pointer or mismatched referenced ADC body: planning must record ADC/epoch as unavailable without writes, and an otherwise exact Recovery apply must fail at current-epoch readback before Recovery Intent, label PUT, or Applied. This Recovery path does not repair the ADC; do not simulate a successful apply. Count every POST and label PUT.

<a id="ora-f01-124"></a>
<a id="ora-f01-124-expected-result"></a>
#### 4.15.1 ORA-F01-124 Expected result

Only the exact direct V4 decision for the canonical plan and unchanged live subject reaches its one authorized operation. Every mismatch blocks before comments or label changes; no plan authorizes a prohibited operation or GitHub permission bypass.

<a id="tst-f01-125"></a>
<a id="tst-f01-125-at-most-once-recovery-journal-and-resume"></a>
### 4.16 TST-F01-125 At-most-once Recovery journal and resume

Requirement: [REQ-F01-193](../specs/workflow-spec.md#req-f01-193). Design: [DES-F01-123](../design/runtime-design.md#des-f01-123).

**Setup and action:** Use `tests/test_owner_recovery.py` with exact Intent/Applied fixtures and local attempt state. Cover a successful operation, exact completed retry, Intent-only resume, label-after partial resume through real `apply_recovery` and `read_current_epoch` FakeGitHub reads, lost response before/after persistence for each POST/PUT, duplicate or conflicting records, changed operation plan, and retry after each durable attempted-stage marker. Hold one operation lock and attempt a second same-operation lock; count remote calls on all runs.

Run the state-writing cases on Windows as well as POSIX to exercise platform-specific durable replacement.

<a id="ora-f01-125"></a>
<a id="ora-f01-125-expected-result"></a>
#### 4.16.1 ORA-F01-125 Expected result

One exact operation creates at most one Intent, one label PUT, and one Applied. A same-operation concurrent caller fails before GitHub writes. Exact completed state is read-only NOOP. A proven partial state advances only the missing step, and the new Applied is accepted by the ordinary current-epoch reader as the active root. Ambiguous or previously attempted writes are never repeated; duplicate/conflicting history blocks.

<a id="tst-f01-126"></a>
<a id="tst-f01-126-recovery-root-and-quality-gate-separation"></a>
### 4.17 TST-F01-126 Recovery root and quality-gate separation

Requirement: [REQ-F01-194](../specs/workflow-spec.md#req-f01-194), [REQ-F01-195](../specs/workflow-spec.md#req-f01-195), and [REQ-F01-196](../specs/workflow-spec.md#req-f01-196). Design: [DES-F01-124](../design/runtime-design.md#des-f01-124).

**Setup and action:** Use `tests/test_current_epoch.py`, `tests/test_owner_recovery.py`, and `tests/test_p_ases_cli.py`. Read a verified Recovery root as the active Phase generation while preserving epoch origin, historical Binding, old receipts, and predecessor records. Vary missing/mismatched Intent/Applied, old epoch, wrong current ADC, deferred-close association, missing Binding, Phase re-entry, and prohibited merge/Ruleset/Admin/Activation/close operations. Inspect emitted results and assert no normal Phase receipt or quality PASS is created.

<a id="ora-f01-126"></a>
<a id="ora-f01-126-expected-result"></a>
#### 4.17.1 ORA-F01-126 Expected result

Only an exact Recovery Applied pair rooted in the active epoch selects the new start; unmatched or ambiguous records block. Recovery status remains `RECOVERY_AUTHORIZED`/`NOT_RUN`, historical records stay immutable, and no normal receipt or quality gate is reported PASS.

<a id="tst-f01-129"></a>
<a id="tst-f01-129-ordinary-issue-adc-predecessor-repair"></a>
### 4.18 TST-F01-129 Ordinary-Issue ADC predecessor repair

Requirement: [REQ-F01-197](../specs/workflow-spec.md#req-f01-197). Design: [DES-F01-127](../design/runtime-design.md#des-f01-127).

**Setup and action:** Use `tests/test_adc_intake.py`, `tests/test_owner_authorization.py`, and `tests/test_p_ases_cli.py`. Exercise body-mismatch and missing-comment repair of ordinary Issues through inspection, canonical plan generation, exact observation revalidation, and publication. Reject bootstrap Issues, #57/#63, multiple/contradicting kind labels, undecided kinds, unhealthy pointer records, duplicate/competing comments, incomplete snapshots, wrong owners, and observation/candidate/plan/scope drift.

Count comment POSTs and label writes for every failure and require zero.

<a id="ora-f01-129"></a>
<a id="ora-f01-129-expected-result"></a>
#### 4.18.1 ORA-F01-129 Expected result

Only an exact repair observation for a live canonical ordinary Issue can enter the exact Owner Decision and append-only ADC writer. All valid ordinary Issues use the same route, and every excluded or changed subject blocks before writes.

<a id="tst-f01-130"></a>
<a id="tst-f01-130-historical-and-current-integration-scope"></a>
### 4.19 TST-F01-130 Historical and current integration scope

Requirement: [REQ-F01-198](../specs/workflow-spec.md#req-f01-198). Design: [DES-F01-128](../design/runtime-design.md#des-f01-128).

**Setup and action:** Use `tests/test_main_integration.py`, `tests/test_checkpoint_schema.py`, and the current continuation fixtures. Read the historical AUTH_V3 marker and Evidence V2 unchanged, then validate the canonical continuation marker and operation ID, the exact ADC path allowlist, owner-authored direct predecessor ADC bytes, live Issue/PR/base/branch/epoch/HEAD, and V6 predecessor Binding. Exercise a successful continuation and exact partial resume, checking that the only writes are the current PRBinding V6 successor and Checkpoint V3.

Reject malformed or duplicate markers, a changed predecessor or evidence pin, observed-head/path drift, any changed path outside the ADC allowlist, a delete/rename, a non-first-parent descendant, or an altered Issue/PR association before writes.

<a id="ora-f01-130"></a>
<a id="ora-f01-130-expected-result"></a>
#### 4.19.1 ORA-F01-130 Expected result

Historical bytes and their path scope remain unchanged. The marker of the current ADC gives the path count and digest. A continuation is accepted only for that exact scope and the live subject. It reuses the existing Evidence V2, and appends the current Binding and Checkpoint without a new merge, evidence comment, Phase, or Issue write.

<a id="tst-f01-131"></a>
<a id="tst-f01-131-direct-predecessor-pins-and-canonical-recovery"></a>
### 4.20 TST-F01-131 Direct-predecessor pins and canonical Recovery

Requirement: [REQ-F01-199](../specs/workflow-spec.md#req-f01-199). Design: [DES-F01-129](../design/runtime-design.md#des-f01-129).

**Setup and action:** Use `tests/test_current_epoch.py`, `tests/test_owner_recovery.py`, and `tests/test_p_ases_cli.py`. When a new ADC carries the timestamp-continuation marker, compare its four record references and policy byte for byte with the marker of the direct predecessor. Exercise the generic Recovery plan/apply path with a separate exact OWNER_RECOVERY decision and inspect the journal/root without promoting its result to a Phase receipt or quality PASS.

<a id="ora-f01-131"></a>
<a id="ora-f01-131-expected-result"></a>
#### 4.20.1 ORA-F01-131 Expected result

Only exact direct-predecessor pins are inherited, historical records and the epoch remain immutable, and Recovery uses the normal authorization boundary. No stale ADC chain is read and no ordinary Phase or quality gate is reported as passed by Recovery.
<a id="issue-85-cumulative-base-advance-tests"></a>
<a id="cumulative-base-advance-continuation"></a>
## 5 Cumulative Base Advance continuation

<a id="tst-int-001"></a>
<a id="tst-int-001-successive-adc-and-head-edges"></a>
### 5.1 TST-INT-001 Successive ADC and HEAD edges

Requirement: [REQ-INT-001](../specs/runtime-spec.md#req-int-001). Design: [DES-INT-001](../design/runtime-design.md#des-int-001).

For initial PR creation after base advance, test exact live refs, frozen-base ancestry, lost create responses, immutable proof across HEAD/ADC successors, and rejection of divergent or subsequently changed bases. An initial observation must never be treated as merged-base evidence.

**Setup and action:** Use tests/test_main_integration.py, tests/test_current_base_advance.py, tests/test_checkpoint_schema.py, and tests/test_work_execution.py. With real temporary Git commits and a fake GitHub boundary, create two or more successive approved ADC generations and PR HEADs. Bind each continuation to its direct predecessor while keeping the original Evidence V2 bytes and creator-ADC identity fixed. Exercise the full chain, exact partial resume, and current effective-base resolver.

Mutate one ADC body, predecessor Binding, Evidence bytes, base edge, branch, path set, commit ancestry, or current HEAD. Also exercise the self-host repair path with a deliberately failing gate implementation and verify that the repaired gate cannot attest its own change.

<a id="ora-int-001"></a>
<a id="ora-int-001-historical-evidence-remains-immutable"></a>
#### 5.1.1 ORA-INT-001 Historical Evidence remains immutable

Each valid continuation appends only its exact current proof and Binding/Checkpoint edge. Historical evidence bytes and their original ADC provenance are identical before and after. Wrong, stale, issue-routed, or non-descendant subjects block without writes; no Issue-number-specific continuation route exists.

For an active execution epoch without a legacy Binding, verify Phase Decision and scope-record digests against the authenticated epoch. Reject changed identity, ADC, branch, or digest, and reject an invalid epoch even if a legacy Binding is present.
