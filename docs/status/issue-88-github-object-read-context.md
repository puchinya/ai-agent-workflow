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

The same local Python 3.13 fixture exercises three ADC generations, eight scope identities, twelve receipts, six commit IDs, 32 paths and five passes. It compares the legacy GitHub content reader with the operation reader over a fake transport. The fixture models receipt evidence checks and does not measure a complete live command. No network delay is simulated.

| Measure | Before | After |
|---|---:|---:|
| Immutable object / total GETs | 4,440 | 42 |
| Commit GETs | 960 | 6 |
| Tree GETs | 2,520 | 4 |
| Content or blob GETs | 960 | 32 |
| Median wall time, five runs | 18.570 ms | 5.458 ms |
| Git subprocesses / writes | 0 / 0 | 0 / 0 |

Object GET reduction is 99.05%. The modeled verdict, subject and evidence digest match. The digest is `67866359dcedc532532a6839b818f548fc0739c1fc60f3e35af2d3eef34b3641`. The optimized reader records 4,398 cache hits and 42 misses. Timings are local observations and do not predict live GitHub latency.

Reproduce with `PYTHONPATH=runtime:tests python3 -m unittest test_phase_evidence.ImmutableObjectReadTests`. The fixture and timing helper are `ImmutableObjectReadTests.measure_fixture` in `tests/test_phase_evidence.py`.

<a id="verification-and-limits"></a>
## 3 Verification and limits

The full local unit suite passed 999 tests in 99.557 seconds. Documentation validation, generated-tree checking and independent validation of all three host packages passed.

The focused tests cover single-flight, repository isolation, bounded storage, tree and blob integrity, symlinks and submodules, live Issue and PR drift, scope cutoffs, and diagnostic output. Existing lifecycle tests cover permission, comment and pointer changes and write reconciliation. The fixture also rejects a changed evidence digest without writes.

Live performance measurement and cross-platform execution remain unmeasured locally. No live Issue #86 or #85 history was modified. Final exact-HEAD verification, acceptance, reviews and the PR link are recorded in the delivery evidence when available.

<a id="delivery"></a>
## 4 Delivery

[PR #89](https://github.com/puchinya/ai-agent-workflow/pull/89) carries the implementation. Merge, release, tag push, parent activation and closing Issue #26 require separate authorization.
