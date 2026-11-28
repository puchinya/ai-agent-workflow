# Issue 81 status

- Updated: 2026-11-29
- Current phase: `execution` (P-ASES returned `ADVANCED`; Issue labels read back as `phase:execution`, `kind:single`)
- Branch: `pases/issue-81-owner-authorization-cli`
- Latest runtime implementation commit: `73cfc103cc78eb3426258dcbd90d371fbccbd3c1`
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
- Refreshed the READY receipt for implementation HEAD `525911fb25ee3b45606f6a92b78a76d37a523a62`. GitHub comment [#7242021086](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7242021086) records `PASES_PHASE_READY_REFRESH_V1`; direct/list/direct readback passed.
- Advanced Issue #81 from `ready` to `execution` using P-ASES; the command returned `ADVANCED` and final labels were read back.

<a id="2-in-progress"></a>
## 2 In progress

- PR #82 is open and bound to Issue #81. Initial CI failures at `223beff` (a distribution link and an Issue #79 fixture missing `kind:single`) were fixed; official distribution generation now passes.
- Independent review at `9052d5f` confirmed the earlier live Phase, attention-label, and approved-ADC-pointer rechecks added in `a3509e6`.
- That review also found that V4 User Review evidence did not pass the solo-owner Final Delivery allowlist and that the evaluator did not bind the V4 prior-feedback digest. Commit `73cfc10` adds both checks and regression tests for the evaluator, Final Delivery, and CLI paths.
- The prior independent review findings are fixed in the current runtime source. The final PR handoff will report a fresh independent review of its exact HEAD. No PR merge, release, tag push, parent activation, or Issue #26 closure has been authorized or performed.

<a id="3-verification-evidence"></a>
## 3 Verification evidence

- Full local suite: 698 tests passed in 65.934 seconds on macOS 26.6.2 with CPython 3.13.0. The tested source content is committed as `73cfc103cc78eb3426258dcbd90d371fbccbd3c1`; captured output and its digest are recorded under `.p_ases/plan-inputs/81/`.
- Targeted suites: `tests/test_user_review_relay.py` 16 passed; `tests/test_final_delivery.py` 10 passed; `tests/test_p_ases_cli.py` 38 passed.
- Exact implementation-HEAD Actions run [#46172939260](https://github.com/puchinya/ai-agent-workflow/actions/runs/46172939260) on `73cfc103cc78eb3426258dcbd90d371fbccbd3c1`: all 5 checks passed (four OS/Python test matrix jobs and PR metadata).
- `python -m p_ases docs format --check`: CLEAN; `python -m p_ases docs validate`: VALID.
- `python tools/build_dist.py --check`: all 281 generated files match; `python tools/validate_dist.py`: OpenAI, Claude Code, and Antigravity packages validate independently.
- `git diff --check`: clean.

<a id="4-untested"></a>
## 4 Untested

- Real standard-host Codex and Claude Code smoke tests: NOT RUN. They require an eligible exact operation plan and direct approval in the same conversation before owner writes; no such owner-write plan is active. Mocks do not substitute for either host run.
- P-ASES Self-Audit: its exact-subject result is recorded separately under `.p_ases/audits/81/` when generated. Current-HEAD review state is tracked on PR #82.

<a id="5-next-checkpoint"></a>
## 5 Next checkpoint

Issue completion still requires both native host smoke tests and the other exact-subject gates in the approved ADC. Host smoke requires an eligible exact plan and direct approval. PR_MERGE requires its own separate exact-head authorization; Issue #81 implementation approval does not authorize merging.
