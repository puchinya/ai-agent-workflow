# Issue 96 status

<!-- contents:start -->
**Contents**
- [1 Scope](#1-scope)
- [2 Measurement conditions](#2-measurement-conditions)
- [3 Operations with an approval, a gate, or a history check](#3-operations-with-an-approval-a-gate-or-a-history-check)
- [4 Other measured operations](#4-other-measured-operations)
- [5 Operations without a measurement](#5-operations-without-a-measurement)
- [6 Equality and verification](#6-equality-and-verification)
- [7 Known limits](#7-known-limits)
- [8 Delivery](#8-delivery)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
<!-- heading-map:end -->


<a id="scope"></a>
## 1 Scope

Issue [#96](https://github.com/puchinya/ai-agent-workflow/issues/96) reduces repeated GitHub reads and waiting time in the CLI operations that read GitHub. The approved [ADC](https://github.com/puchinya/ai-agent-workflow/issues/96#issuecomment-8240487501) has SHA-256 `391bedfbd6a1e82445d45aaccfc9e2c6e8073bb97bf723341832034f406a13b5`. It implements [REQ-PERF-007](../specs/runtime-spec.md#req-perf-007), [REQ-PERF-008](../specs/runtime-spec.md#req-perf-008), and [REQ-PERF-009](../specs/runtime-spec.md#req-perf-009). `github.py` and `git.py` are unchanged.

<a id="measurement-conditions"></a>
## 2 Measurement conditions

The values were taken on 2026-12-31 on one machine with eight CPU cores, macOS 26.6.2, Python 3.13.0, and `gh` 2.108.0. "Before" is `main` at `74886fc3f8e318b541c8730839112413ccaa02ec`. "After" is the branch during implementation. The inputs are the consumer Issues #4, #7, and #8 with their pull requests, and Issue #96 for the commands that ran in this repository.

- **Writes:** No measured command wrote to GitHub. Writes were refused, or simulated in memory above the transport. For the User Review approval, the existing approval comment was hidden from both versions.
- **Runs:** Each value is one run, the latest one where a run was repeated. Several runs of both versions shared the machine and the network with other measurements, so wall times are indicative. GET counts are not affected by this.
- **Code state:** Most "after" values come from the final runtime. `delivery readiness`, `delivery final`, `verification validate`, and `acceptance verify` were taken at `45b787b`, before the last change to `owner_recovery.py`, which they do not depend on for these inputs.
- **Raw data:** The output of `user-review status` was not kept. Its times and GET counts were noted during the run, and its counted requests were not recorded.
- **Stopped measurements:** Repeated live measurement stopped on the Owner's request, to protect the shared API limit. Later checks use local tests.

In the tables, "Counted" is the number of requests with a full response. The other GETs returned `304 Not Modified`, which GitHub does not charge against the primary limit of an authenticated client.

<a id="slow-operations"></a>
## 3 Operations with an approval, a gate, or a history check

The targets are at most 45 seconds and at most 50 percent of the former GET count. They apply to operations that took more than 45 seconds before.

| Operation | Seconds before / after | GET before / after | Counted before / after | Targets: time / GET |
|---|---:|---:|---:|---|
| Exception continuation: `recovery exception-plan` | 153 / 12 | 275 / 69 (25%) | 33 / 33 | met / met |
| Exception continuation: `owner-authorize-commit` | 285 / 18 | 406 / 117 (29%) | 35 / 35 | met / met |
| Exception continuation: `recovery exception-apply` | 388 / 30 | 569 / 195 (34%) | 34 / 34 | met / met |
| Exception completion: `recovery exception-plan` | 86 / 11 | 162 / 59 (36%) | 30 / 30 | met / met |
| Exception completion: `owner-authorize-commit` | 135 / 21 | 232 / 93 (40%) | 32 / 32 | met / met |
| Exception completion: `recovery exception-apply` | 204 / 42 | 292 / 153 (52%) | 31 / 31 | met / missed |
| Merge: `owner-authorize-plan PR_MERGE` | 84 / 8 | 127 / 55 (43%) | 31 / 31 | met / met |
| Merge: `owner-authorize-commit` | 156 / 33 | 299 / 197 (66%) | 46 / 46 | met / missed |
| Issue closure: `owner-authorize-plan ISSUE_CLOSE` | 70 / 8 | 142 / 57 (40%) | 32 / 32 | met / met |
| Issue closure: `owner-authorize-commit` | 66 / 15 | 133 / 91 (68%) | 34 / 34 | met / missed |
| Issue closure: `recovery exception-close-apply` | 43 / 14 | 84 / 68 (81%) | 30 / 30 | not slow before |
| Recovery: `recovery plan` | 92 / 17 | 134 / 59 (44%) | 30 / 30 | met / met |
| Recovery: `owner-authorize-commit` | 94 / 27 | 148 / 93 (63%) | 32 / 32 | met / missed |
| Recovery: `recovery apply` | 170 / 42 | 320 / 226 (71%) | 31 / 35 | met / missed |
| User Review: `owner-authorize-plan USER_REVIEW` | 125 / 25 | 240 / 126 (52%) | 68 / 68 | met / missed |
| User Review: `owner-authorize-commit` | 194 / 41 | 326 / 195 (60%) | 105 / 105 | met / missed |
| ADC approval: `owner-authorize-plan ADC_APPROVE` | 4 / 3 | 6 / 4 (67%) | 3 / 3 | not slow before |
| ADC approval: `owner-authorize-commit` | 39 / 26 | 60 / 62 (103%) | 5 / 5 | not slow before |
| `delivery readiness` | 69 / 8 | 125 / 43 (34%) | 9 / 27 | met / met |
| `delivery final` | 307 / 28 | 527 / 171 (32%) | 48 / 48 | met / met |
| `issue phase-reissue`, up to its first write | 163 / 36 | 375 / 290 (77%) | 39 / 39 | met / missed |
| `user-review status` | 210 / 13 | 365 / 72 (20%) | not recorded | met / met |

Every operation that was slow before meets the time target. The following operations miss the GET target.

| Operation | GET after | Full responses | Unchanged re-reads (304) | Why the re-reads remain |
|---|---:|---:|---:|---|
| Exception completion: `recovery exception-apply` | 153 | 31 | 122 | Separate checks before the Intent, after it, before Applied, and after Applied |
| Merge: `owner-authorize-commit` | 197 | 46 | 151 | Two complete checks before the decision, the merge gate, and the merge readback |
| Issue closure: `owner-authorize-commit` | 91 | 34 | 57 | Two complete checks before the decision, and its readback |
| Recovery: `owner-authorize-commit` | 93 | 32 | 61 | Two complete checks before the decision, and its readback |
| Recovery: `recovery apply` | 226 | 35 | 191 | Checks around the Intent, the label write, and Applied, and the final readback |
| User Review: `owner-authorize-plan USER_REVIEW` | 126 | 68 | 58 | 68 different resources are needed, which alone is 28 percent of the former count |
| User Review: `owner-authorize-commit` | 195 | 105 | 90 | Two complete checks before the decision, and its readback |
| `issue phase-reissue` | 290 | 39 | 251 | Each reissued receipt is checked separately before its write |

These re-reads detect a change around a write. Removing them would weaken the existing checks, so they stay.

<a id="other-operations"></a>
## 4 Other measured operations

These operations took less than 45 seconds before. "Blocked" means that both versions stopped with the same reason for this input, so the value covers only the reads up to that point.

| Operation | Seconds before / after | GET before / after | Counted before / after |
|---|---:|---:|---:|
| `verification plan` | 3 / 3 | 6 / 6 | 4 / 4 |
| `verification validate` | 9 / 2 | 16 / 13 | 7 / 7 |
| `verification published` | 13 / 7 | 22 / 19 | 8 / 8 |
| `acceptance prepare` | 4 / 4 | 8 / 8 | 5 / 5 |
| `acceptance validate` | 15 / 5 | 26 / 15 | 7 / 7 |
| `acceptance verify` | 30 / 5 | 53 / 20 | 8 / 8 |
| `audit self` | 4 / 4 | 7 / 7 | 4 / 4 |
| `audit independent` | 4 / 4 | 7 / 7 | 4 / 4 |
| `adc verify` | 4 / 3 | 6 / 6 | 4 / 4 |
| `adc preflight` | 25 / 9 | 42 / 50 | 23 / 23 |
| `context show` | 4 / 4 | 7 / 7 | 4 / 4 |
| `work base` | 7 / 4 | 7 / 7 | 4 / 4 |
| `work recover` (blocked: advanced base) | 7 / 7 | 7 / 7 | 4 / 4 |
| `pr ensure` (blocked: conflicting PR) | 10 / 15 | 9 / 9 | 6 / 6 |
| `issue advance`, up to its label write | 21 / 13 | 62 / 77 | 23 / 23 |
| `issue scope-record verify` | 32 / 10 | 59 / 57 | 27 / 27 |
| `issue phase-refresh-ready` (blocked: phase) | 27 / 6 | 53 / 51 | 27 / 27 |
| `delivery gate-policy` | 24 / 9 | 48 / 45 | 24 / 24 |
| `delivery consumer-activation-verify` | 29 / 6 | 44 / 41 | 21 / 21 |
| `delivery owner-authorize-resume` (blocked: no decision) | 32 / 12 | 52 / 49 | 25 / 25 |
| `delivery finalize` (blocked: unmerged) | 3 / 3 | 5 / 5 | 4 / 4 |
| `recovery diagnose` | 5 / 6 | 9 / 9 | 5 / 5 |

`adc preflight` and `issue advance` now make more GETs, because results that were read early are read again before the check ends. Their counted requests did not grow.

<a id="unmeasured-operations"></a>
## 5 Operations without a measurement

| Operation | Reason |
|---|---|
| `adc publish` | Measured as part of `owner-authorize-commit` for `ADC_APPROVE`. It keeps its own direct/list/direct reads and is not in a pass. |
| `issue phase-rebaseline`, `phase-restart`, `phase-epoch-rebaseline`, `epoch-reset`, `phase-rework`, `verification-rework` | No consumer Issue was in the required state. Their shared history and subject checks run in passes and are covered by local tests. |
| `work adoption-plan`, `adoption-apply`, `adoption-refresh` | No Issue was in the required state. The plan runs in a pass and is covered by local tests. |
| `issue scope-record prepare`, `scope-record finalize`, `phase-evidence` | They use the same history check as `scope-record verify` and `phase-reissue`. No separate live run was made. |
| `issue validate-split`, `issue split`, `delivery parent`, `parent-evidence`, `parent-migrate-labels` | They need a parent Issue. None was available. Not optimized separately. |
| `issue integration-check` | It is fixed to Issue #26. Not optimized. |
| `delivery consumer-activation-setup`, `consumer-activation-preflight`, `consumer-activation-ruleset-plan`, `consumer-activation-ruleset-apply`, `consumer-activation-admin-plan`, `consumer-activation-admin-apply` | They need administrator rights or a local interactive terminal, which is outside this contract. The Activation history that they share is read in a pass. |
| `delivery owner-authorize-push`, `delivery bootstrap-check` | No approved push or bootstrap input existed. Not optimized separately. |
| `verification collect`, `verification final`, `acceptance publish` | They write evidence or need a new publication. Their calculation is the one measured for `verification validate` and `acceptance verify`. |
| `work branch`, `work bind`, `project status`, `adc restore` | No separate run was made. Not optimized separately. |
| `user-review start`, `user-review sync`, `user-review record` | They share the evaluation measured for `user-review status`. `start` and `sync` write, and were not run. |
| `recovery apply` after a stop between Intent and Applied | Covered by local tests only. |
| `adc validate`, `docs validate`, `docs format` | They do not need GitHub for their result. |

<a id="equality-and-verification"></a>
## 6 Equality and verification

The saved outputs of both versions were compared after timestamps and digests that depend on them were normalized. Exit codes, verdicts, reasons, and the kind and order of simulated writes were equal for every measured pair. Where a first write was refused, its request bytes had the same SHA-256 in both versions. For the simulated flows, a digest that includes the time of the run cannot be equal and was not compared.

The local suite ran 1,256 tests at `c83e2f1` with no failure and one skip. The skip is the opt-in historical replay of Issue #88 that needs local evidence. The tests cover a change during a pass, at its end, and between two evaluations; a refused write inside a pass; the limit of eight parallel reads; and missing, malformed, symlinked, foreign, and obsolete name files. Broken variants of the sharing, comparison, renewal, and GET-only rules each made at least one test fail. Final exact-HEAD results are recorded in the delivery evidence.

`operation_metrics.py` did not need a change. Its generic counter already accepts the shared, prefetched, closing, and remote branch counts.

<a id="known-limits"></a>
## 7 Known limits

- **The API limit is used about as much as before.** The change removes mainly repeated `304` reads and waiting time. The counted requests of most operations are equal before and after.
- **Early reads can be wasted.** A check without saved names starts from the names of the other checks of the same Issue, and a check that ran in another command can leave names that the next command does not need. In the measured `delivery readiness`, 18 of 27 counted requests were such unused reads of the Activation history. They did not affect the verdict.
- **First use is slower.** Without a file of saved names, reads are not prefetched. Earlier runs in this state took up to 48 seconds for `recovery exception-apply`, which is above the target.

<a id="delivery"></a>
## 8 Delivery

Merge, release, tag push, and closing Issue #96 require separate authorization. The rule for slow operations in `AGENTS.md` is not part of this contract.
