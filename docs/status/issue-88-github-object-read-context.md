# Issue 88 status

<!-- contents:start -->
**Contents**
- [1 Scope](#1-scope)
- [2 Fixed fixture measurement](#2-fixed-fixture-measurement)
- [3 Verification and limits](#3-verification-and-limits)
- [4 Delivery](#4-delivery)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
<!-- heading-map:end -->


<a id="scope"></a>
## 1 Scope

Issue [#88](https://github.com/puchinya/ai-agent-workflow/issues/88) governs shared immutable Git reads and performance regression checks. The approved [ADC](https://github.com/puchinya/ai-agent-workflow/issues/88#issuecomment-7742738614) has SHA-256 `59e0e71e72652246f2623d80a188ef507c6f17125d5636dd0dc87198a21e2845`. GitHub live state and write checks remain uncached.

<a id="fixed-fixture-measurement"></a>
## 2 Fixed fixture measurement

The historical replay uses Issue #86's local Git history, scope records, Phase receipts and saved gate inputs. Captured GET responses are replayed with writes prohibited. The historical PR and Issue are represented as open in verification, and the PR association on Check Runs is reconstructed because GitHub omits it after merge. Current-format Verification and Acceptance are recomputed in isolation and their publication is simulated. No live Issue or PR is modified. The two paths run the same gate entry points with the operation cache enabled or bypassed. The table reports local replay wall time for one run per path.

| Gate | Total GET before / after | Commit, tree, content GET before / after | Wall ms before / after | Git subprocesses | Verdict |
|---|---:|---|---:|---:|---|
| Scope | 387 / 109 | 71, 194, 71 / 3, 12, 43 | 2,204 / 2,550 | 31 / 31 | VERIFIED |
| Phase reissue | 12,458 / 767 | 2,554, 6,866, 2,554 / 12, 60, 211 | 33,600 / 25,952 | 741 / 741 | NOOP |
| Verification | 356 / 78 | 70, 192, 70 / 2, 10, 42 | 2,969 / 2,823 | 53 / 53 | PASS |
| Acceptance | 727 / 117 | 140, 384, 140 / 2, 10, 42 | 4,688 / 4,225 | 106 / 106 | PASS |
| Readiness | 1,825 / 219 | 350, 960, 350 / 2, 10, 42 | 11,031 / 12,603 | 282 / 282 | PASS |

Simulator Git and response caches are cleared before each run. Filesystem caches are uncontrolled, so wall times are indicative. Scope and Readiness took longer with caching in this run. Each pair has identical result and subject digests and zero writes. The Phase walk verifies 23 decisions and 96 scope-record visits. Scope verifies four records. Object GET reductions range from 82.7% to 97.6%. Live latency was not measured. The smaller synthetic unit fixture remains available for focused object checks.

The opt-in `HistoricalGateReplayTests` in `tests/test_phase_evidence.py` uses `PASES_GATE_REPLAY_ROOT` for the clean Issue #86 worktree, `PASES_GATE_REPLAY_RESPONSES` for `.p_ases/issue88/historical-responses.json`, and `PASES_GATE_REPLAY_EVIDENCE` for `.p_ases/issue88/replay-evidence`. The snapshot SHA-256 is `48714278cbd96934d9fe67909063dcde3403648546d79b124fc0b6cded994eb9`. Set `PASES_GATE_REPLAY_REPORT` to write per-run endpoint counts, wall time, Git subprocesses, history counts, result digests and writes to JSON. The measured report is `.p_ases/issue88/replay-final-check.json`. These local evidence files are ignored by Git. The test also exercises permission revocation, comment edits and deletion, pointer and HEAD drift, scope cutoff and malformed responses with writes prohibited. It is skipped in ordinary CI without the historical fixture.

<a id="verification-and-limits"></a>
## 3 Verification and limits

The local suite ran 1,008 tests in 225.613 seconds with the historical replay enabled and no failures or skips. The ordinary suite passed with the opt-in replay skipped. Final exact-HEAD checks are recorded in the delivery evidence.

The focused tests cover single-flight, repository isolation, bounded storage, tree and blob integrity, symlinks and submodules, live Issue and PR drift, scope cutoffs, and diagnostic output. Existing lifecycle tests cover permission, comment and pointer changes and write reconciliation. The fixture also rejects a changed evidence digest without writes.

Live performance measurement and cross-platform execution remain unmeasured locally. No live Issue #86 or #85 history was modified. Final exact-HEAD verification, acceptance, reviews and the PR link are recorded in the delivery evidence when available.

<a id="delivery"></a>
## 4 Delivery

[PR #89](https://github.com/puchinya/ai-agent-workflow/pull/89) carries the implementation. Merge, release, tag push, parent activation and closing Issue #26 require separate authorization.
