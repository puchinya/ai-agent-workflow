<!-- agent-doc-type: specification -->
<!-- agent-doc-schema: 2 -->
# Portable Workflow Specification

- Historical progress snapshot (before the later #63 exception close): Issue #63 was OPEN at `phase:requirements`. Its then-current ADC comment #6471580482 had SHA-256 `22ec1585a11d9a791eaf9b0e89baf604775e5168b3f5844a290485a7aab5d218`; its Phase V2 Intent/Applied pair was #6472026312/#6472411402. The V3 recovery generations were #6469356263/#6469538910 and #6469619562/#6470070164. PR #64 HEAD immediately before that documentation update was `5d1267f1ba436d3681ea261372aca6ea084a757e`; it had no current-head Independent Review V2, Readiness PASS, or User Review record. This is a retained historical snapshot, not the current Issue state.
- Current reconciliation (2026-11-21): PR #64 is MERGED and Issue #63 is CLOSED under the one-time development exception. This was not normal P-ASES Final Delivery success. Ruleset and Activation V2 work remains with Issue #71.
- Owning Issue: [Issue #7](https://github.com/puchinya/ai-agent-workflow/issues/7)
- Related design: [Workflow design](../design/workflow-design.md)
- Runtime contract: [Runtime specification](runtime-spec.md)

<!-- contents:start -->
**Contents**
- [1 Purpose](#1-purpose)
- [2 Scope](#2-scope)
- [3 Normative requirements](#3-normative-requirements)
  - [3.1 REQ-WF-001 Workflow phases](#31-req-wf-001-workflow-phases)
  - [3.2 REQ-WF-002 Host-managed implementation workspaces](#32-req-wf-002-host-managed-implementation-workspaces)
  - [3.3 REQ-WF-003 Authorization continuity and implementation handoff](#33-req-wf-003-authorization-continuity-and-implementation-handoff)
  - [3.4 REQ-WF-004 Skills](#34-req-wf-004-skills)
  - [3.5 REQ-WF-005 Review and delivery principles](#35-req-wf-005-review-and-delivery-principles)
- [4 REQ-WF-006 Observable behavior](#4-req-wf-006-observable-behavior)
- [5 REQ-WF-007 Error and boundary behavior](#5-req-wf-007-error-and-boundary-behavior)
- [6 REQ-WF-008 Security and privacy](#6-req-wf-008-security-and-privacy)
- [7 P-ASES migration Bootstrap gates](#7-p-ases-migration-bootstrap-gates)
- [8 P-ASES human review and final delivery](#8-p-ases-human-review-and-final-delivery)
  - [8.1 REQ-WF-009 Exact-subject User Review](#81-req-wf-009-exact-subject-user-review)
  - [8.2 REQ-WF-010 Parent Integration and Final Delivery](#82-req-wf-010-parent-integration-and-final-delivery)
- [9 Consumer Activation workflow contract](#9-consumer-activation-workflow-contract)
  - [9.1 REQ-F01-001 Repository boundary](#91-req-f01-001-repository-boundary)
  - [9.2 REQ-F01-003 Append-only approval and Activation history](#92-req-f01-003-append-only-approval-and-activation-history)
  - [9.3 REQ-F01-005 Eligibility by Activation time](#93-req-f01-005-eligibility-by-activation-time)
  - [9.4 REQ-F01-007 Successor Activation](#94-req-f01-007-successor-activation)
  - [9.5 REQ-F01-008 Verified V2 Activation policy](#95-req-f01-008-verified-v2-activation-policy)
  - [9.6 REQ-F01-009 Approved Ruleset management](#96-req-f01-009-approved-ruleset-management)
  - [9.7 REQ-F01-010 Existing Issue preservation](#97-req-f01-010-existing-issue-preservation)
  - [9.8 REQ-F01-011 V2 effective time](#98-req-f01-011-v2-effective-time)
  - [9.9 REQ-F01-012 Activation history prefix](#99-req-f01-012-activation-history-prefix)
  - [9.10 REQ-F01-013 Bootstrap and review gates](#910-req-f01-013-bootstrap-and-review-gates)
  - [9.11 REQ-F01-014 Activation-scoped temporary admin authentication](#911-req-f01-014-activation-scoped-temporary-admin-authentication)
  - [9.12 REQ-F01-015 Owner-authorized decisions and separated operations](#912-req-f01-015-owner-authorized-decisions-and-separated-operations)
  - [9.13 REQ-F01-016 Native Independent Review execution and confidence](#913-req-f01-016-native-independent-review-execution-and-confidence)
  - [9.14 REQ-F01-018 Exact Phase evidence recovery](#914-req-f01-018-exact-phase-evidence-recovery)
  - [9.15 REQ-F01-031 Generic Phase restart authorization](#915-req-f01-031-generic-phase-restart-authorization)
  - [9.16 REQ-F01-032 Eligible Issue and Binding](#916-req-f01-032-eligible-issue-and-binding)
  - [9.17 REQ-F01-033 Append-only Phase restart records](#917-req-f01-033-append-only-phase-restart-records)
  - [9.18 REQ-F01-034 One-shot label transition and recovery](#918-req-f01-034-one-shot-label-transition-and-recovery)
  - [9.19 REQ-F01-035 Active Phase generation](#919-req-f01-035-active-phase-generation)
  - [9.20 REQ-F01-036 Issue #63 compatibility](#920-req-f01-036-issue-63-compatibility)
  - [9.21 REQ-F01-037 ADC is the sole Phase restart approval](#921-req-f01-037-adc-is-the-sole-phase-restart-approval)
  - [9.22 REQ-F01-038 Missing historical Binding provenance](#922-req-f01-038-missing-historical-binding-provenance)
  - [9.23 REQ-F01-039 One-time epoch authorization](#923-req-f01-039-one-time-epoch-authorization)
  - [9.24 REQ-F01-040 Append-only epoch journal](#924-req-f01-040-append-only-epoch-journal)
  - [9.25 REQ-F01-041 One-shot epoch migration](#925-req-f01-041-one-shot-epoch-migration)
  - [9.26 REQ-F01-042 Epoch-2 predecessor migration evidence](#926-req-f01-042-epoch-2-predecessor-migration-evidence)
  - [9.27 REQ-F01-043 Agent-neutral local eligibility](#927-req-f01-043-agent-neutral-local-eligibility)
  - [9.28 REQ-F01-044 Isolated device authentication and complete Admin readback](#928-req-f01-044-isolated-device-authentication-and-complete-admin-readback)
  - [9.29 REQ-F01-045 Separated Ruleset and merge authority](#929-req-f01-045-separated-ruleset-and-merge-authority)
  - [9.30 REQ-F01-046 Compatibility and epoch test coverage](#930-req-f01-046-compatibility-and-epoch-test-coverage)
  - [9.31 REQ-F01-047 Retire the first V1 migration](#931-req-f01-047-retire-the-first-v1-migration)
  - [9.32 REQ-F01-048 Exact V2 marker binding](#932-req-f01-048-exact-v2-marker-binding)
  - [9.33 REQ-F01-049 Distinct V2 Intent and Applied records](#933-req-f01-049-distinct-v2-intent-and-applied-records)
  - [9.34 REQ-F01-050 Partial migration is permanently non-retryable](#934-req-f01-050-partial-migration-is-permanently-non-retryable)
  - [9.35 REQ-F01-051 Fresh Phase evidence before implementation](#935-req-f01-051-fresh-phase-evidence-before-implementation)
  - [9.36 REQ-F01-052 Local Activation V2 implementation scope](#936-req-f01-052-local-activation-v2-implementation-scope)
  - [9.37 REQ-F01-053 Synchronized artifacts and distributions](#937-req-f01-053-synchronized-artifacts-and-distributions)
  - [9.38 REQ-F01-054 Required focused and regression tests](#938-req-f01-054-required-focused-and-regression-tests)
  - [9.39 REQ-F01-067 Epoch-3 predecessor preservation](#939-req-f01-067-epoch-3-predecessor-preservation)
  - [9.40 REQ-F01-068 Canonical Phase artifact impact](#940-req-f01-068-canonical-phase-artifact-impact)
  - [9.41 REQ-F01-069 Frozen migration preflight](#941-req-f01-069-frozen-migration-preflight)
  - [9.42 REQ-F01-070 Exact successor authorization](#942-req-f01-070-exact-successor-authorization)
  - [9.43 REQ-F01-071 One-shot epoch-3 transition and recovery](#943-req-f01-071-one-shot-epoch-3-transition-and-recovery)
  - [9.44 REQ-F01-072 Fresh Phase receipts before implementation](#944-req-f01-072-fresh-phase-receipts-before-implementation)
  - [9.45 REQ-F01-073 Active identity in Readiness evidence](#945-req-f01-073-active-identity-in-readiness-evidence)
  - [9.46 REQ-F01-074 Supersede the prior implementation PR](#946-req-f01-074-supersede-the-prior-implementation-pr)
  - [9.47 REQ-F01-075 Inherited Activation and delivery gates](#947-req-f01-075-inherited-activation-and-delivery-gates)
  - [9.48 REQ-F01-090 Preserve the current execution origin](#948-req-f01-090-preserve-the-current-execution-origin)
  - [9.49 REQ-F01-091 Exact verification-rework authority](#949-req-f01-091-exact-verification-rework-authority)
  - [9.50 REQ-F01-092 Bounded bootstrap commits](#950-req-f01-092-bounded-bootstrap-commits)
  - [9.51 REQ-F01-093 Exact PR #75 subject](#951-req-f01-093-exact-pr-75-subject)
  - [9.52 REQ-F01-094 Fresh exact-head delivery evidence](#952-req-f01-094-fresh-exact-head-delivery-evidence)
  - [9.53 REQ-F01-095 One-shot verification-to-requirements rework](#953-req-f01-095-one-shot-verification-to-requirements-rework)
  - [9.54 REQ-F01-096 Fresh Phase sequence before implementation](#954-req-f01-096-fresh-phase-sequence-before-implementation)
  - [9.55 REQ-F01-097 Separate delivery and Admin gates](#955-req-f01-097-separate-delivery-and-admin-gates)
  - [9.56 REQ-F01-098 Preserve the pending rework operation](#956-req-f01-098-preserve-the-pending-rework-operation)
  - [9.57 REQ-F01-099 Bound the Recovery commit](#957-req-f01-099-bound-the-recovery-commit)
  - [9.58 REQ-F01-100 Verify the successor Recovery authorization](#958-req-f01-100-verify-the-successor-recovery-authorization)
  - [9.59 REQ-F01-101 Continue the exact pending Intent once](#959-req-f01-101-continue-the-exact-pending-intent-once)
  - [9.60 REQ-F01-102 Cover Recovery and no-retry behavior](#960-req-f01-102-cover-recovery-and-no-retry-behavior)
  - [9.61 REQ-F01-103 Require exact-HEAD Recovery gates](#961-req-f01-103-require-exact-head-recovery-gates)
  - [9.62 REQ-F01-104 Resume the approved Phase sequence](#962-req-f01-104-resume-the-approved-phase-sequence)
  - [9.63 REQ-F01-105 Preserve separate delivery and Admin gates](#963-req-f01-105-preserve-separate-delivery-and-admin-gates)
  - [9.64 REQ-F01-106 Preserve the existing phase journal](#964-req-f01-106-preserve-the-existing-phase-journal)
  - [9.65 REQ-F01-107 Bound Applied event and publication time](#965-req-f01-107-bound-applied-event-and-publication-time)
  - [9.66 REQ-F01-108 Permit one timestamp-reader correction commit](#966-req-f01-108-permit-one-timestamp-reader-correction-commit)
  - [9.67 REQ-F01-109 Verify the timestamp-recovery ADC successor](#967-req-f01-109-verify-the-timestamp-recovery-adc-successor)
  - [9.68 REQ-F01-110 Test exact Applied reconciliation without writes](#968-req-f01-110-test-exact-applied-reconciliation-without-writes)
  - [9.69 REQ-F01-111 Gate the exact follow-up HEAD](#969-req-f01-111-gate-the-exact-follow-up-head)
  - [9.70 REQ-F01-112 Resume Phase evidence after reconciliation](#970-req-f01-112-resume-phase-evidence-after-reconciliation)
  - [9.71 REQ-F01-113 Preserve separate authorization boundaries](#971-req-f01-113-preserve-separate-authorization-boundaries)
  - [9.72 REQ-F01-120 Preserve the approved Issue #71 continuation subject](#972-req-f01-120-preserve-the-approved-issue-71-continuation-subject)
  - [9.73 REQ-F01-121 Verify the exact continuation ADC chain and marker](#973-req-f01-121-verify-the-exact-continuation-adc-chain-and-marker)
  - [9.74 REQ-F01-122 Bound the continuation commit lineage](#974-req-f01-122-bound-the-continuation-commit-lineage)
  - [9.75 REQ-F01-123 Test authorization, lineage, and no-write behavior](#975-req-f01-123-test-authorization-lineage-and-no-write-behavior)
  - [9.76 REQ-F01-124 Gate and bind the exact pushed HEAD](#976-req-f01-124-gate-and-bind-the-exact-pushed-head)
  - [9.77 REQ-F01-125 Reconcile before issuing Phase evidence](#977-req-f01-125-reconcile-before-issuing-phase-evidence)
  - [9.78 REQ-F01-126 Declare exact Phase artifact paths](#978-req-f01-126-declare-exact-phase-artifact-paths)
  - [9.79 REQ-F01-127 Preserve operation boundaries](#979-req-f01-127-preserve-operation-boundaries)
  - [9.80 REQ-F01-128 Preserve the exact reader-continuation subject](#980-req-f01-128-preserve-the-exact-reader-continuation-subject)
  - [9.81 REQ-F01-129 Verify the exact approved ADC chain](#981-req-f01-129-verify-the-exact-approved-adc-chain)
  - [9.82 REQ-F01-130 Bound the reader-continuation commit](#982-req-f01-130-bound-the-reader-continuation-commit)
  - [9.83 REQ-F01-131 Repair executable-source traceability](#983-req-f01-131-repair-executable-source-traceability)
  - [9.84 REQ-F01-132 Gate the exact HEAD and resume Phase transitions](#984-req-f01-132-gate-the-exact-head-and-resume-phase-transitions)
  - [9.85 REQ-F01-133 Record the supported execution transition](#985-req-f01-133-record-the-supported-execution-transition)
  - [9.86 REQ-F01-134 Parse the approved Markdown predecessor digest](#986-req-f01-134-parse-the-approved-markdown-predecessor-digest)
  - [9.87 REQ-F01-135 Preserve exact ADC chain and commit segments](#987-req-f01-135-preserve-exact-adc-chain-and-commit-segments)
  - [9.88 REQ-F01-136 Gate the corrected reader before Phase continuation](#988-req-f01-136-gate-the-corrected-reader-before-phase-continuation)
  - [9.89 REQ-F01-137 Preserve the predecessor ADC as immutable history](#989-req-f01-137-preserve-the-predecessor-adc-as-immutable-history)
  - [9.90 REQ-F01-138 Verify approved history without reading historical markers](#990-req-f01-138-verify-approved-history-without-reading-historical-markers)
  - [9.91 REQ-F01-139 Gate approved-history continuation](#991-req-f01-139-gate-approved-history-continuation)
  - [9.92 REQ-F01-140 Verify immutable approved ADC history](#992-req-f01-140-verify-immutable-approved-adc-history)
  - [9.93 REQ-F01-141 Parse only the current ADC authorization](#993-req-f01-141-parse-only-the-current-adc-authorization)
  - [9.94 REQ-F01-142 Preserve bounded continuation and delivery gates](#994-req-f01-142-preserve-bounded-continuation-and-delivery-gates)
  - [9.95 REQ-F01-143 Validate the combined current ADC authorization](#995-req-f01-143-validate-the-combined-current-adc-authorization)
  - [9.96 REQ-F01-144 Validate completed historical Phase receipts](#996-req-f01-144-validate-completed-historical-phase-receipts)
  - [9.97 REQ-F01-145 Reissue only completed predecessor receipts](#997-req-f01-145-reissue-only-completed-predecessor-receipts)
  - [9.98 REQ-F01-146 Make Phase receipt reconciliation idempotent](#998-req-f01-146-make-phase-receipt-reconciliation-idempotent)
  - [9.99 REQ-F01-147 Gate the bounded continuation and advance normally](#999-req-f01-147-gate-the-bounded-continuation-and-advance-normally)
  - [9.100 REQ-F01-148 Verify Issue #71 solo-owner identity](#9100-req-f01-148-verify-issue-71-solo-owner-identity)
  - [9.101 REQ-F01-149 Bind the Issue #71 User Review plan](#9101-req-f01-149-bind-the-issue-71-user-review-plan)
  - [9.102 REQ-F01-150 Preserve exact append-only User Review decisions](#9102-req-f01-150-preserve-exact-append-only-user-review-decisions)
  - [9.103 REQ-F01-151 Start User Review and leave its decision pending](#9103-req-f01-151-start-user-review-and-leave-its-decision-pending)
  - [9.104 REQ-F01-152 Enforce the authorization exclusions](#9104-req-f01-152-enforce-the-authorization-exclusions)
  - [9.105 REQ-F01-165 Verify the current ADC and direct predecessor declaration](#9105-req-f01-165-verify-the-current-adc-and-direct-predecessor-declaration)
  - [9.106 REQ-F01-166 Apply one strict history rule to every generation](#9106-req-f01-166-apply-one-strict-history-rule-to-every-generation)
  - [9.107 REQ-F01-167 Verify authorized historical commit segments generically](#9107-req-f01-167-verify-authorized-historical-commit-segments-generically)
  - [9.108 REQ-F01-170 Accept every valid post-rework phase label](#9108-req-f01-170-accept-every-valid-post-rework-phase-label)
  - [9.109 REQ-F01-171 Batch current ADC pointer snapshots without weakening validation](#9109-req-f01-171-batch-current-adc-pointer-snapshots-without-weakening-validation)
  - [9.110 REQ-F01-172 Preserve V2 and apply one exact V3 phase-rework generation](#9110-req-f01-172-preserve-v2-and-apply-one-exact-v3-phase-rework-generation)
  - [9.111 REQ-F01-173 Apply one event/publication window to V2 and V3](#9111-req-f01-173-apply-one-eventpublication-window-to-v2-and-v3)
  - [9.112 REQ-F01-174 Validate the immutable V3 origin and active pair](#9112-req-f01-174-validate-the-immutable-v3-origin-and-active-pair)
  - [9.113 REQ-F01-175 Bound the successor commit and Phase continuation](#9113-req-f01-175-bound-the-successor-commit-and-phase-continuation)
  - [9.114 REQ-F01-176 Reuse exact verified ADC ranges within one command](#9114-req-f01-176-reuse-exact-verified-adc-ranges-within-one-command)
  - [9.115 REQ-F01-177 Bound GitHub API child execution](#9115-req-f01-177-bound-github-api-child-execution)
  - [9.116 REQ-F01-178 Parse the current continuation marker by schema](#9116-req-f01-178-parse-the-current-continuation-marker-by-schema)
  - [9.117 REQ-F01-179 Share history validation across nested lifecycle readers](#9117-req-f01-179-share-history-validation-across-nested-lifecycle-readers)
- [10 Issue #79 — bounded verification correction requirements](#10-issue-79-bounded-verification-correction-requirements)
  - [10.1 9.118 REQ-F01-180 Keep the frozen origin and effective base distinct](#101-9118-req-f01-180-keep-the-frozen-origin-and-effective-base-distinct)
  - [10.2 9.119 REQ-F01-181 Bind one exact main integration authorization](#102-9119-req-f01-181-bind-one-exact-main-integration-authorization)
  - [10.3 9.120 REQ-F01-182 Validate integration evidence read-only](#103-9120-req-f01-182-validate-integration-evidence-read-only)
  - [10.4 9.121 REQ-F01-183 Write main integration records once](#104-9121-req-f01-183-write-main-integration-records-once)
  - [10.5 9.122 REQ-F01-184 Share one verified effective-base resolver](#105-9122-req-f01-184-share-one-verified-effective-base-resolver)
  - [10.6 9.123 REQ-F01-185 Bind checkpoints, Verification, and delivery](#106-9123-req-f01-185-bind-checkpoints-verification-and-delivery)
  - [10.7 9.124 REQ-F01-186 Require separate authorization for later base changes](#107-9124-req-f01-186-require-separate-authorization-for-later-base-changes)
  - [10.8 9.125 REQ-F01-187 Resolve the effective base without changing Activation](#108-9125-req-f01-187-resolve-the-effective-base-without-changing-activation)
  - [10.9 9.126 REQ-F01-188 Block invalid integration before writing](#109-9126-req-f01-188-block-invalid-integration-before-writing)
  - [10.10 9.127 REQ-F01-189 Enforce the exact edit allowlist](#1010-9127-req-f01-189-enforce-the-exact-edit-allowlist)
  - [10.11 9.128 REQ-F01-190 Test the complete integration lifecycle](#1011-9128-req-f01-190-test-the-complete-integration-lifecycle)
  - [10.12 10.1 REQ-F79-001 Bounded phase correction](#1012-101-req-f79-001-bounded-phase-correction)
  - [10.13 10.2 REQ-F79-002 Immutable correction history](#1013-102-req-f79-002-immutable-correction-history)
  - [10.14 10.3 REQ-F79-003 Current-HEAD progress and evidence](#1014-103-req-f79-003-current-head-progress-and-evidence)
  - [10.15 10.4 REQ-F79-004 Review triage](#1015-104-req-f79-004-review-triage)
  - [10.16 10.5 REQ-F79-005 User Review boundary](#1016-105-req-f79-005-user-review-boundary)
  - [10.17 10.6 REQ-F79-006 Explicit ordinary merge authority](#1017-106-req-f79-006-explicit-ordinary-merge-authority)
  - [10.18 10.7 REQ-F79-007 Contract and distribution synchronization](#1018-107-req-f79-007-contract-and-distribution-synchronization)
  - [10.19 9.129 REQ-F01-191 Create a read-only generic Owner Recovery plan](#1019-9129-req-f01-191-create-a-read-only-generic-owner-recovery-plan)
  - [10.20 9.130 REQ-F01-192 Revalidate Owner Recovery before writing](#1020-9130-req-f01-192-revalidate-owner-recovery-before-writing)
  - [10.21 9.131 REQ-F01-193 Journal Recovery operations at most once](#1021-9131-req-f01-193-journal-recovery-operations-at-most-once)
  - [10.22 9.132 REQ-F01-194 Represent Recovery as a new active start](#1022-9132-req-f01-194-represent-recovery-as-a-new-active-start)
  - [10.23 9.133 REQ-F01-195 Keep Recovery authority separate from quality gates](#1023-9133-req-f01-195-keep-recovery-authority-separate-from-quality-gates)
  - [10.24 9.134 REQ-F01-196 Test Recovery failures and boundaries](#1024-9134-req-f01-196-test-recovery-failures-and-boundaries)
  - [10.25 9.135 REQ-F01-197 Repair ADC predecessors for ordinary Issues](#1025-9135-req-f01-197-repair-adc-predecessors-for-ordinary-issues)
  - [10.26 9.136 REQ-F01-198 Separate historical and current integration scopes](#1026-9136-req-f01-198-separate-historical-and-current-integration-scopes)
  - [10.27 9.137 REQ-F01-199 Use direct predecessor pins and canonical Recovery](#1027-9137-req-f01-199-use-direct-predecessor-pins-and-canonical-recovery)
  - [10.28 9.138 REQ-F01-200 Preflight ADC scope before owner authorization](#1028-9138-req-f01-200-preflight-adc-scope-before-owner-authorization)
  - [10.29 9.139 REQ-F01-201 Enforce approved editable path scope](#1029-9139-req-f01-201-enforce-approved-editable-path-scope)
  - [10.30 9.140 REQ-F01-202 Re-establish predecessor receipts for a successor ADC](#1030-9140-req-f01-202-re-establish-predecessor-receipts-for-a-successor-adc)
  - [10.31 9.141 REQ-F01-203 Record bounded implementation scope](#1031-9141-req-f01-203-record-bounded-implementation-scope)
- [11 Issue #81 — standard-host Owner authorization](#11-issue-81-standard-host-owner-authorization)
  - [11.1 REQ-OAC-001 Direct same-conversation approval](#111-req-oac-001-direct-same-conversation-approval)
  - [11.2 REQ-OAC-002 Operator-reported evidence boundary](#112-req-oac-002-operator-reported-evidence-boundary)
  - [11.3 REQ-OAC-003 Exact plan and live subject validation](#113-req-oac-003-exact-plan-and-live-subject-validation)
  - [11.4 REQ-OAC-004 Separate operation authority and versioned carriers](#114-req-oac-004-separate-operation-authority-and-versioned-carriers)
  - [11.5 REQ-OAC-005 Single-use writes and recovery](#115-req-oac-005-single-use-writes-and-recovery)
  - [11.6 REQ-OAC-006 Standard-host availability](#116-req-oac-006-standard-host-availability)
  - [11.7 REQ-OAC-007 Exact User Review rework decision](#117-req-oac-007-exact-user-review-rework-decision)
  - [11.8 REQ-OAC-008 Legacy recovery compatibility](#118-req-oac-008-legacy-recovery-compatibility)
  - [11.9 REQ-OAC-009 Self-host bootstrap](#119-req-oac-009-self-host-bootstrap)
  - [11.10 REQ-OAC-010 Recovery after a recorded V5 decision](#1110-req-oac-010-recovery-after-a-recorded-v5-decision)
  - [11.11 REQ-OAC-011 Exact Owner Recovery approval](#1111-req-oac-011-exact-owner-recovery-approval)
  - [11.12 REQ-OAC-012 Recovery authority remains limited](#1112-req-oac-012-recovery-authority-remains-limited)
- [12 Issue #85 Isolated consumer acceptance and documentation](#12-issue-85-isolated-consumer-acceptance-and-documentation)
  - [12.1 REQ-E2E-001 Isolated two-Issue consumer acceptance](#121-req-e2e-001-isolated-two-issue-consumer-acceptance)
  - [12.2 Issue #85 documentation acceptance](#122-issue-85-documentation-acceptance)
- [13 Issues without labels](#13-issues-without-labels)
  - [13.1 REQ-KIND-001 Issue kind from native relations](#131-req-kind-001-issue-kind-from-native-relations)
  - [13.2 REQ-KIND-002 Optional kind labels](#132-req-kind-002-optional-kind-labels)
  - [13.3 REQ-KIND-003 First phase without a label](#133-req-kind-003-first-phase-without-a-label)
  - [13.4 REQ-KIND-004 Approval without labels](#134-req-kind-004-approval-without-labels)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
- [REQ-WF-001](#req-wf-001) — 3.1 REQ-WF-001 Workflow phases
- [REQ-WF-002](#req-wf-002) — 3.2 REQ-WF-002 Host-managed implementation workspaces
- [REQ-WF-003](#req-wf-003) — 3.3 REQ-WF-003 Authorization continuity and implementation handoff
- [REQ-WF-004](#req-wf-004) — 3.4 REQ-WF-004 Skills
- [REQ-WF-005](#req-wf-005) — 3.5 REQ-WF-005 Review and delivery principles
- [REQ-WF-006](#req-wf-006) — 4 REQ-WF-006 Observable behavior
- [REQ-WF-007](#req-wf-007) — 5 REQ-WF-007 Error and boundary behavior
- [REQ-WF-008](#req-wf-008) — 6 REQ-WF-008 Security and privacy
- [REQ-WF-009](#req-wf-009) — 8.1 REQ-WF-009 Exact-subject User Review
- [REQ-WF-010](#req-wf-010) — 8.2 REQ-WF-010 Parent Integration and Final Delivery
- [REQ-F01-001](#req-f01-001) — 9.1 REQ-F01-001 Repository boundary
- [REQ-F01-003](#req-f01-003) — 9.2 REQ-F01-003 Append-only approval and Activation history
- [REQ-F01-005](#req-f01-005) — 9.3 REQ-F01-005 Eligibility by Activation time
- [REQ-F01-007](#req-f01-007) — 9.4 REQ-F01-007 Successor Activation
- [REQ-F01-008](#req-f01-008) — 9.5 REQ-F01-008 Verified V2 Activation policy
- [REQ-F01-009](#req-f01-009) — 9.6 REQ-F01-009 Approved Ruleset management
- [REQ-F01-010](#req-f01-010) — 9.7 REQ-F01-010 Existing Issue preservation
- [REQ-F01-011](#req-f01-011) — 9.8 REQ-F01-011 V2 effective time
- [REQ-F01-012](#req-f01-012) — 9.9 REQ-F01-012 Activation history prefix
- [REQ-F01-013](#req-f01-013) — 9.10 REQ-F01-013 Bootstrap and review gates
- [REQ-F01-014](#req-f01-014) — 9.11 REQ-F01-014 Activation-scoped temporary admin authentication
- [REQ-F01-015](#req-f01-015) — 9.12 REQ-F01-015 Owner-authorized decisions and separated operations
- [REQ-F01-016](#req-f01-016) — 9.13 REQ-F01-016 Native Independent Review execution and confidence
- [REQ-F01-018](#req-f01-018) — 9.14 REQ-F01-018 Exact Phase evidence recovery
- [REQ-F01-031](#req-f01-031) — 9.15 REQ-F01-031 Generic Phase restart authorization
- [REQ-F01-032](#req-f01-032) — 9.16 REQ-F01-032 Eligible Issue and Binding
- [REQ-F01-033](#req-f01-033) — 9.17 REQ-F01-033 Append-only Phase restart records
- [REQ-F01-034](#req-f01-034) — 9.18 REQ-F01-034 One-shot label transition and recovery
- [REQ-F01-035](#req-f01-035) — 9.19 REQ-F01-035 Active Phase generation
- [REQ-F01-036](#req-f01-036) — 9.20 REQ-F01-036 Issue #63 compatibility
- [REQ-F01-037](#req-f01-037) — 9.21 REQ-F01-037 ADC is the sole Phase restart approval
- [REQ-F01-038](#req-f01-038) — 9.22 REQ-F01-038 Missing historical Binding provenance
- [REQ-F01-039](#req-f01-039) — 9.23 REQ-F01-039 One-time epoch authorization
- [REQ-F01-040](#req-f01-040) — 9.24 REQ-F01-040 Append-only epoch journal
- [REQ-F01-041](#req-f01-041) — 9.25 REQ-F01-041 One-shot epoch migration
- [REQ-F01-042](#req-f01-042) — 9.26 REQ-F01-042 Epoch-2 predecessor migration evidence
- [REQ-F01-043](#req-f01-043) — 9.27 REQ-F01-043 Agent-neutral local eligibility
- [REQ-F01-044](#req-f01-044) — 9.28 REQ-F01-044 Isolated device authentication and complete Admin readback
- [REQ-F01-045](#req-f01-045) — 9.29 REQ-F01-045 Separated Ruleset and merge authority
- [REQ-F01-046](#req-f01-046) — 9.30 REQ-F01-046 Compatibility and epoch test coverage
- [REQ-F01-047](#req-f01-047) — 9.31 REQ-F01-047 Retire the first V1 migration
- [REQ-F01-048](#req-f01-048) — 9.32 REQ-F01-048 Exact V2 marker binding
- [REQ-F01-049](#req-f01-049) — 9.33 REQ-F01-049 Distinct V2 Intent and Applied records
- [REQ-F01-050](#req-f01-050) — 9.34 REQ-F01-050 Partial migration is permanently non-retryable
- [REQ-F01-051](#req-f01-051) — 9.35 REQ-F01-051 Fresh Phase evidence before implementation
- [REQ-F01-052](#req-f01-052) — 9.36 REQ-F01-052 Local Activation V2 implementation scope
- [REQ-F01-053](#req-f01-053) — 9.37 REQ-F01-053 Synchronized artifacts and distributions
- [REQ-F01-054](#req-f01-054) — 9.38 REQ-F01-054 Required focused and regression tests
- [REQ-F01-067](#req-f01-067) — 9.39 REQ-F01-067 Epoch-3 predecessor preservation
- [REQ-F01-068](#req-f01-068) — 9.40 REQ-F01-068 Canonical Phase artifact impact
- [REQ-F01-069](#req-f01-069) — 9.41 REQ-F01-069 Frozen migration preflight
- [REQ-F01-070](#req-f01-070) — 9.42 REQ-F01-070 Exact successor authorization
- [REQ-F01-071](#req-f01-071) — 9.43 REQ-F01-071 One-shot epoch-3 transition and recovery
- [REQ-F01-072](#req-f01-072) — 9.44 REQ-F01-072 Fresh Phase receipts before implementation
- [REQ-F01-073](#req-f01-073) — 9.45 REQ-F01-073 Active identity in Readiness evidence
- [REQ-F01-074](#req-f01-074) — 9.46 REQ-F01-074 Supersede the prior implementation PR
- [REQ-F01-075](#req-f01-075) — 9.47 REQ-F01-075 Inherited Activation and delivery gates
- [REQ-F01-090](#req-f01-090) — 9.48 REQ-F01-090 Preserve the current execution origin
- [REQ-F01-091](#req-f01-091) — 9.49 REQ-F01-091 Exact verification-rework authority
- [REQ-F01-092](#req-f01-092) — 9.50 REQ-F01-092 Bounded bootstrap commits
- [REQ-F01-093](#req-f01-093) — 9.51 REQ-F01-093 Exact PR #75 subject
- [REQ-F01-094](#req-f01-094) — 9.52 REQ-F01-094 Fresh exact-head delivery evidence
- [REQ-F01-095](#req-f01-095) — 9.53 REQ-F01-095 One-shot verification-to-requirements rework
- [REQ-F01-096](#req-f01-096) — 9.54 REQ-F01-096 Fresh Phase sequence before implementation
- [REQ-F01-097](#req-f01-097) — 9.55 REQ-F01-097 Separate delivery and Admin gates
- [REQ-F01-098](#req-f01-098) — 9.56 REQ-F01-098 Preserve the pending rework operation
- [REQ-F01-099](#req-f01-099) — 9.57 REQ-F01-099 Bound the Recovery commit
- [REQ-F01-100](#req-f01-100) — 9.58 REQ-F01-100 Verify the successor Recovery authorization
- [REQ-F01-101](#req-f01-101) — 9.59 REQ-F01-101 Continue the exact pending Intent once
- [REQ-F01-102](#req-f01-102) — 9.60 REQ-F01-102 Cover Recovery and no-retry behavior
- [REQ-F01-103](#req-f01-103) — 9.61 REQ-F01-103 Require exact-HEAD Recovery gates
- [REQ-F01-104](#req-f01-104) — 9.62 REQ-F01-104 Resume the approved Phase sequence
- [REQ-F01-105](#req-f01-105) — 9.63 REQ-F01-105 Preserve separate delivery and Admin gates
- [REQ-F01-106](#req-f01-106) — 9.64 REQ-F01-106 Preserve the existing phase journal
- [REQ-F01-107](#req-f01-107) — 9.65 REQ-F01-107 Bound Applied event and publication time
- [REQ-F01-108](#req-f01-108) — 9.66 REQ-F01-108 Permit one timestamp-reader correction commit
- [REQ-F01-109](#req-f01-109) — 9.67 REQ-F01-109 Verify the timestamp-recovery ADC successor
- [REQ-F01-110](#req-f01-110) — 9.68 REQ-F01-110 Test exact Applied reconciliation without writes
- [REQ-F01-111](#req-f01-111) — 9.69 REQ-F01-111 Gate the exact follow-up HEAD
- [REQ-F01-112](#req-f01-112) — 9.70 REQ-F01-112 Resume Phase evidence after reconciliation
- [REQ-F01-113](#req-f01-113) — 9.71 REQ-F01-113 Preserve separate authorization boundaries
- [REQ-F01-120](#req-f01-120) — 9.72 REQ-F01-120 Preserve the approved Issue #71 continuation subject
- [REQ-F01-121](#req-f01-121) — 9.73 REQ-F01-121 Verify the exact continuation ADC chain and marker
- [REQ-F01-122](#req-f01-122) — 9.74 REQ-F01-122 Bound the continuation commit lineage
- [REQ-F01-123](#req-f01-123) — 9.75 REQ-F01-123 Test authorization, lineage, and no-write behavior
- [REQ-F01-124](#req-f01-124) — 9.76 REQ-F01-124 Gate and bind the exact pushed HEAD
- [REQ-F01-125](#req-f01-125) — 9.77 REQ-F01-125 Reconcile before issuing Phase evidence
- [REQ-F01-126](#req-f01-126) — 9.78 REQ-F01-126 Declare exact Phase artifact paths
- [REQ-F01-127](#req-f01-127) — 9.79 REQ-F01-127 Preserve operation boundaries
- [REQ-F01-128](#req-f01-128) — 9.80 REQ-F01-128 Preserve the exact reader-continuation subject
- [REQ-F01-129](#req-f01-129) — 9.81 REQ-F01-129 Verify the exact approved ADC chain
- [REQ-F01-130](#req-f01-130) — 9.82 REQ-F01-130 Bound the reader-continuation commit
- [REQ-F01-131](#req-f01-131) — 9.83 REQ-F01-131 Repair executable-source traceability
- [REQ-F01-132](#req-f01-132) — 9.84 REQ-F01-132 Gate the exact HEAD and resume Phase transitions
- [REQ-F01-133](#req-f01-133) — 9.85 REQ-F01-133 Record the supported execution transition
- [REQ-F01-134](#req-f01-134) — 9.86 REQ-F01-134 Parse the approved Markdown predecessor digest
- [REQ-F01-135](#req-f01-135) — 9.87 REQ-F01-135 Preserve exact ADC chain and commit segments
- [REQ-F01-136](#req-f01-136) — 9.88 REQ-F01-136 Gate the corrected reader before Phase continuation
- [REQ-F01-137](#req-f01-137) — 9.89 REQ-F01-137 Preserve the predecessor ADC as immutable history
- [REQ-F01-138](#req-f01-138) — 9.90 REQ-F01-138 Verify approved history without reading historical markers
- [REQ-F01-139](#req-f01-139) — 9.91 REQ-F01-139 Gate approved-history continuation
- [REQ-F01-140](#req-f01-140) — 9.92 REQ-F01-140 Verify immutable approved ADC history
- [REQ-F01-141](#req-f01-141) — 9.93 REQ-F01-141 Parse only the current ADC authorization
- [REQ-F01-142](#req-f01-142) — 9.94 REQ-F01-142 Preserve bounded continuation and delivery gates
- [REQ-F01-143](#req-f01-143) — 9.95 REQ-F01-143 Validate the combined current ADC authorization
- [REQ-F01-144](#req-f01-144) — 9.96 REQ-F01-144 Validate completed historical Phase receipts
- [REQ-F01-145](#req-f01-145) — 9.97 REQ-F01-145 Reissue only completed predecessor receipts
- [REQ-F01-146](#req-f01-146) — 9.98 REQ-F01-146 Make Phase receipt reconciliation idempotent
- [REQ-F01-147](#req-f01-147) — 9.99 REQ-F01-147 Gate the bounded continuation and advance normally
- [REQ-F01-148](#req-f01-148) — 9.100 REQ-F01-148 Verify Issue #71 solo-owner identity
- [REQ-F01-149](#req-f01-149) — 9.101 REQ-F01-149 Bind the Issue #71 User Review plan
- [REQ-F01-150](#req-f01-150) — 9.102 REQ-F01-150 Preserve exact append-only User Review decisions
- [REQ-F01-151](#req-f01-151) — 9.103 REQ-F01-151 Start User Review and leave its decision pending
- [REQ-F01-152](#req-f01-152) — 9.104 REQ-F01-152 Enforce the authorization exclusions
- [REQ-F01-165](#req-f01-165) — 9.105 REQ-F01-165 Verify the current ADC and direct predecessor declaration
- [REQ-F01-166](#req-f01-166) — 9.106 REQ-F01-166 Apply one strict history rule to every generation
- [REQ-F01-167](#req-f01-167) — 9.107 REQ-F01-167 Verify authorized historical commit segments generically
- [REQ-F01-170](#req-f01-170) — 9.108 REQ-F01-170 Accept every valid post-rework phase label
- [REQ-F01-171](#req-f01-171) — 9.109 REQ-F01-171 Batch current ADC pointer snapshots without weakening validation
- [REQ-F01-172](#req-f01-172) — 9.110 REQ-F01-172 Preserve V2 and apply one exact V3 phase-rework generation
- [REQ-F01-173](#req-f01-173) — 9.111 REQ-F01-173 Apply one event/publication window to V2 and V3
- [REQ-F01-174](#req-f01-174) — 9.112 REQ-F01-174 Validate the immutable V3 origin and active pair
- [REQ-F01-175](#req-f01-175) — 9.113 REQ-F01-175 Bound the successor commit and Phase continuation
- [REQ-F01-176](#req-f01-176) — 9.114 REQ-F01-176 Reuse exact verified ADC ranges within one command
- [REQ-F01-177](#req-f01-177) — 9.115 REQ-F01-177 Bound GitHub API child execution
- [REQ-F01-178](#req-f01-178) — 9.116 REQ-F01-178 Parse the current continuation marker by schema
- [REQ-F01-179](#req-f01-179) — 9.117 REQ-F01-179 Share history validation across nested lifecycle readers
- [REQ-F01-180](#req-f01-180) — 10.1 9.118 REQ-F01-180 Keep the frozen origin and effective base distinct
- [REQ-F01-181](#req-f01-181) — 10.2 9.119 REQ-F01-181 Bind one exact main integration authorization
- [REQ-F01-182](#req-f01-182) — 10.3 9.120 REQ-F01-182 Validate integration evidence read-only
- [REQ-F01-183](#req-f01-183) — 10.4 9.121 REQ-F01-183 Write main integration records once
- [REQ-F01-184](#req-f01-184) — 10.5 9.122 REQ-F01-184 Share one verified effective-base resolver
- [REQ-F01-185](#req-f01-185) — 10.6 9.123 REQ-F01-185 Bind checkpoints, Verification, and delivery
- [REQ-F01-186](#req-f01-186) — 10.7 9.124 REQ-F01-186 Require separate authorization for later base changes
- [REQ-F01-187](#req-f01-187) — 10.8 9.125 REQ-F01-187 Resolve the effective base without changing Activation
- [REQ-F01-188](#req-f01-188) — 10.9 9.126 REQ-F01-188 Block invalid integration before writing
- [REQ-F01-189](#req-f01-189) — 10.10 9.127 REQ-F01-189 Enforce the exact edit allowlist
- [REQ-F01-190](#req-f01-190) — 10.11 9.128 REQ-F01-190 Test the complete integration lifecycle
- [REQ-F79-001](#req-f79-001) — 10.12 10.1 REQ-F79-001 Bounded phase correction
- [REQ-F79-002](#req-f79-002) — 10.13 10.2 REQ-F79-002 Immutable correction history
- [REQ-F79-003](#req-f79-003) — 10.14 10.3 REQ-F79-003 Current-HEAD progress and evidence
- [REQ-F79-004](#req-f79-004) — 10.15 10.4 REQ-F79-004 Review triage
- [REQ-F79-005](#req-f79-005) — 10.16 10.5 REQ-F79-005 User Review boundary
- [REQ-F79-006](#req-f79-006) — 10.17 10.6 REQ-F79-006 Explicit ordinary merge authority
- [REQ-F79-007](#req-f79-007) — 10.18 10.7 REQ-F79-007 Contract and distribution synchronization
- [REQ-F01-191](#req-f01-191) — 10.19 9.129 REQ-F01-191 Create a read-only generic Owner Recovery plan
- [REQ-F01-192](#req-f01-192) — 10.20 9.130 REQ-F01-192 Revalidate Owner Recovery before writing
- [REQ-F01-193](#req-f01-193) — 10.21 9.131 REQ-F01-193 Journal Recovery operations at most once
- [REQ-F01-194](#req-f01-194) — 10.22 9.132 REQ-F01-194 Represent Recovery as a new active start
- [REQ-F01-195](#req-f01-195) — 10.23 9.133 REQ-F01-195 Keep Recovery authority separate from quality gates
- [REQ-F01-196](#req-f01-196) — 10.24 9.134 REQ-F01-196 Test Recovery failures and boundaries
- [REQ-F01-197](#req-f01-197) — 10.25 9.135 REQ-F01-197 Repair ADC predecessors for ordinary Issues
- [REQ-F01-198](#req-f01-198) — 10.26 9.136 REQ-F01-198 Separate historical and current integration scopes
- [REQ-F01-199](#req-f01-199) — 10.27 9.137 REQ-F01-199 Use direct predecessor pins and canonical Recovery
- [REQ-F01-200](#req-f01-200) — 10.28 9.138 REQ-F01-200 Preflight ADC scope before owner authorization
- [REQ-F01-201](#req-f01-201) — 10.29 9.139 REQ-F01-201 Enforce approved editable path scope
- [REQ-F01-202](#req-f01-202) — 10.30 9.140 REQ-F01-202 Re-establish predecessor receipts for a successor ADC
- [REQ-F01-203](#req-f01-203) — 10.31 9.141 REQ-F01-203 Record bounded implementation scope
- [REQ-OAC-001](#req-oac-001) — 11.1 REQ-OAC-001 Direct same-conversation approval
- [REQ-OAC-002](#req-oac-002) — 11.2 REQ-OAC-002 Operator-reported evidence boundary
- [REQ-OAC-003](#req-oac-003) — 11.3 REQ-OAC-003 Exact plan and live subject validation
- [REQ-OAC-004](#req-oac-004) — 11.4 REQ-OAC-004 Separate operation authority and versioned carriers
- [REQ-OAC-005](#req-oac-005) — 11.5 REQ-OAC-005 Single-use writes and recovery
- [REQ-OAC-006](#req-oac-006) — 11.6 REQ-OAC-006 Standard-host availability
- [REQ-OAC-007](#req-oac-007) — 11.7 REQ-OAC-007 Exact User Review rework decision
- [REQ-OAC-008](#req-oac-008) — 11.8 REQ-OAC-008 Legacy recovery compatibility
- [REQ-OAC-009](#req-oac-009) — 11.9 REQ-OAC-009 Self-host bootstrap
- [REQ-OAC-010](#req-oac-010) — 11.10 REQ-OAC-010 Recovery after a recorded V5 decision
- [REQ-OAC-011](#req-oac-011) — 11.11 REQ-OAC-011 Exact Owner Recovery approval
- [REQ-OAC-012](#req-oac-012) — 11.12 REQ-OAC-012 Recovery authority remains limited
- [REQ-E2E-001](#req-e2e-001) — 12.1 REQ-E2E-001 Isolated two-Issue consumer acceptance
- [REQ-KIND-001](#req-kind-001) — 13.1 REQ-KIND-001 Issue kind from native relations
- [REQ-KIND-002](#req-kind-002) — 13.2 REQ-KIND-002 Optional kind labels
- [REQ-KIND-003](#req-kind-003) — 13.3 REQ-KIND-003 First phase without a label
- [REQ-KIND-004](#req-kind-004) — 13.4 REQ-KIND-004 Approval without labels
<!-- heading-map:end -->


<a id="purpose"></a>
## 1 Purpose

Define the reusable development workflow shared by OpenAI/Codex, Claude Code, and Google Antigravity 2.0. The product provides workflow behavior and deterministic local tools; it does not scaffold application source or synchronize projects with another repository.

<a id="scope"></a>
## 2 Scope

The repository owns exactly 17 canonical Skills, shared standards and templates, ADC and Issue workflows, immutable verification and acceptance evidence, audit and user review, delivery gates, project/context readback, deterministic documentation validation, and host-specific packages. The current public CLI uses the `project`, `context`, `adc`, `issue`, `docs`, `work`, `pr`, `verification`, `acceptance`, `audit`, `user-review`, and `delivery` namespaces. A consumer project owns its source, `.agent/project.json`, Issue-specific artifacts, and verification commands.

The product does not own a service, database, daemon, GUI, project-template repository, source synchronization, automatic semantic document rewriting, stack-wide detectors, or existing-consumer migration.

Legacy note: the historical procedures retained in Section 3 are reference material only, except for the current Skill inventory in §3.4. Retired flat CLI commands and the ten-Skill workflow are superseded by the current P-ASES route table and canonical Skill source under `workflow/skills/`.

<a id="normative-requirements"></a>
## 3 Normative requirements

<a id="req-wf-001"></a>
<a id="req-wf-001-workflow-phases"></a>
### 3.1 REQ-WF-001 Workflow phases

Single and child Issues use `requirements -> [specification] -> [design] -> ready -> execution -> verification -> user-review -> closed`. Specification is required when observable product behavior is being decided or changed; design is required when a material technical decision is being made. Each omitted phase has its own explicit reason. The only skip edges are `requirements -> design`, `specification -> ready`, and `requirements -> ready` (the last requires separate specification and design reasons). The parent lifecycle is separate: `requirements -> ready -> execution -> integration -> user-review -> closed`. An ordinary single/child Issue may also perform the one ADC-authorized `execution -> requirements` recovery edge defined by REQ-F01-031–037; it creates a new active Phase evidence generation and does not rewrite prior receipts.

The native GitHub Issue relations are the source of Issue kind ([REQ-KIND-001](#req-kind-001)), and a `kind:*` label is optional ([REQ-KIND-002](#req-kind-002)). Each open Issue has at most one `phase:*` label and at most one `attention:*` label. An open Issue without a `phase:*` label is in `requirements` until P-ASES records its first transition ([REQ-KIND-003](#req-kind-003)). A new child Issue is created with `phase:requirements` and without a `kind:*` label. A backward phase transition is allowed only through the exact typed authorization in the current approved ADC and the append-only recovery procedure in REQ-F01-031–037; ordinary phase advancement remains forward-only. Parent #26 and fixed Bootstrap Issues #27–#32 retain their migration treatment and are not rewritten by the normal lifecycle gate. `closed` describes the actual closed GitHub Issue after an authorized merge; it is not a GitHub `phase:closed` label.

An Issue is the authority for a work item. Repository-changing work begins from an owning Issue, one dedicated feature branch, its frozen work binding, and its current approved ADC. The ADC scopes the work; it does not replace product specifications, design, or independent tests. The approved ADC is the approval authority for the decisions recorded in it. A phase decision comment is only a technical receipt bound to that ADC generation, the actual Issue kind, frozen base/branch/worktree, branch commit, document bytes, and any independent skip reasons.

The supported `ExecutionBinding` format is strict: each binding row contains the current nine fields, including `branch_ref`; the append-only history wrapper contains rows in that same format. An older eight-field row is outside the supported contract and may be rejected by read/resume commands. Callers must not assume compatibility, branch inference, migration, or automatic rewrite.

At a specification, design, or ready boundary, the runtime records a canonical `PASES_PHASE_DECISION_V1` Issue comment. Its payload binds the repository and Issue, verified kind and phase pair, approved ADC comment ID and digest (the receipt generation), branch ref and commit SHA, sorted document role/path/SHA-256 entries, and explicit skip reasons. The frozen execution binding must match the Issue, repository, ADC, dedicated branch, base, and worktree; current HEAD must descend from its frozen base. A new approved ADC generation appends a binding record without changing that frozen tuple. Each transition validates only the artifacts needed through that stage: specification validates its declared specification; design validates its declared design and the completed specification receipt/artifacts when specification was not skipped; ready validates the required prior receipt chain plus the declared specification/design/test-Oracle artifacts. A document digest is read from a regular file in the branch commit tree and checked against its bytes; uncommitted working-tree content is not evidence. Before `ready`, the approved ADC must declare test impact; each requirement must resolve through `REQ`, `DES`, `ORA`, and `TST` links whose canonical targets exist in that same commit, contain the linked anchors, and match the ADC impact or an explicit unchanged decision; every linked executable test source must also exist in that commit. The test source may be an intentionally failing scaffold: `ready` verifies its committed identity and path, not a passing test result. The test case and independent Oracle are fixed before `ready`; execution may implement or extend the source, and verification determines whether it passes. If the source file is absent at `ready`, the transition remains blocked. Changing a completed specification or design blocks dependent transitions until the work returns to requirements with a newly approved ADC generation. Missing, edited, stale, duplicate, non-canonical, or mismatched evidence blocks without changing Issue labels. Every ordinary single/child phase-label transition verifies the actual Issue kind, approved ADC, and current Activation/Gate Selection. Entering execution from ready also rebuilds and rereads the current ready receipt and frozen binding. Comment readback consists of two complete direct/list/direct snapshots with exact Issue, HTML, and API URLs; label writes are read back against the complete intended label set, and an ambiguous race fails closed.

Requirements, specifications, design, code/tests, and status/evidence have distinct owners and must agree in the final result. A material decision change updates its owning documents and dependent implementation before work proceeds. One document owns each durable rule; other documents link to it instead of copying policy.

Every new durable work item records explicit specification, design, testing, and status decisions in the approved ADC's `## Artifact impact` section. Create/update decisions name paths under the corresponding `docs/specs/`, `docs/design/`, or `docs/testing/` tree; unchanged or not-applicable decisions include a reason. A reason for skipping a specification or design phase must agree with the matching approved ADC decision. Feature work uses the `work` namespace's exact-base, branch, bind, and recover operations after the owning Issue and approved ADC are validated. The frozen execution identity is the Issue, repository, ADC generation, base ref/SHA, dedicated branch ref, worktree, and initial HEAD. Phase-bound specification and test artifacts are authored on this bound branch before their phase receipts are published.

<a id="req-wf-002"></a>
<a id="req-wf-002-host-managed-implementation-workspaces"></a>
### 3.2 REQ-WF-002 Host-managed implementation workspaces

Publishing, reviewing, or approving the current Agent Development Contract (ADC) does not allocate a workspace. Execution of the approved ADC is the trigger. The normal user request remains “Implement this Contract”; the Skill reads the Schema 2 `workspace.isolation` policy before edits and lets the active host establish or reuse isolation.

Before phase-bound artifact work or implementation, `context show` reads the current approved ADC and existing binding; `work base` resolves an exact base; `work branch` and `work bind` establish the frozen execution identity, including the dedicated Issue branch. Existing bindings are reused only when their Issue, repository, ADC generation, base, branch, worktree, and HEAD ancestry invariants still match. An explicitly reapproved ADC generation is appended to the binding history while retaining the original base, branch, worktree, and initial HEAD.

For a verified existing continuation, `work recover` validates an existing immutable ExecutionBinding file only after the exact Issue, ADC, PR, base, branch, worktree, and HEAD tuple is checked. It fails closed on mismatch and does not switch branches, create worktrees, synthesize a missing Binding, or mutate GitHub.

For Issue #63 / PR #64 only, the separately approved one-time provenance exception uses a new `PASES_EXECUTION_ADOPTION_V1` epoch; it never recreates an `ExecutionBinding` or claims the missing historical tuple. Bootstrap code and tests may be committed while the original binding is unavailable, but no ordinary phase receipt or QA/Review/Readiness PASS is recorded before adoption. After that bootstrap commit is pushed and all Required Checks pass on the exact final HEAD, `work adoption-plan 63` is a read-only preview. Its canonical digest binds the pinned repo/owner, complete sorted Issue label snapshot, approved ADC and Phase Intent/Applied IDs, PR ID/author/body/title digest/base/ref/head/branch, five trusted exact-HEAD check-run identities, and current workspace attachment identity. The complete plan must receive a distinct exact-scope `EXECUTION_ADOPTION` Owner decision through the authenticated chat-confirmed V3 route before `work adoption-apply 63` can append its single Intent/Applied pair and local workspace attachment. Apply persists the full canonical approved plan beside the epoch; every later read verifies that snapshot against the epoch and journal digest. The journal payload's canonical UTC `created_at` is captured before POST; GitHub's immutable carrier `created_at` and `updated_at` are assigned at persistence and are validated separately, without requiring the two timestamps to be equal. If the plan is unavailable, the typed decision is missing, or any exact subject drifts, adoption blocks without a write. `work recover` remains an existing-binding resume operation; normal Issue starts and other repositories cannot use this exception.

The adopted epoch separates the prospective selected base SHA from the existing PR HEAD observed at adoption and permanently records `historical_binding_provenance=UNVERIFIED`. From that epoch onward, local workspace attachment, PRBinding lineage, Phase receipts, Verification, Acceptance, Self-Audit, Independent Review, Readiness, and User Review use the normal validators. The adoption decision is not a User Review, Ruleset, Activation, or merge approval. Durable remote anchors and reattachment for ordinary new executions remain a separately scoped follow-up; this one-time route does not add them globally.

For this exact Issue #63 adopted epoch, a later approved ADC is a forward successor of the immutable origin rather than a replacement adoption. The original epoch and its adoption Owner decision, Intent/Applied journal, and first PRBinding remain byte-identical. The runtime accepts a later ADC only through the complete approved forward-generation chain and its own completed Phase V2 Intent/Applied pair. Until that pair exists, verification reports `ADC_REFRESH_PENDING_PHASE_REBASELINE`; after the pair but before the dedicated `work adoption-refresh 63`, ordinary verification reports `ADC_REFRESH_REQUIRED`. That exact Issue-only command appends one PRBinding V3 with the same adoption ID and frozen base/branch/PR, the new ADC pointer, and exact current PR HEAD, then appends a V2 checkpoint retaining the original epoch digest. An interrupted checkpoint is resumed by verifying the existing PRBinding and writing only the missing checkpoint; a complete retry is a zero-write NOOP. `work recover` stays read-only, and ordinary `pr ensure` may append only a same-effective-ADC HEAD successor; it never performs the generation refresh.

- Before host isolation, resolve the selected same-repository base ref and its full SHA. For an already-bound execution, reuse its frozen `base_ref` and `base_sha`.
- Resume a valid binding in its existing workspace after commits without rerunning `start-feature-branch` or resolving the frozen SHA against a newer remote tip. `prepare-implementation` may validate reuse and explicit Contract supersession; it must not reinitialize the workspace.
- When the local binding file is missing on an existing open PR continuation, `work recover` cannot restore it. Search existing worktrees and immutable artifacts read-only. Unless the original frozen tuple can be independently authenticated and a supported append-only path can preserve it, stop as `BLOCKED_BINDING_PROVENANCE_MISSING`; do not infer the original base, branch, worktree, or initial HEAD from current GitHub refs.
- Native isolation is available only when the active host surface can create or reuse a workspace whose initial `HEAD` is exactly the selected base SHA. A host worktree feature alone does not satisfy this requirement. Verify the initial HEAD before `prepare-implementation`.
- `auto` prefers exact-base native isolation when available. Otherwise it uses the existing current-checkout branch flow with the same `base_ref` and expected SHA.
- `required` stops before edits when host-managed isolation at the exact selected base cannot be established.
- `disabled` does not request a new worktree and does not force a session already in a worktree back to the main checkout.

Codex uses its current surface's managed worktree or task-fork capability when exposed and selects the approved starting ref when supported; the resulting HEAD must equal the selected SHA. Claude Code reuses a valid worktree or enters one through native `EnterWorktree` only when it can preserve the exact selected base. For unsupported stacked/non-default bases, and any other unverified exact-base capability, `auto` falls back and `required` blocks. Do not create a wrong-base workspace and repair it by switching, resetting, merging, or rebasing. The runtime never invokes another coding-agent binary or runs raw automatic `git worktree add`; it does not manage host permissions, placement, resume, or cleanup and cannot prove session provenance.

Issue/PR identity remains the user's routing key. One implementation writer owns an execution, and ordinary follow-up answers or corrections reuse the same binding and workspace. A changed approved Contract blocks continuation until explicit supersession refreshes only its bound comment ID/SHA. This version does not add global task discovery, a database, daemon, Issue DAG scheduler, or parallelism setting.

`.worktreeinclude` may contain explicit project-owned patterns for local ignored files needed in host-created worktrees. The workflow never creates that file, infers secrets, or copies ignored files without an explicit pattern. Independent Review is performed by a dedicated host-native subagent; the host owns its spawn, isolation, join, cancellation, and provenance. The implementation execution cannot substitute its own second prompt, a human fallback, or User Review.

When Claude Code uses its default in-repository `.claude/worktrees/` location, the consumer project owns ignoring that path in its root `.gitignore`. Custom in-repository locations require an ignore rule for their actual relative path; external locations need no rule for those files. The workflow documents this expectation but neither mutates ignore files nor performs generic ignore-path preflight/availability checks.

P-ASES exposes no public milestone command. Skills must not infer or mutate milestones through a hidden or retired CLI route.

<a id="req-wf-003"></a>
<a id="req-wf-003-authorization-continuity-and-implementation-handoff"></a>
### 3.3 REQ-WF-003 Authorization continuity and implementation handoff

Once a user authorizes execution of an approved Issue-scoped ADC, that authorization continues through the routine Issue-scoped mutations required to reach a review-ready PR: commit, non-force push, PR create/reuse and required title/body update, transition to `phase:review`, exact-HEAD Agent Self-Review publication, CI/Required Check reads, and the final delivery gate. Skills MUST NOT request a separate conversational confirmation solely for those operations. Host-enforced security prompts may still apply.

That authorization does not cover material scope or architecture changes, contract supersession, an ambiguous or conflicting owning Issue/base, force-push or branch deletion, merge, tag/release creation, publication outside the review PR workflow, credential or permission escalation, mutation of an unrelated Issue/PR, or an explicit user request to stop before PR creation. A conflict requiring one of these decisions blocks only the dependent work.

The current handoff is owned by `verification`, `acceptance`, `audit`, `pr`, `delivery`, and `user-review` routes as appropriate to the artifact. Evidence is bound to exact subjects and read back before acceptance. User Review is a separate recorded gate. The implementation context does not author independent-review evidence. The workflow does not claim that runtime context-ID inequality proves host provenance, and it does not merge or release automatically.

<a id="req-wf-004"></a>
<a id="req-wf-004-skills"></a>
### 3.4 REQ-WF-004 Skills

Canonical Skill source is `workflow/skills/`. It contains exactly these 16 task areas:

1. `request-intake`
2. `adc-authoring`
3. `adc-registry`
4. `issue-decomposition`
5. `product-specification`
6. `technical-design`
7. `test-specification`
8. `work-execution`
9. `verification-evidence`
10. `acceptance-validation`
11. `contract-audit`
12. `independent-review`
13. `user-review`
14. `integration-validation`
15. `delivery-control`
16. `work-checkpoint`

Each Skill MUST have concise YAML frontmatter with `name` and `description`. Detailed shared policy belongs in standards or referenced resources. A Skill MUST state its trigger, expected inputs, ordered procedure, output, uncertainty behavior, and supporting resources where relevant. Skill copies in `dist/**` are generated.

Skills route work through the public namespaces above. ADC Skills preserve exact approved bytes and verify named-comment readback; Issue Skills validate dependencies and parent integration; work Skills freeze base and binding identity; verification and acceptance Skills bind results to declared subjects; delivery Skills re-read all required gates; user-review records the separate user decision. Mutations require the authority defined by the approved ADC and remain limited to the named repository and Issue/PR.

The host orchestrates one ordered lifecycle through the Skills and host adapters; P-ASES CLI commands remain individual state mutations and readbacks and do not introduce a persistent second phase state machine. `delivery run` calls the individual commands from the Plan to Readiness in order. It keeps no state, and it stops where the host, a reviewer, or the owner must act. For an ordinary single/child Issue, the host completes optional Phase rebaseline, verifies the exact frozen Binding, establishes Specification/Design/Test Oracle decisions and ordinary receipts, enters `ready`, then `execution`. After implementation at the current PR HEAD, current Verification, Acceptance, Self-Audit, and a host-native Independent Review must pass before `issue advance ... verification`; only then may Review Readiness pass and automatically start User Review.

ADC authoring and registry instructions define current ADC payload structure, validation, publication, exact comment readback, and supersession. Historical Implementation Contract artifacts remain historical evidence and do not define the current P-ASES command surface. The portable Chat project-instructions template describes only capabilities available to the active host or plugin.

<a id="req-wf-005"></a>
<a id="req-wf-005-review-and-delivery-principles"></a>
### 3.5 REQ-WF-005 Review and delivery principles

Self-review is evidence, never approval. Review findings use these categories:

- A — Contract violation
- B — Contract ambiguity
- C — Newly discovered requirement
- D — Optional improvement

Category C is not implementer failure. An implementation is complete only through the PR delivery gate; passing tests alone is insufficient. A new PR commit invalidates review, Verification, Acceptance, Self-Audit, Required CI, Readiness and User Review against an older HEAD. Missing or unavailable verification remains unverified and MUST NOT be reported as passing.

A self-review has two separate layers: Contract Conformance Review (historical feature name) covers the complete current approved ADC, and Reviewer Checklist Review covers every effective Contract/Issue checklist item. The Reviewer Checklist is a concise summary review surface, not a substitute for reading and checking the full approved contract. Both layers bind to the same exact PR HEAD, approved contract comment ID, and approved contract SHA.

Independent PR review is a separate artifact bound to the same exact HEAD, approved contract, complete source diff, contract review units, and checklist. A dedicated host-native subagent is mandatory, and the host must spawn it, join it, and obtain its actual review result. The first review starts in a context apart from the implementation, and the same subagent reviews every later HEAD ([REQ-GRD-008](runtime-spec.md#req-grd-008)). Unavailable host identifiers do not mean the review was skipped. The child itself reads the exact subject, approved ADC/Contract, checklist, full diff, and test evidence, then authors the raw result and findings. `PASES_INDEPENDENT_REVIEW_CONTEXT_V2` maps `context_id` to the child's reviewer context ID and includes one evidence-backed `review_units` result for every ADC requirement ID and Reviewer Checklist ID returned by the current subject. Each unit has `item_id`, `status` (`PASS` or `FAIL`), and nonempty `evidence_refs`; the set must exactly match the current required IDs. Finding rows include `blocks_readiness`, which may be true only for a severity C finding. The `provenance` string may contain compact canonical JSON with `spawn_session_id`, `reviewer_id`, and `implementation_binding_id`; absent values are represented as null or omitted, and an empty provenance string means all three are unavailable. If present, `implementation_binding_id` must match the current binding. The runtime stores `PASES_INDEPENDENT_REVIEW_V3` with the child-authored review units, typed C blocking choices, each available host identifier, and explicit confidence: `HIGH` when all three IDs are available and valid, otherwise `LIMITED`. Missing identifiers alone never block an otherwise valid review or Readiness. V1/V2 persisted review readers and bytes remain available for historical inspection, but those schemas lack checklist coverage and cannot satisfy current Readiness. A known implementation-context identity, available mismatching binding, malformed identity, stale subject, incomplete review-unit set, invalid child result, or non-PASS unit blocks. The parent preserves the child's raw result and MUST NOT edit its findings, verdict, context ID, review units, or provenance. The runtime checks the digest that the child reported and the result on the pull request ([REQ-RVO-002](runtime-spec.md#req-rvo-002)). Context IDs and caller-provided host IDs are not cryptographic proof of host authenticity; the host owns child lifecycle and reports which identifiers it could verify.

The implementation session cannot author a substitute review, invoke another coding-agent executable through the P-ASES CLI, use a second prompt to the implementation agent, or replace an unavailable native subagent with a human or User Review. No child result, failed/unknown spawn or join, implementation-context result, stale subject, malformed artifact, available mismatching binding, incomplete or failed review unit, A/B finding, reviewer-designated unresolved blocking C finding, or non-PASS verdict blocks Readiness and User Review. An unresolved D (optional improvement) never blocks Readiness by its severity, including unreachable unrequired cleanup, but it is recorded only with the reason that [REQ-GRD-007](runtime-spec.md#req-grd-007) requires; to assert an actual ADC violation, classify it as A with reachable-path and contract evidence. Missing `spawn_session_id`, `reviewer_id`, or `implementation_binding_id` by itself does not block when the host did obtain and join a child's valid exact-subject result; the record and Readiness output must show `LIMITED` provenance confidence and identify missing values. A complete matching identity set is `HIGH`. Fixes require a new PR HEAD, which the same child reviews ([REQ-GRD-008](runtime-spec.md#req-grd-008)); do not retry without progress on the same HEAD. Do not add a runtime spawn API or claim host provenance from caller-provided context IDs. Existing `PASES_INDEPENDENT_REVIEW_V1` and V2 bytes and readers remain unchanged; current Readiness requires V3 coverage.

After a child review PASS, the host reads current Phase, Binding, Verification, Acceptance, Self-Audit, and Required CI for that exact subject. Only when all required evidence is current and PASS does it run `issue advance ... verification`, then `delivery readiness`. A PASS automatically starts `user-review start` without asking the user for an extra confirmation to begin the session. This automation starts the gate only; it does not decide or record approval. Every finding that the work can fix is fixed during `execution`, and the same child reviews the new HEAD. Once the Issue enters `verification`, code changes are not sent backward through an implicit phase edge; a required change may use the dedicated `issue verification-rework` operation only before any User Review session starts. It requires a current approved ADC, frozen Binding, exact non-draft open PR/HEAD, committed Phase receipt, and an unresolved exact-HEAD category-A Independent Review V3 finding or an actual failed mandatory Verification result. The append-only Intent/Applied journal permits one label replacement from `verification` to `execution` and is capped at three corrections per ADC generation. GitHub write ambiguity is handled by readback without a blind second PUT, and subsequent `execution → verification` requires a new descendant commit. All new-HEAD evidence is collected again. Otherwise, or after User Review starts, the path remains `BLOCKED_PHASE_REWORK_DECISION_REQUIRED`.

QA is a separate record bound to current HEAD and contract. A `required` QA record has at least one completed test case with action, expected outcome, result, and concrete evidence. A `not_applicable` record has no cases and a concrete reason. Delivery accepts only all-PASS cases or N/A; failures, untested/pending cases, or stale records block. QA evidence does not substitute for self-review or independent review.

When saving or publishing a new contract, the runtime automatically canonicalizes a recognizable legacy Reviewer Checklist H2 before hashing. It preserves checkbox wording and order plus every byte outside that H2, inserts the required markers and approved introduction, and rejects ambiguous headings, malformed/missing items, or unrelated prose before GitHub mutation. The contract SHA binds the normalized exact bytes. This does not invalidate or rewrite already-approved historical contract bytes; restoration remains byte-for-byte. Historical checklist extraction keeps canonical-block precedence and the narrow-heading fallback; a legacy/non-canonical historical H2 remains included in contract-conformance coverage, while a strict-canonical H2 may be excluded. Self-review publication reads back the exact named comment after creation and verifies its PR association and body before any pointer update; this check is separate from the subsequent HEAD and contract race revalidation.

A current contract section or checklist item with `result: fail` blocks handoff even when Required Checks are green. Contract-section `untested` is valid evidence of an unresolved blocker and blocks handoff. Checklist-level `untested` remains valid, non-blocking evidence by itself; its evidence must identify the unavailable verification or residual uncertainty. A source/diff-reviewable contract section must not be marked `untested` to avoid checking it. Mandatory verification and configured Required Checks remain independent gates.

Final Verification is a machine-generated current-HEAD receipt. It requires a clean local worktree whose HEAD equals the full PR HEAD, runs Issue-routed final hooks, stores only command identities and hashes, and publishes an immutable receipt. A skipped target yields `partial`, and an empty plan yields `empty`; neither satisfies delivery. A passing receipt needs at least one executed command and no skipped target. This gate is independent from Required Checks.

Schema-v1 public self-reviews may be read for diagnostics, but they do not establish full-contract conformance and cannot satisfy handoff. Delivery gives explicit guidance to regenerate and publish a schema-v2 review with the current workflow; historical comments are not rewritten automatically.

<a id="req-wf-006"></a>
<a id="req-wf-006-observable-behavior"></a>
## 4 REQ-WF-006 Observable behavior

The portable workflow routes agents from an owning Issue to its active phase, affected components, applicable application profiles, explicit document impact decisions and linked specification/design/status owners, relevant symbols and tests, and current diff. It does not require reading every standard or generated project summary by default. Skills describe when to load additional standards; they do not duplicate full policy text.

The consumer's explicit project profile is the machine authority for components, stacks, application types, targets, hooks, and branch/milestone policy. Application type, stack, target, and runtime host are independent concepts. Application type is never inferred from repository contents, stack, target, or host.

<a id="req-wf-007"></a>
<a id="req-wf-007-error-and-boundary-behavior"></a>
## 5 REQ-WF-007 Error and boundary behavior

| Condition | Required behavior |
|---|---|
| No owning Issue or no decision-complete contract | Stop repository-changing work and establish the missing Issue artifact first. |
| Material requirement conflict | Report the exact conflict and continue only with independent valid work. |
| Newly discovered category-C requirement | Record it for explicit triage; do not silently treat it as implementer failure or rewrite the approved scope. |
| Unavailable platform, tool, credential, or CI result | Record it as unverified and identify the concrete blocker. |
| Authorized implementation has no review PR | Continue through the deterministic PR-establishment command without a second conversational approval. |
| PR establishment or phase transition fails | Report the precise blocker; a PR created before a phase failure is identified for an idempotent retry. |
| Required Checks remain pending after PR creation | Report `BLOCKED_DELIVERY_CHECKS_PENDING`; do not report implementation complete. |
| Submitted self-review without matching evidence | Treat it as a claim to check, never as proof. |

<a id="req-wf-008"></a>
<a id="req-wf-008-security-and-privacy"></a>
## 6 REQ-WF-008 Security and privacy

The workflow never prints or stores credentials in contract payloads, logs, Skills, generated packages, or PR evidence. Local hooks are trusted explicit commands, not a sandbox. Network-backed operations fail closed on uncertain ownership, identity, authorization, or state.

**Public Issue/PR participation and control-input trust boundary.** Public visibility and the ability to comment do not grant P-ASES control authority. Before any Issue/PR comment is consumed as an ADC pointer or publication marker, typed control/evidence record, phase/review instruction, or actionable/blocking User Review feedback, the reader MUST verify the actual GitHub actor and that actor's current repository permissions. Eligible technical-record publishers are the repository Owner and humans with verified repository permission `write`, `maintain`, or `admin`. A GitHub App is eligible only if an explicit repository policy authorizes its verified App ID, installation scope, and required permissions; arbitrary Bots are not eligible. `read`, `triage`, `none`, external users, unallowlisted Apps, and unknown actors have no P-ASES control authority. `author_association`, names mentioned in comment bodies, cryptographic digests, and comment formatting are not authorization evidence.

Comments by *verified nonparticipants* remain publicly visible but MUST be excluded from workflow-control and blocking-feedback inputs, even when their content impersonates a valid or malformed `PASES_*` carrier, an ADC pointer, an Owner approval, or a User Review decision. Such comments MUST NOT select or invalidate the approved ADC, change or block Phase/Readiness, trigger attention, force a review transition, or hold User Review pending as required feedback. When a trusted publisher issues a malformed/contradictory control record, continue to fail closed rather than silently discard it. When actor identity/permission verification is unavailable or ambiguous, the dependent gate must fail closed without accepting that comment as authoritative or writing a state change. Technical publication permission never substitutes for an exact Owner-only approval, authenticated User Review decision, PR merge authorization, or native GitHub permission checks. Existing immutable historical evidence is preserved; new policy checks are applied to new control intake and current gate evaluation without rewriting older evidence.

<a id="p-ases-migration-bootstrap-gates"></a>
## 7 P-ASES migration Bootstrap gates

The migration from the legacy workflow to P-ASES uses two separately named gates. The fixed Bootstrap cohort is parent Issue #26 and child Issues #27–#32 **in `puchinya/ai-agent-workflow` only**. Repository identity is compared case-insensitively. Those child Issues use `bootstrap-legacy-v1`; no label, issue text, caller flag, or agent decision can add another Issue or repository to that set. Existing non-cohort Issues created before activation remain on the existing legacy workflow and are never migrated automatically. Only a non-cohort Issue created after the verified activation timestamp selects `p-ases-v1`; missing or invalid activation and pre-activation Issues are `UNDETERMINED` in the new router, which never falls back automatically.

Bootstrap reports `BOOTSTRAP_TECHNICAL_READY` or `BOOTSTRAP_BLOCKED` for the fixed migration cohort only. Technical readiness requires the current approved child ADC, exact open/non-draft same-repository PR and current HEAD, standalone `Closes #N`, a clean checkout, executed local tests/static/distribution checks, successful current-head required GitHub CI jobs with provenance, fixed gate selection and evaluator digest, and explicit unverified-environment disclosure. Self-review, independent review, review artifacts, ordinary `PASES_REVIEW_READINESS_V1: PASS`, GitHub approval, and final User Review are not Bootstrap prerequisites. Technical readiness does not claim any of those reviews occurred or passed, does not grant merge permission, and does not cause an Issue phase transition. The #27 legacy ADC approval state and the Issue dependency graph remain required technical gates; #28 acceptance remains a dependency.

<a id="p-ases-human-review-and-final-delivery"></a>
## 8 P-ASES human review and final delivery

<a id="req-wf-009"></a>
<a id="req-wf-009-exact-subject-user-review"></a>
### 8.1 REQ-WF-009 Exact-subject User Review

For ordinary single/child Issues, new Review Readiness PASS may be produced only while the Issue is `phase:verification`. During `phase:user-review`, Readiness may be recomputed only when the immutable session for the exact same subject and Readiness SHA already exists; other phases cannot produce PASS. The current GitHub Issue's native relations are the authority for Issue kind ([REQ-KIND-001](#req-kind-001)). `user-review start`, `sync`, and `status` use that value when `--kind` is omitted; an explicit `--kind` is only an assertion and must match. Missing, malformed, unknown, or duplicate `kind:*` labels fail closed. Before Readiness PASS or the first User Review session/snapshot/result write, the runtime reads exactly one valid `kind:*`, one valid `phase:*`, and zero `attention:*` labels. An attention state observed at a gate blocks Readiness PASS and any subsequent User Review evidence writes; malformed or multiple attention labels also fail closed. If attention appears after session creation, retain that immutable session but stop before writing a snapshot/result or changing labels. Clearing attention remains the responsibility of the existing attention workflow. `user-review start` validates the exact kind, phase, attention state, exact subject, Readiness PASS, and allowed phase transition before writing a session or feedback snapshot: `phase:verification` may create one session, while `phase:user-review` may only resume its matching existing session. A `sync` with an existing session in `phase:verification` recovers an interruption after session creation but before the Phase update, preserves `started_at`, and completes the normal `issue advance` readback. The phase transition re-reads the complete kind/phase/attention state immediately before its label update. If the write response is lost, exact Issue-label readback determines whether it applied; a confirmed transition is not written a second time. Missing, malformed, or unrelated sessions are never overwritten. `PENDING` is the normal waiting result and retains exit code 2; the host reports `WAITING_USER_REVIEW_DECISION` only after it reads back the immutable session, feedback snapshot, and `phase:user-review`. Every finding that the work can fix is fixed in `execution`, and the same child reviews the new HEAD. After entering `verification`, code changes have no automatic backward Phase edge: the exact-HEAD `issue verification-rework` command is the only bounded pre-User-Review correction path; if its evidence/subject is unavailable it returns `BLOCKED_PHASE_REWORK_DECISION_REQUIRED`. The generic `issue advance` does not directly allow this edge.

Final human User Review begins only after Review Readiness is PASS for the same repository, Issue, PR, approved ADC digest, exact PR HEAD, and Readiness digest. After all current gates pass, the host automatically starts `user-review start`; no extra confirmation is needed to start, while the final explicit user decision remains required. An immutable session start time is created for that exact subject; a prior approval or change request cannot satisfy a newly started session. The runtime reads every page of Issue comments, PR conversation comments, formal PR reviews, and inline diff comments. It records numeric actor identity and type, object ID, creation/update times, body digest, formal review state, target commit, permalink, and deletion/resolution observations. Snapshot history is immutable so removed or edited feedback makes earlier approval evidence stale.

The Owner-selected User Review method may be a code review performed by ChatGPT. That review is the selected method and must not be duplicated by demanding another code review; it does not itself create the formal exact-subject User Review approval record. User Review remains incomplete until the current session's final explicit approval is recorded. This is separate from the mandatory Independent Review performed by the host-native subagent.

Only a current human identity can decide User Review. A formal GitHub APPROVED review is valid only when authored by an eligible reviewer on the exact current HEAD; a PR author cannot approve their own PR. In explicitly selected `solo_owner` mode, preserve V1 delegated evidence and V2 `owner_local_tty_v1` evidence without changing their meaning. The standard V3 carrier, `PASES_USER_REVIEW_DECISION_V3`, records operator-reported direct same-conversation user approval plus the authenticated GitHub owner action under `chat_confirmed_gh_v1`; it is not a signed chat-host event or independent relay. It binds the exact repository, Issue, PR, HEAD, Readiness, ADC, session, prior complete feedback digest, plan and approval-scope digest. The chat host must supply the actual direct user-role event; if unavailable, block as `CHAT_PROVENANCE_UNAVAILABLE`. No owner-local approval TTY, SHA retyping, CLI flag, JSON/file consent, or manual GitHub UI comment is accepted. Carrier detection uses the actual carrier structure (the HTML comment prefix for owner decisions and the top-level JSON `schema` for User Review decisions); prose that mentions schema names is not a record, while unknown or malformed carrier-shaped records block. The typed carrier enters the existing full feedback/thread evaluator after complete direct/list/direct checks and owner/URL/session verification. Final Delivery re-reads the complete carrier chain and snapshot. Formal self-approval, generic comments, vague continuation, assistant text, stale subjects and replay never approve.

For this carrier, the verifier accepts a validated `UserReviewSession` object, not a caller-supplied session digest alone. It verifies the full Issue comment history with complete pagination and direct/list/direct reads of every carrier record. The first carrier in the `(repository, issue, PR, owner ID)` chain has `predecessor_comment_id: null`; each later carrier must point to the immediately preceding valid carrier comment ID, with strictly increasing comment IDs. A session may have one APPROVED V1–V4 carrier, followed immediately by at most one V5 `CHANGES_REQUESTED` carrier only when repository, Issue, PR, owner, Readiness, ADC, and PR HEAD fields are identical. This historical pair never makes V5 an approval. Repeated approvals/change requests, mismatched subjects, orphaned, skipped, missing, edited, deleted, duplicated, or other replayed links fail closed. The current approval's `created_at` must be strictly later than `session.started_at`, and `updated_at` must equal `created_at`.

The complete-history reader returns no approval when a valid history has no carrier for the current session. The typed evaluator returns `PENDING` only when the current session, Readiness, PR HEAD, owner/author/verifier identities, feedback surfaces, and thread state all pass; otherwise it remains `BLOCKED`. A V5 for the current session is never an approval. Approval writers, owner-decision resume, and Final Delivery still require one exact current-session V1–V4 approval.

For every listed and direct-read carrier, the verifier MUST validate the GitHub comment's actual `url`, `issue_url`, and `html_url` against the configured API/web hosts, exact repository, Issue number, and comment ID. It MUST also compare these fields across direct/list/direct reads. A body-declared repository or Issue, or agreement among copies that all point to a different Issue/repository, MUST NOT satisfy origin verification.

The evaluator seam is `evaluate_user_review(session, readiness, current_pr_head_sha40, snapshot, *, review_mode, pr_author_user_id, repository_owner_user_id, authenticated_verifier_user_id, allowed_human_user_ids, relay_approval, all_feedback_surfaces_read, ...)`. The dedicated read-only GitHub client obtains `authenticated_verifier_user_id` from `GET /user`; this identifies the principal that performed the reads and may differ from the owner. Its read route must be separately scoped from broker writes, and that separation must be positively verified; if not, User Review fails closed. It grants no approval authority and is never compared to the carrier owner. `repository_owner_user_id` is the trusted owner ID pinned by the approved repository/Issue authority (for this #63 successor ADC draft, `3744776`); it is passed explicitly and is not inferred from `authenticated_verifier_user_id` or the relay credential. Before evaluation, the client must validate the configured stable repository ID and exact `full_name` against the fresh `GET /repos/{owner}/{repo}` response, including `owner.type=User` and `owner.id == repository_owner_user_id`; for this draft the repository ID is `1401910271`. Missing or changed repository metadata, a non-User repository owner, or any mismatch fails closed; the runtime must not dynamically adopt a changed repository owner. The current PR author ID comes from the fresh pull request's `user.id` and must equal `repository_owner_user_id`; the carrier's `owner_id` and GitHub comment actor ID must also equal it. `allowed_human_user_ids` comes from approved repository review policy, not from `/user` or the relay credential. A formal approval by the PR author is always rejected in `solo_owner`, even when that author is allowlisted; only the verified typed carrier can provide that approval. The evaluator consumes the exact `UserReviewSession`, complete `FeedbackSnapshot`, resolved-thread set, and the verifier's typed `UserReviewRelayApproval`. The verified carrier remains `user-review-relay` evidence and is never converted into a formal `pr-review`, host-attested `chat`, or generic Issue-comment approval. In the feedback snapshot, the carrier's exact Issue-comment row is matched by comment ID and body digest and excluded from generic question handling only after successful carrier verification; other later feedback, deletion tombstones, incomplete feedback surfaces, or unresolved threads still block or supersede it.

The selected relay approval is persisted in the User Review result as typed evidence containing the carrier comment ID, canonical body SHA-256, stable owner ID, creation time, session SHA-256, predecessor comment ID, and delegated evidence channel. The result record binds that evidence to the full feedback snapshot SHA-256 and exact User Review subject. A new `PASES_USER_REVIEW_RESULT_V2` result schema carries this field; existing V1 records remain immutable and cannot prove a relay approval. Both `sync` and Final Delivery re-fetch and verify the full carrier chain and feedback snapshot, then re-run the evaluator and require the same selected evidence and result. A direct/list/direct disagreement, incomplete page, or changed/deleted record blocks both paths.

A PR conversation or inline comment requests in-scope changes only when its entire body has exactly these two lines:

```text
P-ASES-DECISION: CHANGES_REQUESTED
P-ASES-HEAD: <current full SHA-40>
```

The authenticated current human must have authored the comment; an inline comment's `commit_id` must equal the named SHA. Quoted, extended, malformed, stale-head, bot, unauthorized, and natural-language comments do not trigger the execution transition. Other comments remain questions. Changes requested on the current scope return the same Issue and PR to execution; a separately triaged scope change returns to requirements. Questions and review feedback from verified workflow participants, applicable native GitHub review requirements, unresolved authorized-participant threads, stale HEAD/ADC/Readiness, and incomplete API reads remain blockers; comments and threads from verified nonparticipants are nonblocking P-ASES feedback. Native GitHub merge restrictions are still enforced separately.

<a id="req-wf-010"></a>
<a id="req-wf-010-parent-integration-and-final-delivery"></a>
### 8.2 REQ-WF-010 Parent Integration and Final Delivery

Parent Integration uses the declared native child Issue set and dependency DAG. It reads every child Issue, native blocker edge, merged PR, standalone child-closing line, actual merge commit, merge timestamp, and final-main ancestry from GitHub. Each dependency must have merged no later than its dependent child. The child set, dependency graph, current main SHA, parent ADC, and typed Integration Verification/Acceptance records form one immutable subject. For this migration, legacy parent Issue #26 has no ADC pointer journal; the current approved child #31 ADC is therefore the authority for the parent ADC digest and the immutable `planning/p-ases/08-migration-contract.md` source at commit `f34f166f11bbbe6c45b1555827f37f9467b1e49b`. The evaluator verifies that declaration and source availability, then double-reads the child ADC pointer and parent Issue body while collecting the Integration snapshot.

**Parent evidence authority decision for this migration:** the exact-main GitHub Actions run, job, step, and Check Run API records are authoritative. Issue #26 comments store only a discoverable pointer/cache for the reconstructed result; a comment by itself is never proof. This is the selected resolution to the Git self-reference conflict: execution proof stays outside the commit whose SHA it names, and a deleted or edited comment fails closed without falling back to local files or comment-authored PASS claims. Typed Verification and Acceptance evidence is published outside `main` in canonical `PASES_PARENT_GATE_EVIDENCE_COMMENT_V2` Issue comments on #26. `delivery parent-evidence <issue> <kind> <run-id>` reads a completed run for the exact current `main` SHA and reconstructs its result and artifact bytes from those API responses.

New Verification evidence must use the latest `.github/workflows/ci.yml` `push` run and latest attempt for the exact current `main` SHA, `head_branch=main`, same-repository `head_repository`, completed/success, and GitHub Actions App ID `15368`. The run must contain the four fixed Python/OS matrix jobs; each job Check Run URL must resolve to a completed/success Check Run from that App on the same SHA and same repository. The API job steps `Compile runtime, tools, and tests`, `Check committed distributions before mutation`, `Unit tests`, `Validate repository documentation`, `Generate distributions`, `Check generated distributions`, `Validate distributions`, `Confirm generated paths remain unchanged`, and `Check committed diff whitespace` must each be completed/success in every matrix job. A newer failed attempt or run blocks new evidence publication.

New Acceptance evidence must use the latest `.github/workflows/parent-integration.yml` `workflow_dispatch` run and latest attempt for the exact current `main` SHA and same-repository `main` branch, also completed/success from App ID `15368`. Its `parent-acceptance` job Check Run and six named steps prove specification traceability, design traceability, test-oracle traceability, the exact canonical 16-Skill package, generated-distribution consistency, and distribution validation. That workflow is dispatched only after the fixed migration cohort is present; it does not permit the legacy 10-Skill package to pass.

The result stores run ID/attempt/path, every required job Check Run identity, step conclusions, cited artifact bytes, and SHA-256 digests. On publication and current Integration reads, the adapter re-fetches the latest matching workflow run and attempt, jobs, steps, and exact-SHA Check Runs, reconstructs the canonical V2 payload, and requires byte-for-byte equality. When validating an already-issued Activation, it instead pins the run ID and attempt stored in that Activation's V2 evidence comment and fetches that exact attempt plus its jobs from the GitHub Actions attempt API. It verifies the run still has the recorded workflow, event, repository, branch, and activation SHA and reconstructs every job, step, and Check Run from that attempt. A later run or attempt does not invalidate this historical evidence. If GitHub cannot return the pinned attempt or any provenance record is incomplete, changed, or unsuccessful, validation is BLOCKED; there is no fallback to comments or cached PASS data. A hand-authored result with plausible hashes, a local-only PASS, wrong App, stale SHA, failed/skipped step, or incomplete matrix is BLOCKED even when posted by the authenticated user.

This boundary avoids storing a commit's own SHA inside that commit. `delivery parent` and `issue integration-check` require exact Issue #26 comment IDs. For each ID, the reader GETs the comment, finds that same ID exactly once in Issue #26's paginated comment list, GETs it again, and compares ID, body, timestamps, Issue/API/HTML URLs, and author. It also requires exactly one evidence comment for each kind and current parent/main subject. `updated_at` must equal `created_at`; the current authenticated GitHub `User` ID must equal the comment author; the workflow provenance, payload subject, canonical bytes, result digest, artifact digests, and fixed check set must all match. A deleted ID, edit, duplicate subject, wrong repository/Issue, wrong author, malformed payload, changed ADC, stale main, failed/superseded run, or untrusted App blocks without fallback. GitHub comments can be edited or deleted, so this detects mutations at each read; it does not claim GitHub provides immutable comment storage.

Legacy parent #26 labels are migrated only by `delivery parent-migrate-labels 26`. Default invocation is read-only preflight: the Issue must be open in the same repository, and any conflicting kind/phase blocks. `--apply` re-reads the exact current labels, creates only the P-ASES-owned definitions needed for `kind:parent`, `phase:integration`, and the next `phase:user-review` transition when absent, and verifies each definition's exact name, description, and color. The owned definitions are `kind:parent` (`c5def5`, `P-ASES Issue kind: parent`), `phase:integration` (`0e8a16`, `Workflow phase: integration`), and `phase:user-review` (`d93f0b`, `Workflow phase: user review`). Existing definitions with different metadata fail without overwrite. It then adds only the needed parent/Integration labels, preserves unrelated labels such as `enhancement` and attention labels, and confirms the complete Issue state. A lost definition or Issue-label write response is retried by re-reading and recognizing the exact prior write; conflicting or incomplete states fail closed. Parent delivery does not run this migration implicitly.

After Integration passes, `delivery parent` moves parent Issue #26 from `phase:integration` to `phase:user-review` and starts one immutable parent review session. Its exact subject binds the repository, parent Issue, approved parent ADC digest, six child Issue/merge-SHA pairs, and Integration result digest. The first invocation starts the session; a decision must be a new parent Issue comment with exactly these two lines:

```text
P-ASES-DECISION: APPROVED
P-ASES-SUBJECT: <current parent User Review SHA-256>
```

`CHANGES_REQUESTED` may be used in the first line to withhold parent approval. Only the authenticated current human on the open parent Issue can decide. Edited/deleted comments, a decision predating the session, or a changed ADC, child merge, or Integration subject invalidates prior approval. Child User Review snapshot discovery accepts only `<64 lowercase hex>.json` filenames, verifies that the filename digest equals the parsed snapshot digest, and rejects unexpected files; `session.json` and `*.result.json` are not feedback snapshots. Parent approval only makes the result ready for a separate explicit activation decision; it does not close or activate the parent or authorize merge/release.

Final Delivery keeps human User Review, mode-specific GitHub review evidence, exact-HEAD Required Check evidence, explicit merge authorization ([REQ-APR-003](runtime-spec.md#req-apr-003)), merge readback, Issue closure, and parent activation as separate gates. External-reviewer mode keeps its existing formal-review/legacy branch-protection behavior. Solo-owner mode does not inspect branch protection or Rulesets; GitHub enforces native branch and merge constraints when merge is requested. A delivery result never performs a merge, release, Issue close, or parent activation. Finalization only reports what GitHub confirms after an authorized merge.

Gate selection is recorded immutably when work starts and remains fixed if the PR HEAD changes or a check becomes blocked. `p-ases-v1` applies only to Issues created after activation. Activation requires all six child PRs to be merged by the repository owner with explicit user authorization, all six Issues closed, parent integration documentation/tests/16 Skills/distribution checks passing, and an explicit activation approval comment authored by the repository owner. A unique `PASES_ACTIVATION_V1` record binds the repository, child Issues and PR merge SHAs, integration-evidence digest, gate version, and activation commit.

Activation does not trust `PASES_INTEGRATION_EVIDENCE_V1` PASS fields, HTTPS references, or a caller-supplied digest by themselves. Its evidence references MUST identify exactly one parent Verification V2 comment and one parent Acceptance V2 comment, with the corresponding Actions run IDs and attempts. At issuance those references MUST be the latest successful matching run/attempt. On later Activation reads the runtime MUST pin the recorded run ID/attempt and reconstruct that exact historical attempt from GitHub's attempt-specific run and jobs APIs; a newer attempt or run MUST NOT replace it. Both pinned attempts MUST be successful on the activation commit SHA, use the approved parent ADC digest, and satisfy the fixed workflow, job, step, and trusted App ID 15368 requirements. If GitHub cannot return the exact attempt or its provenance, validation MUST fail closed. The six child Issues, PRs, and actual merge SHAs MUST match the Activation record and be present in that commit. Self-reported PASS fields, an HTTPS URL, or a digest without this API reconstruction cannot authorize Activation.

Activation approval, Activation record, and every referenced integration evidence comment MUST be unique, undeleted, authored by the repository owner’s stable GitHub User identity, attached to Issue #26, and unchanged since creation (`created_at == updated_at`). Each read MUST compare the direct comment, its unique Issue-list entry, and a second direct read using comment ID, body, timestamps, Issue/HTML/API URLs, and author ID/login/type. Profile and avatar fields are not part of this stable identity. Any edit, deletion, duplicate, author/identity mismatch, or readback failure MUST block the activation decision. The current default branch MUST contain the activation commit. After a valid activation, later main commits do not invalidate that historical record while its activation commit remains on main. Missing, stale, duplicated, or mismatched activation evidence blocks new P-ASES work.

Bootstrap evidence remains append-only and binds its exact ADC, PR, HEAD, CI, local checks, blockers, and a digest of the Bootstrap evaluator and trusted adapters. New results set `review_mode` to `WAIVED_BOOTSTRAP`, use `BOOTSTRAP_TECHNICAL_READY` for success, leave reviewer/context IDs null, review evidence empty, `separate_context_confirmed` false, and `can_request_final_user_review` false. Historical `BOOTSTRAP_REVIEW_READY` records remain readable with their original meaning and are never promoted automatically. The clean checkout is rechecked after local tests, after GitHub technical evidence collection, and before publication. Before and after publication the evaluator re-reads the complete ADC pointer, pinned gate selection, PR number/state/draft, base/head repository/ref/SHA, and full body including the exact standalone Issue-closing line. If any subject field changes after publication, a newer `BOOTSTRAP_BLOCKED` observation is appended and read back as the latest record. Tool changes append a new attempt without changing the pinned Issue gate; changes to the subject or evidence invalidate the previous result. The normal Delivery Readiness gate, trusted Required Check App-ID verification, phase transitions, review requirements for ordinary P-ASES issues, and separate explicit permission for PR merge remain unchanged.

The Bootstrap evaluator may live on a downstream PR while an earlier stacked PR is being evaluated. Run its CLI from the evaluator checkout, with `--root` set to a separate clean checkout of the target PR at its exact current HEAD. The evaluator code and fingerprint come from the evaluator checkout; local checks and branch/HEAD cleanliness checks run against the target checkout. Never copy downstream evaluator changes into the target branch or claim a result for a target HEAD different from the PR's current GitHub HEAD.

When migrating a legacy Issue-body ADC pointer to the append-only journal, retain the original `## Agent Development Contract` pointer block unchanged. The first journal record names the old pointer Comment ID as its predecessor (or `none` if there was no old pointer). Do not remove or edit that anchor unless a separately approved migration format records its exact prior bytes and predecessor.

Consumer Activation is separate from the fixed migration Activation. The consumer repository's approved Activation Issue ADC and append-only approval/record comments authorize only later-created non-PR Issues in that repository. New Gate Selections carry the exact Activation record identity; successor policy keeps prior selections pinned.

<a id="consumer-activation-workflow-contract"></a>
## 9 Consumer Activation workflow contract

<a id="req-f01-001"></a>
<a id="req-f01-001-repository-boundary"></a>
### 9.1 REQ-F01-001 Repository boundary

Migration issue numbers, child sets, branch pairs, and parent evidence MUST NOT supply authority in another repository.

<a id="req-f01-003"></a>
<a id="req-f01-003-append-only-approval-and-activation-history"></a>
### 9.2 REQ-F01-003 Append-only approval and Activation history

Consumer approval and Activation history are append-only comments. A record identifies the exact approved ADC, canonical Activation profile digest, setup PR merge and verified `merged_at`, admin, predecessor, and the exact trusted Required Check Run IDs with their name, App ID, head SHA, status, conclusion, and timestamps. For each required check, issuance selects the latest matching run created no later than `merged_at`, ordered by `(created_at, Check Run ID)` to resolve timestamp ties deterministically. The selected run must be completed successfully with `completed_at <= merged_at`. A failed or pending latest run at merge blocks Activation even if a later rerun succeeds; only a qualifying pre-merge run ID may be pinned. Verified PR `merged_at`, rather than the later comment publication time, is the effective Activation time. Historical reads fetch each recorded Check Run by ID and compare its pinned evidence and merge-time bound; later reruns do not replace the issuance-time evidence.

<a id="req-f01-005"></a>
<a id="req-f01-005-eligibility-by-activation-time"></a>
### 9.3 REQ-F01-005 Eligibility by Activation time

New P-ASES work is eligible only for same-repository non-PR Issues created strictly after verified setup PR `merged_at`. For a successor chain, choose the latest Activation whose verified merge time precedes the Issue creation time. Re-running gate-policy for an Issue with an existing valid Gate Selection reuses that exact historical Activation record and selection. Pre-Activation Issues remain untouched.

<a id="req-f01-007"></a>
<a id="req-f01-007-successor-activation"></a>
### 9.4 REQ-F01-007 Successor Activation

Policy or locator changes require a new setup PR and merge, append a successor Activation effective at its verified `merged_at`, and preserve prior records and selections. The successor governs only Issues created after that merge time.

<a id="req-f01-008"></a>
### 9.5 REQ-F01-008 Verified V2 Activation policy

The public Consumer Activation setup action MUST orchestrate discovery, safe setup-branch preparation, exact policy planning, any required owner decision and isolated device-auth Admin continuation, effective-policy verification, setup-PR creation, and post-merge V2 recording as one resumable transaction. Live Admin and Activation V2 operations MUST run only from an owner-controlled local interactive host (local Codex, local Claude Code, or owner-controlled local VM), pass the shared host-control guard, and use `isolated-gh-device`. Cloud, hosted, CI, remote, noninteractive, and unconfirmed contexts MUST block before live writes. The guard is an operational trust check, not cryptographic host attestation. The command MUST NOT require the user to run an unrelated manual Ruleset preparation flow before Activation. Before a V2 setup PR exists, the committed setup-branch profile bytes and exact HEAD MUST be bound to the canonical policy plan. The PR marker and V2 record MUST bind the verified setup branch, Ruleset ID, applied-record ID, and effective-policy digest. If current policy differs from an existing immutable setup PR proposal, the runtime MUST prepare a new exact setup generation and plan; it MUST NOT rewrite the old proposal or mark its old policy evidence as current. Before recording V2, the runtime MUST verify the default branch's active effective protection and complete trusted Required Check `(context, App ID)` set, and repeat the readback immediately before publication. It MUST read the branch, effective rules, Ruleset details, and legacy branch-protection endpoint; an HTTP 403 or partial response is `UNAVAILABLE`, never evidence that protection is absent. The Activation result MUST include a complete mode-specific required-setting inventory using `VERIFIED`, `NEEDS_APPLY`, `UNSUPPORTED`, or `BLOCKED`; in `external_reviewer`, V1 does not require the solo-owner managed Ruleset, so its inventory reports that setting as `UNSUPPORTED` without treating it as unmet. It MUST NOT claim `ACTIVE` while a mode-required setting is unmet.

<a id="req-f01-009"></a>
### 9.6 REQ-F01-009 Approved Ruleset management

Ruleset planning, ownership verification, effective-policy verification, and Ruleset writes MUST be owned by Consumer Activation. Ruleset writes MUST use the existing canonical plan and only the uniquely owned repository Ruleset named `P-ASES Final Delivery (managed)`. In `solo_owner`, the plan MUST bind repository and owner IDs, the Activation Issue number, default branch and current effective policy, exact committed setup-branch profile bytes/HEAD, ADC generation and Activation predecessor, trusted checks, existing managed Ruleset identity/digest and applied-record predecessor, desired payload, and open-PR impact. The setup PR MUST NOT be created until that policy is `VERIFIED`. If a write is required, one fresh `RULESET_PLAN_APPLY` chat-confirmed V3 owner decision MUST bind the exact blocker-free plan SHA and displayed approval scope. The owner action also appends and owner-authenticates the existing exact two-line Issue #57 approval through `gh`; the implementation agent does not self-authorize. Apply uses the isolated Admin browser-device client and existing durable intent, single POST/PUT, readback, and ownership-record path. An exact match is a zero-write `NOOP` and does not require a write approval. After interruption it may recover only the uniquely matching expected Ruleset and verified effective policy, then append or reuse the exact applied record without another write. An unowned same-name Ruleset, legacy conflict, 403, stale plan, or ambiguous state MUST block without mutation, blind retry, or rollback. Organization Rulesets, unrelated repository settings, permissions, secrets, and legacy protection remain read-only. For ordinary `single` and `child` workflows in either `solo_owner` or `external_reviewer` mode, Phase, Verification, Readiness, User Review, Final Delivery, and owner merge gates MUST NOT read or require Ruleset inventory, managed ownership, `NOOP`, or effective policy as a P-ASES PASS condition. GitHub enforces its branch and merge constraints when the merge is requested.

<a id="req-f01-010"></a>
### 9.7 REQ-F01-010 Existing Issue preservation

V1 Activation comments, their original `merged_at`, and every existing Issue ADC, Gate Selection, phase, PR binding, and evidence remain immutable. Runtime bug fixes and current CI, Ruleset, and review checks apply to existing Issues. An existing Issue continues to use its selected Activation and MUST NOT be moved to a successor Activation.

<a id="req-f01-011"></a>
### 9.8 REQ-F01-011 V2 effective time

V2 setup, approval, and Activation records are append-only and versioned. V2 becomes effective at the GitHub `created_at` timestamp of the Activation record comment. An Issue created after setup PR merge but before that comment is not authorized by V2; if eligible under V1, it continues to use V1.

<a id="req-f01-012"></a>
### 9.9 REQ-F01-012 Activation history prefix

Validation of an existing Gate Selection MUST validate only the authenticated Activation-history prefix ending at its selected record. A V2 record binds the exact earlier Ruleset applied-policy record ID and setup branch generation, and its Ruleset ownership history is validated only through that record. Corruption after either selected prefix MUST NOT invalidate the existing Issue. Corruption within either selected prefix MUST block. New Gate Selections and successor Activation issuance MUST validate the complete Activation and Ruleset ownership histories.

<a id="req-f01-013"></a>
### 9.10 REQ-F01-013 Bootstrap and review gates

**Status: HISTORICAL / SUPERSEDED for Issue #63.** PR #64 is merged and Issue #63 is closed under the one-time development exception, not normal P-ASES Final Delivery. The #63 merge and close sequence below is retained as audit history and must not be replayed. Unfinished Ruleset and Activation V2 work belongs to Issue #71.

Issue #63 MUST complete implementation first, then separately formalize the exact successor ADC and its generation-scoped Phase evidence. Before PR #64 merges, its current-HEAD CI, independent review, User Review, Final Delivery, and separate exact-HEAD `PR_MERGE` decision MUST pass. Final Delivery MUST evaluate current P-ASES evidence (including exact HEAD, approved ADC/Binding/Phase, Verification, Acceptance, Self-Audit, Independent Review, User Review, trusted Required Checks, PR identity, and mergeability) without reading or requiring a Ruleset or effective policy. For `solo_owner`, it emits `PASES_FINAL_DELIVERY_V3` with `review_mode=solo_owner`, null `branch_protection_sha256`, and only the P-ASES evidence it actually verified; existing V1/V2 payload and digest semantics remain unchanged. Final Delivery readiness is not merge authorization. GitHub applies its own branch and merge constraints at merge time; a rejection or ambiguous response blocks or enters read-only recovery, without bypass or a second merge request. Because Activation is post-merge work, only PR #64 uses one standalone `Refs #63` line, not a GitHub auto-closing association; ordinary PRs retain standalone `Closes #N` and GitHub's normal auto-close behavior. The shared closer detector MUST recognize GitHub's case-insensitive `close`/`closes`/`closed`, `fix`/`fixes`/`fixed`, and `resolve`/`resolves`/`resolved` keywords, with an optional colon and either `#N` or `OWNER/REPO#N`. Repository-qualified references are normalized case-insensitively before Issue identity is compared; a same-number reference to a different repository is not the same Issue. The #64 merge preflight MUST read the complete PR body, all commit messages, the planned merge message, GitHub `closingIssuesReferences`, and Issue cross-reference metadata; any auto-close relation, closer token, or incomplete read blocks the merge. Immediately after merge, Issue #63 MUST read back OPEN. The Setup PR for Consumer Activation V2 has its own exact-HEAD review and merge decision and is performed after PR #64. Only a fully verified V2 `ACTIVE` record and effective policy whose `created_at` is later than the PR #64 merge allow the finalizer to close #63 with one durable close intent and GitHub API write. If Activation or policy verification fails, #63 stays OPEN. All Ruleset discovery, plan/apply, ownership evidence, and effective-policy verification needed for Activation occur in the post-merge Consumer Activation flow; they are not pre-merge PR #64 gates.

The typed Activation-owned current-base transition remains narrow for any supported workflow where Activation precedes a PR merge. It MUST preserve the original `ExecutionBinding`, V1 `PRBinding`, and frozen base bytes, and accepts only a create-only record proving frozen base A is an ancestor and the first parent of the exact Activation V2 setup merge B; the V2 record and setup PR identities agree; the setup PR and A..B change only `.agent/project.json`; current main and PR base equal B; the profile bytes at B and exact PR HEAD match the Activation profile digest; and the target code patch is unchanged across A→B. The latest PRBinding generation references this evidence. `pr ensure`, Readiness, and Final Delivery apply the same live verification. Ordinary or unknown main advancement, wrong setup PR/merge SHA, profile mismatch, missing evidence, or a different PR/repository/Issue blocks; generic base drift is never accepted. In the Issue #63 two-stage order, Activation occurs after PR #64 merges, so a later Activation base advance is not a prerequisite or substitute for #64's pre-merge base checks.

<a id="req-f01-014"></a>
### 9.11 REQ-F01-014 Activation-scoped temporary admin authentication

Only `delivery consumer-activation-admin-plan` and `delivery consumer-activation-admin-apply` may request temporary administrator authentication. Each command uses a separate child-process session. `isolated-gh-device` is the only supported mode: run `gh auth login --hostname github.com --web --git-protocol https --insecure-storage` from the confirmed local interactive terminal in a new private mode-0700 `GH_CONFIG_DIR`, with ambient `GH_TOKEN`, `GITHUB_TOKEN`, `GH_ENTERPRISE_TOKEN`, and `GITHUB_ENTERPRISE_TOKEN` removed from the login and later Admin API child environments. Verify the authenticated human owner and repository Admin permission before complete policy reads. If local confirmation, device authentication, owner identity, or any policy source is unavailable or incomplete, stop as `UNAVAILABLE/BLOCKED`; never use normal `gh` configuration, PAT, App, Network-secret, SDK, direct REST, or another writer as a fallback.

Device authentication is authentication only, not approval. Clear the private device config in `finally`; deleting that directory does not revoke the GitHub OAuth grant. Normal `GH_CONFIG_DIR`, token variables, and ordinary `gh` commands remain unchanged. Do not expose credentials in logs, arguments, JSON, artifacts, or chat. Same-OS-user subprocesses are not a strong sandbox.

Before any Ruleset action, the selected Admin client MUST verify the authenticated stable user ID equals the configured repository owner ID, repository ID and owner login match, `permissions.admin=true`, collaborator permission is `admin`, and branch protection, Ruleset inventory, and effective branch rules are fully readable. A 403 or incomplete read is unavailable, never evidence of absent protection. Admin-plan is read-only against GitHub and writes a canonical local plan only when blocker-free; Admin-apply revalidates that exact plan and the independent operation approval before using the existing durable-intent/single-writer/readback path. Ruleset verification remains part of the resumable Activation transaction. GitHub API calls in P-ASES use only `gh` through `runtime/p_ases/github.py`; request JSON is passed on stdin with `gh api --input -`.

<a id="req-f01-015"></a>
### 9.12 REQ-F01-015 Owner-authorized decisions and separated operations

**Historical Issue #63 Phase journal:** the Issue #63-specific V1/V2/V3 rebaseline rules below describe immutable records and a retired writer. Issue #63 is closed. Do not append, reinterpret, or replay its specialized Phase journal; current Issue work follows the generic current-ADC routes.

For self-authored `solo_owner` User Review, `evaluate_user_review` receives the validated session, full feedback snapshot, pinned `repository_owner_user_id`, fresh `pr_author_user_id`, independent `authenticated_verifier_user_id`, policy-derived `allowed_human_user_ids`, and typed V1, V2, or V3 User Review evidence. Repository ID `1401910271` and owner User ID `3744776` are pinned independently of the authenticated read-only verifier. Fresh repository metadata and PR author data must match those pins; comment actor ID must match the pinned owner. The read-only verifier is a transport identity and may differ from the owner; it is never approval evidence or the owner allowlist. A PR author's formal `APPROVED` review is never accepted in `solo_owner` mode.

V1 delegated-relay and V2 `owner_local_tty_v1` meanings remain unchanged. V3 uses `PASES_OWNER_DECISION_V3` or `PASES_USER_REVIEW_DECISION_V3` and `evidence_channel=chat_confirmed_gh_v1`. It records operator-reported direct same-conversation user approval plus an authenticated GitHub owner action; it is not an independent relay and not a signed or cryptographically authenticated chat event. The approval scope digest binds the presentation; it does not attest who said it. The chat integration must receive the actual user-role event in the same conversation and ask for approval of the displayed repository, Issue, operation, exact ADC/plan SHA or PR+HEAD, and scope. A vague continuation, assistant text, another chat without trusted transfer, CLI flag, arbitrary JSON/file, or unverified role fails with `CHAT_CONFIRMATION_REQUIRED` or `CHAT_PROVENANCE_UNAVAILABLE`. If the host cannot provide the direct user-role event, do not claim approval or write a V3 record. Owner-decision carriers are recognized only at the exact HTML comment prefix; User Review carriers are recognized from the top-level JSON `schema`. Incidental prose mentions do not enter either history, and unknown/malformed records in carrier position still fail closed. No approval TTY, plan-SHA retyping, or manual GitHub UI comment is required.

`delivery owner-authorize-plan` remains a read-only exact-scope preview. The existing V3 `owner-authorize-commit` integration remains unavailable to a CLI because a CLI cannot authenticate a chat user-role event; only the in-process chat integration can pass the V3 typed grant. Ordinary Issue operations covered by Issue #81 use the distinct V4 operator-reported CLI route in §11. Immediately before a GitHub write, either route revalidates the clean source HEAD, exact plan, pinned repository/owner IDs, current Issue/PR/ADC/Ruleset subject, and authenticated GitHub actor ID. A stale subject, non-owner actor, 403, malformed comment URL, edited/deleted/duplicate record, or ambiguous write blocks. Every GitHub API operation uses `gh` via `GitHub`; POST JSON goes to stdin. Repository fetch/push and remote-ref/object readback use the existing Git boundary and are the only GitHub-hosted transport exception; they do not read or write GitHub API state. Read-only recovery never repeats a POST.

`ADC_SUPERSEDE`, `RULESET_PLAN_APPLY`, `USER_REVIEW`, and each exact PR_MERGE target are separate one-time operations. V3 records bind repository, Issue, operation, subject digest, plan and approval-scope digests, optional PR/HEAD, owner actor, evidence channel, and append-only predecessor. Keep all V1/V2 bytes and meanings. Cross-version replays, duplicates, gaps, edits, deletions, incomplete pagination, and wrong direct/list/direct identity fail closed. `ADC_SUPERSEDE` binds the successor bytes and current approved predecessor pointer; after its exact approval, the existing ADC writer publishes/readbacks the generation. The phase runtime verifies the typed V3 `ADC_SUPERSEDE` decision against the current ADC SHA before appending technical Intent/Applied records. This is automatic technical phase evidence and does not create a separate `PHASE_REBASE` decision. `RULESET_PLAN_APPLY` binds the exact blocker-free Ruleset plan; after V3 owner decision it also appends and owner-authenticates the existing exact two-line Issue #57 approval, then uses the existing single Ruleset writer. `USER_REVIEW` V3 binds exact session, Readiness, ADC, PR HEAD, prior full feedback digest, plan and approval scope; its typed evidence enters the same evaluator and Final Delivery rereads the full carrier chain and feedback snapshot. It never creates a formal self-approval. Setup PR merge and PR #64 merge each require separate exact current HEAD plans and approvals. A merge is issued at most once after all gates pass; uncertain responses are resolved by GitHub readback only.

For Issue #63, preserve the existing `PASES_PHASE_REBASE_INTENT_V1` / `PASES_PHASE_REBASE_APPLIED_V1` pair as the immutable record of the original physical `ready -> requirements` label update, bound to its historical baseline and first approved successor ADC pointers. Both publicly published V1 payloads include `executor_user_id`; validate it against the stable GitHub User author and require the Applied author to match the Intent author. Retain backward compatibility for a V1 payload whose optional field is absent by using the stable GitHub User author as actor evidence; do not reinterpret V1 against a newer current pointer or rewrite history. Ordinary later ADC generations append contiguous `PASES_PHASE_REBASE_INTENT_V2` / `PASES_PHASE_REBASE_APPLIED_V2` pairs linked to the immediately preceding Applied ID and canonical digest. The two exact #63 recovery generations authorized by the current ADC use V3 instead, as defined by REQ-F01-018. Duplicates, skipped or incomplete earlier generations, pointer drift, edited evidence, and missing predecessors block. When an ordinary V2 generation finds #63 already at `phase:requirements`, it uses `adopt_existing_requirements`, preserves the complete sorted label set, and makes zero label-write calls. Every append rechecks full history, Issue body/labels, approved ADC pointer, and authenticated executor. An interrupted Intent may be completed only by appending its exact matching Applied record after readback; a completed generation is a read-only `NOOP`.

Before a new ADC is published with `state=approved`, the shared approval-ready preflight MUST reject a draft/proposal title, a draft-only header, a nonfinal `State`/`Status`, a malformed predecessor declaration, or a declared predecessor that does not match the current verified approved pointer. An Issue #63 successor MUST declare that current pointer. The owner-authorization preview, chat-confirmed commit, ADC publisher, and direct CLI publication MUST use the same check before any publication write. This preflight does not grant or replace exact-SHA approval. Structural `parse_adc`, historical-generation verification, and draft publication retain compatibility with immutable older approved records whose body contains draft-only text; no historical comment or pointer is rewritten.

<a id="req-f01-016"></a>
### 9.13 REQ-F01-016 Native Independent Review execution and confidence

A current exact-subject Independent Review requires one dedicated host-native child reviewer to be spawned and joined and to return its own valid result for the repository, Issue, PR, approved ADC, HEAD, complete diff, checklist, and test evidence. Its V2 context artifact must provide an evidence-backed result for every current ADC requirement and Reviewer Checklist ID, with exact set equality; an omitted, duplicated, unknown, or non-PASS unit blocks. The child authors the complete result. The host must perform the child lifecycle even when it cannot provide spawn/session, reviewer, or implementation-binding identifiers. Those identifiers are optional provenance metadata: record every value the host provides; report `HIGH` confidence only when all required available identities match, and report `LIMITED` with the missing identifiers otherwise. Missing identifiers alone never mean the review was skipped and never block an otherwise valid review.

No child result, failed or unknown spawn/join, implementation-context reviewer identity, stale or malformed result, available mismatching binding, incomplete checklist/unit set, non-PASS verdict, unresolved A/B finding, or unresolved reviewer-designated blocking C finding remains a blocker. `PASES_INDEPENDENT_REVIEW_V3` carries exact review-unit results and a boolean `blocks_readiness` on each finding; it may be true only for C. Unresolved A/B findings remain blocking by severity, and unresolved C findings block only when the child marks them. A parent or implementation agent cannot author or complete a missing child result. The raw child result remains unchanged. Preserve V1/V2 artifact bytes and all other Verification, Acceptance, Self-Audit, Required CI, Readiness, User Review, Final Delivery, and merge gates. Context IDs and operator-reported host IDs are not cryptographic proof of host authenticity.

<a id="req-f01-018"></a>
### 9.14 REQ-F01-018 Exact Phase evidence recovery

**Status: RETIRED; historical record only.** This section preserves the former Issue #63 ADC-edge recovery contract for audit. The `runtime/p_ases/phase_rebaseline.py` writer is retired and MUST NOT be restored or invoked. The published #63 journal and merged PR #64 remain unchanged; active lifecycle operations use generic/current-only readers, while sealed V1 adoption remains a separate compatibility path. Issue #63 was later closed under the one-time development exception, not through ordinary P-ASES Final Delivery; the unfinished Ruleset/Activation V2 work was handed to Issue #71. The exact details below describe what the historical ADC authorized and are not current authority.

At the time, Issue #63's approved ADC authorized `PASES_PHASE_REBASE_INTENT_V3` / `PASES_PHASE_REBASE_APPLIED_V3` for exactly two incomplete historical ADC edges: #6271832228 (SHA-256 `221e62a86a5b682237948abec1ee287d24d3808a9ad4fa22960be2c869fdcd05`) → #6468215907 (SHA-256 `6b2ab1c83aead86efe602b700bdfd33807d1675a56089a6a3ffc29175e2b601a`), then #6468215907 → #6469056354 (SHA-256 `f03465611fda6df485b323beab212f132cb9df2145827d46d0f0525445584efe`). Preserve all V1 and V2 records and bytes. The historical first V3 edge recorded and, only when the complete label state was exactly `phase:execution`, performed at most one label update to `phase:requirements`. The historical second edge adopted existing `phase:requirements`, recorded identical before/after labels, and performed zero label updates. Each V3 Intent and Applied record binds the exact ADC predecessor/successor IDs and SHA-256 values, immediately preceding Applied ID and payload digest, Issue body digest, full sorted label state, operation/phases, and authenticated executor. Every mutation is followed by exact readback. Exact retries are read-only; an interrupted write may append only its matching Applied record after proving whether the one permitted label update already took effect. Any other ADC edge, phase, label change, history gap, edited/deleted record, duplicate, actor mismatch, or uncertain API result blocks without a repeated label write. After both exact recovery generations, ordinary later ADC generations use V2.

<a id="req-f01-031"></a>
### 9.15 REQ-F01-031 Generic Phase restart authorization

The current approved ADC may contain one strict marker block `<!-- PASES_PHASE_RESTART_AUTHORIZATION_V1\n<canonical-json>\n-->` outside fenced code. Its JSON has exactly `schema`, `target_issue`, `from_phase`, `to_phase`, `max_applications`, and `reason`; it must be canonical, unique, and have schema `PASES_PHASE_RESTART_AUTHORIZATION_V1`, `target_issue=self`, `from_phase=execution`, `to_phase=requirements`, and integer `max_applications=1`. `reason` is trimmed non-empty text of at most 500 characters with no control characters. The whole current ADC pointer/SHA and marker digest identify the authority. Prose, CLI flags, local files, assistant text, fixed Issue IDs, or SHA allowlists are not authorization.

<a id="req-f01-032"></a>
### 9.16 REQ-F01-032 Eligible Issue and Binding

The generic restart accepts only an open non-PR ordinary Issue of kind single or child by [REQ-KIND-001](#req-kind-001), exactly one `phase:execution`, and a fully verified current ExecutionBinding. Repository/Issue IDs, current approved ADC pointer/SHA, frozen base, dedicated branch, worktree, initial HEAD, and Binding generation must all match. Read every live label and directly referenced current operation record before a write; do not traverse historical ADC or full Binding/Phase generations as a fallback. Missing, stale, edited, duplicate, mismatched, incomplete, 401/403/404, 429, or 5xx reads block with zero GitHub writes. The former Issue #63-specific `phase_rebaseline.py` writer is retired; sealed V1 adoption compatibility and immutable #63 history are preserved.

<a id="req-f01-033"></a>
### 9.17 REQ-F01-033 Append-only Phase restart records

Append canonical `PASES_PHASE_RESTART_INTENT_V1` and `PASES_PHASE_RESTART_APPLIED_V1` technical records. Bind repository name/ID, Issue number/stable ID, complete sorted labels before/after, approved ADC comment ID/SHA/length, Binding generation ID/digest, predecessor active Phase generation ID/digest (nullable only when none exists), authorization marker digest, transition, reason, authenticated human executor ID, and canonical UTC timestamps. The predecessor is the latest verified Applied or Phase Decision event before Intent. An incomplete restart Intent from any earlier ADC generation blocks new Phase operations. Restart history discovery MUST conservatively retain any comment whose first non-whitespace text begins `PASES_PHASE_RESTART_` or whose bounded malformed comment prefix made only of comment punctuation/whitespace is followed by that reserved family; it MUST then reject every noncanonical candidate instead of treating it as absent. Ordinary prose that mentions the family away from the comment-header position is not a candidate. Read each record direct/list/direct and validate Issue/repository/API/HTML URLs, author, created/updated equality, and exact body. Preserve every predecessor ADC, Binding, Phase Decision/receipt, Gate, and Activation record byte-for-byte.

<a id="req-f01-034"></a>
### 9.18 REQ-F01-034 One-shot label transition and recovery

After complete read-only preflight, append and verify the exact Intent; re-read the approved ADC, Binding, full labels, and predecessor Phase generation; then perform at most one full-label replacement from the exact `phase:execution` snapshot to the exact `phase:requirements` snapshot and read it back. Append Applied only after exact state readback. On timeout or ambiguous response, reconcile through read-only reads; never resend a possibly applied label write. An exact completed replay is read-only `NOOP` only when the complete current labels equal the recorded after-state, or a contiguous, current-generation Phase Decision chain proves the current phase. Every receipt used by that chain is independently revalidated against the current ADC artifact allowlist, ADC-authorized skip reasons, the exact regular blobs and SHA-256 values at its recorded branch commit, and the normal READY traceability checks; its Issue carrier must still be immutable and authored by the authenticated GitHub User. Historical READY validation MUST materialize every relevant traceability target at the receipt commit, including documents linked for ADC-authorized skipped specification or design roles, while loading executable test sources only from rows for requirements in the current ADC. The ordinary traceability validator MUST still enforce path, anchor, allowlist/skip, exact-blob, and source checks. A later `phase:execution` requires rebuilding the same-generation READY proof. Rollback, unexplained phase movement, malformed reserved restart or Decision markers, or unrelated label changes block. GitHub API label replacement does not provide a repository-wide lock; the runtime enforces one P-ASES writer and rechecks immediately before the write.

<a id="req-f01-035"></a>
### 9.19 REQ-F01-035 Active Phase generation

The exact Applied record starts the new active Phase generation, bound to the current approved ADC and Binding generation. Normal phase evidence must verify that generation before issuing new receipts. After a restart, new phase receipts use `PASES_PHASE_DECISION_V2`, binding the Applied comment ID and exact body SHA-256; V1 serialization and prior V1 bytes remain unchanged. The decision reader recognizes the exact plain-text `PhaseDecision.body()` format for both V1 and V2 and verifies each history carrier direct/list/direct. Every generation lookup MUST compare the initially discovered restart/Decision candidate IDs and exact bodies with the subsequent verified history before returning, so an edited/deleted marker cannot disappear between reads. When no restart record exists, a current-generation lookup MUST reject malformed reserved Phase Decision candidates and canonical V2 decisions that lack an Applied predecessor; well-formed historical V1-only history remains compatible and returns the ordinary ADC/Binding generation. Existing specification/design/ready/execution receipts remain readable historical evidence but cannot satisfy a transition in the restarted generation. Requirements through later Execution evidence are produced again with the normal validators.

<a id="req-f01-036"></a>
### 9.20 REQ-F01-036 Issue #63 compatibility

**Status: RETIRED; historical requirement text retained for lineage.** The former Issue #63-specific `phase_rebaseline.py` writer and specialized active route are retired. Preserve sealed V1 adoption compatibility and all published #63/#64 records as immutable history. Current active Phase operations use generic/current-only readers; the generic phase-restart compatibility alias has no Issue-number-specific routing, and closed #63 fails the ordinary live-state preflight.

<a id="req-f01-037"></a>
### 9.21 REQ-F01-037 ADC is the sole Phase restart approval

The exact approved ADC and its single valid typed authorization are the sole approval for this one phase reset. No separate Owner plan, terminal input, approval comment, or chat confirmation is required. Intent/Applied comments are technical records, not approval. This authority cannot be reused for Ruleset, Activation, review, merge, or Issue closure.

<a id="req-f01-038"></a>
### 9.22 REQ-F01-038 Missing historical Binding provenance

When the original ExecutionBinding bytes are unavailable, report BLOCKED_BINDING_PROVENANCE_MISSING and keep the reported five-generation digest as an opaque historical reference. Its provenance remains UNVERIFIED. Never reconstruct, relabel, append to, or overwrite that history, and never synthesize a V1 ExecutionBinding or describe this epoch as a sixth Binding generation.

<a id="req-f01-039"></a>
### 9.23 REQ-F01-039 One-time epoch authorization

Only the exact approved successor ADC authorization marker may create a prospective Issue #71 execution epoch. Bind the current approved ADC bytes, repository and owner IDs, Issue identity and body digest, predecessor ADC and active Phase generation, retired Intent, selected base and branch, transition, reason, and max_applications=1. Missing, changed, duplicate, stale, or reordered values block before a write.

<a id="req-f01-040"></a>
### 9.24 REQ-F01-040 Append-only epoch journal

Record a distinct canonical V2 Intent and matching Applied comment. Bind stable repository and Issue IDs, authenticated owner actor, current ADC pointer and marker digest, predecessor Phase generation, retired V1 Intent identity and digest, UNVERIFIED Binding provenance, exact base and branch, complete before/after labels, unique epoch ID, timestamps, and exact Intent digest. GitHub is the durable journal; local state is only a verified attachment for that epoch.

<a id="req-f01-041"></a>
### 9.25 REQ-F01-041 One-shot epoch migration

After complete direct/list/direct readback, establish the dedicated branch and workspace at the exact authorized base, append one Intent, make at most one complete-label replacement from phase:ready to phase:requirements, verify the full Issue snapshot, and append one matching Applied record. An interruption, timeout, duplicate, or mismatch is read-only recovery; never resend an ambiguous label update or append a duplicate record.

<a id="req-f01-042"></a>
### 9.26 REQ-F01-042 Epoch-2 predecessor migration evidence

A complete V2 Intent/Applied pair and verified workspace attachment established the current execution epoch during the original epoch-2 migration. Following the approved epoch-3 rebaseline, that V2 pair is immutable predecessor history; it cannot establish the current Issue #71 generation. Current Phase, readiness, verification, review, PR, and delivery readers bind to the active epoch-3 identity and accept only its current evidence. Earlier Phase receipts and V1 history remain immutable and readable as history but cannot yield current-epoch PASS. Missing, stale, duplicated, edited, or mismatched epoch state fails closed.

The Issue #71 PR bridge stores the active digest in `PASES_PR_BINDING_V4.execution_epoch_sha256`; its work checkpoint stores it in `PASES_WORK_CHECKPOINT_V3.execution_epoch_sha256`. Neither schema may also carry an ExecutionBinding V1 or Issue #63 adoption identity. Ordinary V1 and adopted PRBinding/checkpoint bytes remain unchanged. `work base`, `work branch`, `work bind`, and `work recover` cannot create or reconstruct the Issue #71 epoch; the dedicated epoch reader is authoritative. PR #75 uses the single deferred-close association `Refs #71`; current-epoch PR ensure must validate the association mode from its requested body, require the same mode on direct PR readback, and leave PR metadata unchanged.

<a id="req-f01-043"></a>
### 9.27 REQ-F01-043 Agent-neutral local eligibility

One shared eligibility guard at CLI and direct-runtime live-operation entrypoints admits owner-controlled local interactive Codex, Claude Code, and owner-controlled local VMs with identical semantics. It requires an interactive owner-controlled host, operator confirmation, authenticated owner identity, and complete current Admin readback. Known hosted, Cloud, CI, remote, noninteractive, and unknown-control contexts are rejected before live writes. Agent identity and absence of a Cloud marker are not proof of locality; owner control is an operational assumption, not cryptographic host attestation.

<a id="req-f01-044"></a>
### 9.28 REQ-F01-044 Isolated device authentication and complete Admin readback

Live Admin access uses only isolated-gh-device and gh api with a fresh private mode-0700 GH_CONFIG_DIR. Remove GH_TOKEN, GITHUB_TOKEN, GH_ENTERPRISE_TOKEN, and GITHUB_ENTERPRISE_TOKEN from Admin children. Never fall back to ordinary credentials, PAT, App tokens, network secrets, SDKs, direct REST clients, or a second writer. Repeat complete local policy readback before any proposed plan or apply. 401, 403, 429, 5xx, malformed, incomplete, or identity-mismatched reads remain UNAVAILABLE/BLOCKED; a legacy-protection 404 is NOT_CONFIGURED only after all required repository, identity, branch, effective-rule, and Ruleset reads are complete and consistent.

<a id="req-f01-045"></a>
### 9.29 REQ-F01-045 Separated Ruleset and merge authority

**Historical Issue #63 outcome:** Issue #63 was closed under the one-time development exception before V2 Activation. Its unfinished Ruleset/Activation V2 work was handed to Issue #71. Do not treat #63 as open or invoke its former finalizer.

ruleset_management.py::apply_ruleset_plan remains the sole Ruleset writer. Applying a Ruleset requires separate exact-plan RULESET_PLAN_APPLY authority for the recomputed current plan and complete before/after readback. Setup PR merge requires separate exact-HEAD PR_MERGE authority. ADC approval, authentication, Issue edits, epoch creation, CI, and code review authorize neither operation. Missing chat user-role provenance yields CHAT_PROVENANCE_UNAVAILABLE and zero approval-dependent writes. Keep Issue #71 open until Activation V2 is ACTIVE and all post-activation and time-order checks pass; Issue #63 remains closed.

<a id="req-f01-046"></a>
### 9.30 REQ-F01-046 Compatibility and epoch test coverage

Issue #63 and PR #64 are preserved as immutable compatibility history. Regression coverage may read and validate their records, but must not replay the retired Issue #63 writers or perform new Issue #63 operations.

Preserve Issue #57 V1, Issue #63 and PR #64 history, predecessor ADC/Binding/Phase comments, and Issue #72/PR #73 byte-for-byte and behavior-for-behavior. Cover epoch authorization, journaling and recovery; active-reader isolation; local Codex/Claude parity and local VM acceptance; hosted, CI, remote, and unknown-context refusal; direct-runtime enforcement; device-auth separation; Admin 401/403/404/429/5xx and partial reads; stale plans; separate approvals; and zero writes on every blocked path.

<a id="req-f01-047"></a>
### 9.31 REQ-F01-047 Retire the first V1 migration

Preserve the first successor ADC, its exact incomplete Intent, dedicated branch, predecessor ADC/Phase/Binding records, Issue #57 V1, Issue #63, PR #64, and Issue #72/PR #73 unchanged. The incomplete V1 Intent is retired history: never edit, delete, retry, complete, attach, or select it as the current epoch.

<a id="req-f01-048"></a>
### 9.32 REQ-F01-048 Exact V2 marker binding

The sole new migration authority is the exact PASES_EXECUTION_EPOCH_AUTHORIZATION_V2 marker in the current approved ADC. It binds the predecessor ADC, retired Intent and body digest, active Phase Applied and digest, repository/owner/Issue identities, exact Issue body digest, base ref/SHA, dedicated branch, reason, ready-to-requirements transition, and max_applications=1. Any missing, changed, duplicate, stale, or reordered field blocks before writes.

<a id="req-f01-049"></a>
### 9.33 REQ-F01-049 Distinct V2 Intent and Applied records

The V2 journal binds the current ADC marker digest, stable repository and Issue IDs, owner actor, predecessor Phase generation, retired V1 Intent, old Binding provenance UNVERIFIED, exact base and branch, complete labels, unique epoch ID, canonical timestamps, and exact Intent body digest. V1 and V2 journals remain distinct, and ExecutionBinding V1 is never mutated.

<a id="req-f01-050"></a>
### 9.34 REQ-F01-050 Partial migration is permanently non-retryable

Create the authorized epoch-2 branch and workspace from the exact base, then perform the one authorized Intent/label/Applied sequence. On interruption or ambiguous outcome, recovery is read-only. Any partial V2 result stays blocked and requires a separately approved successor ADC that defines the next safe action.

<a id="req-f01-051"></a>
### 9.35 REQ-F01-051 Fresh Phase evidence before implementation

Keep the Issue body unchanged through the migration and fresh requirements, specification, design, and ready Phase receipts so the pinned body digest remains valid. Establish the new epoch before issuing any current-epoch Phase PASS. Retired V1 Intent and predecessor READY/PASS receipts remain history and cannot produce current-epoch PASS.

<a id="req-f01-052"></a>
### 9.36 REQ-F01-052 Local Activation V2 implementation scope

After the new epoch and Phase sequence pass, implement the inherited Issue #71 local Activation V2 contract, including common CLI and direct-runtime locality enforcement, local Codex and Claude Code parity, isolated device authentication, and Admin readback failure semantics. Reuse the merged Activation V2 implementation and sole Ruleset writer. Require separate exact-plan RULESET_PLAN_APPLY and exact-HEAD PR_MERGE authority; do not add a provenance bypass.

<a id="req-f01-053"></a>
### 9.37 REQ-F01-053 Synchronized artifacts and distributions

Update the affected specifications, design, test Oracles and traceability, applicable workflow Skills, all three adapter READMEs, and Issue status evidence. Generate dist outputs only through python tools/build_dist.py. Keep the OpenAI, Claude, and Antigravity host packages independent.

<a id="req-f01-054"></a>
### 9.38 REQ-F01-054 Required focused and regression tests

Cover retired V1 handling, exact V2 marker and journal validation, active-reader isolation, one successful transition, failure after each V2 write boundary, local Codex/Claude parity, local VM acceptance, Cloud/hosted/CI/unknown refusal, direct-runtime enforcement, authentication separation, Admin read failures, separated approval gates, and zero writes on every blocked path.

<a id="req-f01-067"></a>
### 9.39 REQ-F01-067 Epoch-3 predecessor preservation

Preserve every predecessor ADC, Binding, epoch, Phase receipt, Issue comment, and PR #74 byte-for-byte. The historical Binding remains UNVERIFIED; the epoch-3 execution identity is a distinct forward generation and never claims to restore or extend that Binding. Only the exact current approved successor ADC pointer and verified epoch-3 Intent/Applied pair and attachment can establish the active generation.

<a id="req-f01-068"></a>
### 9.40 REQ-F01-068 Canonical Phase artifact impact

The approved successor ADC must parse exactly one Specification row for docs/specs/workflow-spec.md and docs/specs/runtime-spec.md, one Design row for docs/design/workflow-design.md, and one Testing row for docs/testing/pases-lifecycle-tests.md, docs/testing/runtime-tests.md, and docs/testing/traceability.md. Commit these final bytes before issuing fresh Phase receipts. Other impacted runtime, tests, Skills, adapters, status evidence, and generated distribution files remain within the inherited contract but do not change the Phase artifact-role rows.

<a id="req-f01-069"></a>
### 9.41 REQ-F01-069 Frozen migration preflight

Before the one-time migration, verify the exact approved ADC and predecessor chain, complete Issue body and labels, pinned repository/Issue/owner IDs, old epoch and READY evidence, deviation and blocker records, PR #74 head, main@07481c4b451a81750a6c2e1a6a18bdfd4e3459c2, and the existing clean local epoch-3 branch at that base with no remote branch. Drift, missing evidence, or incomplete reads block before a journal or label write. Do not recreate, reset, commit, or push the branch as part of this migration preflight.

<a id="req-f01-070"></a>
### 9.42 REQ-F01-070 Exact successor authorization

Only the unique canonical PASES_ISSUE_PHASE_EPOCH_REBASE_AUTHORIZATION_V1 marker in the current approved ADC authorizes the epoch-3 transition. Its exact typed payload binds the approved predecessor and successor ADCs, repository/Issue/owner, Issue body, predecessor epoch and phase generation, old READY receipt, deviation and blocker, PR head, base and local branch, complete before/after labels, transition, and one-application limit. Missing, duplicate, reordered, edited, stale, or mismatched evidence blocks without writes.

<a id="req-f01-071"></a>
### 9.43 REQ-F01-071 One-shot epoch-3 transition and recovery

Append and verify one immutable Intent, perform at most one complete-label replacement from the exact phase:ready state to phase:requirements, append one matching Applied record, and verify the local epoch identity and workspace attachment. Read direct/list/direct comment evidence and full Issue labels. Ambiguous Intent, label, or Applied writes are reconciled only through read-only readback; a persistent attempt marker prevents a second POST or PUT. Preserve older migration records as history and never reconstruct the V1 Binding.

<a id="req-f01-072"></a>
### 9.44 REQ-F01-072 Fresh Phase receipts before implementation

Commit the final specification, design, and test-oracle documents before reissuing requirements → specification → design → ready receipts under the epoch-3 generation. The READY receipt must validate the current document bytes and traceability at the exact pushed branch HEAD. Only after READY passes may Issue #71 advance normally to phase:execution. PR #74 product/runtime/test changes and its A/P2 fix are carried only after that transition; its old Phase, Binding, checkpoint, readiness, and delivery evidence remain historical.

<a id="req-f01-073"></a>
### 9.45 REQ-F01-073 Active identity in Readiness evidence

Readiness evidence references must be derived from the fully validated active execution identity. Issue #71 uses its epoch file and verified workspace attachment, ordinary Issues use only their validated V1 Binding, and Issue #63 uses its adopted-epoch evidence. Every emitted identity path must exist and be the active validated source. Issue #71 must not report the retired missing execution-binding.json path.

<a id="req-f01-074"></a>
### 9.46 REQ-F01-074 Supersede the prior implementation PR

Keep PR #74 open and unchanged until one replacement, non-draft Issue #71 PR from epoch 3 is fully verified. Then update PR #74's body to identify the replacement and close PR #74 as superseded. Do not merge either PR without separate explicit owner authorization for that exact PR at its current HEAD.

<a id="req-f01-075"></a>
### 9.47 REQ-F01-075 Inherited Activation and delivery gates

All inherited Issue #71 local Codex/Claude Code Admin authentication, complete current policy readback, separate exact Ruleset, Setup PR merge, and Activation approvals remain in force. Issue #63 protections and all inherited tests, documentation, review, CI, and delivery gates remain unchanged. A 403 or incomplete policy read is unavailable evidence, never proof that protection is absent. No Ruleset write, Setup PR merge, Activation, Issue #63 closure, PR merge, release, tag push, or parent activation occurs without its separate exact authorization.

<a id="req-f01-090"></a>
### 9.48 REQ-F01-090 Preserve the current execution origin

Keep the approved ADC chain, Issue #71 body, epoch-3 origin identity and attachment, historical Binding, branch/worktree, PR #74, and prior evidence unchanged. The epoch remains rooted at ADC #6881591677 and must be verified through the complete approved successor chain. Keep Issue #71 open.

<a id="req-f01-091"></a>
### 9.49 REQ-F01-091 Exact verification-rework authority

Only the canonical `PASES_ISSUE_VERIFICATION_REWORK_AUTHORIZATION_V2` marker in the exact approved successor ADC may authorize this transition. It binds predecessor ADC #6886911700, immutable epoch origin and Phase generation, pre-bootstrap branch/PR baseline, full Issue state, and the bootstrap path allowlist. The predecessor V1 marker remains immutable history and cannot authorize rework.

<a id="req-f01-092"></a>
### 9.50 REQ-F01-092 Bounded bootstrap commits

Permit one to three descendant commits from pre-bootstrap HEAD `b781ddf1bd6eb5067e87f269da4b1306341e682d`; every changed path must be in the exact successor ADC allowlist. The complete local worktree must be clean after commits. Bootstrap must not change User Review identity, profile review mode, Activation, PR #74, or Issue #63 behavior.

<a id="req-f01-093"></a>
### 9.51 REQ-F01-093 Exact PR #75 subject

Push only the authorized bootstrap commits to existing PR #75. Before evidence collection and rework, require the PR open and non-draft, based on `main@07481c4b451a81750a6c2e1a6a18bdfd4e3459c2`, with its HEAD equal to the exact local bootstrap HEAD. Re-read local, remote, and GitHub identities immediately before the Intent and label update.

<a id="req-f01-094"></a>
### 9.52 REQ-F01-094 Fresh exact-head delivery evidence

After the bootstrap push, produce fresh Verification, Acceptance, Self-Audit, Independent Review, Required CI, and Review Readiness at the exact pushed HEAD under the current approved ADC. Bind the rework Intent to the actual ADC pointer, bootstrap/PR HEAD, fresh Readiness digest, epoch origin, active Phase generation, Issue body/labels, owner, and repository identities. The earlier Readiness digest is historical only. Any stale gate or identity mismatch blocks before writes.

<a id="req-f01-095"></a>
### 9.53 REQ-F01-095 One-shot verification-to-requirements rework

Use one append-only Intent, at most one full-label replacement from the exact verification state to requirements, and one matching Applied record. Verify direct/list/direct comment history and full Issue state. Never retry an ambiguous write. Applied becomes the active Phase generation while epoch 3 and its attachment remain unchanged.

<a id="req-f01-096"></a>
### 9.54 REQ-F01-096 Fresh Phase sequence before implementation

At the same bootstrap HEAD, publish fresh requirements → specification → design → READY receipts under the new active Phase generation. Only after READY passes may Issue #71 advance normally to execution and receive the Issue #71-only `solo_owner` User Review identity correction. Preserve Issue #63 behavior. Run final exact-head evidence, CI, Readiness, and User Review required by the inherited contract.

<a id="req-f01-097"></a>
### 9.55 REQ-F01-097 Separate delivery and Admin gates

Keep all other inherited delivery gates unchanged. PR merge requires separate owner authorization for exact current PR #75 HEAD. This ADC does not authorize Admin policy changes, Ruleset or Setup PR writes, Activation, release, tag, Issue #63, or Issue-close writes.

<a id="req-f01-098"></a>
### 9.56 REQ-F01-098 Preserve the pending rework operation

Keep Issue #71, its body and OPEN state, approved ADC history, epoch-3 origin, active Phase generation, branch/worktree, PR #74 and PR #75, original pre-Intent PASS Readiness, pending Intent #6888474848, and all historical records unchanged. Recovery must bind the exact existing Intent and must not post another Intent.

<a id="req-f01-099"></a>
### 9.57 REQ-F01-099 Bound the Recovery commit

Permit at most one Recovery commit descended from `4185a510054a2a8781659191c1a48178336f8571`. Require every changed path to be in the Recovery ADC's exact 16-path allowlist. Generate the three distribution mirrors only with `python tools/build_dist.py`. Require a clean worktree and equal local/remote HEADs before any Issue write.

<a id="req-f01-100"></a>
### 9.58 REQ-F01-100 Verify the successor Recovery authorization

Validate the exact approved ADC #6888665795 and its exact-byte Recovery marker, the complete approved ADC chain, the exact pending Intent comment/body digest, the original ADC identity in that Intent, the recorded original Readiness bytes and subject, and the local Intent attempt marker. Recheck repository, owner, Issue, epoch, Phase generation, frozen base, PR #75, branch, and current HEAD before a write. Before Recovery code gates, append a V4 PRBinding and V3 checkpoint for the current Recovery ADC and exact Recovery HEAD through the P-ASES recovery command. Preserve PR #75 title/body bytes; the ordinary PR ensure path stays blocked while Intent is incomplete.

<a id="req-f01-101"></a>
### 9.59 REQ-F01-101 Continue the exact pending Intent once

When the exact pending Intent exists, labels equal the exact before-state, and no label-attempt marker exists, reuse only the exact pre-Intent PASS Readiness bound by the Intent. Do not recompute Readiness after Intent. Write the label-attempt marker before the only complete-label PUT, read back the exact after-state, and append one matching Applied record. A prior marker forbids another PUT. Ambiguous outcomes permit read-only reconciliation only.

<a id="req-f01-102"></a>
### 9.60 REQ-F01-102 Cover Recovery and no-retry behavior

Test Recovery marker and chain validation, original Intent and Readiness reuse, absence of post-Intent Readiness recomputation, before-label continuation with no marker, marker-present no-retry, after-label Applied recovery, and wrong Intent, Readiness, ADC, HEAD, PR, owner or labels. Run focused tests and the full inherited verification suite at the Recovery HEAD.

<a id="req-f01-103"></a>
### 9.61 REQ-F01-103 Require exact-HEAD Recovery gates

At the Recovery HEAD, require compileall, the full unit suite, documentation validation and formatting, generated distribution check and validation, specification/design/oracle traceability, all 16-Skill acceptance checks, whitespace validation, all configured Required Checks, a fresh Self-Audit, and a fresh native Independent Review. The V4 PRBinding and V3 checkpoint must bridge the Recovery ADC, immutable epoch-3 identity, frozen PR #75, and Recovery HEAD before these gates are evaluated. The existing original PASS Readiness remains the sole Readiness authorizing Intent #6888474848; do not claim a new PASS Readiness while rework is incomplete.

<a id="req-f01-104"></a>
### 9.62 REQ-F01-104 Resume the approved Phase sequence

Only after Applied is read back, publish fresh requirements → specification → design → READY receipts at the exact Recovery HEAD and new active Phase generation, then advance normally to execution. Only then implement the inherited Issue #71 `solo_owner` User Review identity correction. Preserve Issue #63 behavior.

<a id="req-f01-105"></a>
### 9.63 REQ-F01-105 Preserve separate delivery and Admin gates

Keep PR #75 open and unmerged, preserving its title and body. Admin policy and Activation remain blocked until complete owner-controlled Admin policy readback and separate approvals. Merge, Activation, release, tag, Issue #63, and Issue-close operations retain their separate authorization gates.

<a id="req-f01-106"></a>
### 9.64 REQ-F01-106 Preserve the existing phase journal

Preserve Issue #71's body and open state, the approved ADC chain, epoch, branch, PR #75, Intent #6888474848, Applied #6889965335, local attempt markers, and all historical records. Do not edit or duplicate either journal comment.

<a id="req-f01-107"></a>
### 9.65 REQ-F01-107 Bound Applied event and publication time

For the exact Issue #71 phase-rework Applied record, parse `applied_at` and GitHub `created_at` as strict UTC. Treat `applied_at` as the local event time and `created_at` as publication time. Accept only when `0 <= created_at - applied_at <= 300` seconds. Reject future event times, larger differences, malformed timestamps, or any mismatch in the exact Applied identity and fields. Do not change timestamp rules for other Issues or record types.

<a id="req-f01-108"></a>
### 9.66 REQ-F01-108 Permit one timestamp-reader correction commit

Permit exactly one follow-up commit parented by `574d7970323840933c34c37e874ad1616d577a8a`, with every changed path in the exact timestamp-recovery marker allowlist. Validate the original bootstrap prefix through `4185a510054a2a8781659191c1a48178336f8571` using the original ADC's bootstrap bound, then validate the Recovery and timestamp follow-up commits against their separate exact markers. Together with the existing Recovery commit, the branch has exactly two descendants of `4185a510054a2a8781659191c1a48178336f8571`. Generate distribution mirrors only with `python tools/build_dist.py`.

<a id="req-f01-109"></a>
### 9.67 REQ-F01-109 Verify the timestamp-recovery ADC successor

Validate the exact successor ADC #6890080277, its predecessor #6888665795, exact marker, complete approved ADC chain, and existing Intent/Applied records. Preserve the existing epoch and all exact Issue, owner, ADC, branch, PR, base, HEAD, labels, and local attempt-marker checks. Generic phase semantics and other Issues remain unchanged.

<a id="req-f01-110"></a>
### 9.68 REQ-F01-110 Test exact Applied reconciliation without writes

Cover timestamp equality, the observed three-second difference, the inclusive 300-second limit, over-limit and future values, malformed timestamps, wrong Applied comment ID/body digest, wrong Intent, and no-write reconciliation. Reconciliation performs no Issue label or comment write.

<a id="req-f01-111"></a>
### 9.69 REQ-F01-111 Gate the exact follow-up HEAD

At the single follow-up commit HEAD, require compileall, the full unit suite, documentation validation and formatting, generated distribution check and validation, specification/design/test-oracle traceability, all 16-Skill acceptance checks, whitespace validation, configured GitHub Required Checks, a fresh Self-Audit, and a fresh native Independent Review. Rebind PR #75 with P-ASES at that HEAD. Preserve the PR title, body, base, open state, and unmerged state.

<a id="req-f01-112"></a>
### 9.70 REQ-F01-112 Resume Phase evidence after reconciliation

After read-only reconciliation confirms the exact existing Applied record and current binding, issue fresh requirements → specification → design → READY receipts at the corrected HEAD and active Phase generation, then advance normally to execution. Only then continue the inherited Issue #71 `solo_owner` User Review identity correction. Preserve Issue #63 behavior.

<a id="req-f01-113"></a>
### 9.71 REQ-F01-113 Preserve separate authorization boundaries

Do not create duplicate Intent or Applied comments, another backward Phase transition, PR merge, Admin policy or Ruleset operation, Setup PR, Activation, release, tag, Issue #63 write, or Issue close.

<a id="req-f01-120"></a>
### 9.72 REQ-F01-120 Preserve the approved Issue #71 continuation subject

Preserve the OPEN Issue #71 body and approved ADC history, epoch-3 identity and attachment, execution identity, branch/worktree, frozen base, PR #75, current labels, and existing Intent #6888474848 and Applied #6889965335. Treat those Intent/Applied records and all earlier ADC generations as immutable history. Do not edit, duplicate, restore, or roll back them.

<a id="req-f01-121"></a>
### 9.73 REQ-F01-121 Verify the exact continuation ADC chain and marker

Accept the continuation only when the approved chain is exactly #6886911700 → #6887429739 → #6888665795 → #6890080277 → #6891800412 → #6891926625 with the pinned SHA-256 values. Validate the exact current canonical continuation marker, its 2,155-byte digest, predecessor, repository/Issue/owner, epoch, phase, labels, branch, base, PR, HEAD, Intent/Applied IDs and digests, and exact path allowlist. Reject missing, duplicate, reordered, unapproved, edited, stale, or mismatched generations.

<a id="req-f01-122"></a>
### 9.74 REQ-F01-122 Bound the continuation commit lineage

Permit exactly one continuation commit whose sole parent is `cb02a9fccfb988300dff82c5ad2ccfe946cd4dd3`. Preserve the existing recovery and timestamp-reconciliation commits as separate one-commit segments after `4185a510054a2a8781659191c1a48178336f8571`; validate each segment against its own exact allowlist. Reject merge commits, unexpected parents, extra descendants, and paths outside the continuation allowlist. Generate mirrors only with `python tools/build_dist.py`.

<a id="req-f01-123"></a>
### 9.75 REQ-F01-123 Test authorization, lineage, and no-write behavior

Cover the six-generation ADC chain, canonical marker and artifact declarations, wrong/missing/duplicate marker, wrong identity, changed Intent/Applied tuple, invalid branch/base/HEAD, wrong parent, extra descendant, and outside-allowlist change. Prove that exact existing Applied reconciliation is a read-only NOOP with zero Issue comment or label writes. Keep timestamp boundary and prior no-write regressions.

<a id="req-f01-124"></a>
### 9.76 REQ-F01-124 Gate and bind the exact pushed HEAD

At the one pushed continuation HEAD, require compileall, full unit tests, documentation validation and formatting, generated distribution check and validation, specification/design/test-oracle traceability, all 16-Skill acceptance checks, whitespace validation, configured Required Checks, fresh Self-Audit, and fresh native Independent Review. Rebind PR #75 through P-ASES at that HEAD. Keep its title, body, base, open state, and unmerged state unchanged.

<a id="req-f01-125"></a>
### 9.77 REQ-F01-125 Reconcile before issuing Phase evidence

After current ADC, binding, commit lineage, local marker, and live PR checks pass, reconcile the existing Intent/Applied pair read-only and require NOOP with zero Issue writes. Only then publish and verify fresh requirements → specification → design → READY receipts at the exact HEAD, applying each adjacent P-ASES phase transition only after its receipt and complete labels are verified. Stop at execution.

<a id="req-f01-126"></a>
### 9.78 REQ-F01-126 Declare exact Phase artifact paths

Declare Specification as `docs/specs/workflow-spec.md`, Design as `docs/design/workflow-design.md`, and Testing as `docs/testing/pases-lifecycle-tests.md` plus `docs/testing/traceability.md`, with each path inside inline code so sentence punctuation is outside the path. Confirm committed blob bytes match the local regular files. Do not change the generic document path parser or create substitute files.

<a id="req-f01-127"></a>
### 9.79 REQ-F01-127 Preserve operation boundaries

Do not add an Intent/Applied or recovery marker, move phases backward, merge PR #75, change Admin policy or Rulesets, create a Setup PR, run Activation, implement User Review identity, release, push tags, write Issue #63, or close Issue #71.

<a id="req-f01-128"></a>
### 9.80 REQ-F01-128 Preserve the exact reader-continuation subject

Preserve Issue #71 OPEN and its exact body, the complete approved ADC history, active epoch and execution identity, branch and frozen base, PR #75 metadata, existing rework Intent/Applied, current phase labels before continuation, and completed requirements→specification and specification→design receipts as immutable history.

<a id="req-f01-129"></a>
### 9.81 REQ-F01-129 Verify the exact approved ADC chain

Accept the current approved reader-continuation ADC only after verifying every generation in the exact approved chain, every predecessor digest, canonical marker bytes and fields, and the pinned Issue, owner, epoch, branch, PR/base, Intent, Applied, phase, labels, and HEAD identities. Reject missing, duplicate, reordered, edited, unapproved, stale, or mismatched generations.

<a id="req-f01-130"></a>
### 9.82 REQ-F01-130 Bound the reader-continuation commit

Preserve the validated continuation through `b31cca21da15e18d0e1665827621700f7d774d0a`, then permit exactly one direct-child commit with the marker's exact 15-path allowlist. Reject merges, wrong parents, extra commits, outside paths, and any later descendant. Generate distribution mirrors only with `python tools/build_dist.py`.

<a id="req-f01-131"></a>
### 9.83 REQ-F01-131 Repair executable-source traceability

Add `../../tests/test_phase_rework.py` to the REQ-F01-124 traceability row while preserving its existing links. Add complete traceability rows for REQ-F01-128 through REQ-F01-132, each with exactly one linked Specification, Design, Oracle, and Test plus at least one repository-contained executable test source.

<a id="req-f01-132"></a>
### 9.84 REQ-F01-132 Gate the exact HEAD and resume Phase transitions

At the one exact pushed HEAD, pass every required local and hosted verification gate, fresh exact-subject Verification/Acceptance/Self-Audit/Independent Review, and P-ASES PRBinding. Reconcile the existing Applied record read-only with a zero-write NOOP. Then publish and verify the fresh design→ready receipt, advance to READY, and use the supported execution transition evidence defined by REQ-F01-133. Keep Issue #71 OPEN and PR #75 OPEN/non-draft/unmerged; stop at execution.

<a id="req-f01-133"></a>
### 9.85 REQ-F01-133 Record the supported execution transition

The `ready → execution` transition uses the ordinary `issue advance 71 execution` operation at the exact current subject. Before changing the label, it revalidates the current READY proof; after the label write, it returns success and reads back the complete Issue state with `phase:execution`. Preserve the command result, READY proof reference, pre-write and post-write Issue snapshots, and their exact timestamps and digests as the transition record. Do not require or publish a distinct execution-target `PASES_PHASE_DECISION_V1` comment.

<a id="req-f01-134"></a>
### 9.86 REQ-F01-134 Parse the approved Markdown predecessor digest

For the approved execution-receipt reader ADC #6894441752, validate the predecessor comment ID and exact 64-character lowercase SHA-256. Accept either the bare digest or exactly one matched pair of Markdown inline-code delimiters around it. Reject unmatched or repeated delimiters, whitespace or punctuation drift, wrong IDs, wrong digests, and malformed declarations.

<a id="req-f01-135"></a>
### 9.87 REQ-F01-135 Preserve exact ADC chain and commit segments

Validate the exact ten-generation approved ADC chain through the current successor. Preserve every existing one-commit segment through `93477af0aefc22f5723c3de1e5fc7b8dade7ec21`, then permit exactly one direct-child commit on its exact 15-path allowlist. Reject reordered or unapproved generations, stale identities, merges, wrong parents, extra descendants, and changed paths before any Issue write.

<a id="req-f01-136"></a>
### 9.88 REQ-F01-136 Gate the corrected reader before Phase continuation

At the exact pushed HEAD, require every local and hosted gate, fresh exact-subject Verification, Acceptance, Self-Audit, native Independent Review, and PRBinding before reconciling the existing Applied record. Reconciliation must be a read-only zero-write `NOOP`. Then publish/read back the fresh `design → ready` receipt, advance to READY, and use the ordinary execution advance with complete READY-proof validation and complete Issue-state readback. Leave Issue #71 OPEN and PR #75 OPEN/non-draft/unmerged at completion.

<a id="req-f01-137"></a>
### 9.89 REQ-F01-137 Preserve the predecessor ADC as immutable history

ADC #6896448736 contains an incomplete duplicate marker opener at end-of-file. Preserve that body as immutable history. Do not parse or normalize its marker text, and do not create a special suffix rule. Verify this generation through the same approved pointer, exact body digest and length, order, and predecessor-link checks used for every historical ADC.

<a id="req-f01-138"></a>
### 9.90 REQ-F01-138 Verify approved history without reading historical markers

Read the current approved authorization marker for the ordered history identities. Verify each earlier generation by approved comment ID, exact body SHA-256 and byte length, approved state, full body readback, and predecessor link. Reject missing, reordered, duplicated, unapproved, changed, extra, or incorrectly linked generations. Preserve each earlier commit segment independently, including the one-child segment from `93477af0aefc22f5723c3de1e5fc7b8dade7ec21` to `d1704c125d4de49e84ffffceb14756c9cc555962`.

<a id="req-f01-139"></a>
### 9.91 REQ-F01-139 Gate approved-history continuation

At the exact pushed HEAD, require all local and hosted gates, fresh exact-subject Verification/Acceptance/Self-Audit/native Independent Review, and current PRBinding before read-only zero-write Applied reconciliation. Then publish/read back `design → ready`, advance to READY, and run the normal execution advance with complete READY-proof validation and full Issue-state readback. Leave Issue #71 OPEN and PR #75 OPEN/non-draft/unmerged.

<a id="req-f01-140"></a>
### 9.92 REQ-F01-140 Verify immutable approved ADC history

Verify every prior ADC generation using the complete ordered approved pointer chain, exact comment IDs, exact body SHA-256 values, byte lengths, approved states, and exact body readback. Require every predecessor header to link to the immediately preceding ID and SHA-256. Parse only the exact `Predecessor ADC: Issue #71 comment #ID, SHA-256 hash` form; accept either a bare digest or one matched inline-code pair and zero or two trailing Markdown hardbreak spaces. Pin the initial boundary to #6886739124 / `9c28ac5098565f74ffb5a74ece39a5a92c1264d793c2542b12e5d2efabc8c007`. Never parse historical markers to infer authority. Reject missing, duplicated, reordered, unapproved, changed, or extra generations.

<a id="req-f01-141"></a>
### 9.93 REQ-F01-141 Parse only the current ADC authorization

Read the one current authorization marker from the live approved pointer after verifying the pointer's exact comment, body bytes, SHA-256, approved state, the complete ordered history, and every immediate predecessor link. Bind the marker to the repository, owner, Issue/body, epoch, active Phase generation, Intent/Applied, branch, frozen base, PR, current start HEAD, immediate predecessor, authorization digests, current-document snapshot, and exact follow-up path allowlist. Require the Artifact impact roles and paths to be accepted by the generic phase-evidence parser and agree with the current marker. Historical ADC bodies remain opaque and never grant current authority. Normative behavior derives current generation values from the verified marker; it does not pin a predecessor ID, history count, HEAD, or path count from a prior generation.

<a id="req-f01-142"></a>
### 9.94 REQ-F01-142 Preserve bounded continuation and delivery gates

Validate every existing commit segment independently, then permit only the bounded direct-child segment from the current marker's start HEAD with exactly its allowlisted changed paths. Require all fresh exact-HEAD local and hosted gates, Verification, Acceptance, Self-Audit, native Independent Review, PRBinding/checkpoint, and read-only zero-write Applied reconciliation before phase writes. Reconcile only already-completed predecessor receipts, publish and read back the current ready receipt, and use supported phase transitions with fresh exact-subject evidence. Keep the Issue open and the PR open, non-draft, and unmerged unless a separate authorization permits otherwise.

<a id="req-f01-143"></a>
### 9.95 REQ-F01-143 Validate the combined current ADC authorization

Verify the current approved pointer and complete ordered history by exact comment IDs, UTF-8 byte lengths, body SHA-256 values, approved states, body readbacks, and immediate predecessor links. Parse exactly one strict canonical current marker and bind repository, owner, Issue/body, epoch, active Phase generation, Intent/Applied, branch, frozen base, PR metadata, start HEAD, immediate predecessor, all carried/new authorization digests, current-document snapshot digests, profile, and exact allowlist. Require the current Artifact impact section to use a generic Specification/Design/Testing or supported canonical path-list form that the phase-evidence reader accepts. Reject duplicates, unknown or missing fields, noncanonical JSON, stale identity, altered history, artifact mismatch, or any other mismatch before writes. Never parse historical markers.

<a id="req-f01-144"></a>
### 9.96 REQ-F01-144 Validate completed historical Phase receipts

Read the pinned requirements→specification and specification→design receipts by exact comment IDs and full body SHA-256. Require their authenticated owner author, approved source ADC #6891926625 in the verified chain, current active Phase generation, exact Issue/branch/source commit, and document bytes from the historical commit. Read each direct/list/direct. Never parse a historical ADC marker or alter an old receipt.

<a id="req-f01-145"></a>
### 9.97 REQ-F01-145 Reissue only completed predecessor receipts

Before design→ready evidence is published, validate the pinned historical receipts, then prepare current-generation requirements→specification and specification→design receipts from the current approved ADC, unchanged active Phase generation, exact pushed HEAD, and the exact Specification/Design path and SHA-256 pairs in the current marker's current-document snapshot authorization. Each current document must match its authorized digest at that pushed HEAD; historical document bytes are checked only at their historical commit. Reissue only the two already-completed edges. Do not create an uncompleted edge, alter labels, or fabricate history.

<a id="req-f01-146"></a>
### 9.98 REQ-F01-146 Make Phase receipt reconciliation idempotent

Validate historical inputs and precompute every new receipt body before the first POST. Reuse one unique exact existing body. Recover an ambiguous POST only through exact direct/list/direct readback and never retry it. Duplicates, conflicting bodies, historical drift, identity drift, changed artifacts, or any preflight failure block before writes. A partial append resumes only by reusing its exact previously prepared body.

<a id="req-f01-147"></a>
### 9.99 REQ-F01-147 Gate the bounded continuation and advance normally

Preserve all validated history and permit exactly one direct-child commit from the current marker's exact start HEAD on only its path allowlist. At the new exact pushed HEAD require every local and hosted gate, fresh exact-subject Verification, Acceptance, Self-Audit, native Independent Review, PRBinding/checkpoint, and read-only zero-write Applied NOOP before phase writes. Reconcile only previously completed edges, publish/read back the current ready proof, then use supported ordinary transitions through execution, verification, and user-review with fresh exact-subject evidence. Do not substitute CI or test results for P-ASES evidence.

<a id="req-f01-148"></a>
### 9.100 REQ-F01-148 Verify Issue #71 solo-owner identity

In solo_owner mode, use the dedicated GET-only GitHub client to verify repository, owner, Issue, PR, current approved ADC pointer and complete chain, exact project profile, and verifier identity. Bind all checks to the ADC pointer returned by the live verification and the authorization resolved from that exact current chain; do not pin the consumer to an older ADC ID/SHA. Require the exact authorized Issue/PR/branch/base/HEAD and owner identity before User Review or phase writes. Preserve Issue #63 behavior and keep Issue #71 routes from reading or writing Issue #63. For the Issue #71 profile binding, calculate SHA-256 from UTF-8 file bytes after replacing CRLF pairs with LF; reject bare CR bytes and do not parse or reserialize JSON for hashing, so Windows checkouts with core.autocrlf=true retain the pinned Git-blob identity.

<a id="req-f01-149"></a>
### 9.101 REQ-F01-149 Bind the Issue #71 User Review plan

The Issue #71 `USER_REVIEW` plan binds the exact repository, Issue, PR, HEAD, ADC SHA, Readiness SHA, immutable session SHA, full pre-decision feedback SHA, profile SHA, owner ID, and independent verifier ID. Accept this plan only for Issue #71 and PR #75 under the current combined ADC. Require the existing in-process direct same-conversation user-role confirmation; CLI input, environment variables, files, copied plans, and assistant text are not consent. A confirmed action may publish one V3 decision carrier only to Issue #71 with direct/list/direct readback. This route makes no Issue #63 reads or writes.

<a id="req-f01-150"></a>
### 9.102 REQ-F01-150 Preserve exact append-only User Review decisions

Keep User Review decision history append-only and bound to one exact session. Reject stale session, Readiness, ADC, HEAD, changed feedback, unresolved threads, non-owner actor, wrong decision carrier, duplicate decision, ambiguous body, or failed readback. Never retry an ambiguous POST. Preserve Issue #63 User Review V1/V2/V3 behavior.

<a id="req-f01-151"></a>
### 9.103 REQ-F01-151 Start User Review and leave its decision pending

After exact current-head Verification, Acceptance, audits, PRBinding, and READY proof, use the ordinary Issue #71 User Review start path only from `phase:verification` with current Readiness PASS. Persist and read back the immutable session and complete feedback snapshot, then leave Issue #71 at `phase:user-review`. A pending result may establish the session but must never create an approval, change requirements, or bypass feedback checks. The human decision is a separate action bound to that exact session.

<a id="req-f01-152"></a>
### 9.104 REQ-F01-152 Enforce the authorization exclusions

This continuation authorizes no Issue #63 operation, Admin or Ruleset operation, Setup PR, Activation, PR merge, release, tag push, or Issue close. A 403 or empty Rulesets result is not proof of absent protection. Keep the Admin policy readback BLOCKED until a complete verified read succeeds.

<a id="req-f01-165"></a>
### 9.105 REQ-F01-165 Verify the current ADC and direct predecessor declaration

**Current-only normative precedence:** Live commands MUST validate the newest approved ADC pointer and its directly named current ADC comment (Issue identity, body, SHA-256, byte length and approval state). They MUST NOT traverse or revalidate superseded ADC pointers, bodies or predecessor declarations, including during Phase evidence. Earlier historical-validation requirements describe retained archival records, not runtime authorization checks. Historical records remain unmodified. At new publication, an explicit predecessor declaration is checked against the observed direct current pointer without opening its body. Its optional suffix is accepted only in the canonical form `(N bytes)` and only when `N` equals that pointer's `byte_length`; arbitrary suffixes are malformed. A suffix without the direct current pointer blocks. No historical ADC body is fetched and no predecessor chain is traversed.

<a id="req-f01-166"></a>
### 9.106 REQ-F01-166 Apply one strict history rule to every generation

Apply the same current-only rule to every repository and Issue, with no comment-ID or Issue-number exceptions. Changed, stale, missing, draft, competing or malformed current pointers and bodies block before mutation. Mutable Issue, labels, PR, branch, HEAD and operation journals are reread at the defined boundaries. Current operations MUST NOT call `verify_adc_generation` or `verify_adc_forward_generations` or require the completeness of older ADC history.

<a id="req-f01-167"></a>
### 9.107 REQ-F01-167 Verify authorized historical commit segments generically

Only the current operation's authorized base, branch, exact start/HEAD, sole-parent rule where applicable, and changed-path allowlist govern its Git boundary. Validate these live and fail closed on unexpected descendants, merge parents, path drift or remote HEAD drift. A historic commit-segment map or its relationship to old ADC pointers MUST NOT be recomputed to authorize a new write. This rule is generic for all Issues.

<a id="req-f01-170"></a>
### 9.108 REQ-F01-170 Accept every valid post-rework phase label

A completed active phase-rework generation is read-only valid across ordinary recognized lifecycle phase labels, including verification. Require exactly one `phase:*` label and at most one `kind:*` label, which must match the Issue kind; duplicate, unknown and conflicting labels fail closed. An `attention:*` label blocks new phase mutation. A successful read does not itself authorize changing labels.

<a id="req-f01-171"></a>
### 9.109 REQ-F01-171 Batch current ADC pointer snapshots without weakening validation

The current ADC verifier MUST select the newest pointer through bounded newest-first comment-page discovery and verify only its directly named current comment. It MUST NOT perform complete before/after Issue-comment history sweeps or double-read every historical ADC. Competing current pointer publication, wrong SHA/length or mutable current-identity drift blocks. Operation-specific append-only Intent/Applied duplicate checks remain separate; they are not permission to revalidate ADC history.

<a id="req-f01-172"></a>
### 9.110 REQ-F01-172 Preserve V2 and apply one exact V3 phase-rework generation

Every Issue with a current approved `PASES_PHASE_REWORK_AUTH_V1` may append one exact V3 verification-to-requirements Intent/Applied pair bound to its current epoch, ADC, PR, branch, frozen base, HEAD, exact labels and fresh PASS Readiness. Old V1/V2 records remain immutable, not current authority. The order is preflight, Intent with one-shot attempt, at most one label PUT, Applied and direct readback. A complete exact retry is NOOP; partial, ambiguous, duplicate, stale, attention-blocked or mismatched state never triggers a second write.

<a id="req-f01-173"></a>
### 9.111 REQ-F01-173 Apply one event/publication window to V2 and V3

When the current approved Issue #71 ADC authorizes `PASES_ISSUE_PHASE_EVENT_PUBLICATION_WINDOW_V1`, validate all V2 and V3 phase-rework Intent and Applied records using their schema-specific event fields and the GitHub comment's server `created_at`. Both values MUST be canonical UTC timestamps ending in `Z`; comment publication time minus the embedded event time MUST be within the inclusive range 0..300 seconds. Preserve all existing record bytes and treat a complete pair as read-only reconciliation; do not rewrite records or issue another Intent, Applied, or label update.

<a id="req-f01-174"></a>
### 9.112 REQ-F01-174 Validate the immutable V3 origin and active pair

The immutable V3 origin is verified from canonical local epoch/attachment state and its directly addressed origin Applied carrier. Newest-first post-origin comment reads collect both V3 Intent and Applied records through that immutable origin. The reader returns a Phase generation only when there are no rework records or exactly one ordered, complete, matching Intent/Applied pair. An unmatched Intent (including one newer than a prior Applied), duplicate, wrong epoch/owner/branch, body-digest mismatch, order anomaly, missing origin, malformed page or comment-count drift blocks before Phase evidence, readiness, or ordinary Phase advance can write. Bind repository, Issue, owner, frozen base, branch and epoch hashes to the current subject. Do not search approved predecessor ADC history for the origin. A complete matching active generation is read-only; no blocked state may trigger a repeated POST or label update.

<a id="req-f01-175"></a>
### 9.113 REQ-F01-175 Bound the successor commit and Phase continuation

An approved current marker MAY specify an exact start HEAD, direct parent, at most one changed commit, a sorted path allowlist and supported phase edges. Use that current marker only, together with live PR/branch/HEAD and direct current evidence. Preserve sequential Verification, Acceptance, Self-Audit, Independent Review and Readiness gates; a User Review session starts only after current PASS at verification and remains pending without explicit user approval. No historical ADC or unrelated Issue supplies authority.

<a id="req-f01-176"></a>
### 9.114 REQ-F01-176 Reuse exact verified ADC ranges within one command

Nested readers may reuse an exactly verified **current** ADC for the same GitHub client, normalized repository, Issue and pointer. A current pointer change or write invalidates that proof. Mutable Issue, PR, labels, HEAD and journal readback is not cached. Do not populate or refresh a cache by validating prior ADC ranges, and do not hide a historic validator behind a cache miss.

<a id="req-f01-177"></a>
### 9.115 REQ-F01-177 Bound GitHub API child execution

Every `gh api` child started by `runtime/p_ases/github.py` MUST have a finite 30-second timeout. Timeout handling MUST terminate and reap the child, raise a sanitized `GitHubError` that identifies the HTTP operation and timeout, and exclude credentials, authorization headers, request payloads, and raw stderr from errors or output. Existing status-code extraction, response validation, and no-blind-retry behavior remain in force.

<a id="req-f01-178"></a>
### 9.116 REQ-F01-178 Parse the current continuation marker by schema

The current approved ADC's marker is parsed by its declared schema, not by a hard-coded Issue number, comment ID, digest, historical predecessor or commit list. Its exact current subject, changed-path allowlist and checklist obligations must be internally consistent. Historic marker versions remain immutable bytes and are never reopened or interpreted as current authority. Malformed, unknown or ambiguous current markers block before writes. This marker-schema rule is consistent with REQ-F01-165 current-only validation. The earlier historical `(N bytes)` chain wording in ADC #6979392757 is superseded for this Issue/PR by the owner correction recorded in [Issue comment #7056348899](https://github.com/puchinya/ai-agent-workflow/issues/71#issuecomment-7056348899): an optional suffix on a newly published ADC is checked only against the directly observed current predecessor pointer byte length; no historical ADC body or chain is read.

<a id="req-f01-179"></a>
### 9.117 REQ-F01-179 Share history validation across nested lifecycle readers

Active issue advancement, Phase evidence, current epoch, phase rework, PRBinding, owner authorization and delivery paths MUST use current-only ADC validation. They MUST NOT call historical ADC generation or forward-chain verification as a fallback or require historical commit ancestry. Directly referenced operation Intent, Applied, receipt, feedback and one-shot journal evidence retain exact readback and anti-replay semantics. No old ADC or prior owner decision is silently promoted to a current approval.

<a id="issue-79-bounded-verification-correction-requirements"></a>
## 10 Issue #79 — bounded verification correction requirements

<a id="req-f01-180"></a>
<a id="req-f01-180-frozen-origin-and-effective-base"></a>
<a id="9118-req-f01-180-keep-the-frozen-origin-and-effective-base-distinct"></a>
### 10.1 9.118 REQ-F01-180 Keep the frozen origin and effective base distinct

The execution epoch keeps its frozen origin A unchanged when the PR targets a later effective base B. PRBinding V6 records the frozen base, effective base, active epoch digest, and main-integration evidence Comment ID and digest. Existing V1–V5 canonical bytes remain unchanged. Main integration evidence is a distinct typed proof and MUST NOT be interpreted as Activation current-base evidence.

<a id="req-f01-181"></a>
<a id="req-f01-181-exact-main-integration-authorization"></a>
<a id="9119-req-f01-181-bind-one-exact-main-integration-authorization"></a>
### 10.2 9.119 REQ-F01-181 Bind one exact main integration authorization

The current approved ADC contains exactly one canonical PASES_MAIN_INTEGRATION_AUTH_V3 marker. It authorizes the exact repository, Issue, epoch, predecessor ADC and Binding, effective-base edge, PR, branch, merge commit, ordered parents, tree, path sets, edit allowlist, and authorized starting HEAD. It fixes the descendant commit and path policies. New evidence is PASES_MAIN_INTEGRATION_EVIDENCE_V2 and binds the directly verified current ADC comment ID and SHA-256, marker digest, operation ID, and predecessor proof reference.

<a id="req-f01-182"></a>
<a id="req-f01-182-validate-integration-evidence-read-only"></a>
<a id="9120-req-f01-182-validate-integration-evidence-read-only"></a>
### 10.3 9.120 REQ-F01-182 Validate integration evidence read-only

The historical validator follows each exact evidence-comment and predecessor-Binding reference and recomputes merge parent order, ancestry, tree identity, upstream paths, and integrated paths from Git objects. It retains each edge's ADC comment ID/SHA-256 and marker digest as opaque provenance fields, but never fetches, parses, or revalidates a superseded ADC body or marker. Current operation authorization uses only the current approved ADC and its marker; the current resolver separately checks the latest proof against the live PR identity, association, base, branch, Binding, and HEAD ancestry. Evidence V1 remains read-only history; new operations use Evidence V2. Any mismatch, ambiguity, duplicate, or competing evidence fails closed without mutation.

<a id="req-f01-183"></a>
<a id="req-f01-183-write-main-integration-once"></a>
<a id="9121-req-f01-183-write-main-integration-records-once"></a>
### 10.4 9.121 REQ-F01-183 Write main integration records once

The writer requires a generic active epoch, one OPEN non-draft same-repository PR, execution or verification Phase, no User Review session for the exact PR HEAD, and a clean worktree. It creates or exactly recovers the Issue evidence comment, then appends PRBinding V6, then WorkCheckpoint V3. Each write uses create-only or append-only semantics and is followed by direct/list/direct readback. A complete retry writes nothing; partial recovery may add only a missing record after exact same-subject readback. The same operation ID cannot be rebound to a different subject.

<a id="req-f01-184"></a>
<a id="req-f01-184-share-the-effective-base-resolver"></a>
<a id="9122-req-f01-184-share-one-verified-effective-base-resolver"></a>
### 10.5 9.122 REQ-F01-184 Share one verified effective-base resolver

PR ensure, PRBinding history and successor validation, Verification, Acceptance, Readiness, Final Delivery, merge preflight, and User Review start use the same current resolver for the latest proof. Historical edges are validated separately from live state. An unapproved PR base change or missing proof blocks each path.

<a id="req-f01-185"></a>
<a id="req-f01-185-bind-checkpoints-verification-and-delivery"></a>
<a id="9123-req-f01-185-bind-checkpoints-verification-and-delivery"></a>
### 10.6 9.123 REQ-F01-185 Bind checkpoints, Verification, and delivery

WorkCheckpoint V3 includes the latest main-integration evidence and PRBinding V6 digests in its generic artifact list. Verification and Readiness bind the exact latest proof digest in their generic evidence digest fields. If needed to represent the proof without reusing Activation-specific fields, Final Delivery adds PASES_FINAL_DELIVERY_V4 with the effective base and integration digest. Existing Final Delivery V1–V3 canonical bytes and behavior remain unchanged.

<a id="req-f01-186"></a>
<a id="req-f01-186-require-separate-authorization-for-future-base-changes"></a>
<a id="9124-req-f01-186-require-separate-authorization-for-later-base-changes"></a>
### 10.7 9.124 REQ-F01-186 Require separate authorization for later base changes

Every integration edge needs its own marker in the then-current approved ADC. The first edge uses V4→V6; a successor edge uses V6→V6 and binds the exact predecessor proof. Its old base is derived from that proof. The current AUTH_V3 marker authorizes only A→B and does not authorize another merge, PR-base mutation, Phase mutation, or future transition.

<a id="req-f01-187"></a>
<a id="req-f01-187-resolve-current-base-without-changing-activation"></a>
<a id="9125-req-f01-187-resolve-the-effective-base-without-changing-activation"></a>
### 10.8 9.125 REQ-F01-187 Resolve the effective base without changing Activation

Effective-base resolution combines the live PR base ref, the immutable evidence chain, latest PRBinding, and current HEAD ancestry. Historical edges use their pinned immutable facts; only the latest proof is checked against the live PR base and HEAD. The frozen origin A remains immutable. The Activation-specific current_base.py contract is unchanged.

<a id="req-f01-188"></a>
<a id="req-f01-188-block-invalid-integration-before-writing"></a>
<a id="9126-req-f01-188-block-invalid-integration-before-writing"></a>
### 10.9 9.126 REQ-F01-188 Block invalid integration before writing

The integration writer is Issue-neutral and contains no Issue-number special case. Wrong repository, PR association, branch, base, epoch, duplicate or missing Binding, competing evidence, broken predecessor proof, dirty worktree, wrong merge parent/tree/path set, unapproved descendant, or an exact-HEAD User Review session blocks before the first write. Owner Recovery separately requires an exact Owner Authorization plan, subject/scope, one-use limit, path and Phase scope, expiry, and prohibited-operation list; it grants no GitHub or privileged authority.

<a id="req-f01-189"></a>
<a id="req-f01-189-enforce-the-exact-edit-allowlist"></a>
<a id="9127-req-f01-189-enforce-the-exact-edit-allowlist"></a>
### 10.10 9.127 REQ-F01-189 Enforce the exact edit allowlist

Runtime path counts and digests are derived from the current marker and Git. The operation accepts only paths within the exact ADC allowlist, with no rename or deletion, then verifies the final path-set digests. No historical 48-path or fixed final-count value is a runtime rule. New generated mirrors are created only by the distribution builder.

<a id="req-f01-190"></a>
<a id="req-f01-190-test-the-complete-integration-lifecycle"></a>
<a id="9128-req-f01-190-test-the-complete-integration-lifecycle"></a>
### 10.11 9.128 REQ-F01-190 Test the complete integration lifecycle

Focused tests cover real-Git A→B→C ancestry, V4→V6→V6 successor proof, exact-head descendant and path policy, historical/current resolver separation, missing Binding, ADC mismatch, active User Review, direct/list/direct recovery, exact NOOP, safe partial resume, ambiguous writes, and no fabricated PASS or extra privileges. All requirements have current REQ/DES/ORA/TST traceability.

<a id="req-f79-001"></a>
<a id="req-f79-001-bounded-phase-correction"></a>
<a id="101-req-f79-001-bounded-phase-correction"></a>
### 10.12 10.1 REQ-F79-001 Bounded phase correction
Normal `advance` never accepts an unconditional backward edge. Only `issue verification-rework` may take an ordinary Issue from verification to execution using current in-scope blocking category-A or a live-recomputed failed mandatory Verification result, never an uncorroborated synthetic FAIL receipt, before User Review starts. B/C/D alone are not correction authority.

<a id="req-f79-002"></a>
<a id="req-f79-002-immutable-correction-history"></a>
<a id="102-req-f79-002-immutable-correction-history"></a>
### 10.13 10.2 REQ-F79-002 Immutable correction history
A GitHub-authenticated owner/collaborator's canonical Intent and Applied records bind Issue, approved ADC, frozen Binding, PR/head/base, active Phase receipt, current Verification Plan, exact evidence, and complete label sets. Public outsider comments are not state. Historical trusted authors are checked against their GitHub-recorded author association, not the current caller token, so executor handoff preserves all cycles; a collaborator may recover a predecessor's pending Intent with its own authenticated Applied author identity. An unknown GitHub response permits only verified, write-free readback/recovery, never blind replay.

<a id="req-f79-003"></a>
<a id="req-f79-003-current-head-progress-and-evidence"></a>
<a id="103-req-f79-003-current-head-progress-and-evidence"></a>
### 10.14 10.3 REQ-F79-003 Current-HEAD progress and evidence
At most three completed corrections per ADC generation. Pending Intent blocks ordinary execution-to-verification, and a completed correction requires a new descendant HEAD before re-verification. Verification, Acceptance, Self-Audit, independent review, CI, Readiness and User Review must all be regenerated for that HEAD; no cross-HEAD PASS cache.

<a id="req-f79-004"></a>
<a id="req-f79-004-review-triage"></a>
<a id="104-req-f79-004-review-triage"></a>
### 10.15 10.4 REQ-F79-004 Review triage
A is an explicit ADC violation, B a material ADC ambiguity, C a new requirement, and D optional improvement. Unresolved A/B block, a C blocks only when its current acceptance/security impact is specifically designated, and D never blocks by its severity. A finding that stays unresolved in a `PASS` result needs the reason that [REQ-GRD-007](runtime-spec.md#req-grd-007) requires. If every required review unit passes and no unresolved blocking A/B/triaged C exists, a V3 FAIL or CONCERNS verdict is inconsistent and MUST be rejected rather than used to block Readiness; reviewers must correct the raw result without fabricating a PASS. Findings cite a relevant obligation, reachable failure or observation; legacy review schemas remain byte-compatible.

<a id="req-f79-005"></a>
<a id="req-f79-005-user-review-boundary"></a>
<a id="105-req-f79-005-user-review-boundary"></a>
### 10.16 10.5 REQ-F79-005 User Review boundary
A started User Review session, including interrupted startup, prohibits verification rework; outsider Issue comments imitating reserved User Review schema markers are ignored, while only authenticated canonical owner carriers bind remote decisions; generic continuation or APPROVED is not edit/push permission. Only exact authenticated CHANGES_REQUESTED enters the existing User Review rework route. Previous review evidence is not reused after HEAD change.

<a id="req-f79-006"></a>
<a id="req-f79-006-explicit-ordinary-merge-authority"></a>
<a id="106-req-f79-006-explicit-ordinary-merge-authority"></a>
### 10.17 10.6 REQ-F79-006 Explicit ordinary merge authority
A normal PR_MERGE plan requires verified current Final Delivery, a distinct exact-HEAD owner grant, approved PR head/base (ref and SHA), merge method, closure association, and exact final-delivery subject/digest. Only the repository default branch is an eligible ordinary auto-close merge target. At planning and immediately before the one merge attempt, check PR title, all PR commit messages, GitHub computed closing-Issue references and target cross-reference metadata: unknown or foreign closing targets MUST block; commit-list identity is frozen in the owner plan. After merge, the exact target Issue MUST read back CLOSED; an OPEN Issue is incomplete and must not be reported as MERGED, with only read-only recovery allowed. Reject base or gate drift before the single merge attempt and in post-merge readback. Verified owner PR_MERGE carrier comments are technical authorization evidence rather than new human User Review questions; user-authored normal comments and outsider forgeries remain in the complete feedback surface. The owner may give this grant with the approval of User Review only when its request named this exact merge ([REQ-APR-003](runtime-spec.md#req-apr-003)). Do not involve #57/#63 Activation-specific completion.

<a id="req-f79-007"></a>
<a id="req-f79-007-contract-and-distribution-synchronization"></a>
<a id="107-req-f79-007-contract-and-distribution-synchronization"></a>
### 10.18 10.7 REQ-F79-007 Contract and distribution synchronization
The current implementation authority is the approved ADC, not a separate Implementation Contract approval. Runtime CLI/Skills, normative specification/design, independent Oracles and generated OpenAI/Claude/Antigravity distributions must agree; historical evidence remains immutable.

<a id="req-f01-191"></a>
### 10.19 9.129 REQ-F01-191 Create a read-only generic Owner Recovery plan

`recovery plan` records the exact available repository, Issue, PR, branch, HEAD, base, epoch, Phase, complete labels, ADC pointer, blockers, allowed paths, target Phase, expiry, one-use limit, and prohibited operations. It does not require Verification, Acceptance, Review, or Readiness evaluators to PASS. Unavailable facts are marked unavailable; an unstable target identity cannot be used for a write.

<a id="req-f01-192"></a>
### 10.20 9.130 REQ-F01-192 Revalidate Owner Recovery before writing

`recovery apply` requires the exact canonical OWNER_RECOVERY plan and Owner Decision, exact subject and scope digests, unexpired one-use authorization, target Phase and paths, and unchanged live subject. It blocks on any drift before a write and cannot grant GitHub permissions, merge, Ruleset/Admin, Activation, Issue close, release, or tag authority.

<a id="req-f01-193"></a>
### 10.21 9.131 REQ-F01-193 Journal Recovery operations at most once

Each Recovery has one canonical operation ID and append-only Intent/Applied records with direct/list/direct readback. A nonblocking OS lock permits only one local writer for that operation ID at a time; competing writers stop before GitHub mutation, and process exit releases the lock without deleting the durable attempt history. The current-epoch reader rejects all unmatched Recovery records by default. Only the locked writer may read through one newest unmatched Intent when it matches that exact operation ID; the Intent remains pending and does not change the active root. Exact completed operations become read-only NOOPs. A uniquely evidenced partial operation may resume only the missing step; ambiguous POST/PUT outcomes are never retried and attempt history is retained.

<a id="req-f01-194"></a>
### 10.22 9.132 REQ-F01-194 Represent Recovery as a new active start

A Recovery Applied record is a distinct current-epoch reader input that identifies a new authorized execution start and Phase re-entry. It preserves the active epoch, immutable origin, historical Binding, and all old receipts; it does not create a normal Phase receipt or reconstruct a Binding.

<a id="req-f01-195"></a>
### 10.23 9.133 REQ-F01-195 Keep Recovery authority separate from quality gates

RECOVERY_AUTHORIZED and NOT_RUN remain separate from normal Phase receipt, Verification, Acceptance, Self-Audit, Independent Review, Readiness, and User Review PASS. Existing User Review history is retained; a changed subject requires fresh exact-subject evidence and a fresh session.

<a id="req-f01-196"></a>
### 10.24 9.134 REQ-F01-196 Test Recovery failures and boundaries

Tests cover live gate failure, active epoch and deferred-close association, missing Binding, ADC mismatch, Phase re-entry, retry limit, unauthorized actor, plan/subject/path/HEAD drift, ambiguous write, exact partial resume, NOOP, no fabricated PASS, and no extra privileges.

<a id="req-f01-197"></a>
### 10.25 9.135 REQ-F01-197 Repair ADC predecessors for ordinary Issues

ADC_SUPERSEDE predecessor repair is available to every canonical ordinary Issue: an open same-repository non-PR Issue of kind single or child by [REQ-KIND-001](#req-kind-001), excluding bootstrap Issues and the special #57/#63 routes. The read-only repair observation and exact successor bytes, plan digest, and approval-scope digest remain bound through Owner Decision and publication. Missing or mismatched predecessor comments are repairable only when the current approved pointer record is valid and owner-authored, and direct/list/direct observations agree. Malformed, duplicated, competing, incomplete, changed, or unauthorized subjects fail before any write.

<a id="req-f01-198"></a>
### 10.26 9.136 REQ-F01-198 Separate historical and current integration scopes

The historical `PASES_MAIN_INTEGRATION_AUTH_V3` marker and its 83-path digest remain immutable evidence for the earlier integration. A separate canonical current-ADC continuation marker uses its 88-path scope and direct predecessor, current PR, base, branch, epoch, evidence, and Binding readbacks. Continuation may reuse the existing Integration Evidence V2 and append only an exact current PRBinding V6 successor and WorkCheckpoint; it does not authorize a merge, new evidence comment, Phase transition, or Issue mutation.

<a id="req-f01-199"></a>
### 10.27 9.137 REQ-F01-199 Use direct predecessor pins and canonical Recovery

For this successor only, the inherited instruction to reread ADC #6979392757 for timestamp-pin reconstruction is replaced by exact byte-for-byte inheritance from direct predecessor #7418631147. The inherited external-only Recovery evaluator method is replaced by the existing canonical `recovery plan/apply` runtime and its separate OWNER_RECOVERY decision. Historical Recovery/bootstrap events, the epoch, and Phase evidence remain immutable; no normal Phase receipt or quality-gate PASS is implied.

<a id="req-f01-200"></a>
### 10.28 9.138 REQ-F01-200 Preflight ADC scope before owner authorization

Before an ADC_APPROVE or ADC_SUPERSEDE owner plan is created or committed, the runtime MUST inspect the exact candidate bytes and every requirement ID they declare. For each requirement, it MUST consider every matching row in docs/testing/traceability.md and resolve the specification, design, independent Oracle, test case, executable test source, and runtime implementation-module paths. The candidate MUST provide a requirement path map and path-impact classification that closes those dependencies. A new Issue-specific requirement that has no committed traceability row may use its explicit candidate mapping as the pre-approval plan; READY later requires the committed row, anchors, and sources to match.

The read-only preflight MUST report candidate SHA-256, source HEAD, mapped paths, and missing or inconsistent items. Missing links, anchors, executable sources, or module mappings block plan creation and publication before a GitHub write. Every mapped runtime module MUST resolve to a recognized path in the implementation-module declaration of each owning Design anchor; malformed or empty declarations cannot satisfy a nonempty approved module map. The authorization plan binds the deterministic report digest and source HEAD. Publication reruns preflight against the same candidate bytes and rejects drift. Previously approved ADC generations remain immutable; the new mapping format is not a reason to republish an existing approval.

<a id="req-f01-201"></a>
### 10.29 9.139 REQ-F01-201 Enforce approved editable path scope

An ADC classifies each affected path exactly once as edit or read-only and gives a reason. The edit set and Exact changes list MUST match, and read-only dependencies MUST not appear in Exact changes. A newer ADC MAY declare bounded implementation path families with protected exclusions. For such an ADC, the approved edit set is the exact initial edit set plus edit entries in a complete, valid implementation-scope record chain. Each added path MUST have a plan comment before it is edited and an applied comment after a clean commit; the completion record MUST match the exact Git diff. Each artifact role MUST match its path type: specification, design, Oracle, test-source, and runtime-module paths use their corresponding traceability role, while auxiliary roles are restricted to their corresponding workflow, distribution, documentation, status, adapter, or tool roots. A generic auxiliary role cannot authorize a specification, design, testing, test-source, or runtime-module path. Paths outside a boundary, protected paths, and any path classified read-only by the ADC or an earlier record cannot be registered as edits. Missing, duplicated, conflicting, unclassified, or unsupported paths fail closed. For a previously approved ADC without these tables, the runtime derives editable paths from its immutable Exact changes section and read-only paths only from explicit read-only declarations in its immutable Artifact impact section; ambiguous legacy text blocks.

For a bound worktree, the runtime compares every committed changed path from ExecutionBinding.initial_head_sha through the exact current HEAD with the current approved edit set. Read-only, unclassified, and unapproved changes block before Verification acceptance, transition to phase:verification, and Readiness. Dirty or ambiguous source state also blocks. The audit is read-only and does not change files, comments, pointers, labels, or phase state.

<a id="req-f01-202"></a>
### 10.30 9.140 REQ-F01-202 Re-establish predecessor receipts for a successor ADC

After a successor ADC is approved and the current generation is appended to the frozen work binding, issue phase-reissue MAY append the missing current-generation receipt chain through the Issue's already reached Phase. It MUST verify the open ordinary Issue, current approved ADC, binding, branch, exact committed HEAD, Phase, and complete ADC/Phase histories. It searches verified earlier ADC generations newest to oldest for a complete valid historical receipt chain through the live Phase. An intermediate successor generation may have no receipt chain. Historical receipts prove only that the Phase was previously reached; they never satisfy the current ADC generation.

For an ADC with implementation boundaries, newly written receipts use `PASES_PHASE_DECISION_V3`; its nullable Phase-restart identity, Binding SHA-256, per-edge scope-record SHA-256, and source commit are part of the exact receipt subject. V1/V2 receipts remain valid immutable historical evidence but cannot satisfy a new V3 subject. New receipts bind to the current ADC comment/SHA, current Phase generation when applicable, exact source commit, immutable binding digest, and digest of only the completed scope records relevant to the receipt's covered REQs and artifact roles. Old current-ADC receipts at earlier commits remain immutable history; they cannot satisfy a current-HEAD chain. A new receipt generation is identified by its complete subject, so an earlier partial/stale chain can be superseded by a fresh append-only chain without editing or duplicating its own subject. Exact retries are read-only; a confirmed partial chain for the exact current subject resumes only its missing suffix. Malformed, duplicated, edited, deleted, conflicting, or ambiguous history; no complete earlier chain; subject drift; or an ambiguous write blocks further writes and leaves the Phase labels unchanged.

<a id="req-f01-203"></a>
### 10.31 9.141 REQ-F01-203 Record bounded implementation scope

Finalize uses the exact current HEAD as its evidence commit. The planned basis must be its ancestor, the worktree must be clean, and the full basis-to-HEAD changed-path set must equal the planned edit paths.

Provide the exact commands `python -m p_ases issue scope-record prepare ISSUE --plan FILE --root PATH [--repo OWNER/NAME]`, `python -m p_ases issue scope-record finalize ISSUE --plan-comment-id ID --root PATH [--repo OWNER/NAME]`, and read-only `python -m p_ases issue scope-record verify ISSUE --root PATH [--repo OWNER/NAME]`. Prepare requires a clean worktree at the exact basis HEAD, current approved ADC generation, immutable binding and branch, a verified record predecessor, and entries containing an approved REQ, artifact role, one exact repository path, edit/read-only class, and reason. Each role MUST match its designated path type before a plan comment can be written. Prepare validates all completed record entries against the effective map at the basis; new core specification, design, testing, test-source, and runtime-module entries MUST resolve to exact traceability targets at their evidence commit, which may include the planned traceability or Design changes. Finalize MUST perform that complete validation before appending the Applied record. Current-worktree audit and Phase artifact collection MUST use the same effective mapping of the approved ADC plus all completed entries, including read-only and auxiliary role/path classifications. Historical V1 comments remain immutable and retain their original structural checks at their original evidence commits; V1 paths participate in effective mapping at a later basis, audit, or Phase subject when committed traceability files resolve them. The completed ready receipt digest MUST include every verified role relevant to its covered REQs. New writes use canonical `PASES_IMPLEMENTATION_SCOPE_PLAN_V2` and `PASES_IMPLEMENTATION_SCOPE_APPLIED_V2` comments; the plan includes an unpredictable nonce, and every evidence commit MUST end with `PASES-Scope-Plan: COMMENT_ID` and `PASES-Scope-Nonce: NONCE` trailers. History verification also requires immutable GitHub plan creation time to precede every evidence commit and every completed evidence commit to be an ancestor of the current audit HEAD, with a continuous basis/evidence chain from the immutable Binding start. Scope-record readers MUST ignore comments from verified nonpublishers before parsing their bodies; malformed trusted records, unavailable or inconsistent publisher identity/permissions, edited comments, cross-Issue comments, or differing direct/list/direct observations MUST fail closed. Writers MUST verify current publishing permission before any comment write. Scope-record writes do not write an Owner Decision, ADC pointer, Phase receipt, or label.

Finalize requires the planned basis to be an ancestor of the exact current HEAD, a clean worktree, exact equality between committed changed paths and planned edit entries, unchanged read-only entries, required generated-output provenance, and exact plan ID/nonce trailers on every evidence commit. It appends one canonical `PASES_IMPLEMENTATION_SCOPE_APPLIED_V2` comment bound to the evidence commit, plan comment/digest, and resulting record-chain digest. Verify reads the full append-only history and checks direct/list/direct identity, canonical payloads, complete predecessor links, ADC/binding identity, boundary membership, traceability at exact basis/evidence commits for V2 records, plan-before-commit timestamp and trailer binding, exact Git diffs, and generated provenance. Exact retries do not duplicate comments; ambiguous writes block until reconciled. Records cannot change requirements, acceptance, security or authorization boundaries, compatibility promises, protected paths, non-goals, or ADC boundary families.

<a id="issue-81-standard-host-owner-authorization"></a>
## 11 Issue #81 — standard-host Owner authorization

Owning Issue: [Issue #81](https://github.com/puchinya/ai-agent-workflow/issues/81)
Related design: [Workflow design](../design/workflow-design.md) and [Runtime design](../design/runtime-design.md)
Test specification: [P-ASES lifecycle tests](https://github.com/puchinya/ai-agent-workflow/blob/main/docs/testing/pases-lifecycle-tests.md) and [Runtime tests](https://github.com/puchinya/ai-agent-workflow/blob/main/docs/testing/runtime-tests.md)

<a id="req-oac-001"></a>
<a id="req-oac-001-direct-same-conversation-approval"></a>
### 11.1 REQ-OAC-001 Direct same-conversation approval

Standard Codex and Claude Code agents may invoke the one-shot `delivery owner-authorize-commit` path only after presenting the unchanged request of the exact plan ([REQ-APR-001](runtime-spec.md#req-apr-001)), then receiving the owner's direct, explicit approval for that exact subject in the same conversation. The approval is the owner's next message after the presentation, or the button of the dialog that shows the request ([REQ-APR-004](runtime-spec.md#req-apr-004)). The runtime checks this order as defined by [REQ-GRD-001](runtime-spec.md#req-grd-001) and stops the command when it is not recorded. No dedicated server, custom host, resident process, manual GitHub comment, or SHA re-entry is required. An owner terminal is needed only when the host hooks are not available.

<a id="req-oac-002"></a>
<a id="req-oac-002-operator-reported-evidence-boundary"></a>
### 11.2 REQ-OAC-002 Operator-reported evidence boundary

The CLI cannot prove the source, role, or conversation identity of the approval. The local record of [REQ-GRD-001](runtime-spec.md#req-grd-001) shows the order of host events and prevents mistakes; it is not proof against a changed local file. Its V4 evidence records the agent/operator report as `operator_reported_cli_v1`; it is not host-attested or cryptographically signed. The agent must not invoke the CLI for assistant text, vague continuation, files, Issue comments, external posts, or any response other than the direct same-conversation user approval. A malicious or misbehaving agent with CLI access is outside this boundary. Host-attested evidence remains the separate scope of Issue #45.

<a id="req-oac-003"></a>
<a id="req-oac-003-exact-plan-and-live-subject-validation"></a>
### 11.3 REQ-OAC-003 Exact plan and live subject validation

The commit path consumes the exact canonical plan and operation subject files. Before the first mutation it revalidates clean source HEAD, repository and owner IDs, authenticated GitHub actor ID, target Issue/PR/ADC/User Review subject, plan bytes and approval-scope digest, current Phase and ADC pointer where applicable, and every existing operation-specific gate. Stale, mismatched, incomplete, or unauthorized state blocks before a dependent write. GitHub API access continues only through `runtime/p_ases/github.py`; source-repository object transfer continues only through the existing Git boundary.

<a id="req-oac-004"></a>
<a id="req-oac-004-separate-operation-authority-and-versioned-carriers"></a>
### 11.4 REQ-OAC-004 Separate operation authority and versioned carriers

For an ordinary Issue, initial ADC publication uses `ADC_APPROVE` only when no pointer exists; a later publication uses `ADC_SUPERSEDE` bound to the exact approved predecessor. `USER_REVIEW`, `USER_REVIEW_REWORK`, `USER_REVIEW_REWORK_RECOVERY`, and `PR_MERGE` remain separate one-time plans and decision records. An approval of User Review authorizes a merge only under [REQ-APR-003](runtime-spec.md#req-apr-003), and PR_MERGE still requires the full current Final Delivery gate. Ordinary Issue ADC and PR_MERGE decisions use `PASES_OWNER_DECISION_V4`; User Review approval uses `PASES_USER_REVIEW_DECISION_V4`; User Review rework uses a distinct `PASES_USER_REVIEW_DECISION_V5` with `decision=CHANGES_REQUESTED`; the fixed recovery uses a separate `PASES_USER_REVIEW_REWORK_RECOVERY_V1` with `decision=RECOVERY_AUTHORIZED`. Each operator-reported carrier uses `operator_reported_cli_v1` and is stored on its target Issue. Preserve V1/V2/V3/V4/V5 bytes and meanings, keep #57/#63 history unchanged, and do not combine ADC, User Review, merge, Ruleset, Admin, or Activation authority.

<a id="req-oac-005"></a>
<a id="req-oac-005-single-use-writes-and-recovery"></a>
### 11.5 REQ-OAC-005 Single-use writes and recovery

Each exact plan authorizes one operation at most once. The writer performs direct/list/direct exact readback. An ambiguous outcome is reconciled with reads only; a possibly successful POST, PUT, or merge is never repeated. Duplicate, edited, deleted, gapped, replayed, stale, wrong-actor, wrong-subject, or externally posted approval evidence fails closed without the dependent write.

<a id="req-oac-006"></a>
<a id="req-oac-006-standard-host-availability"></a>
### 11.6 REQ-OAC-006 Standard-host availability

The route is available through the standard Codex and Claude Code host instructions and behaves identically for the same exact plan. Both packages ship the hooks that record the approval order. A host without active hooks uses the owner's terminal command. Antigravity is outside this route and ships no hooks. For Issue #81's real-host gate, a standard Codex smoke is required; Claude Code is reported separately, and NOT RUN is nonblocking only when the user explicitly excludes it. A NOT RUN host is never described as validated. TST-OAC-001 must complete on Codex during Verification. During Verification, TST-OAC-006 checks the stage guard: while its prerequisites are unmet, no User Review or PR_MERGE plan or commit may start, and the later host stages are recorded as NOT RUN rather than complete. After Verification, Acceptance, Self-Audit, Independent Review, Required CI, and Readiness pass for the current HEAD, Final Delivery performs the actual User Review and a separate exact-HEAD PR_MERGE host operation on the same standard Codex host. PR_MERGE still requires a separate explicit authorization for the exact current PR HEAD and every existing Final Delivery gate. A later-stage NOT RUN does not block Verification but blocks Issue completion. Claude Code is NOT RUN because the user explicitly excluded it; this is nonblocking for the host gate and is not a validation claim. In this Issue #81 gate, User Review did not authorize the merge; [REQ-APR-003](runtime-spec.md#req-apr-003) has the current rule. Mocks are not real-host evidence.

<a id="req-oac-007"></a>
<a id="req-oac-007-exact-user-review-rework-decision"></a>
### 11.7 REQ-OAC-007 Exact User Review rework decision

For Issue #81's fixed bootstrap, the existing V4 approval remains in the append-only carrier history and is the exact predecessor of V5. The historical feedback digest remains unchanged. The two ADC-named P1 targets may be carried by their single unchanged PR review event; bind that event's full digest separately in the V2 rework scope.

During V5 re-evaluation, retain the exact directly verified V5 Issue-comment event in the evaluation snapshot so actor, body digest, and timestamp checks can match it. Exclude only that control event from the feedback digest; exclude the prior V4 carrier from the evaluation feedback and bind the ADC-named PR remediation event through its separate digest.

In `solo_owner` mode, `USER_REVIEW_REWORK` requires direct same-conversation approval of one exact plan. Its V5 `CHANGES_REQUESTED` carrier binds the ordinary Issue, PR and reviewed HEAD, session ADC and current ADC pointer, PASS Readiness, immutable session, full pre-decision feedback digest, remediation targets, and scope digest. Select remediation targets only from owner-authored feedback created or last edited after the immutable session began; keep older comments in the full feedback digest as history, exclude the exact approval carrier, and block plan creation when no target remains. The standard Codex CLI reports the authenticated owner action through `operator_reported_cli_v1`; a formal review on the owner's own PR or a free-form Issue/PR comment is not a substitute. `user-review sync/status` selects V5 only after complete direct/list/direct history, actor, predecessor, edit/deletion, plan/session/subject, feedback snapshot, and thread checks pass. A valid decision may return to `execution` only from `user-review`; new scope, approval, merge, or a general Phase restart is never implied. Existing V1–V4 bytes and semantics remain unchanged.

<a id="req-oac-008"></a>
<a id="req-oac-008-legacy-recovery-compatibility"></a>
### 11.8 REQ-OAC-008 Legacy recovery compatibility

Keep #63 `ADC_SUPERSEDE` plans whose `target_issue_number` is null on their historical V3 authorization/status/read path. Keep #57/#63 and open ordinary PR_MERGE recovery on their existing V3 decision route and statuses. Use the new closed-Issue V4 recovery only for an ordinary Issue with a canonical matching merge-attempt intent, exact V4 owner decision and scope, owner-merged exact PR HEAD, and full direct/list/direct readback. All recovery paths remain read-only, perform zero GitHub writes, and never retry a possibly successful operation.

<a id="req-oac-009"></a>
<a id="req-oac-009-self-host-bootstrap"></a>
### 11.9 REQ-OAC-009 Self-host bootstrap

The one-time Issue #81 bootstrap is limited to PR #82, its fixed historical User Review session/Readiness/feedback and reviewed HEAD, the current approved ADC, and the unresolved P1 findings named by the approved rework plan. Preserve and verify the existing work Binding while appending the current ADC generation. Create one clean local commit whose sole parent is the old PR HEAD and whose source paths and deterministic distribution mirrors contain only changes required by REQ-OAC-007/008. Keep the remote PR HEAD and Issue phase/labels unchanged until the exact `USER_REVIEW_REWORK` plan has a direct user approval, its V5 `CHANGES_REQUESTED` carrier reads back exactly, and `phase:execution` reads back. Then push that one commit once, without force, and confirm both branch and PR HEAD; run all current-HEAD gates again. For ADC control-comment direct/list/direct checks, compare canonical comment fields and stable human actor identity (ID, login, and type); presentation metadata such as `avatar_url` is not identity. Any other Issue/PR/HEAD/session/Readiness/feedback/actor, path or scope drift, extra commit, early push, or ambiguous write blocks. This exception does not create User Review approval, merge authority, or Issue-close permission.

<a id="req-oac-010"></a>
<a id="req-oac-010-recovery-after-a-recorded-v5-decision"></a>
### 11.10 REQ-OAC-010 Recovery after a recorded V5 decision

For the fixed Issue #81 bootstrap only, recover when the exact V5 `CHANGES_REQUESTED` comment #7253466549 and its original `USER_REVIEW_REWORK` plan are intact, the prior sync/status attempt did not move `phase:user-review`, and the one local source commit has a corrected V5 event projection. Bind the recovery plan to original plan SHA `469b97a2fb3a1051fa0b196ff640a626aef9e339ef8c91c71be1de0715f85f24`, scope SHA `3df633de7f1858e583c1abc2eb5b6dff569ae3862ce5653dd7b492f0aa5bd925`, source commit `76670a0c9140149b388013f8402e5082eb5e70cd`, V5 ID and body digest, old session/Readiness/feedback, current approved ADC, unchanged remote PR #82 HEAD `33496f67d9dad7734d0c5d514dc5f67c854c0aa8`, and the corrected source HEAD/path/scope.

For this fixed recovery, the current approved ADC is Issue #81 comment #7255561938 with SHA-256 `483365f836715a2a37f7a2593e9d40fa30101527a9e3471e76855607bab57e7f`. Its only added feedback exception is PR #82 conversation comment #7253706085: owner user ID `3744776`, type `User`, created/updated `2026-11-29T09:21:14Z`, body SHA-256 `bb5465b76dedb6ac7ce4f2487911c3e765e3f0fd5fd2dcb4cc279d839c494510`, and URL `https://github.com/puchinya/ai-agent-workflow/pull/82#issuecomment-7253706085`. The recovery plan binds these fields and the runtime requires exact direct/list/direct agreement, no edit/deletion, and a timestamp after the original V5. The complete recovery evaluation snapshot includes the unchanged old feedback, the single PR review event carrying both named remediation targets from the original plan, this one additional comment, and the original V5 event. Preserve the old feedback digest by separately binding the remediation review event to the original plan and the added comment to the current ADC/recovery plan; evaluate the original V5 against that unchanged digest. Any other added, missing, duplicate, edited, deleted, or changed feedback blocks.

Require a new read-only `USER_REVIEW_REWORK_RECOVERY` plan and separate direct approval. After verifying the original V5 by complete direct/list/direct history, append one `PASES_USER_REVIEW_REWORK_RECOVERY_V1` record with `decision=RECOVERY_AUTHORIZED`. Read the recovery record back exactly before reevaluating the original V5 event; retain that event in the evaluation snapshot while excluding it from the historical feedback digest. Only the exact `CHANGES_REQUESTED` result may transition `phase:user-review` to `execution`, followed by complete label readback. The same approved plan may then push the single corrected bootstrap commit once and confirm both the branch and PR HEAD.

Do not post or retry a second V5. Never treat the recovery record as a new User Review decision, approval, feedback event, Readiness result, or PR_MERGE authorization. Missing, edited, deleted, duplicate, replayed, or mismatched original V5/plan evidence; changed Issue/PR/HEAD/session/Readiness/feedback/ADC/actor/path/scope; unresolved threads; an already-transitioned Phase; incomplete history; or ambiguous recovery writes block dependent writes and require read-only reconciliation. No merge, Issue close, release, or tag push is permitted.

<a id="req-oac-011"></a>
<a id="req-oac-011-exact-owner-recovery-approval"></a>
### 11.11 REQ-OAC-011 Exact Owner Recovery approval

OWNER_RECOVERY uses the existing Owner Decision V4 route and requires direct same-conversation approval of the exact canonical plan SHA, subject digest, and approval-scope digest. The in-process chat route records `operator_reported_chat_v1` only for OWNER_RECOVERY; the standard-host route uses `operator_reported_cli_v1`. Both routes bind the exact plan and authenticated owner, and the chat channel is rejected for other V4 operations. Missing, indirect, stale, or mismatched approval blocks before any Issue write.

<a id="req-oac-012"></a>
<a id="req-oac-012-recovery-authority-remains-limited"></a>
### 11.12 REQ-OAC-012 Recovery authority remains limited

An OWNER_RECOVERY decision authorizes only the operation, paths, Phase target, use limit, and expiry in its exact plan. It does not authorize PR merge, Ruleset/Admin, Setup PR merge, Activation, Issue close, release, or tag push; each remains a separate Owner Decision and operation.
<a id="issue-85-isolated-consumer-acceptance-and-documentation"></a>
## 12 Issue #85 Isolated consumer acceptance and documentation

This section defines the portable host procedure and acceptance evidence for the generic Owner Exception and Recovery runtime in [Runtime and CLI Specification](runtime-spec.md#issue-85-owner-exception-and-recovery). It adds no authority to production repositories.

<a id="req-e2e-001"></a>
<a id="req-e2e-001-isolated-two-issue-consumer-acceptance"></a>
### 12.1 REQ-E2E-001 Isolated two-Issue consumer acceptance

Acceptance uses an isolated consumer or test repository and at least two distinct ordinary Issue/PR pairs. Each Activation V2 setup or update is separately Owner-authorized for its exact repository, plan, and subject. The scenarios cover ordinary Recovery; repair of a damaged ADC comment with a valid pointer; rejection and separately authorized append-only repair of a damaged pointer; exception continuation; exception completion with merge and without merge; and normal Delivery. The normal Codex and Claude Code paths each use an approved ADC and reach a newly verified current-head Verification, Acceptance, Independent Review, Readiness, and a read-back `PENDING` User Review without recording approval. All actions use canonical P-ASES plans and records. The test does not reopen Issue #71, append evidence to a closed Issue, activate production policy, or use a synthetic quality PASS.

The evidence records the consumer repository ID, Issue/PR numbers, exact ADC/plan/decision IDs and digests, branch/HEAD/base, Activation V2 evidence, readback results, host and runtime versions, and remaining gates. A host or separately authorized Activation scenario that cannot run is `UNVERIFIED`, never inferred as passed.

When Ruleset policy access is unavailable or a Ruleset write is rejected with HTTP 403, Consumer Activation asks whether to skip configuration. A rejected write requires a fresh readback showing the exact plan is unchanged. An explicit skip permits a separate setup and Activation record without claiming a verified Ruleset. Without that choice, or when the current subject or observed failure changes, setup stops. Trusted checks and human merge authorization remain required. For an isolated Ruleset-skip V3 Setup only, the owner may explicitly select the solo-owner review option in the exact PR_MERGE plan when the owner is also the PR author. The plan records the missing independent review risk. Approval binds the repository, Issue, PR, HEAD, base and setup identity. Requested changes, unresolved threads, drift, missing evidence or GitHub protection failures still block. Post-merge Activation verifies the exact pre-merge owner decision and merge parents. Ordinary Issues and other Activation paths retain independent review requirements.

An ordinary consumer Issue may use `solo_owner` User Review and ordinary Delivery when its Gate Selection resolves to a verified Activation that selected `solo_owner` and the committed profile also selects it. The repository must be owned by a user. Its repository and owner IDs come from current GitHub metadata, and the PR author must be that owner. The production repository keeps its pinned IDs. Independent Review, Verification, Acceptance, Self-Audit, Required Checks, the explicit User Review decision and the authorization of the merge ([REQ-APR-003](runtime-spec.md#req-apr-003)) remain mandatory. Merge readback verifies the closed Issue in the plan's own repository. Issue numbers reserved for production routes have no special merge or review routing in a consumer.

<a id="issue-85-documentation-acceptance"></a>
### 12.2 Issue #85 documentation acceptance

This acceptance extends [REQ-DOC-001](documentation-tooling-spec.md#req-doc-001) for this contract. Keep the normative specification, design ownership, independent Oracles, executable tests, runtime/workflow Skills, Issue status, and all three generated host packages aligned with the approved ADC. Cross-document traceability resolves each Issue #85 requirement to its design, Oracle, test, and evidence source. Runtime-generated comment IDs, counts, and digests are read from canonical records rather than manually transcribed. Generate `dist/**` and root marketplace JSON only with `python tools/build_dist.py`; keep OpenAI, Claude Code, and Antigravity packages independent and never edit generated outputs by hand.

<a id="issue-61-issues-without-labels"></a>
## 13 Issues without labels

A person can create an Issue on the GitHub page and start it without knowing the P-ASES labels. The labels `phase:*` and `attention:*` stay as a visible state that P-ASES maintains. The fixed routes for Issues #26 to #32, #57, and #63 and their records do not change.

<a id="req-kind-001"></a>
### 13.1 REQ-KIND-001 Issue kind from native relations

Only the native parent and Sub-issue relations of GitHub decide the kind of an Issue. An Issue without a parent and without Sub-issues is `single`. An Issue with Sub-issues and without a parent is `parent`. An Issue with a parent and without Sub-issues is `child`.

The runtime stops, and never assumes `single`, in these cases:

- The Issue has a parent and Sub-issues.
- The parent is in another repository.
- The relation data is missing or malformed.
- The Issue body contains the marker of a child from `issue split`, but the parent is not linked yet. The message names `issue split` as the step that completes the link.

The decision uses the Issue response that a command already reads. It does not add a GitHub request.

<a id="req-kind-002"></a>
### 13.2 REQ-KIND-002 Optional kind labels

Every procedure of a single, child, or parent Issue works without a `kind:*` label. P-ASES never adds such a label and never removes one.

One existing `kind:*` label is accepted when it matches the kind from [REQ-KIND-001](#req-kind-001). A label that does not match, more than one label, or an unknown label stops the command before a GitHub write. The message names the labels to remove. `issue split` also stops before its first write when the Issue has a parent or a label that contradicts the kind `parent`.

`--kind` is optional for `issue advance` and `user-review`. A given value is only a check and must match. Records that contain a `kind:*` label stay valid, and their schemas and bytes do not change.

<a id="req-kind-003"></a>
### 13.3 REQ-KIND-003 First phase without a label

An open Issue without a `phase:*` label is in `requirements`. The first `issue advance` adds the label of the phase that it enters. No write exists only to add `phase:requirements`. More than one `phase:*` label or an unknown one stops the command.

The label can also be missing because someone removed it from an Issue in progress. Before a command treats a missing label as `requirements`, it reads the records of the Issue. The records from before the first transition are the ADC publication, the Gate Selection, the owner decisions about the ADC, and the receipts that leave `requirements`. A receipt from `requirements` to `ready` counts as such a record only while it names the current branch HEAD, because the later work has no receipt. Any other P-ASES record shows that the Issue already left `requirements`. Then `issue advance`, `issue phase-evidence`, and `delivery next` stop, and the message asks for the label of the current phase. The runtime does not guess that phase and does not restore the label.

A parent Issue has no phase receipts. Without a `phase:*` label it is in `requirements`, and its first transition validates the Issue graph again.

Commands that apply only to a later phase, such as a phase restart, a rework, a main integration, or a recovery, still need the `phase:*` label. The fixed Bootstrap Issues also still need it.

<a id="req-kind-004"></a>
### 13.4 REQ-KIND-004 Approval without labels

A missing label never removes the owner approval, the Gate Selection, or a check. The publication of an approved ADC for a single or child Issue needs the exact owner decision, with or without labels. When the kind cannot be decided, the publication stops before a GitHub write.
