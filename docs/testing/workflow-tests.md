<!-- agent-doc-type: test-specification -->
<!-- agent-doc-schema: 2 -->
# Portable Workflow Test Specification

- Status: Approved
- Owning specification: ../specs/

<!-- contents:start -->
**Contents**
- [1 Test purpose](#1-test-purpose)
- [2 Test conditions and oracles](#2-test-conditions-and-oracles)
  - [2.1 TST-WF-001 Issue authority and artifact ownership](#21-tst-wf-001-issue-authority-and-artifact-ownership)
    - [2.1.1 ORA-WF-001 Expected result](#211-ora-wf-001-expected-result)
  - [2.2 TST-WF-002 Exact-base workspace continuation](#22-tst-wf-002-exact-base-workspace-continuation)
    - [2.2.1 ORA-WF-002 Expected result](#221-ora-wf-002-expected-result)
  - [2.3 TST-WF-003 Authorization continuity boundary](#23-tst-wf-003-authorization-continuity-boundary)
    - [2.3.1 ORA-WF-003 Expected result](#231-ora-wf-003-expected-result)
  - [2.4 TST-WF-004 Triggered Skill loading](#24-tst-wf-004-triggered-skill-loading)
    - [2.4.1 ORA-WF-004 Expected result](#241-ora-wf-004-expected-result)
  - [2.5 TST-WF-005 Independent review and delivery gates](#25-tst-wf-005-independent-review-and-delivery-gates)
    - [2.5.1 ORA-WF-005 Expected result](#251-ora-wf-005-expected-result)
  - [2.6 TST-WF-006 Portable host behavior](#26-tst-wf-006-portable-host-behavior)
    - [2.6.1 ORA-WF-006 Expected result](#261-ora-wf-006-expected-result)
  - [2.7 TST-WF-007 Malformed inputs and failures](#27-tst-wf-007-malformed-inputs-and-failures)
    - [2.7.1 ORA-WF-007 Expected result](#271-ora-wf-007-expected-result)
  - [2.8 TST-WF-008 Security boundary](#28-tst-wf-008-security-boundary)
    - [2.8.1 ORA-WF-008 Expected result](#281-ora-wf-008-expected-result)
  - [2.9 TST-WF-009 Phase evidence and Issue phase safety](#29-tst-wf-009-phase-evidence-and-issue-phase-safety)
    - [2.9.1 ORA-WF-009 Expected result](#291-ora-wf-009-expected-result)
  - [2.10 TST-F01-202 Successor ADC Phase receipt reissue](#210-tst-f01-202-successor-adc-phase-receipt-reissue)
    - [2.10.1 ORA-F01-202 Expected result](#2101-ora-f01-202-expected-result)
- [3 Isolated consumer workflow tests](#3-isolated-consumer-workflow-tests)
  - [3.1 TST-E2E-001 Two-Issue consumer acceptance](#31-tst-e2e-001-two-issue-consumer-acceptance)
    - [3.1.1 ORA-E2E-001 Two pairs and host provenance](#311-ora-e2e-001-two-pairs-and-host-provenance)
- [4 Issues without labels](#4-issues-without-labels)
  - [4.1 TST-KIND-001 Issue kind from native relations](#41-tst-kind-001-issue-kind-from-native-relations)
    - [4.1.1 ORA-KIND-001 Relations decide the kind](#411-ora-kind-001-relations-decide-the-kind)
  - [4.2 TST-KIND-002 Optional kind labels](#42-tst-kind-002-optional-kind-labels)
    - [4.2.1 ORA-KIND-002 A label can only confirm](#421-ora-kind-002-a-label-can-only-confirm)
  - [4.3 TST-KIND-003 Missing phase label](#43-tst-kind-003-missing-phase-label)
    - [4.3.1 ORA-KIND-003 Only a new Issue starts at requirements](#431-ora-kind-003-only-a-new-issue-starts-at-requirements)
  - [4.4 TST-KIND-004 Approval without labels](#44-tst-kind-004-approval-without-labels)
    - [4.4.1 ORA-KIND-004 No label removes an approval](#441-ora-kind-004-no-label-removes-an-approval)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
- [TST-WF-001](#tst-wf-001) — 2.1 TST-WF-001 Issue authority and artifact ownership
- [ORA-WF-001](#ora-wf-001) — 2.1.1 ORA-WF-001 Expected result
- [TST-WF-002](#tst-wf-002) — 2.2 TST-WF-002 Exact-base workspace continuation
- [ORA-WF-002](#ora-wf-002) — 2.2.1 ORA-WF-002 Expected result
- [TST-WF-003](#tst-wf-003) — 2.3 TST-WF-003 Authorization continuity boundary
- [ORA-WF-003](#ora-wf-003) — 2.3.1 ORA-WF-003 Expected result
- [TST-WF-004](#tst-wf-004) — 2.4 TST-WF-004 Triggered Skill loading
- [ORA-WF-004](#ora-wf-004) — 2.4.1 ORA-WF-004 Expected result
- [TST-WF-005](#tst-wf-005) — 2.5 TST-WF-005 Independent review and delivery gates
- [ORA-WF-005](#ora-wf-005) — 2.5.1 ORA-WF-005 Expected result
- [TST-WF-006](#tst-wf-006) — 2.6 TST-WF-006 Portable host behavior
- [ORA-WF-006](#ora-wf-006) — 2.6.1 ORA-WF-006 Expected result
- [TST-WF-007](#tst-wf-007) — 2.7 TST-WF-007 Malformed inputs and failures
- [ORA-WF-007](#ora-wf-007) — 2.7.1 ORA-WF-007 Expected result
- [TST-WF-008](#tst-wf-008) — 2.8 TST-WF-008 Security boundary
- [ORA-WF-008](#ora-wf-008) — 2.8.1 ORA-WF-008 Expected result
- [TST-WF-009](#tst-wf-009) — 2.9 TST-WF-009 Phase evidence and Issue phase safety
- [ORA-WF-009](#ora-wf-009) — 2.9.1 ORA-WF-009 Expected result
- [TST-F01-202](#tst-f01-202) — 2.10 TST-F01-202 Successor ADC Phase receipt reissue
- [ORA-F01-202](#ora-f01-202) — 2.10.1 ORA-F01-202 Expected result
- [TST-E2E-001](#tst-e2e-001) — 3.1 TST-E2E-001 Two-Issue consumer acceptance
- [ORA-E2E-001](#ora-e2e-001) — 3.1.1 ORA-E2E-001 Two pairs and host provenance
- [TST-KIND-001](#tst-kind-001) — 4.1 TST-KIND-001 Issue kind from native relations
- [ORA-KIND-001](#ora-kind-001) — 4.1.1 ORA-KIND-001 Relations decide the kind
- [TST-KIND-002](#tst-kind-002) — 4.2 TST-KIND-002 Optional kind labels
- [ORA-KIND-002](#ora-kind-002) — 4.2.1 ORA-KIND-002 A label can only confirm
- [TST-KIND-003](#tst-kind-003) — 4.3 TST-KIND-003 Missing phase label
- [ORA-KIND-003](#ora-kind-003) — 4.3.1 ORA-KIND-003 Only a new Issue starts at requirements
- [TST-KIND-004](#tst-kind-004) — 4.4 TST-KIND-004 Approval without labels
- [ORA-KIND-004](#ora-kind-004) — 4.4.1 ORA-KIND-004 No label removes an approval
<!-- heading-map:end -->


<a id="test-purpose"></a>
## 1 Test purpose

Define reproducible conditions and expected results independently of implementation details.

<a id="test-conditions-and-oracles"></a>
## 2 Test conditions and oracles

<a id="tst-wf-001"></a>
<a id="tst-wf-001-issue-authority-and-artifact-ownership"></a>
### 2.1 TST-WF-001 Issue authority and artifact ownership

**Setup and action:** Give an Issue an approved ADC whose Artifact impact names specification, design, and testing documents, or gives a reason to skip a role. Create the Phase evidence for each transition. Then remove a role without a reason, change a document without a commit, and name a document that does not exist.

<a id="ora-wf-001"></a>
<a id="ora-wf-001-expected-result"></a>
#### 2.1.1 ORA-WF-001 Expected result

The evidence contains only the committed documents that the approved ADC names for the transition. A role without a document needs its approved skip reason. A missing role, an uncommitted change, or a missing document blocks before a comment or label write.

<a id="tst-wf-002"></a>
<a id="tst-wf-002-exact-base-workspace-continuation"></a>
### 2.2 TST-WF-002 Exact-base workspace continuation

**Setup and action:** Bind the work to a base SHA, move the remote base, and run `work recover`. Also use a dirty worktree, another branch, and another ADC.

<a id="ora-wf-002"></a>
<a id="ora-wf-002-expected-result"></a>
#### 2.2.1 ORA-WF-002 Expected result

A moved remote base gives `BLOCKED`, and the binding and the checkpoint stay unchanged. The frozen base SHA is never replaced. `work recover` does not read a PR. A dirty worktree, another branch, or another ADC fails before a write.

<a id="tst-wf-003"></a>
<a id="tst-wf-003-authorization-continuity-boundary"></a>
### 2.3 TST-WF-003 Authorization continuity boundary

**Setup and action:** Run an approved Issue-scoped implementation through PR establishment, then request a merge, a release, and a force-push that no approval names.

<a id="ora-wf-003"></a>
<a id="ora-wf-003-expected-result"></a>
#### 2.3.1 ORA-WF-003 Expected result

Routine commit/push/PR handoff can proceed; merge, release, force-push, and unrelated mutation remain outside the authority. A User Review approval whose request named the merge permits only that merge ([ORA-APR-003](runtime-tests.md#ora-apr-003)).

<a id="tst-wf-004"></a>
<a id="tst-wf-004-triggered-skill-loading"></a>
### 2.4 TST-WF-004 Triggered Skill loading

**Setup and action:** Compare canonical Skill directories with generated OpenAI, Claude, and Antigravity package directories after a build.

<a id="ora-wf-004"></a>
<a id="ora-wf-004-expected-result"></a>
#### 2.4.1 ORA-WF-004 Expected result

Each source and generated host package contains exactly the canonical 17 Skills with matching `SKILL.md` files; no deprecated Skill alias is present.

<a id="tst-wf-005"></a>
<a id="tst-wf-005-independent-review-and-delivery-gates"></a>
### 2.5 TST-WF-005 Independent review and delivery gates

**Setup and action:** Evaluate a current PR with a pending required check and no merge authorization.

<a id="ora-wf-005"></a>
<a id="ora-wf-005-expected-result"></a>
#### 2.5.1 ORA-WF-005 Expected result

Delivery remains blocked on required evidence/checks and never merges the PR.

<a id="tst-wf-006"></a>
<a id="tst-wf-006-portable-host-behavior"></a>
### 2.6 TST-WF-006 Portable host behavior

**Setup and action:** Build and inspect the host packages from common workflow sources.

<a id="ora-wf-006"></a>
<a id="ora-wf-006-expected-result"></a>
#### 2.6.1 ORA-WF-006 Expected result

Shared workflow semantics are preserved while host-specific manifests and resource paths stay isolated.

<a id="tst-wf-007"></a>
<a id="tst-wf-007-malformed-inputs-and-failures"></a>
### 2.7 TST-WF-007 Malformed inputs and failures

**Setup and action:** Supply an invalid profile, malformed impact declaration, and ambiguous GitHub state.

<a id="ora-wf-007"></a>
<a id="ora-wf-007-expected-result"></a>
#### 2.7.1 ORA-WF-007 Expected result

Each invalid case fails closed before an unrelated mutation and reports its owning boundary.

<a id="tst-wf-008"></a>
<a id="tst-wf-008-security-boundary"></a>
### 2.8 TST-WF-008 Security boundary

**Setup and action:** Exercise invalid local paths and simulated API/process errors using fake transports.

<a id="ora-wf-008"></a>
<a id="ora-wf-008-expected-result"></a>
#### 2.8.1 ORA-WF-008 Expected result

Paths cannot escape the repo, credentials are not printed, and no network/service fallback is introduced.

<a id="tst-wf-009"></a>
<a id="tst-wf-009-phase-evidence-and-issue-phase-safety"></a>
### 2.9 TST-WF-009 Phase evidence and Issue phase safety

**Setup and action:** Exercise canonical Phase Decision payloads of V1, V2, and V3 and a fake GitHub Issue/branch/ADC whose labels, actor, document bytes, and current commit can be varied. Create a split child and read back its initial labels. Commit only the specification, issue its receipt, then commit design and test/Oracle documents in later commits and advance each phase. Change the completed specification before design; vary the current approved ADC generation, frozen branch binding, base ancestry, link path, target file, actual anchor, source file, and ready receipt.

Change the phase evidence comment during the second full direct/list/direct snapshot; vary author ID, login casing, type, editable timestamps, exact repository/Issue/comment URLs, exact JSON form, document path/role/hash, ADC pointer, branch SHA, and the full Issue label set.

Advance a ready Issue with missing authority, a stale ready receipt, or invalid binding. Simulate an Issue change immediately before the label write and an API error after a successful write.

<a id="ora-wf-009"></a>
<a id="ora-wf-009-expected-result"></a>
#### 2.9.1 ORA-WF-009 Expected result

Only a canonical receipt matching the current approved ADC generation, authenticated author, actual Issue kind, dedicated branch binding, current branch commit, and stage-appropriate committed artifact set can authorize a specification/design/ready label transition. Each downstream receipt must read back exactly one valid predecessor for the same ADC generation and preserve the predecessor's completed artifact hashes. A changed specification or design blocks the next stage until a newly approved ADC generation receives a new requirements-to-specification receipt.

Ready requires real canonical links and anchors in the same committed tree, approved artifact paths (or explicit unchanged decisions), and every executable source link. Every ordinary single/child phase change also verifies the current Activation/Gate Selection and approved ADC; ready-to-execution requires the current ready receipt and binding. Two complete direct/list/direct snapshots must have identical stable comment identity and URLs tied to the exact repository, Issue, and comment.

Missing, edited, deleted, duplicated, stale, non-canonical, or mismatched evidence leaves the full Issue label set unchanged. A lost label-write response succeeds only after exact complete-state readback. New children receive a verified `phase:requirements` and no kind label; reused children retain their existing phase.

An ADC with implementation boundaries uses V3. Otherwise, V2 is used after a Phase restart and V1 in every other case. The evidence always uses the current HEAD; the caller cannot choose an older commit. The transition from `ready` to `execution` has no Phase Decision comment.

<a id="tst-f01-202"></a>
<a id="tst-f01-202-successor-adc-phase-receipt-reissue"></a>
### 2.10 TST-F01-202 Successor ADC Phase receipt reissue

Requirement: [REQ-F01-202](../specs/workflow-spec.md#req-f01-202). Design: [DES-F01-132](../design/workflow-design.md#des-f01-132).

**Setup and action:** Use tests/test_issue_phases.py and tests/test_p_ases_cli.py with a fake Issue whose live Phase is design or execution, an exact current Binding, and three approved ADC generations. Give the oldest generation a complete chain through the live Phase, leave an intermediate successor without receipts, and make the newest generation current. Include stale and partial current-ADC receipts at an earlier HEAD, then advance HEAD and reissue.

Vary current ADC/SHA, Binding, branch, HEAD, Phase generation, relevant scope-record digest, prior history completeness, duplicate/edited/deleted comments, malformed receipts, and lost/partial write responses. Capture every old comment byte and count label updates. Exercise `phase_restart.py` with a nullable V3 restart identity and with a post-restart V3 receipt bound to the exact Applied generation, Binding, and historical comment cutoff.

<a id="ora-f01-202"></a>
<a id="ora-f01-202-expected-result"></a>
#### 2.10.1 ORA-F01-202 Expected result

The newest complete valid predecessor chain proves only historical Phase progress. The writer appends the complete missing chain for the exact current ADC, binding, HEAD, and per-edge scope digest in predecessor order. Stale and partial chains for a different source subject remain immutable and do not block a fresh subject. Exact retry is NOOP; a confirmed partial chain for the current subject resumes only its suffix. Every old byte and label stays unchanged, and missing predecessor proof or malformed/conflicting history blocks further writes.

An ordinary V3 receipt may have a null Phase-restart identity; after an Applied restart, a V3 receipt must reference that exact generation and current Binding. Its scope digest is checked using the receipt's immutable comment ID as the historical cutoff. Two receipts are duplicates only when the complete ADC/restart-generation/Binding/HEAD/scope subject is identical.

The reissue verifies the earlier approved ADC generations. [ORA-F01-204](runtime-tests.md#ora-f01-204) defines the scope records.

<a id="issue-85-isolated-consumer-workflow-tests"></a>
<a id="isolated-consumer-workflow-tests"></a>
## 3 Isolated consumer workflow tests

<a id="tst-e2e-001"></a>
<a id="tst-e2e-001-two-issue-consumer-acceptance"></a>
### 3.1 TST-E2E-001 Two-Issue consumer acceptance

Requirement: [REQ-E2E-001](../specs/workflow-spec.md#req-e2e-001). Design: [DES-E2E-001](../design/workflow-design.md#des-e2e-001).

**Setup and action:** Use tests/test_p_ases_cli.py, tests/test_distribution.py, tests/test_documents.py, tests/test_final_delivery.py, and the isolated consumer fixture. In a disposable consumer/test repository, create two distinct ordinary Issue/PR pairs with separate exact ADCs. Under a separately verified Owner Decision for its exact plan, exercise the setup or update of an Activation that skips the Ruleset (V3) on the fixture. Run ordinary Recovery, both ADC repair modes, exception continuation, merge/no-merge completion, and ordinary Delivery.

Run documentation validation and the independent OpenAI, Claude Code, and Antigravity package checks. Run the normal Codex and Claude Code host Skills independently through current-head Verification, Acceptance, Independent Review, Readiness, and User Review status; stop at a read-back PENDING result. Record repository ID, every Issue/PR/ADC/plan/decision identity and digest, branch/HEAD/base, Activation evidence, host/runtime versions, and readback. Do not use production policy, closed historical Issues, or fabricated evidence.

<a id="ora-e2e-001"></a>
<a id="ora-e2e-001-two-pairs-and-host-provenance"></a>
#### 3.1.1 ORA-E2E-001 Two pairs and host provenance

Two distinct Issue/PR subjects and all requested lifecycle outcomes are present in the isolated repository evidence. Activation is counted only after its exact Owner authorization and independent readback. Codex and Claude evidence is separate and each normal path ends at PENDING User Review, not approval. Any unavailable host or separately authorized scenario is UNVERIFIED; it is never inferred as PASS.

Exercise the isolated V3 solo-owner selection with an exact owner decision before merge, missing or late decisions, a changed subject, a non-owner author, requested changes, unresolved threads and failed trusted checks. Verify the default independent review gate still blocks without approval. Exercise Ruleset access failure with no skip, an explicit skip, a changed checkpoint, and an unrelated blocker. Check HTTP 403 write rejection with both unchanged and changed plan readback.

Verify that V3 records the skip without a Ruleset ID or policy digest, rejects unmerged PRs and untrusted or failed checks, and retains V1/V2 history. Use `tests/test_consumer_activation.py` for the executable boundary cases.

For an ordinary consumer Issue, use tests/test_user_review_cli.py. Accept the owner identity only with a verified `solo_owner` Activation and profile. Reject a missing Activation, another repository, a non-user owner, another PR author, a different profile mode and HEAD drift. Reject changed production repository or owner IDs. Verify that merge readback accepts only the closed Issue in the plan's repository, including an Issue number reserved for production.

<a id="issue-61-issues-without-labels-tests"></a>
<a id="issues-without-labels"></a>
## 4 Issues without labels

<a id="tst-kind-001"></a>
<a id="tst-kind-001-issue-kind-from-native-relations"></a>
### 4.1 TST-KIND-001 Issue kind from native relations

Requirement: [REQ-KIND-001](../specs/workflow-spec.md#req-kind-001). Design: [DES-KIND-001](../design/workflow-design.md#des-kind-001).

**Setup and action:** Resolve Issue rows without labels and with each combination of parent and Sub-issues. Use relation fields in the form that GitHub returns. Remove the summary, use a wrong type or a negative count, use a malformed parent URL, and use a parent in another repository. Use a split child before and after its parent link, and put its marker inside a code fence. Convert the same Issues from the combined read. Split a parent into children.

<a id="ora-kind-001"></a>
<a id="ora-kind-001-relations-decide-the-kind"></a>
#### 4.1.1 ORA-KIND-001 Relations decide the kind

The four combinations give `single`, `parent`, `child`, and an error. Each defective row gives an error and never `single`. The unlinked split child gives an error that names `issue split`; a marker in a code fence has no effect. The combined read gives the same two fields as REST and needs no REST read for them. New children have no kind label.

<a id="tst-kind-002"></a>
<a id="tst-kind-002-optional-kind-labels"></a>
### 4.2 TST-KIND-002 Optional kind labels

Requirement: [REQ-KIND-002](../specs/workflow-spec.md#req-kind-002). Design: [DES-KIND-002](../design/workflow-design.md#des-kind-002).

**Setup and action:** Run the phase transitions, restart, rework, epoch reset, verification rework, main integration, recovery, and User Review for an Issue without a kind label and with a matching one. Repeat with a contradicting label, two labels, and an unknown label. Omit `--kind`, and give a matching and a wrong value. Change the relations directly before the write and before the readback. Read records that contain a kind label.

<a id="ora-kind-002"></a>
<a id="ora-kind-002-a-label-can-only-confirm"></a>
#### 4.2.1 ORA-KIND-002 A label can only confirm

The results with and without the matching label are equal, and the label set changes only in `phase:*` and `attention:*`. Every contradiction stops before a write, and the message names the labels. A relation that changes before the write gives 0 writes. A change before the readback gives a blocked result. Existing records keep their digests.

**Note:** The parent completion commands accept only the closed parent Issue #26. [Issue #146](https://github.com/puchinya/ai-agent-workflow/issues/146) decides how another parent Issue completes.

<a id="tst-kind-003"></a>
<a id="tst-kind-003-missing-phase-label"></a>
### 4.3 TST-KIND-003 Missing phase label

Requirement: [REQ-KIND-003](../specs/workflow-spec.md#req-kind-003). Design: [DES-KIND-003](../design/workflow-design.md#des-kind-003).

**Setup and action:** Start an Issue without labels and advance it through its phases. Then remove the label in each later phase, with the records that exist at that time, and run `issue advance`, `issue phase-evidence`, and `delivery next`. Repeat with an Issue that goes from `requirements` directly to `ready`, before and after its first implementation commit. Include owner decisions about the ADC and about a merge. Include a phase restart record. Add such a record after the Issue was read, with a full and with a partly filled last comment page. Use two phase labels and an unknown one.

Count the GitHub reads and writes.

<a id="ora-kind-003"></a>
<a id="ora-kind-003-only-a-new-issue-starts-at-requirements"></a>
#### 4.3.1 ORA-KIND-003 Only a new Issue starts at requirements

The first transition writes one label, the phase that it enters. The only labels that P-ASES adds are `phase:*` labels. An Issue with a later record stops with 0 writes, and the message asks for the label of the current phase. The number of reads is equal with and without labels. A record that arrives after the Issue was read is never missed.

A fixed Bootstrap Issue without a `phase:*` label stops, and the message asks for the label.

<a id="tst-kind-004"></a>
<a id="tst-kind-004-approval-without-labels"></a>
### 4.4 TST-KIND-004 Approval without labels

Requirement: [REQ-KIND-004](../specs/workflow-spec.md#req-kind-004). Design: [DES-KIND-004](../design/workflow-design.md#des-kind-004).

**Setup and action:** Publish an approved ADC for an Issue without labels with and without its exact owner decision. Repeat with missing relation data, with a parent and Sub-issues, and with a contradicting label. Create the owner plan and read the owner decision for an Issue without labels.

<a id="ora-kind-004"></a>
<a id="ora-kind-004-no-label-removes-an-approval"></a>
#### 4.4.1 ORA-KIND-004 No label removes an approval

Without the decision the publication stops with 0 writes. With the decision it is published. An undecided kind stops the plan and the publication with 0 writes.
