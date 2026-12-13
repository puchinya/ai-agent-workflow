# Issue 86 status

<!-- contents:start -->
**Contents**
- [1 Approved scope and records](#1-approved-scope-and-records)
- [2 Implementation](#2-implementation)
- [3 Verification evidence](#3-verification-evidence)
- [4 Final delivery sequence](#4-final-delivery-sequence)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
<!-- heading-map:end -->


<a id="approved-scope-and-records"></a>
## 1 Approved scope and records

- Governing ADC: approved comment [#7663023396](https://github.com/puchinya/ai-agent-workflow/issues/86#issuecomment-7663023396), SHA-256 `7b2ecab7e0e7ab530ef1ef617dea721c4c241aa36380ac63dd33ed933f2d3a7c`.
- The ADC separates immutable requirements and bounded path families from append-only implementation-scope records. It preserves the historical `16-skills-package` gate identifier and requires the canonical seventeen-skill distribution.
- Candidate preflight passed with zero writes at source HEAD `44769b499843d28d3b8629aed68524b8958c975e`; report SHA-256 `f7c47d9a1ba822b2ce0ddc29c3aa6eee68156c902585ce03429b14f0e324fe67`.
- The two later paths were planned in comment [#7664377450](https://github.com/puchinya/ai-agent-workflow/issues/86#issuecomment-7664377450) and finalized in [#7664422559](https://github.com/puchinya/ai-agent-workflow/issues/86#issuecomment-7664422559). The Applied record binds evidence HEAD `9f746c761fe0527eb2727be67856337fa8066fda` and scope-chain SHA-256 `59e42e25fe1b47d071e3c2c9a8c9d133779c09619752cf5e034b5633b981632e`.
- Earlier V1 Phase comments [#7663121090](https://github.com/puchinya/ai-agent-workflow/issues/86#issuecomment-7663121090) and [#7663140819](https://github.com/puchinya/ai-agent-workflow/issues/86#issuecomment-7663140819) remain unchanged. They cover only requirements-to-specification and specification-to-design at the original candidate HEAD.
- PR #87 is the single delivery carrier. The live PR is open, non-draft, targets `main`, and its body contains `Closes #86`; the live Issue remains at `phase:execution` until its exact-HEAD gates complete.

<a id="implementation"></a>
## 2 Implementation

- Addressed the current Issue #86 review findings: scope journal readers verify the current owner/publisher identity, ignore verified outsiders before parsing, and compare immutable same-Issue bodies across every direct/list/direct observation. Writers check current authenticated publishing permission before posting.
- Current-worktree audit and Phase artifact collection use the effective REQ/artifact/classification map formed from the approved ADC plus all completed V1/V2 scope entries. New core entries are resolved at the exact evidence commit and rejected before the Applied write if links are missing or ambiguous. Read-only entries participate in traceability and Phase artifacts; immutable V1 history keeps its original structural validation and contributes paths to later exact maps.
- Scope history requires continuous basis/evidence ancestry from the immutable Binding start and rejects completed evidence outside the exact current audit HEAD. Per-commit Phase filtering uses the same ancestry rule.
- V3 Phase Decisions bind the current ADC, Binding, source commit, and relevant per-edge scope digest. Phase restart accepts nullable V3 generation identity and validates post-restart V3 records against the exact Applied generation and historical comment cutoff.
- Canonical distribution and package documentation describe seventeen skills for OpenAI, Claude Code, and Antigravity. The restart-binding test source is linked from the REQ-F01-202 traceability row and covered by V2 scope plan [#7677441605](https://github.com/puchinya/ai-agent-workflow/issues/86#issuecomment-7677441605), whose exact evidence commit is `9b77c3d909333af3061c8ffd09702a13d4879917`. Basis validation includes planned links already present there while allowing the planned edit blob to be absent; evidence validation requires the complete mapping and actual file.
- Scope-plan finalization accepts an explicitly selected prior evidence commit only when it descends from the plan basis, is an ancestor of current clean HEAD, and its exact diff/trailers/mapping satisfy the plan. Historical evidence with `dist/**` is blocked so generated-output validation runs at current HEAD.

<a id="verification-evidence"></a>
## 3 Verification evidence

- Full repository profile after the review-fix implementation: `rtk proxy env PYTHONPATH=runtime:tests python3 -m unittest discover -s tests` — 985 tests, PASS (94.692s).
- Focused regression suites: ADC intake 105 PASS; CLI 64 PASS; Issue phase 57 PASS; Phase restart 47 PASS.
- `python tools/build_dist.py` generated 308 files across the three packages; `python tools/build_dist.py --check`: PASS. Independent distribution validation: PASS for OpenAI, Claude Code, and Antigravity.
- Parent `16-skills-package` acceptance validator: PASS. `python -m p_ases docs validate --root .`: VALID. `compileall -q runtime tests tools` with a temporary cache directory: PASS. `git diff --check`: PASS.
- These local results were captured on the PR branch worktree. The exact-HEAD Verification/Acceptance/Self-Audit/Independent Review/Readiness and refreshed GitHub checks must be re-evaluated after the scope-recorded commits; NOT RUN at this report snapshot.

<a id="final-delivery-sequence"></a>
## 4 Final delivery sequence

- Finalize plan #7677441605 against its exact evidence commit `9b77c3d909333af3061c8ffd09702a13d4879917` after the corrective implementation commit is clean and descends from it.
- Recheck the complete scope-record history and current committed-path audit on the final clean Issue branch, then refresh current-HEAD V3 phase receipts and run the PR-bound review/readiness gates.
- PR #87 stays open for User Review. This ADC does not authorize merge, Issue close, release/tag, parent activation, or manual Phase-label changes.
