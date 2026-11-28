# Issue 81 status

- Updated: 2026-11-28 17:27 UTC
- Current phase: `execution` (P-ASES `issue advance` returned `ADVANCED`; Issue labels read back as `phase:execution`, `kind:single`)
- Branch: `pases/issue-81-owner-authorization-cli`
- PR #82 remains open and unmerged. The latest implementation commit verified in CI is `a3509e6e4e06df9f543bfae14e1bb22d5515578a`.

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

- PR [#82](https://github.com/puchinya/ai-agent-workflow/pull/82) is open and bound to Issue #81. Initial CI at `223beff` exposed a distribution-link failure and an Issue #79 fake missing `kind:single`; both were fixed and the official builder regenerated all three packages.
- An independent review of `20e9e9c` found that ordinary User Review owner authorization did not recheck live Issue Phase, attention labels, or the current approved ADC pointer. Commit `a3509e6` adds those checks to both plan creation and commit preflight through their shared live-context validator, with regression coverage for Phase drift, attention, ADC comment-ID drift, ADC digest drift, and non-approved pointers.
- The same review found stale HEAD/CI details in this status document; this update records the exact implementation commit and latest exact-HEAD check result.
- No PR merge, release, tag push, parent activation, or Issue #26 closure has been authorized or performed.

<a id="verification-evidence"></a>
## 3 Verification evidence

- `tests/test_p_ases_cli.py`: 38 passed after the live Phase/attention/ADC regression was added.
- Latest exact-HEAD Actions run [#46170195814](https://github.com/puchinya/ai-agent-workflow/actions/runs/46170195814) on `a3509e6e4e06df9f543bfae14e1bb22d5515578a`: all 5 checks passed (four OS/Python test matrix jobs and pull-request metadata).
- `python -m p_ases docs format --check`: CLEAN; `python -m p_ases docs validate`: VALID.
- `python tools/build_dist.py --check`: all 281 generated files match; `python tools/validate_dist.py`: all three host packages validate independently.
- `git diff --check`: clean.

<a id="untested"></a>
## 4 Untested

- Real standard-host Codex and Claude Code smoke tests: NOT RUN. The Issue is still in `execution`; no exact User Review authorization plan has been created or committed.
- Formal P-ASES Self-Audit: NOT RUN. No frozen Verification Plan exists in this worktree; `audit self` requires one bound to the exact ADC and subject.
- Independent review of the final post-fix PR HEAD: pending. The prior review covered `20e9e9c` and its findings are recorded above.
- Local full test suite: NOT RUN. The latest exact-HEAD CI matrix passed on `a3509e6`.

<a id="next-checkpoint"></a>
## 5 Next checkpoint

Complete a fresh independent review at the final PR HEAD. Host smoke remains subject to an eligible exact User Review plan; PR_MERGE requires its own separate exact-head authorization and is not authorized by the Issue #81 implementation approval.
