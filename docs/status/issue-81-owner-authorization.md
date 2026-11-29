# Issue 81 status

- Updated: 2026-11-29
- Current phase: `execution` (Issue labels read back as `phase:execution`, `kind:single` after ADC publication)
- Branch: `pases/issue-81-owner-authorization-cli`
- PR [#82](https://github.com/puchinya/ai-agent-workflow/pull/82) is open and unmerged.
- Latest runtime implementation commit: `07d0734c27d2175218bd76be3b71412f901befad`.
- Latest source HEAD: `3d96360371f850112a355fa2a8538384dec9bba6` (`docs(issue-81): sync generated host spec copies`).
- Current approved ADC: comment [#7249004836](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7249004836), SHA-256 `5ba8c7351aca83ebe8bdbf529ebb236ff542c30976c6d98f5d5699833d6bd0c7` (14,102 bytes). Its predecessor is approved comment [#7248842984](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7248842984), SHA-256 `e76546794288b633baf6f583fe70a2ecd68db655f91fa97f291aea7a581c8264`.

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
- Issue #81 remains at `phase:execution`; ADC publication did not mutate Issue labels or Phase.

<a id="2-in-progress"></a>
## 2 In progress

- PR #82 remains open and unmerged on branch `pases/issue-81-owner-authorization-cli`.
- The approved gate change is recorded in `docs/specs/workflow-spec.md` and `docs/testing/pases-lifecycle-tests.md`. The three generated package spec copies were regenerated from the canonical source with `python tools/build_dist.py`; runtime code and executable tests are unchanged.
- The latest Codex `ADC_SUPERSEDE` used approved plan SHA `dcc3824bfc8412950b981a5a93f868799ea0675eeef04d100a1d9d9051a99b78` at source HEAD `e8406bb3c94dfecae95999c0382bafe8f5082257`. Owner decision and approved ADC comments were read back as #7249001581 and #7249004836. This establishes the positive approval/publication observation for TST-OAC-001. The negative-control observation is still NOT RUN, so TST-OAC-001 is not yet complete.
- Claude Code smoke is recorded as NOT RUN at the user's direction and is nonblocking for this Issue's host gate. This does not claim Claude Code was validated.
- Codex User Review / PR_MERGE host evidence is NOT RUN. These stages still require their exact prerequisites, distinct plans and direct approvals; a real PR_MERGE also requires separate explicit authorization for the exact current PR HEAD.
- Existing Verification, Acceptance, Self-Audit, and Independent Review records bind to earlier ADC generations and PR subjects. They are historical and do not verify the current ADC generation or current HEAD.

<a id="3-verification-evidence"></a>
## 3 Verification evidence

- Owner decision comment [#7249001581](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7249001581) and ADC comment [#7249004836](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7249004836) were returned by the one-shot `ADC_SUPERSEDE` commit as `PUBLISHED`.
- Independent `adc verify 81 --repo puchinya/ai-agent-workflow` returned `VERIFIED` for comment `7249004836`, exact bytes, and approved state.
- GitHub Actions run [#46212002329](https://github.com/puchinya/ai-agent-workflow/actions/runs/46212002329) on source HEAD `e8406bb` failed before tests at the distribution precheck because the three generated spec copies were stale; later jobs were skipped. After regenerating those files through `python tools/build_dist.py`, exact-head run [#46212906584](https://github.com/puchinya/ai-agent-workflow/actions/runs/46212906584) passed all CI jobs on HEAD `3d96360`, including unit tests, documentation validation, specification traceability, generated distribution checks, and package validation.
- The preceding implementation HEAD `bb1b9ba` had 701 local tests passing and CI run [#46208491413](https://github.com/puchinya/ai-agent-workflow/actions/runs/46208491413) passed 5/5 checks. Those results predate the approved ADC successor and documentation update.

<a id="4-untested"></a>
## 4 Untested

- TST-OAC-001 negative control on Codex: NOT RUN. The exact ADC approval/publication positive observation passed; an ambiguous/indirect response was not exercised as a separate control.
- TST-OAC-006 on Codex: User Review and PR_MERGE host stages are NOT RUN. The current Phase and new-subject Verification/Acceptance prerequisites do not permit those plans yet; merge requires a separate exact-HEAD approval.
- Claude Code smoke: NOT RUN as explicitly directed; this is nonblocking for this Issue's host gate and is not reported as PASS.
- Fresh Verification, Acceptance, Self-Audit, Independent Review, Readiness, and Final Delivery for the new ADC and final PR HEAD: NOT RUN.

<a id="5-next-checkpoint"></a>
## 5 Next checkpoint

Record current-HEAD Verification and Acceptance evidence for the successor ADC, rerun Self-Audit and Independent Review, then proceed through Readiness and User Review. TST-OAC-001 still needs its Codex negative control. PR_MERGE remains a distinct exact-plan authorization and may run only after the repository owner explicitly approves merging the exact current PR HEAD.
