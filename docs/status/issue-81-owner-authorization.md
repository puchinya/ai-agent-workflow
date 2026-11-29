# Issue 81 status

- Updated: 2026-11-29
- Current phase: `execution` (Issue labels read back as `phase:execution`, `kind:single` after ADC publication)
- Branch: `pases/issue-81-owner-authorization-cli`
- PR [#82](https://github.com/puchinya/ai-agent-workflow/pull/82) is open and unmerged.
- Latest runtime implementation commit: `07d0734c27d2175218bd76be3b71412f901befad`.
- Latest source HEAD before this gate-documentation update: `bb1b9ba33074d36d3f3626462441aed12f09ed6b`.
- Current approved ADC: comment [#7248842984](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7248842984), SHA-256 `e76546794288b633baf6f583fe70a2ecd68db655f91fa97f291aea7a581c8264` (13,724 bytes). Its predecessor is approved comment [#7240361510](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7240361510), SHA-256 `89c948332a87e5b948b0dbf253b4a7d551d5fac486ecbbe0bf43c4211481eb5a`.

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
- Issue #81 remains at `phase:execution`; ADC publication did not mutate Issue labels or Phase.

<a id="2-in-progress"></a>
## 2 In progress

- PR #82 remains open and unmerged on branch `pases/issue-81-owner-authorization-cli`.
- This documentation update records the approved gate change in `docs/specs/workflow-spec.md` and `docs/testing/pases-lifecycle-tests.md`. It does not change runtime code, executable test code, or generated distributions.
- The exact Codex `ADC_SUPERSEDE` approval was executed on source HEAD `bb1b9ba33074d36d3f3626462441aed12f09ed6b`. It establishes the positive approval/publication observation for TST-OAC-001. The negative-control observation is still NOT RUN, so TST-OAC-001 is not yet complete.
- Claude Code smoke is recorded as NOT RUN at the user's direction and is nonblocking for this Issue's host gate. This does not claim Claude Code was validated.
- Codex User Review / PR_MERGE host evidence is NOT RUN. These stages still require their exact prerequisites, distinct plans and direct approvals; a real PR_MERGE also requires separate explicit authorization for the exact current PR HEAD.
- Existing Verification, Acceptance, Self-Audit, and Independent Review records bind to the predecessor ADC and earlier PR subjects. They are historical and do not verify the current ADC generation.

<a id="3-verification-evidence"></a>
## 3 Verification evidence

- ADC candidate validation: `python -m p_ases adc validate 81 .p_ases/plan-inputs/81/adc-successor-codex-required.md --repo puchinya/ai-agent-workflow` returned `VALID`; SHA-256 `e76546794288b633baf6f583fe70a2ecd68db655f91fa97f291aea7a581c8264`, 13,724 bytes.
- Owner plan: `ADC_SUPERSEDE`, plan SHA `4c2ed18f2697ad1453f4aa4f84b06cb1f9abead7aa2908221e930f912ec05566`, approval-scope SHA `e08267ccab08b2df3e12d6e45a321335bc55d34b5d92f774aae6b542034f73b1`, source HEAD `bb1b9ba33074d36d3f3626462441aed12f09ed6b`.
- Owner decision comment [#7248839050](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7248839050) and ADC comment [#7248842984](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7248842984) were returned by the one-shot commit as `PUBLISHED`.
- Independent `adc verify 81 --repo puchinya/ai-agent-workflow` returned `VERIFIED` for comment `7248842984`, exact bytes, and approved state.
- Before this gate-only docs change, PR HEAD `bb1b9ba33074d36d3f3626462441aed12f09ed6b` had 701 local tests passing and GitHub Actions run [#46208491413](https://github.com/puchinya/ai-agent-workflow/actions/runs/46208491413) passed 5/5 checks. New CI and exact-subject P-ASES verification for the docs HEAD remain pending.

<a id="4-untested"></a>
## 4 Untested

- TST-OAC-001 negative control on Codex: NOT RUN. The exact ADC approval/publication positive observation passed; an ambiguous/indirect response was not exercised as a separate control.
- TST-OAC-006 on Codex: User Review and PR_MERGE host stages are NOT RUN. The current Phase and new-subject Verification/Acceptance prerequisites do not permit those plans yet; merge requires a separate exact-HEAD approval.
- Claude Code smoke: NOT RUN as explicitly directed; this is nonblocking for this Issue's host gate and is not reported as PASS.
- Fresh Verification, Acceptance, Self-Audit, Independent Review, Readiness, and Final Delivery for the new ADC and final PR HEAD: NOT RUN.

<a id="5-next-checkpoint"></a>
## 5 Next checkpoint

Finish and commit the approved spec/Oracle/status updates, then run the required checks and obtain exact-head CI. Record the remaining Codex TST-OAC-001 negative control, produce fresh Verification and Acceptance evidence for the successor ADC, and rerun Self-Audit and Independent Review. Then proceed through Readiness and User Review. PR_MERGE remains a distinct exact-plan authorization and may run only after the repository owner explicitly approves merging the exact current PR HEAD.
