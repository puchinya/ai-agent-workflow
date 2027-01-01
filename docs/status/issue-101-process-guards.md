# Issue 101 status

<!-- contents:start -->
**Contents**
- [1 Scope](#1-scope)
- [2 Mistakes that are stopped](#2-mistakes-that-are-stopped)
- [3 Mistakes that are not stopped](#3-mistakes-that-are-not-stopped)
- [4 Hosts](#4-hosts)
- [5 The correct procedure is unchanged](#5-the-correct-procedure-is-unchanged)
- [6 GitHub reads](#6-github-reads)
- [7 Test strength](#7-test-strength)
- [8 Known slow operations](#8-known-slow-operations)
- [9 Delivery](#9-delivery)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
<!-- heading-map:end -->


## 1 Scope

Issue [#101](https://github.com/puchinya/ai-agent-workflow/issues/101) stops the procedural mistakes that occurred during the work on Issues #96 and #98. The approved [ADC](https://github.com/puchinya/ai-agent-workflow/issues/101#issuecomment-8252325470) has SHA-256 `fbdee5642331ffa65d3bf6ea12c165e0969745a8b7c4ea66e3b6aa83d16c92e3`. The requirements are [REQ-GRD-001](../specs/runtime-spec.md#req-grd-001), [REQ-GRD-002](../specs/runtime-spec.md#req-grd-002), [REQ-GRD-003](../specs/runtime-spec.md#req-grd-003), and [REQ-GRD-004](../specs/runtime-spec.md#req-grd-004).

The first ADC of this Issue was replaced once. Its scope-record plan could not be completed, because a link was missing at the commit of the plan. The plan comment stays in the history. The runtime now refuses such a plan before it is published.

## 2 Mistakes that are stopped

Each mistake was repeated with the runtime at `050c205`, before this change, and with the runtime of this Issue. GitHub writes were kept in memory. Git writes went to a temporary local remote.

| Mistake | Before | Now |
|---|---|---|
| E1: The owner is asked for an approval before the plan is shown | The approval was written: 4 GitHub writes | Stopped with `APPROVAL_ORDER_MISSING`; 0 GitHub requests |
| E2: A file outside the contract is committed and pushed | The commit and the push succeeded | Both Git hooks stopped; 0 new commits and 0 pushed references |
| E6: The digest for the Acceptance input is copied by hand | The input was created without an observation and without a warning | The input contains the stored evidence; a missing kind is listed with its reason |
| E6: A missing condition is found only by the next command | No list existed | `delivery next` lists all conditions in order |
| E7: The pull request could close another Issue | Readiness passed; the merge plan failed after User Review | Readiness is blocked, with the reason of the merge plan |
| A scope-record plan cannot be completed | The plan was published and blocked the Issue | The plan is refused; 0 GitHub writes |

## 3 Mistakes that are not stopped

- **Intent:** The runtime does not judge whether a reply was meant for another subject, or whether the explanation of a plan is correct.
- **Forged local records:** A process that can write below `.p_ases/` can forge an approval record. The records prevent mistakes. They are not host attestation.
- **Skipped or missing hooks:** `--no-verify` skips a Git hook. A checkout without the hooks has no early check. The final scope audit still covers both cases.
- **Another checkout:** The Git hooks know only the work bindings of their own checkout. The final scope audit covers a commit from another checkout.
- **Edited P-ASES hooks:** `project guard install` and `project guard uninstall` replace or remove a hook that carries the P-ASES marker, even when someone edited it. `project guard status` shows such a hook as `CHANGED`.
- **Space at the start of a path:** the final scope audit reads the first changed path without a space at its start, because `git.py` must not change. The commit and push checks read the exact name and stop such a path.
- **Scope plans:** `issue scope-record prepare` proves that the trace map can be completed. For a plan with generated files, it also finds missing copies of single inputs, under the assumption that each planned edit changes the copied content. It cannot foresee whether the later commit really contains the planned content, or how other generated files change.
- **Issue split:** `issue split` publishes the approved ADCs of new child Issues as part of the approved split. This older route has no owner decision for each child and did not change.
- **Converted values (E4):** Issue [#102](https://github.com/puchinya/ai-agent-workflow/issues/102) covers errors in values that are converted from GraphQL.
- **Recovery and recorded numbers (E3, E5):** Issue [#103](https://github.com/puchinya/ai-agent-workflow/issues/103) covers wrong expectations of a recovery and wrong numbers in a record.

## 4 Hosts

| Host | Result | Evidence |
|---|---|---|
| Claude Code 2.1.245 on macOS | PASS | The packaged plugin ran in real sessions in a temporary repository. A reply without a presentation was not recorded as an approval. The reply directly after the presentation was recorded. |
| Codex | NOT RUN | The Codex CLI was not available. The hook definition and the documented event format are tested, but not in a real session. |
| Host hooks on Windows | NOT RUN | No Windows host with Claude Code or Codex was available. The unit tests run on Windows in CI. |
| Antigravity | Not supported | The package contains no hook. The owner confirms a plan with `delivery owner-authorize-confirm` in a terminal. |

No hook was installed into the environment of the user. The user decides about each installation.

## 5 The correct procedure is unchanged

An ordinary Issue was simulated with both runtimes: the ADC approval, the work binding, every phase up to execution, Readiness, User Review, and the merge plan. The parts ran on two recorded inputs. An exception completion and an owner recovery were also simulated.

- **Approvals:** The number of owner approvals is equal.
- **Writes:** The kinds and the order of all GitHub writes are equal.
- **Records:** The schemas and the texts are equal. The ADC approval records, the User Review decision, and the merge plan are equal byte for byte. Other records contain the time of the run, and only the times and the digests that depend on them differ.

## 6 GitHub reads

The values were counted on recorded responses. "Counted" is the number of REST requests with a full response.

| Operation | REST + GraphQL before / now | Counted before / now | Reason for an increase |
|---|---:|---:|---|
| `delivery readiness` | 6 + 5 / 11 + 15 | 2 / 7 | The check of the merge plan runs before User Review |
| `delivery final` | 25 + 49 / 25 + 60 | 12 / 12 | It repeats Readiness with the same check |
| `delivery owner-authorize-plan PR_MERGE` | 28 + 62 / 28 + 73 | 14 / 14 | It repeats Readiness with the same check |
| `work bind` | 1 + 3 / 1 + 4 | 1 / 1 | It stores the scope for the Git hooks |
| `delivery next` | – / 0 + 10 | – / 0 | New command; Issue in execution without a pull request |
| `acceptance prepare` | 2 + 3 / 2 + 3 | 1 / 1 | – |
| Owner approval without a recorded reply | 14 + 22 / 0 + 0 | 5 / 0 | It stops before the first request |

`delivery readiness` stays below its limit of nine counted GETs. The owner approvals, the phase commands, `delivery gate-policy`, `adc preflight`, `context show`, and `user-review status` need the same number of reads as before. In one live run, `delivery next` took 2.9 seconds.

## 7 Test strength

Each check was removed or weakened alone in a copy of the repository, in 79 variants. At least one test failed for every variant. The first run had 67 variants and did not detect nine of them. Three of these had been written incorrectly or were stopped by a second check, and were corrected. New tests now detect the others. The later variants cover the corrections after the independent review.

The [first independent review](https://github.com/puchinya/ai-agent-workflow/pull/104#issuecomment-8253007781) of HEAD `1b63acb` gave FAIL. It found scope plans that could still never be completed, a rejection in the terminal that did not end the plan, and failures of the Windows CI job. These findings were corrected and have tests.

The [second independent review](https://github.com/puchinya/ai-agent-workflow/pull/104#issuecomment-8253537992) of HEAD `9339883` gave FAIL. It found further scope plans that could never be completed, and a changed publication route for Issue #57. `prepare` now builds the best possible evidence commit and checks it with the validation function of `finalize`, instead of searching for missing links. Tests commit and finalize one plan of each accepted kind. The route of Issue #57 is restored.

## 8 Known slow operations

- `issue scope-record prepare` took 26 seconds against GitHub.
- One test in `tests/test_main_integration.py` takes 53 to 73 seconds and decides the duration of a parallel test run.

These operations are targets for later improvement. This Issue does not change them.

## 9 Delivery

User Review, merge, release, and tag push require separate authorization. Closing Issue #101 is an effect of the authorized merge.
