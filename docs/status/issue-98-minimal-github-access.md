# Issue 98 status

<!-- contents:start -->
**Contents**
- [1 Scope](#1-scope)
- [2 Measurement conditions](#2-measurement-conditions)
- [3 Operations with an approval, a gate, or a history check](#3-operations-with-an-approval-a-gate-or-a-history-check)
  - [3.1 Missed targets](#31-missed-targets)
  - [3.2 Slow operations](#32-slow-operations)
- [4 Other operations that read GitHub](#4-other-operations-that-read-github)
- [5 Operations without a measurement](#5-operations-without-a-measurement)
- [6 Equality and verification](#6-equality-and-verification)
- [7 Known limits](#7-known-limits)
- [8 Delivery](#8-delivery)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
<!-- heading-map:end -->


## 1 Scope

Issue [#98](https://github.com/puchinya/ai-agent-workflow/issues/98) reduces the GitHub access of the CLI operations. The approved [ADC](https://github.com/puchinya/ai-agent-workflow/issues/98#issuecomment-8246640005) has SHA-256 `345029aaac17e349f1e1740a75802069c02e89c0a24f8f0138146f3dfe495982`. The requirements are [REQ-PERF-010](../specs/runtime-spec.md#req-perf-010), [REQ-PERF-011](../specs/runtime-spec.md#req-perf-011), and [REQ-PERF-012](../specs/runtime-spec.md#req-perf-012).

The former runtime read each Issue, comment, pull request, and check result with its own REST request, and read it again at each check. The runtime now reads this state with combined GraphQL queries, and reads it once more before a write.

## 2 Measurement conditions

The values were taken on 2026-12-31 with the runtime at `6bc143c`, or with the final runtime in [section 4](#other-operations), on the machine and with the consumer inputs of the [Issue #96 measurement](issue-96-github-read-reduction.md#measurement-conditions). The values before and after Issue #96 come from that document.

- **Runs:** Each operation in [section 3](#issue-operations) ran once against GitHub without saved read names. Writes were kept in memory and never sent.
- **Stopped run:** The measurement script stopped at the exception merge because of a deadlock in the script itself. After its correction, the merge and closure operations ran from that point. The runtime was not involved.
- **Replay:** The operations in [section 4](#other-operations) were counted on recorded responses, so they have no seconds.
- **Counts:** "Counted" is the number of REST requests with a full response. The other REST requests are unchanged conditional requests, which do not use the REST limit. The measurement computed this from equal response bytes.
- **GraphQL points:** GraphQL has its own limit of 5,000 points per hour. A combined query reports its points. The other queries of the verifiers do not report them. One live request of each query type that the verifiers send for an Issue or a pull request showed 1 point, and they are included with this value. The runtime after Issue #96 sent only such queries, so its points equal its number of queries.
- **GraphQL before Issue #96:** The queries were not recorded at that time. The requests before Issue #96 are therefore REST only. The real total was the same or higher, so the share of before is not understated.
- **Later corrections:** After the live run, the login of a bot is read through REST instead of being converted. Labels now keep the order of their creation, as in REST, instead of the order of their names. With the recorded inputs, every count in [section 3](#issue-operations) stayed the same.
- **Privacy:** The recorded responses belong to a private repository and are not committed.

<a id="issue-operations"></a>
## 3 Operations with an approval, a gate, or a history check

The targets for the operations listed in Issue #98 are at most 20 percent of the requests before Issue #96, with REST and GraphQL added together, and at most ten counted GETs.

| Operation | GET before / after #96 | REST + GraphQL now | Share of before | Counted after #96 / now | GraphQL points after #96 / now | Seconds before / after #96 / now | Targets: share / counted |
|---|---:|---:|---:|---:|---:|---:|---|
| `issue phase-reissue`, up to its first write | 375 / 290 | 11 + 17 = 28 | 7.5% | 39 / 7 | not counted | 163 / 36 / – | met / met |
| `issue phase-reissue`, complete with 3 writes | not measured / 717 (replay) | 34 + 46 = 80 | at most 21.3% | 46 (replay) / 12 | 12 / 62 | – / – / 41 | not proven / missed |
| `recovery apply` | 320 / 226 | 10 + 30 = 40 | 12.5% | 35 / 8 | 1 / 40 | 170 / 42 / 45 | met / met |
| Exception Issue closure: `owner-authorize-commit` | 133 / 91 | 10 + 16 = 26 | 19.5% | 34 / 7 | 7 / 21 | 66 / 15 / 15 | met / met |
| Exception merge: `owner-authorize-commit` | 299 / 197 | 20 + 41 = 61 | 20.4% | 46 / 14 | 16 / 54 | 156 / 33 / 31 | missed / missed |
| Recovery: `owner-authorize-commit` | 148 / 93 | 10 + 16 = 26 | 17.6% | 32 / 7 | 1 / 21 | 94 / 27 / 22 | met / met |
| User Review: `owner-authorize-commit` | 326 / 195 | 29 + 32 = 61 | 18.7% | 105 / 13 | 7 / 42 | 194 / 41 / 34 | met / missed |
| Exception completion: `recovery exception-apply` | 292 / 153 | 9 + 27 = 36 | 12.3% | 31 / 7 | 1 / 36 | 204 / 42 / 32 | met / met |
| User Review: `owner-authorize-plan USER_REVIEW` | 240 / 126 | 19 + 22 = 41 | 17.1% | 68 / 12 | 5 / 28 | 125 / 25 / 21 | met / missed |

Issue #98 lists no share target for the following operations. `delivery readiness` meets its own target of at most nine counted GETs.

| Operation | GET before / after #96 | REST + GraphQL now | Share of before | Counted after #96 / now | GraphQL points after #96 / now | Seconds before / after #96 / now |
|---|---:|---:|---:|---:|---:|---:|
| `delivery readiness` | 125 / 43 | 6 + 5 = 11 | 8.8% | 27 / 2 | 0 / 6 | 69 / 8 / 11 |
| `delivery final` | 527 / 171 | 25 + 49 = 74 | 14.0% | 48 / 12 | 10 / 64 | 307 / 28 / 37 |
| `user-review status` | 365 / 72 | 17 + 15 = 32 | 8.8% | not recorded / 11 | 8 / 21 | 210 / 13 / 16 |
| Exception continuation: `recovery exception-plan` | 275 / 69 | 5 + 11 = 16 | 5.8% | 33 / 5 | 1 / 15 | 153 / 12 / 16 |
| Exception continuation: `owner-authorize-commit` | 406 / 117 | 10 + 16 = 26 | 6.4% | 35 / 7 | 1 / 21 | 285 / 18 / 21 |
| Exception continuation: `recovery exception-apply` | 569 / 195 | 9 + 32 = 41 | 7.2% | 34 / 7 | 1 / 43 | 388 / 30 / 34 |
| Exception completion: `recovery exception-plan` | 162 / 59 | 5 + 11 = 16 | 9.9% | 30 / 5 | 1 / 15 | 86 / 11 / 13 |
| Exception completion: `owner-authorize-commit` | 232 / 93 | 10 + 16 = 26 | 11.2% | 32 / 7 | 1 / 21 | 135 / 21 / 17 |
| Exception merge: `owner-authorize-plan PR_MERGE` | 127 / 55 | 5 + 13 = 18 | 14.2% | 31 / 5 | 6 / 17 | 84 / 8 / 10 |
| Exception Issue closure: `owner-authorize-plan ISSUE_CLOSE` | 142 / 57 | 5 + 13 = 18 | 12.7% | 32 / 5 | 6 / 17 | 70 / 8 / 12 |
| Exception Issue closure: `recovery exception-close-apply` | 84 / 68 | 11 + 14 = 25 | 29.8% | 30 / 8 | 3 / 18 | 43 / 14 / 19 |
| Recovery: `recovery plan` | 134 / 59 | 5 + 11 = 16 | 11.9% | 30 / 5 | 1 / 15 | 92 / 17 / 16 |

### 3.1 Missed targets

| Operation | Miss | Counted requests that remain |
|---|---|---|
| `issue phase-reissue`, complete | 12 counted; the share is not proven | 4 Actions jobs, 1 Git object, the identity, 3 comment lists that are read directly after a write, and the 3 written comments |
| Exception merge: `owner-authorize-commit` | 20.4 percent; 14 counted | 4 Actions jobs, 3 Git objects, 2 branch rule reads, the identity, the written decision, and the pull request, Issue, and check runs that are read directly around the merge |
| User Review: `owner-authorize-commit` | 13 counted | 4 Actions jobs, 4 Git objects, the identity for each of 2 clients, the conflicting pull request, its review comments, and the written decision |
| User Review: `owner-authorize-plan USER_REVIEW` | 12 counted | 4 Actions jobs, 5 Git objects, the identity, the conflicting pull request, and its review comments |

GraphQL does not offer these resources in the form that the verifiers need, or the approved contract keeps them on REST. Each is a different resource. Removing one would remove a check. The pull request of the User Review input has a conflict, so GitHub reports no merge commit for it and the runtime reads it through REST. A mergeable pull request does not need this request.

The points of `issue phase-reissue` up to its first write were not counted separately; the row of the complete operation includes them. Before Issue #96, `issue phase-reissue` was measured only up to its first write, with 375 GETs. The 80 requests of the complete operation are 21.3 percent of that partial value. The runtime after Issue #96 needed 717 GETs for the complete operation in the replay.

### 3.2 Slow operations

The targets in [section 3](#issue-operations) are judged without saved read names. With saved names, `recovery apply` exceeds the target of ten counted GETs, as shown below.

`recovery apply` took 45 seconds and `issue phase-reissue` 41 seconds without saved read names. Most of this time is waiting for GitHub in the checks around each write. Later runs of the same check start from saved names. In the replay this reduced the GraphQL queries, for example from 30 to 21 for `recovery apply`. Early reads can also be unused: with saved names, the counted GETs of `recovery apply` rose from 8 to 11 and those of `issue phase-reissue` from 12 to 16.

<a id="other-operations"></a>
## 4 Other operations that read GitHub

The approval of a first ADC was replayed on Issue #84 in a copy of this repository. The values before and directly after Issue #96 were measured on another Issue; the 69 GETs come from the replay.

"Blocked" means that both versions stopped with the same reason for this input.

| Operation | GET before / after #96 | REST + GraphQL now | Counted after #96 / now | GraphQL points after #96 / now |
|---|---:|---:|---:|---:|
| `verification plan` | 6 / 6 | 0 + 3 = 3 | 4 / 0 | 0 / 3 |
| `verification validate` | 16 / 11 | 4 + 4 = 8 | 7 / 2 | 0 / 5 |
| `verification published` | 22 / 17 | 10 + 4 = 14 | 8 / 5 | 0 / 5 |
| `acceptance prepare` | 8 / 8 | 2 + 3 = 5 | 5 / 1 | 0 / 3 |
| `acceptance validate` | 26 / 15 | 6 + 4 = 10 | 7 / 2 | 0 / 5 |
| `acceptance verify` | 53 / 20 | 10 + 4 = 14 | 8 / 5 | 0 / 5 |
| `acceptance publish` (already published) | not measured / 20 | 10 + 4 = 14 | 8 / 5 | 0 / 5 |
| `audit self` | 7 / 7 | 1 + 3 = 4 | 4 / 1 | 0 / 3 |
| `audit independent` | 7 / 7 | 1 + 3 = 4 | 4 / 1 | 0 / 3 |
| `adc verify` | 6 / 6 | 0 + 3 = 3 | 4 / 0 | 0 / 3 |
| ADC approval: `owner-authorize-plan ADC_APPROVE` | 6 / 4 | 0 + 3 = 3 | 3 / 0 | 0 / 3 |
| ADC approval: `owner-authorize-commit`, with publication | 60 / 69 | 14 + 22 = 36 | 20 / 5 | 0 / 22 |
| `adc preflight` | 42 / 45 | 5 + 10 = 15 | 27 / 5 | 1 / 12 |
| `context show` | 7 / 7 | 1 + 3 = 4 | 4 / 1 | 0 / 3 |
| `work base` (blocked: advanced base) | 7 / 7 | 1 + 3 = 4 | 4 / 1 | 0 / 3 |
| `work recover` (blocked: advanced base) | 7 / 7 | 1 + 3 = 4 | 4 / 1 | 0 / 3 |
| `pr ensure` (blocked: conflicting PR) | 9 / 9 | 3 + 3 = 6 | 6 / 3 | 0 / 3 |
| `issue advance`, with its label write | not measured / 145 | 9 + 20 = 29 | 29 / 7 | 3 / 25 |
| `issue scope-record verify` | 59 / 56 | 11 + 9 = 20 | 26 / 8 | 1 / 11 |
| `issue phase-refresh-ready` (blocked: phase) | 53 / 50 | 5 + 9 = 14 | 26 / 5 | 1 / 11 |
| `issue phase-evidence` (blocked: phase) | not measured / 28 | 5 + 7 = 12 | 28 / 5 | 1 / 8 |
| `delivery gate-policy` | 48 / 35 | 11 + 7 = 18 | 23 / 8 | 1 / 9 |
| `delivery consumer-activation-verify` | 44 / 40 | 7 + 7 = 14 | 20 / 6 | 1 / 9 |
| `delivery owner-authorize-resume` (blocked: no decision) | 52 / 48 | 5 + 8 = 13 | 24 / 5 | 1 / 10 |
| `delivery finalize` (blocked: unmerged) | 5 / 5 | 5 + 0 = 5 | 4 / 4 | 0 / 0 |
| `recovery diagnose` | 9 / 9 | 3 + 3 = 6 | 5 / 3 | 0 / 3 |
| `user-review sync` (existing session) | not measured / 99 | 18 + 15 = 33 | 37 / 12 | 8 / 21 |

The following operations were replayed on the real records of Issue #98, with their writes in memory. Later receipts and `issue advance` use 17 to 27 requests in place of 116 to 180. The points of `issue phase-restart` and `issue phase-evidence` were not recorded. Each recorded combined query of this Issue used 1 or 2 points, which gives the ranges.

| Operation | REST + GraphQL after #96 | REST + GraphQL now | Counted after #96 / now | GraphQL points now | Writes |
|---|---:|---:|---:|---:|---:|
| `owner-authorize-plan ADC_SUPERSEDE` | 8 + 0 | 0 + 3 = 3 | 5 / 0 | 3 | 0 |
| `owner-authorize-commit` for `ADC_SUPERSEDE`, with publication | 93 + 0 | 14 + 21 = 35 | 24 / 5 | 21 | 4 |
| `work bind` | 7 + 0 | 1 + 3 = 4 | 4 / 1 | 3 | 0 |
| `issue phase-restart` | 76 + 0 | 58 + 9 = 67 | 17 / 14 | 9 to 18 | 3 |
| `issue phase-evidence`, first receipt | 110 + 0 | 13 + 10 = 23 | 33 / 8 | 10 to 20 | 1 |

## 5 Operations without a measurement

This list and the tables above cover every command of the CLI parser. "Not run" also means that the points are not known.

| Operation | Reason |
|---|---|
| Ordinary merge: `owner-authorize-plan PR_MERGE` and `owner-authorize-commit` | No pull request was fully reviewed and mergeable. The exception merge uses the same merge gate. |
| `owner-authorize-plan` and `owner-authorize-commit` for `USER_REVIEW_REWORK`, `USER_REVIEW_REWORK_RECOVERY`, `ADC_POINTER_REPAIR`, `RULESET_PLAN_APPLY`, `EXECUTION_ADOPTION` | No Issue was in the required state, or an administrator is needed. They use the same passes and are covered by local tests. |
| `issue phase-rebaseline`, `issue phase-epoch-rebaseline`, `issue epoch-reset`, `issue phase-rework`, `issue verification-rework`, `issue scope-record prepare`, `issue scope-record finalize` | No Issue was in the required state. Covered by local tests. |
| `work branch`, `work adoption-plan`, `work adoption-apply`, `work adoption-refresh` | No Issue was in the required state. Covered by local tests. |
| `adc publish`, `adc restore` | Not run separately. The publication is part of `owner-authorize-commit` for `ADC_APPROVE` and `ADC_SUPERSEDE`, which is measured. |
| `issue validate-split`, `issue split`, `issue integration-check`, `delivery parent`, `delivery parent-evidence`, `delivery parent-migrate-labels` | They need a parent Issue, or are fixed to one historical Issue. |
| `delivery consumer-activation-setup`, `consumer-activation-preflight`, `consumer-activation-ruleset-plan`, `consumer-activation-ruleset-apply`, `consumer-activation-admin-plan`, `consumer-activation-admin-apply` | They need administrator rights or a local interactive terminal. |
| `delivery owner-authorize-push`, `delivery bootstrap-check` | No approved push or bootstrap input existed. |
| `verification collect`, `verification final`, `user-review start`, `user-review record` | They write evidence. Their checks are those of `verification validate` and `user-review status`. |
| `project status`, `adc validate`, `docs validate`, `docs format` | They do not need GitHub for their result. `project status` was run and made no request. |

## 6 Equality and verification

- **Former and new runtime:** The runtime after Issue #96 and the new runtime ran on the same recorded inputs: 6 sequences with 20 checked operations, 33 single commands, 2 commands for the approval of a first ADC, and the 16 commands of the contract replacement of Issue #98. Exit codes, verdicts, and reasons were equal after times and digests that depend on them were normalized. The kind and order of the simulated writes were equal.
- **Limit of the simulation:** After the simulated merge and the simulated Issue closure, both runtimes stopped at the final readback, because the simulation does not reproduce every changed field. What follows that point was not compared.
- **Converted values:** Every converted value of the recorded inputs was equal to its REST value.
- **Defects found this way:** Three operations first stopped with the new runtime, because existing checks use a complete row for a digest or a comparison. Such a use now reads the complete REST row. The first independent review found that REST reports the Copilot bot under a name that does not follow from GraphQL. The login of a bot now always comes from REST. The second review found that REST lists labels in the order of their creation, not of their names. The query now asks for this order. After this, every converted value of 112 resources from three public repositories was equal to its REST value, including the order of lists.
- **Local tests:** They cover changes before, during, and after a pass and a write, failed and incomplete combined reads, new comments, and the equality of REST and GraphQL values with synthetic data. Final results for the exact HEAD are recorded in the delivery evidence.

## 7 Known limits

- A change that is reverted before the closing read is not detected, as before.
- After one failed combined read, the rest of the command uses REST and makes more requests.
- A check run list with more than 50 suites, or another list above its limit, is read through REST.

## 8 Delivery

Merge, release, tag push, and closing Issue #98 require separate authorization.
