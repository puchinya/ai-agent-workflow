# Issue 81 status

- Updated: 2026-11-29
- Current phase: `execution` (P-ASES returned `ADVANCED`; Issue labels read back as `phase:execution`, `kind:single`)
- Branch: `pases/issue-81-owner-authorization-cli`
- Latest runtime implementation commit: `07d0734c27d2175218bd76be3b71412f901befad`
- Latest validated PR snapshot before this status refresh: `d888b73566a2d490bff8017a72cd7e78c9fc7732` (status-only follow-up may advance the PR HEAD).
- PR [#82](https://github.com/puchinya/ai-agent-workflow/pull/82) remains open and unmerged.
- Approved ADC: comment [#7240361510](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7240361510), SHA-256 `89c948332a87e5b948b0dbf253b4a7d551d5fac486ecbbe0bf43c4211481eb5a`.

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
- Fixed ordinary PR_MERGE read-only recovery when GitHub auto-closes the target Issue after a successful merge. Commit `07d0734` requires the exact canonical merge-attempt intent, matching V4 owner decision, and owner-merged authorized PR HEAD before reading a closed Issue; tests cover success and rejection without intent or with a wrong HEAD, merger, or symlinked intent.
- Refreshed the READY receipt for implementation HEAD `525911fb25ee3b45606f6a92b78a76d37a523a62`. GitHub comment [#7242021086](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7242021086) records `PASES_PHASE_READY_REFRESH_V1`; direct/list/direct readback passed.
- Advanced Issue #81 from `ready` to `execution` using P-ASES; the command returned `ADVANCED` and final labels were read back.

<a id="2-in-progress"></a>
## 2 In progress

- PR #82 is open and bound to Issue #81. The latest validated implementation snapshot is `d888b73566a2d490bff8017a72cd7e78c9fc7732`; it includes the closed-Issue PR_MERGE recovery fix from `07d0734` and the follow-up status commit `d888b73`.
- Current-snapshot CI [run #46206137129](https://github.com/puchinya/ai-agent-workflow/actions/runs/46206137129) passed all five checks. The full local suite passed 701 tests.
- The exact-subject P-ASES Verification and Acceptance results are BLOCKED because manual host evidence for TST-OAC-001 and TST-OAC-006 was recorded as SKIPPED. Verification comment [#7248187097](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7248187097); Acceptance comment [#7248199103](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7248199103).
- The exact-subject Self-Audit is BLOCKED on those same manual items. The independent review covered all 14 requirement/checklist units at `d888b73`; it found no remaining A/B/C code issue and confirmed the closed-Issue recovery fix. Its CONCERNS verdict records the incomplete host smoke and the stale status wording being corrected by this update.
- A Codex-host ADC_SUPERSEDE smoke passed at source HEAD `8341ad1`. Owner decision comment [#7243986493](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7243986493) records the V4 operator-reported decision for approved plan `c200ca5649b5d617f0688108033c7cf86bb81bbb2b47a17d402cfd70e14add98`. P-ASES resume readback returned `PUBLISHED`; ADC verification remained `VERIFIED` at comment `7240361510` because the approved candidate bytes matched the current ADC.
- Claude Code smoke was skipped at the user's direction. User Review and PR_MERGE host smoke remain NOT RUN. Issue #81 remains in `execution`; PR merge, release, tag push, parent activation, and Issue #26 closure have not been authorized or performed.

<a id="3-verification-evidence"></a>
## 3 Verification evidence

- Full local suite after the closed-Issue recovery fix: 701 tests passed in 48.869 seconds on macOS 26.6.2 with CPython 3.13.0 at exact PR HEAD `d888b73566a2d490bff8017a72cd7e78c9fc7732`.
- `python tools/build_dist.py` regenerated 281 files; `python tools/build_dist.py --check` and `python tools/validate_dist.py` passed for OpenAI, Claude Code, and Antigravity.
- Targeted suite: `tests/test_p_ases_cli.py` 39 passed, including regression coverage for ordinary ADC_SUPERSEDE preflight validation.
- Exact PR HEAD Actions run [#46206137129](https://github.com/puchinya/ai-agent-workflow/actions/runs/46206137129) on `d888b73566a2d490bff8017a72cd7e78c9fc7732`: all 5 checks passed (four OS/Python test matrix jobs and PR metadata).
- `python -m p_ases docs format --check`: CLEAN; `python -m p_ases docs validate`: VALID.
- `python tools/build_dist.py --check`: all 281 generated files match; `python tools/validate_dist.py`: OpenAI, Claude Code, and Antigravity packages validate independently.
- `git diff --check`: clean.
- Verification result SHA `924ab0096f53c31057e4698f55d6745600bf184b8620cbdc9e081c8d58f32c11` is BLOCKED; Acceptance result SHA `19b31c91dfa3d9295a129e2f5f067424330802b991920d91b4e08584376c30e5` is BLOCKED; Self-Audit SHA `0c90e33e95e870ef50e5e7495bd6579182c94ed5328fb5756b558bf4d812eab0` is BLOCKED. These records bind to exact PR HEAD `d888b73` and Plan `a19668bee98daa36b1207957641a4c005edd6e75e16e5ed619637b0154a4e51f`.
- Independent Review SHA `d5cdeaa4412c373d2f1f523a0a52f77584edc3ac69329e1213ab9165e1617f76` covers all 14 units at `d888b73` with verdict CONCERNS and LIMITED provenance confidence.

<a id="4-untested"></a>
## 4 Untested

- Claude Code native host smoke: NOT RUN (skipped at the user's direction).
- Codex User Review and PR_MERGE host smoke: NOT RUN. The current phase and missing Verification, Acceptance, and User Review session do not permit those plans. PR_MERGE also requires a separate exact-HEAD authorization.
- Manual host evidence for TST-OAC-001 and TST-OAC-006 remains SKIPPED, so Verification, Acceptance, Self-Audit, and Independent Review do not PASS. Existing records bind to PR HEAD `d888b73`; a new PR HEAD requires fresh exact-subject records.

<a id="5-next-checkpoint"></a>
## 5 Next checkpoint

Issue completion remains subject to the approved ADC's exact-subject gates. The latest validated implementation snapshot has green exact-head CI, with Verification, Acceptance, Self-Audit, and Independent Review BLOCKED/CONCERNS on the skipped manual host evidence. Claude Code smoke remains NOT RUN as directed. User Review and PR_MERGE host smoke have not been run; PR_MERGE requires its own distinct exact-head authorization. Any further source or status commit requires fresh exact-head CI and audit records.
