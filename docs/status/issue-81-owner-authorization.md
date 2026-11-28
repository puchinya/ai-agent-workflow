# Issue 81 status

- Updated: 2026-11-28 16:27 UTC
- Current phase: `execution` (P-ASES `issue advance` returned `ADVANCED`; Issue labels read back as `phase:execution`, `kind:single`)
- Current branch and HEAD: `pases/issue-81-owner-authorization-cli` / CI-fix HEAD `a854f039e46c8d0dd3f802ea4785d00a76c276d2` (PR #82 also contains this status-only follow-up)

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


<a id="completed"></a>
## 1 Completed

- Implemented the approved Issue #81 contract for standard-host Owner authorization of ordinary ADC approval/supersession and PR merge operations. Added the V4 owner-decision and User Review carriers, exact-scope plan validation, clean-HEAD and owner checks, safe write/readback and read-only recovery paths, while preserving the existing V1/V2/V3 and specialized Issue routes.
- Updated the ADC authoring guidance so ADC prose and the approval presentation use the user's language. Parser-required headings, identifiers, machine tokens, paths, and hashes remain exact.
- Refreshed the READY receipt for implementation HEAD `525911fb25ee3b45606f6a92b78a76d37a523a62`. GitHub comment [#7242021086](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7242021086) records `PASES_PHASE_READY_REFRESH_V1` and its direct/list/direct readback passed.
- Advanced Issue #81 from `ready` to `execution` using P-ASES; the command returned `ADVANCED` and final labels were read back.

<a id="in-progress"></a>
## 2 In progress

- PR [#82](https://github.com/puchinya/ai-agent-workflow/pull/82) is open and bound to Issue #81. Its initial current-HEAD matrix run (#46164436395, HEAD `223beff`) ran 696 tests per job and failed with one distribution-link failure plus ten errors caused by an Issue #79 fake missing `kind:single`.
- Corrected the Issue #79 fake to represent an ordinary single Issue and changed the test-spec links in the package-distributed spec to canonical GitHub URLs. Rebuilt all three packages with `tools/build_dist.py`; the fixes are in CI-fix HEAD `a854f039e46c8d0dd3f802ea4785d00a76c276d2`. New exact-HEAD GitHub checks are pending.
- No PR merge, release, tag push, parent activation, or Issue #26 closure has been authorized or performed.

<a id="verification-evidence"></a>
## 3 Verification evidence

- Focused suites passed: `tests/test_owner_authorization.py` (34), `tests/test_owner_consent.py` (9), `tests/test_user_review_relay.py` (16), `tests/test_user_review.py` (23), `tests/test_p_ases_cli.py` (37), and `tests/test_user_review_cli.py` (21).
- `python -m p_ases docs format --check`: CLEAN after the package-link fix.
- `python -m p_ases docs validate`: VALID, no errors after the package-link fix.
- `python tools/build_dist.py --check`: generated package tree matches (281 files).
- `python tools/validate_dist.py`: all three host packages validate independently.
- `git diff --cached --check`: clean for the CI-fix commit.

<a id="untested"></a>
## 4 Untested

- Real Codex-host and Claude Code-host smoke tests: NOT RUN.
- Independent native review of the complete implementation at the current PR HEAD: NOT RUN.
- Local full test suite: NOT RUN. The initial PR CI run did execute the full 696-test suite on each matrix job but failed as described above.
- Exact-HEAD GitHub Actions and Required Checks on `a854f039e46c8d0dd3f802ea4785d00a76c276d2`: pending.

<a id="next-checkpoint"></a>
## 5 Next checkpoint

Wait for current-HEAD CI on PR #82, then complete independent review and both host smoke tests. Re-evaluate all evidence at the exact final PR HEAD. Merge requires a separate explicit authorization for that PR at its current HEAD.
