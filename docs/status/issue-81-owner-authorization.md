# Issue 81 status

- Updated: 2026-11-29
- Current phase: `execution` (Issue labels read back as `phase:execution`, `kind:single` after ADC publication)
- Branch: `pases/issue-81-owner-authorization-cli`
- PR [#82](https://github.com/puchinya/ai-agent-workflow/pull/82) is open and unmerged.
- Latest runtime implementation commit: `07d0734c27d2175218bd76be3b71412f901befad`.
- Latest staged-gate documentation commit: `d1767769cfee3ee67ccdd598cda2e0fd6cb0ed05`.
- ADC successor source HEAD: `6f0be20722902e851e776c3b7090d8f291625933`.
- Current approved ADC: comment [#7249507024](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7249507024), SHA-256 `b36267029a2a9effed9cce640985f33a688ecfed32e98106c9d9c8eab933807b` (15,866 bytes). Its predecessor is approved comment [#7249004836](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7249004836), SHA-256 `5ba8c7351aca83ebe8bdbf529ebb236ff542c30976c6d98f5d5699833d6bd0c7`.

<!-- contents:start -->
**Contents**
- [1 Completed](#1-completed)
- [2 In progress](#2-in-progress)
- [3 Verification evidence](#3-verification-evidence)
- [4 Untested](#4-untested)
- [5 Next checkpoint](#5-next-checkpoint)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
<!-- heading-map:end -->


<a id="1-completed"></a>
## 1 Completed

- Implemented the approved Issue #81 contract for standard-host Owner authorization of ordinary ADC approval/supersession and PR merge operations. Added V4 owner-decision and User Review carriers, exact-scope plan validation, clean-HEAD and owner checks, safe write/readback, and read-only recovery while preserving V1/V2/V3 behavior and specialized Issue routes.
- Updated ADC authoring guidance so ADC prose and its approval presentation use the user's language. Parser-required headings, identifiers, machine tokens, paths, and hashes remain exact.
- Fixed ordinary PR_MERGE read-only recovery when GitHub auto-closes the target Issue after a successful merge. Commit `07d0734` requires exact canonical merge-attempt intent, matching V4 owner decision, and the owner-merged authorized PR HEAD before reading a closed Issue; regression tests cover success and rejection cases.
- Published the gate-only ADC successor with `ADC_SUPERSEDE`. The Issue-specific host gate requires Codex; Claude Code NOT RUN is nonblocking under the user's explicit instruction. User Review, PR_MERGE, Final Delivery, and exact-HEAD merge authorization gates remain unchanged.
- Published the generated-document correction successor. The same host-gate requirements remain; the change set now includes only the three generated `workflow-spec.md` copies in `dist/`, produced by `tools/build_dist.py`.
- Published the staged-lifecycle ADC successor. Verification now requires the Codex TST-OAC-001 and TST-OAC-006 prerequisite guard; actual User Review and separate PR_MERGE host operations remain required in Final Delivery after Readiness. Claude Code remains NOT RUN and nonblocking by explicit instruction.
- Issue #81 remains at `phase:execution`; ADC publication did not mutate Issue labels or Phase.

<a id="2-in-progress"></a>
## 2 In progress

- PR #82 remains open and unmerged on branch `pases/issue-81-owner-authorization-cli`.
- The staged gate change is recorded in `docs/specs/workflow-spec.md` and `docs/testing/pases-lifecycle-tests.md`; the three generated package spec copies were rebuilt from the canonical source with `python tools/build_dist.py`. Runtime code and executable tests are unchanged.
- The latest Codex `ADC_SUPERSEDE` used approved plan SHA `bba1c053a73d508080629af0af6835469745714ff359ee3530e8c900bcb72c2c` at source HEAD `6f0be20722902e851e776c3b7090d8f291625933`. Owner decision comment #7249503503, publication comment #7249506526, ADC pointer #7249507572, and approved ADC comment #7249507024 were read back. `adc verify` returned `VERIFIED` for exact SHA `b36267029a2a9effed9cce640985f33a688ecfed32e98106c9d9c8eab933807b`, 15,866 bytes, state `approved`.
- The standard Codex direct approval/publication observation is positive evidence for TST-OAC-001. Its negative-control observation remains NOT RUN, so TST-OAC-001 is not complete.
- Verification-stage TST-OAC-006 guard and Final Delivery User Review/PR_MERGE host operations are NOT RUN. The latter remain required after exact-current-HEAD Verification, Acceptance, Self-Audit, Independent Review, Required CI, and Readiness; a merge also needs a separate exact-HEAD PR_MERGE decision.
- Claude Code smoke is recorded as NOT RUN at the user's direction and is nonblocking for this Issue's host gate. This does not claim Claude Code was validated.
- Codex User Review / PR_MERGE host evidence is NOT RUN. These stages still require their exact prerequisites, distinct plans and direct approvals; a real PR_MERGE also requires separate explicit authorization for the exact current PR HEAD.
- The earlier Verification, Acceptance, Self-Audit, and Independent Review records bind to older ADC generations/PR subjects and are not current evidence. Current-subject Verification, Acceptance, Self-Audit, Independent Review, and Readiness remain to be recorded.

<a id="3-verification-evidence"></a>
## 3 Verification evidence

- The one-shot `ADC_SUPERSEDE` for plan `bba1c053a73d508080629af0af6835469745714ff359ee3530e8c900bcb72c2c` returned a canonical approved successor chain. Owner decision comment [#7249503503](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7249503503) records the exact plan/scope/subject; ADC comment [#7249507024](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7249507024) is the approved payload and pointer comment [#7249507572](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7249507572) binds it to predecessor #7249004836.
- Independent `adc verify 81 --repo puchinya/ai-agent-workflow` returned `VERIFIED` for comment `7249507024`, exact SHA `b36267029a2a9effed9cce640985f33a688ecfed32e98106c9d9c8eab933807b`, 15,866 bytes, and approved state.
- The builder generated 281 package files; only the three approved generated `workflow-spec.md` copies changed. The root marketplace JSON SHA-256 remained `c7a73855b44b99be7dbef6470f993a156ebe1c3c3ae8308eacae7af25c28454d`.
- On staged-gate documentation HEAD `d1767769cfee3ee67ccdd598cda2e0fd6cb0ed05`, `p_ases docs validate --root .`, specification/test-oracle traceability, `tools/build_dist.py --check`, and the 701-test unittest suite passed. GitHub Actions run [#46217033008](https://github.com/puchinya/ai-agent-workflow/actions/runs/46217033008) (#599) passed for that same HEAD. The status-record follow-up commit changes the PR HEAD, so its required exact-HEAD checks and P-ASES evidence must be refreshed.
- GitHub Actions run [#46212002329](https://github.com/puchinya/ai-agent-workflow/actions/runs/46212002329) on source HEAD `e8406bb` failed before tests at the distribution precheck because the three generated spec copies were stale; later jobs were skipped. After regenerating those files through `python tools/build_dist.py`, exact-head run [#46212906584](https://github.com/puchinya/ai-agent-workflow/actions/runs/46212906584) passed all CI jobs on HEAD `3d96360`, including unit tests, documentation validation, specification traceability, generated distribution checks, and package validation.
- The preceding implementation HEAD `bb1b9ba` had 701 local tests passing and CI run [#46208491413](https://github.com/puchinya/ai-agent-workflow/actions/runs/46208491413) passed 5/5 checks. Those results predate the approved ADC successor and documentation update.

<a id="4-untested"></a>
## 4 Untested

- TST-OAC-001 negative control on Codex: NOT RUN. The exact ADC approval/publication positive observation passed; an ambiguous/indirect response was not exercised as a separate control.
- TST-OAC-006 Verification-stage guard: NOT RUN. Final Delivery User Review and PR_MERGE Codex host stages: NOT RUN and remain required for Issue completion; they cannot start until their exact prerequisites pass. Merge requires a separate exact-HEAD approval.
- Claude Code smoke: NOT RUN as explicitly directed; this is nonblocking for this Issue's host gate and is not reported as PASS.
- Fresh current-HEAD Verification, Acceptance, Self-Audit, Independent Review, Required CI, Readiness, and Final Delivery for the new ADC: NOT RUN or pending.

<a id="5-next-checkpoint"></a>
## 5 Next checkpoint

Refresh the exact-HEAD Verification, Acceptance, Self-Audit, Independent Review, Required CI, and Readiness evidence after the status-record update. Complete the TST-OAC-001 Codex negative control and the Verification-stage TST-OAC-006 guard. After Readiness, perform the distinct Codex User Review and PR_MERGE operations for Final Delivery; the latter requires separate explicit authorization for the exact current PR HEAD.
