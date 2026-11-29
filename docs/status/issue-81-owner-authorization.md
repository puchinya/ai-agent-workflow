# Issue 81 status

- Updated: 2026-11-29
- Current phase: `execution` (P-ASES returned `ADVANCED`; Issue labels read back as `phase:execution`, `kind:single`)
- Branch: `pases/issue-81-owner-authorization-cli`
- Latest runtime implementation commit: `07d0734c27d2175218bd76be3b71412f901befad`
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

- PR #82 is open and bound to Issue #81. Initial CI failures at `223beff` (a distribution link and an Issue #79 fixture missing `kind:single`) were fixed; official distribution generation now passes.
- Independent review at `9052d5f` confirmed the earlier live Phase, attention-label, and approved-ADC-pointer rechecks added in `a3509e6`.
- That review also found that V4 User Review evidence did not pass the solo-owner Final Delivery allowlist and that the evaluator did not bind the V4 prior-feedback digest. Commit `73cfc10` adds both checks and regression tests for the evaluator, Final Delivery, and CLI paths.
- Independent review at PR HEAD `3e9f29d` found that read-only PR_MERGE recovery rejected a target Issue after GitHub auto-closed it. The recovery fix and regression tests are in `07d0734`; final-head CI and review are being refreshed.
- A Codex-host ADC_SUPERSEDE smoke passed at source HEAD `8341ad1`. Owner decision comment [#7243986493](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7243986493) records the V4 operator-reported decision for plan `c200ca5649b5d617f0688108033c7cf86bb81bbb2b47a17d402cfd70e14add98`. P-ASES resume readback returned `PUBLISHED`; ADC verification remained `VERIFIED` at comment `7240361510` because the approved candidate bytes were identical to the current ADC.
- Claude Code smoke was skipped at the user's direction. The Codex smoke did not run User Review or PR_MERGE; Issue #81 remains in `execution` without current Verification, Acceptance, or User Review session evidence. No PR merge, release, tag push, parent activation, or Issue #26 closure has been authorized or performed.

<a id="3-verification-evidence"></a>
## 3 Verification evidence

- Full local suite after the closed-Issue recovery fix: 701 tests passed in 49.500 seconds on macOS 26.6.2 with CPython 3.13.0, including source commit `07d0734c27d2175218bd76be3b71412f901befad`.
- `python tools/build_dist.py` regenerated 281 files; `python tools/build_dist.py --check` and `python tools/validate_dist.py` passed for OpenAI, Claude Code, and Antigravity.
- Targeted suite: `tests/test_p_ases_cli.py` 39 passed, including regression coverage for ordinary ADC_SUPERSEDE preflight validation.
- Previous exact implementation-HEAD Actions run [#46177750724](https://github.com/puchinya/ai-agent-workflow/actions/runs/46177750724) on `3e9f29d7e4a22c2671996bd504f0f294c440f6a4`: all 5 checks passed (four OS/Python test matrix jobs and PR metadata). Final-head CI is pending.
- `python -m p_ases docs format --check`: CLEAN; `python -m p_ases docs validate`: VALID.
- `python tools/build_dist.py --check`: all 281 generated files match; `python tools/validate_dist.py`: OpenAI, Claude Code, and Antigravity packages validate independently.
- `git diff --check`: clean.

<a id="4-untested"></a>
## 4 Untested

- Claude Code native host smoke: NOT RUN (skipped at the user's direction).
- Codex User Review and PR_MERGE host smoke: NOT RUN. The current phase and missing Verification, Acceptance, and User Review session do not permit those plans. PR_MERGE also requires a separate exact-HEAD authorization.
- P-ASES Verification, Acceptance, Self-Audit, and independent-review records bound to PR HEAD `3e9f29d` are stale after commit `07d0734`.

<a id="5-next-checkpoint"></a>
## 5 Next checkpoint

Issue completion remains subject to the approved ADC's exact-subject gates. Current-head CI, Verification, Acceptance, Self-Audit, and independent review must be refreshed. Claude Code smoke remains NOT RUN as directed. User Review and PR_MERGE host smoke have not been run; PR_MERGE requires its own distinct exact-head authorization.
