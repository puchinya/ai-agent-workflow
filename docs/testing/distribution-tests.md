<!-- agent-doc-type: test-specification -->
<!-- agent-doc-schema: 2 -->
# Distribution Test Specification

- Status: Approved
- Owning specification: ../specs/

<!-- contents:start -->
**Contents**
- [1 Test purpose](#1-test-purpose)
- [2 Test conditions and oracles](#2-test-conditions-and-oracles)
  - [2.1 TST-DIST-001 OpenAI package boundary](#21-tst-dist-001-openai-package-boundary)
    - [2.1.1 ORA-DIST-001 Expected result](#211-ora-dist-001-expected-result)
  - [2.2 TST-DIST-002 Claude package boundary](#22-tst-dist-002-claude-package-boundary)
    - [2.2.1 ORA-DIST-002 Expected result](#221-ora-dist-002-expected-result)
  - [2.3 TST-DIST-003 Antigravity package boundary](#23-tst-dist-003-antigravity-package-boundary)
    - [2.3.1 ORA-DIST-003 Expected result](#231-ora-dist-003-expected-result)
  - [2.4 TST-DIST-004 Deterministic generation and check](#24-tst-dist-004-deterministic-generation-and-check)
    - [2.4.1 ORA-DIST-004 Expected result](#241-ora-dist-004-expected-result)
  - [2.5 TST-DIST-005 Release asset contract](#25-tst-dist-005-release-asset-contract)
    - [2.5.1 ORA-DIST-005 Expected result](#251-ora-dist-005-expected-result)
  - [2.6 TST-DIST-006 Observable package behavior](#26-tst-dist-006-observable-package-behavior)
    - [2.6.1 ORA-DIST-006 Expected result](#261-ora-dist-006-expected-result)
  - [2.7 TST-DIST-007 Credential and network boundary](#27-tst-dist-007-credential-and-network-boundary)
    - [2.7.1 ORA-DIST-007 Expected result](#271-ora-dist-007-expected-result)
  - [2.8 TST-DIST-008 Failure and publication boundary](#28-tst-dist-008-failure-and-publication-boundary)
    - [2.8.1 ORA-DIST-008 Expected result](#281-ora-dist-008-expected-result)
  - [2.9 TST-DIST-009 Entry documents describe current work only](#29-tst-dist-009-entry-documents-describe-current-work-only)
    - [2.9.1 ORA-DIST-009 Expected result](#291-ora-dist-009-expected-result)
  - [2.10 TST-DIST-010 Shared rules have one source](#210-tst-dist-010-shared-rules-have-one-source)
    - [2.10.1 ORA-DIST-010 Expected result](#2101-ora-dist-010-expected-result)
  - [2.11 TST-DIST-011 Limits without a Ruleset](#211-tst-dist-011-limits-without-a-ruleset)
    - [2.11.1 ORA-DIST-011 Expected result](#2111-ora-dist-011-expected-result)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
- [TST-DIST-001](#tst-dist-001) — 2.1 TST-DIST-001 OpenAI package boundary
- [ORA-DIST-001](#ora-dist-001) — 2.1.1 ORA-DIST-001 Expected result
- [TST-DIST-002](#tst-dist-002) — 2.2 TST-DIST-002 Claude package boundary
- [ORA-DIST-002](#ora-dist-002) — 2.2.1 ORA-DIST-002 Expected result
- [TST-DIST-003](#tst-dist-003) — 2.3 TST-DIST-003 Antigravity package boundary
- [ORA-DIST-003](#ora-dist-003) — 2.3.1 ORA-DIST-003 Expected result
- [TST-DIST-004](#tst-dist-004) — 2.4 TST-DIST-004 Deterministic generation and check
- [ORA-DIST-004](#ora-dist-004) — 2.4.1 ORA-DIST-004 Expected result
- [TST-DIST-005](#tst-dist-005) — 2.5 TST-DIST-005 Release asset contract
- [ORA-DIST-005](#ora-dist-005) — 2.5.1 ORA-DIST-005 Expected result
- [TST-DIST-006](#tst-dist-006) — 2.6 TST-DIST-006 Observable package behavior
- [ORA-DIST-006](#ora-dist-006) — 2.6.1 ORA-DIST-006 Expected result
- [TST-DIST-007](#tst-dist-007) — 2.7 TST-DIST-007 Credential and network boundary
- [ORA-DIST-007](#ora-dist-007) — 2.7.1 ORA-DIST-007 Expected result
- [TST-DIST-008](#tst-dist-008) — 2.8 TST-DIST-008 Failure and publication boundary
- [ORA-DIST-008](#ora-dist-008) — 2.8.1 ORA-DIST-008 Expected result
- [TST-DIST-009](#tst-dist-009) — 2.9 TST-DIST-009 Entry documents describe current work only
- [ORA-DIST-009](#ora-dist-009) — 2.9.1 ORA-DIST-009 Expected result
- [TST-DIST-010](#tst-dist-010) — 2.10 TST-DIST-010 Shared rules have one source
- [ORA-DIST-010](#ora-dist-010) — 2.10.1 ORA-DIST-010 Expected result
- [TST-DIST-011](#tst-dist-011) — 2.11 TST-DIST-011 Limits without a Ruleset
- [ORA-DIST-011](#ora-dist-011) — 2.11.1 ORA-DIST-011 Expected result
<!-- heading-map:end -->


<a id="test-purpose"></a>
## 1 Test purpose

Define reproducible conditions and expected results independently of implementation details.

<a id="test-conditions-and-oracles"></a>
## 2 Test conditions and oracles

<a id="tst-dist-001"></a>
<a id="tst-dist-001-openai-package-boundary"></a>
### 2.1 TST-DIST-001 OpenAI package boundary

**Setup and action:** Build the OpenAI package and validate its root manifest and marketplace target.

<a id="ora-dist-001"></a>
<a id="ora-dist-001-expected-result"></a>
#### 2.1.1 ORA-DIST-001 Expected result

The OpenAI manifest and sole marketplace entry are named `p-ases`; all 17 Skills and the repository-contained `./dist/openai` source are present. `hooks/hooks.json` holds exactly the two approval-order hooks.

<a id="tst-dist-002"></a>
<a id="tst-dist-002-claude-package-boundary"></a>
### 2.2 TST-DIST-002 Claude package boundary

**Setup and action:** Build the Claude package and validate nested manifest and marketplace metadata.

<a id="ora-dist-002"></a>
<a id="ora-dist-002-expected-result"></a>
#### 2.2.1 ORA-DIST-002 Expected result

The `p-ases` Claude manifest and one repository-contained `./dist/claude` source are present and names match. `hooks/hooks.json` holds exactly the two approval-order hooks and the two hooks for the question dialog.

<a id="tst-dist-003"></a>
<a id="tst-dist-003-antigravity-package-boundary"></a>
### 2.3 TST-DIST-003 Antigravity package boundary

**Setup and action:** Build the Antigravity package and validate its local/manual manifest.

<a id="ora-dist-003"></a>
<a id="ora-dist-003-expected-result"></a>
#### 2.3.1 ORA-DIST-003 Expected result

Only allowed schema properties and resources are present; no marketplace capability is claimed. A hook file is rejected.

<a id="tst-dist-004"></a>
<a id="tst-dist-004-deterministic-generation-and-check"></a>
### 2.4 TST-DIST-004 Deterministic generation and check

**Setup and action:** Build twice from identical canonical sources and alter one generated byte before check. Validate a missing hook file, an added event, and a changed command.

<a id="ora-dist-004"></a>
<a id="ora-dist-004-expected-result"></a>
#### 2.4.1 ORA-DIST-004 Expected result

Independent builds are byte-identical and contain `runtime/p_ases/` plus exactly 17 Skills per host; the validator refuses each changed hook definition. The check reports missing, extra, and edited files without writing or repairing them.

<a id="tst-dist-005"></a>
<a id="tst-dist-005-release-asset-contract"></a>
### 2.5 TST-DIST-005 Release asset contract

**Setup and action:** Package valid and invalid stable tags in temporary directories. Compare the complete Release `verify` matrix and step sequence with CI. In an isolated repository fixture, run the same documentation and traceability validators with one broken local documentation link and one broken requirement-to-source mapping.

<a id="ora-dist-005"></a>
<a id="ora-dist-005-expected-result"></a>
#### 2.5.1 ORA-DIST-005 Expected result

Release `verify` matches CI across Ubuntu 3.10/3.14, Windows 3.14, and macOS 3.14, including install, docs validation/format, all three traceability scopes, and the existing `16-skills-package` gate identifier validating the current 17-Skill inventory.

Documentation or traceability corruption returns nonzero before packaging can reach publication. Valid stable-tag output contains `p-ases-openai`, `p-ases-claude`, and `p-ases-antigravity` ZIPs plus `SHA256SUMS`; invalid input creates no assets.

<a id="tst-dist-006"></a>
<a id="tst-dist-006-observable-package-behavior"></a>
### 2.6 TST-DIST-006 Observable package behavior

**Setup and action:** Inspect package path lists and run each independent host validator.

<a id="ora-dist-006"></a>
<a id="ora-dist-006-expected-result"></a>
#### 2.6.1 ORA-DIST-006 Expected result

Each host package is independently inspectable and includes only its required shared resources.

<a id="tst-dist-007"></a>
<a id="tst-dist-007-credential-and-network-boundary"></a>
### 2.7 TST-DIST-007 Credential and network boundary

**Setup and action:** Run the build and the validation without network access, and inspect the generated outputs. Build twice and compare the packages with the canonical files.

<a id="ora-dist-007"></a>
<a id="ora-dist-007-expected-result"></a>
#### 2.7.1 ORA-DIST-007 Expected result

The packages contain no credentials, no service endpoints, and no copied consumer state. The build and the validation need no network access and fetch no external schema.

**Note:** No automated test blocks the network or searches the packages for credentials ([#140](https://github.com/puchinya/ai-agent-workflow/issues/140)).

<a id="tst-dist-008"></a>
<a id="tst-dist-008-failure-and-publication-boundary"></a>
### 2.8 TST-DIST-008 Failure and publication boundary

**Setup and action:** Package with an invalid tag, a schema error, and a changed generated file. Use a failed `verify` matrix and GitHub release lookup and upload errors. Inspect the order and the permissions of the jobs in the Release workflow.

<a id="ora-dist-008"></a>
<a id="ora-dist-008-expected-result"></a>
#### 2.8.1 ORA-DIST-008 Expected result

Each failure stops the publication, and the source and the tag do not change. An invalid tag or a changed generated file creates no asset and repairs nothing. The publish job needs the complete `verify` matrix, and it is the only job with write permission. A lookup error other than `release not found` or an upload error fails the job. A retry replaces the expected assets of the existing release.

**Note:** No automated test simulates a schema error during packaging, a failed matrix, or a GitHub lookup or upload error ([#140](https://github.com/puchinya/ai-agent-workflow/issues/140)).

<a id="tst-dist-009"></a>
<a id="tst-dist-009-entry-documents-describe-current-work-only"></a>
### 2.9 TST-DIST-009 Entry documents describe current work only

**Setup and action:** Search each entry document, the lifecycle standard, and their packaged copies for Issue, pull request, and comment numbers, and each example command for the number of a finished Issue. Read the record of the retired procedures.

<a id="ora-dist-009"></a>
<a id="ora-dist-009-expected-result"></a>
#### 2.9.1 ORA-DIST-009 Expected result

Only #26 to #32 in `integration-validation` and #57 in `delivery-control` occur, and each of these Skills states that the runtime fixes the number. No other number of an Issue, pull request, or comment occurs. The Skill for the parent also says that its steps cannot pass now. No README has the migration notice.

The record says that it is not normative and names the exact commit `36c544628e5e79fe7a32a4f09c68240c835ffdae` that holds the full text.

<a id="tst-dist-010"></a>
<a id="tst-dist-010-shared-rules-have-one-source"></a>
### 2.10 TST-DIST-010 Shared rules have one source

**Setup and action:** Compare the paragraphs of all Skills, adapters, and standards. Follow the links to the lifecycle standard in the repository and in each package. Read the standard for the rules that the Skills no longer repeat.

<a id="ora-dist-010"></a>
<a id="ora-dist-010-expected-result"></a>
#### 2.10.1 ORA-DIST-010 Expected result

No paragraph of 200 characters or more occurs in two documents. No paragraph of 400 characters or more occurs again with small changes, except the paragraph on the packaged approval hooks in the OpenAI and Claude guides.

Every Skill that hands over a lifecycle step links to the standard, every adapter names its packaged path, and the target exists in each package. The standard holds each of its rules on the order, corrections, Readiness, the session, the execution identity, live Admin commands, and the guard. The `user-review` Skill holds each step of the rework.

The Antigravity guide sends the decisions of the owner to the standard hosts.

<a id="tst-dist-011"></a>
<a id="tst-dist-011-limits-without-a-ruleset"></a>
### 2.11 TST-DIST-011 Limits without a Ruleset

**Setup and action:** Read the Ruleset section of `README.md` and `README.ja.md`.

<a id="ora-dist-011"></a>
<a id="ora-dist-011-expected-result"></a>
#### 2.11.1 ORA-DIST-011 Expected result

Each file states that `solo_owner` mode needs no Ruleset because of administrator permission, lists the checks before an ordinary merge, names the need for branch protection in `external_reviewer` mode and the limits of an exception merge, and states that a push or merge outside P-ASES cannot be stopped.
