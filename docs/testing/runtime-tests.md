<!-- agent-doc-type: test-specification -->
<!-- agent-doc-schema: 2 -->
# Runtime and CLI Test Specification

- Status: Issue #63 is OPEN at `phase:requirements`. Current approved ADC comment #6471580482 has SHA-256 `22ec1585a11d9a791eaf9b0e89baf604775e5168b3f5844a290485a7aab5d218`; its Phase V2 Intent/Applied pair is #6472026312/#6472411402. The V3 recovery generations remain #6469356263/#6469538910 and #6469619562/#6470070164. PR #64 HEAD immediately before this documentation update was `5d1267f1ba436d3681ea261372aca6ea084a757e`; it had no current-head Independent Review V2, Readiness PASS, or User Review record. These changes require fresh exact-HEAD evidence.
- Owning specification: ../specs/

The stable RT test IDs preserve the earlier traceability graph. Current CLI cases use the namespaced P-ASES routes. Procedures for APIs that the Runtime Specification marks legacy are regression conditions for retained internal behavior, not public-command compatibility requirements.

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
  - [2.20 TST-RT-020 One-time Issue #63 / PR #64 execution adoption](#220-tst-rt-020-one-time-issue-63-pr-64-execution-adoption)
    - [2.20.1 ORA-RT-020 Expected result](#2201-ora-rt-020-expected-result)
  - [2.21 TST-RT-021 Adopted epoch ADC successor refresh](#221-tst-rt-021-adopted-epoch-adc-successor-refresh)
    - [2.21.1 ORA-RT-021 Expected result](#2211-ora-rt-021-expected-result)
  - [2.22 TST-RT-022 Versioned Independent Review provenance confidence](#222-tst-rt-022-versioned-independent-review-provenance-confidence)
    - [2.22.1 ORA-RT-022 Expected result](#2221-ora-rt-022-expected-result)
  - [2.23 TST-RT-023 Independent Review result ingestion with optional host IDs](#223-tst-rt-023-independent-review-result-ingestion-with-optional-host-ids)
    - [2.23.1 ORA-RT-023 Expected result](#2231-ora-rt-023-expected-result)
  - [2.24 TST-RT-024 Strict Phase restart authorization parsing](#224-tst-rt-024-strict-phase-restart-authorization-parsing)
    - [2.24.1 ORA-RT-024 Expected result](#2241-ora-rt-024-expected-result)
  - [2.25 TST-RT-025 Issue #79 exact correction and merge boundaries](#225-tst-rt-025-issue-79-exact-correction-and-merge-boundaries)
    - [2.25.1 ORA-RT-025 Expected result](#2251-ora-rt-025-expected-result)
- [3 Issue #81 — standard-host Owner authorization runtime tests](#3-issue-81-standard-host-owner-authorization-runtime-tests)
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
  - [3.6 V5 recovery runtime coverage](#36-v5-recovery-runtime-coverage)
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
- [TST-RT-020](#tst-rt-020) — 2.20 TST-RT-020 One-time Issue #63 / PR #64 execution adoption
- [ORA-RT-020](#ora-rt-020) — 2.20.1 ORA-RT-020 Expected result
- [TST-RT-021](#tst-rt-021) — 2.21 TST-RT-021 Adopted epoch ADC successor refresh
- [ORA-RT-021](#ora-rt-021) — 2.21.1 ORA-RT-021 Expected result
- [TST-RT-022](#tst-rt-022) — 2.22 TST-RT-022 Versioned Independent Review provenance confidence
- [ORA-RT-022](#ora-rt-022) — 2.22.1 ORA-RT-022 Expected result
- [TST-RT-023](#tst-rt-023) — 2.23 TST-RT-023 Independent Review result ingestion with optional host IDs
- [ORA-RT-023](#ora-rt-023) — 2.23.1 ORA-RT-023 Expected result
- [TST-RT-024](#tst-rt-024) — 2.24 TST-RT-024 Strict Phase restart authorization parsing
- [ORA-RT-024](#ora-rt-024) — 2.24.1 ORA-RT-024 Expected result
- [TST-RT-025](#tst-rt-025) — 2.25 TST-RT-025 Issue #79 exact correction and merge boundaries
- [ORA-RT-025](#ora-rt-025) — 2.25.1 ORA-RT-025 Expected result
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

Resolution fails closed and leaves the current branch, worktree, hooks, and binding untouched.

<a id="tst-rt-006"></a>
<a id="tst-rt-006-workspace-binding"></a>
### 2.6 TST-RT-006 Workspace binding

**Setup and action:** Use `work bind` and `work recover` with valid, mismatched, and stale binding subjects. Delete or omit the immutable ExecutionBinding file and invoke `work recover`; also provide only a current branch/base tuple with no independent evidence for the original initial HEAD.

<a id="ora-rt-006"></a>
<a id="ora-rt-006-expected-result"></a>
#### 2.6.1 ORA-RT-006 Expected result

A binding is created only for the validated clean workspace and exact base; existing valid bindings are reused. `work recover` validates and checkpoints an existing immutable binding file; it never synthesizes a missing frozen tuple. Without independent evidence for the original base, branch, worktree, and initial HEAD, the workflow blocks as `BLOCKED_BINDING_PROVENANCE_MISSING` rather than inferring identity from the current branch or `main`.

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

**Setup and action:** Validate, publish, verify, and restore a bounded ADC payload with exact bytes and named comment readback.

<a id="ora-rt-008"></a>
<a id="ora-rt-008-expected-result"></a>
#### 2.8.1 ORA-RT-008 Expected result

The approved comment ID/SHA and bytes match; invalid or changed pointers fail without overwriting verified content.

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

**Setup and action:** Supply current and stale Verification, Acceptance, self-Audit, independent review, User Review, and Required Check records to the delivery gate. Cover `solo_owner` and external-reviewer modes. For `solo_owner`, make Ruleset inventory/effective-policy endpoints fail with 403 or remain unimplemented and assert Final Delivery makes no call to them. Verify normal `PASES_FINAL_DELIVERY_V3` has a null branch-policy digest and exact User Review/Required Check evidence. Verify V1 and V2 payload hashes remain unchanged. For external-reviewer mode, retain its formal GitHub review and legacy branch-protection behavior without reading Ruleset inventory. Exercise the owner merge gate with valid V1/V2/V3 results and reject malformed schema/evidence shapes. Activation tests separately retain strict failure for Ruleset/policy 403.

<a id="ora-rt-010"></a>
<a id="ora-rt-010-expected-result"></a>
#### 2.10.1 ORA-RT-010 Expected result

Delivery accepts only records bound to the same current PR HEAD and keeps missing or stale P-ASES gates visible. Ordinary Final Delivery does not read or require Ruleset state; solo-owner readiness is represented by V3 without a Ruleset-policy digest. The owner merge gate accepts valid V3 and legacy V1/V2 shapes, but GitHub remains the final branch/merge-policy enforcer. Activation retains strict Ruleset/policy verification and fails closed on 403. Final Delivery performs no merge.

<a id="tst-rt-011"></a>
<a id="tst-rt-011-failure-logging-and-cleanup"></a>
### 2.11 TST-RT-011 Failure, logging, and cleanup

**Setup and action:** Trigger process timeout, hook failure, GitHub failure, and atomic-write failure.

<a id="ora-rt-011"></a>
<a id="ora-rt-011-expected-result"></a>
#### 2.11.1 ORA-RT-011 Expected result

Secrets are redacted, temporary files are cleaned, and prior verified state remains intact.

<a id="tst-rt-012"></a>
<a id="tst-rt-012-observable-cli-results"></a>
### 2.12 TST-RT-012 Observable CLI results

**Setup and action:** Run `python -m p_ases --help`, inspect all 12 namespaces, and submit malformed/incomplete namespaced route inputs.

<a id="ora-rt-012"></a>
<a id="ora-rt-012-expected-result"></a>
#### 2.12.1 ORA-RT-012 Expected result

All 12 namespaces are present, retired flat commands are absent, and invalid route inputs fail with nonzero status.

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
### 2.16 TST-RT-016 Effective branch-policy assessment

**Setup and action:** Feed `assess_branch_policy` branch, legacy protection, effective rules, and Ruleset detail fixtures for exact `solo_owner` and `external_reviewer` policies. Vary missing sources, HTTP 403/404, duplicate Ruleset IDs/rules, branch scope, enforcement, source, bypass actors, Required Check contexts and App IDs, approval count, and force-push rule. Include legacy approvals of one with a valid `solo_owner` Ruleset requiring zero.

<a id="ora-rt-016"></a>
#### 2.16.1 ORA-RT-016 Expected result

Policy status distinguishes `VERIFIED`, `NOT_CONFIGURED`, `UNAVAILABLE`, `UNVERIFIED`, and `MISMATCH` without treating forbidden reads as missing settings. Required Checks compare exact context/App ID pairs. A known legacy approval requirement remains an independent constraint and conflicting legacy/Ruleset values produce `MISMATCH`.

<a id="tst-rt-017"></a>
### 2.17 TST-RT-017 Canonical plan and write boundary

**Setup and action:** Build plans from fake GitHub responses and validate canonical plan digest round trips. Mutate every bound identity/evidence field, including repository/owner IDs, configured Activation Issue, ADC generation, setup-branch commit/generation, profile ref/digest, predecessor, and policy evidence. Verify a V2 plan may consume only its exact remote setup-branch HEAD and that `apply_ruleset_plan` rejects a file changed after owner-decision verification. Simulate one POST, one PUT, zero-write NOOP, process death after successful POST/PUT, exact retry recovery, an unowned same-name Ruleset without intent, lost responses, direct/list/direct approval mismatch, an old policy-bound open setup PR followed by a new branch/plan/PR generation, and corruption after an exact V2 applied-record prefix. Verify external-reviewer inventory marks solo-owner policy `UNSUPPORTED` but blocks missing required checks. Inspect the fake transport's complete request sequence.

<a id="ora-rt-017"></a>
#### 2.17.1 ORA-RT-017 Expected result

Plan digests change when any bound input changes, including setup generation. Activation does not create a V2 setup PR before policy verification. If an existing proposal's immutable policy binding is stale, the old PR stays unchanged and a new setup branch, plan, and PR bind the current policy. Only a fresh exact `RULESET_PLAN_APPLY` V3 chat-confirmed decision plus the owner-authenticated two-line Issue #57 approval can reach the single managed Ruleset writer. A durable intent recovers the same exact Ruleset and approval after process death without a second POST/PUT; without intent, an unowned same-name Ruleset is rejected. An exact owned policy performs no write and requires no write approval. Historical V2 verification reads only through its bound applied-record ID while new issuance validates the full history. External-reviewer V1 reports the complete inventory and cannot be ACTIVE with missing required checks. Every ambiguous write result performs reads only and never triggers a second POST/PUT or rollback.

<a id="tst-rt-018"></a>
### 2.18 TST-RT-018 Temporary child-process credential isolation

**Setup and action:** Use fake `gh` children and a subprocess recorder to inspect every argument, environment mapping, output stream, and client state. Device auth is the default: fake successful and failed `gh auth login` calls, verify the exact argv, mode-0700 one-time `GH_CONFIG_DIR`, runner-managed PTY display of the challenge, host permission-verification failure, later API use of the same directory, and cleanup on normal return, exception, SIGINT, and handled SIGTERM. For explicit nonstandard `pat` fallback, enter a marker credential through the injectable owner-controlled TTY input boundary. Vary all four standard/enterprise token variables and the parent `GH_CONFIG_DIR`; assert they are removed from isolated children and parent/default `gh` state is byte-for-byte unchanged. Cover identity/admin mismatch, 403, stale plan and failed device login as zero Ruleset writes, plus ambiguous request recovery as read-only. In a Cloud-like environment, permit the runner-managed PTY to display a device challenge without requiring an owner-local TTY; if that capability is unavailable, assert `ADMIN_DEVICE_LOGIN_UNAVAILABLE` without an Admin API call. Inspect `os.environ`, unrelated child environments, temporary files, logs, and object representation before, during, and after both modes.

<a id="ora-rt-018"></a>
#### 2.18.1 ORA-RT-018 Expected result

Only the `gh api` child process for the active authenticated client receives the Admin authentication context: PAT fallback uses its designated child-only token override; device mode uses its private per-command `GH_CONFIG_DIR`, with ambient token variables removed. The normal parent `gh` environment, configuration, and unrelated children remain unchanged. PAT bytes never appear in argv, logs, JSON, files, object representation, `os.environ`, another subprocess, or later ordinary requests. The device OAuth token exists only in its private temporary GitHub CLI config while the session is active; cleanup removes that directory but does not revoke the GitHub-side grant. Device login uses a runner-managed interactive PTY when required and does not require an owner-local TTY. It never silently falls back. If the runner cannot present the challenge, return `ADMIN_DEVICE_LOGIN_UNAVAILABLE` and make no Admin API request. Normal return, API error, exception, SIGINT, and handled SIGTERM clear client bindings and remove only the private device config. Same-OS-user subprocesses are not a strong sandbox. Identity/admin mismatch, 403, stale plan, and unavailable device login cause zero Ruleset writes; an interrupted or ambiguous write follows durable-intent recovery and never triggers a second POST/PUT.

<a id="tst-rt-019"></a>
### 2.19 TST-RT-019 Exact chat approval, V3 history, and transport boundary

Test V1 delegated, V2 owner-local TTY, and V3 `chat_confirmed_gh_v1` as immutable schemas in one predecessor chain. V3 ordinary and User Review bodies must bind exact repository/Issue/operation/subject, plan SHA, approval-scope SHA, optional PR/HEAD, owner actor, channel, and immediate predecessor. Verify canonical bytes, stable owner ID 3744776, repository ID 1401910271, actual `url`/`issue_url`/`html_url`, created=updated, complete pagination and direct/list/direct equality. Reject wrong actor/source, unknown channel/field, changed scope, duplicate/replay across versions, stale subject, missing page, edit/deletion and broken predecessor. Ignore incidental schema-name mentions in prose; still reject unknown or malformed records at the actual carrier position. Preserve V1/V2 bytes and PRBinding V1.

Verify the transport boundary separately: GitHub API resources (Issues, PRs, comments, reviews, checks, Actions, Rulesets, policy, merge, labels and closure) must go through `gh` in `github.py`; request JSON uses `--input -` stdin and no SDK, connector or direct HTTP is called. Repository fetch/push and remote-ref/object readback use only the existing Git boundary and Git commands. Assert no Git command is used as a substitute for GitHub API state, and no API writer is added outside `github.py`.

`capture_direct_chat_confirmation` accepts only a direct current user-role approval in the same conversation and only for the exact displayed scope. Test explicit approval success; vague “continue”, assistant-authored text, wrong role, different conversation, stale ADC/plan/PR HEAD, changed wording/scope, and non-owner GitHub actor must make zero GitHub writes. The scope digest is not a chat signature. If the host cannot provide the direct role event, assert `CHAT_PROVENANCE_UNAVAILABLE`. The CLI `owner-authorize-commit` must fail closed and must not read stdin, accept `--approved`, or accept a consent file. The in-process hook must re-read live subjects and authenticated owner before a single V3 append; lost POST is read-only recovery with no second POST.

For `RULESET_PLAN_APPLY`, require a blocker-free canonical plan and exact V3 approval; then append/read back the existing exact two-line Issue #57 comment from owner ID 3744776. Assert wrong Issue/repository/actor/body, duplicate/missing approval, stale plan, and 403 cause zero Ruleset writes. Exact owned policy remains a zero-write NOOP and the existing canonical writer/durable intent remains unique.

For V3 `USER_REVIEW`, bind session, Readiness, ADC, exact PR HEAD, prior full feedback digest, plan and scope digests. Verify null genesis, immediate predecessor, strict `created_at > started_at`, unchanged timestamps, direct/list/direct URLs and distinct read-only verifier identity. The evaluator accepts only a typed V3 carrier; current feedback excluding that carrier must equal the bound prior digest, all surfaces must be read, and no unresolved thread/later feedback may remain. Persist V3 selected evidence in `PASES_USER_REVIEW_RESULT_V2`; Final Delivery re-reads full history and snapshot and reproduces the exact result. Reject wrong actor/author/owner, stale or changed scope, self-approval, edits/deletions, incomplete pagination, replay, and unresolved threads.

For ordinary `solo_owner` User Review, exercise the shared complete-history validator with historical V4→V5 pairs and Recovery V1 controls, then start/sync/status a new exact session without a current decision. Require the full valid history to return no approval and the CLI to persist/read back `PENDING` while preserving the same immutable session. Add one exact current-session V4 and require `APPROVED`; keep current-session V5 unapprovable. Mutate an immutable V4/V5 subject field and require rejection. Missing/incomplete direct/list/direct history, duplicate/replayed decisions, edited/deleted feedback, stale HEAD/Readiness, wrong actor, or unresolved threads remain `BLOCKED`; no approval or change-request write may be created for PENDING.

For PR merge, keep separate exact-HEAD grants for the Issue #57 Setup PR and PR #64. Test stale HEAD, failed current gates, wrong PR/repository/target and non-owner actor as zero merge requests. Simulate lost merge response; durable attempt and read-only resume must never issue a second request. The Phase bootstrap remains automatic after approved ADC and uses only technical Intent/Applied evidence with at most one label PUT.

<a id="ora-rt-019"></a>
#### 2.19.1 ORA-RT-019 Expected result

Only a direct same-conversation explicit user-role event bound to the current exact scope can produce an operator-reported V3 grant. The runtime reports `chat_confirmed_gh_v1` without claiming a signed chat attestation. Owner and repository IDs, actual GitHub actor, comment URLs, operation and predecessor are independently checked; the read-only verifier principal may differ from the pinned owner. CLI/flags/files/vague continuation cannot authorize a write. If user-role provenance is unavailable, V3 is unavailable and no carrier is written. V1/V2 remain read-compatible and unmodified.

V3 User Review enters the complete-session/snapshot evaluator and carries exact session, Readiness, ADC, HEAD, prior feedback, plan and scope. Final Delivery re-reads the complete chain and snapshot. Ruleset writes inside Consumer Activation require both the V3 exact-plan owner record and exact #57 two-line comment. Setup PR and PR #64 decisions remain separate exact-HEAD authorizations. PR #64 merge requires Required Checks, independent review, User Review, Final Delivery, and its separate merge authorization; Activation V2 is post-merge and does not gate PR #64. GitHub's native branch and merge constraints are enforced at merge time. Phase bootstrap remains automatic after approved ADC publication with Intent/Applied only.

<a id="tst-rt-020"></a>
### 2.20 TST-RT-020 One-time Issue #63 / PR #64 execution adoption

**Setup and action:** Start with Issue #63 open at `kind:single` / `phase:requirements`, the exact approved ADC and completed Phase V2 generation, PR #64 open with a standalone `Refs #63`, a clean checkout exactly at the PR branch/HEAD, no authenticated original ExecutionBinding/PRBinding/checkpoint, and no adoption records. Verify the implementation bootstrap may be committed/pushed without ordinary Phase PASS. Build a read-only plan only after five configured Required Checks plus the metadata check succeed on the exact candidate HEAD. Bind repository/owner/Issue/ADC/Phase record IDs/PR author/base/ref/head/branch/CI App IDs/run IDs/workspace attachment/provenance marker and canonical plan digest. Exercise an exact direct same-conversation user grant and the authenticated V3 `EXECUTION_ADOPTION` action; reject V1/V2/TTY-only decision, missing or wrong role, another conversation, non-owner GitHub actor, CLI flag/file, old pre-bootstrap HEAD, and stale plan with zero adoption writes. Exercise wrong Issue/repository/PR, PR author, `Refs #63`, base/head/branch, owner/ADC/Phase, App ID/check conclusion, dirty/detached workspace, foreign origin fetch/push URL, missing ancestry, symlink (including a symlinked absent state parent), prior binding, duplicate/edited journal, and existing conflicting adoption; each blocks before adoption write. Simulate response loss after Intent/Applied, interruption after Intent, stale drift during resume, duplicate IDs, wrong actor/Issue metadata URLs, and local failures between plan snapshot/epoch/attachment/PRBinding/checkpoint creation. Verify immutable GitHub `created_at == updated_at` separately from the canonical payload `created_at` captured before POST; allow their legitimate one-second difference while rejecting edited carriers. Verify the full canonical plan snapshot is persisted and revalidated against its epoch; exact post-apply retry is read-only, retries use exact journal readback, and at most one append occurs per record. After adoption, advance normal Phase and confirm fresh Verification/Acceptance/Self-Audit/host-native Independent Review/Readiness/User Review still bind the adopted epoch and current HEAD; old evidence cannot be replayed. A later forward-only HEAD change retains the original adoption snapshot and appends a new adopted PRBinding only after exact PR/base/ancestry verification. Confirm normal V1 bindings remain byte-identical and unapproved missing bindings still block.

<a id="ora-rt-020"></a>
#### 2.20.1 ORA-RT-020 Expected result

No `PASES_EXECUTION_ADOPTION_V1`, complete canonical plan snapshot, local adopted attachment, PRBinding, checkpoint, or normal phase/QA/review/readiness PASS exists before final-HEAD CI and distinct exact-plan V3 Owner authorization. The prospective selected base and observed PR start remain separate; `historical_binding_provenance` is exactly `UNVERIFIED`. The journal contains one Intent followed by one Applied, tied to the exact approved plan, decision comment, authenticated executor, Issue/repository URLs, stable actor, immutable timestamps and operation ID. The payload's canonical UTC timestamp and GitHub's immutable carrier timestamps are separate clocks; carrier creation and update times must match, but neither is required to equal the timestamp embedded before POST. Lost responses and interrupted local writes recover by readback without duplicate POST or replacement; a completed exact retry is read-only. Generic `work bind`/`work recover` semantics and V1 histories remain unchanged. Every post-adoption ordinary gate evaluates the typed epoch through the normal validators; the adoption decision grants no User Review, Ruleset, Activation, or PR merge approval.

<a id="tst-rt-021"></a>
### 2.21 TST-RT-021 Adopted epoch ADC successor refresh

**Setup and action:** Preserve an existing Issue #63 / PR #64 adopted epoch, its original ADC fields, owner decision, two-row adoption journal, attachment, first PRBinding, and V2 checkpoint. Provide a fake GitHub history with at least two approved forward ADC successors and an exact current PR HEAD. Exercise the following states: successor publication without V2 Applied; completed V2 with old-generation latest PRBinding; successful refresh; identical retry; PRBinding persisted with checkpoint write interrupted; and conflicting epoch/ADC chain/Phase/PRBinding/checkpoint/PR identity/branch/base/HEAD. Validate each historical PRBinding ADC edge as a subrange of the complete current approved chain, while requiring any newly appended PRBinding to end at the current pointer. Observe ADC/Phase reads, PRBinding versions and canonical bytes, checkpoint step/digest, Issue writes, adoption journal count, and statuses. Also verify ordinary read/recover never refreshes, normal `pr ensure` cannot bridge a generation, same-generation HEAD advance retains the current ADC, V1 binding behavior is unchanged, and readiness accepts an adopted epoch only when its current PRBinding binds the subject ADC and same adoption ID.

<a id="ora-rt-021"></a>
#### 2.21.1 ORA-RT-021 Expected result

Before V2 Applied, refresh returns `ADC_REFRESH_PENDING_PHASE_REBASELINE` and appends nothing. After V2 Applied and before refresh, ordinary verification returns `ADC_REFRESH_REQUIRED`; only the exact #63 refresh route can append. Success adds one PRBinding V3 with the same adoption ID and frozen Issue/PR/base/branch, current approved ADC and exact HEAD, plus one V2 checkpoint referencing the unchanged adopted-epoch digest. A completed retry is `NOOP` with no writes. If the binding append exists but the checkpoint is missing, recovery verifies that exact row and writes only the checkpoint. Invalid, backward, missing, edited, noncontiguous, non-ancestor, wrong-actor, wrong-PR, or drifted state blocks without editing the adopted epoch or earlier history. Current gates use the newest valid PRBinding as current-ADC authority while retaining the epoch's original ADC fields; ordinary V1 and non-#63 workflows remain unchanged.

<a id="tst-rt-022"></a>
### 2.22 TST-RT-022 Versioned Independent Review provenance confidence

**Setup and action:** Build V1, V2, and V3 Independent Review records for the same exact verification subject. Verify V1/V2 canonical bytes and digests remain unchanged. For V3, test all host IDs absent, each ID absent independently, all IDs present and matching, a mismatching available implementation binding, malformed IDs, and a spawn/reviewer identity equal to the implementation context. Exercise exact review-unit coverage, missing/duplicate/unknown/non-PASS units, V3 read/write, exact-subject Readiness with `LIMITED` confidence and all other gates passing, stale subject, same-context reviewer, unresolved A/B finding, reviewer-designated blocking C, nonblocking unresolved C, and non-PASS verdict. Verify legacy V1/V2 remain readable but cannot satisfy current Readiness without child-authored review-unit coverage. Test `audit independent` ingestion of an unchanged child-authored V2 context artifact with exact and incomplete unit sets, empty/partial/full canonical provenance, and typed C decisions.

<a id="ora-rt-022"></a>
#### 2.22.1 ORA-RT-022 Expected result

V1/V2 records round-trip with their original schema, digest, and bytes. A valid joined-child V2 context with exact current review-unit coverage is persisted as `PASES_INDEPENDENT_REVIEW_V3`; missing host IDs yield `LIMITED`, a complete matching set yields `HIGH`, and missing IDs alone do not prevent Readiness PASS. The V3 artifact includes every required item exactly once with evidence and a typed C blocking decision. Missing/duplicate/unknown/failed units, unresolved A/B findings, unresolved reviewer-designated blocking C findings, malformed IDs, an available binding mismatch, a known same-context identity, stale subject, failed/unknown child outcome, or non-PASS verdict remain non-passing. Legacy V1/V2 review records remain readable but do not establish complete child-authored coverage for current Readiness. V3 does not claim host authenticity or replace actual host spawn/join and child-result requirements.

<a id="tst-rt-023"></a>
### 2.23 TST-RT-023 Independent Review result ingestion with optional host IDs

**Setup and action:** Provide the runtime with an unchanged, child-authored V2 context artifact bound to the current repository, Issue, PR, approved ADC, HEAD, full diff, checklist, and test evidence. Include one `review_units` row for every ADC requirement and Reviewer Checklist ID, each with status and evidence references. Model a host that has actually spawned and joined a fresh native child, then ingest valid results with all host IDs absent, each optional ID absent in turn, and all IDs available and matching. Record the raw artifact bytes before and after ingestion, persisted V3 fields, confidence and missing-ID report, and Readiness result. Cross-check that the host lifecycle—not the runtime fixture—is exercised by [TST-UR-007](pases-lifecycle-tests.md#tst-ur-007) and [TST-UR-008](pases-lifecycle-tests.md#tst-ur-008). Also inject no child result, unknown spawn/join outcome, a known same-context identity, a mismatching available binding, malformed or stale evidence, missing/duplicate/extra/failed review units, reviewer-designated blocking C, and non-PASS verdict.

<a id="ora-rt-023"></a>
#### 2.23.1 ORA-RT-023 Expected result

For a valid joined-child result, runtime ingestion accepts missing optional host IDs, preserves the raw result unchanged, stores `PASES_INDEPENDENT_REVIEW_V3` with `LIMITED` confidence and the complete child-authored review-unit set, and reports each missing ID. A complete matching set yields `HIGH`. Missing IDs do not mean the review was skipped; the host must still perform and verify the actual spawn, join, and child-result handoff as required by TST-UR-007/008. With all other exact-subject gates passing, `LIMITED` alone does not block Readiness. No result, failed or unknown spawn/join, known same-context identity, mismatch, stale or malformed evidence, incomplete review-unit coverage, failed unit, unresolved blocking finding, or non-PASS verdict remains non-passing and cannot advance the lifecycle.

<a id="tst-rt-024"></a>
### 2.24 TST-RT-024 Strict Phase restart authorization parsing

**Setup and action:** Parse the exact marker block from approved ADC byte fixtures. Exercise one valid canonical block and fenced, missing, duplicated, extra-field, duplicate-key, reordered/noncanonical JSON, wrong schema, wrong target, wrong transition, wrong application count, empty/overlong/control-character reason, stale pointer, and invalid UTF-8 cases. Confirm the parser binds the payload digest to the complete ADC digest and never scans technical Issue comments or arbitrary English prose for permission. Verify the artifact-impact parser maps `Test Oracles and traceability:` to the same constrained test-oracle path validation as `Testing:`. Verify Phase Decision V1 bytes remain unchanged; history collection recognizes reserved V1/V2 decision markers and malformed restart marker candidates, including separated comment hyphens, blocks edited bodies, authenticates comment authors, and uses exact serializer bodies. With no restart marker, test that malformed reserved V1/V2 blocks fail, canonical orphan V2 fails, and valid V1-only history remains on the ordinary generation. Historical V2 replay verification must reject nonexistent declared blobs, incorrect committed SHA-256 values, unauthorized skip reasons, and invalid READY traceability; load authorized skipped spec/design targets from the receipt commit; ignore unrelated test source links outside current requirement rows; and accept a genuine current-generation receipt chain.

<a id="ora-rt-024"></a>
#### 2.24.1 ORA-RT-024 Expected result

Only one unique canonical marker outside fenced code in the current approved ADC yields a typed authorization. All malformed, ambiguous, stale, out-of-scope, or prose-only inputs fail closed before any GitHub write.

The existing phase artifact-impact parser also accepts `Test Oracles and traceability:` as the test-oracle role label. It maps to the same exact `docs/testing/` path validation as `Testing:` and does not alter document-role semantics. A restart Applied record activates `PASES_PHASE_DECISION_V2`; history collection recognizes reserved V1/V2 decision candidates and malformed restart marker candidates through direct/list/direct readback, including leading whitespace and separated comment hyphens, and rejects malformed, edited, or unauthored records. Current-generation lookup performs the verified read even when its initial candidate set is empty, compares the initially enumerated candidate IDs/bodies with its verified readback, and blocks if evidence appears or disappears between those reads. With no restart record, malformed decision candidates and canonical orphan V2 fail closed while valid V1-only history remains compatible. Before a later phase label can produce NOOP, every historical V2 receipt is rechecked against ADC-declared artifacts, the recorded commit's regular blobs and SHA-256 values, ADC skip reasons, and the READY traceability validator. Authorized skipped spec/design targets are read from that receipt commit; executable sources are fetched only for current ADC requirement rows. READY lookup binds V2 to the Applied ID and digest. The preceding V1 serializer remains byte-for-byte unchanged.

<a id="tst-rt-025"></a>
### 2.25 TST-RT-025 Issue #79 exact correction and merge boundaries

**Setup and action:** Using `tests/test_verification_rework.py`, inject pending Intent after a successful label write, executor A/B handoff and successor recovery without a repeated PUT, repeated advance at the same HEAD, outsider comments (malformed rework and fake User Review markers), foreign Verification Plan digest/repository/ADC comment, missing normative Oracle/Test trace, synthetic FAIL without live check/evidence corroboration, wrong PR HEAD, three completed corrections, lost POST/PUT responses and changed Phase receipts. Use `tests/test_issue79_generic_merge.py` to mutate a frozen target base and recomputed Final Delivery after plan approval; exercise the generic merge adapter without issuing a real remote merge. Exercise `tests/test_review_triage.py` against V3/V2 finding schemas and the readiness blocking predicate.

<a id="ora-rt-025"></a>
#### 2.25.1 ORA-RT-025 Expected result

Only a matching approved subject and trusted actor may add one rework Intent, one complete-label PUT and one Applied. A missing Applied forbids ordinary advance until exact recovery; no second PUT occurs after uncertainty. Existing sessions, expired HEAD, foreign evidence, and excess cycles block. Optional D never blocks; historical review bytes do not change. An authenticated owner PR_MERGE comment must not invalidate previously approved exact User Review feedback; an ordinary post-approval human question must. A changed base/Final Delivery blocks ordinary PR merge before any attempt record or API mutation; approved Issue #57/#63 special cases remain intact.

<a id="issue-81-standard-host-owner-authorization-runtime-tests"></a>
## 3 Issue #81 — standard-host Owner authorization runtime tests

Owning Issue: [Issue #81](https://github.com/puchinya/ai-agent-workflow/issues/81)
Specification: [REQ-OAC-002–008](../specs/workflow-spec.md#issue-81-standard-host-owner-authorization)
Design: [DES-OAC-002–004 and DES-OAC-006](../design/runtime-design.md#issue-81-standard-host-owner-authorization-runtime)

<a id="tst-oac-002"></a>
### 3.1 TST-OAC-002 Operator-reported trust boundary

**Setup and action:** Exercise CLI parser and owner-decision/User Review relay paths using `tests/test_owner_authorization.py`, `tests/test_owner_consent.py`, `tests/test_user_review_relay.py`, and `tests/test_user_review_cli.py`. Submit canonical V4 records with `operator_reported_cli_v1`; try assistant text, vague continuation, file or stdin consent, consent flags, claimed host/role/conversation fields, Issue comments, external posts, and unsupported evidence channels. Inspect accepted payloads, CLI errors, and the complete fake GitHub request sequence.

<a id="ora-oac-002"></a>
#### 3.1.1 ORA-OAC-002 Expected result

The only accepted V4 channel is `operator_reported_cli_v1`, and the runtime never claims it proves chat source, role, or conversation identity. No arbitrary consent input is accepted. Rejections occur before the dependent GitHub write, and the error/evidence wording does not describe V4 as host-attested or cryptographically signed.

<a id="tst-oac-003"></a>
### 3.2 TST-OAC-003 Exact plan and live-subject validation

**Setup and action:** Use `tests/test_owner_authorization.py` and `tests/test_p_ases_cli.py` with canonical plans for ADC_APPROVE, ADC_SUPERSEDE, USER_REVIEW, and PR_MERGE. Mutate one bound input at a time: clean-worktree status, source HEAD, repository or configured owner, authenticated actor, plan bytes/digest, approval-scope digest, ADC pointer, Phase, PR/base/HEAD, User Review session/feedback, or operation-specific gate. Inspect the fake transport and assert side-effect counts.

<a id="ora-oac-003"></a>
#### 3.2.1 ORA-OAC-003 Expected result

Only a canonical plan whose local and live subjects still match can reach its operation handler. Each stale, mismatched, unauthorized, or incomplete input blocks before the dependent mutation; GitHub API requests remain routed through `github.py`, and Git operations remain routed through `git.py`.

<a id="tst-oac-004"></a>
### 3.3 TST-OAC-004 V4 carriers and operation separation

**Setup and action:** Use `tests/test_owner_authorization.py`, `tests/test_user_review_relay.py`, `tests/test_user_review.py`, `tests/test_final_delivery.py`, and `tests/test_p_ases_cli.py` to round-trip canonical owner and User Review V4/V5 carriers and their history readers. Cover ADC_APPROVE with no pointer, ADC_SUPERSEDE with an exact approved predecessor, USER_REVIEW with its exact session/readiness/ADC/HEAD/feedback subject, USER_REVIEW_REWORK with its exact current/historical subject and feedback, and PR_MERGE with exact Final Delivery inputs. Verify rework planning selects only owner feedback created or last edited after the immutable session start, excludes the exact approval carrier, and blocks when no target remains. Verify a V4 User Review carrier passes the solo-owner Final Delivery gates, V5 cannot satisfy approval, and stale feedback blocks a change request. Mutate schema version, operation, target Issue, predecessor, actor, channel, plan/scope digest, and subject. Load V1/V2/V3/V4 fixtures and compare their original serialized bytes and decisions.

<a id="ora-oac-004"></a>
#### 3.3.1 ORA-OAC-004 Expected result

Ordinary Issue decisions round-trip only as their designated V4 or V5 carrier with the exact operation subject and predecessor. V4 User Review binds its prior-feedback digest through final evaluation and remains eligible for the existing solo-owner Final Delivery gates. V5 records only `CHANGES_REQUESTED`, cannot satisfy approval, and requires the exact feedback digest. User Review/rework and PR_MERGE are distinct, and no operation authorizes another. V1/V2/V3/V4 fixtures preserve their bytes and historical meanings; #57/#63 history is not reinterpreted.

<a id="tst-oac-005"></a>
### 3.4 TST-OAC-005 At-most-once writes and recovery

**Setup and action:** Use `tests/test_owner_consent.py`, `tests/test_owner_authorization.py`, `tests/test_user_review_relay.py`, and `tests/test_p_ases_cli.py`. Count POST/PUT/merge calls for success, exact retry, duplicate plan, stale subject, duplicate/edited/deleted/gapped/replayed history, wrong actor, externally authored reserved owner-decision markers, direct/list/direct mismatch, and process interruption after a possibly successful write. A foreign-authored reserved marker must fail during preflight with zero dependent writes. Simulate a lost response and test read-only reconciliation. For ordinary PR_MERGE, interrupt after the single merge attempt succeeds and closes its target Issue; resume with the exact canonical attempt intent and owner decision, then vary PR HEAD, merger identity, and presence of the attempt intent. Verify ADC and User Review writers retain their existing operation-specific readback.

<a id="ora-oac-005"></a>
#### 3.4.1 ORA-OAC-005 Expected result

Each exact plan produces at most one operation attempt. Exact unique success is confirmed with direct/list/direct readback. Ambiguous results trigger reads only; no POST, PUT, or merge is repeated. A closed ordinary target Issue can be reconciled only from the exact canonical merge intent, matching V4 decision, and exact owner-merged PR HEAD; absent or inconsistent evidence blocks. Any other untrusted or inconsistent history, including an externally authored reserved owner-decision marker, blocks before the dependent write.

<a id="tst-oac-008"></a>
### 3.5 TST-OAC-008 Legacy recovery compatibility

**Setup and action:** Use `tests/test_owner_authorization.py`, `tests/test_owner_consent.py`, and `tests/test_p_ases_cli.py`. Read a #63 `ADC_SUPERSEDE` plan with `target_issue_number=null` and verify its prior V3 result/status path without an ADC pointer probe or write. For PR_MERGE, create exact merge-attempt intent for #57, #63, and open ordinary Issues with legacy V3 decisions; inspect the reader schema/channel and status. Close an ordinary Issue only with an exact V4 decision, owner-merged PR HEAD, and matching canonical intent. Mutate intent, target, actor, PR HEAD, issue state, decision version, scope, or direct/list/direct reads. Assert every recovery path performs zero GitHub writes and never repeats a merge.

<a id="ora-oac-008"></a>
#### 3.5.1 ORA-OAC-008 Expected result

The #63 null-target ADC plan remains V3 `AUTHORIZED` with its historical CLI result shape. #57/#63 and open ordinary PR_MERGE resumes keep the V3 reader/status behavior. Only a closed ordinary Issue uses V4 with the exact intent and owner-merged PR subject. Drift or incomplete history returns the existing blocked result. All tested resumes are read-only and issue zero POST, PUT, merge, or retry calls.

### 3.6 V5 recovery runtime coverage

REQ-OAC-010 runtime implementation coverage is exercised through `tests/test_owner_authorization.py`, `tests/test_user_review_relay.py`, `tests/test_user_review_cli.py`, and `tests/test_p_ases_cli.py`. The stable lifecycle oracle and end-to-end recovery sequence are defined in [TST-OAC-010](pases-lifecycle-tests.md#tst-oac-010) and [ORA-OAC-010](pases-lifecycle-tests.md#ora-oac-010).

The Issue #81 recovery regression also proves that the full snapshot retains the original named PR review remediations and the single ADC-bound post-V5 PR comment while the V5 evaluator keeps the original historical feedback digest. The post-V5 comment is accepted only after direct/list/direct identity equality and exact plan binding; altered fields, duplicates, or an unbound event block.
