# Issue 81 status

- Updated: 2026-11-29
- Current phase: `user-review`; latest live readback found Issue #81 open and `BOUND`.
- Branch: `pases/issue-81-owner-authorization-cli`.
- PR [#82](https://github.com/puchinya/ai-agent-workflow/pull/82) remains open and unmerged at HEAD `33496f67d9dad7734d0c5d514dc5f67c854c0aa8`.
- Current approved ADC: comment [#7255561938](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7255561938), SHA-256 `483365f836715a2a37f7a2593e9d40fa30101527a9e3471e76855607bab57e7f`, 34,758 bytes. It was published under ADC_SUPERSEDE plan `b32cec1a83ba32220f8eca45b148c6ade47a1043fff07ebefe51216b06cf6849` and independently verified as `approved`.
- The User Review session remains bound to prior approved ADC comment #7249507024, SHA-256 `b36267029a2a9effed9cce640985f33a688ecfed32e98106c9d9c8eab933807b`, and the PR HEAD above.
- The current Binding preserves base `main` / `c325dc839c38b49d2cac31a3dae230fae72e86ae`, branch, worktree, and initial HEAD while appending ADC #7255561938; `context show` returned `BOUND`.
- The fixed original V5 #7253466549 remains unchanged. The recovery carrier has not been posted, Phase has not changed, and the local child commit has not been pushed.

This status page records the current recovery checkpoint. New source revisions make older exact-HEAD Verification, Acceptance, Self-Audit, Independent Review, CI, Readiness, and host-operation evidence historical.

<!-- contents:start -->
**Contents**
- [1 Recovery scope](#1-recovery-scope)
- [2 Implementation state](#2-implementation-state)
- [3 Verification evidence](#3-verification-evidence)
- [4 Remaining gates](#4-remaining-gates)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
<!-- heading-map:end -->


<a id="1-recovery-scope"></a>
## 1 Recovery scope

- REQ-OAC-010 binds exactly one post-V5 event newly named by the current ADC: PR #82 conversation comment #7253706085, owner ID `3744776`, type `User`, created/updated `2026-11-29T09:21:14Z`, body SHA-256 `bb5465b76dedb6ac7ce4f2487911c3e765e3f0fd5fd2dcb4cc279d839c494510`, URL `https://github.com/puchinya/ai-agent-workflow/pull/82#issuecomment-7253706085`.
- Recovery validates direct/list/direct equality for that event and rejects edits, deletion, duplicates, or any other feedback drift. The complete evaluation snapshot includes the unchanged old feedback, the original-plan PR review event carrying both named remediation targets, this comment, and the original V5. Separate event binding preserves the old feedback digest.
- The follow-up ADC authorizes this bounded source correction and later read-only recovery-plan preparation. A distinct direct approval of the exact Recovery plan is still required before a recovery decision, Phase update, or push. Merge, Issue close, release, and tag push are outside this authorization.

<a id="2-implementation-state"></a>
## 2 Implementation state

- REQ-OAC-010 runtime validation, recovery plan details, User Review evaluation, regression tests, specifications, design, skills, and adapter guidance now bind the exact additional event while preserving the original V5 and digest.
- Recovery authorization initially stopped before its writer call because `owner_authorization.py` did not import the recovery writer. The missing lazy import and dispatch regression test are included in the single local, unpushed child commit whose sole parent is PR HEAD `33496f67d9dad7734d0c5d514dc5f67c854c0aa8`; all changed paths remain within the fixed bootstrap allowlist.
- No recovery carrier has been posted. No Phase write or PR push has been attempted.

<a id="3-verification-evidence"></a>
## 3 Verification evidence

- `python -m unittest discover -s tests`: 725 tests passed, including the new exact recovery-writer dispatch regression test. `tests/test_owner_authorization.py` passed all 43 tests.
- `p_ases docs validate`, `p_ases docs format --check`, `compileall`, and `git diff --check` passed.
- `tools/build_dist.py` generated 281 files; `tools/build_dist.py --check`, `tools/validate_dist.py` for OpenAI/Claude/Antigravity, and `tools/validate_parent_acceptance.py 16-skills-package` passed.
- Live `adc verify 81` returned `VERIFIED` for comment #7255561938 and the exact approved SHA. Live `context show` returned `BOUND` and preserved the prior frozen binding values.
- The previous read-only Codex host smoke found the expected missing recovery carrier. The attempted recovery commit stopped at the local missing-import error before the writer was called; it posted no carrier and made no Phase or PR change. A new exact plan and Codex host smoke are required for the corrected source.
- These local tests and host readbacks do not claim current-HEAD CI or a completed recovery operation. Claude Code smoke remains NOT RUN at the user's direction.

<a id="4-remaining-gates"></a>
## 4 Remaining gates

- Prepare a new read-only `USER_REVIEW_REWORK_RECOVERY` plan against the current ADC, exact amended source/path digest, original V5, current feedback, and preserved session. Run the requested Codex host smoke on this source without writing the recovery carrier.
- Present the new Recovery plan SHA and scope for separate direct approval. Only after that approval may one recovery decision be recorded, the exact `phase:execution` transition be read back, and the same plan push the direct child once.
- Current-HEAD Verification, Acceptance, Self-Audit, Independent Review, Required CI, Readiness, and Final Delivery User Review/PR_MERGE stages remain outstanding after recovery. PR #82 stays open unless separately authorized for merge at its exact current HEAD.
- Claude Code is skipped at the user's direction.
