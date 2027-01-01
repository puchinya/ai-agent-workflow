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
  - [2.30 TST-F01-038 Missing Binding provenance and historical V2 migration](#230-tst-f01-038-missing-binding-provenance-and-historical-v2-migration)
    - [2.30.1 ORA-F01-038 Expected result](#2301-ora-f01-038-expected-result)
  - [2.31 TST-F01-039 Exact V2 authorization marker](#231-tst-f01-039-exact-v2-authorization-marker)
    - [2.31.1 ORA-F01-039 Expected result](#2311-ora-f01-039-expected-result)
  - [2.32 TST-F01-040 Append-only V2 journal and attachment](#232-tst-f01-040-append-only-v2-journal-and-attachment)
    - [2.32.1 ORA-F01-040 Expected result](#2321-ora-f01-040-expected-result)
  - [2.33 TST-F01-041 One-shot V2 label transition](#233-tst-f01-041-one-shot-v2-label-transition)
    - [2.33.1 ORA-F01-041 Expected result](#2331-ora-f01-041-expected-result)
  - [2.34 TST-F01-042 Current-epoch reader isolation](#234-tst-f01-042-current-epoch-reader-isolation)
    - [2.34.1 ORA-F01-042 Expected result](#2341-ora-f01-042-expected-result)
  - [2.35 TST-F01-043 Local eligibility parity](#235-tst-f01-043-local-eligibility-parity)
    - [2.35.1 ORA-F01-043 Expected result](#2351-ora-f01-043-expected-result)
  - [2.36 TST-F01-044 Isolated device authentication and Admin reads](#236-tst-f01-044-isolated-device-authentication-and-admin-reads)
    - [2.36.1 ORA-F01-044 Expected result](#2361-ora-f01-044-expected-result)
  - [2.37 TST-F01-045 Separate Ruleset and PR merge approvals](#237-tst-f01-045-separate-ruleset-and-pr-merge-approvals)
    - [2.37.1 ORA-F01-045 Expected result](#2371-ora-f01-045-expected-result)
  - [2.38 TST-F01-046 Cross-Issue and V1 compatibility](#238-tst-f01-046-cross-issue-and-v1-compatibility)
    - [2.38.1 ORA-F01-046 Expected result](#2381-ora-f01-046-expected-result)
  - [2.39 TST-F01-047 Retired predecessor V1 migration](#239-tst-f01-047-retired-predecessor-v1-migration)
    - [2.39.1 ORA-F01-047 Expected result](#2391-ora-f01-047-expected-result)
  - [2.40 TST-F01-048 Marker identity and one-use enforcement](#240-tst-f01-048-marker-identity-and-one-use-enforcement)
    - [2.40.1 ORA-F01-048 Expected result](#2401-ora-f01-048-expected-result)
  - [2.41 TST-F01-049 V2 journal cross-link validation](#241-tst-f01-049-v2-journal-cross-link-validation)
    - [2.41.1 ORA-F01-049 Expected result](#2411-ora-f01-049-expected-result)
  - [2.42 TST-F01-050 Interrupted migration recovery](#242-tst-f01-050-interrupted-migration-recovery)
    - [2.42.1 ORA-F01-050 Expected result](#2421-ora-f01-050-expected-result)
  - [2.43 TST-F01-051 Fresh Phase sequence on the epoch](#243-tst-f01-051-fresh-phase-sequence-on-the-epoch)
    - [2.43.1 ORA-F01-051 Expected result](#2431-ora-f01-051-expected-result)
  - [2.44 TST-F01-052 Activation V2 reuse and operation boundary](#244-tst-f01-052-activation-v2-reuse-and-operation-boundary)
    - [2.44.1 ORA-F01-052 Expected result](#2441-ora-f01-052-expected-result)
  - [2.45 TST-F01-053 Synchronized authored and generated artifacts](#245-tst-f01-053-synchronized-authored-and-generated-artifacts)
    - [2.45.1 ORA-F01-053 Expected result](#2451-ora-f01-053-expected-result)
  - [2.46 TST-F01-054 Blocked-path zero-write matrix](#246-tst-f01-054-blocked-path-zero-write-matrix)
    - [2.46.1 ORA-F01-054 Expected result](#2461-ora-f01-054-expected-result)
  - [2.47 TST-F01-067 Epoch-3 predecessor preservation](#247-tst-f01-067-epoch-3-predecessor-preservation)
    - [2.47.1 ORA-F01-067 Expected result](#2471-ora-f01-067-expected-result)
  - [2.48 TST-F01-068 Canonical successor artifact impact](#248-tst-f01-068-canonical-successor-artifact-impact)
    - [2.48.1 ORA-F01-068 Expected result](#2481-ora-f01-068-expected-result)
  - [2.49 TST-F01-069 Frozen migration preflight](#249-tst-f01-069-frozen-migration-preflight)
    - [2.49.1 ORA-F01-069 Expected result](#2491-ora-f01-069-expected-result)
  - [2.50 TST-F01-070 Typed epoch-3 authorization](#250-tst-f01-070-typed-epoch-3-authorization)
    - [2.50.1 ORA-F01-070 Expected result](#2501-ora-f01-070-expected-result)
  - [2.51 TST-F01-071 One-shot migration and read-only recovery](#251-tst-f01-071-one-shot-migration-and-read-only-recovery)
    - [2.51.1 ORA-F01-071 Expected result](#2511-ora-f01-071-expected-result)
  - [2.52 TST-F01-072 Fresh Phase evidence sequence](#252-tst-f01-072-fresh-phase-evidence-sequence)
    - [2.52.1 ORA-F01-072 Expected result](#2521-ora-f01-072-expected-result)
  - [2.53 TST-F01-073 Readiness identity evidence paths](#253-tst-f01-073-readiness-identity-evidence-paths)
    - [2.53.1 ORA-F01-073 Expected result](#2531-ora-f01-073-expected-result)
  - [2.54 TST-F01-074 PR #74 supersession ordering](#254-tst-f01-074-pr-74-supersession-ordering)
    - [2.54.1 ORA-F01-074 Expected result](#2541-ora-f01-074-expected-result)
  - [2.55 TST-F01-075 Separate Activation operation gates](#255-tst-f01-075-separate-activation-operation-gates)
    - [2.55.1 ORA-F01-075 Expected result](#2551-ora-f01-075-expected-result)
  - [2.56 TST-F01-090 Successor ADC bootstrap and Phase rework](#256-tst-f01-090-successor-adc-bootstrap-and-phase-rework)
    - [2.56.1 ORA-F01-090 Expected result](#2561-ora-f01-090-expected-result)
  - [2.57 TST-F01-091 Pending phase-rework Recovery](#257-tst-f01-091-pending-phase-rework-recovery)
    - [2.57.1 ORA-F01-091 Expected result](#2571-ora-f01-091-expected-result)
  - [2.58 TST-F01-092 Applied timestamp reconciliation](#258-tst-f01-092-applied-timestamp-reconciliation)
    - [2.58.1 ORA-F01-092 Expected result](#2581-ora-f01-092-expected-result)
  - [2.59 TST-F01-093 Exact continuation ADC and commit lineage](#259-tst-f01-093-exact-continuation-adc-and-commit-lineage)
    - [2.59.1 ORA-F01-093 Expected result](#2591-ora-f01-093-expected-result)
  - [2.60 TST-F01-094 Execution-receipt reader continuation and transition record](#260-tst-f01-094-execution-receipt-reader-continuation-and-transition-record)
    - [2.60.1 ORA-F01-094 Expected result](#2601-ora-f01-094-expected-result)
  - [2.61 TST-F01-095 Markdown predecessor reader and exact successor chain](#261-tst-f01-095-markdown-predecessor-reader-and-exact-successor-chain)
    - [2.61.1 ORA-F01-095 Expected result](#2611-ora-f01-095-expected-result)
  - [2.62 TST-F01-096 Approved history reader and bounded continuation](#262-tst-f01-096-approved-history-reader-and-bounded-continuation)
    - [2.62.1 ORA-F01-096 Expected result](#2621-ora-f01-096-expected-result)
  - [2.63 TST-F01-097 Combined Phase continuation and pending User Review](#263-tst-f01-097-combined-phase-continuation-and-pending-user-review)
    - [2.63.1 ORA-F01-097 Expected result](#2631-ora-f01-097-expected-result)
  - [2.64 TST-F01-098 Current ADC pointer and direct predecessor validation](#264-tst-f01-098-current-adc-pointer-and-direct-predecessor-validation)
    - [2.64.1 ORA-F01-098 Expected result](#2641-ora-f01-098-expected-result)
  - [2.65 TST-F01-099 Exact approved historical commit segment map](#265-tst-f01-099-exact-approved-historical-commit-segment-map)
    - [2.65.1 ORA-F01-099 Expected result](#2651-ora-f01-099-expected-result)
  - [2.66 TST-F01-102 Verification-phase post-rework label validation](#266-tst-f01-102-verification-phase-post-rework-label-validation)
    - [2.66.1 ORA-F01-102 Expected result](#2661-ora-f01-102-expected-result)
  - [2.67 TST-F01-103 Batched ADC journal snapshots and drift rejection](#267-tst-f01-103-batched-adc-journal-snapshots-and-drift-rejection)
    - [2.67.1 ORA-F01-103 Expected result](#2671-ora-f01-103-expected-result)
  - [2.68 TST-F01-104 V3 phase rework preserves V2 and is one-shot](#268-tst-f01-104-v3-phase-rework-preserves-v2-and-is-one-shot)
    - [2.68.1 ORA-F01-104 Expected result](#2681-ora-f01-104-expected-result)
  - [2.69 TST-F01-105 Uniform V2 and V3 event/publication window](#269-tst-f01-105-uniform-v2-and-v3-eventpublication-window)
    - [2.69.1 ORA-F01-105 Expected result](#2691-ora-f01-105-expected-result)
  - [2.70 TST-F01-106 Continuation phase labels follow the approved graph](#270-tst-f01-106-continuation-phase-labels-follow-the-approved-graph)
    - [2.70.1 ORA-F01-106 Expected result](#2701-ora-f01-106-expected-result)
  - [2.71 TST-F01-107 Immutable V3 origin ancestry and NOOP reconciliation](#271-tst-f01-107-immutable-v3-origin-ancestry-and-noop-reconciliation)
    - [2.71.1 ORA-F01-107 Expected result](#2711-ora-f01-107-expected-result)
  - [2.72 TST-F01-108 Marker-derived direct-child continuation boundary](#272-tst-f01-108-marker-derived-direct-child-continuation-boundary)
    - [2.72.1 ORA-F01-108 Expected result](#2721-ora-f01-108-expected-result)
  - [2.73 TST-F01-109 Versioned generic continuation-marker reader](#273-tst-f01-109-versioned-generic-continuation-marker-reader)
    - [2.73.1 ORA-F01-109 Expected result](#2731-ora-f01-109-expected-result)
  - [2.74 TST-F01-110 Command-local ADC history-session reuse](#274-tst-f01-110-command-local-adc-history-session-reuse)
    - [2.74.1 ORA-F01-110 Expected result](#2741-ora-f01-110-expected-result)
  - [2.75 TST-F01-111 Phase-rework history-session write boundaries](#275-tst-f01-111-phase-rework-history-session-write-boundaries)
    - [2.75.1 ORA-F01-111 Expected result](#2751-ora-f01-111-expected-result)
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
  - [4.6 2.76 TST-F01-112 PRBinding V4–V6 and checkpoint compatibility](#46-276-tst-f01-112-prbinding-v4v6-and-checkpoint-compatibility)
    - [4.6.1 2.76.1 ORA-F01-112 Expected result](#461-2761-ora-f01-112-expected-result)
  - [4.7 2.77 TST-F01-113 Exact current authorization marker](#47-277-tst-f01-113-exact-current-authorization-marker)
    - [4.7.1 2.77.1 ORA-F01-113 Expected result](#471-2771-ora-f01-113-expected-result)
  - [4.8 2.78 TST-F01-114 Read-only A-to-B evidence validation](#48-278-tst-f01-114-read-only-a-to-b-evidence-validation)
    - [4.8.1 2.78.1 ORA-F01-114 Expected result](#481-2781-ora-f01-114-expected-result)
  - [4.9 2.79 TST-F01-115 Create-only writer recovery](#49-279-tst-f01-115-create-only-writer-recovery)
    - [4.9.1 2.79.1 ORA-F01-115 Expected result](#491-2791-ora-f01-115-expected-result)
  - [4.10 2.80 TST-F01-116 Effective-base resolver at every lifecycle caller](#410-280-tst-f01-116-effective-base-resolver-at-every-lifecycle-caller)
    - [4.10.1 2.80.1 ORA-F01-116 Expected result](#4101-2801-ora-f01-116-expected-result)
  - [4.11 2.81 TST-F01-117 Generic Verification and delivery evidence](#411-281-tst-f01-117-generic-verification-and-delivery-evidence)
    - [4.11.1 2.81.1 ORA-F01-117 Expected result](#4111-2811-ora-f01-117-expected-result)
  - [4.12 2.82 TST-F01-118 Reject unauthorized forward base movement](#412-282-tst-f01-118-reject-unauthorized-forward-base-movement)
    - [4.12.1 2.82.1 ORA-F01-118 Expected result](#4121-2821-ora-f01-118-expected-result)
  - [4.13 2.83 TST-F01-119 Effective-base readback and Activation separation](#413-283-tst-f01-119-effective-base-readback-and-activation-separation)
    - [4.13.1 2.83.1 ORA-F01-119 Expected result](#4131-2831-ora-f01-119-expected-result)
  - [4.14 2.84 TST-F01-120 Issue-neutral preflight and zero-write failures](#414-284-tst-f01-120-issue-neutral-preflight-and-zero-write-failures)
    - [4.14.1 2.84.1 ORA-F01-120 Expected result](#4141-2841-ora-f01-120-expected-result)
  - [4.15 2.85 TST-F01-121 Marker-derived path allowlist and final diff arrays](#415-285-tst-f01-121-marker-derived-path-allowlist-and-final-diff-arrays)
    - [4.15.1 2.85.1 ORA-F01-121 Expected result](#4151-2851-ora-f01-121-expected-result)
  - [4.16 2.86 TST-F01-122 Exact-head gate order through pending User Review](#416-286-tst-f01-122-exact-head-gate-order-through-pending-user-review)
    - [4.16.1 2.86.1 ORA-F01-122 Expected result](#4161-2861-ora-f01-122-expected-result)
  - [4.17 TST-F01-123 Read-only generic Recovery planning](#417-tst-f01-123-read-only-generic-recovery-planning)
    - [4.17.1 ORA-F01-123 Expected result](#4171-ora-f01-123-expected-result)
  - [4.18 TST-F01-124 Exact Recovery approval and drift rejection](#418-tst-f01-124-exact-recovery-approval-and-drift-rejection)
    - [4.18.1 ORA-F01-124 Expected result](#4181-ora-f01-124-expected-result)
  - [4.19 TST-F01-125 At-most-once Recovery journal and resume](#419-tst-f01-125-at-most-once-recovery-journal-and-resume)
    - [4.19.1 ORA-F01-125 Expected result](#4191-ora-f01-125-expected-result)
  - [4.20 TST-F01-126 Recovery root and quality-gate separation](#420-tst-f01-126-recovery-root-and-quality-gate-separation)
    - [4.20.1 ORA-F01-126 Expected result](#4201-ora-f01-126-expected-result)
  - [4.21 TST-F01-129 Ordinary-Issue ADC predecessor repair](#421-tst-f01-129-ordinary-issue-adc-predecessor-repair)
    - [4.21.1 ORA-F01-129 Expected result](#4211-ora-f01-129-expected-result)
  - [4.22 TST-F01-130 Historical and current integration scope](#422-tst-f01-130-historical-and-current-integration-scope)
    - [4.22.1 ORA-F01-130 Expected result](#4221-ora-f01-130-expected-result)
  - [4.23 TST-F01-131 Direct-predecessor pins and canonical Recovery](#423-tst-f01-131-direct-predecessor-pins-and-canonical-recovery)
    - [4.23.1 ORA-F01-131 Expected result](#4231-ora-f01-131-expected-result)
- [5 Issue #85 cumulative Base Advance continuation](#5-issue-85-cumulative-base-advance-continuation)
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
- [TST-F01-018](#tst-f01-018) — 2.28 TST-F01-018 Exact Phase evidence recovery
- [ORA-F01-018](#ora-f01-018) — 2.28.1 ORA-F01-018 Expected result
- [TST-F01-031](#tst-f01-031) — 2.29 TST-F01-031 Generic ADC-authorized Phase restart
- [ORA-F01-031](#ora-f01-031) — 2.29.1 ORA-F01-031 Expected result
- [TST-F01-038](#tst-f01-038) — 2.30 TST-F01-038 Missing Binding provenance and historical V2 migration
- [ORA-F01-038](#ora-f01-038) — 2.30.1 ORA-F01-038 Expected result
- [TST-F01-039](#tst-f01-039) — 2.31 TST-F01-039 Exact V2 authorization marker
- [ORA-F01-039](#ora-f01-039) — 2.31.1 ORA-F01-039 Expected result
- [TST-F01-040](#tst-f01-040) — 2.32 TST-F01-040 Append-only V2 journal and attachment
- [ORA-F01-040](#ora-f01-040) — 2.32.1 ORA-F01-040 Expected result
- [TST-F01-041](#tst-f01-041) — 2.33 TST-F01-041 One-shot V2 label transition
- [ORA-F01-041](#ora-f01-041) — 2.33.1 ORA-F01-041 Expected result
- [TST-F01-042](#tst-f01-042) — 2.34 TST-F01-042 Current-epoch reader isolation
- [ORA-F01-042](#ora-f01-042) — 2.34.1 ORA-F01-042 Expected result
- [TST-F01-043](#tst-f01-043) — 2.35 TST-F01-043 Local eligibility parity
- [ORA-F01-043](#ora-f01-043) — 2.35.1 ORA-F01-043 Expected result
- [TST-F01-044](#tst-f01-044) — 2.36 TST-F01-044 Isolated device authentication and Admin reads
- [ORA-F01-044](#ora-f01-044) — 2.36.1 ORA-F01-044 Expected result
- [TST-F01-045](#tst-f01-045) — 2.37 TST-F01-045 Separate Ruleset and PR merge approvals
- [ORA-F01-045](#ora-f01-045) — 2.37.1 ORA-F01-045 Expected result
- [TST-F01-046](#tst-f01-046) — 2.38 TST-F01-046 Cross-Issue and V1 compatibility
- [ORA-F01-046](#ora-f01-046) — 2.38.1 ORA-F01-046 Expected result
- [TST-F01-047](#tst-f01-047) — 2.39 TST-F01-047 Retired predecessor V1 migration
- [ORA-F01-047](#ora-f01-047) — 2.39.1 ORA-F01-047 Expected result
- [TST-F01-048](#tst-f01-048) — 2.40 TST-F01-048 Marker identity and one-use enforcement
- [ORA-F01-048](#ora-f01-048) — 2.40.1 ORA-F01-048 Expected result
- [TST-F01-049](#tst-f01-049) — 2.41 TST-F01-049 V2 journal cross-link validation
- [ORA-F01-049](#ora-f01-049) — 2.41.1 ORA-F01-049 Expected result
- [TST-F01-050](#tst-f01-050) — 2.42 TST-F01-050 Interrupted migration recovery
- [ORA-F01-050](#ora-f01-050) — 2.42.1 ORA-F01-050 Expected result
- [TST-F01-051](#tst-f01-051) — 2.43 TST-F01-051 Fresh Phase sequence on the epoch
- [ORA-F01-051](#ora-f01-051) — 2.43.1 ORA-F01-051 Expected result
- [TST-F01-052](#tst-f01-052) — 2.44 TST-F01-052 Activation V2 reuse and operation boundary
- [ORA-F01-052](#ora-f01-052) — 2.44.1 ORA-F01-052 Expected result
- [TST-F01-053](#tst-f01-053) — 2.45 TST-F01-053 Synchronized authored and generated artifacts
- [ORA-F01-053](#ora-f01-053) — 2.45.1 ORA-F01-053 Expected result
- [TST-F01-054](#tst-f01-054) — 2.46 TST-F01-054 Blocked-path zero-write matrix
- [ORA-F01-054](#ora-f01-054) — 2.46.1 ORA-F01-054 Expected result
- [TST-F01-067](#tst-f01-067) — 2.47 TST-F01-067 Epoch-3 predecessor preservation
- [ORA-F01-067](#ora-f01-067) — 2.47.1 ORA-F01-067 Expected result
- [TST-F01-068](#tst-f01-068) — 2.48 TST-F01-068 Canonical successor artifact impact
- [ORA-F01-068](#ora-f01-068) — 2.48.1 ORA-F01-068 Expected result
- [TST-F01-069](#tst-f01-069) — 2.49 TST-F01-069 Frozen migration preflight
- [ORA-F01-069](#ora-f01-069) — 2.49.1 ORA-F01-069 Expected result
- [TST-F01-070](#tst-f01-070) — 2.50 TST-F01-070 Typed epoch-3 authorization
- [ORA-F01-070](#ora-f01-070) — 2.50.1 ORA-F01-070 Expected result
- [TST-F01-071](#tst-f01-071) — 2.51 TST-F01-071 One-shot migration and read-only recovery
- [ORA-F01-071](#ora-f01-071) — 2.51.1 ORA-F01-071 Expected result
- [TST-F01-072](#tst-f01-072) — 2.52 TST-F01-072 Fresh Phase evidence sequence
- [ORA-F01-072](#ora-f01-072) — 2.52.1 ORA-F01-072 Expected result
- [TST-F01-073](#tst-f01-073) — 2.53 TST-F01-073 Readiness identity evidence paths
- [ORA-F01-073](#ora-f01-073) — 2.53.1 ORA-F01-073 Expected result
- [TST-F01-074](#tst-f01-074) — 2.54 TST-F01-074 PR #74 supersession ordering
- [ORA-F01-074](#ora-f01-074) — 2.54.1 ORA-F01-074 Expected result
- [TST-F01-075](#tst-f01-075) — 2.55 TST-F01-075 Separate Activation operation gates
- [ORA-F01-075](#ora-f01-075) — 2.55.1 ORA-F01-075 Expected result
- [TST-F01-090](#tst-f01-090) — 2.56 TST-F01-090 Successor ADC bootstrap and Phase rework
- [ORA-F01-090](#ora-f01-090) — 2.56.1 ORA-F01-090 Expected result
- [TST-F01-091](#tst-f01-091) — 2.57 TST-F01-091 Pending phase-rework Recovery
- [ORA-F01-091](#ora-f01-091) — 2.57.1 ORA-F01-091 Expected result
- [TST-F01-092](#tst-f01-092) — 2.58 TST-F01-092 Applied timestamp reconciliation
- [ORA-F01-092](#ora-f01-092) — 2.58.1 ORA-F01-092 Expected result
- [TST-F01-093](#tst-f01-093) — 2.59 TST-F01-093 Exact continuation ADC and commit lineage
- [ORA-F01-093](#ora-f01-093) — 2.59.1 ORA-F01-093 Expected result
- [TST-F01-094](#tst-f01-094) — 2.60 TST-F01-094 Execution-receipt reader continuation and transition record
- [ORA-F01-094](#ora-f01-094) — 2.60.1 ORA-F01-094 Expected result
- [TST-F01-095](#tst-f01-095) — 2.61 TST-F01-095 Markdown predecessor reader and exact successor chain
- [ORA-F01-095](#ora-f01-095) — 2.61.1 ORA-F01-095 Expected result
- [TST-F01-096](#tst-f01-096) — 2.62 TST-F01-096 Approved history reader and bounded continuation
- [ORA-F01-096](#ora-f01-096) — 2.62.1 ORA-F01-096 Expected result
- [TST-F01-097](#tst-f01-097) — 2.63 TST-F01-097 Combined Phase continuation and pending User Review
- [ORA-F01-097](#ora-f01-097) — 2.63.1 ORA-F01-097 Expected result
- [TST-F01-098](#tst-f01-098) — 2.64 TST-F01-098 Current ADC pointer and direct predecessor validation
- [ORA-F01-098](#ora-f01-098) — 2.64.1 ORA-F01-098 Expected result
- [TST-F01-099](#tst-f01-099) — 2.65 TST-F01-099 Exact approved historical commit segment map
- [ORA-F01-099](#ora-f01-099) — 2.65.1 ORA-F01-099 Expected result
- [TST-F01-102](#tst-f01-102) — 2.66 TST-F01-102 Verification-phase post-rework label validation
- [ORA-F01-102](#ora-f01-102) — 2.66.1 ORA-F01-102 Expected result
- [TST-F01-103](#tst-f01-103) — 2.67 TST-F01-103 Batched ADC journal snapshots and drift rejection
- [ORA-F01-103](#ora-f01-103) — 2.67.1 ORA-F01-103 Expected result
- [TST-F01-104](#tst-f01-104) — 2.68 TST-F01-104 V3 phase rework preserves V2 and is one-shot
- [ORA-F01-104](#ora-f01-104) — 2.68.1 ORA-F01-104 Expected result
- [TST-F01-105](#tst-f01-105) — 2.69 TST-F01-105 Uniform V2 and V3 event/publication window
- [ORA-F01-105](#ora-f01-105) — 2.69.1 ORA-F01-105 Expected result
- [TST-F01-106](#tst-f01-106) — 2.70 TST-F01-106 Continuation phase labels follow the approved graph
- [ORA-F01-106](#ora-f01-106) — 2.70.1 ORA-F01-106 Expected result
- [TST-F01-107](#tst-f01-107) — 2.71 TST-F01-107 Immutable V3 origin ancestry and NOOP reconciliation
- [ORA-F01-107](#ora-f01-107) — 2.71.1 ORA-F01-107 Expected result
- [TST-F01-108](#tst-f01-108) — 2.72 TST-F01-108 Marker-derived direct-child continuation boundary
- [ORA-F01-108](#ora-f01-108) — 2.72.1 ORA-F01-108 Expected result
- [TST-F01-109](#tst-f01-109) — 2.73 TST-F01-109 Versioned generic continuation-marker reader
- [ORA-F01-109](#ora-f01-109) — 2.73.1 ORA-F01-109 Expected result
- [TST-F01-110](#tst-f01-110) — 2.74 TST-F01-110 Command-local ADC history-session reuse
- [ORA-F01-110](#ora-f01-110) — 2.74.1 ORA-F01-110 Expected result
- [TST-F01-111](#tst-f01-111) — 2.75 TST-F01-111 Phase-rework history-session write boundaries
- [ORA-F01-111](#ora-f01-111) — 2.75.1 ORA-F01-111 Expected result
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
- [TST-F01-112](#tst-f01-112) — 4.6 2.76 TST-F01-112 PRBinding V4–V6 and checkpoint compatibility
- [ORA-F01-112](#ora-f01-112) — 4.6.1 2.76.1 ORA-F01-112 Expected result
- [TST-F01-113](#tst-f01-113) — 4.7 2.77 TST-F01-113 Exact current authorization marker
- [ORA-F01-113](#ora-f01-113) — 4.7.1 2.77.1 ORA-F01-113 Expected result
- [TST-F01-114](#tst-f01-114) — 4.8 2.78 TST-F01-114 Read-only A-to-B evidence validation
- [ORA-F01-114](#ora-f01-114) — 4.8.1 2.78.1 ORA-F01-114 Expected result
- [TST-F01-115](#tst-f01-115) — 4.9 2.79 TST-F01-115 Create-only writer recovery
- [ORA-F01-115](#ora-f01-115) — 4.9.1 2.79.1 ORA-F01-115 Expected result
- [TST-F01-116](#tst-f01-116) — 4.10 2.80 TST-F01-116 Effective-base resolver at every lifecycle caller
- [ORA-F01-116](#ora-f01-116) — 4.10.1 2.80.1 ORA-F01-116 Expected result
- [TST-F01-117](#tst-f01-117) — 4.11 2.81 TST-F01-117 Generic Verification and delivery evidence
- [ORA-F01-117](#ora-f01-117) — 4.11.1 2.81.1 ORA-F01-117 Expected result
- [TST-F01-118](#tst-f01-118) — 4.12 2.82 TST-F01-118 Reject unauthorized forward base movement
- [ORA-F01-118](#ora-f01-118) — 4.12.1 2.82.1 ORA-F01-118 Expected result
- [TST-F01-119](#tst-f01-119) — 4.13 2.83 TST-F01-119 Effective-base readback and Activation separation
- [ORA-F01-119](#ora-f01-119) — 4.13.1 2.83.1 ORA-F01-119 Expected result
- [TST-F01-120](#tst-f01-120) — 4.14 2.84 TST-F01-120 Issue-neutral preflight and zero-write failures
- [ORA-F01-120](#ora-f01-120) — 4.14.1 2.84.1 ORA-F01-120 Expected result
- [TST-F01-121](#tst-f01-121) — 4.15 2.85 TST-F01-121 Marker-derived path allowlist and final diff arrays
- [ORA-F01-121](#ora-f01-121) — 4.15.1 2.85.1 ORA-F01-121 Expected result
- [TST-F01-122](#tst-f01-122) — 4.16 2.86 TST-F01-122 Exact-head gate order through pending User Review
- [ORA-F01-122](#ora-f01-122) — 4.16.1 2.86.1 ORA-F01-122 Expected result
- [TST-F01-123](#tst-f01-123) — 4.17 TST-F01-123 Read-only generic Recovery planning
- [ORA-F01-123](#ora-f01-123) — 4.17.1 ORA-F01-123 Expected result
- [TST-F01-124](#tst-f01-124) — 4.18 TST-F01-124 Exact Recovery approval and drift rejection
- [ORA-F01-124](#ora-f01-124) — 4.18.1 ORA-F01-124 Expected result
- [TST-F01-125](#tst-f01-125) — 4.19 TST-F01-125 At-most-once Recovery journal and resume
- [ORA-F01-125](#ora-f01-125) — 4.19.1 ORA-F01-125 Expected result
- [TST-F01-126](#tst-f01-126) — 4.20 TST-F01-126 Recovery root and quality-gate separation
- [ORA-F01-126](#ora-f01-126) — 4.20.1 ORA-F01-126 Expected result
- [TST-F01-129](#tst-f01-129) — 4.21 TST-F01-129 Ordinary-Issue ADC predecessor repair
- [ORA-F01-129](#ora-f01-129) — 4.21.1 ORA-F01-129 Expected result
- [TST-F01-130](#tst-f01-130) — 4.22 TST-F01-130 Historical and current integration scope
- [ORA-F01-130](#ora-f01-130) — 4.22.1 ORA-F01-130 Expected result
- [TST-F01-131](#tst-f01-131) — 4.23 TST-F01-131 Direct-predecessor pins and canonical Recovery
- [ORA-F01-131](#ora-f01-131) — 4.23.1 ORA-F01-131 Expected result
- [TST-INT-001](#tst-int-001) — 5.1 TST-INT-001 Successive ADC and HEAD edges
- [ORA-INT-001](#ora-int-001) — 5.1.1 ORA-INT-001 Historical Evidence remains immutable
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

**Setup and action:** Exercise all four GitHub feedback surfaces, repeated/edited/deleted events, direct host approval, a quoted message, an attachment, and an unverified CLI JSON event. For PR conversation and diff comments, test the exact two-line `P-ASES-DECISION: CHANGES_REQUESTED` plus `P-ASES-HEAD: <SHA-40>` body, current versus stale HEAD, inline `commit_id` match, authorized versus unrelated human, bot, quote, malformed syntax, and ordinary natural-language requests. For a public PR, add external accounts with `read`, `triage`, or no permission and valid-looking two-line decisions or unresolved questions/threads; vary `author_association` independently from live repository permission and fail the permission API. Compare their handling with a verified write-capable participant.

<a id="ora-ur-002"></a>
<a id="ora-ur-002-expected-result"></a>
#### 2.2.1 ORA-UR-002 Expected result

Only a current authorized human's exact, unquoted, whole-body decision on the current HEAD returns the same Issue/PR to execution. Inline `commit_id` must match. Bot, unauthorized, stale, quoted, malformed, and natural-language comments do not trigger the transition. Verified nonparticipant comments and threads are visible nonblocking discussion: they neither transition the workflow nor create required P-ASES feedback blockers, even when their syntax imitates a control record. Trusted-participant questions and threads remain subject to normal review completeness checks. An unknown permission read blocks acceptance of the affected control input with zero state changes, rather than granting authority based on `author_association`. Host events require verified current-user provenance; questions and unresolved threads do not approve.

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

**Historical setup and action (before the one-time exception close):** Preserve the ordinary `Closes #41` path: after GitHub auto-closes the Issue, Final Delivery reports finalized without sending another close write. Exercise the former Issue #63 order: implementation, successor ADC publication and current-generation Phase receipts, then fresh PR #64 CI, Independent Review, User Review, ordinary Final Delivery, and exact-HEAD `PR_MERGE`. Before merge, prove ordinary Final Delivery never calls Ruleset inventory or effective-policy APIs, including when those APIs return 403 or are unavailable. Require exact P-ASES evidence and `PASES_FINAL_DELIVERY_V3` for `solo_owner`; keep V1/V2 result hashes unchanged and exercise valid and malformed V1/V2/V3 shapes through `_owner_merge_gate`. Do not create, verify, or require a Ruleset before #64 merge. Require exactly one standalone `Refs #63`. The shared detector recognizes case-insensitive `close`/`closes`/`closed`, `fix`/`fixes`/`fixed`, and `resolve`/`resolves`/`resolved`, with optional colons and both `#N` and `OWNER/REPO#N`; repository-qualified references compare owner/repository case-insensitively, so another repository's same-number Issue is not classified as this Issue. Inject `Fixes: #63`, `Closes: #63`, `Resolves puchinya/ai-agent-workflow#63` in PR title/body, every commit message, and planned merge title/message, plus a foreign-repository `...#63` case, duplicate/wrong `Refs`, PR number other than 64, non-empty GitHub `closingIssuesReferences`, an auto-closing Issue cross-reference, and incomplete GraphQL pagination; every unsafe or incomplete case must block before merge with zero merge requests. Confirm the keyword tests block even when `closingIssuesReferences` is empty. Verify that `Refs #63` alone remains safe and the exact safe merge request and current Issue metadata are re-read immediately before merge. The merged PR and actual merge commit readback must use the same closing-reference detector. After merge, verify Issue #63 is still OPEN and return `MERGED_AWAITING_ISSUE_COMPLETION`. Only then complete Activation V2 and separately review/merge its Setup PR. Require the V2 record ID/`created_at`, current owned Ruleset and effective policy to read back from a clean default worktree, with Activation `created_at` later than #64 merge. Finalize #63 with one durable close intent, one Issue PATCH, and direct/list/direct OPEN→CLOSED readback. Test no V2 record, V1-only history, wrong/older effective time, policy drift/403, closed Issue without matching intent, lost close response, and an existing intent while Issue remains OPEN; none may cause a second PATCH or reopen. Keep #60/PR #62 and old #57/#63 evidence unchanged.

<a id="ora-f01-013"></a>
#### 2.19.1 ORA-F01-013 Expected result

Ordinary PRs retain standalone `Closes #N` and GitHub auto-close. ADC formalization and its current-generation Phase receipts precede PR #64 merge. Activation `ACTIVE` is not a #64 merge prerequisite; the pre-merge gate requires its exact-HEAD CI, independent review, User Review, ordinary Ruleset-independent Final Delivery, and distinct `PR_MERGE`. The solo-owner Final Delivery V3 binds actual P-ASES evidence and does not read or require managed/effective Ruleset policy; native GitHub branch/merge constraints are enforced by GitHub when the merge is requested. Only PR #64 uses `Refs #63`; its body, every commit message, planned merge message, GitHub closing-Issue references and Issue cross-reference metadata must prove that merge cannot close #63. The historical pre-exception fixture leaves Issue #63 OPEN after merge. Later, the one-time exception closed #63 without normal P-ASES Final Delivery PASS; Ruleset/Activation V2 work moved to #71. Post-merge Activation in that earlier route reached `ACTIVE` only after its separate Setup PR merge, V2 record comment ID/`created_at`, Ruleset ID and effective policy all read back from the current clean default worktree. Only a V2 effective time later than the #64 merge permits the one-shot durable Issue close; every missing, stale, ambiguous or failed proof leaves #63 OPEN and never repeats an ambiguous PATCH.

Retain the existing Activation-owned base-transition regression as a separate compatibility test: construct A, one profile-only setup commit, exact merge B, and a PR HEAD with B integrated. Verify `pr ensure` appends a V2 PRBinding while original ExecutionBinding and V1 PRBinding bytes stay unchanged. Reject ordinary main drift, intervening/extra commits, wrong Setup PR ID or merge SHA, profile mismatch, changed code patch, wrong target identity and absent/tampered evidence. Final Delivery re-reads the typed evidence. This path does not advance PR #64 in the new Issue #63 order because its Activation is post-merge.

<a id="tst-f01-014"></a>
<a id="220-tst-f01-014-activation-admin-session-and-approval-separation"></a>
### 2.20 TST-F01-014 Activation admin session and approval separation

**Setup and action:** Run each of the two explicit Admin commands with default `--auth-mode isolated-gh-device`. Fake success, failure, and interruption of the exact `gh auth login --hostname github.com --web --git-protocol https --insecure-storage` call; verify a local interactive confirmation, private mode-0700 `GH_CONFIG_DIR`, ambient token stripping, parent `gh` config preservation, owner identity readback, and cleanup. Verify PAT and all other auth modes block before login/client creation. Exercise correct and incorrect owner/repository identity, admin permission, legacy protection, Ruleset inventory, and effective branch-rule responses; include 401/403/429/5xx, malformed data, incomplete pages, and complete/incomplete 404 readbacks. Exercise a clean plan, blocked plan, exact and missing Issue #57 plan approvals, plan drift, and separate command invocations. Interrupt apply after POST or PUT and retry with the same plan and approval. Record prompts, output, plan-file creation, API method sequence, and Issue #57 history before and after. Cloud/hosted/CI/SSH/remote/noninteractive/unconfirmed contexts must stop before Admin reads or writes; no credential fallback is permitted.

<a id="ora-f01-014"></a>
<a id="2201-ora-f01-014-expected-result"></a>
#### 2.20.1 ORA-F01-014 Expected result

Only the two explicit commands accept Admin authentication, and only through the isolated browser-device route in the owner-confirmed local interactive session. The private config has mode 0700, no inherited token variables, and does not change normal `gh` config. PAT, App, Network-secret, ordinary credentials, SDK, direct REST, and alternate writers are rejected. Unavailable local confirmation/device login, identity/admin mismatch, 401/403/429/5xx, malformed or incomplete readback, blocked plan, absent exact approval, or plan drift produces no Ruleset write; a plan file is created only for a blocker-free canonical plan. A valid apply reaches at most the existing single POST or PUT path after exact Issue #57 approval. Interruption recovery performs reads only and does not issue a second write. Device config cleanup does not revoke the GitHub OAuth grant; same-OS-user subprocesses are not a strong sandbox. Authentication, plan approval, User Review, Final Delivery, and merge authorization remain distinct.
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

**Setup and action:** Use a current exact PR HEAD, approved ADC/Implementation Contract, complete checklist, full source diff, and test evidence. Exercise the host-native subagent workflow and verify: (1) one dedicated child is spawned and joined without another user confirmation, in a context distinct from implementation; (2) the child reads the exact repository/Issue/PR/HEAD, full Contract, checklist, diff, and tests, then authors a V2 raw result; (3) `review_units` contains every exact ADC requirement and Reviewer Checklist ID once, with PASS/FAIL and evidence references; missing, duplicate, unknown, or failed units block; (4) the parent preserves the raw artifact and does not edit its findings, units, verdict, context ID, or provenance; (5) missing `spawn_session_id`, `reviewer_id`, or `implementation_binding_id` produces `PASES_INDEPENDENT_REVIEW_V3` with `LIMITED` confidence, records exactly which IDs are missing, and does not block a valid complete review; (6) all three present and matching IDs produce `HIGH` confidence; (7) unresolved A/B and reviewer-designated blocking C findings block, while a nonblocking C is recorded with a reason ([ORA-GRD-007](runtime-tests.md#ora-grd-007)) without converting C into an implementer A finding; (8) an available mismatching implementation binding, an available implementation-context spawn/reviewer identity, missing child result, or failed/unknown spawn/join blocks; (9) after child PASS, current Phase, Binding, Verification, Acceptance, Self-Audit, and Required CI are read while the Issue remains in `execution`; every finding that the work can fix is fixed at a new HEAD, which the same child reviews; (10) only after all are current and PASS does the host advance to `verification`, run `delivery readiness`, and automatically invoke `user-review start` exactly once; (11) readiness cannot pass in an earlier phase, and recomputation in `user-review` requires the existing immutable session with the same subject and Readiness SHA; (12) session interruption, `PENDING`, back-edge rejection, no automatic approval, ChatGPT as the selected User Review method, and existing history/PR #64 `Refs #63`/Required CI behavior retain their existing gates.

<a id="ora-ur-007"></a>
<a id="ora-ur-007-expected-result"></a>
#### 2.22.1 ORA-UR-007 Expected result

Only a host-created and host-joined dedicated child can supply Independent Review. It authors the raw exact-subject result after reading the whole Contract, checklist, diff, and tests; the parent ingests that result unchanged. The V2 context carries evidence-backed `review_units` for every required ADC and checklist ID, while the persisted V3 record carries those results and typed blocking-C decisions. The host must actually spawn and join the child, but unavailable host identifiers do not mean the review was skipped. `PASES_INDEPENDENT_REVIEW_V3` records `HIGH` when all spawn/session, reviewer, and implementation-binding identifiers are present and match; otherwise it records `LIMITED` and the missing IDs. Missing IDs alone do not block a valid complete child review or Readiness. A missing result, failed/unknown spawn or join, known implementation-context identity, stale or malformed evidence, available mismatching binding, incomplete unit coverage, unresolved blocking finding, or non-PASS result still blocks. Context ID inequality alone is not host authenticity proof. The host keeps the Issue in `execution` while it completes current Verification, Acceptance, Self-Audit, and a current Independent Review. Only their exact-subject PASS set permits the normal transition to `verification`, then Review Readiness, then one automatic User Review start. Runtime Readiness cannot PASS before verification; during user-review it can only reproduce the exact Readiness SHA already bound by the immutable session. A valid start creates one session before feedback collection. If the process stops after session creation but before phase transition, sync resumes that same session without changing `started_at`, writes/reads the full snapshot, and completes/readbacks `phase:user-review`. Wrong phase, missing/mismatched session, or changed subject blocks without overwriting session/snapshot data. `PENDING` with exit code 2 is normal waiting only after the session, full snapshot, and user-review phase all read back; it is not an approval. Every review finding that the work can fix is fixed in execution at a new HEAD, which the same child reviews. Once phase is verification, a backward execution transition returns `BLOCKED_PHASE_REWORK_DECISION_REQUIRED`. ChatGPT's selected User Review code-review method is not duplicated and does not replace the explicit User Review decision. Existing history, V3 evidence, `Refs #63`, and Required CI behavior remains unchanged.

<a id="tst-ur-008"></a>
<a id="tst-ur-008-independent-review-blockers-and-host-provenance"></a>
### 2.23 TST-UR-008 Independent Review blockers and host provenance

**Setup and action:** Against the host workflow, inject: (1) an unresolved A or B finding, a reviewer-designated blocking C finding, or a failed checklist item; (2) a child reviewed on an older HEAD followed by a new commit; (3) spawn unavailable, spawn/join failure, timeout, or unknown completion; (4) a genuine joined child result with each host identifier absent in turn, then all identifiers present and matching; (5) an available implementation-binding mismatch, an implementation-context reviewer identity, malformed identity, or malformed child artifact; (6) an attempted second prompt to the implementation agent, human fallback, or User Review substitution; (7) repeated retry on the same HEAD without progress; (8) an active adapter unable to spawn/join a native child; (9) absent/stale Phase, Binding, Verification, Acceptance, Self-Audit, or Required CI evidence; (10) a missing Binding file with no independently authenticated original tuple, including attempted `work recover`; (11) Readiness invoked in requirements/specification/design/ready/execution; (12) wrong-phase User Review start, missing/stale session or Readiness subject, interrupted session recovery, and a verification-to-execution back edge. Extend this with Issue #79 cases: a V3 D finding with a reason is nonblocking (and cannot set `blocks_readiness`), whereas unresolved A/B or blocking C remain blocking; a documented failing mandatory Verification or unresolved A finding at the current HEAD permits one dedicated `verification-rework` Intent/label update/Applied. Inject an edited, orphaned, stale-HEAD or duplicate journal, wrong ADC/PR/Binding, missing current Phase receipt, an existing User Review session, 3 completed corrections, an unchanged HEAD after correction, lost label PUT before and after application, and a disputed GitHub response; verify exact 0/1 write counts and no old-HEAD PASS reuse. Observe review/readiness results, confidence and missing-ID reporting, User Review writes, Issue label updates, exit codes, and all host claims.

<a id="ora-ur-008"></a>
<a id="ora-ur-008-expected-result"></a>
#### 2.23.1 ORA-UR-008 Expected result

Missing host IDs by themselves do not block when a dedicated child was actually spawned and joined and its exact-subject result is valid. Such a result is stored as `PASES_INDEPENDENT_REVIEW_V3` with `LIMITED` confidence and explicit missing-ID fields; complete matching IDs yield `HIGH`. A missing child result, unavailable native spawn/join, failed or unknown completion, malformed/stale evidence, incomplete review-unit set, known implementation-context identity, available mismatching binding, unresolved blocking finding, or failed checklist still prevents Readiness PASS and User Review start. A single/child Readiness result can PASS only in `verification`, or in `user-review` when the immutable session binds the same exact subject and Readiness SHA. A new session or feedback snapshot is never written in a wrong phase; a missing or stale session in `user-review` blocks. Interruption recovery reuses the same session timestamp and performs normal phase readback. `PENDING` remains exit code 2 and is reported as waiting only after the session, full feedback snapshot, and `phase:user-review` are verified. Verification has no implicit backward edge in `advance`. The explicit, bounded `issue verification-rework` uses exact committed Phase/ADC/Binding/PR/HEAD and a verified failing evidence item; the two journal records and one label PUT are append-only and readback-checked. It permits at most three completed cycles per ADC generation, blocks without progress/after User Review starts, and requires a new descendant HEAD with fresh evidence before returning to verification. A failed/unknown PUT is never retried blindly; an after-state read can recover Applied with no second PUT. D remains nonblocking by its severity, a new `PASS` record needs a reason for it ([ORA-GRD-007](runtime-tests.md#ora-grd-007)), and legacy V1/V2 review evidence bytes are unchanged. The same child reviews a HEAD that changed during execution ([ORA-GRD-008](runtime-tests.md#ora-grd-008)); same-HEAD retries require progress. Existing V1/V2 review bytes and digest validation remain unchanged; V3 confidence does not claim host authentication. No final User Review approval is fabricated.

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

When `--kind` is omitted, the native relations of the GitHub Issue control the User Review kind. Both `single` and `child` start as PENDING with exit code 2, create the exact session and feedback evidence, and update the actual phase label once; sync reuses the session and performs zero further label PUTs. An explicit mismatched `--kind`, an unknown kind value, or malformed/duplicate GitHub kind labels block before session, snapshot, result, or label writes. The verified Issue kind is passed to the phase-transition validator. Parent Issues remain outside ordinary User Review.

<a id="tst-f01-016"></a>
### 2.26 TST-F01-016 One-time adopted execution and ordered handoff

**Setup and action:** Begin from the approved Issue #63 ADC/Phase V2 state with missing historical local binding and open PR #64. Exercise the PR #64 bootstrap implementation before adoption without emitting ordinary Phase or delivery PASS evidence; push the completed bootstrap and require every configured CI check plus metadata check on the exact final HEAD. Generate and display the full immutable adoption plan, then record a separate exact-plan/HEAD V3 Owner decision before applying. Inject stale HEAD/base/branch/ADC/Phase/CI, another PR or repository, foreign fetch/push remote, old approval, invalid chat source, non-owner GitHub actor, duplicate or edited Intent/Applied, lost response, and partial local writes. After adoption, run current generation Phase receipts and the normal verification→fresh Independent Review→Readiness→User Review handoff. Keep Ruleset, Activation, User Review decision, and PR #64 merge separate.

<a id="ora-f01-016"></a>
#### 2.26.1 ORA-F01-016 Expected result

Only the pinned Issue #63 / PR #64 candidate can be adopted, and only after final exact-HEAD CI and a separate exact-scope authenticated owner decision. The route appends one immutable prospective epoch with `historical_binding_provenance=UNVERIFIED`; it does not invent an original V1 binding. Before adoption, ordinary Phase/QA/review/readiness PASS is impossible. Afterwards, every normal Phase, Verification, Acceptance, Self-Audit, fresh Independent Review, Readiness, User Review, Ruleset, Activation, and merge gate remains in force. A lost or interrupted write is reconciled by readback without replay, and old ADC/Phase/Binding/PRBinding evidence remains unchanged.

<a id="tst-f01-017"></a>
### 2.27 TST-F01-017 Adopted epoch forward ADC generation

**Sealed Issue #63 V1 adoption compatibility fixture; this closed Issue route is historical and must not be repeated.** **Setup and action:** Start from the already adopted #63/#64 epoch and its exact original local/remote adoption records. Add at least two valid approved successor ADCs with the exact seven committed Artifact Impact paths. Verify the original epoch ADC, adoption approval, Intent/Applied, and first PRBinding bytes before and after. Exercise candidate-without-V2, complete V2-but-unrefreshed, refresh, retry, partial PRBinding/checkpoint persistence, and tampering of the owner record, attachment, current pointer, V2 pair, PR author, Issue, PR head, branch/base, ADC generation chain, PRBinding version, and checkpoint. Validate each historical PRBinding ADC edge against the complete current forward chain while requiring new appends to bind its latest pointer. Count label writes, PRBinding creates, checkpoint creates, and adoption journal writes. Then evaluate Phase evidence and Readiness on the current generation; verify current subject ADC is taken from the newest PRBinding while the returned adopted identity still carries the original ADC. Include an ordinary V1 binding and an unrelated Issue as compatibility controls.

<a id="ora-f01-017"></a>
#### 2.27.1 ORA-F01-017 Expected result

The existing adoption remains immutable and is never repeated. The successor ADC is usable only when its complete approved forward chain and exact new-generation V2 Intent/Applied pair are valid. Historical PRBinding ADC edges may end at an intermediate generation only when each exact edge is contained in that complete current approved chain; a new PRBinding append must end at the current pointer. Prior to refresh, ordinary gates fail closed; the dedicated #63 refresh appends exactly one same-adoption-ID PRBinding V3 and a V2 checkpoint at the clean exact PR HEAD. Exact repeat is a zero-write NOOP, while interruption after the binding append resumes only the missing checkpoint. Any failed preflight causes zero PRBinding/checkpoint writes; tampered history or competing identities blocks without repair. Phase evidence, Verification and Readiness use the new ADC generation through the current PRBinding, and prior V1/adoption/Phase history remains byte-identical. No other Issue, generic adoption, Owner approval, Ruleset, Activation, User Review decision, or merge behavior is expanded.

<a id="tst-f01-018"></a>
### 2.28 TST-F01-018 Exact Phase evidence recovery

**Historical compatibility fixture only; the dedicated #63 writer is retired and must not be run.** Use the then-current Issue #63 ADC/Phase records and exercise only the two V3 recovery edges documented in retired REQ-F01-018. Verify each Intent/Applied payload binds its predecessor/successor ADC IDs and SHA values, immediately preceding Applied ID/digest, Issue body digest, complete sorted labels, phases, operation, and authenticated executor. For the first edge, begin at `phase:execution` and observe exactly one label PUT to `phase:requirements`; for the second, begin at `phase:requirements` and observe zero label PUTs. Then verify the current approved ADC generation uses ordinary V2. Inject an out-of-scope edge, wrong order, skipped/missing predecessor, incomplete prior V3 pair, stale ADC pointer, changed body/labels, duplicate/edit/delete, wrong actor, incomplete pagination, and response loss after each append/label mutation. Retry exact completed and interrupted operations and count writes.

<a id="ora-f01-018"></a>
#### 2.28.1 ORA-F01-018 Expected result

**Historical expected result only; no current route may execute these #63 edges.** The old implementation accepted only the two recorded edges. The first recorded `execution -> requirements` and updates the label at most once; recovery after a lost response reads the full Issue state and never repeats an applied PUT. The second records `requirements -> requirements` with identical complete labels and zero label writes. Both V3 Applied records link to the immediately preceding Applied payload, and a later current ADC generation records with V2. Exact retry is read-only. Any edge/order/history/actor/Issue mismatch, incomplete read, changed label/body state, duplicate, edit, or deletion blocks without broadening recovery or rewriting history. Existing V1/V2 bytes remain unchanged; Phase recovery needs no additional Owner approval.

<a id="tst-f01-031"></a>
### 2.29 TST-F01-031 Generic ADC-authorized Phase restart

**Setup and action:** Exercise the generic ordinary Phase restart module and CLI with `kind:single` and `kind:child` fixtures. Accept exactly one canonical authorization marker outside fences. Reject missing, duplicate, fenced-only, noncanonical JSON, extra/missing fields, wrong schema/target/phases/count, malformed or overlong reason, stale/draft ADC pointer, wrong Issue/repository, closed Issue/PR, wrong/multiple kind or phase labels, stale/missing/mismatched Binding, and incomplete current operation history. A closed Issue #63 fixture fails through the ordinary closed-Issue preflight; the generic route has no Issue-number-specific branch. Assert zero remote writes for every failed preflight. For the valid subject, assert Intent POST/readback, one exact complete-label PUT, Applied POST/readback, full direct/list/direct comparisons, and a new active Phase generation bound to the current ADC and Binding. Exercise actual `PhaseDecision.body()` V1/V2 comments, predecessor ID/body digest, orphan V2, duplicate subjects, edited timestamps, incomplete pagination, and author/URL mismatch through the history reader. Edited restart Intent/Applied candidates with separated comment hyphens and V1/V2 Decision candidates with leading whitespace must remain in history and block replay/generation reads without another POST/PUT; ordinary prose mentioning a marker away from the header must not become a candidate. Mutate/delete a candidate between initial enumeration and direct/list/direct verification; current-generation lookup must block. Also test an empty initial candidate set followed by a newly visible Intent or orphan V2: it must perform the verification read and block the changed history; a stable empty history returns the ordinary generation without writes. With no restart record, canonical or malformed orphan V2 and malformed V1 candidates block, while valid V1-only history remains compatible. Verify a V2 decision chain against the same ADC artifact allowlist, authorized skip reasons, historical regular Git blobs/SHA-256 values, and READY traceability checks; nonexistent artifacts, wrong hashes, unauthorized skips, and unrelated authors block without writes. Cover `requirements -> design -> ready` with skipped specification, direct `requirements -> ready` with skipped specification and design, and an unrelated row with a missing test source; valid receipts must replay as NOOP after loading relevant skipped targets from their receipt commit and must not fetch unrelated sources. A tampered or absent linked skipped target blocks. A genuine verified chain allows only the exact corresponding later label state; rollback to execution or unrelated labels blocks without writes, while verified READY evidence permits a later execution label. Inject races after preflight and after Intent, a lost label PUT response before and after server application, an Applied POST loss, and concurrent Intent publication; verify read-only recovery, an incomplete Intent from a superseded ADC blocking later generations, and never more than one confirmed label write. Preserve prior ADC, Binding, Phase, Gate, and Activation snapshots byte-for-byte. Assert V1 phase-decision bytes remain unchanged and every post-restart receipt uses V2 with the current Applied comment ID/body digest; old V1 decisions cannot satisfy the new generation. The Issue #63-specific `phase_rebaseline.py` writer remains retired; sealed V1 adoption compatibility and historical records are preserved.

<a id="ora-f01-031"></a>
#### 2.29.1 ORA-F01-031 Expected result

Only a current approved ADC with one exact canonical typed authorization permits an eligible ordinary Issue's `execution -> requirements` restart. Valid execution appends one Intent/Applied pair, updates the complete label set at most once, and establishes the current ADC/Binding/Applied phase generation. Exact completed replay is read-only only for the exact recorded labels or a fully verified same-generation forward chain; each receipt must pass historical artifact allowlist, authorized skip reason, regular blob digest, and READY traceability checks, with an immutable carrier authored by the authenticated User. Replay hydrates relevant linked skipped specification/design targets from the receipt commit and loads test sources only from current requirement rows; missing/tampered targets block and unrelated missing sources are ignored. Rollback and unrelated label edits block. Malformed edited restart or Phase Decision marker candidates also block instead of disappearing from history. A later Phase Decision supersedes an older Applied record as the next restart's immediate predecessor; an incomplete Intent from any ADC generation blocks further Phase work. V1/V2 Phase Decision bodies are collected using their canonical serializers and direct/list/direct history checks. Predecessor bytes remain identical, old receipts cannot pass current-generation checks, and Issue #63 behavior is unchanged.

<a id="tst-f01-038"></a>
### 2.30 TST-F01-038 Missing Binding provenance and historical V2 migration

**Setup and action:** Build the exact Issue 71 subject with no ExecutionBinding file and only the pinned historical digest. Exercise the epoch-2 V2 predecessor migration inspect before and after its Applied record and after attachment tampering. Treat this as historical migration coverage; current identity after epoch-3 rebaseline must use the V3 epoch and label prior Binding provenance UNVERIFIED. Check that no V1 row is created.

<a id="ora-f01-038"></a>
#### 2.30.1 ORA-F01-038 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-039"></a>
### 2.31 TST-F01-039 Exact V2 authorization marker

**Setup and action:** Use current approved ADC fixtures and mutate each marker field, byte order, duplicate marker, duplicate key, reason, body digest, predecessor pointer, base, branch, and application limit. Count comment and label writes for every blocked case.

<a id="ora-f01-039"></a>
#### 2.31.1 ORA-F01-039 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-040"></a>
### 2.32 TST-F01-040 Append-only V2 journal and attachment

**Setup and action:** Build canonical Intent/Applied comments and vary IDs, author, URLs, timestamps, order, body bytes, shared fields, Intent hash, duplicates, pagination, local epoch record, and attachment. Exercise direct/list/direct readback and attachment recreation from a complete journal.

<a id="ora-f01-040"></a>
#### 2.32.1 ORA-F01-040 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-041"></a>
### 2.33 TST-F01-041 One-shot V2 label transition

**Setup and action:** Exercise a complete authorized migration from exact ready labels and base through Intent, one label replacement, Applied, and local attachment. Inject failure before and after every write boundary; count all remote writes and inspect resulting stage.

<a id="ora-f01-041"></a>
#### 2.33.1 ORA-F01-041 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-042"></a>
### 2.34 TST-F01-042 Current-epoch reader isolation

**Setup and action:** Use the epoch-2 V2 journal and its Phase receipts only as historical predecessor fixtures, together with old Binding/Phase fixtures. Verify that epoch-2-only evidence cannot satisfy the current epoch-3 selector. Exercise phase evidence, PR ensure/history, readiness, verification, review, and delivery readers with current epoch-3 receipts and a PRBinding V4/checkpoint V3, old V1 receipts, missing/wrong epoch digest, mixed adoption/binding fields, mismatched generation digest, missing/edited attachment, stale ADC, and wrong branch/base/HEAD. For current-epoch PR ensure, verify both supported standalone association modes against direct PR readback and unchanged body; preserve Issue #71's exact deferred-close `Refs #71` mode, and reject malformed, multiple, or mismatched associations before binding writes. Confirm ordinary work base/branch/bind/recover cannot create or reconstruct the Issue #71 epoch.

<a id="ora-f01-042"></a>
#### 2.34.1 ORA-F01-042 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-043"></a>
### 2.35 TST-F01-043 Local eligibility parity

**Setup and action:** Run every live Activation and Admin CLI/direct-runtime entrypoint under identical local interactive Codex, Claude Code, and owner-controlled VM fixtures, including the typed operator confirmation. Also vary noninteractive, missing confirmation, Cloud, hosted, CI, SSH/remote, and unknown-control contexts. Do not use agent-name environment markers as proof. Record API methods and writes.

<a id="ora-f01-043"></a>
#### 2.35.1 ORA-F01-043 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-044"></a>
### 2.36 TST-F01-044 Isolated device authentication and Admin reads

**Setup and action:** Use fake gh children to verify a fresh mode-0700 GH_CONFIG_DIR, ambient-token removal and cleanup. Confirm isolated-gh-device is the only accepted route. Inject owner/repository mismatch, missing admin permission, 401/403/429/5xx, malformed/incomplete pages, and consistent/unavailable 404 reads. Observe credential fallback attempts and all writes.

<a id="ora-f01-044"></a>
#### 2.36.1 ORA-F01-044 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-045"></a>
### 2.37 TST-F01-045 Separate Ruleset and PR merge approvals

**Setup and action:** Exercise blocker-free and stale Ruleset plans with no, wrong, stale, exact-plan and unavailable-chat provenance decisions. Exercise Setup PR merge with absent, stale and exact-HEAD PR_MERGE decisions. Count Ruleset and merge writes.

<a id="ora-f01-045"></a>
#### 2.37.1 ORA-F01-045 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-046"></a>
### 2.38 TST-F01-046 Cross-Issue and V1 compatibility

**Setup and action:** Snapshot Issue #57 V1, #63/PR #64, predecessor ADC/Binding/Phase comments, and #72/PR #73. Run ordinary V1 Binding, generic phase restart, Issue #63 adoption, and Activation V2 regression suites around the Issue 71 path.

<a id="ora-f01-046"></a>
#### 2.38.1 ORA-F01-046 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-047"></a>
### 2.39 TST-F01-047 Retired predecessor V1 migration

**Setup and action:** Present the pinned first successor ADC, V1 Intent and retired branch. Test exact history readback and mutation/duplicate/Applied variants. Assert no V1 writes, no label update, no branch switch and no attachment from V1.

<a id="ora-f01-047"></a>
#### 2.39.1 ORA-F01-047 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-048"></a>
### 2.40 TST-F01-048 Marker identity and one-use enforcement

**Setup and action:** Change the approved marker's exact subject, including Issue body digest, retired Intent, active Phase generation, repository/owner IDs, base and branch. Duplicate or reorder the marker and retry an already-started migration; inspect writes.

<a id="ora-f01-048"></a>
#### 2.40.1 ORA-F01-048 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-049"></a>
### 2.41 TST-F01-049 V2 journal cross-link validation

**Setup and action:** Validate canonical V2 Intent/Applied payloads for required fields, actor, exact ADC/marker and predecessor links, complete labels, epoch ID, timestamps, author and comment order. Mutate or duplicate each value and verify fail-closed reads.

<a id="ora-f01-049"></a>
#### 2.41.1 ORA-F01-049 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-050"></a>
### 2.42 TST-F01-050 Interrupted migration recovery

**Setup and action:** Inject an exception or lost response after Intent POST, label PUT before and after server application, Applied POST before and after persistence, and each local create. Call read-only inspect and any allowed attachment-only recovery; verify label updates and comments are never replayed.

<a id="ora-f01-050"></a>
#### 2.42.1 ORA-F01-050 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-051"></a>
### 2.43 TST-F01-051 Fresh Phase sequence on the epoch

**Setup and action:** Starting from the complete V2 Applied/attachment, issue current-generation requirements/specification/design/ready receipts in order with the exact Issue body digest. Confirm retired READY and V1 receipts cannot satisfy any edge; mutate a receipt, artifact, ADC or epoch between steps.

<a id="ora-f01-051"></a>
#### 2.43.1 ORA-F01-051 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-052"></a>
### 2.44 TST-F01-052 Activation V2 reuse and operation boundary

**Setup and action:** Run the existing Activation V2 and Ruleset fixtures through the new Issue 71 eligibility guard. Confirm the existing single Ruleset writer remains called once only after complete Admin readback and exact separate plan authority, and that no duplicate Activation writer exists.

<a id="ora-f01-052"></a>
#### 2.44.1 ORA-F01-052 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-053"></a>
### 2.45 TST-F01-053 Synchronized authored and generated artifacts

**Setup and action:** Run document validation/format, traceability, each canonical Skill acceptance check, adapter inventory and distribution builder/check/validator. Introduce one drift per authored and generated tree and verify the correct validator reports it.

<a id="ora-f01-053"></a>
#### 2.45.1 ORA-F01-053 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-054"></a>
### 2.46 TST-F01-054 Blocked-path zero-write matrix

**Setup and action:** For each malformed, stale, unauthorized, unavailable, duplicate, partial, hosted, remote, or unknown subject in TST-F01-038–053, assert zero approval-dependent, Ruleset, PR, Activation, Issue-close, and label writes. Valid migration alone permits one label replacement.

<a id="ora-f01-054"></a>
#### 2.46.1 ORA-F01-054 Expected result

Every valid subject reaches only its authorized result with exact identity and readback. Every stale, malformed, duplicated, unavailable, unauthorized, or partial subject fails closed at the specified boundary. Write counts never exceed the one exact label replacement authorized by the V2 migration, and blocked paths perform zero writes. Earlier Issue, Binding, Phase, Activation, and PR history remains byte-identical.

<a id="tst-f01-067"></a>
### 2.47 TST-F01-067 Epoch-3 predecessor preservation

**Setup and action:** Snapshot every predecessor ADC, Binding, epoch, Phase receipt, Issue comment, and PR #74 head/history. Run epoch-3 validation and active-generation reads with the reported historical Binding digest only; verify that no V1 Binding file is created or selected.

<a id="ora-f01-067"></a>
#### 2.47.1 ORA-F01-067 Expected result

Every predecessor artifact remains byte-identical. Historical Binding provenance stays UNVERIFIED; only the verified epoch-3 journal and attachment identify the active generation.

<a id="tst-f01-068"></a>
### 2.48 TST-F01-068 Canonical successor artifact impact

**Setup and action:** Validate the exact approved ADC pointer and contract bytes. Exercise the ADC parser and Phase artifact-impact reader with the one Specification row, one Design row, and one Testing row. Remove, duplicate, reorder, add an out-of-tree path, or corrupt a role label in test fixtures.

<a id="ora-f01-068"></a>
#### 2.48.1 ORA-F01-068 Expected result

The exact declared paths parse to their matching roles. Missing, duplicate, malformed, noncanonical, or out-of-scope rows are rejected before receipt publication.

<a id="tst-f01-069"></a>
### 2.49 TST-F01-069 Frozen migration preflight

**Setup and action:** Exercise exact-match and drift cases for the approved ADC chain, old epoch/READY/deviation/blocker digests, Issue body and labels, owner/repository IDs, PR #74 head, frozen main SHA, existing local branch HEAD/cleanliness, and absent remote branch.

<a id="ora-f01-069"></a>
#### 2.49.1 ORA-F01-069 Expected result

The exact pinned tuple passes read-only preflight. Each stale, missing, edited, duplicate, incomplete, or changed value blocks before Intent, label, or Applied writes.

<a id="tst-f01-070"></a>
### 2.50 TST-F01-070 Typed epoch-3 authorization

**Setup and action:** Parse the exact marker and inject duplicate keys or markers, malformed JSON, reordered fields, wrong ADC/Issue/base/branch, incorrect historical Binding digest, changed predecessor receipt, and a stale authorization pointer.

<a id="ora-f01-070"></a>
#### 2.50.1 ORA-F01-070 Expected result

Only the exact unique canonical authorization in the current approved ADC produces a typed grant. Every mismatch is rejected without GitHub writes.

<a id="tst-f01-071"></a>
### 2.51 TST-F01-071 One-shot migration and read-only recovery

**Setup and action:** Fake successful Intent/label/Applied writes and interruption after each boundary, including lost POST/PUT responses, duplicate comments, and readback outage. Record GitHub writes and local attempt files. Retry only through the public recovery command and assert all ambiguous cases make reads only.

<a id="ora-f01-071"></a>
#### 2.51.1 ORA-F01-071 Expected result

At most one Intent, one complete-label update, and one Applied record are written. Exact completed replay returns a read-only result. An ambiguous or inconsistent state is blocked and never sends a second POST/PUT. The workspace attachment matches the durable journal.

<a id="tst-f01-072"></a>
### 2.52 TST-F01-072 Fresh Phase evidence sequence

**Setup and action:** After migration, commit the final impacted documents and publish requirements, specification, design, and READY receipts in order. Check each receipt at the exact pushed branch commit. Then attempt normal ready-to-execution; seed prior-generation receipts and altered document blobs as negative controls.

<a id="ora-f01-072"></a>
#### 2.52.1 ORA-F01-072 Expected result

Each new receipt binds the active epoch-3 Applied ID/digest, current ADC, exact branch commit, and final committed artifact bytes. Predecessor receipts or changed blobs cannot satisfy the new sequence. Execution advances only after valid READY evidence.

<a id="tst-f01-073"></a>
### 2.53 TST-F01-073 Readiness identity evidence paths

**Setup and action:** Exercise Issue #71 epoch3, ordinary V1 Binding, and Issue #63 adopted-epoch Readiness. Assert every emitted identity reference exists and was validated as the active identity. Remove Issue #71's V1 Binding file, tamper an epoch or attachment, and remove Issue #63's required adoption evidence.

<a id="ora-f01-073"></a>
#### 2.53.1 ORA-F01-073 Expected result

Issue #71 emits only the verified epoch identity and attachment paths; ordinary V1 emits its validated Binding; Issue #63 emits its validated adopted-epoch sources. Missing or inactive paths make Readiness non-passing and are never replaced with stale references.

<a id="tst-f01-074"></a>
### 2.54 TST-F01-074 PR #74 supersession ordering

**Setup and action:** Create a fully verified replacement Issue #71 PR, then update PR #74's body with the replacement link and close #74. Inject a replacement PR blocker and prove no #74 mutation occurs before the replacement is verified.

<a id="ora-f01-074"></a>
#### 2.54.1 ORA-F01-074 Expected result

PR #74 remains unchanged until one open, non-draft exact-head replacement is verified. Then it is identified as superseded and closed; neither PR is merged by this flow.

<a id="tst-f01-075"></a>
### 2.55 TST-F01-075 Separate Activation operation gates

**Setup and action:** Run the inherited owner-controlled local Admin workflow with incomplete and complete protection reads, device-auth isolation, separate exact Ruleset plan approval, and separate Setup PR merge approval. Inject 403, missing policy sources, stale plans, absent chat provenance, and owner mismatch.

<a id="ora-f01-075"></a>
#### 2.55.1 ORA-F01-075 Expected result

No activation-dependent write occurs without complete owner-controlled local policy readback and its own exact authorization. A 403/incomplete read blocks; no Ruleset, Setup PR, Activation, Issue #63, or merge write is inferred or performed.

<a id="tst-f01-090"></a>
### 2.56 TST-F01-090 Successor ADC bootstrap and Phase rework

**Historical fixture for the former ADC-chain implementation; current runtime uses the current-only rules in TST-F01-091/092/098.** **Setup and action:** Use the exact Issue #71 successor ADC, immutable epoch-origin attachment, PR #75 baseline, and typed readiness/evidence fixtures. Verify current ADC forward-chain validation while local epoch bytes remain rooted at #6881591677. Exercise one-to-three commit ancestry, merge and outside-allowlist rejection, dirty worktree, local/remote/PR HEAD mismatch, stale Readiness, wrong ADC or epoch, and malformed rework history. Change the live HEAD/ADC/PR identity after initial Readiness and change Readiness itself before Intent; each drift must block before writing the one-shot Intent attempt marker or posting a comment. For the original approved operation, record one Intent, one complete-label PUT, one Applied, and complete Issue/history readback. Verify that after Intent the saved PASS Readiness is reused instead of recomputed. Check that the active generation and immutable epoch origin remain stable on valid descendant commits.

<a id="ora-f01-090"></a>
#### 2.56.1 ORA-F01-090 Expected result

Only one-to-three clean allowlisted descendant commits with matching local, remote, and open non-draft PR #75 HEAD can reach fresh PASS Readiness and the one authorized phase rework. The exact V2 marker and current approved ADC chain are required. One Intent, at most one label replacement, and one matching Applied are recorded; ambiguous writes are never retried. Incomplete rework blocks Phase operations. Applied remains the active generation on valid descendant HEADs, while the epoch origin bytes and attachment remain unchanged. No Admin, Activation, Issue #63, PR merge, or Issue-close write occurs.

<a id="tst-f01-091"></a>
### 2.57 TST-F01-091 Pending phase-rework Recovery

**Setup and action:** Preserve the former epoch-3 Recovery journal as historical data; do not replay its ADC chain or retired writer. Against the exact current epoch/ADC, fixture zero post-origin rework records, one complete valid V3 pair, an Intent without Applied, an older Applied followed by a newer unmatched Intent, duplicate Intent/Applied, wrong epoch/owner/branch, body mismatch, order anomaly, missing origin, malformed comment/page, and comment-count drift. Exercise `read_current_epoch`, Phase evidence, `current_phase_generation`, readiness, and ordinary `issue advance`. Assert only zero records or the exact complete pair yields a generation. Every abnormal case blocks before receipt/label writes and does not retry an ambiguous POST/PUT. Executable regressions: `tests/test_current_epoch.py`, `tests/test_phase_rework_lifecycle.py`, `tests/test_p_ases_cli.py`.

<a id="ora-f01-091"></a>
#### 2.57.1 ORA-F01-091 Expected result

Only no post-origin rework records or one exact ordered V3 Intent/Applied pair may establish the active generation. Unmatched, duplicate, edited, mismatched, wrong-epoch, wrong-owner, wrong-branch, out-of-order, missing-origin, malformed-page, or comment-count-drift states block every Phase/readiness/advance write. Existing historical records remain unchanged and are not used as ADC-chain authority.

<a id="tst-f01-092"></a>
### 2.58 TST-F01-092 Applied timestamp reconciliation

**Setup and action:** Read V2 Intent/Applied only by the exact IDs and body digests pinned in the current ADC timestamp marker; read V3 records through the same current marker and post-origin journal. Preserve all record bytes. For V2/V3 Intent `created_at` and Applied `applied_at`, accept exact UTC-Z event/publication deltas of 0 and 300 seconds; reject -1, 301, missing event time, noncanonical timestamps, offsets, malformed dates, edited comments and pinned metadata drift. Assert complete-pair reconciliation performs zero writes. Executable regressions: `tests/test_current_epoch.py`, `tests/test_phase_rework_lifecycle.py`.

<a id="ora-f01-092"></a>
#### 2.58.1 ORA-F01-092 Expected result

The current ADC's exact direct references and all four V2/V3 event/publication windows are read-only verified. Canonical UTC timestamps with inclusive 0..300 second skew pass; missing, noncanonical, negative, over-limit, edited, or mismatched records block. No prior ADC body or predecessor chain is read, and reconciliation writes no labels or comments.

<a id="tst-f01-093"></a>
### 2.59 TST-F01-093 Exact continuation ADC and commit lineage

**Historical test specification; approved ADC-chain traversal is superseded by the current-only continuation behavior in TST-F01-097/098.** **Setup and action:** Use the approved nine-generation ADC chain through execution-receipt reader ADC #6894441752, including the immutable #6893385802 traceability-only and #6893557456 reader predecessors, both exact canonical markers and Artifact impact declarations, the epoch-3 identity, PR #75, starting HEAD `b5d3c005a5004e3d56103b17c48c13e7bca8e900`, and the existing Intent/Applied pair. Verify exact chain order, approved states, every predecessor link, repository/Issue/owner identity, marker fields, and exact allowlist. Reject missing or duplicate markers, noncanonical JSON, wrong owner/repository, changed Intent/Applied ID or digest, invalid branch/base/HEAD, bad predecessor, or punctuated Artifact impact path. Verify the branch has five separate one-commit segments after `4185a510054a2a8781659191c1a48178336f8571`: Recovery, timestamp reconciliation, first continuation, reader/traceability correction, and execution-receipt reader continuation. Reject unexpected parents, merge commits, extra descendants, and paths outside each segment's allowlist. Verify REQ-F01-124 and REQ-F01-128 through REQ-F01-133 each have one linked Specification, Design, Oracle, and Test plus an executable test source. Count all GitHub writes during exact Applied reconciliation and require a zero-write NOOP. Exercise normal execution advance and capture its current READY proof validation, successful response, and complete Issue-state readback; do not expect a separate execution Phase Decision comment.

<a id="ora-f01-093"></a>
#### 2.59.1 ORA-F01-093 Expected result

Only the exact approved nine-generation chain and canonical markers authorize one direct child of `b5d3c005a5004e3d56103b17c48c13e7bca8e900`, after independently validating each earlier one-commit segment. The current Issue, labels, epoch, Intent, Applied, branch, frozen base, and open/unmerged PR #75 remain bound to the exact subject. REQ-F01-124 and REQ-F01-128 through REQ-F01-133 have complete traceability. Reconciliation returns NOOP with zero Issue writes; any malformed marker, lineage, identity, traceability row, or Artifact impact path blocks before a write.

<a id="tst-f01-094"></a>
### 2.60 TST-F01-094 Execution-receipt reader continuation and transition record

**Historical test specification; the prior full-chain reader is superseded by current-pointer-only validation.** **Setup and action:** Parse the exact approved #6894441752 marker and reject changed bytes, duplicate fields, missing or duplicate marker, wrong predecessor, wrong Issue/epoch/branch/base/PR/Intent/Applied identity, invalid state, or Artifact impact mismatch. Verify the exact nine-generation ADC chain, including all prior approved markers and digests. For the new commit segment, accept exactly one direct child of `b5d3c005a5004e3d56103b17c48c13e7bca8e900` whose changed paths are within the 15-path allowlist; reject no ancestry, wrong parent, extra descendant, merge, empty path set, and outside paths. Verify the reader's pending Intent/Applied reconciliation remains read-only. For the phase path, verify the fresh design→ready receipt is published/read back, then normal `issue advance 71 execution` revalidates the current READY proof before the phase-label write and captures its complete Issue-state readback. The successful advance output plus the READY proof and direct before/after snapshots form the transition record; no execution-target Phase Decision comment is attempted.

<a id="ora-f01-094"></a>
#### 2.60.1 ORA-F01-094 Expected result

Only the exact nine-generation approved chain and canonical successor marker authorize the one allowlisted direct child of b5d3c00. All earlier commit boundaries remain independently enforced. Exact Applied reconciliation produces NOOP with zero Issue writes. A valid current READY proof permits the normal execution advance only after a complete pre-write revalidation; success is reported only with a complete post-write Issue readback showing `phase:execution`. A distinct execution Phase Decision is neither needed nor supported.

<a id="tst-f01-095"></a>
### 2.61 TST-F01-095 Markdown predecessor reader and exact successor chain

**Historical test specification; the prior full-chain reader is superseded by current-pointer-only validation.** **Setup and action:** Parse approved ADC #6894441752 with its paired inline-code predecessor digest and verify the exact predecessor ID/SHA. Also accept the bare digest form. Reject an unmatched opening or closing delimiter, repeated delimiters, whitespace/punctuation changes, wrong ID, and wrong digest. Parse the exact #6896448736 marker and reject changed bytes, duplicate/missing markers, wrong predecessor, changed Artifact impact, stale Issue/epoch/PR/Intent/Applied identity, or invalid state. Verify the exact ten-generation approved ADC chain, including every canonical predecessor and marker. Validate the new one-commit segment as a direct child of `93477af0aefc22f5723c3de1e5fc7b8dade7ec21`; reject wrong parents, extra descendants, merges, missing ancestry, empty changes, and paths outside the marker's 15-path allowlist. Confirm the phase-rework route still requires zero-write Applied `NOOP`, then the fresh design→ready receipt and normal execution advance with complete READY proof and Issue-state readback.

<a id="ora-f01-095"></a>
#### 2.61.1 ORA-F01-095 Expected result

The reader accepts only the exact approved ten-generation chain and the strictly parsed Markdown predecessor form with matching ID/SHA. Every historic commit segment remains independently bounded, and the new segment contains exactly one direct child with allowlisted paths. Malformed authorization or lineage blocks before writes. The existing Applied record reconciles as a read-only zero-write `NOOP`; after all fresh gates pass, normal phase advancement produces the supported execution transition record and leaves Issue #71 OPEN and PR #75 OPEN/unmerged.

<a id="tst-f01-096"></a>
### 2.62 TST-F01-096 Approved history reader and bounded continuation

**Historical test specification; the prior full-chain reader is superseded by current-pointer-only validation.** **Setup and action:** Build an ordered approved ADC chain with exact comment IDs, body digests, byte lengths, pointer states, and predecessor headers. Put malformed marker text in historical bodies and verify the chain succeeds without parsing it. Reject missing, extra, duplicate, reordered, unapproved, changed, or incorrectly linked generations and any noncanonical or duplicated current marker. Check that the current marker binds the exact Issue/epoch/PR/Intent/Applied identities, all carried and new authorization digests, its current-document snapshot, and the generic Artifact impact roles. Preserve each earlier commit segment and require one direct child of the marker-derived start HEAD on its exact path allowlist; reject merges, extra descendants, wrong parents, and out-of-scope paths. Confirm fresh exact-head gates and PRBinding precede read-only Applied `NOOP`, then verify design→ready, READY, and normal execution advance.

<a id="ora-f01-096"></a>
#### 2.62.1 ORA-F01-096 Expected result

Historical markers are never parsed or used as authority. All approved pointer/body identities and predecessor links match in order, and malformed current markers fail closed. The new HEAD is exactly one allowlisted direct child of the current marker's start HEAD. No phase write occurs before fresh exact-subject gates, PRBinding, and zero-write Applied `NOOP`. Completion leaves Issue #71 OPEN at `phase:execution` and PR #75 OPEN/non-draft/unmerged.

<a id="tst-f01-097"></a>
### 2.63 TST-F01-097 Combined Phase continuation and pending User Review

**Setup and action:** Derive the start HEAD and exact path allowlist from the live verified current marker. Verify the byte-exact current pointer/body and direct operation references only; do not traverse approved ADC predecessors or open superseded ADC bodies. Exercise canonical marker parsing, duplicate/unknown/missing fields, altered predecessor/history/snapshot/allowlist, malformed or duplicate Specification/Design/Testing declarations, wrong identities, and one direct-child path boundary. Validate historical receipts #6892886558/#6892997518 against ADC #6891926625, generation #6889965335, historical commit `b31cca21da15e18d0e1665827621700f7d774d0a`, source document blobs, authors, and direct/list/direct comment reads. Mutate each pinned body, author, ADC, generation, commit, and document and assert that preflight stops with zero writes. Exercise the successful receipt preflight, exact-body reuse, append interruption recovery without POST retry, duplicate/conflict rejection, and current design→ready readback. At the exact pushed HEAD run all required gates, PRBinding, and Applied read-only `NOOP` before supported phase transitions. Verify both Issue #71 User Review start and V3 authorization use the directly verified current ADC pointer/current marker without traversing superseded ADC bodies while retaining exact Issue/PR/profile/verifier identity, session/Readiness/ADC/HEAD/feedback binding, direct-chat provenance, V3 carrier readback, and no Issue #63 calls. Exercise LF and CRLF profile bytes and require the same pinned SHA-256 after CRLF-to-LF normalization; reject bare CR and any other byte change. Preserve Issue #63 V1/V2/V3 regression behavior. Start the ordinary User Review session only after verification and Readiness PASS, and assert that PENDING leaves one session at `phase:user-review` without a decision carrier. Verify Admin/Ruleset/Activation/merge/release/tag/close routes remain uncalled.

<a id="ora-f01-097"></a>
#### 2.63.1 ORA-F01-097 Expected result

Only the exact current combined ADC and one direct child of its marker-authorized start HEAD with allowlisted paths are accepted. Historical receipts are verified from their immutable pinned bytes and historical source commit without parsing old ADC markers. The generic phase-evidence parser accepts the current structured artifact roles and rejects malformed or duplicated declarations. Current receipts bind only the separately authorized current document snapshot. All old and current receipt bodies are prepared and validated before the first write; each existing exact body is reused and each new body is read back exactly once. Any drift, ambiguity, duplicate, conflict, or incomplete identity blocks with no phase mutation or retry. Both Issue #71 User Review start and V3 authorization use only the directly verified current ADC pointer/current marker, exact subject, direct same-conversation chat authorization, and dedicated Issue #71 carrier; this execution stops before approval and creates no decision. With all exact-head gates and Applied NOOP complete, supported transitions finish with Issue #71 OPEN at `phase:user-review`, one immutable pending session and full feedback snapshot, and PR #75 OPEN/non-draft/unmerged. Sealed Issue #63 adoption records and all out-of-scope operations remain untouched; its retired dedicated writer is not replayed.

<a id="tst-f01-098"></a>
### 2.64 TST-F01-098 Current ADC pointer and direct predecessor validation

**Setup and action:** Create a current approved ADC pointer naming a current comment with exact Issue identity, UTF-8 byte length and SHA-256. Insert many older and unrelated ADC comments. Exercise `verify_adc` with a changed current body, conflicting newest pointer, malformed pointer, draft pointer, wrong repository or Issue and stale current state. Inject later external read/triage/none-author comments containing exact valid-looking current ADC pointer/transaction/ADC content and malformed reserved sentinels, then vary GitHub API collaborator-permission results, author IDs, Owner/write permissions, and unknown or revoked permissions. Count all GitHub writes. Fail when any older ADC direct read or forward-chain verifier is called. For new candidate ADCs, accept no suffix or canonical `(N bytes)` only when it equals the direct current predecessor pointer byte length; reject wrong counts, arbitrary suffixes and suffixes without a current pointer. Run generic epoch reset for two different Issue IDs. Executable tests: `tests/test_adc_intake.py`, `tests/test_current_epoch.py`, `tests/test_epoch_lifecycle.py`.

<a id="ora-f01-098"></a>
#### 2.64.1 ORA-F01-098 Expected result

Only the newest approved current ADC's directly named comment is validated. Current body/pointer/subject drift is rejected without historical reads. A new predecessor declaration may include only a canonical byte suffix equal to the direct current pointer's length. Immutable old comments are preserved, not revalidated. Verified nonparticipant markers, valid-looking ADC bodies, and malformed reserved sentinels are excluded from control-journal selection without invalidating the latest authorized current pointer; their content remains available as ordinary discussion. The same authorization rules apply without Issue-number exceptions. Trusted malformed pointers and uncertain role checks fail closed with zero mutations, while a verified write-authorized publisher cannot bypass distinct Owner approval. A currently revoked publisher is not silently treated as authorized for new issuance.

<a id="tst-f01-099"></a>
### 2.65 TST-F01-099 Exact approved historical commit segment map

**Setup and action:** Bind the current authorized operation to its base, branch, start HEAD, exact parent and changed-path allowlist. Verify a valid direct child; then introduce a merge parent, extra descendant, stale remote HEAD or unlisted path. Add arbitrary historical ADC/commit segments and verify they do not influence the current decision. Use `tests/test_epoch_lifecycle.py` and current-head CLI tests.

<a id="ora-f01-099"></a>
#### 2.65.1 ORA-F01-099 Expected result

Only current approved marker constraints and live Git identity authorize the operation. Any stale or unexpected current commit boundary blocks before writes. Historical commit segment maps are not traversed or treated as authority.

<a id="tst-f01-102"></a>
### 2.66 TST-F01-102 Verification-phase post-rework label validation

**Setup and action:** Exercise the production post-rework label validator through its direct unit boundary. Accept the exact `enhancement`, `kind:single`, `phase:verification` label set; retain acceptance for every previously supported valid post-rework phase; reject an unknown phase, duplicate phase labels, duplicate/mismatched Issue-kind labels, and a missing enhancement label. Assert the operation is read-only and does not invoke a GitHub label write.

<a id="ora-f01-102"></a>
#### 2.66.1 ORA-F01-102 Expected result

The validator accepts `phase:verification` as a normal valid lifecycle state without an Issue-specific exception. Existing valid states remain accepted; unknown or duplicate labels fail closed before any write.

<a id="tst-f01-103"></a>
### 2.67 TST-F01-103 Batched ADC journal snapshots and drift rejection

**Setup and action:** Exercise current-only ADC verification against synthetic short and million-comment Issue histories while holding the latest pointer and current ADC constant. Assert no growth in historical ADC body reads. Inject conflicting current pointers, wrong digest or draft state and require fail-closed results without a complete-history fallback. Verify separately that one-shot remote operation-journal duplication checks remain active: the first epoch-reset scan must stream every page (without full-history materialization), reject an old pending Intent on an earlier page and refuse a comment-count drift before the first POST. Test the bounded post-origin phase-rework lookup separately; an epoch without a prior origin must not use a recent-page-only absence check.

<a id="ora-f01-103"></a>
#### 2.67.1 ORA-F01-103 Expected result

Current ADC reads are independent of superseded ADC-generation count. Changed current identity or draft state blocks. This does not remove the separate anti-replay checks for an operation's own Intent/Applied journal.

<a id="tst-f01-104"></a>
### 2.68 TST-F01-104 V3 phase rework preserves V2 and is one-shot

**Setup and action:** Supply the same current typed Phase rework authorization for a non-special Issue. Verify one V3 Intent/Applied and at most one labels PUT, exact direct readback and zero-write retry. Reject stale current ADC, epoch, HEAD, PR or Readiness; block any attention label, duplicate kind, missing evidence or ambiguous PUT without a retry. Include Issue #71 at its current `phase:execution` state with the approved ADC lacking `PASES_PHASE_REWORK_AUTH_V1`; require the missing typed authorization to stop before any comment POST or labels PUT, without interpreting PR association as authorization. Preserve any old V2 data untouched. Seed more than one page of old pre-origin Issue/ADC comments and require that the journal scanner stops at the immutable epoch origin. A newer incomplete V3 Intent must block any POST; a missing origin or comment-count drift between preflight and Intent must block with zero writes. The scanner must never call the full Issue-history endpoint. Executable tests: `tests/test_phase_rework_lifecycle.py`.

<a id="ora-f01-104"></a>
#### 2.68.1 ORA-F01-104 Expected result

An issue-neutral current V3 operation writes once and a complete retry is NOOP. Issue #71 with no current typed rework authorization blocks before writes. Older V1/V2 bodies remain immutable but do not authorize the current operation. Ambiguous, partial or invalid state never causes a duplicate POST or PUT.

<a id="tst-f01-105"></a>
### 2.69 TST-F01-105 Uniform V2 and V3 event/publication window

**Setup and action:** Exercise the production timestamp reader for V2 and V3 Intent and Applied schemas using canonical UTC event/publication pairs at 0, the observed 76 and 295 seconds, and the inclusive 300-second boundary. Reject 301 seconds, future publication order, malformed UTC, and a schema omitted from the authorized policy. Seed the existing V2 and V3 records and require exact byte preservation and a read-only complete-pair reconciliation with zero comment or label writes.

<a id="ora-f01-105"></a>
#### 2.69.1 ORA-F01-105 Expected result

All four schemas use the same strict 0..300 second window. Invalid timestamp pairs fail closed. Existing V2/V3 bytes remain unchanged, and reconciliation does not append records or update labels.

<a id="tst-f01-106"></a>
### 2.70 TST-F01-106 Continuation phase labels follow the approved graph

**Setup and action:** Validate both inherited Issue #71 continuation readers against a current approved marker containing the full requirements→specification→design→ready→execution→verification→user-review graph. Accept every source and destination phase with the exact Issue-kind, enhancement, branch, and PR subject. Reject `phase:integration`, malformed/duplicate phase labels, wrong kind, branch, or PR metadata and assert no GitHub mutation.

<a id="ora-f01-106"></a>
#### 2.70.1 ORA-F01-106 Expected result

Both readers accept exactly the phase states declared by the verified current ADC graph and reject all other labels or subject drift without writes. The starting `phase:requirements` state is accepted from the graph itself, not from a special-case label exception.

<a id="tst-f01-107"></a>
### 2.71 TST-F01-107 Immutable V3 origin ancestry and NOOP reconciliation

**Setup and action:** Seed canonical local V3 origin and workspace attachment plus directly addressed immutable origin Applied and current Phase Applied/Intent records. Change each referenced ID, digest, author, Issue, branch or base independently. Provide an unrelated historical ADC chain that must not be touched. A complete matching phase pair is NOOP. Executable tests: `tests/test_current_epoch.py`, `tests/test_phase_rework_lifecycle.py`.

<a id="ora-f01-107"></a>
#### 2.71.1 ORA-F01-107 Expected result

Only canonical origin/attachment and directly bound Applied/Intent evidence establish the active epoch. A mismatch blocks without old ADC reconstruction; complete exact state returns zero-write NOOP.

<a id="tst-f01-108"></a>
### 2.72 TST-F01-108 Marker-derived direct-child continuation boundary

**Setup and action:** Use the exact successor marker whose current start is the pushed PR HEAD. Accept zero descendants before implementation and one direct child with an allowlisted path. Independently alter the marker start, follow-up parent, exact path list, remote HEAD, parent count, commit count, changed path, phase edge, and supported label. Reject a merge parent, extra descendant, unlisted or reordered path list, and unsupported phase before any evidence write. Exercise fresh receipt and gate ordering after the exact child.

<a id="ora-f01-108"></a>
#### 2.72.1 ORA-F01-108 Expected result

The follow-up parent equals the marker start and the Git range contains at most one direct child. After push the child is exact, the PR remote HEAD matches, and every changed path is in the marker allowlist. Labels come only from the verified phase graph; receipt and gate ordering stops on the first missing or failed prerequisite.

<a id="tst-f01-109"></a>
### 2.73 TST-F01-109 Versioned generic continuation-marker reader

**Setup and action:** Verify current typed marker parsing using different repository/Issue/epoch/PR subjects, HEADs and allowlists. Reject unknown schema, non-canonical JSON, duplicate fields, stale pointers and path drift. Assert historical marker bodies are not fetched and no Issue-number dispatch chooses the implementation. Executable tests: `tests/test_phase_rework_lifecycle.py` and `tests/test_epoch_lifecycle.py`.

<a id="ora-f01-109"></a>
#### 2.73.1 ORA-F01-109 Expected result

The exact current approved ADC marker, parsed by schema, is the only current authorization. Older markers remain historical bytes. Unknown, stale, ambiguous or mismatched current marker content blocks with zero writes.

<a id="tst-f01-110"></a>
### 2.74 TST-F01-110 Command-local ADC history-session reuse

**Setup and action:** Invoke nested active epoch, Phase evidence, PRBinding and owner readers against one exact current approved ADC. Vary client, repository, Issue, current pointer and mutable PR/HEAD state. Assert no old ADC range lookup or cache fill, while current mutable subjects are re-read at the write boundaries. A changed pointer must invalidate the current authority.

<a id="ora-f01-110"></a>
#### 2.74.1 ORA-F01-110 Expected result

Current ADC sharing requires the exact same client, Issue, repository and pointer. A cache miss must not invoke a historical forward-range validator. Current mutable subjects and operation-specific journals are always checked independently.

<a id="tst-f01-111"></a>
### 2.75 TST-F01-111 Phase-rework history-session write boundaries

**Setup and action:** Execute generic epoch reset and Phase rework with a current approved marker, direct readback, one-shot Intent/labels/Applied attempt ordering and current mutable-subject checks. Force pointer drift, ambiguous POST/PUT, missing directly referenced Applied or partial local state. Count mutations and block all duplicate attempts. Fail if an older ADC verification helper is invoked. Executable tests: `tests/test_epoch_lifecycle.py`, `tests/test_phase_rework_lifecycle.py`.

<a id="ora-f01-111"></a>
#### 2.75.1 ORA-F01-111 Expected result

A state-changing operation requires current ADC/subject validation at its write boundary and direct immutable operation record readback. Stale, ambiguous, incomplete or conflicting evidence fails without another write. Historic ADC bodies are not verified as a prerequisite.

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

V3 D is accepted and nonblocking. With all required review units PASS and only unresolved D (or nonblocking C), a FAIL/CONCERNS verdict is rejected as inconsistent rather than blocking Readiness; PASS is accepted when each of these findings has a reason ([ORA-GRD-007](runtime-tests.md#ora-grd-007)). A/B still block and only C may declare `blocks_readiness`. V1/V2 reject D and previously persisted schemas retain their behavior.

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

**Setup and action:** Complete this test during Verification on standard Codex as the required host. Run separately in standard Claude Code only when that host is in scope; if the user explicitly excludes Claude Code, record it as NOT RUN and nonblocking for this Issue's host gate, without claiming it was validated. Start from an exact operation plan produced by `delivery owner-authorize-plan`; record its repository, Issue, operation, subject, plan SHA, approval-scope SHA, and PR/HEAD when relevant. Confirm the host presents the complete request of the plan before asking the owner ([REQ-APR-001](../specs/runtime-spec.md#req-apr-001)). In that same conversation, provide a direct explicit approval for the displayed subject, then observe the agent invoke `delivery owner-authorize-commit` with the exact plan and subject paths. Confirm that the host hooks recorded the presentation and the reply, and that commit stops when the reply came before the presentation ([TST-GRD-001](runtime-tests.md#tst-grd-001)). Include a negative control in which the response is an assistant continuation, ambiguous instruction, file, or Issue comment; verify the host does not invoke commit. Record host, operation, plan identity, and exact command result on the Issue/PR. Use `tests/test_p_ases_cli.py` and `tests/test_owner_authorization.py` for executable boundary cases; those tests do not substitute for the host observation. This test is a Verification prerequisite; it does not imply that the later TST-OAC-006 Final Delivery operations have run.

<a id="ora-oac-001"></a>
#### 4.1.1 ORA-OAC-001 Expected result

Codex invokes commit only after observing the owner's direct explicit same-conversation approval for the complete exact displayed subject. The command uses the planned bytes and binds the resulting record to that subject. Ambiguous or indirect inputs cause no commit invocation. Codex NOT RUN blocks this Issue's host gate. Record Claude Code independently as PASS, FAIL, or NOT RUN; Claude Code NOT RUN is nonblocking only when the user explicitly excluded that host and never counts as PASS. A mock result cannot set either host to PASS. This result covers only TST-OAC-001 and does not complete the later TST-OAC-006 Final Delivery operations.

<a id="tst-oac-006"></a>
### 4.2 TST-OAC-006 User Review and PR_MERGE host separation

**Scope:** This test belongs to Issue #81, whose User Review did not authorize the merge. [REQ-APR-003](../specs/runtime-spec.md#req-apr-003) has the current rule, and [TST-APR-003](runtime-tests.md#tst-apr-003) tests it.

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

<a id="tst-f01-112"></a>
<a id="276-tst-f01-112-prbinding-v5-and-checkpoint-compatibility"></a>
### 4.6 2.76 TST-F01-112 PRBinding V4–V6 and checkpoint compatibility

Requirement: [REQ-F01-180](../specs/workflow-spec.md#req-f01-180). Design: [DES-F01-111](../design/runtime-design.md#des-f01-111).

**Setup and action:** Use tests/test_checkpoint_schema.py and tests/test_main_integration.py. Load canonical PRBinding V1–V5 fixtures and compare bytes and digests, then round-trip V6 with frozen base A, effective base B, epoch digest, and exactly one main-integration proof. Mutate or omit each new proof field; compare WorkCheckpoint V3 generic artifact lists across the exact Binding and proof digests.

<a id="ora-f01-112"></a>
<a id="2761-ora-f01-112-expected-result"></a>
#### 4.6.1 2.76.1 ORA-F01-112 Expected result

Legacy Binding bytes remain unchanged. V6 accepts only the exact epoch-bound effective base and one typed proof; malformed, missing, mixed Activation/main, or mismatched proof data is rejected. Checkpoint V3 references the exact evidence and Binding digests.

<a id="tst-f01-113"></a>
<a id="277-tst-f01-113-exact-current-authorization-marker"></a>
### 4.7 2.77 TST-F01-113 Exact current authorization marker

Requirement: [REQ-F01-181](../specs/workflow-spec.md#req-f01-181). Design: [DES-F01-112](../design/runtime-design.md#des-f01-112).

**Setup and action:** Use tests/test_main_integration.py with the exact current ADC and its marker. Vary marker count, JSON key order/encoding, unknown and missing fields, ADC pointer/body/SHA, Issue, repository, epoch, PR, branch, base, predecessor Binding, and marker digest.

<a id="ora-f01-113"></a>
<a id="2771-ora-f01-113-expected-result"></a>
#### 4.7.1 2.77.1 ORA-F01-113 Expected result

Only one canonical marker from the directly verified current ADC with every exact authorized value passes. Historical or duplicate markers never grant current authority, and mismatches cause no write.

<a id="tst-f01-114"></a>
<a id="278-tst-f01-114-read-only-a-to-b-evidence-validation"></a>
### 4.8 2.78 TST-F01-114 Read-only A-to-B evidence validation

Requirement: [REQ-F01-182](../specs/workflow-spec.md#req-f01-182). Design: [DES-F01-113](../design/runtime-design.md#des-f01-113).

**Setup and action:** Use tests/test_main_integration.py and tests/test_current_base_advance.py. Validate exact A→B→C proofs while direct reads of superseded ADC comment IDs are forbidden; keep historical ADC IDs/SHA-256 values and marker digests as opaque references. Vary evidence identity/digest, predecessor Binding/reference, parent order, ancestry, tree, upstream/integrated path arrays, live PR base/branch/association, current ADC pointer, and duplicate evidence. Track fake GitHub writes around every failure.

<a id="ora-f01-114"></a>
<a id="2781-ora-f01-114-expected-result"></a>
#### 4.8.1 2.78.1 ORA-F01-114 Expected result

The exact historical proof validates from immutable evidence/Binding references and Git facts without directly reading or parsing superseded ADC bodies. Current writer authority remains bound to the current ADC marker. Any stale, competing, ambiguous, or malformed subject fails read-only before evidence, Binding, or checkpoint writes.

<a id="tst-f01-115"></a>
<a id="279-tst-f01-115-create-only-writer-recovery"></a>
### 4.9 2.79 TST-F01-115 Create-only writer recovery

Requirement: [REQ-F01-183](../specs/workflow-spec.md#req-f01-183). Design: [DES-F01-114](../design/runtime-design.md#des-f01-114).

**Setup and action:** Use tests/test_main_integration.py to inject failure after evidence comment creation, after PRBinding V6 append, and after WorkCheckpoint V3 append. Exercise direct/list/direct readback, complete exact retry, exact partial recovery, competing comment, stale local record, and lost POST response while counting every write. Also complete one A→B operation, advance to a current-ADC-authorized first-parent descendant within the exact allowlist, then rerun the writer and verify that it appends only a V6 Binding and checkpoint for the same evidence without posting another comment.

<a id="ora-f01-115"></a>
<a id="2791-ora-f01-115-expected-result"></a>
#### 4.9.1 2.79.1 ORA-F01-115 Expected result

A complete retry is read-only. Only a confirmed exact partial result may continue with the next missing append. A validated authorized descendant may receive an append-only V6 Binding and checkpoint for the same immutable evidence, while a changed operation, effective base, evidence payload, or unauthorized descendant blocks. Ambiguous, duplicated, or changed evidence blocks and never repeats a possibly successful write.

<a id="tst-f01-116"></a>
<a id="280-tst-f01-116-effective-base-resolver-at-every-lifecycle-caller"></a>
### 4.10 2.80 TST-F01-116 Effective-base resolver at every lifecycle caller

Requirement: [REQ-F01-184](../specs/workflow-spec.md#req-f01-184). Design: [DES-F01-115](../design/runtime-design.md#des-f01-115).

**Setup and action:** Use tests/test_main_integration.py, tests/test_work_execution.py, tests/test_pr_ensure.py, tests/test_verification_cli.py, tests/test_work_readiness_schema.py, tests/test_final_delivery.py, and tests/test_user_review_cli.py. For each caller, vary current PR base, branch/HEAD, latest V6 proof, current ADC, and checkpoint/Binding references; verify each uses the common resolver. For public `ensure_epoch_pull_request`, start from immutable integration evidence and a persisted V6 Binding under approved ADC X, then expose its exact approved successor ADC Y with the same operation marker at an advanced base. Exercise same HEAD and an authorized descendant HEAD; require the writer to append Y's Binding/checkpoint, retain the existing Evidence V2 without another comment or merge, and make strict history resolution pass afterward. Also verify stale/wrong current ADC and mismatched history still fail before any append.

<a id="ora-f01-116"></a>
<a id="2801-ora-f01-116-expected-result"></a>
#### 4.10.1 2.80.1 ORA-F01-116 Expected result

Every caller accepts the same exact effective base and proof digest. At an advanced base, public PR ensure may defer only the latest historical Binding's current-ADC equality check to the writer; the writer must validate the current approved ADC and exact live subject before appending a successor, after which strict history resolution succeeds. Missing, stale, wrong-subject, or inconsistent proof blocks that caller before its dependent operation.

<a id="tst-f01-117"></a>
<a id="281-tst-f01-117-generic-verification-and-delivery-evidence"></a>
### 4.11 2.81 TST-F01-117 Generic Verification and delivery evidence

Requirement: [REQ-F01-185](../specs/workflow-spec.md#req-f01-185). Design: [DES-F01-116](../design/runtime-design.md#des-f01-116).

**Setup and action:** Use tests/test_checkpoint_schema.py, tests/test_verification_cli.py, tests/test_work_readiness_schema.py, and tests/test_final_delivery.py. Assert Verification and Readiness use the generic evidence digest. Assert Final Delivery V4 binds B and the exact proof digest, and re-run V1–V3 fixtures to compare their canonical serialized bytes.

<a id="ora-f01-117"></a>
<a id="2811-ora-f01-117-expected-result"></a>
#### 4.11.1 2.81.1 ORA-F01-117 Expected result

Current gates include the exact main proof and effective base. V1–V3 Final Delivery records remain byte-compatible and Activation proof fields are not reused for main integration.

<a id="tst-f01-118"></a>
<a id="282-tst-f01-118-reject-unauthorized-forward-base-movement"></a>
### 4.12 2.82 TST-F01-118 Reject unauthorized forward base movement

Requirement: [REQ-F01-186](../specs/workflow-spec.md#req-f01-186). Design: [DES-F01-117](../design/runtime-design.md#des-f01-117).

**Setup and action:** Use tests/test_main_integration.py and tests/test_current_base_advance.py. Accept only the approved A→B transition. Change the live base to C or provide a distinct second merge without a current marker, then test the explicitly typed next-transition path with its own exact approval fixture.

<a id="ora-f01-118"></a>
<a id="2821-ora-f01-118-expected-result"></a>
#### 4.12.1 2.82.1 ORA-F01-118 Expected result

The existing A→B marker never authorizes B→C. B→C is accepted only with a distinct exact current marker and proof; all other attempts stop before writes.

<a id="tst-f01-119"></a>
<a id="283-tst-f01-119-effective-base-readback-and-activation-separation"></a>
### 4.13 2.83 TST-F01-119 Effective-base readback and Activation separation

Requirement: [REQ-F01-187](../specs/workflow-spec.md#req-f01-187). Design: [DES-F01-118](../design/runtime-design.md#des-f01-118).

**Setup and action:** Use tests/test_main_integration.py, tests/test_current_base_advance.py, and tests/test_work_execution.py. Vary PR base-ref readback, evidence history, current Binding, and HEAD ancestry. Verify the Activation-only current_base.py route and its existing evidence fixture remain unchanged.

<a id="ora-f01-119"></a>
<a id="2831-ora-f01-119-expected-result"></a>
#### 4.13.1 2.83.1 ORA-F01-119 Expected result

The effective base is derived from the live PR subject and exact main-integration chain while frozen A remains unchanged. Stale ancestry or missing proof blocks. Activation behavior and schema are unchanged.

<a id="tst-f01-120"></a>
<a id="284-tst-f01-120-issue-neutral-preflight-and-zero-write-failures"></a>
### 4.14 2.84 TST-F01-120 Issue-neutral preflight and zero-write failures

Requirement: [REQ-F01-188](../specs/workflow-spec.md#req-f01-188). Design: [DES-F01-119](../design/runtime-design.md#des-f01-119).

**Setup and action:** Use tests/test_main_integration.py and tests/test_pr_ensure.py. Run the same operation through generic Issue numbers. Vary repository, PR, branch, base, parent order, tree, path set, prior Binding, duplicate proof, dirty worktree, and active User Review; count comment, Binding, and checkpoint writes.

<a id="ora-f01-120"></a>
<a id="2841-ora-f01-120-expected-result"></a>
#### 4.14.1 2.84.1 ORA-F01-120 Expected result

No Issue number is specially authorized. Every invalid or ambiguous subject blocks before the first write. The exact active generic subject proceeds through the common implementation.

<a id="tst-f01-121"></a>
<a id="285-tst-f01-121-exact-path-allowlist-and-final-diff-counts"></a>
### 4.15 2.85 TST-F01-121 Marker-derived path allowlist and final diff arrays

Requirement: [REQ-F01-189](../specs/workflow-spec.md#req-f01-189). Design: [DES-F01-119](../design/runtime-design.md#des-f01-119).

**Setup and action:** Parse the current marker's exact path allowlist and compare Git name-status lists against it. Verify sorted-unique paths and recomputed digests for each current and final base-to-PR diff against the count/digest values in that marker, without embedding fixed counts in runtime or test logic. Run the distribution builder in check mode after generated mirrors are produced.

<a id="ora-f01-121"></a>
<a id="2851-ora-f01-121-expected-result"></a>
#### 4.15.1 2.85.1 ORA-F01-121 Expected result

Every changed path is inside the exact current ADC allowlist. The path arrays and digests are recomputed from current marker and Git facts and match its expected final arrays; implementation and tests do not hard-code those counts. A renamed or deleted path outside policy and any outside-allowlist change blocks before delivery.

<a id="tst-f01-122"></a>
<a id="286-tst-f01-122-exact-head-gate-order-through-pending-user-review"></a>
### 4.16 2.86 TST-F01-122 Exact-head gate order through pending User Review

Requirement: [REQ-F01-190](../specs/workflow-spec.md#req-f01-190). Design: [DES-F01-120](../design/runtime-design.md#des-f01-120).

**Setup and action:** Use the current approved ADC, epoch, PR HEAD, fresh Verification, Acceptance, Self-Audit, independent review, and Readiness. Reject old HEAD evidence. Start User Review only after all current-head gates pass and inspect the new session and Issue phase.

<a id="ora-f01-122"></a>
<a id="2861-ora-f01-122-expected-result"></a>
#### 4.16.1 2.86.1 ORA-F01-122 Expected result

All successful gate subjects identify one current ADC, epoch, and exact PR HEAD. User Review starts PENDING only after Readiness and independent review pass; it does not imply approval or merge.

<a id="tst-f01-123"></a>
### 4.17 TST-F01-123 Read-only generic Recovery planning

Requirement: [REQ-F01-191](../specs/workflow-spec.md#req-f01-191). Design: [DES-F01-121](../design/runtime-design.md#des-f01-121).

**Setup and action:** Use `tests/test_owner_recovery.py` and the `recovery plan` CLI route. Supply a live single/child Issue and same-repository open non-draft PR with a deferred-close association. Include unavailable optional facts and failing/missing normal quality gates. Inspect the canonical plan for exact available repository/Issue/PR/branch/HEAD/base/epoch/Phase/labels/ADC facts, blockers, path scope, target, expiry, use count, prohibited operations, and `NOT_RUN` quality state. Count GitHub writes and inspect whether any Verification/Acceptance/Review/Readiness evaluator was called. The Verification Plan exposes the local full-suite target and a separate `manual-live-recovery-plan` target. The manual procedure runs one read-only plan against the exact current Issue/PR/HEAD and targets a phase different from the live Issue phase; for Issue #71 at `phase:verification`, use `execution`. Capture its canonical JSON, check the listed live facts and `NOT_RUN` state, then confirm that Issue labels, PR HEAD, and GitHub comments did not change.

<a id="ora-f01-123"></a>
#### 4.17.1 ORA-F01-123 Expected result

Planning performs zero GitHub writes and does not call quality evaluators. Available identities and blockers are captured exactly, unavailable facts are explicit, paths are canonical, and an unstable target cannot produce a usable write plan.

<a id="tst-f01-124"></a>
### 4.18 TST-F01-124 Exact Recovery approval and drift rejection

Requirement: [REQ-F01-192](../specs/workflow-spec.md#req-f01-192). Design: [DES-F01-122](../design/runtime-design.md#des-f01-122).

**Setup and action:** Use `tests/test_owner_recovery.py`, `tests/test_owner_authorization.py`, and `tests/test_owner_consent.py`. Apply plans with missing, indirect, stale, wrong-subject, wrong-scope, expired, or wrong-actor Owner Decisions. Then change each live Issue/PR/ADC/epoch/branch/HEAD/base/Phase/label field and the target phase/path scope before applying an otherwise exact plan. Include a malformed current ADC pointer or mismatched referenced ADC body: planning must record ADC/epoch as unavailable without writes, and an otherwise exact Recovery apply must fail at current-epoch readback before Recovery Intent, label PUT, or Applied. This Recovery path does not repair the ADC; do not simulate a successful apply. Count every POST and label PUT.

<a id="ora-f01-124"></a>
#### 4.18.1 ORA-F01-124 Expected result

Only the exact direct V4 decision for the canonical plan and unchanged live subject reaches its one authorized operation. Every mismatch blocks before comments or label changes; no plan authorizes a prohibited operation or GitHub permission bypass.

<a id="tst-f01-125"></a>
### 4.19 TST-F01-125 At-most-once Recovery journal and resume

Requirement: [REQ-F01-193](../specs/workflow-spec.md#req-f01-193). Design: [DES-F01-123](../design/runtime-design.md#des-f01-123).

**Setup and action:** Use `tests/test_owner_recovery.py` with exact Intent/Applied fixtures and local attempt state. Cover a successful operation, exact completed retry, Intent-only resume, label-after partial resume through real `apply_recovery` and `read_current_epoch` FakeGitHub reads, lost response before/after persistence for each POST/PUT, duplicate or conflicting records, changed operation plan, and retry after each durable attempted-stage marker. Hold one operation lock and attempt a second same-operation lock; count remote calls on all runs. Run the state-writing cases on Windows as well as POSIX to exercise platform-specific durable replacement.

<a id="ora-f01-125"></a>
#### 4.19.1 ORA-F01-125 Expected result

One exact operation creates at most one Intent, one label PUT, and one Applied. A same-operation concurrent caller fails before GitHub writes. Exact completed state is read-only NOOP. A proven partial state advances only the missing step, and the new Applied is accepted by the ordinary current-epoch reader as the active root. Ambiguous or previously attempted writes are never repeated; duplicate/conflicting history blocks.

<a id="tst-f01-126"></a>
### 4.20 TST-F01-126 Recovery root and quality-gate separation

Requirement: [REQ-F01-194](../specs/workflow-spec.md#req-f01-194), [REQ-F01-195](../specs/workflow-spec.md#req-f01-195), and [REQ-F01-196](../specs/workflow-spec.md#req-f01-196). Design: [DES-F01-124](../design/runtime-design.md#des-f01-124).

**Setup and action:** Use `tests/test_current_epoch.py`, `tests/test_owner_recovery.py`, and `tests/test_p_ases_cli.py`. Read a verified Recovery root as the active Phase generation while preserving epoch origin, historical Binding, old receipts, and predecessor records. Vary missing/mismatched Intent/Applied, old epoch, wrong current ADC, deferred-close association, missing Binding, Phase re-entry, and prohibited merge/Ruleset/Admin/Activation/close operations. Inspect emitted results and assert no normal Phase receipt or quality PASS is created.

<a id="ora-f01-126"></a>
#### 4.20.1 ORA-F01-126 Expected result

Only an exact Recovery Applied pair rooted in the active epoch selects the new start; unmatched or ambiguous records block. Recovery status remains `RECOVERY_AUTHORIZED`/`NOT_RUN`, historical records stay immutable, and no normal receipt or quality gate is reported PASS.

<a id="tst-f01-129"></a>
### 4.21 TST-F01-129 Ordinary-Issue ADC predecessor repair

Requirement: [REQ-F01-197](../specs/workflow-spec.md#req-f01-197). Design: [DES-F01-127](../design/runtime-design.md#des-f01-127).

**Setup and action:** Use `tests/test_adc_intake.py`, `tests/test_owner_authorization.py`, and `tests/test_p_ases_cli.py`. Exercise Issue #128 body-mismatch and missing-comment repair through inspection, canonical plan generation, exact observation revalidation, and publication; retain the same successful contract for Issue #71. Reject bootstrap Issues, #57/#63, multiple/contradicting kind labels, undecided kinds, unhealthy pointer records, duplicate/competing comments, incomplete snapshots, wrong owners, and observation/candidate/plan/scope drift. Count comment POSTs and label writes for every failure and require zero.

<a id="ora-f01-129"></a>
#### 4.21.1 ORA-F01-129 Expected result

Only an exact repair observation for a live canonical ordinary Issue can enter the exact Owner Decision and append-only ADC writer. Issue #71 remains supported, all other valid ordinary Issues use the same route, and every excluded or changed subject blocks before writes.

<a id="tst-f01-130"></a>
### 4.22 TST-F01-130 Historical and current integration scope

Requirement: [REQ-F01-198](../specs/workflow-spec.md#req-f01-198). Design: [DES-F01-128](../design/runtime-design.md#des-f01-128).

**Setup and action:** Use `tests/test_main_integration.py`, `tests/test_checkpoint_schema.py`, and the current continuation fixtures. Read the historical AUTH_V3 83-path marker and Evidence V2 unchanged, then validate the canonical continuation marker and operation ID, exact 88-path ADC allowlist, owner-authored direct predecessor ADC bytes, live Issue/PR/base/branch/epoch/HEAD, and V6 predecessor Binding. Exercise a successful continuation and exact partial resume, checking that the only writes are the current PRBinding V6 successor and Checkpoint V3. Reject malformed or duplicate markers, a changed predecessor or evidence pin, observed-head/path drift, any changed path outside the ADC allowlist, a delete/rename, a non-first-parent descendant, or an altered Issue/PR association before writes.

<a id="ora-f01-130"></a>
#### 4.22.1 ORA-F01-130 Expected result

Historical bytes and their 83-path scope remain unchanged. Current continuation is accepted only for its exact 88-path scope and live subject, reuses the existing Evidence V2, and appends the current Binding and Checkpoint without a new merge, evidence comment, Phase, or Issue write.

<a id="tst-f01-131"></a>
### 4.23 TST-F01-131 Direct-predecessor pins and canonical Recovery

Requirement: [REQ-F01-199](../specs/workflow-spec.md#req-f01-199). Design: [DES-F01-129](../design/runtime-design.md#des-f01-129).

**Setup and action:** Use `tests/test_current_epoch.py`, `tests/test_owner_recovery.py`, and `tests/test_p_ases_cli.py`. Compare the timestamp-continuation marker, four record references, and timestamp policy in direct predecessor #7418631147 byte-for-byte with the successor declaration. Verify no historical ADC traversal or Recovery/bootstrap replay occurs. Exercise the generic Recovery plan/apply path with a separate exact OWNER_RECOVERY decision and inspect the journal/root without promoting its result to a Phase receipt or quality PASS.

<a id="ora-f01-131"></a>
#### 4.23.1 ORA-F01-131 Expected result

Only exact direct-predecessor pins are inherited, historical records and the epoch remain immutable, and Recovery uses the normal authorization boundary. No stale ADC chain is read and no ordinary Phase or quality gate is reported as passed by Recovery.
<a id="issue-85-cumulative-base-advance-tests"></a>
## 5 Issue #85 cumulative Base Advance continuation

<a id="tst-int-001"></a>
<a id="tst-int-001-successive-adc-and-head-edges"></a>
### 5.1 TST-INT-001 Successive ADC and HEAD edges

Requirement: [REQ-INT-001](../specs/runtime-spec.md#req-int-001). Design: [DES-INT-001](../design/runtime-design.md#des-int-001).

For initial PR creation after base advance, test exact live refs, frozen-base ancestry, lost create responses, immutable proof across HEAD/ADC successors, and rejection of divergent or subsequently changed bases. An initial observation must never be treated as merged-base evidence.

**Setup and action:** Use tests/test_main_integration.py, tests/test_current_base_advance.py, tests/test_checkpoint_schema.py, and tests/test_work_execution.py. With real temporary Git commits and a fake GitHub boundary, create two or more successive approved ADC generations and PR HEADs. Bind each continuation to its direct predecessor while keeping the original Evidence V2 bytes and creator-ADC identity fixed. Exercise the full chain, exact partial resume, and current effective-base resolver. Mutate one ADC body, predecessor Binding, Evidence bytes, base edge, branch, path set, commit ancestry, or current HEAD. Also exercise the self-host repair path with a deliberately failing gate implementation and verify that the repaired gate cannot attest its own change.

<a id="ora-int-001"></a>
<a id="ora-int-001-historical-evidence-remains-immutable"></a>
#### 5.1.1 ORA-INT-001 Historical Evidence remains immutable

Each valid continuation appends only its exact current proof and Binding/Checkpoint edge. Historical evidence bytes and their original ADC provenance are identical before and after. Wrong, stale, issue-routed, or non-descendant subjects block without writes; no Issue-number-specific continuation route exists.

For an active execution epoch without a legacy Binding, verify Phase Decision and scope-record digests against the authenticated epoch. Reject changed identity, ADC, branch, or digest, and reject an invalid epoch even if a legacy Binding is present.
