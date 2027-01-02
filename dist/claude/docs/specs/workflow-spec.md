<!-- agent-doc-type: specification -->
<!-- agent-doc-schema: 2 -->
# Portable Workflow Specification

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
  - [9.7 REQ-F01-205 Two approval comments of a Ruleset write](#97-req-f01-205-two-approval-comments-of-a-ruleset-write)
  - [9.8 REQ-F01-010 Existing Issue preservation](#98-req-f01-010-existing-issue-preservation)
  - [9.9 REQ-F01-011 V2 effective time](#99-req-f01-011-v2-effective-time)
  - [9.10 REQ-F01-012 Activation history prefix](#910-req-f01-012-activation-history-prefix)
  - [9.11 REQ-F01-013 Bootstrap and review gates](#911-req-f01-013-bootstrap-and-review-gates)
  - [9.12 REQ-F01-014 Activation-scoped temporary admin authentication](#912-req-f01-014-activation-scoped-temporary-admin-authentication)
  - [9.13 REQ-F01-206 Operations that need the administrator login](#913-req-f01-206-operations-that-need-the-administrator-login)
  - [9.14 REQ-F01-207 Close of an Issue after its Activation](#914-req-f01-207-close-of-an-issue-after-its-activation)
  - [9.15 REQ-F01-208 Setup after the merge of its pull request](#915-req-f01-208-setup-after-the-merge-of-its-pull-request)
  - [9.16 REQ-F01-209 Setting inventory in every Activation result](#916-req-f01-209-setting-inventory-in-every-activation-result)
  - [9.17 REQ-F01-015 Owner-authorized decisions and separated operations](#917-req-f01-015-owner-authorized-decisions-and-separated-operations)
  - [9.18 REQ-F01-016 Native Independent Review execution and confidence](#918-req-f01-016-native-independent-review-execution-and-confidence)
  - [9.19 REQ-F01-031 Generic Phase restart authorization](#919-req-f01-031-generic-phase-restart-authorization)
  - [9.20 REQ-F01-032 Eligible Issue and Binding](#920-req-f01-032-eligible-issue-and-binding)
  - [9.21 REQ-F01-033 Append-only Phase restart records](#921-req-f01-033-append-only-phase-restart-records)
  - [9.22 REQ-F01-034 One-shot label transition and recovery](#922-req-f01-034-one-shot-label-transition-and-recovery)
  - [9.23 REQ-F01-035 Active Phase generation](#923-req-f01-035-active-phase-generation)
  - [9.24 REQ-F01-037 ADC is the sole Phase restart approval](#924-req-f01-037-adc-is-the-sole-phase-restart-approval)
  - [9.25 REQ-F01-038 Missing historical Binding provenance](#925-req-f01-038-missing-historical-binding-provenance)
  - [9.26 REQ-F01-042 Active epoch in bindings and checkpoints](#926-req-f01-042-active-epoch-in-bindings-and-checkpoints)
  - [9.27 REQ-F01-043 Agent-neutral local eligibility](#927-req-f01-043-agent-neutral-local-eligibility)
  - [9.28 REQ-F01-044 Isolated device authentication and complete Admin readback](#928-req-f01-044-isolated-device-authentication-and-complete-admin-readback)
  - [9.29 REQ-F01-045 Separated Ruleset and merge authority](#929-req-f01-045-separated-ruleset-and-merge-authority)
  - [9.30 REQ-F01-071 Execution epoch reset](#930-req-f01-071-execution-epoch-reset)
  - [9.31 REQ-F01-073 Active identity in Readiness evidence](#931-req-f01-073-active-identity-in-readiness-evidence)
  - [9.32 REQ-F01-148 Verify the solo-owner identity](#932-req-f01-148-verify-the-solo-owner-identity)
  - [9.33 REQ-F01-165 Verify the current ADC and direct predecessor declaration](#933-req-f01-165-verify-the-current-adc-and-direct-predecessor-declaration)
  - [9.34 REQ-F01-166 Apply one strict history rule to every generation](#934-req-f01-166-apply-one-strict-history-rule-to-every-generation)
  - [9.35 REQ-F01-167 Verify authorized historical commit segments generically](#935-req-f01-167-verify-authorized-historical-commit-segments-generically)
  - [9.36 REQ-F01-170 Accept every valid post-rework phase label](#936-req-f01-170-accept-every-valid-post-rework-phase-label)
  - [9.37 REQ-F01-171 Batch current ADC pointer snapshots without weakening validation](#937-req-f01-171-batch-current-adc-pointer-snapshots-without-weakening-validation)
  - [9.38 REQ-F01-172 Preserve V2 and apply one exact V3 phase-rework generation](#938-req-f01-172-preserve-v2-and-apply-one-exact-v3-phase-rework-generation)
  - [9.39 REQ-F01-173 Apply one event/publication window to V2 and V3](#939-req-f01-173-apply-one-eventpublication-window-to-v2-and-v3)
  - [9.40 REQ-F01-174 Validate the immutable V3 origin and active pair](#940-req-f01-174-validate-the-immutable-v3-origin-and-active-pair)
  - [9.41 REQ-F01-175 Bound the successor commit and Phase continuation](#941-req-f01-175-bound-the-successor-commit-and-phase-continuation)
  - [9.42 REQ-F01-176 Reuse exact verified ADC ranges within one command](#942-req-f01-176-reuse-exact-verified-adc-ranges-within-one-command)
  - [9.43 REQ-F01-177 Bound GitHub API child execution](#943-req-f01-177-bound-github-api-child-execution)
  - [9.44 REQ-F01-178 Parse the current continuation marker by schema](#944-req-f01-178-parse-the-current-continuation-marker-by-schema)
  - [9.45 REQ-F01-179 Share history validation across nested lifecycle readers](#945-req-f01-179-share-history-validation-across-nested-lifecycle-readers)
- [10 Integration, rework, recovery, and edit scope](#10-integration-rework-recovery-and-edit-scope)
  - [10.1 REQ-F01-180 Keep the frozen origin and effective base distinct](#101-req-f01-180-keep-the-frozen-origin-and-effective-base-distinct)
  - [10.2 REQ-F01-181 Bind one exact main integration authorization](#102-req-f01-181-bind-one-exact-main-integration-authorization)
  - [10.3 REQ-F01-182 Validate integration evidence read-only](#103-req-f01-182-validate-integration-evidence-read-only)
  - [10.4 REQ-F01-183 Write main integration records once](#104-req-f01-183-write-main-integration-records-once)
  - [10.5 REQ-F01-184 Share one verified effective-base resolver](#105-req-f01-184-share-one-verified-effective-base-resolver)
  - [10.6 REQ-F01-185 Bind checkpoints, Verification, and delivery](#106-req-f01-185-bind-checkpoints-verification-and-delivery)
  - [10.7 REQ-F01-186 Require separate authorization for later base changes](#107-req-f01-186-require-separate-authorization-for-later-base-changes)
  - [10.8 REQ-F01-187 Resolve the effective base without changing Activation](#108-req-f01-187-resolve-the-effective-base-without-changing-activation)
  - [10.9 REQ-F01-188 Block invalid integration before writing](#109-req-f01-188-block-invalid-integration-before-writing)
  - [10.10 REQ-F01-189 Enforce the exact edit allowlist](#1010-req-f01-189-enforce-the-exact-edit-allowlist)
  - [10.11 REQ-F01-190 Test the complete integration lifecycle](#1011-req-f01-190-test-the-complete-integration-lifecycle)
  - [10.12 REQ-F79-001 Bounded phase correction](#1012-req-f79-001-bounded-phase-correction)
  - [10.13 REQ-F79-002 Immutable correction history](#1013-req-f79-002-immutable-correction-history)
  - [10.14 REQ-F79-003 Current-HEAD progress and evidence](#1014-req-f79-003-current-head-progress-and-evidence)
  - [10.15 REQ-F79-004 Review triage](#1015-req-f79-004-review-triage)
  - [10.16 REQ-F79-005 User Review boundary](#1016-req-f79-005-user-review-boundary)
  - [10.17 REQ-F79-006 Explicit ordinary merge authority](#1017-req-f79-006-explicit-ordinary-merge-authority)
  - [10.18 REQ-F79-007 Contract and distribution synchronization](#1018-req-f79-007-contract-and-distribution-synchronization)
  - [10.19 REQ-F01-191 Create a read-only generic Owner Recovery plan](#1019-req-f01-191-create-a-read-only-generic-owner-recovery-plan)
  - [10.20 REQ-F01-192 Revalidate Owner Recovery before writing](#1020-req-f01-192-revalidate-owner-recovery-before-writing)
  - [10.21 REQ-F01-193 Journal Recovery operations at most once](#1021-req-f01-193-journal-recovery-operations-at-most-once)
  - [10.22 REQ-F01-194 Represent Recovery as a new active start](#1022-req-f01-194-represent-recovery-as-a-new-active-start)
  - [10.23 REQ-F01-195 Keep Recovery authority separate from quality gates](#1023-req-f01-195-keep-recovery-authority-separate-from-quality-gates)
  - [10.24 REQ-F01-196 Test Recovery failures and boundaries](#1024-req-f01-196-test-recovery-failures-and-boundaries)
  - [10.25 REQ-F01-197 Repair ADC predecessors for ordinary Issues](#1025-req-f01-197-repair-adc-predecessors-for-ordinary-issues)
  - [10.26 REQ-F01-198 Separate historical and current integration scopes](#1026-req-f01-198-separate-historical-and-current-integration-scopes)
  - [10.27 REQ-F01-199 Use direct predecessor pins and canonical Recovery](#1027-req-f01-199-use-direct-predecessor-pins-and-canonical-recovery)
  - [10.28 REQ-F01-200 Preflight ADC scope before owner authorization](#1028-req-f01-200-preflight-adc-scope-before-owner-authorization)
  - [10.29 REQ-F01-201 Enforce approved editable path scope](#1029-req-f01-201-enforce-approved-editable-path-scope)
  - [10.30 REQ-F01-202 Re-establish predecessor receipts for a successor ADC](#1030-req-f01-202-re-establish-predecessor-receipts-for-a-successor-adc)
  - [10.31 REQ-F01-203 Record bounded implementation scope](#1031-req-f01-203-record-bounded-implementation-scope)
- [11 Owner authorization in standard hosts](#11-owner-authorization-in-standard-hosts)
  - [11.1 REQ-OAC-001 Direct same-conversation approval](#111-req-oac-001-direct-same-conversation-approval)
  - [11.2 REQ-OAC-002 Operator-reported evidence boundary](#112-req-oac-002-operator-reported-evidence-boundary)
  - [11.3 REQ-OAC-003 Exact plan and live subject validation](#113-req-oac-003-exact-plan-and-live-subject-validation)
  - [11.4 REQ-OAC-004 Separate operation authority and versioned carriers](#114-req-oac-004-separate-operation-authority-and-versioned-carriers)
  - [11.5 REQ-OAC-005 Single-use writes and recovery](#115-req-oac-005-single-use-writes-and-recovery)
  - [11.6 REQ-OAC-006 Standard-host availability](#116-req-oac-006-standard-host-availability)
  - [11.7 REQ-OAC-007 Exact User Review rework decision](#117-req-oac-007-exact-user-review-rework-decision)
  - [11.8 REQ-OAC-008 Legacy recovery compatibility](#118-req-oac-008-legacy-recovery-compatibility)
  - [11.9 REQ-OAC-011 Exact Owner Recovery approval](#119-req-oac-011-exact-owner-recovery-approval)
  - [11.10 REQ-OAC-012 Recovery authority remains limited](#1110-req-oac-012-recovery-authority-remains-limited)
  - [11.11 REQ-OAC-013 Chat-only approval records](#1111-req-oac-013-chat-only-approval-records)
  - [11.12 REQ-OAC-014 One module for Git commands](#1112-req-oac-014-one-module-for-git-commands)
- [12 Isolated consumer acceptance](#12-isolated-consumer-acceptance)
  - [12.1 REQ-E2E-001 Isolated two-Issue consumer acceptance](#121-req-e2e-001-isolated-two-issue-consumer-acceptance)
  - [12.2 Documentation acceptance](#122-documentation-acceptance)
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
- [REQ-F01-205](#req-f01-205) — 9.7 REQ-F01-205 Two approval comments of a Ruleset write
- [REQ-F01-010](#req-f01-010) — 9.8 REQ-F01-010 Existing Issue preservation
- [REQ-F01-011](#req-f01-011) — 9.9 REQ-F01-011 V2 effective time
- [REQ-F01-012](#req-f01-012) — 9.10 REQ-F01-012 Activation history prefix
- [REQ-F01-013](#req-f01-013) — 9.11 REQ-F01-013 Bootstrap and review gates
- [REQ-F01-014](#req-f01-014) — 9.12 REQ-F01-014 Activation-scoped temporary admin authentication
- [REQ-F01-206](#req-f01-206) — 9.13 REQ-F01-206 Operations that need the administrator login
- [REQ-F01-207](#req-f01-207) — 9.14 REQ-F01-207 Close of an Issue after its Activation
- [REQ-F01-208](#req-f01-208) — 9.15 REQ-F01-208 Setup after the merge of its pull request
- [REQ-F01-209](#req-f01-209) — 9.16 REQ-F01-209 Setting inventory in every Activation result
- [REQ-F01-015](#req-f01-015) — 9.17 REQ-F01-015 Owner-authorized decisions and separated operations
- [REQ-F01-016](#req-f01-016) — 9.18 REQ-F01-016 Native Independent Review execution and confidence
- [REQ-F01-031](#req-f01-031) — 9.19 REQ-F01-031 Generic Phase restart authorization
- [REQ-F01-032](#req-f01-032) — 9.20 REQ-F01-032 Eligible Issue and Binding
- [REQ-F01-033](#req-f01-033) — 9.21 REQ-F01-033 Append-only Phase restart records
- [REQ-F01-034](#req-f01-034) — 9.22 REQ-F01-034 One-shot label transition and recovery
- [REQ-F01-035](#req-f01-035) — 9.23 REQ-F01-035 Active Phase generation
- [REQ-F01-037](#req-f01-037) — 9.24 REQ-F01-037 ADC is the sole Phase restart approval
- [REQ-F01-038](#req-f01-038) — 9.25 REQ-F01-038 Missing historical Binding provenance
- [REQ-F01-042](#req-f01-042) — 9.26 REQ-F01-042 Active epoch in bindings and checkpoints
- [REQ-F01-043](#req-f01-043) — 9.27 REQ-F01-043 Agent-neutral local eligibility
- [REQ-F01-044](#req-f01-044) — 9.28 REQ-F01-044 Isolated device authentication and complete Admin readback
- [REQ-F01-045](#req-f01-045) — 9.29 REQ-F01-045 Separated Ruleset and merge authority
- [REQ-F01-071](#req-f01-071) — 9.30 REQ-F01-071 Execution epoch reset
- [REQ-F01-073](#req-f01-073) — 9.31 REQ-F01-073 Active identity in Readiness evidence
- [REQ-F01-148](#req-f01-148) — 9.32 REQ-F01-148 Verify the solo-owner identity
- [REQ-F01-165](#req-f01-165) — 9.33 REQ-F01-165 Verify the current ADC and direct predecessor declaration
- [REQ-F01-166](#req-f01-166) — 9.34 REQ-F01-166 Apply one strict history rule to every generation
- [REQ-F01-167](#req-f01-167) — 9.35 REQ-F01-167 Verify authorized historical commit segments generically
- [REQ-F01-170](#req-f01-170) — 9.36 REQ-F01-170 Accept every valid post-rework phase label
- [REQ-F01-171](#req-f01-171) — 9.37 REQ-F01-171 Batch current ADC pointer snapshots without weakening validation
- [REQ-F01-172](#req-f01-172) — 9.38 REQ-F01-172 Preserve V2 and apply one exact V3 phase-rework generation
- [REQ-F01-173](#req-f01-173) — 9.39 REQ-F01-173 Apply one event/publication window to V2 and V3
- [REQ-F01-174](#req-f01-174) — 9.40 REQ-F01-174 Validate the immutable V3 origin and active pair
- [REQ-F01-175](#req-f01-175) — 9.41 REQ-F01-175 Bound the successor commit and Phase continuation
- [REQ-F01-176](#req-f01-176) — 9.42 REQ-F01-176 Reuse exact verified ADC ranges within one command
- [REQ-F01-177](#req-f01-177) — 9.43 REQ-F01-177 Bound GitHub API child execution
- [REQ-F01-178](#req-f01-178) — 9.44 REQ-F01-178 Parse the current continuation marker by schema
- [REQ-F01-179](#req-f01-179) — 9.45 REQ-F01-179 Share history validation across nested lifecycle readers
- [REQ-F01-180](#req-f01-180) — 10.1 REQ-F01-180 Keep the frozen origin and effective base distinct
- [REQ-F01-181](#req-f01-181) — 10.2 REQ-F01-181 Bind one exact main integration authorization
- [REQ-F01-182](#req-f01-182) — 10.3 REQ-F01-182 Validate integration evidence read-only
- [REQ-F01-183](#req-f01-183) — 10.4 REQ-F01-183 Write main integration records once
- [REQ-F01-184](#req-f01-184) — 10.5 REQ-F01-184 Share one verified effective-base resolver
- [REQ-F01-185](#req-f01-185) — 10.6 REQ-F01-185 Bind checkpoints, Verification, and delivery
- [REQ-F01-186](#req-f01-186) — 10.7 REQ-F01-186 Require separate authorization for later base changes
- [REQ-F01-187](#req-f01-187) — 10.8 REQ-F01-187 Resolve the effective base without changing Activation
- [REQ-F01-188](#req-f01-188) — 10.9 REQ-F01-188 Block invalid integration before writing
- [REQ-F01-189](#req-f01-189) — 10.10 REQ-F01-189 Enforce the exact edit allowlist
- [REQ-F01-190](#req-f01-190) — 10.11 REQ-F01-190 Test the complete integration lifecycle
- [REQ-F79-001](#req-f79-001) — 10.12 REQ-F79-001 Bounded phase correction
- [REQ-F79-002](#req-f79-002) — 10.13 REQ-F79-002 Immutable correction history
- [REQ-F79-003](#req-f79-003) — 10.14 REQ-F79-003 Current-HEAD progress and evidence
- [REQ-F79-004](#req-f79-004) — 10.15 REQ-F79-004 Review triage
- [REQ-F79-005](#req-f79-005) — 10.16 REQ-F79-005 User Review boundary
- [REQ-F79-006](#req-f79-006) — 10.17 REQ-F79-006 Explicit ordinary merge authority
- [REQ-F79-007](#req-f79-007) — 10.18 REQ-F79-007 Contract and distribution synchronization
- [REQ-F01-191](#req-f01-191) — 10.19 REQ-F01-191 Create a read-only generic Owner Recovery plan
- [REQ-F01-192](#req-f01-192) — 10.20 REQ-F01-192 Revalidate Owner Recovery before writing
- [REQ-F01-193](#req-f01-193) — 10.21 REQ-F01-193 Journal Recovery operations at most once
- [REQ-F01-194](#req-f01-194) — 10.22 REQ-F01-194 Represent Recovery as a new active start
- [REQ-F01-195](#req-f01-195) — 10.23 REQ-F01-195 Keep Recovery authority separate from quality gates
- [REQ-F01-196](#req-f01-196) — 10.24 REQ-F01-196 Test Recovery failures and boundaries
- [REQ-F01-197](#req-f01-197) — 10.25 REQ-F01-197 Repair ADC predecessors for ordinary Issues
- [REQ-F01-198](#req-f01-198) — 10.26 REQ-F01-198 Separate historical and current integration scopes
- [REQ-F01-199](#req-f01-199) — 10.27 REQ-F01-199 Use direct predecessor pins and canonical Recovery
- [REQ-F01-200](#req-f01-200) — 10.28 REQ-F01-200 Preflight ADC scope before owner authorization
- [REQ-F01-201](#req-f01-201) — 10.29 REQ-F01-201 Enforce approved editable path scope
- [REQ-F01-202](#req-f01-202) — 10.30 REQ-F01-202 Re-establish predecessor receipts for a successor ADC
- [REQ-F01-203](#req-f01-203) — 10.31 REQ-F01-203 Record bounded implementation scope
- [REQ-OAC-001](#req-oac-001) — 11.1 REQ-OAC-001 Direct same-conversation approval
- [REQ-OAC-002](#req-oac-002) — 11.2 REQ-OAC-002 Operator-reported evidence boundary
- [REQ-OAC-003](#req-oac-003) — 11.3 REQ-OAC-003 Exact plan and live subject validation
- [REQ-OAC-004](#req-oac-004) — 11.4 REQ-OAC-004 Separate operation authority and versioned carriers
- [REQ-OAC-005](#req-oac-005) — 11.5 REQ-OAC-005 Single-use writes and recovery
- [REQ-OAC-006](#req-oac-006) — 11.6 REQ-OAC-006 Standard-host availability
- [REQ-OAC-007](#req-oac-007) — 11.7 REQ-OAC-007 Exact User Review rework decision
- [REQ-OAC-008](#req-oac-008) — 11.8 REQ-OAC-008 Legacy recovery compatibility
- [REQ-OAC-011](#req-oac-011) — 11.9 REQ-OAC-011 Exact Owner Recovery approval
- [REQ-OAC-012](#req-oac-012) — 11.10 REQ-OAC-012 Recovery authority remains limited
- [REQ-OAC-013](#req-oac-013) — 11.11 REQ-OAC-013 Chat-only approval records
- [REQ-OAC-014](#req-oac-014) — 11.12 REQ-OAC-014 One module for Git commands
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

The repository owns exactly 17 canonical Skills, shared standards and templates, ADC and Issue workflows, immutable verification and acceptance evidence, audit and user review, delivery gates, project/context readback, deterministic documentation validation, and host-specific packages. The current public CLI uses the `project`, `context`, `adc`, `issue`, `docs`, `work`, `pr`, `verification`, `acceptance`, `audit`, `user-review`, `delivery`, and `recovery` namespaces. A consumer project owns its source, `.agent/project.json`, Issue-specific artifacts, and verification commands.

The product does not own a service, database, daemon, GUI, project-template repository, source synchronization, automatic semantic document rewriting, stack-wide detectors, or existing-consumer migration.

<a id="normative-requirements"></a>
## 3 Normative requirements

<a id="req-wf-001"></a>
<a id="req-wf-001-workflow-phases"></a>
### 3.1 REQ-WF-001 Workflow phases

Single and child Issues use `requirements -> [specification] -> [design] -> ready -> execution -> verification -> user-review -> closed`. Specification is required when observable product behavior is being decided or changed; design is required when a material technical decision is being made. Each omitted phase has its own explicit reason. The only skip edges are `requirements -> design`, `specification -> ready`, and `requirements -> ready` (the last requires separate specification and design reasons).

The parent lifecycle is separate: `requirements -> ready -> execution -> integration -> user-review -> closed`. `closed` describes the actual closed GitHub Issue after an authorized merge. It is not a GitHub `phase:closed` label.

The native GitHub Issue relations are the source of Issue kind ([REQ-KIND-001](#req-kind-001)), and a `kind:*` label is optional ([REQ-KIND-002](#req-kind-002)). Each open Issue has at most one `phase:*` label and at most one `attention:*` label. An open Issue without a `phase:*` label is in `requirements` until P-ASES records its first transition ([REQ-KIND-003](#req-kind-003)). A new child Issue is created with `phase:requirements` and without a `kind:*` label.

Ordinary phase advancement is forward-only. A backward transition uses one of these append-only routes, and it does not rewrite earlier receipts:

- `issue phase-restart` returns from `execution` to `requirements`. A marker in the current approved ADC authorizes it ([REQ-F01-031](#req-f01-031) to [REQ-F01-035](#req-f01-035) and [REQ-F01-037](#req-f01-037)).
- `issue phase-epoch-rebaseline` starts a new execution epoch in `requirements` ([REQ-F01-071](#req-f01-071)).
- `issue phase-rework` returns from `verification` to `requirements` ([REQ-F01-172](#req-f01-172)).
- `issue verification-rework` returns from `verification` to `execution` ([REQ-F79-001](#req-f79-001)).
- A User Review decision `CHANGES_REQUESTED` returns from `user-review` to `execution`. A separately triaged scope change returns to `requirements` ([REQ-WF-009](#req-wf-009)).
- `recovery apply` re-enters the Phase that an exact owner decision names ([REQ-F01-192](#req-f01-192)).

The closed migration Issues #26 to #32 keep their own gate ([section 7](#p-ases-migration-bootstrap-gates)). The evidence gate for ordinary Issues does not apply to them.

An Issue is the authority for a work item. Repository-changing work begins from an owning Issue, one dedicated feature branch, its frozen work binding, and its current approved ADC. The ADC scopes the work; it does not replace product specifications, design, or independent tests. The approved ADC is the approval authority for the decisions recorded in it. A phase decision comment is only a technical receipt bound to that ADC generation, the actual Issue kind, frozen base/branch/worktree, branch commit, document bytes, and any independent skip reasons.

Each `ExecutionBinding` row contains nine fields, including `branch_ref`. The append-only history wrapper contains rows in that same format. A reader rejects an older row with eight fields. Only `work bind` converts it, and it uses the branch that the caller names. No command infers the branch.

At a specification, design, or ready boundary, the runtime adds a canonical phase decision comment to the Issue. An ADC with an implementation boundary table gives a `PASES_PHASE_DECISION_V3` record. Without the table, the record is V2 when an active phase generation exists, and V1 in other cases.

The payload binds the repository and Issue, verified kind and phase pair, approved ADC comment ID and digest (the receipt generation), branch ref and commit SHA, sorted document role/path/SHA-256 entries, and explicit skip reasons. The frozen execution binding must match the Issue, repository, ADC, dedicated branch, base, and worktree; current HEAD must descend from its frozen base. A new approved ADC generation appends a binding record without changing that frozen tuple.

The transition from `ready` to `execution` has no phase decision comment. `issue advance` rebuilds the ready proof at the current HEAD instead.

Each transition validates only the artifacts needed through that stage: specification validates its declared specification; design validates its declared design and the completed specification receipt/artifacts when specification was not skipped; ready validates the required prior receipt chain plus the declared specification/design/test-Oracle artifacts. A document digest is read from a regular file in the branch commit tree and checked against its bytes; uncommitted working-tree content is not evidence.

Before `ready`, the approved ADC must declare test impact; each requirement must resolve through `REQ`, `DES`, `ORA`, and `TST` links whose canonical targets exist in that same commit, contain the linked anchors, and match the ADC impact or an explicit unchanged decision; every linked executable test source must also exist in that commit. The test source may be an intentionally failing scaffold: `ready` verifies its committed identity and path, not a passing test result.

The test case and independent Oracle are fixed before `ready`; execution may implement or extend the source, and verification determines whether it passes. If the source file is absent at `ready`, the transition remains blocked. Changing a completed specification or design blocks dependent transitions until the work returns to requirements with a newly approved ADC generation. Missing, edited, stale, duplicate, non-canonical, or mismatched evidence blocks without changing Issue labels.

Every ordinary single/child phase-label transition verifies the actual Issue kind, approved ADC, and the Activation that its Gate Selection pins. Entering execution from ready also rebuilds and rereads the current ready receipt and frozen binding. Comment readback consists of two complete direct/list/direct snapshots with exact Issue, HTML, and API URLs; label writes are read back against the complete intended label set, and an ambiguous race fails closed.

Requirements, specifications, design, code/tests, and status/evidence have distinct owners and must agree in the final result. A material decision change updates its owning documents and dependent implementation before work proceeds. One document owns each durable rule; other documents link to it instead of copying policy.

Every new durable work item records explicit specification, design, testing, and status decisions in the approved ADC's `## Artifact impact` section. Create/update decisions name paths under the corresponding `docs/specs/`, `docs/design/`, or `docs/testing/` tree; unchanged or not-applicable decisions include a reason. A reason for skipping a specification or design phase must agree with the matching approved ADC decision. Feature work uses the `work` namespace's exact-base, branch, bind, and recover operations after the owning Issue and approved ADC are validated.

The frozen execution identity is the Issue, repository, ADC generation, base ref/SHA, dedicated branch ref, worktree, and initial HEAD. Phase-bound specification and test artifacts are authored on this bound branch before their phase receipts are published.

<a id="req-wf-002"></a>
<a id="req-wf-002-host-managed-implementation-workspaces"></a>
### 3.2 REQ-WF-002 Host-managed implementation workspaces

Publishing, reviewing, or approving the current Agent Development Contract (ADC) does not allocate a workspace. Execution of the approved ADC is the trigger. The normal user request remains “Implement this Contract”; the Skill reads the Schema 2 `workspace.isolation` policy before edits and lets the active host establish or reuse isolation. The Skill and the host apply this policy. The runtime checks only its type.

Before phase-bound artifact work or implementation, `context show` reads the current approved ADC and existing binding; `work base` resolves an exact base; `work branch` and `work bind` establish the frozen execution identity, including the dedicated Issue branch. Existing bindings are reused only when their Issue, repository, ADC generation, base, branch, worktree, and HEAD ancestry invariants still match. An explicitly reapproved ADC generation is appended to the binding history while retaining the original base, branch, worktree, and initial HEAD.

`work recover` checks an existing binding against the repository, Issue, ADC, worktree, branch, and HEAD. It requires a clean worktree. It does not check the pull request. It reports `BLOCKED` when the remote base moved. It switches no branch, creates no worktree, creates no missing binding, and changes nothing on GitHub.

`work adoption-plan`, `work adoption-apply`, and `work adoption-refresh` served only Issue #63 of `puchinya/ai-agent-workflow`. They require that Issue to be open. It is closed, so they always stop. Their records stay readable, and no new operation can use them.

- Before host isolation, resolve the selected same-repository base ref and its full SHA. For an already-bound execution, reuse its frozen `base_ref` and `base_sha`.
- Continue a valid binding in its existing workspace. Do not select the base again.
- When the local binding file is missing on an existing open PR continuation, `work recover` cannot restore it. Search existing worktrees and immutable artifacts read-only. Unless the original frozen tuple can be independently authenticated and a supported append-only path can preserve it, stop. The Skill then reports `BLOCKED_BINDING_PROVENANCE_MISSING`; the runtime returns only the reason. Do not infer the original base, branch, worktree, or initial HEAD from current GitHub refs.
- Native isolation is available only when the active host surface can create or reuse a workspace whose initial `HEAD` is exactly the selected base SHA. A host worktree feature alone does not satisfy this requirement. Verify the initial HEAD before `work bind`.
- `auto` prefers exact-base native isolation when available. Otherwise it uses the existing current-checkout branch flow with the same `base_ref` and expected SHA.
- `required` stops before edits when host-managed isolation at the exact selected base cannot be established.
- `disabled` does not request a new worktree and does not force a session already in a worktree back to the main checkout.

Codex uses its current surface's managed worktree or task-fork capability when exposed and selects the approved starting ref when supported; the resulting HEAD must equal the selected SHA. Claude Code reuses a valid worktree or enters one through native `EnterWorktree` only when it can preserve the exact selected base. For unsupported stacked/non-default bases, and any other unverified exact-base capability, `auto` falls back and `required` blocks. Do not create a wrong-base workspace and repair it by switching, resetting, merging, or rebasing.

The runtime never invokes another coding-agent binary or runs raw automatic `git worktree add`; it does not manage host permissions, placement, resume, or cleanup and cannot prove session provenance.

Issue/PR identity remains the user's routing key. One implementation writer owns an execution, and ordinary follow-up answers or corrections reuse the same binding and workspace. A new approved ADC stops the work until `work bind` adds its row. This version does not add global task discovery, a database, daemon, Issue DAG scheduler, or parallelism setting.

`.worktreeinclude` may contain explicit project-owned patterns for local ignored files needed in host-created worktrees. The workflow never creates that file, infers secrets, or copies ignored files without an explicit pattern. Independent Review is performed by a dedicated host-native subagent; the host owns its spawn, isolation, join, cancellation, and provenance. The implementation execution cannot substitute its own second prompt, a human fallback, or User Review.

When Claude Code uses its default in-repository `.claude/worktrees/` location, the consumer project owns ignoring that path in its root `.gitignore`. Custom in-repository locations require an ignore rule for their actual relative path; external locations need no rule for those files. The workflow documents this expectation but neither mutates ignore files nor performs generic ignore-path preflight/availability checks.

P-ASES exposes no public milestone command. Skills must not infer or mutate milestones through a hidden or retired CLI route.

<a id="req-wf-003"></a>
<a id="req-wf-003-authorization-continuity-and-implementation-handoff"></a>
### 3.3 REQ-WF-003 Authorization continuity and implementation handoff

The approval of an ADC also covers the routine work up to User Review: commits, normal pushes, the pull request, the phase changes, the evidence records, and the reading of checks. Skills do not ask again for these operations. The host can still show a security prompt.

That approval does not cover material scope or architecture changes, contract supersession, an ambiguous or conflicting owning Issue/base, force-push or branch deletion, merge, tag/release creation, publication outside the review PR workflow, credential or permission escalation, mutation of an unrelated Issue/PR, or an explicit user request to stop before PR creation. A conflict requiring one of these decisions blocks only the dependent work. One approval does not give another approval. [REQ-APR-003](runtime-spec.md#req-apr-003) defines the one combined approval of User Review and merge.

The current handoff is owned by `verification`, `acceptance`, `audit`, `pr`, `delivery`, and `user-review` routes as appropriate to the artifact. Evidence is bound to exact subjects and read back before acceptance. User Review is a separate recorded gate. The implementation context does not author independent-review evidence. The workflow does not claim that runtime context-ID inequality proves host provenance, and it does not merge or release automatically.

<a id="req-wf-004"></a>
<a id="req-wf-004-skills"></a>
### 3.4 REQ-WF-004 Skills

Canonical Skill source is `workflow/skills/`. It contains exactly these 17 task areas:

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
13. `self-review`
14. `user-review`
15. `integration-validation`
16. `delivery-control`
17. `work-checkpoint`

Each Skill MUST have concise YAML frontmatter with `name` and `description`. Detailed shared policy belongs in standards or referenced resources. A Skill MUST state its trigger, expected inputs, ordered procedure, output, uncertainty behavior, and supporting resources where relevant. Skill copies in `dist/**` are generated.

Skills route work through the public namespaces above. ADC Skills preserve exact approved bytes and verify named-comment readback; Issue Skills validate dependencies and parent integration; work Skills freeze base and binding identity; verification and acceptance Skills bind results to declared subjects; delivery Skills re-read all required gates; user-review records the separate user decision. Mutations require the authority defined by the approved ADC and remain limited to the named repository and Issue/PR.

The host orchestrates one ordered lifecycle through the Skills and host adapters; P-ASES CLI commands remain individual state mutations and readbacks and do not introduce a persistent second phase state machine. `delivery run` calls the individual commands from the Plan to Readiness in order. It keeps no state, and it stops where the host, a reviewer, or the owner must act.

For an ordinary single/child Issue, the host completes an optional phase restart, verifies the exact frozen Binding, establishes Specification/Design/Test Oracle decisions and ordinary receipts, enters `ready`, then `execution`. After implementation at the current PR HEAD, current Verification, Acceptance, Self-Audit, and a host-native Independent Review must pass before `issue advance ... verification`; only then may Review Readiness pass and automatically start User Review.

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

The self-audit gives a result and evidence for each requirement and each checklist item of the current ADC. Every item must be `PASS` for Readiness, and an item that was not checked is not `PASS`. Verification contains the commands of the Verification Plan and the Required Checks. Acceptance is a separate result for the same Verification. Each record is valid only for its exact HEAD, ADC, and plan. A result in one record does not replace another record.

Independent PR review is a separate artifact bound to the same exact HEAD, approved contract, complete source diff, contract review units, and checklist. A dedicated host-native subagent is mandatory, and the host must spawn it, join it, and obtain its actual review result. The first review starts in a context apart from the implementation, and the same subagent reviews every later HEAD ([REQ-GRD-008](runtime-spec.md#req-grd-008)). Unavailable host identifiers do not mean the review was skipped.

The child itself reads the exact subject, approved ADC/Contract, checklist, full diff, and test evidence, then authors the raw result and findings. `PASES_INDEPENDENT_REVIEW_CONTEXT_V2` maps `context_id` to the child's reviewer context ID and includes one evidence-backed `review_units` result for every ADC requirement ID and Reviewer Checklist ID returned by the current subject. Each unit has `item_id`, `status` (`PASS` or `FAIL`), and nonempty `evidence_refs`; the set must exactly match the current required IDs.

Finding rows include `blocks_readiness`, which may be true only for a severity C finding. The `provenance` string may contain compact canonical JSON with `spawn_session_id`, `reviewer_id`, and `implementation_binding_id`; absent values are represented as null or omitted, and an empty provenance string means all three are unavailable. If present, `implementation_binding_id` must match the current binding.

The runtime stores `PASES_INDEPENDENT_REVIEW_V3` with the child-authored review units, typed C blocking choices, each available host identifier, and explicit confidence: `HIGH` when all three IDs are available and valid, otherwise `LIMITED`. Missing identifiers alone never block an otherwise valid review or Readiness. V1/V2 persisted review readers and bytes remain available for historical inspection, but those schemas lack checklist coverage and cannot satisfy current Readiness.

A known implementation-context identity, available mismatching binding, malformed identity, stale subject, incomplete review-unit set, invalid child result, or non-PASS unit blocks. The parent preserves the child's raw result and MUST NOT edit its findings, verdict, context ID, review units, or provenance. The runtime checks the digest that the child reported and the result on the pull request ([REQ-RVO-002](runtime-spec.md#req-rvo-002)).

Context IDs and caller-provided host IDs are not cryptographic proof of host authenticity; the host owns child lifecycle and reports which identifiers it could verify.

The implementation session cannot author a substitute review, invoke another coding-agent executable through the P-ASES CLI, use a second prompt to the implementation agent, or replace an unavailable native subagent with a human or User Review. No child result, failed/unknown spawn or join, implementation-context result, stale subject, malformed artifact, available mismatching binding, incomplete or failed review unit, A/B finding, reviewer-designated unresolved blocking C finding, or non-PASS verdict blocks Readiness and User Review.

An unresolved D (optional improvement) never blocks Readiness by its severity, including unreachable unrequired cleanup, but it is recorded only with the reason that [REQ-GRD-007](runtime-spec.md#req-grd-007) requires; to assert an actual ADC violation, classify it as A with reachable-path and contract evidence. Missing `spawn_session_id`, `reviewer_id`, or `implementation_binding_id` by itself does not block when the host did obtain and join a child's valid exact-subject result; the record and Readiness output must show `LIMITED` provenance confidence and identify missing values.

A complete matching identity set is `HIGH`. Fixes require a new PR HEAD, which the same child reviews ([REQ-GRD-008](runtime-spec.md#req-grd-008)); do not retry without progress on the same HEAD. Do not add a runtime spawn API or claim host provenance from caller-provided context IDs. Existing `PASES_INDEPENDENT_REVIEW_V1` and V2 bytes and readers remain unchanged; current Readiness requires V3 coverage.

After a child review PASS, the host reads current Phase, Binding, Verification, Acceptance, Self-Audit, and Required CI for that exact subject. Only when all required evidence is current and PASS does it run `issue advance ... verification`, then `delivery readiness`. A PASS automatically starts `user-review start` without asking the user for an extra confirmation to begin the session. This automation starts the gate only; it does not decide or record approval. Every finding that the work can fix is fixed during `execution`, and the same child reviews the new HEAD.

Once the Issue enters `verification`, code changes are not sent backward through an implicit phase edge; a required change may use the dedicated `issue verification-rework` operation only before any User Review session starts. It requires a current approved ADC, frozen Binding, exact non-draft open PR/HEAD, committed Phase receipt, and an unresolved exact-HEAD category-A Independent Review V3 finding or an actual failed mandatory Verification result.

The append-only Intent/Applied journal permits one label replacement from `verification` to `execution` and is capped at three corrections per ADC generation. GitHub write ambiguity is handled by readback without a blind second PUT, and subsequent `execution → verification` requires a new descendant commit. All new-HEAD evidence is collected again. Otherwise, or after User Review starts, the path remains `BLOCKED_PHASE_REWORK_DECISION_REQUIRED`.

<a id="req-wf-006"></a>
<a id="req-wf-006-observable-behavior"></a>
## 4 REQ-WF-006 Observable behavior

The portable workflow routes agents from an owning Issue to its active phase, affected components, applicable application profiles, explicit document impact decisions and linked specification/design/status owners, relevant symbols and tests, and current diff. It does not require reading every standard or generated project summary by default. Skills describe when to load additional standards; they do not duplicate full policy text.

The project profile gives the Required Checks, the Activation Issue, and the review mode. `project status` shows the branch prefix. The runtime checks only the types of `components`, `hooks`, `milestones`, and `workspace`, and does not use their values. Application type, stack, target, and runtime host are independent concepts. Application type is never inferred from repository contents, stack, target, or host.

<a id="req-wf-007"></a>
<a id="req-wf-007-error-and-boundary-behavior"></a>
## 5 REQ-WF-007 Error and boundary behavior

| Condition | Required behavior |
|---|---|
| No owning Issue or no decision-complete contract | Stop repository-changing work and establish the missing Issue artifact first. |
| Material requirement conflict | Report the exact conflict and continue only with independent valid work. |
| Newly discovered category-C requirement | Record it for explicit triage; do not silently treat it as implementer failure or rewrite the approved scope. |
| Unavailable platform, tool, credential, or CI result | Record it as unverified and identify the concrete blocker. |
| Authorized implementation has no review PR | Continue with `pr ensure` without a second conversational approval. |
| `pr ensure` fails | Report the reason. Run the same command again after the correction. It uses an existing pull request. |
| Required Checks are pending | Report that the delivery waits for the checks. Do not report that the work is complete. |
| Submitted self-review without matching evidence | Treat it as a claim to check, never as proof. |

<a id="req-wf-008"></a>
<a id="req-wf-008-security-and-privacy"></a>
## 6 REQ-WF-008 Security and privacy

The workflow never prints or stores credentials in contract payloads, logs, Skills, generated packages, or PR evidence. Network-backed operations fail closed on uncertain ownership, identity, authorization, or state.

**Public Issue/PR participation and control-input trust boundary.** Public visibility and the ability to comment do not grant P-ASES control authority. Before any Issue/PR comment is consumed as an ADC pointer or publication marker, typed control/evidence record, phase/review instruction, or actionable/blocking User Review feedback, the reader MUST verify the actual GitHub actor and that actor's current repository permissions. Eligible technical-record publishers are the repository Owner and humans with verified repository permission `write`, `maintain`, or `admin`.

A GitHub App is eligible only if an explicit repository policy authorizes its verified App ID, installation scope, and required permissions; arbitrary Bots are not eligible. `read`, `triage`, `none`, external users, unallowlisted Apps, and unknown actors have no P-ASES control authority. `author_association`, names mentioned in comment bodies, cryptographic digests, and comment formatting are not authorization evidence.

Comments by *verified nonparticipants* remain publicly visible but MUST be excluded from workflow-control and blocking-feedback inputs, even when their content impersonates a valid or malformed `PASES_*` carrier, an ADC pointer, an Owner approval, or a User Review decision. Such comments MUST NOT select or invalidate the approved ADC, change or block Phase/Readiness, trigger attention, force a review transition, or hold User Review pending as required feedback. When a trusted publisher issues a malformed/contradictory control record, continue to fail closed rather than silently discard it.

When actor identity/permission verification is unavailable or ambiguous, the dependent gate must fail closed without accepting that comment as authoritative or writing a state change. Technical publication permission never substitutes for an exact Owner-only approval, authenticated User Review decision, PR merge authorization, or native GitHub permission checks. Existing immutable historical evidence is preserved; new policy checks are applied to new control intake and current gate evaluation without rewriting older evidence.

<a id="p-ases-migration-bootstrap-gates"></a>
## 7 P-ASES migration Bootstrap gates

The closed migration cohort is parent Issue #26 and child Issues #27 to #32 of `puchinya/ai-agent-workflow`. Repository identity is compared case-insensitively. Only these Issues use the gate `bootstrap-legacy-v1`. No label, Issue text, caller flag, or agent decision can add another Issue or repository. All seven Issues are closed. Their records stay readable, and no new operation uses this gate.

Every other Issue selects its gate as [REQ-WF-010](#req-wf-010) defines. When no Activation covers the Issue, the result is `UNDETERMINED`. The runtime never falls back to another gate and never migrates an older Issue automatically.

`BOOTSTRAP_TECHNICAL_READY` and `BOOTSTRAP_BLOCKED` are results of this cohort only. Technical readiness does not claim that a review occurred or passed. It does not give merge permission and does not change an Issue phase. The older result `BOOTSTRAP_REVIEW_READY` keeps its original meaning and is never promoted.

<a id="p-ases-human-review-and-final-delivery"></a>
## 8 P-ASES human review and final delivery

<a id="req-wf-009"></a>
<a id="req-wf-009-exact-subject-user-review"></a>
### 8.1 REQ-WF-009 Exact-subject User Review

For ordinary single/child Issues, new Review Readiness PASS may be produced only while the Issue is `phase:verification`. During `phase:user-review`, Readiness may be recomputed only when the immutable session for the exact same subject and Readiness SHA already exists; other phases cannot produce PASS. The current GitHub Issue's native relations are the authority for Issue kind ([REQ-KIND-001](#req-kind-001)). `user-review start`, `sync`, and `status` use that value when `--kind` is omitted; an explicit `--kind` is only an assertion and must match.

The relations of the Issue decide its kind, and a `kind:*` label is optional. A contradicting, unknown, or duplicate `kind:*` label fails closed ([REQ-KIND-002](#req-kind-002)). Before Readiness PASS or the first User Review session/snapshot/result write, the runtime reads the kind, one valid `phase:*`, and zero `attention:*` labels. An attention state observed at a gate blocks Readiness PASS and any subsequent User Review evidence writes; malformed or multiple attention labels also fail closed. If attention appears after session creation, retain that immutable session but stop before writing a snapshot/result or changing labels.

Clearing attention remains the responsibility of the existing attention workflow. `user-review start` validates the exact kind, phase, attention state, exact subject, Readiness PASS, and allowed phase transition before writing a session or feedback snapshot: `phase:verification` may create one session, while `phase:user-review` may only resume its matching existing session. A `sync` with an existing session in `phase:verification` recovers an interruption after session creation but before the Phase update, preserves `started_at`, and completes the normal `issue advance` readback.

The phase transition re-reads the complete kind/phase/attention state immediately before its label update. If the write response is lost, exact Issue-label readback determines whether it applied; a confirmed transition is not written a second time. Missing, malformed, or unrelated sessions are never overwritten. `PENDING` is the normal waiting result and retains exit code 2; the host reports `WAITING_USER_REVIEW_DECISION` only after it reads back the immutable session, feedback snapshot, and `phase:user-review`.

Every finding that the work can fix is fixed in `execution`, and the same child reviews the new HEAD. After entering `verification`, code changes have no automatic backward Phase edge: the exact-HEAD `issue verification-rework` command is the only bounded pre-User-Review correction path; if its evidence/subject is unavailable it returns `BLOCKED_PHASE_REWORK_DECISION_REQUIRED`. The generic `issue advance` does not directly allow this edge.

Final human User Review begins only after Review Readiness is PASS for the same repository, Issue, PR, approved ADC digest, exact PR HEAD, and Readiness digest. After all current gates pass, the host automatically starts `user-review start`; no extra confirmation is needed to start, while the final explicit user decision remains required. An immutable session start time is created for that exact subject; a prior approval or change request cannot satisfy a newly started session.

The runtime reads every page of Issue comments, PR conversation comments, formal PR reviews, and inline diff comments. It records numeric actor identity and type, object ID, creation/update times, body digest, formal review state, target commit, permalink, and deletion/resolution observations. Snapshot history is immutable so removed or edited feedback makes earlier approval evidence stale.

The Owner-selected User Review method may be a code review performed by ChatGPT. That review is the selected method and must not be duplicated by demanding another code review; it does not itself create the formal exact-subject User Review approval record. User Review remains incomplete until the current session's final explicit approval is recorded. This is separate from the mandatory Independent Review performed by the host-native subagent.

Only a current human identity can decide User Review. A formal GitHub APPROVED review is valid only when authored by an eligible reviewer on the exact current HEAD; a PR author cannot approve their own PR. In `solo_owner` mode, an ordinary Issue uses the carrier `PASES_USER_REVIEW_DECISION_V4` with `operator_reported_cli_v1` ([REQ-OAC-004](#req-oac-004)). V1, V2, and V3 records stay readable and keep their meaning. No current command writes a V3 record for an ordinary Issue.

The carrier binds the exact repository, Issue, PR, HEAD, Readiness, ADC, session, prior complete feedback digest, plan and approval-scope digest. It records the report of the operator. It is not a signed chat-host event or an independent relay. The approval follows [REQ-OAC-001](#req-oac-001). A JSON file, a CLI flag, or a manual GitHub UI comment is not an approval.

Carrier detection uses the actual carrier structure (the HTML comment prefix for owner decisions and the top-level JSON `schema` for User Review decisions); prose that mentions schema names is not a record, while unknown or malformed carrier-shaped records block. The typed carrier enters the existing full feedback/thread evaluator after complete direct/list/direct checks and owner/URL/session verification. Final Delivery re-reads the complete carrier chain and snapshot. Formal self-approval, generic comments, vague continuation, assistant text, stale subjects and replay never approve.

For this carrier, the verifier accepts a validated `UserReviewSession` object, not a caller-supplied session digest alone. It verifies the full Issue comment history with complete pagination and direct/list/direct reads of every carrier record. The first carrier in the `(repository, issue, PR, owner ID)` chain has `predecessor_comment_id: null`; each later carrier must point to the immediately preceding valid carrier comment ID, with strictly increasing comment IDs.

In one session, a later approval is valid only as an authorized reconfirmation ([REQ-URR-001](runtime-spec.md#req-urr-001)). It must be a V4 carrier that directly follows the earlier V2, V3, or V4 approval, with a new feedback digest, plan digest, and approval scope. One V5 `CHANGES_REQUESTED` carrier can directly follow an approval of the same session. The repository, Issue, PR, owner, Readiness, ADC, and PR HEAD fields must be identical in all these carriers. A V5 carrier is never an approval.

Other repeated decisions, mismatched subjects, and orphaned, skipped, missing, edited, deleted, duplicated, or replayed links fail closed. The `created_at` of the current approval must be strictly later than `session.started_at`, and `updated_at` must equal `created_at`.

The complete-history reader returns no approval when a valid history has no carrier for the current session. The typed evaluator returns `PENDING` only when the current session, Readiness, PR HEAD, owner/author/verifier identities, feedback surfaces, and thread state all pass; otherwise it remains `BLOCKED`. A V5 for the current session is never an approval. Approval writers, owner-decision resume, and Final Delivery still require one exact current-session V1–V4 approval.

For every listed and direct-read carrier, the verifier MUST validate the GitHub comment's actual `url`, `issue_url`, and `html_url` against the configured API/web hosts, exact repository, Issue number, and comment ID. It MUST also compare these fields across direct/list/direct reads. A body-declared repository or Issue, or agreement among copies that all point to a different Issue/repository, MUST NOT satisfy origin verification.

The evaluator seam is `evaluate_user_review(session, readiness, current_pr_head_sha40, snapshot, *, review_mode, pr_author_user_id, repository_owner_user_id, authenticated_verifier_user_id, allowed_human_user_ids, relay_approval, all_feedback_surfaces_read, ...)`. The dedicated read-only GitHub client obtains `authenticated_verifier_user_id` from `GET /user`; this identifies the principal that performed the reads and may differ from the owner. Its read route must be separately scoped from broker writes, and that separation must be positively verified; if not, User Review fails closed.

The verifier grants no approval authority and is never compared to the carrier owner. `repository_owner_user_id` is the trusted owner ID. It is passed explicitly and is not inferred from `authenticated_verifier_user_id` or the relay credential. The production repository `puchinya/ai-agent-workflow` keeps its pinned repository ID and owner ID. A consumer repository uses its verified GitHub metadata and its selected Activation ([REQ-E2E-001](#req-e2e-001)).

Before evaluation, the client must validate the repository ID and exact `full_name` against the fresh `GET /repos/{owner}/{repo}` response, including `owner.type=User` and `owner.id == repository_owner_user_id`. Missing or changed repository metadata, a non-User repository owner, or any mismatch fails closed; the runtime must not dynamically adopt a changed owner of the production repository.

The current PR author ID comes from the fresh pull request's `user.id` and must equal `repository_owner_user_id`; the carrier's `owner_id` and GitHub comment actor ID must also equal it. `allowed_human_user_ids` comes from approved repository review policy, not from `/user` or the relay credential. A formal approval by the PR author is always rejected in `solo_owner`, even when that author is allowlisted; only the verified typed carrier can provide that approval.

The evaluator consumes the exact `UserReviewSession`, complete `FeedbackSnapshot`, resolved-thread set, and the verifier's typed `UserReviewRelayApproval`. The verified carrier remains `user-review-relay` evidence and is never converted into a formal `pr-review`, host-attested `chat`, or generic Issue-comment approval.

In the feedback snapshot, the carrier's exact Issue-comment row is matched by comment ID and body digest and excluded from generic question handling only after successful carrier verification; other later feedback, deletion tombstones, incomplete feedback surfaces, or unresolved threads still block or supersede it.

The selected relay approval is persisted in the User Review result as typed evidence containing the carrier comment ID, canonical body SHA-256, stable owner ID, creation time, session SHA-256, predecessor comment ID, and delegated evidence channel. The result record binds that evidence to the full feedback snapshot SHA-256 and exact User Review subject. A new `PASES_USER_REVIEW_RESULT_V2` result schema carries this field; existing V1 records remain immutable and cannot prove a relay approval.

Both `sync` and Final Delivery re-fetch and verify the full carrier chain and feedback snapshot, then re-run the evaluator and require the same selected evidence and result. A direct/list/direct disagreement, incomplete page, or changed/deleted record blocks both paths.

A PR conversation or inline comment requests in-scope changes only when its entire body has exactly these two lines:

```text
P-ASES-DECISION: CHANGES_REQUESTED
P-ASES-HEAD: <current full SHA-40>
```

The authenticated current human must have authored the comment; an inline comment's `commit_id` must equal the named SHA. Quoted, extended, malformed, stale-head, bot, unauthorized, and natural-language comments do not trigger the execution transition. Other comments remain questions. Changes requested on the current scope return the same Issue and PR to execution; a separately triaged scope change returns to requirements.

Questions and review feedback from verified workflow participants, applicable native GitHub review requirements, unresolved authorized-participant threads, stale HEAD/ADC/Readiness, and incomplete API reads remain blockers; comments and threads from verified nonparticipants are nonblocking P-ASES feedback. Native GitHub merge restrictions are still enforced separately.

Child User Review snapshot discovery accepts only `<64 lowercase hex>.json` filenames, verifies that the filename digest equals the parsed snapshot digest, and rejects unexpected files. `session.json` and `*.result.json` are not feedback snapshots.

<a id="req-wf-010"></a>
<a id="req-wf-010-parent-integration-and-final-delivery"></a>
### 8.2 REQ-WF-010 Parent Integration and Final Delivery

Parent Integration uses the declared native child Issue set and dependency DAG. It reads every child Issue, native blocker edge, merged PR, standalone child-closing line, actual merge commit, merge timestamp, and final-main ancestry from GitHub. Each dependency must have merged no later than its dependent child. The child set, dependency graph, current main SHA, parent ADC, and typed Integration Verification/Acceptance records form one immutable subject.

Note: the current runtime implements Integration and parent User Review only for the closed Issue #26, so another parent Issue cannot complete yet; [#146](https://github.com/puchinya/ai-agent-workflow/issues/146) decides the correction.

`delivery parent`, `delivery parent-evidence`, and `delivery parent-migrate-labels` served only parent Issue #26 of `puchinya/ai-agent-workflow`. They require that Issue to be open. It is closed, so they stop. Its records stay readable, and no new operation uses them.

These rules apply when the runtime reads the `PASES_PARENT_GATE_EVIDENCE_COMMENT_V2` records of that Issue:

- The GitHub Actions run, job, step, and Check Run API records are the proof. An Issue comment is only a pointer. Execution proof stays outside the commit whose SHA it names.
- The reader fetches the exact run ID and attempt that the record names, and reconstructs the evidence. A later run or attempt does not replace it.
- The reader compares the comment in a direct, list, direct sequence. An edit, a deletion, a duplicate, a wrong author, or a wrong subject blocks.
- A PASS that a person wrote, a local PASS, or a digest without this reconstruction is not evidence. An unavailable API record blocks, without a fallback to comments or cached data.
- The recorded identifier `16-skills-package` belongs to this evidence and does not change.

Parent approval does not close or activate the parent, and it does not authorize a merge or a release.

Final Delivery keeps human User Review, mode-specific GitHub review evidence, exact-HEAD Required Check evidence, explicit merge authorization ([REQ-APR-003](runtime-spec.md#req-apr-003)), merge readback, Issue closure, and parent activation as separate gates. External-reviewer mode keeps its existing formal-review/legacy branch-protection behavior. Solo-owner mode does not inspect branch protection or Rulesets; GitHub enforces native branch and merge constraints when merge is requested. A Final Delivery result never performs a merge, release, Issue close, or parent activation.

`delivery finalize` never merges. For a pull request with `Closes #N`, it only reads what GitHub confirms after the authorized merge. For a merged pull request with one `Refs #N`, it can close that Issue one time. This rule applies to every ordinary Issue number.

[REQ-F01-207](#req-f01-207) defines the conditions of this close, the Issues that it excludes, and its results. The command writes one durable close intent before one close request. After an ambiguous response it only reads, and it never repeats the request.

Gate selection is recorded immutably when work starts and remains fixed if the PR HEAD changes or a check becomes blocked. An Issue outside the closed migration cohort #26 to #32 selects `p-ases-v1` from the verified consumer Activation history of its repository. An Issue with a valid `PASES_GATE_SELECTION_V1` record keeps the exact Activation that the record names. Another Issue uses the newest verified Activation that became effective before the creation of the Issue. Without one, no gate is selected.

`PASES_ACTIVATION_V1`, `PASES_ACTIVATION_APPROVAL_V1`, and `PASES_INTEGRATION_EVIDENCE_V1` are records of the migration parent #26. Their reader stays available for history. They do not select a gate for an Issue, and no new operation uses them.

When migrating a legacy Issue-body ADC pointer to the append-only journal, retain the original `## Agent Development Contract` pointer block unchanged. The first journal record names the old pointer Comment ID as its predecessor (or `none` if there was no old pointer). Do not remove or edit that anchor unless a separately approved migration format records its exact prior bytes and predecessor.

The approved ADC of the Activation Issue and its append-only approval and record comments authorize only later-created non-PR Issues in the same repository. New Gate Selections carry the exact Activation record identity; successor policy keeps prior selections pinned.

<a id="consumer-activation-workflow-contract"></a>
## 9 Consumer Activation workflow contract

<a id="req-f01-001"></a>
<a id="req-f01-001-repository-boundary"></a>
### 9.1 REQ-F01-001 Repository boundary

Migration issue numbers, child sets, branch pairs, and parent evidence MUST NOT supply authority in another repository.

<a id="req-f01-003"></a>
<a id="req-f01-003-append-only-approval-and-activation-history"></a>
### 9.2 REQ-F01-003 Append-only approval and Activation history

Consumer approval and Activation history are append-only comments. A record identifies the exact approved ADC, canonical Activation profile digest, setup PR merge and verified `merged_at`, admin, predecessor, and the exact trusted Required Check Run IDs with their name, App ID, head SHA, status, conclusion, and timestamps. For each required check, issuance selects the latest matching run created no later than `merged_at`, ordered by `(created_at, Check Run ID)` to resolve timestamp ties deterministically. The selected run must be completed successfully with `completed_at <= merged_at`.

A failed or pending latest run at merge blocks Activation even if a later rerun succeeds; only a qualifying pre-merge run ID may be pinned. For a V1 record, verified PR `merged_at`, rather than the later comment publication time, is the effective Activation time. [REQ-F01-011](#req-f01-011) defines the time for V2 and V3. Historical reads fetch each recorded Check Run by ID and compare its pinned evidence and merge-time bound; later reruns do not replace the issuance-time evidence.

<a id="req-f01-005"></a>
<a id="req-f01-005-eligibility-by-activation-time"></a>
### 9.3 REQ-F01-005 Eligibility by Activation time

New P-ASES work is eligible only for same-repository non-PR Issues created strictly after the effective time of the Activation ([REQ-F01-003](#req-f01-003) and [REQ-F01-011](#req-f01-011)). For a successor chain, choose the latest Activation whose effective time precedes the Issue creation time. Re-running gate-policy for an Issue with an existing valid Gate Selection reuses that exact historical Activation record and selection. Pre-Activation Issues remain untouched.

<a id="req-f01-007"></a>
<a id="req-f01-007-successor-activation"></a>
### 9.4 REQ-F01-007 Successor Activation

Policy or locator changes require a new setup PR and merge, append a successor Activation, and preserve prior records and selections. The successor governs only Issues created after its effective time ([REQ-F01-011](#req-f01-011)).

<a id="req-f01-008"></a>
<a id="req-f01-008-verified-v2-activation-policy"></a>
### 9.5 REQ-F01-008 Verified V2 Activation policy

The public Consumer Activation setup action MUST orchestrate discovery, safe setup-branch preparation, exact policy planning, any required owner decision and isolated device-auth Admin continuation, effective-policy verification, setup-PR creation, and post-merge V2 recording as one resumable transaction. Live Admin and Activation V2 operations MUST run only from an owner-controlled local interactive host (local Codex, local Claude Code, or owner-controlled local VM), pass the shared host-control guard, and use `isolated-gh-device`.

Cloud, hosted, CI, remote, noninteractive, and unconfirmed contexts MUST block before live writes. The guard is an operational trust check, not cryptographic host attestation. The command MUST NOT require the user to run an unrelated manual Ruleset preparation flow before Activation. Before a V2 setup PR exists, the committed setup-branch profile bytes and exact HEAD MUST be bound to the canonical policy plan. The PR marker and V2 record MUST bind the verified setup branch, Ruleset ID, applied-record ID, and effective-policy digest.

If current policy differs from an existing immutable setup PR proposal, the runtime MUST prepare a new exact setup generation and plan; it MUST NOT rewrite the old proposal or mark its old policy evidence as current. This rule applies to an open setup PR. [REQ-F01-208](#req-f01-208) applies to a merged one. Before recording V2, the runtime MUST verify the default branch's active effective protection and complete trusted Required Check `(context, App ID)` set, and repeat the readback immediately before publication.

It MUST read the branch, effective rules, Ruleset details, and legacy branch-protection endpoint; an HTTP 403 or partial response is `UNAVAILABLE`, never evidence that protection is absent. The Activation result MUST include a complete mode-specific required-setting inventory ([REQ-F01-209](#req-f01-209)). In `external_reviewer`, V1 does not require the solo-owner managed Ruleset, so its inventory reports that setting as `UNSUPPORTED` without treating it as unmet. It MUST NOT claim `ACTIVE` while a mode-required setting is unmet.

<a id="req-f01-009"></a>
<a id="req-f01-009-approved-ruleset-management"></a>
### 9.6 REQ-F01-009 Approved Ruleset management

Ruleset planning, ownership verification, effective-policy verification, and Ruleset writes MUST be owned by Consumer Activation. Ruleset writes MUST use the existing canonical plan and only the uniquely owned repository Ruleset named `P-ASES Final Delivery (managed)`.

In `solo_owner`, the plan MUST bind repository and owner IDs, the Activation Issue number, default branch and current effective policy, exact committed setup-branch profile bytes/HEAD, ADC generation and Activation predecessor, trusted checks, existing managed Ruleset identity/digest and applied-record predecessor, desired payload, and open-PR impact. The setup PR MUST NOT be created until that policy is `VERIFIED`, unless the owner explicitly chose to skip the Ruleset ([REQ-E2E-001](#req-e2e-001)). If a write is required, one fresh `RULESET_PLAN_APPLY` chat-confirmed V3 owner decision MUST bind the exact blocker-free plan SHA and displayed approval scope.

The owner action also appends and owner-authenticates the exact two-line approval on the Activation Issue through `gh`; the implementation agent does not self-authorize. The apply command receives the IDs of both comments ([REQ-F01-205](#req-f01-205)). Apply uses the isolated Admin browser-device client and existing durable intent, single POST/PUT, readback, and ownership-record path. An exact match is a zero-write `NOOP` and does not require a write approval. After interruption it may recover only the uniquely matching expected Ruleset and verified effective policy, then append or reuse the exact applied record without another write.

The Admin commands and the Ruleset write work only for the Activation of `puchinya/ai-agent-workflow`. They check the fixed repository ID, owner ID, and Activation Issue #57 of that repository. `delivery consumer-activation-ruleset-apply` never writes a Ruleset. It verifies an unchanged Ruleset. When a write is necessary, it returns `ADMIN_AUTH_REQUIRED` and writes nothing.

An unowned same-name Ruleset, legacy conflict, 403, stale plan, or ambiguous state MUST block without mutation, blind retry, or rollback. Organization Rulesets, unrelated repository settings, permissions, secrets, and legacy protection remain read-only. For ordinary `single` and `child` workflows in either `solo_owner` or `external_reviewer` mode, Phase, Verification, Readiness, User Review, Final Delivery, and owner merge gates MUST NOT read or require Ruleset inventory, managed ownership, `NOOP`, or effective policy as a P-ASES PASS condition.

GitHub enforces its branch and merge constraints when the merge is requested.

<a id="req-f01-205"></a>
<a id="req-f01-205-two-approval-comments-of-a-ruleset-write"></a>
### 9.7 REQ-F01-205 Two approval comments of a Ruleset write

A Ruleset write needs two comments of the owner: the V3 owner decision for the exact plan, and the two-line approval. `delivery consumer-activation-admin-apply` and `delivery consumer-activation-ruleset-apply` MUST receive both comment IDs and verify both comments before an administrator login.

- `--owner-decision-comment-id` names the V3 decision. V1 and V2 decisions do not authorize a write.
- `--approval-comment-id` names the two-line approval. The applied record stores this ID.
- Both comments must be on the Activation Issue of the plan.

When the plan needs a write, the commands check these conditions in order and return the first result that applies:

| Order | Condition | Result |
|---|---|---|
| 1 | One of the two IDs is not given | `PENDING_APPROVAL` |
| 2 | The comment of the decision ID is not on the Activation Issue | `BLOCKED` |
| 3 | The Issue has no decision for this plan, whatever the IDs are | `PENDING_APPROVAL` |
| 4 | Any other difference: exchanged IDs, a V1 or V2 decision, another plan, an edited or repeated comment, or another two-line text | `BLOCKED` |

Each of these results has exit code 2, and no login and no write occurs. An unchanged Ruleset needs no approval. The checks immediately before the write, the recovery after an interruption, and the applied record do not depend on the decision ID.

<a id="req-f01-010"></a>
<a id="req-f01-010-existing-issue-preservation"></a>
### 9.8 REQ-F01-010 Existing Issue preservation

V1 Activation comments, their original `merged_at`, and every existing Issue ADC, Gate Selection, phase, PR binding, and evidence remain immutable. Runtime bug fixes and current CI, Ruleset, and review checks apply to existing Issues. An existing Issue continues to use its selected Activation and MUST NOT be moved to a successor Activation.

<a id="req-f01-011"></a>
<a id="req-f01-011-v2-effective-time"></a>
### 9.9 REQ-F01-011 V2 effective time

The setup, approval, and Activation records of V2 and V3 are append-only and versioned. V2 and V3 become effective at the GitHub `created_at` timestamp of the Activation record comment. An Issue created after the setup PR merge but before that comment is not authorized by the new record. If an earlier Activation covers the Issue, the Issue uses that Activation.

<a id="req-f01-012"></a>
<a id="req-f01-012-activation-history-prefix"></a>
### 9.10 REQ-F01-012 Activation history prefix

Validation of an existing Gate Selection MUST validate only the authenticated Activation-history prefix ending at its selected record. A V2 record binds the exact earlier Ruleset applied-policy record ID and setup branch generation, and its Ruleset ownership history is validated only through that record. Corruption after either selected prefix MUST NOT invalidate the existing Issue. Corruption within either selected prefix MUST block. New Gate Selections and successor Activation issuance MUST validate the complete Activation and Ruleset ownership histories.

<a id="req-f01-013"></a>
<a id="req-f01-013-bootstrap-and-review-gates"></a>
### 9.11 REQ-F01-013 Bootstrap and review gates

Final Delivery MUST evaluate current P-ASES evidence (including exact HEAD, approved ADC/Binding/Phase, Verification, Acceptance, Self-Audit, Independent Review, User Review, trusted Required Checks, PR identity, and mergeability) without reading or requiring a Ruleset or effective policy.

For `solo_owner`, it emits `PASES_FINAL_DELIVERY_V3` with `review_mode=solo_owner`, null `branch_protection_sha256`, and only the P-ASES evidence it actually verified; existing V1/V2 payload and digest semantics remain unchanged. Final Delivery readiness is not merge authorization. GitHub applies its own branch and merge constraints at merge time; a rejection or ambiguous response blocks or enters read-only recovery, without bypass or a second merge request.

An ordinary PR has one standalone `Closes #N` line and uses GitHub's normal auto-close behavior. A PR that leaves its Issue open at merge has one standalone `Refs #N` line instead ([REQ-WF-010](#req-wf-010)). The shared closer detector MUST recognize GitHub's case-insensitive `close`/`closes`/`closed`, `fix`/`fixes`/`fixed`, and `resolve`/`resolves`/`resolved` keywords, with an optional colon and either `#N` or `OWNER/REPO#N`.

Repository-qualified references are normalized case-insensitively before Issue identity is compared; a same-number reference to a different repository is not the same Issue. The merge preflight of a `Refs #N` PR MUST read the complete PR title and body, all commit messages, the planned merge message, GitHub `closingIssuesReferences`, and Issue cross-reference metadata; any auto-close relation, closer token, or incomplete read blocks the merge. Immediately after this merge, the Issue MUST read back OPEN.

The Ruleset discovery, plan and apply, ownership evidence, and effective-policy verification that Activation needs belong to the Consumer Activation flow. They are not merge gates of an ordinary PR. If Activation or policy verification fails, an Issue with a deferred close stays OPEN.

The typed Activation-owned current-base transition remains narrow for any supported workflow where Activation precedes a PR merge.

It MUST preserve the original `ExecutionBinding`, V1 `PRBinding`, and frozen base bytes, and accepts only a create-only record proving frozen base A is an ancestor and the first parent of the exact Activation V2 setup merge B; the V2 record and setup PR identities agree; the setup PR and A..B change only `.agent/project.json`; current main and PR base equal B; the profile bytes at B and exact PR HEAD match the Activation profile digest; and the target code patch is unchanged across A→B. The latest PRBinding generation references this evidence.

`pr ensure`, Readiness, and Final Delivery apply the same live verification. Ordinary or unknown main advancement, wrong setup PR/merge SHA, profile mismatch, missing evidence, or a different PR/repository/Issue blocks; generic base drift is never accepted.

<a id="req-f01-014"></a>
<a id="req-f01-014-activation-scoped-temporary-admin-authentication"></a>
### 9.12 REQ-F01-014 Activation-scoped temporary admin authentication

Only the operations of [REQ-F01-206](#req-f01-206) may request temporary administrator authentication. Each operation uses a separate child-process session. `isolated-gh-device` is the only supported mode: run `gh auth login --hostname github.com --web --git-protocol https --insecure-storage` from the confirmed local interactive terminal in a new private mode-0700 `GH_CONFIG_DIR`, with ambient `GH_TOKEN`, `GITHUB_TOKEN`, `GH_ENTERPRISE_TOKEN`, and `GITHUB_ENTERPRISE_TOKEN` removed from the login and later Admin API child environments.

Verify the authenticated human owner and repository Admin permission before complete policy reads. If local confirmation, device authentication, owner identity, or any policy source is unavailable or incomplete, stop as `UNAVAILABLE/BLOCKED`; never use normal `gh` configuration, PAT, App, Network-secret, SDK, direct REST, or another writer as a fallback.

Device authentication is authentication only, not approval. Clear the private device config in `finally`; deleting that directory does not revoke the GitHub OAuth grant. Normal `GH_CONFIG_DIR`, token variables, and ordinary `gh` commands remain unchanged. Do not expose credentials in logs, arguments, JSON, artifacts, or chat. Same-OS-user subprocesses are not a strong sandbox.

Before any Ruleset action, the selected Admin client MUST verify the authenticated stable user ID equals the configured repository owner ID, repository ID and owner login match, `permissions.admin=true`, collaborator permission is `admin`, and branch protection, Ruleset inventory, and effective branch rules are fully readable. A 403 or incomplete read is unavailable, never evidence of absent protection.

Admin-plan is read-only against GitHub and writes a canonical local plan only when blocker-free; Admin-apply revalidates that exact plan and the independent operation approval before using the existing durable-intent/single-writer/readback path. Ruleset verification remains part of the resumable Activation transaction. The administrator login works only for `puchinya/ai-agent-workflow` ([REQ-F01-009](#req-f01-009)).

GitHub API calls in P-ASES use only `gh` through `runtime/p_ases/github.py`; request JSON is passed on stdin with `gh api --input -`. The one exception is the administrator login: `runtime/p_ases/admin_auth.py` runs `gh auth login`.

<a id="req-f01-206"></a>
<a id="req-f01-206-operations-that-need-the-administrator-login"></a>
### 9.13 REQ-F01-206 Operations that need the administrator login

Only these operations may request the temporary administrator login:

| Operation | Condition |
|---|---|
| `delivery consumer-activation-admin-plan`, `delivery consumer-activation-admin-apply` | Always. When the plan needs a write, `consumer-activation-admin-apply` first verifies both approvals |
| `delivery consumer-activation-preflight`, `delivery consumer-activation-ruleset-plan` | Always |
| `delivery consumer-activation-ruleset-apply` | The plan changes nothing, and the command verifies the Ruleset |
| `delivery consumer-activation-setup` | Without `--skip-ruleset`: the profile has the mode `solo_owner`. With `--skip-ruleset`: the local checkpoint has the policy status `WRITE_DENIED` |
| `delivery consumer-activation-verify` | The pull request is a V2 setup pull request, or it has no setup marker |
| The in-process merge of the setup pull request of Issue #57 (`execute_chat_confirmed_authorization`; no CLI command starts it) | The pull request is a V2 setup pull request, or it has no setup marker. A merge with a skipped Ruleset and an exception merge do not use the login |
| `delivery finalize` | The pull request is merged with a `Refs` association, the latest Activation is V2, and every check of [REQ-F01-207](#req-f01-207) that comes before the login passes |

Only `delivery consumer-activation-admin-apply` writes a Ruleset. Every other operation uses the login only to read, because the ordinary login cannot read every part of the policy. No other command or function may request it.

<a id="req-f01-207"></a>
<a id="req-f01-207-close-of-an-issue-after-its-activation"></a>
### 9.14 REQ-F01-207 Close of an Issue after its Activation

`delivery finalize` closes the Issue of a merged pull request with `Refs #N` one time, when the latest Activation became effective after the merge. The rule does not depend on the number of the Issue or the pull request. The command makes the checks in this order and returns the first result that applies.

**1. Issues that this command does not close.** The result is `BLOCKED` in these cases:

- The kind of the Issue ([REQ-KIND-001](#req-kind-001)) is `parent`, or it cannot be decided.
- The Issue is the Activation Issue of the profile.
- The Issue has an Intent or Applied record of an exception completion (`OWNER_EXCEPTION_COMPLETE`) for this pull request. The author and the validity of the record do not matter.
- The comments cannot be read completely, or a comment has the marker of an exception record but its operation or its pull request cannot be decided. `pr_number: null` in a continuation record is a correct value. A continuation does not block.
- The message of the merge commit contains the sentence of an exception merge: `Implementation delivered. Issue #N remains open pending verified Consumer Activation V2.`, with any number.

For an exception, the result says what the owner can do. When the Issue is already closed, it says only that. When the `ISSUE_CLOSE` procedure can be used, it names the commands of its plan, its approval, and its close. Otherwise it gives the reason and says that the owner decides and closes the Issue on GitHub.

**2. State.** The command compares the Issue, the local close intent, and the latest Activation:

| State | Result |
|---|---|
| The Issue is closed without a close intent, or open with one | `BLOCKED` |
| No Activation record, or a V1 record; the Issue is open and no close intent exists | `MERGED_AWAITING_ISSUE_COMPLETION` |
| No Activation record, or a V1 record, in every other state | `BLOCKED` |
| A V2 or V3 record that became effective at the time of the merge or before it | `BLOCKED` |

**3. Common proof of V2 and V3.** The Issue has a valid Gate Selection record. Therefore an Issue from before the first Activation ([REQ-F01-005](#req-f01-005)) and an Issue that did not start with P-ASES stay open. The repository and the review mode match the Activation record. The SHA-256 of the profile on the current main and the approved Activation ADC match it too. The worktree is clean and at the latest main.

**4. Proof of V2.** Only after all these checks, the command opens the administrator login. It verifies the owner, the administrator permission, the local interactive environment, and two equal reads of the Ruleset and the effective policy. Then it checks main and the worktree again.

**5. Proof of V3.** The command does not need the administrator login, the administrator permission, or the local interactive environment. It verifies that the user of the ordinary client is the human owner of the repository, and that the recorded Required Checks are the checks of the current profile. The result and the close intent name the skipped Ruleset and its reason. No text says that the Ruleset was verified.

**6. Close.** Directly before the close, the command reads the latest Activation again. A change gives `BLOCKED`. V2 keeps the close intent `PASES_DEFERRED_ISSUE_CLOSE_INTENT_V1` and its form. V3 uses `PASES_DEFERRED_ISSUE_CLOSE_INTENT_V2`. The comparison with an existing intent ignores only the SHA of main, which moves after the close. A later Activation therefore gives `BLOCKED` for a repeated command.

The result has `activation_v2` only for a proof of V2, and `activation_v3` for a proof of V3.

Outside this repository, a missing Gate Selection gives `BLOCKED` before step 1.

The command does not verify that a pull request that a person merged on GitHub passed its checks and reviews. It also does not verify that the Issue has no other work. Run it only after all work of the Issue is complete.

<a id="req-f01-208"></a>
<a id="req-f01-208-setup-after-the-merge-of-its-pull-request"></a>
### 9.15 REQ-F01-208 Setup after the merge of its pull request

After the merge of a `solo_owner` setup pull request, `delivery consumer-activation-setup` continues with this pull request. It creates no other pull request. It verifies the merge, records the Activation, and returns `ACTIVE`.

**Pull request to continue.** It is merged and has no Activation record.

- For V2, the local checkpoint names it. The repository, the owner, the Activation Issue, the SHA-256 of the ADC, and the predecessor record of the checkpoint must be the current ones. The stage and the status of the checkpoint do not matter. Every step of setup keeps the number of the pull request in the checkpoint of the same subject, also when the step fails. Only `--new-setup-pr`, a newer setup pull request, and the record of another pull request with the same predecessor record replace it. A repeated `consumer-activation-verify` of an older record does not change the checkpoint of a newer setup.
- For V3, the command needs `--skip-ruleset`. The branch name that follows from the ADC and the predecessor record identifies the pull request. This search comes before the comparison of an old checkpoint.

The command decides this before it changes the checkpoint. The rules for an open pull request and for a pull request that was closed without a merge do not change.

**Checks.** The SHA-256 of the profile on the current main must equal the value of the setup pull request. All other checks are those of `consumer-activation-verify`, without a reduction.

**Failure.** When a check fails, the result is `BLOCKED`, without a new pull request or record. The checkpoint keeps the number of the V2 pull request. For V3 the checkpoint does not change. The same command can run again.

To give up a merged V2 pull request that cannot be verified, run the command one time with `--new-setup-pr`. It then starts a new setup. Later commands do not use this option. The option is refused without such a pull request and together with `--skip-ruleset`. For V3, revise the Activation ADC instead.

**Approval without a record.** When only the approval comment of this pull request exists, setup continues with it. This state cannot start again, because the approval is append-only: `--new-setup-pr` stops without a change, and a new ADC does not help. Restore the state that passes the checks, and run setup again. Any other unfinished approval stops the command.

**Damaged checkpoint.** When setup needs the checkpoint and cannot read it, the result is `BLOCKED`, because the file can name a merged pull request. The reason gives the path and the next step: move the file, and run `consumer-activation-verify` for a merged pull request, or setup again without one.

**Recorded V2.** When the ADC, the bytes of the profile on the current main, and the policy equal the latest V2 record, the result is `ACTIVE` without a new pull request or record. An old, missing, or damaged checkpoint does not matter. When the policy cannot be read, the result is `BLOCKED`. The command prepares a new setup pull request only after it read the policy and found a difference.

**Login.** V2 needs the administrator login, as before. When the login fails, the command returns `ADMIN_AUTH_REQUIRED` with the number of the pull request in two cases: a merged V2 pull request has no record, or the latest V2 record has the current ADC and profile. `--new-setup-pr` does not change this. The command then keeps the checkpoint and does not offer to skip the Ruleset. To replace a recorded V2 by an Activation without a Ruleset, revise the ADC. The login condition of `--skip-ruleset` does not change.

`consumer-activation-verify` and the setup of V1 do not change.

<a id="req-f01-209"></a>
<a id="req-f01-209-setting-inventory-in-every-activation-result"></a>
### 9.16 REQ-F01-209 Setting inventory in every Activation result

`required_setting_inventory` is part of these results:

- every result of `delivery consumer-activation-setup`, also after a failure of the login or the profile
- the success of `delivery consumer-activation-verify`
- every result that asks whether to skip the Ruleset

Each setting has one of these states:

| State | Meaning |
|---|---|
| `VERIFIED` | The command verified the setting |
| `NEEDS_APPLY` | A change is necessary |
| `UNSUPPORTED` | The review mode does not use the setting |
| `BLOCKED` | The setting is not verified |
| `SKIPPED` | The owner skipped the Ruleset. Only the Ruleset and the effective policy can have this state |

A setting that was not verified is never `VERIFIED`.

Commands that handle only the Ruleset, such as `consumer-activation-admin-plan`, return a plan or a proof and have no inventory. An error in the command line, and an error before the repository is known, have no result object.

<a id="req-f01-015"></a>
<a id="req-f01-015-owner-authorized-decisions-and-separated-operations"></a>
<a id="914-req-f01-015-owner-authorized-decisions-and-separated-operations"></a>
### 9.17 REQ-F01-015 Owner-authorized decisions and separated operations

For self-authored `solo_owner` User Review, `evaluate_user_review` receives the validated session, full feedback snapshot, trusted `repository_owner_user_id`, fresh `pr_author_user_id`, independent `authenticated_verifier_user_id`, policy-derived `allowed_human_user_ids`, and the typed User Review evidence. Fresh repository metadata and PR author data must match the trusted owner identity of [REQ-WF-009](#req-wf-009); the comment actor ID must match that owner.

The read-only verifier is a transport identity and may differ from the owner; it is never approval evidence or the owner allowlist. A PR author's formal `APPROVED` review is never accepted in `solo_owner` mode.

V1 delegated-relay and V2 `owner_local_tty_v1` meanings remain unchanged. V3 uses `PASES_OWNER_DECISION_V3` or `PASES_USER_REVIEW_DECISION_V3` and `evidence_channel=chat_confirmed_gh_v1`. It records operator-reported direct same-conversation user approval plus an authenticated GitHub owner action; it is not an independent relay and not a signed or cryptographically authenticated chat event. Ordinary Issues use the V4 route of [section 11](#owner-authorization-in-standard-hosts). For them, V3 records are only read. The approval scope digest binds the presentation; it does not attest who said it.

The chat integration must receive the actual user-role event in the same conversation and ask for approval of the displayed repository, Issue, operation, exact ADC/plan SHA or PR+HEAD, and scope. A vague continuation, assistant text, another chat without trusted transfer, CLI flag, arbitrary JSON/file, or unverified role fails with `CHAT_CONFIRMATION_REQUIRED` or `CHAT_PROVENANCE_UNAVAILABLE`. If the host cannot provide the direct user-role event, do not claim approval or write a V3 record.

Owner-decision carriers are recognized only at the exact HTML comment prefix; User Review carriers are recognized from the top-level JSON `schema`. Incidental prose mentions do not enter either history, and unknown/malformed records in carrier position still fail closed.

`delivery owner-authorize-plan` is a read-only exact-scope preview. The V3 commit integration is unavailable to a CLI because a CLI cannot authenticate a chat user-role event; only the in-process chat integration can pass the V3 typed grant. Immediately before a GitHub write, either route revalidates the clean source HEAD, exact plan, repository/owner IDs, current Issue/PR/ADC/Ruleset subject, and authenticated GitHub actor ID.

A stale subject, non-owner actor, 403, malformed comment URL, edited/deleted/duplicate record, or ambiguous write blocks. Every GitHub API operation uses `gh` via `GitHub`; POST JSON goes to stdin. Repository fetch/push and remote-ref/object readback use the existing Git boundary and are the only GitHub-hosted transport exception; they do not read or write GitHub API state. Read-only recovery never repeats a POST.

`ADC_SUPERSEDE`, `RULESET_PLAN_APPLY`, `USER_REVIEW`, and each exact PR_MERGE target are separate one-time operations. Each record binds repository, Issue, operation, subject digest, plan and approval-scope digests, optional PR/HEAD, owner actor, evidence channel, and append-only predecessor. Keep the bytes and meanings of all earlier versions. Cross-version replays, duplicates, gaps, edits, deletions, incomplete pagination, and wrong direct/list/direct identity fail closed.

`ADC_SUPERSEDE` binds the successor bytes and the current approved predecessor pointer. After its exact approval, the ADC writer publishes the generation and reads it back. The publication does not change the Phase. A Phase change needs its own command ([REQ-WF-001](#req-wf-001)).

`RULESET_PLAN_APPLY` binds the exact blocker-free Ruleset plan; after the owner decision it also appends and owner-authenticates the exact two-line approval on the Activation Issue, then uses the existing single Ruleset writer. `USER_REVIEW` binds the exact session, Readiness, ADC, PR HEAD, prior full feedback digest, plan and approval scope; its typed evidence enters the same evaluator and Final Delivery rereads the full carrier chain and feedback snapshot. It never creates a formal self-approval. Each PR merge, including a setup PR merge, requires an approval that names its exact current HEAD.

A merge is issued at most once after all gates pass; uncertain responses are resolved by GitHub readback only.

The `PASES_PHASE_REBASE_INTENT_*` and `PASES_PHASE_REBASE_APPLIED_*` records belong to the closed Issue #63. They stay unchanged as history, and no command writes them for a new operation.

Before a new ADC is published with `state=approved`, the shared approval-ready preflight MUST reject a draft/proposal title, a draft-only header, a nonfinal `State`/`Status`, a malformed predecessor declaration, or a declared predecessor that does not match the current verified approved pointer. The owner-authorization preview, its commit, the ADC publisher, and direct CLI publication MUST use the same check before any publication write. This preflight does not grant or replace exact-SHA approval.

Structural `parse_adc`, historical-generation verification, and draft publication retain compatibility with immutable older approved records whose body contains draft-only text; no historical comment or pointer is rewritten.

<a id="req-f01-016"></a>
<a id="req-f01-016-native-independent-review-execution-and-confidence"></a>
<a id="915-req-f01-016-native-independent-review-execution-and-confidence"></a>
### 9.18 REQ-F01-016 Native Independent Review execution and confidence

A current exact-subject Independent Review requires one dedicated host-native child reviewer to be spawned and joined and to return its own valid result for the repository, Issue, PR, approved ADC, HEAD, complete diff, checklist, and test evidence. Its V2 context artifact must provide an evidence-backed result for every current ADC requirement and Reviewer Checklist ID, with exact set equality; an omitted, duplicated, unknown, or non-PASS unit blocks. The child authors the complete result.

The host must perform the child lifecycle even when it cannot provide spawn/session, reviewer, or implementation-binding identifiers. Those identifiers are optional provenance metadata: record every value the host provides; report `HIGH` confidence only when all required available identities match, and report `LIMITED` with the missing identifiers otherwise. Missing identifiers alone never mean the review was skipped and never block an otherwise valid review.

No child result, failed or unknown spawn/join, implementation-context reviewer identity, stale or malformed result, available mismatching binding, incomplete checklist/unit set, non-PASS verdict, unresolved A/B finding, or unresolved reviewer-designated blocking C finding remains a blocker. `PASES_INDEPENDENT_REVIEW_V3` carries exact review-unit results and a boolean `blocks_readiness` on each finding; it may be true only for C. Unresolved A/B findings remain blocking by severity, and unresolved C findings block only when the child marks them.

A parent or implementation agent cannot author or complete a missing child result. The raw child result remains unchanged. Preserve V1/V2 artifact bytes and all other Verification, Acceptance, Self-Audit, Required CI, Readiness, User Review, Final Delivery, and merge gates. Context IDs and operator-reported host IDs are not cryptographic proof of host authenticity.

<a id="req-f01-031"></a>
<a id="req-f01-031-generic-phase-restart-authorization"></a>
<a id="916-req-f01-031-generic-phase-restart-authorization"></a>
### 9.19 REQ-F01-031 Generic Phase restart authorization

The current approved ADC may contain one strict marker block `<!-- PASES_PHASE_RESTART_AUTHORIZATION_V1\n<canonical-json>\n-->` outside fenced code. Its JSON has exactly `schema`, `target_issue`, `from_phase`, `to_phase`, `max_applications`, and `reason`; it must be canonical, unique, and have schema `PASES_PHASE_RESTART_AUTHORIZATION_V1`, `target_issue=self`, `from_phase=execution`, `to_phase=requirements`, and integer `max_applications=1`. `reason` is trimmed non-empty text of at most 500 characters with no control characters.

The whole current ADC pointer/SHA and marker digest identify the authority. Prose, CLI flags, local files, assistant text, fixed Issue IDs, or SHA allowlists are not authorization.

<a id="req-f01-032"></a>
<a id="req-f01-032-eligible-issue-and-binding"></a>
<a id="917-req-f01-032-eligible-issue-and-binding"></a>
### 9.20 REQ-F01-032 Eligible Issue and Binding

The generic restart accepts only an open non-PR ordinary Issue of kind single or child by [REQ-KIND-001](#req-kind-001), exactly one `phase:execution`, and a fully verified current ExecutionBinding. Repository/Issue IDs, current approved ADC pointer/SHA, frozen base, dedicated branch, worktree, initial HEAD, and Binding generation must all match. Read every live label and directly referenced current operation record before a write; do not traverse historical ADC or full Binding/Phase generations as a fallback.

Missing, stale, edited, duplicate, mismatched, incomplete, 401/403/404, 429, or 5xx reads block with zero GitHub writes. `issue phase-rebaseline` is an alias of `issue phase-restart`.

<a id="req-f01-033"></a>
<a id="req-f01-033-append-only-phase-restart-records"></a>
<a id="918-req-f01-033-append-only-phase-restart-records"></a>
### 9.21 REQ-F01-033 Append-only Phase restart records

Append canonical `PASES_PHASE_RESTART_INTENT_V1` and `PASES_PHASE_RESTART_APPLIED_V1` technical records. Bind repository name/ID, Issue number/stable ID, complete sorted labels before/after, approved ADC comment ID/SHA/length, Binding generation ID/digest, predecessor active Phase generation ID/digest (nullable only when none exists), authorization marker digest, transition, reason, authenticated human executor ID, and canonical UTC timestamps. The predecessor is the latest verified Applied or Phase Decision event before Intent.

An incomplete restart Intent from any earlier ADC generation blocks new Phase operations. Restart history discovery MUST conservatively retain any comment whose first non-whitespace text begins `PASES_PHASE_RESTART_` or whose bounded malformed comment prefix made only of comment punctuation/whitespace is followed by that reserved family; it MUST then reject every noncanonical candidate instead of treating it as absent. Ordinary prose that mentions the family away from the comment-header position is not a candidate.

Read each record direct/list/direct and validate Issue/repository/API/HTML URLs, author, created/updated equality, and exact body. Preserve every predecessor ADC, Binding, Phase Decision/receipt, Gate, and Activation record byte-for-byte.

<a id="req-f01-034"></a>
<a id="req-f01-034-one-shot-label-transition-and-recovery"></a>
<a id="919-req-f01-034-one-shot-label-transition-and-recovery"></a>
### 9.22 REQ-F01-034 One-shot label transition and recovery

After complete read-only preflight, append and verify the exact Intent; re-read the approved ADC, Binding, full labels, and predecessor Phase generation; then perform at most one full-label replacement from the exact `phase:execution` snapshot to the exact `phase:requirements` snapshot and read it back. Append Applied only after exact state readback. On timeout or ambiguous response, reconcile through read-only reads; never resend a possibly applied label write.

An exact completed replay is read-only `NOOP` only when the complete current labels equal the recorded after-state, or a contiguous, current-generation Phase Decision chain proves the current phase. Every receipt used by that chain is independently revalidated against the current ADC artifact allowlist, ADC-authorized skip reasons, the exact regular blobs and SHA-256 values at its recorded branch commit, and the normal READY traceability checks; its Issue carrier must still be immutable and authored by the authenticated GitHub User.

Historical READY validation MUST materialize every relevant traceability target at the receipt commit, including documents linked for ADC-authorized skipped specification or design roles, while loading executable test sources only from rows for requirements in the current ADC. The ordinary traceability validator MUST still enforce path, anchor, allowlist/skip, exact-blob, and source checks. A later `phase:execution` requires rebuilding the same-generation READY proof. Rollback, unexplained phase movement, malformed reserved restart or Decision markers, or unrelated label changes block.

GitHub API label replacement does not provide a repository-wide lock; the runtime enforces one P-ASES writer and rechecks immediately before the write.

<a id="req-f01-035"></a>
<a id="req-f01-035-active-phase-generation"></a>
<a id="920-req-f01-035-active-phase-generation"></a>
### 9.23 REQ-F01-035 Active Phase generation

The exact Applied record starts the new active Phase generation, bound to the current approved ADC and Binding generation. Normal phase evidence must verify that generation before issuing new receipts. After a restart, new phase receipts bind the Applied comment ID and exact body SHA-256. They use `PASES_PHASE_DECISION_V3` when the ADC has an implementation boundary table, and `PASES_PHASE_DECISION_V2` in other cases; V1 serialization and prior V1 bytes remain unchanged. The decision reader recognizes the exact plain-text `PhaseDecision.body()` format of each version and verifies each history carrier direct/list/direct.

Every generation lookup MUST compare the initially discovered restart/Decision candidate IDs and exact bodies with the subsequent verified history before returning, so an edited/deleted marker cannot disappear between reads. When no restart record exists, a current-generation lookup MUST reject malformed reserved Phase Decision candidates and canonical V2 decisions that lack an Applied predecessor; well-formed historical V1-only history remains compatible and returns the ordinary ADC/Binding generation.

Existing specification/design/ready/execution receipts remain readable historical evidence but cannot satisfy a transition in the restarted generation. Requirements through later Execution evidence are produced again with the normal validators.

<a id="req-f01-037"></a>
<a id="req-f01-037-adc-is-the-sole-phase-restart-approval"></a>
<a id="921-req-f01-037-adc-is-the-sole-phase-restart-approval"></a>
### 9.24 REQ-F01-037 ADC is the sole Phase restart approval

The exact approved ADC and its single valid typed authorization are the sole approval for this one phase reset. No separate Owner plan, terminal input, approval comment, or chat confirmation is required. Intent/Applied comments are technical records, not approval. This authority cannot be reused for Ruleset, Activation, review, merge, or Issue closure.

<a id="req-f01-038"></a>
<a id="req-f01-038-missing-historical-binding-provenance"></a>
<a id="922-req-f01-038-missing-historical-binding-provenance"></a>
### 9.25 REQ-F01-038 Missing historical Binding provenance

When the original ExecutionBinding bytes are not available, work stops. Never reconstruct, relabel, or overwrite the Binding history. A new execution epoch is a separate generation, and it does not verify the earlier Binding. The provenance of that Binding stays `UNVERIFIED`.

<a id="req-f01-042"></a>
<a id="req-f01-042-epoch-2-predecessor-migration-evidence"></a>
<a id="req-f01-042-active-epoch-in-bindings-and-checkpoints"></a>
<a id="923-req-f01-042-active-epoch-in-bindings-and-checkpoints"></a>
### 9.26 REQ-F01-042 Active epoch in bindings and checkpoints

An Issue with an active epoch records `execution_epoch_sha256` in its PRBinding and in `PASES_WORK_CHECKPOINT_V3`. The first PRBinding uses `PASES_PR_BINDING_V4`; a main-integration successor uses a later schema. Neither record also carries a V1 Binding or an adoption identity. `work base`, `work branch`, `work bind`, and `work recover` cannot create or replace an epoch.

Phase, Readiness, Verification, review, PR, and delivery readers accept only the evidence of the active epoch. Records of an earlier epoch or Binding stay readable as history, but they cannot give a current PASS.

Missing, stale, duplicated, edited, or mismatched epoch state fails closed.

`pr ensure` checks the association mode of its requested body against the live pull request. It reports a different title or body and leaves the PR metadata unchanged ([REQ-RT-037](runtime-spec.md#req-rt-037)).

<a id="req-f01-043"></a>
<a id="req-f01-043-agent-neutral-local-eligibility"></a>
<a id="924-req-f01-043-agent-neutral-local-eligibility"></a>
### 9.27 REQ-F01-043 Agent-neutral local eligibility

One shared eligibility guard at CLI and direct-runtime live-operation entrypoints admits owner-controlled local interactive Codex, Claude Code, and owner-controlled local VMs with identical semantics. It requires an interactive owner-controlled host, operator confirmation, authenticated owner identity, and complete current Admin readback. Known hosted, Cloud, CI, remote, noninteractive, and unknown-control contexts are rejected before live writes.

Agent identity and absence of a Cloud marker are not proof of locality; owner control is an operational assumption, not cryptographic host attestation.

<a id="req-f01-044"></a>
<a id="req-f01-044-isolated-device-authentication-and-complete-admin-readback"></a>
<a id="925-req-f01-044-isolated-device-authentication-and-complete-admin-readback"></a>
### 9.28 REQ-F01-044 Isolated device authentication and complete Admin readback

Live Admin access uses only isolated-gh-device and gh api with a fresh private mode-0700 GH_CONFIG_DIR. Remove GH_TOKEN, GITHUB_TOKEN, GH_ENTERPRISE_TOKEN, and GITHUB_ENTERPRISE_TOKEN from Admin children. Never fall back to ordinary credentials, PAT, App tokens, network secrets, SDKs, direct REST clients, or a second writer.

Repeat complete local policy readback before any proposed plan or apply. 401, 403, 429, 5xx, malformed, incomplete, or identity-mismatched reads remain UNAVAILABLE/BLOCKED; a legacy-protection 404 is NOT_CONFIGURED only after all required repository, identity, branch, effective-rule, and Ruleset reads are complete and consistent.

<a id="req-f01-045"></a>
<a id="req-f01-045-separated-ruleset-and-merge-authority"></a>
<a id="926-req-f01-045-separated-ruleset-and-merge-authority"></a>
### 9.29 REQ-F01-045 Separated Ruleset and merge authority

ruleset_management.py::apply_ruleset_plan remains the sole Ruleset writer. Applying a Ruleset requires separate exact-plan RULESET_PLAN_APPLY authority for the recomputed current plan and complete before/after readback. Setup PR merge requires separate exact-HEAD PR_MERGE authority. ADC approval, authentication, Issue edits, epoch creation, CI, and code review authorize neither operation. Missing chat user-role provenance yields CHAT_PROVENANCE_UNAVAILABLE and zero approval-dependent writes.

<a id="req-f01-071"></a>
<a id="req-f01-071-one-shot-epoch-3-transition-and-recovery"></a>
<a id="req-f01-071-execution-epoch-reset"></a>
<a id="927-req-f01-071-execution-epoch-reset"></a>
### 9.30 REQ-F01-071 Execution epoch reset

`issue phase-epoch-rebaseline` (alias `epoch-reset`) starts one new execution epoch for an open ordinary Issue that has no V1 Binding. The Issue number has no effect. The current approved ADC must hold exactly one canonical `PASES_EXECUTION_EPOCH_RESET_AUTH_V1` marker. The marker binds the repository, Issue, owner, base, branch, exact labels, and the move from `ready`, `execution`, or `verification` to `requirements`.

A duplicated marker, a duplicated key, malformed or noncanonical JSON, a different field set, or a live state that differs from the marker stops the command before the first write. The command also requires the repository owner as the GitHub actor, a clean worktree, a remote branch at the local HEAD, no `attention:*` label, and no earlier reset record on the Issue.

The command appends one Intent, changes the labels at most once, appends one Applied record, and then writes the local epoch and its workspace attachment. Each step is read back before the next one. The provenance of an earlier Binding stays `UNVERIFIED`.

An existing valid epoch is a `NOOP`. An earlier reset record, drift, or an ambiguous write blocks. A local attempt record prevents a second write, and recovery only reads. `--restore-local` restores missing local epoch files from the published pair ([REQ-JRN-001](runtime-spec.md#req-jrn-001)).

The Applied record is the Phase generation of the new epoch. A receipt of an earlier generation stays readable, but it cannot advance the new generation. The command gives no approval for a Ruleset, a review, a merge, or an Issue close.

<a id="req-f01-073"></a>
<a id="req-f01-073-active-identity-in-readiness-evidence"></a>
<a id="928-req-f01-073-active-identity-in-readiness-evidence"></a>
### 9.31 REQ-F01-073 Active identity in Readiness evidence

Readiness cites only the files of the validated active identity: the epoch and its attachment, the V1 Binding, or the sealed adoption of Issue #63. The persisted files select the identity, not the Issue number. An active epoch must not coexist with a V1 Binding. Each cited file must exist.

<a id="req-f01-148"></a>
<a id="req-f01-148-verify-the-solo-owner-identity"></a>
<a id="929-req-f01-148-verify-the-solo-owner-identity"></a>
### 9.32 REQ-F01-148 Verify the solo-owner identity

In `solo_owner` mode, the identity reader uses a GET-only GitHub client and the current approved ADC. It verifies the repository, owner, Issue, PR, exact HEAD, project profile, and verifier identity before User Review or a phase write. The route does not depend on the Issue number.

The profile digest is the SHA-256 of the UTF-8 file bytes after each CRLF pair is replaced with LF. A bare CR is rejected. The JSON is not parsed or written again for the digest. A checkout with `core.autocrlf=true` therefore gives the same digest.

<a id="req-f01-165"></a>
<a id="req-f01-165-verify-the-current-adc-and-direct-predecessor-declaration"></a>
<a id="930-req-f01-165-verify-the-current-adc-and-direct-predecessor-declaration"></a>
### 9.33 REQ-F01-165 Verify the current ADC and direct predecessor declaration

Live commands MUST validate the newest approved ADC pointer and its directly named current ADC comment (Issue identity, body, SHA-256, byte length and approval state). They do not validate superseded ADC pointers, bodies, or predecessor declarations to authorize an operation. [REQ-F01-166](#req-f01-166) names the operations that also verify earlier generations. Historical records remain unmodified.

An ADC can declare its predecessor in one line before its first `##` heading. The line names the Issue, the comment ID of the current ADC pointer, and the SHA-256 of the ADC. The byte length is optional:

```text
Predecessor ADC: Issue #<N> comment #<ID>, SHA-256 `<64 lowercase hex>` (<bytes> bytes)
```

At a new publication, the runtime compares each declared value with the current pointer, without opening the earlier body. A second declaration, another suffix, a different value, or a declaration without a current pointer blocks before the first write.

<a id="req-f01-166"></a>
<a id="req-f01-166-apply-one-strict-history-rule-to-every-generation"></a>
<a id="931-req-f01-166-apply-one-strict-history-rule-to-every-generation"></a>
### 9.34 REQ-F01-166 Apply one strict history rule to every generation

Ordinary operations validate only the current approved ADC. This rule is the same for every repository and Issue. Changed, stale, missing, draft, competing or malformed current pointers and bodies block before mutation. Mutable Issue, labels, PR, branch, HEAD and operation journals are reread at the defined boundaries.

These operations also verify earlier approved generations, because they use records of those generations:

- receipt reissue ([REQ-F01-202](#req-f01-202))
- local epoch restoration ([REQ-JRN-001](runtime-spec.md#req-jrn-001))
- scope-record history ([REQ-F01-203](#req-f01-203))
- the comparison of a User Review session from before a rework

A main-integration continuation also reads the direct predecessor ADC that its marker pins ([REQ-F01-198](#req-f01-198)). An earlier ADC never authorizes a new operation.

<a id="req-f01-167"></a>
<a id="req-f01-167-verify-authorized-historical-commit-segments-generically"></a>
<a id="932-req-f01-167-verify-authorized-historical-commit-segments-generically"></a>
### 9.35 REQ-F01-167 Verify authorized historical commit segments generically

Only the current operation's authorized base, branch, exact start/HEAD, sole-parent rule where applicable, and changed-path allowlist govern its Git boundary. Validate these live and fail closed on unexpected descendants, merge parents, path drift or remote HEAD drift. A historic commit-segment map or its relationship to old ADC pointers MUST NOT be recomputed to authorize a new write. This rule is generic for all Issues.

<a id="req-f01-170"></a>
<a id="req-f01-170-accept-every-valid-post-rework-phase-label"></a>
<a id="933-req-f01-170-accept-every-valid-post-rework-phase-label"></a>
### 9.36 REQ-F01-170 Accept every valid post-rework phase label

A completed active phase-rework generation stays valid for readers across ordinary recognized lifecycle phase labels, including verification. Require exactly one `phase:*` label and at most one `kind:*` label, which must match the Issue kind; duplicate, unknown and conflicting labels fail closed. An `attention:*` label blocks new phase mutation. A successful read does not itself authorize changing labels.

<a id="req-f01-171"></a>
<a id="req-f01-171-batch-current-adc-pointer-snapshots-without-weakening-validation"></a>
<a id="934-req-f01-171-batch-current-adc-pointer-snapshots-without-weakening-validation"></a>
### 9.37 REQ-F01-171 Batch current ADC pointer snapshots without weakening validation

The current ADC verifier MUST select the newest pointer through bounded newest-first comment-page discovery and verify only its directly named current comment. It MUST NOT perform complete before/after Issue-comment history sweeps or double-read every historical ADC. Competing current pointer publication, wrong SHA/length or mutable current-identity drift blocks. Operation-specific append-only Intent/Applied duplicate checks remain separate; they are not permission to revalidate ADC history.

<a id="req-f01-172"></a>
<a id="req-f01-172-preserve-v2-and-apply-one-exact-v3-phase-rework-generation"></a>
<a id="935-req-f01-172-preserve-v2-and-apply-one-exact-v3-phase-rework-generation"></a>
### 9.38 REQ-F01-172 Preserve V2 and apply one exact V3 phase-rework generation

Every ordinary Issue with a current approved `PASES_PHASE_REWORK_AUTH_V1` marker may append one exact V3 verification-to-requirements Intent/Applied pair for its active execution epoch. The Issue must already have that epoch, and no User Review session may exist. The pair is bound to the epoch, ADC, PR, branch, frozen base, HEAD, exact labels and fresh PASS Readiness. Old V1/V2 records remain immutable, not current authority.

The order is preflight, Intent with one-shot attempt, at most one label PUT, Applied and direct readback. A complete exact retry is NOOP; partial, ambiguous, duplicate, stale, attention-blocked or mismatched state never triggers a second write.

<a id="req-f01-173"></a>
<a id="req-f01-173-apply-one-eventpublication-window-to-v2-and-v3"></a>
<a id="936-req-f01-173-apply-one-eventpublication-window-to-v2-and-v3"></a>
### 9.39 REQ-F01-173 Apply one event/publication window to V2 and V3

Each V2 or V3 rework Intent and Applied record must be published 0 to 300 seconds after its event time, for every Issue. Both times are canonical UTC values that end in `Z`. The publication time is the `created_at` of the GitHub comment. In addition, a V2 record is accepted only when the current ADC pins its exact ID and digest. Preserve all existing record bytes and treat a complete pair as read-only; do not rewrite records or issue another Intent, Applied, or label update.

<a id="req-f01-174"></a>
<a id="req-f01-174-validate-the-immutable-v3-origin-and-active-pair"></a>
<a id="937-req-f01-174-validate-the-immutable-v3-origin-and-active-pair"></a>
### 9.40 REQ-F01-174 Validate the immutable V3 origin and active pair

The immutable V3 origin is verified from canonical local epoch/attachment state and its directly addressed origin Applied carrier. Newest-first post-origin comment reads collect both V3 Intent and Applied records through that immutable origin. The reader returns a Phase generation only when there are no rework records or exactly one ordered, complete, matching Intent/Applied pair.

An unmatched Intent (including one newer than a prior Applied), duplicate, wrong epoch/owner/branch, body-digest mismatch, order anomaly, missing origin, malformed page or comment-count drift blocks before Phase evidence, readiness, or ordinary Phase advance can write. Bind repository, Issue, owner, frozen base, branch and epoch hashes to the current subject. Do not search approved predecessor ADC history for the origin. A complete matching active generation is read-only; no blocked state may trigger a repeated POST or label update.

<a id="req-f01-175"></a>
<a id="req-f01-175-bound-the-successor-commit-and-phase-continuation"></a>
<a id="938-req-f01-175-bound-the-successor-commit-and-phase-continuation"></a>
### 9.41 REQ-F01-175 Bound the successor commit and Phase continuation

After a phase continuation, the gates stay sequential: Verification, Acceptance, Self-Audit, Independent Review, and Readiness. A User Review session starts only after a current PASS at `verification`, and it stays pending without explicit user approval. Only the current approved ADC and the live PR, branch, and HEAD give authority. A main-integration marker sets its own commit and path limits ([REQ-F01-181](#req-f01-181) and [REQ-F01-198](#req-f01-198)).

<a id="req-f01-176"></a>
<a id="req-f01-176-reuse-exact-verified-adc-ranges-within-one-command"></a>
<a id="939-req-f01-176-reuse-exact-verified-adc-ranges-within-one-command"></a>
### 9.42 REQ-F01-176 Reuse exact verified ADC ranges within one command

Nested readers may reuse an exactly verified current ADC for the same GitHub client, normalized repository, Issue and pointer. A current pointer change or write invalidates that proof. Mutable Issue, PR, labels, HEAD and journal readback is not cached. An operation that verifies earlier generations ([REQ-F01-166](#req-f01-166)) may reuse them only within the same command. A cache never replaces a required validation.

<a id="req-f01-177"></a>
<a id="req-f01-177-bound-github-api-child-execution"></a>
<a id="940-req-f01-177-bound-github-api-child-execution"></a>
### 9.43 REQ-F01-177 Bound GitHub API child execution

Every `gh api` child started by `runtime/p_ases/github.py` MUST have a finite 30-second timeout. Timeout handling MUST terminate and reap the child, raise a sanitized `GitHubError` that identifies the HTTP operation and timeout, and exclude credentials, authorization headers, request payloads, and raw stderr from errors or output. Existing status-code extraction, response validation, and no-blind-retry behavior remain in force.

<a id="req-f01-178"></a>
<a id="req-f01-178-parse-the-current-continuation-marker-by-schema"></a>
<a id="941-req-f01-178-parse-the-current-continuation-marker-by-schema"></a>
### 9.44 REQ-F01-178 Parse the current continuation marker by schema

Each marker in the current approved ADC is parsed by its declared schema, not by a hard-coded Issue number, comment ID, digest, or commit list. Its fields and its current subject must be consistent. Historic marker versions remain immutable bytes and are never interpreted as current authority. Malformed, unknown or ambiguous current markers block before writes.

<a id="req-f01-179"></a>
<a id="req-f01-179-share-history-validation-across-nested-lifecycle-readers"></a>
<a id="942-req-f01-179-share-history-validation-across-nested-lifecycle-readers"></a>
### 9.45 REQ-F01-179 Share history validation across nested lifecycle readers

Issue advancement, Phase evidence, the current epoch, phase rework, PRBinding, owner authorization, and delivery use the current approved ADC to authorize an operation. Only the operations of [REQ-F01-166](#req-f01-166) verify earlier generations, and never as a fallback. Directly referenced operation Intent, Applied, receipt, feedback and one-shot journal evidence retain exact readback and anti-replay semantics. No old ADC or prior owner decision is silently promoted to a current approval.

<a id="issue-79-bounded-verification-correction-requirements"></a>
<a id="integration-rework-recovery-and-edit-scope"></a>
## 10 Integration, rework, recovery, and edit scope

<a id="req-f01-180"></a>
<a id="req-f01-180-frozen-origin-and-effective-base"></a>
<a id="9118-req-f01-180-keep-the-frozen-origin-and-effective-base-distinct"></a>
<a id="req-f01-180-keep-the-frozen-origin-and-effective-base-distinct"></a>
### 10.1 REQ-F01-180 Keep the frozen origin and effective base distinct

The execution epoch keeps its frozen origin A unchanged when the PR targets a later effective base B. PRBinding V6 records the frozen base, effective base, active epoch digest, and main-integration evidence Comment ID and digest. PRBinding V7 records the proof of an initial PR base instead. Canonical bytes of the earlier versions remain unchanged. Main integration evidence is a distinct typed proof and MUST NOT be interpreted as Activation current-base evidence.

<a id="req-f01-181"></a>
<a id="req-f01-181-exact-main-integration-authorization"></a>
<a id="9119-req-f01-181-bind-one-exact-main-integration-authorization"></a>
<a id="req-f01-181-bind-one-exact-main-integration-authorization"></a>
### 10.2 REQ-F01-181 Bind one exact main integration authorization

The current approved ADC contains exactly one canonical PASES_MAIN_INTEGRATION_AUTH_V3 marker. It authorizes the exact repository, Issue, epoch, predecessor ADC and Binding, effective-base edge, PR, branch, merge commit, ordered parents, tree, path sets, edit allowlist, and authorized starting HEAD. It fixes the descendant commit and path policies. New evidence is PASES_MAIN_INTEGRATION_EVIDENCE_V2 and binds the directly verified current ADC comment ID and SHA-256, marker digest, operation ID, and predecessor proof reference.

<a id="req-f01-182"></a>
<a id="req-f01-182-validate-integration-evidence-read-only"></a>
<a id="9120-req-f01-182-validate-integration-evidence-read-only"></a>
### 10.3 REQ-F01-182 Validate integration evidence read-only

The historical validator follows each exact evidence-comment and predecessor-Binding reference and recomputes merge parent order, ancestry, tree identity, upstream paths, and integrated paths from Git objects. It retains each edge's ADC comment ID/SHA-256 and marker digest as opaque provenance fields, but never fetches, parses, or revalidates a superseded ADC body or marker.

Current operation authorization uses the current approved ADC and its marker. A continuation also reads the direct predecessor ADC that its marker pins, and the source ADC of the evidence when that is another ADC ([REQ-F01-198](#req-f01-198)). The current resolver separately checks the latest proof against the live PR identity, association, base, branch, Binding, and HEAD ancestry. Evidence V1 remains read-only history; new operations use Evidence V2. Any mismatch, ambiguity, duplicate, or competing evidence fails closed without mutation.

<a id="req-f01-183"></a>
<a id="req-f01-183-write-main-integration-once"></a>
<a id="9121-req-f01-183-write-main-integration-records-once"></a>
<a id="req-f01-183-write-main-integration-records-once"></a>
### 10.4 REQ-F01-183 Write main integration records once

The writer requires a generic active epoch, one OPEN non-draft same-repository PR, execution or verification Phase, no User Review session for the exact PR HEAD, and a clean worktree. It creates or exactly recovers the Issue evidence comment, then appends PRBinding V6, then WorkCheckpoint V3. Each write uses create-only or append-only semantics and is followed by direct/list/direct readback. A complete retry writes nothing; partial recovery may add only a missing record after exact same-subject readback. The same operation ID cannot be rebound to a different subject.

<a id="req-f01-184"></a>
<a id="req-f01-184-share-the-effective-base-resolver"></a>
<a id="9122-req-f01-184-share-one-verified-effective-base-resolver"></a>
<a id="req-f01-184-share-one-verified-effective-base-resolver"></a>
### 10.5 REQ-F01-184 Share one verified effective-base resolver

PR ensure, PRBinding history and successor validation, Verification, Acceptance, Readiness, Final Delivery, merge preflight, and User Review start use the same current resolver for the latest proof. Historical edges are validated separately from live state. An unapproved PR base change or missing proof blocks each path.

<a id="req-f01-185"></a>
<a id="req-f01-185-bind-checkpoints-verification-and-delivery"></a>
<a id="9123-req-f01-185-bind-checkpoints-verification-and-delivery"></a>
### 10.6 REQ-F01-185 Bind checkpoints, Verification, and delivery

WorkCheckpoint V3 includes the latest main-integration evidence and PRBinding V6 digests in its generic artifact list. Verification and Readiness bind the exact latest proof digest in their generic evidence digest fields. `PASES_FINAL_DELIVERY_V4` records the effective base and the integration digest. `PASES_FINAL_DELIVERY_V5` records the effective base and the digest of the initial base proof from PRBinding V7. One record never holds both digests. Existing Final Delivery V1–V3 canonical bytes and behavior remain unchanged.

<a id="req-f01-186"></a>
<a id="req-f01-186-require-separate-authorization-for-future-base-changes"></a>
<a id="9124-req-f01-186-require-separate-authorization-for-later-base-changes"></a>
<a id="req-f01-186-require-separate-authorization-for-later-base-changes"></a>
### 10.7 REQ-F01-186 Require separate authorization for later base changes

Every integration edge needs its own marker in the then-current approved ADC. The first edge uses V4→V6; a successor edge uses V6→V6 and binds the exact predecessor proof. Its old base is derived from that proof. The current AUTH_V3 marker authorizes only A→B and does not authorize another merge, PR-base mutation, Phase mutation, or future transition.

<a id="req-f01-187"></a>
<a id="req-f01-187-resolve-current-base-without-changing-activation"></a>
<a id="9125-req-f01-187-resolve-the-effective-base-without-changing-activation"></a>
<a id="req-f01-187-resolve-the-effective-base-without-changing-activation"></a>
### 10.8 REQ-F01-187 Resolve the effective base without changing Activation

Effective-base resolution combines the live PR base ref, the immutable evidence chain, latest PRBinding, and current HEAD ancestry. Historical edges use their pinned immutable facts; only the latest proof is checked against the live PR base and HEAD. The frozen origin A remains immutable. The Activation-specific current_base.py contract is unchanged.

<a id="req-f01-188"></a>
<a id="req-f01-188-block-invalid-integration-before-writing"></a>
<a id="9126-req-f01-188-block-invalid-integration-before-writing"></a>
### 10.9 REQ-F01-188 Block invalid integration before writing

The integration writer is Issue-neutral and contains no Issue-number special case. Wrong repository, PR association, branch, base, epoch, duplicate or missing Binding, competing evidence, broken predecessor proof, dirty worktree, wrong merge parent/tree/path set, unapproved descendant, or an exact-HEAD User Review session blocks before the first write. Owner Recovery separately requires an exact Owner Authorization plan, subject/scope, one-use limit, path and Phase scope, expiry, and prohibited-operation list; it grants no GitHub or privileged authority.

<a id="req-f01-189"></a>
<a id="req-f01-189-enforce-the-exact-edit-allowlist"></a>
<a id="9127-req-f01-189-enforce-the-exact-edit-allowlist"></a>
### 10.10 REQ-F01-189 Enforce the exact edit allowlist

Runtime path counts and digests are derived from the current marker and Git. The operation accepts only paths within the exact ADC allowlist, with no rename or deletion, then verifies the final path-set digests. New generated mirrors are created only by the distribution builder.

<a id="req-f01-190"></a>
<a id="req-f01-190-test-the-complete-integration-lifecycle"></a>
<a id="9128-req-f01-190-test-the-complete-integration-lifecycle"></a>
### 10.11 REQ-F01-190 Test the complete integration lifecycle

Focused tests cover real-Git A→B→C ancestry, V4→V6→V6 successor proof, exact-head descendant and path policy, historical/current resolver separation, missing Binding, ADC mismatch, active User Review, direct/list/direct recovery, exact NOOP, safe partial resume, ambiguous writes, and no fabricated PASS or extra privileges. All requirements have current REQ/DES/ORA/TST traceability.

<a id="req-f79-001"></a>
<a id="req-f79-001-bounded-phase-correction"></a>
<a id="101-req-f79-001-bounded-phase-correction"></a>
### 10.12 REQ-F79-001 Bounded phase correction
Normal `advance` never accepts an unconditional backward edge. Only `issue verification-rework` may take an ordinary Issue from verification to execution using current in-scope blocking category-A or a live-recomputed failed mandatory Verification result, never an uncorroborated synthetic FAIL receipt, before User Review starts. B/C/D alone are not correction authority.

<a id="req-f79-002"></a>
<a id="req-f79-002-immutable-correction-history"></a>
<a id="102-req-f79-002-immutable-correction-history"></a>
### 10.13 REQ-F79-002 Immutable correction history
A GitHub-authenticated owner/collaborator's canonical Intent and Applied records bind Issue, approved ADC, frozen Binding, PR/head/base, active Phase receipt, current Verification Plan, exact evidence, and complete label sets. Public outsider comments are not state. Historical trusted authors are checked against their GitHub-recorded author association, not the current caller token, so executor handoff preserves all cycles; a collaborator may recover a predecessor's pending Intent with its own authenticated Applied author identity.

An unknown GitHub response permits only verified, write-free readback/recovery, never blind replay.

<a id="req-f79-003"></a>
<a id="req-f79-003-current-head-progress-and-evidence"></a>
<a id="103-req-f79-003-current-head-progress-and-evidence"></a>
### 10.14 REQ-F79-003 Current-HEAD progress and evidence
At most three completed corrections per ADC generation. Pending Intent blocks ordinary execution-to-verification, and a completed correction requires a new descendant HEAD before re-verification. Verification, Acceptance, Self-Audit, independent review, CI, Readiness and User Review must all be regenerated for that HEAD; no cross-HEAD PASS cache.

<a id="req-f79-004"></a>
<a id="req-f79-004-review-triage"></a>
<a id="104-req-f79-004-review-triage"></a>
### 10.15 REQ-F79-004 Review triage
A is an explicit ADC violation, B a material ADC ambiguity, C a new requirement, and D optional improvement. Unresolved A/B block, a C blocks only when its current acceptance/security impact is specifically designated, and D never blocks by its severity. A finding that stays unresolved in a `PASS` result needs the reason that [REQ-GRD-007](runtime-spec.md#req-grd-007) requires.

If every required review unit passes and no unresolved blocking A/B/triaged C exists, a V3 FAIL or CONCERNS verdict is inconsistent and MUST be rejected rather than used to block Readiness; reviewers must correct the raw result without fabricating a PASS. Findings cite a relevant obligation, reachable failure or observation; legacy review schemas remain byte-compatible.

<a id="req-f79-005"></a>
<a id="req-f79-005-user-review-boundary"></a>
<a id="105-req-f79-005-user-review-boundary"></a>
### 10.16 REQ-F79-005 User Review boundary
A started User Review session, including interrupted startup, prohibits verification rework; outsider Issue comments imitating reserved User Review schema markers are ignored, while only authenticated canonical owner carriers bind remote decisions; generic continuation or APPROVED is not edit/push permission. Only exact authenticated CHANGES_REQUESTED enters the existing User Review rework route. Previous review evidence is not reused after HEAD change.

<a id="req-f79-006"></a>
<a id="req-f79-006-explicit-ordinary-merge-authority"></a>
<a id="106-req-f79-006-explicit-ordinary-merge-authority"></a>
### 10.17 REQ-F79-006 Explicit ordinary merge authority
A normal PR_MERGE plan requires verified current Final Delivery, a distinct exact-HEAD owner grant, approved PR head/base (ref and SHA), merge method, closure association, and exact final-delivery subject/digest. Only the repository default branch is an eligible ordinary auto-close merge target. At planning and immediately before the one merge attempt, check PR title, all PR commit messages, GitHub computed closing-Issue references and target cross-reference metadata: unknown or foreign closing targets MUST block; commit-list identity is frozen in the owner plan.

After merge, the exact target Issue MUST read back CLOSED; an OPEN Issue is incomplete and must not be reported as MERGED, with only read-only recovery allowed. Reject base or gate drift before the single merge attempt and in post-merge readback. Verified owner PR_MERGE carrier comments are technical authorization evidence rather than new human User Review questions; user-authored normal comments and outsider forgeries remain in the complete feedback surface.

The owner may give this grant with the approval of User Review only when its request named this exact merge ([REQ-APR-003](runtime-spec.md#req-apr-003)).

<a id="req-f79-007"></a>
<a id="req-f79-007-contract-and-distribution-synchronization"></a>
<a id="107-req-f79-007-contract-and-distribution-synchronization"></a>
### 10.18 REQ-F79-007 Contract and distribution synchronization
The current implementation authority is the approved ADC, not a separate Implementation Contract approval. Runtime CLI/Skills, normative specification/design, independent Oracles and generated OpenAI/Claude/Antigravity distributions must agree; historical evidence remains immutable.

<a id="req-f01-191"></a>
<a id="req-f01-191-create-a-read-only-generic-owner-recovery-plan"></a>
### 10.19 REQ-F01-191 Create a read-only generic Owner Recovery plan

`recovery plan` records the exact available repository, Issue, PR, branch, HEAD, base, epoch, Phase, complete labels, ADC pointer, blockers, allowed paths, target Phase, expiry, one-use limit, and prohibited operations. It does not require Verification, Acceptance, Review, or Readiness evaluators to PASS. Unavailable facts are marked unavailable; an unstable target identity cannot be used for a write.

<a id="req-f01-192"></a>
<a id="req-f01-192-revalidate-owner-recovery-before-writing"></a>
### 10.20 REQ-F01-192 Revalidate Owner Recovery before writing

`recovery apply` requires the exact canonical OWNER_RECOVERY plan and Owner Decision, exact subject and scope digests, unexpired one-use authorization, target Phase and paths, and unchanged live subject. It blocks on any drift before a write and cannot grant GitHub permissions, merge, Ruleset/Admin, Activation, Issue close, release, or tag authority.

<a id="req-f01-193"></a>
<a id="req-f01-193-journal-recovery-operations-at-most-once"></a>
### 10.21 REQ-F01-193 Journal Recovery operations at most once

Each Recovery has one canonical operation ID and append-only Intent/Applied records with direct/list/direct readback. A nonblocking OS lock permits only one local writer for that operation ID at a time; competing writers stop before GitHub mutation, and process exit releases the lock without deleting the durable attempt history. The current-epoch reader rejects all unmatched Recovery records by default. Only the locked writer may read through one newest unmatched Intent when it matches that exact operation ID; the Intent remains pending and does not change the active root.

Exact completed operations become read-only NOOPs. A uniquely evidenced partial operation may resume only the missing step; ambiguous POST/PUT outcomes are never retried and attempt history is retained.

<a id="req-f01-194"></a>
<a id="req-f01-194-represent-recovery-as-a-new-active-start"></a>
### 10.22 REQ-F01-194 Represent Recovery as a new active start

A Recovery Applied record is a distinct current-epoch reader input that identifies a new authorized execution start and Phase re-entry. It preserves the active epoch, immutable origin, historical Binding, and all old receipts; it does not create a normal Phase receipt or reconstruct a Binding.

<a id="req-f01-195"></a>
<a id="req-f01-195-keep-recovery-authority-separate-from-quality-gates"></a>
### 10.23 REQ-F01-195 Keep Recovery authority separate from quality gates

RECOVERY_AUTHORIZED and NOT_RUN remain separate from normal Phase receipt, Verification, Acceptance, Self-Audit, Independent Review, Readiness, and User Review PASS. Existing User Review history is retained; a changed subject requires fresh exact-subject evidence and a fresh session.

<a id="req-f01-196"></a>
<a id="req-f01-196-test-recovery-failures-and-boundaries"></a>
### 10.24 REQ-F01-196 Test Recovery failures and boundaries

Tests cover live gate failure, active epoch and deferred-close association, missing Binding, ADC mismatch, Phase re-entry, retry limit, unauthorized actor, plan/subject/path/HEAD drift, ambiguous write, exact partial resume, NOOP, no fabricated PASS, and no extra privileges.

<a id="req-f01-197"></a>
<a id="req-f01-197-repair-adc-predecessors-for-ordinary-issues"></a>
### 10.25 REQ-F01-197 Repair ADC predecessors for ordinary Issues

ADC_SUPERSEDE predecessor repair is available to every canonical ordinary Issue: an open same-repository non-PR Issue of kind single or child by [REQ-KIND-001](#req-kind-001), excluding bootstrap Issues and the special #57/#63 routes. The read-only repair observation and exact successor bytes, plan digest, and approval-scope digest remain bound through Owner Decision and publication. Missing or mismatched predecessor comments are repairable only when the current approved pointer record is valid and owner-authored, and direct/list/direct observations agree.

Malformed, duplicated, competing, incomplete, changed, or unauthorized subjects fail before any write.

<a id="req-f01-198"></a>
<a id="req-f01-198-separate-historical-and-current-integration-scopes"></a>
### 10.26 REQ-F01-198 Separate historical and current integration scopes

The continuation marker of the current ADC states its own path scope, path count, and digest. The scope of an earlier `PASES_MAIN_INTEGRATION_AUTH_V3` marker stays evidence for the earlier integration only, and never becomes the current edit allowlist.

The continuation marker also binds its direct predecessor ADC and the current PR, base, branch, epoch, evidence, and Binding. Continuation may reuse the existing Integration Evidence V2 and append only an exact current PRBinding V6 successor and WorkCheckpoint; it does not authorize a merge, new evidence comment, Phase transition, or Issue mutation.

<a id="req-f01-199"></a>
<a id="req-f01-199-use-direct-predecessor-pins-and-canonical-recovery"></a>
### 10.27 REQ-F01-199 Use direct predecessor pins and canonical Recovery

A successor ADC inherits timestamp pins only byte for byte from its direct predecessor. No reader goes back to an older ADC for them. Recovery uses `recovery plan` and `recovery apply` with a separate `OWNER_RECOVERY` decision, and creates no Phase receipt or quality PASS. Earlier Recovery events, the epoch, and Phase evidence stay unchanged.

<a id="req-f01-200"></a>
<a id="req-f01-200-preflight-adc-scope-before-owner-authorization"></a>
### 10.28 REQ-F01-200 Preflight ADC scope before owner authorization

Before an ADC_APPROVE or ADC_SUPERSEDE owner plan is created or committed, the runtime MUST inspect the exact candidate bytes and every requirement ID they declare. For each requirement, it MUST consider every matching row in docs/testing/traceability.md and resolve the specification, design, independent Oracle, test case, executable test source, and runtime implementation-module paths. The candidate MUST provide a requirement path map and path-impact classification that closes those dependencies.

A new Issue-specific requirement that has no committed traceability row may use its explicit candidate mapping as the pre-approval plan; READY later requires the committed row, anchors, and sources to match.

The read-only preflight MUST report candidate SHA-256, source HEAD, mapped paths, and missing or inconsistent items. Missing links, anchors, executable sources, or module mappings block plan creation and publication before a GitHub write. Every mapped runtime module MUST resolve to a recognized path in the implementation-module declaration of each owning Design anchor; malformed or empty declarations cannot satisfy a nonempty approved module map. The authorization plan binds the deterministic report digest and source HEAD.

Publication reruns preflight against the same candidate bytes and rejects drift. Previously approved ADC generations remain immutable; the new mapping format is not a reason to republish an existing approval.

<a id="req-f01-201"></a>
<a id="req-f01-201-enforce-approved-editable-path-scope"></a>
### 10.29 REQ-F01-201 Enforce approved editable path scope

An ADC classifies each affected path exactly once as edit or read-only and gives a reason. The edit set and Exact changes list MUST match, and read-only dependencies MUST not appear in Exact changes. A newer ADC MAY declare bounded implementation path families with protected exclusions. For such an ADC, the approved edit set is the exact initial edit set plus edit entries in a complete, valid implementation-scope record chain. Each added path MUST have a plan comment before it is edited and an applied comment after a clean commit; the completion record MUST match the exact Git diff.

Each artifact role MUST match its path type: specification, design, Oracle, test-source, and runtime-module paths use their corresponding traceability role, while auxiliary roles are restricted to their corresponding workflow, distribution, documentation, status, adapter, or tool roots. A generic auxiliary role cannot authorize a specification, design, testing, test-source, or runtime-module path. Paths outside a boundary, protected paths, and any path classified read-only by the ADC or an earlier record cannot be registered as edits.

Missing, duplicated, conflicting, unclassified, or unsupported paths fail closed. For a previously approved ADC without these tables, the runtime derives editable paths from its immutable Exact changes section and read-only paths only from explicit read-only declarations in its immutable Artifact impact section; ambiguous legacy text blocks.

For a bound worktree, the runtime compares every committed changed path from ExecutionBinding.initial_head_sha through the exact current HEAD with the current approved edit set. Read-only, unclassified, and unapproved changes block before Verification acceptance, transition to phase:verification, and Readiness. Dirty or ambiguous source state also blocks. The audit is read-only and does not change files, comments, pointers, labels, or phase state.

<a id="req-f01-202"></a>
<a id="req-f01-202-re-establish-predecessor-receipts-for-a-successor-adc"></a>
### 10.30 REQ-F01-202 Re-establish predecessor receipts for a successor ADC

After a successor ADC is approved and the current generation is appended to the frozen work binding, issue phase-reissue MAY append the missing current-generation receipt chain through the Issue's already reached Phase. It MUST verify the open ordinary Issue, current approved ADC, binding, branch, exact committed HEAD, Phase, and complete ADC/Phase histories. It searches verified earlier ADC generations newest to oldest for a complete valid historical receipt chain through the live Phase. An intermediate successor generation may have no receipt chain.

Historical receipts prove only that the Phase was previously reached; they never satisfy the current ADC generation.

For an ADC with implementation boundaries, newly written receipts use `PASES_PHASE_DECISION_V3`; its nullable Phase-restart identity, Binding SHA-256, per-edge scope-record SHA-256, and source commit are part of the exact receipt subject. V1/V2 receipts remain valid immutable historical evidence but cannot satisfy a new V3 subject. New receipts bind to the current ADC comment/SHA, current Phase generation when applicable, exact source commit, immutable binding digest, and digest of only the completed scope records relevant to the receipt's covered REQs and artifact roles.

Old current-ADC receipts at earlier commits remain immutable history; they cannot satisfy a current-HEAD chain. A new receipt generation is identified by its complete subject, so an earlier partial/stale chain can be superseded by a fresh append-only chain without editing or duplicating its own subject. Exact retries are read-only; a confirmed partial chain for the exact current subject resumes only its missing suffix.

Malformed, duplicated, edited, deleted, conflicting, or ambiguous history; no complete earlier chain; subject drift; or an ambiguous write blocks further writes and leaves the Phase labels unchanged.

<a id="req-f01-203"></a>
<a id="req-f01-203-record-bounded-implementation-scope"></a>
### 10.31 REQ-F01-203 Record bounded implementation scope

Finalize uses the exact current HEAD as its evidence commit. The planned basis must be its ancestor, the worktree must be clean, and the full basis-to-HEAD changed-path set must equal the planned edit paths.

Provide the exact commands `python -m p_ases issue scope-record prepare ISSUE --plan FILE --root PATH [--repo OWNER/NAME]`, `python -m p_ases issue scope-record finalize ISSUE --plan-comment-id ID|auto --root PATH [--repo OWNER/NAME]`, and read-only `python -m p_ases issue scope-record verify ISSUE --root PATH [--repo OWNER/NAME]`. Prepare requires a clean worktree at the exact basis HEAD, current approved ADC generation, immutable binding and branch, a verified record predecessor, and entries containing an approved REQ, artifact role, one exact repository path, edit/read-only class, and reason.

Each role MUST match its designated path type before a plan comment can be written. Prepare validates all completed record entries against the effective map at the basis; new core specification, design, testing, test-source, and runtime-module entries MUST resolve to exact traceability targets at their evidence commit, which may include the planned traceability or Design changes. Finalize MUST perform that complete validation before appending the Applied record.

Current-worktree audit and Phase artifact collection MUST use the same effective mapping of the approved ADC plus all completed entries, including read-only and auxiliary role/path classifications. Historical V1 comments remain immutable and retain their original structural checks at their original evidence commits; V1 paths participate in effective mapping at a later basis, audit, or Phase subject when committed traceability files resolve them. The completed ready receipt digest MUST include every verified role relevant to its covered REQs.

New writes use canonical `PASES_IMPLEMENTATION_SCOPE_PLAN_V2` and `PASES_IMPLEMENTATION_SCOPE_APPLIED_V2` comments; the plan includes an unpredictable nonce, and every evidence commit MUST end with `PASES-Scope-Plan: COMMENT_ID` and `PASES-Scope-Nonce: NONCE` trailers. History verification also requires immutable GitHub plan creation time to precede every evidence commit and every completed evidence commit to be an ancestor of the current audit HEAD, with a continuous basis/evidence chain from the immutable Binding start.

Scope-record readers MUST ignore comments from verified nonpublishers before parsing their bodies; malformed trusted records, unavailable or inconsistent publisher identity/permissions, edited comments, cross-Issue comments, or differing direct/list/direct observations MUST fail closed. Writers MUST verify current publishing permission before any comment write. Scope-record writes do not write an Owner Decision, ADC pointer, Phase receipt, or label.

Finalize requires the planned basis to be an ancestor of the exact current HEAD, a clean worktree, exact equality between committed changed paths and planned edit entries, unchanged read-only entries, required generated-output provenance, and exact plan ID/nonce trailers on every evidence commit. It appends one canonical `PASES_IMPLEMENTATION_SCOPE_APPLIED_V2` comment bound to the evidence commit, plan comment/digest, and resulting record-chain digest.

Verify reads the full append-only history and checks direct/list/direct identity, canonical payloads, complete predecessor links, ADC/binding identity, boundary membership, traceability at exact basis/evidence commits for V2 records, plan-before-commit timestamp and trailer binding, exact Git diffs, and generated provenance. Exact retries do not duplicate comments; ambiguous writes block until reconciled. Records cannot change requirements, acceptance, security or authorization boundaries, compatibility promises, protected paths, non-goals, or ADC boundary families.

<a id="issue-81-standard-host-owner-authorization"></a>
<a id="owner-authorization-in-standard-hosts"></a>
## 11 Owner authorization in standard hosts

Owning Issue: [Issue #81](https://github.com/puchinya/ai-agent-workflow/issues/81)
Related design: [Workflow design](../design/workflow-design.md) and [Runtime design](../design/runtime-design.md)
Test specification: [P-ASES lifecycle tests](https://github.com/puchinya/ai-agent-workflow/blob/main/docs/testing/pases-lifecycle-tests.md) and [Runtime tests](https://github.com/puchinya/ai-agent-workflow/blob/main/docs/testing/runtime-tests.md)

<a id="req-oac-001"></a>
<a id="req-oac-001-direct-same-conversation-approval"></a>
### 11.1 REQ-OAC-001 Direct same-conversation approval

Standard Codex and Claude Code agents may invoke the one-shot `delivery owner-authorize-commit` path only after presenting the unchanged request of the exact plan ([REQ-APR-001](runtime-spec.md#req-apr-001)), then receiving the owner's direct, explicit approval for that exact subject in the same conversation. The approval is the owner's next message after the presentation, or the button of the dialog that shows the request ([REQ-APR-004](runtime-spec.md#req-apr-004)).

The runtime checks this order as defined by [REQ-GRD-001](runtime-spec.md#req-grd-001) and stops the command when it is not recorded. No dedicated server, custom host, resident process, manual GitHub comment, or SHA re-entry is required. An owner terminal is needed only when the host hooks are not available.

<a id="req-oac-002"></a>
<a id="req-oac-002-operator-reported-evidence-boundary"></a>
### 11.2 REQ-OAC-002 Operator-reported evidence boundary

The CLI cannot prove the source, role, or conversation identity of the approval. The local record of [REQ-GRD-001](runtime-spec.md#req-grd-001) shows the order of host events and prevents mistakes; it is not proof against a changed local file. Its V4 evidence records the agent/operator report as `operator_reported_cli_v1`; it is not host-attested or cryptographically signed. The agent must not invoke the CLI for assistant text, vague continuation, files, Issue comments, external posts, or any response other than the direct same-conversation user approval.

A malicious or misbehaving agent with CLI access is outside this boundary. Host-attested evidence remains the separate scope of Issue #45.

<a id="req-oac-003"></a>
<a id="req-oac-003-exact-plan-and-live-subject-validation"></a>
### 11.3 REQ-OAC-003 Exact plan and live subject validation

The commit path consumes the exact canonical plan and operation subject files. Before the first mutation it revalidates clean source HEAD, repository and owner IDs, authenticated GitHub actor ID, target Issue/PR/ADC/User Review subject, plan bytes and approval-scope digest, current Phase and ADC pointer where applicable, and every existing operation-specific gate. Stale, mismatched, incomplete, or unauthorized state blocks before a dependent write.

GitHub API access continues only through `runtime/p_ases/github.py`; source-repository object transfer continues only through the existing Git boundary ([REQ-OAC-014](#req-oac-014)).

<a id="req-oac-004"></a>
<a id="req-oac-004-separate-operation-authority-and-versioned-carriers"></a>
### 11.4 REQ-OAC-004 Separate operation authority and versioned carriers

For an ordinary Issue, initial ADC publication uses `ADC_APPROVE` only when no pointer exists; a later publication uses `ADC_SUPERSEDE` bound to the exact approved predecessor. `USER_REVIEW`, `USER_REVIEW_REWORK`, `PR_MERGE`, `ADC_POINTER_REPAIR`, `ISSUE_CLOSE`, `OWNER_EXCEPTION_CONTINUE`, `OWNER_EXCEPTION_COMPLETE`, and `OWNER_RECOVERY` are separate one-time plans and decision records. An approval of User Review authorizes a merge only under [REQ-APR-003](runtime-spec.md#req-apr-003), and PR_MERGE still requires the full current Final Delivery gate.

For an ordinary Issue, each of these decisions outside User Review uses `PASES_OWNER_DECISION_V4`; User Review approval uses `PASES_USER_REVIEW_DECISION_V4`; User Review rework uses a distinct `PASES_USER_REVIEW_DECISION_V5` with `decision=CHANGES_REQUESTED`. The operation `USER_REVIEW_REWORK_RECOVERY` is a compatibility route ([REQ-OAC-008](#req-oac-008)). Each operator-reported carrier uses `operator_reported_cli_v1` and is stored on its target Issue.

Preserve V1/V2/V3/V4/V5 bytes and meanings, and do not combine ADC, User Review, merge, Ruleset, Admin, or Activation authority. [REQ-APR-003](runtime-spec.md#req-apr-003) defines the only combined approval.

<a id="req-oac-005"></a>
<a id="req-oac-005-single-use-writes-and-recovery"></a>
### 11.5 REQ-OAC-005 Single-use writes and recovery

Each exact plan authorizes one operation at most once. The writer performs direct/list/direct exact readback. An ambiguous outcome is reconciled with reads only; a possibly successful POST, PUT, or merge is never repeated. Duplicate, edited, deleted, gapped, replayed, stale, wrong-actor, wrong-subject, or externally posted approval evidence fails closed without the dependent write.

The comparison of two reads uses the stable identity of a GitHub user: the ID, the login, and the type. An avatar URL and other display data are not identity, and a change of them does not block.

<a id="req-oac-006"></a>
<a id="req-oac-006-standard-host-availability"></a>
### 11.6 REQ-OAC-006 Standard-host availability

The route is available through the standard Codex and Claude Code host instructions and behaves identically for the same exact plan. Both packages ship the hooks that record the approval order. A host without active hooks uses the owner's terminal command. Antigravity is outside this route and ships no hooks. A NOT RUN host is never described as validated. Mocks are not real-host evidence.

<a id="req-oac-007"></a>
<a id="req-oac-007-exact-user-review-rework-decision"></a>
### 11.7 REQ-OAC-007 Exact User Review rework decision

The V5 carrier can follow an approval of the same session, or it can be the first decision of the session. An earlier approval stays in the carrier history.

During re-evaluation, retain the exact directly verified V5 Issue-comment event in the evaluation snapshot so actor, body digest, and timestamp checks can match it. Exclude only that control event from the feedback digest.

In `solo_owner` mode, `USER_REVIEW_REWORK` requires direct same-conversation approval of one exact plan. Its V5 `CHANGES_REQUESTED` carrier binds the ordinary Issue, PR and reviewed HEAD, session ADC and current ADC pointer, PASS Readiness, immutable session, full pre-decision feedback digest, remediation targets, and scope digest. The ADC of the session must be the current ADC. The remote branch HEAD must be the local source HEAD and the HEAD of the session.

Select remediation targets only from owner-authored feedback created or last edited after the immutable session began. When the session already has an approval, the start is the creation time of that approval. Keep older comments in the full feedback digest as history, exclude the exact approval carrier, and block plan creation when no target remains.

The standard Codex CLI reports the authenticated owner action through `operator_reported_cli_v1`; a formal review on the owner's own PR or a free-form Issue/PR comment is not a substitute. `user-review sync/status` selects V5 only after complete direct/list/direct history, actor, predecessor, edit/deletion, plan/session/subject, feedback snapshot, and thread checks pass. A valid decision may return to `execution` only from `user-review`; new scope, approval, merge, or a general Phase restart is never implied. Existing V1–V4 bytes and semantics remain unchanged.

<a id="req-oac-008"></a>
<a id="req-oac-008-legacy-recovery-compatibility"></a>
### 11.8 REQ-OAC-008 Legacy recovery compatibility

Keep #63 `ADC_SUPERSEDE` plans whose `target_issue_number` is null on their historical V3 authorization/status/read path. Keep #57/#63 and open ordinary PR_MERGE recovery on their existing V3 decision route and statuses. Use the new closed-Issue V4 recovery only for an ordinary Issue with a canonical matching merge-attempt intent, exact V4 owner decision and scope, owner-merged exact PR HEAD, and full direct/list/direct readback. All recovery paths remain read-only, perform zero GitHub writes, and never retry a possibly successful operation.

`PASES_USER_REVIEW_REWORK_RECOVERY_V1` belongs to the closed Issue #81. Readers still validate an existing record as history. Its commands always stop, and no new operation can use it.

<a id="req-oac-011"></a>
<a id="req-oac-011-exact-owner-recovery-approval"></a>
### 11.9 REQ-OAC-011 Exact Owner Recovery approval

OWNER_RECOVERY uses the existing Owner Decision V4 route and requires direct same-conversation approval of the exact canonical plan SHA, subject digest, and approval-scope digest. The in-process chat route records `operator_reported_chat_v1` only for OWNER_RECOVERY; the standard-host route uses `operator_reported_cli_v1`. Both routes bind the exact plan and authenticated owner, and the chat channel is rejected for other V4 operations ([REQ-OAC-013](#req-oac-013)). Missing, indirect, stale, or mismatched approval blocks before any Issue write.

<a id="req-oac-012"></a>
<a id="req-oac-012-recovery-authority-remains-limited"></a>
### 11.10 REQ-OAC-012 Recovery authority remains limited

An OWNER_RECOVERY decision authorizes only the operation, paths, Phase target, use limit, and expiry in its exact plan. It does not authorize PR merge, Ruleset/Admin, Setup PR merge, Activation, Issue close, release, or tag push; each remains a separate Owner Decision and operation.

<a id="req-oac-013"></a>
<a id="req-oac-013-chat-only-approval-records"></a>
### 11.11 REQ-OAC-013 Chat-only approval records

The runtime MUST create the channel `operator_reported_chat_v1`, and use it for a new application, only for `OWNER_RECOVERY`.

For `OWNER_EXCEPTION_CONTINUE` and `OWNER_EXCEPTION_COMPLETE`, both in-process entries (`execute_chat_confirmed_authorization` and `authorize_chat_confirmed_plan`) refuse before any GitHub request. These operations use the channel `operator_reported_cli_v1`, which needs the recorded presentation and answer ([REQ-GRD-001](runtime-spec.md#req-grd-001)).

An exception decision with the chat channel can exist from an earlier version. The state of its exception decides its use:

| State | Result |
|---|---|
| Not applied | The application stops. A new plan with an ordinary approval can start again. |
| Interrupted, with an Intent and no Applied record | The application stops. It cannot continue, and it cannot start again. |
| Applied | The record stays valid history, and the later merge check can use it. A repeated `recovery apply` stops instead of returning `NOOP` and changes no record. |

The runtime still reads the format of these comments, so the decision history of the Issue stays readable.

<a id="req-oac-014"></a>
<a id="req-oac-014-one-module-for-git-commands"></a>
### 11.12 REQ-OAC-014 One module for Git commands

`runtime/p_ases/git.py` MUST be the only runtime module that starts a Git command. Another module calls a function of `git.py`. The fixed verification command `git diff --check` in `gate_policy.py` is data for the verification runner, not a call of that module.

<a id="issue-85-isolated-consumer-acceptance-and-documentation"></a>
<a id="isolated-consumer-acceptance"></a>
## 12 Isolated consumer acceptance

This section defines the portable host procedure and acceptance evidence for the generic Owner Exception and Recovery runtime in [Runtime and CLI Specification](runtime-spec.md#issue-85-owner-exception-and-recovery). It adds no authority to production repositories.

<a id="req-e2e-001"></a>
<a id="req-e2e-001-isolated-two-issue-consumer-acceptance"></a>
### 12.1 REQ-E2E-001 Isolated two-Issue consumer acceptance

Acceptance uses an isolated consumer or test repository and at least two distinct ordinary Issue/PR pairs. A consumer repository with `solo_owner` uses an Activation that skips the Ruleset (V3), because the administrator login works only for `puchinya/ai-agent-workflow` ([REQ-F01-014](#req-f01-014)). When GitHub permits the Ruleset reads, such a repository cannot start this Activation. Each Activation setup or update is separately Owner-authorized for its exact repository, plan, and subject. The scenarios cover ordinary Recovery; repair of a damaged ADC comment with a valid pointer; rejection and separately authorized append-only repair of a damaged pointer; exception continuation; exception completion with merge and without merge; and normal Delivery.

The normal Codex and Claude Code paths each use an approved ADC and reach a newly verified current-head Verification, Acceptance, Independent Review, Readiness, and a read-back `PENDING` User Review without recording approval. All actions use canonical P-ASES plans and records. The test does not append evidence to a closed Issue, activate production policy, or use a synthetic quality PASS.

The evidence records the consumer repository ID, Issue/PR numbers, exact ADC/plan/decision IDs and digests, branch/HEAD/base, Activation evidence, readback results, host and runtime versions, and remaining gates. A host or separately authorized Activation scenario that cannot run is `UNVERIFIED`, never inferred as passed.

When Ruleset policy access is unavailable or a Ruleset write is rejected with HTTP 403, Consumer Activation asks whether to skip configuration. A rejected write requires a fresh readback showing the exact plan is unchanged. An explicit skip permits a separate setup and Activation record without claiming a verified Ruleset. Without that choice, or when the current subject or observed failure changes, setup stops. Trusted checks and human merge authorization remain required.

For an isolated Ruleset-skip V3 Setup only, the owner may explicitly select the solo-owner review option in the exact PR_MERGE plan when the owner is also the PR author. The plan records the missing independent review risk. Approval binds the repository, Issue, PR, HEAD, base and setup identity. Requested changes, unresolved threads, drift, missing evidence or GitHub protection failures still block. Post-merge Activation verifies the exact pre-merge owner decision and merge parents. Ordinary Issues and other Activation paths retain independent review requirements.

An ordinary consumer Issue may use `solo_owner` User Review and ordinary Delivery when its Gate Selection resolves to a verified Activation that selected `solo_owner` and the committed profile also selects it. The repository must be owned by a user. Its repository and owner IDs come from current GitHub metadata, and the PR author must be that owner. The production repository keeps its pinned IDs.

Independent Review, Verification, Acceptance, Self-Audit, Required Checks, the explicit User Review decision and the authorization of the merge ([REQ-APR-003](runtime-spec.md#req-apr-003)) remain mandatory. Merge readback verifies the closed Issue in the plan's own repository. Issue numbers reserved for production routes have no special merge or review routing in a consumer.

<a id="issue-85-documentation-acceptance"></a>
<a id="documentation-acceptance"></a>
### 12.2 Documentation acceptance

Specifications, designs, Oracles, tests, Skills, and the three host packages stay aligned with the approved ADC of each change ([REQ-DOC-002](documentation-tooling-spec.md#req-doc-002), [REQ-DIST-004](distribution-spec.md#req-dist-004)). Runtime-generated comment IDs, counts, and digests are read from canonical records rather than manually transcribed.

Generate `dist/**` and root marketplace JSON only with `python tools/build_dist.py`; keep OpenAI, Claude Code, and Antigravity packages independent and never edit generated outputs by hand.

<a id="issue-61-issues-without-labels"></a>
<a id="issues-without-labels"></a>
## 13 Issues without labels

A person can create an Issue on the GitHub page and start it without knowing the P-ASES labels. The labels `phase:*` and `attention:*` stay as a visible state that P-ASES maintains. The fixed routes for Issues #26 to #32, #57, and #63 and their records do not change.

<a id="req-kind-001"></a>
<a id="req-kind-001-issue-kind-from-native-relations"></a>
### 13.1 REQ-KIND-001 Issue kind from native relations

Only the native parent and Sub-issue relations of GitHub decide the kind of an Issue. An Issue without a parent and without Sub-issues is `single`. An Issue with Sub-issues and without a parent is `parent`. An Issue with a parent and without Sub-issues is `child`.

The runtime stops, and never assumes `single`, in these cases:

- The Issue has a parent and Sub-issues.
- The parent is in another repository.
- The relation data is missing or malformed.
- The Issue body contains the marker of a child from `issue split`, but the parent is not linked yet. The message names `issue split` as the step that completes the link.

The decision uses the Issue response that a command already reads. It does not add a GitHub request.

<a id="req-kind-002"></a>
<a id="req-kind-002-optional-kind-labels"></a>
### 13.2 REQ-KIND-002 Optional kind labels

Every procedure of a single, child, or parent Issue works without a `kind:*` label. P-ASES never adds such a label and never removes one.

Note: the completion of a parent Issue still works only for the closed Issue #26, with or without a label; [#146](https://github.com/puchinya/ai-agent-workflow/issues/146) decides the correction.

One existing `kind:*` label is accepted when it matches the kind from [REQ-KIND-001](#req-kind-001). A label that does not match, more than one label, or an unknown label stops the command before a GitHub write. The message names the labels to remove. `issue split` also stops before its first write when the Issue has a parent or a label that contradicts the kind `parent`.

`--kind` is optional for `issue advance` and `user-review`. A given value is only a check and must match. Records that contain a `kind:*` label stay valid, and their schemas and bytes do not change.

<a id="req-kind-003"></a>
<a id="req-kind-003-first-phase-without-a-label"></a>
### 13.3 REQ-KIND-003 First phase without a label

An open Issue without a `phase:*` label is in `requirements`. The first `issue advance` adds the label of the phase that it enters. No write exists only to add `phase:requirements`. More than one `phase:*` label or an unknown one stops the command.

The label can also be missing because someone removed it from an Issue in progress. Before a command treats a missing label as `requirements`, it reads the records of the Issue. The records from before the first transition are the ADC publication, the Gate Selection, the owner decisions about the ADC, and the receipts that leave `requirements`. A receipt from `requirements` to `ready` counts as such a record only while it names the current branch HEAD, because the later work has no receipt. Any other P-ASES record shows that the Issue already left `requirements`.

Then `issue advance`, `issue phase-evidence`, and `delivery next` stop, and the message asks for the label of the current phase. The runtime does not guess that phase and does not restore the label.

A parent Issue has no phase receipts. Without a `phase:*` label it is in `requirements`, and its first transition validates the Issue graph again.

Commands that apply only to a later phase, such as a phase restart, a rework, a main integration, or a recovery, still need the `phase:*` label. The fixed Bootstrap Issues also still need it.

<a id="req-kind-004"></a>
<a id="req-kind-004-approval-without-labels"></a>
### 13.4 REQ-KIND-004 Approval without labels

A missing label never removes the owner approval, the Gate Selection, or a check. The publication of an approved ADC for a single or child Issue needs the exact owner decision, with or without labels. When the kind cannot be decided, the publication stops before a GitHub write.
