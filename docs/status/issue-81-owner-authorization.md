# Issue 81 status

- Updated: 2026-11-29
- Current phase: `execution` (Issue labels read back as `phase:execution`, `kind:single` after ADC publication)
- Branch: `pases/issue-81-owner-authorization-cli`
- PR [#82](https://github.com/puchinya/ai-agent-workflow/pull/82) is open and unmerged.
- Latest runtime implementation commit: `07d0734c27d2175218bd76be3b71412f901befad`.
- Latest staged-gate documentation commit: `d1767769cfee3ee67ccdd598cda2e0fd6cb0ed05`.
- ADC successor source HEAD: `6f0be20722902e851e776c3b7090d8f291625933`.
- Current approved ADC: comment [#7249507024](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7249507024), SHA-256 `b36267029a2a9effed9cce640985f33a688ecfed32e98106c9d9c8eab933807b` (15,866 bytes). Its predecessor is approved comment [#7249004836](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7249004836), SHA-256 `5ba8c7351aca83ebe8bdbf529ebb236ff542c30976c6d98f5d5699833d6bd0c7`.

This status page is a milestone record. For live gate state, use the newest exact-subject P-ASES results and PR checks; records below explicitly identify their subject HEAD and become historical when HEAD changes.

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
- The staged gate change is recorded in `docs/specs/workflow-spec.md` and `docs/testing/pases-lifecycle-tests.md`; the three generated package spec copies were rebuilt from the canonical source with `python tools/build_dist.py`. The source correction that rejects foreign reserved decision markers before writes is recorded below.
- The latest Codex `ADC_SUPERSEDE` used approved plan SHA `bba1c053a73d508080629af0af6835469745714ff359ee3530e8c900bcb72c2c` at source HEAD `6f0be20722902e851e776c3b7090d8f291625933`. Owner decision comment #7249503503, publication comment #7249506526, ADC pointer #7249507572, and approved ADC comment #7249507024 were read back. `adc verify` returned `VERIFIED` for exact SHA `b36267029a2a9effed9cce640985f33a688ecfed32e98106c9d9c8eab933807b`, 15,866 bytes, state `approved`.
- The actual Codex TST-OAC-001 direct-approval and negative-control host event was run on source HEAD `6f0be20722902e851e776c3b7090d8f291625933` using operation plan `bba1c053a73d508080629af0af6835469745714ff359ee3530e8c900bcb72c2c`; canonical decision/publication/ADC readbacks were verified. This is evidence of that approved host operation and is not a smoke claim for the later corrected source HEAD.
- The TST-OAC-006 Verification-stage guard was freshly recorded PASS on HEAD `7718caff758c2de00bbd2fd5be7b049dde75b047`. At that snapshot Issue #81 was open in `phase:execution`, PR #82 was open/unmerged, Required CI passed, and Final Delivery operations had not run.
- The actual Final Delivery User Review and separate PR_MERGE host operations have not run. They remain required after exact-current-HEAD Verification, Acceptance, Self-Audit, Independent Review, Required CI, and Readiness; a merge also needs a separate exact-HEAD PR_MERGE decision.
- Claude Code smoke is recorded as NOT RUN at the user's direction and is nonblocking for this Issue's host gate. This does not claim Claude Code was validated.
- Codex User Review / PR_MERGE host evidence is NOT RUN. These stages still require their exact prerequisites, distinct plans and direct approvals; a real PR_MERGE also requires separate explicit authorization for the exact current PR HEAD.
- Exact-current-subject Verification comment #7250243512 passed with result SHA `794d65194153ab37eae431b8d671bfa4f26eef4995961f223d6a2963791e8e58`; Acceptance comment #7250261711 passed with result SHA `3252a987cbc69effaeacb7276872e47b352258f1699158b94b407fb5d4ada1d5`. Both bind verification plan `16d43d62877f3ab07e65cfe797a33b057fefc0d45e823d7712439a89bdc18f53`, subject SHA `d64374880bda37f6a7f5eb46cbda4895a920f9637287056f201b8268e6aeb2f9`, and HEAD `7718caff758c2de00bbd2fd5be7b049dde75b047`; these are historical after any new commit.
- The independent review on pre-correction HEAD `0f2d49b7bf95fb3bab75afee21a810b203176862` found a blocking REQ-OAC-005 preflight gap. The correction now includes every reserved marker in authorization-writer preflight, preserving outsider comments as User Review feedback, and adds a zero-write regression test. Review results for earlier HEADs are not current-head approval.
- The correction remains within approved ADC comment #7249507024 / SHA-256 `b36267029a2a9effed9cce640985f33a688ecfed32e98106c9d9c8eab933807b`; no new ADC generation is needed or planned for this code fix.

<a id="3-verification-evidence"></a>
## 3 Verification evidence

- The one-shot `ADC_SUPERSEDE` for plan `bba1c053a73d508080629af0af6835469745714ff359ee3530e8c900bcb72c2c` returned a canonical approved successor chain. Owner decision comment [#7249503503](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7249503503) records the exact plan/scope/subject; ADC comment [#7249507024](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7249507024) is the approved payload and pointer comment [#7249507572](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7249507572) binds it to predecessor #7249004836.
- Independent `adc verify 81 --repo puchinya/ai-agent-workflow` returned `VERIFIED` for comment `7249507024`, exact SHA `b36267029a2a9effed9cce640985f33a688ecfed32e98106c9d9c8eab933807b`, 15,866 bytes, and approved state.
- The builder generated 281 package files; only the three approved generated `workflow-spec.md` copies changed. The root marketplace JSON SHA-256 remained `c7a73855b44b99be7dbef6470f993a156ebe1c3c3ae8308eacae7af25c28454d`.
- On pre-correction HEAD `0f2d49b7bf95fb3bab75afee21a810b203176862`, CI run [#46218016588](https://github.com/puchinya/ai-agent-workflow/actions/runs/46218016588) (#600) passed all five checks, the local unittest suite passed 701 tests, Verification #7249946616 passed with result SHA `dcd98de1ac1c9575cd320f55639deed368a730739e3f9e626dfcab83760789a3`, and Acceptance #7249964807 passed with result SHA `de8e31db5d699d33f660f12dc67149c3d093c71f4e4db6b64c3a27c275315643`. These exact-head results predate the source correction below.
- The independent review of pre-correction HEAD found that `_read_history` filtered out foreign-authored reserved owner-decision markers, allowing an ADC/PR_MERGE owner-decision POST before the complete-history validator rejected the marker during readback. The correction now includes every reserved marker in direct/list/direct preflight and adds a zero-write regression test.
- On committed HEAD `7718caff758c2de00bbd2fd5be7b049dde75b047`, the full unittest suite passed 702 tests; `p_ases docs validate --root .`, specification and test-oracle traceability, `tools/build_dist.py --check`, and `git diff --check` passed. GitHub Actions run [#46220899700](https://github.com/puchinya/ai-agent-workflow/actions/runs/46220899700) (#601) passed all five jobs. These checks and lifecycle results are exact to that HEAD and need refreshing after the status-only commit.
- On staged-gate documentation HEAD `d1767769cfee3ee67ccdd598cda2e0fd6cb0ed05`, `p_ases docs validate --root .`, specification/test-oracle traceability, `tools/build_dist.py --check`, and the 701-test unittest suite passed. GitHub Actions run [#46217033008](https://github.com/puchinya/ai-agent-workflow/actions/runs/46217033008) (#599) passed for that same HEAD. These historical results are superseded by the newer exact-HEAD evidence above.
- GitHub Actions run [#46212002329](https://github.com/puchinya/ai-agent-workflow/actions/runs/46212002329) on source HEAD `e8406bb` failed before tests at the distribution precheck because the three generated spec copies were stale; later jobs were skipped. After regenerating those files through `python tools/build_dist.py`, exact-head run [#46212906584](https://github.com/puchinya/ai-agent-workflow/actions/runs/46212906584) passed all CI jobs on HEAD `3d96360`, including unit tests, documentation validation, specification traceability, generated distribution checks, and package validation.
- The preceding implementation HEAD `bb1b9ba` had 701 local tests passing and CI run [#46208491413](https://github.com/puchinya/ai-agent-workflow/actions/runs/46208491413) passed 5/5 checks. Those results predate the approved ADC successor and documentation update.

<a id="4-untested"></a>
## 4 Untested

- TST-OAC-001 is recorded for the approved Codex host operation on source HEAD `6f0be20722902e851e776c3b7090d8f291625933`; it does not claim a repeat against corrected code. The Verification plan explicitly records this boundary.
- TST-OAC-006 Verification-stage guard: PASS on HEAD `7718caff758c2de00bbd2fd5be7b049dde75b047`. Final Delivery User Review and PR_MERGE Codex host stages: NOT RUN; they remain required after current-head Readiness. Merge requires a separate exact-HEAD approval.
- Claude Code smoke: NOT RUN as explicitly directed; this is nonblocking for this Issue's host gate and is not reported as PASS.
- At this status snapshot, fresh exact-current-HEAD Verification, Acceptance, Self-Audit, Independent Review, Required CI, and Readiness after the status-only commit are the next checkpoint. Final Delivery remains NOT RUN. Claude Code smoke remains NOT RUN and is nonblocking under the user's explicit direction.

<a id="5-next-checkpoint"></a>
## 5 Next checkpoint

At this snapshot, the next checkpoint is to refresh exact-current-HEAD checks and P-ASES gates. After Readiness, start the distinct Codex User Review operation. PR_MERGE remains a later, separate operation and requires explicit authorization for the exact current PR HEAD; keep PR #82 open until then.
