---
name: work-execution
description: Execute only a verified approved ADC in the correct frozen work context.
---
# Work execution

## GitHub and live Admin boundary

Keep application GitHub API calls in `runtime/p_ases/github.py`; do not add ad hoc API clients or credential routes. Live Admin and Activation commands follow the rules of the [lifecycle standard](../../standards/lifecycle.md).

## Owner and inputs

Owner: runtime/p_ases/execution.py, work.py, git.py, and github.py. Inputs are an open same-repository Issue, current approved ADC, exact base ref and SHA, project profile, and host-selected workspace.

## Workflow

1. Run request-intake and verify the exact approved ADC. New approved generations must have passed the approval-ready publication preflight; historical generations remain byte-identical and are not retroactively normalized.
2. Read current context before any branch or workspace action.
3. For a new binding, resolve the base once, confirm it is the required same-repository ref, and bind the dedicated Issue branch with `--base-sha auto` before committing phase artifacts.
4. Complete the required specification/design/test-Oracle decisions and their predecessor-checked phase receipts before entering `ready` or editing implementation code.
5. Reuse an existing valid binding without resolving a newer base. After a newly approved ADC generation, append a binding record while retaining the frozen base, branch, and worktree. Never rebase or replace a conflicting binding.
6. Implement only approved scope. Keep GitHub requests in github.py and Git subprocesses in git.py. Use `python -m p_ases project guard status --root .` to see whether the commit and push hooks are installed; run `project guard install` only when the user agreed to it. When a hook stops a commit, register the path with `issue scope-record prepare` before you edit it, or remove the path. Do not use `--no-verify`.
7. Before the push, compare the final diff with the contract and the reviewer checklist, and correct what you find. Run only the tests of the change. The complete test suite runs once for the HEAD, as a command of the frozen Verification Plan. Then prepare an exact-HEAD PR with one standalone `Closes #N` line. Write the [approval summary](../../../docs/specs/runtime-spec.md#req-apr-001) for the owner into its text now, because a later change of the text makes the Readiness invalid. When `pr ensure` returns `PR_TEXT_NEEDS_CHANGE`, correct the pull request text or your file as its `reasons` say, and run the command again before the review starts. P-ASES does not merge an ordinary PR that uses `Refs #N`. Do not merge or release.
8. Start the local verification and `independent-review` while CI runs, as the [lifecycle standard](../../standards/lifecycle.md#checks-of-one-head) states. Hand off automatically to `independent-review`; the host must spawn one dedicated native subagent without asking for another user confirmation. Record the Contract Conformance Review and the Reviewer Checklist Review in the self-audit when the evidence of this HEAD exists.
   Fix every problem that you notice during the work in the same work, also an unstable test or a missing test. If the place is outside the approved edit scope, use `issue scope-record prepare` when the contract allows the change, otherwise ask the owner for a wider contract. The cost of a new review or test run is not a reason to leave a problem.
9. After the child returns, inspect its unedited result. Collect the results of CI and the local verification too before you correct anything, unless a failure is so large that the other results have no use. Fix every finding that this work can fix, of any severity, and push a new HEAD, then let the same child review it. When this work cannot fix a finding, give the reason to the same child, which checks it and returns an amended result for the same HEAD. Otherwise never retry without progress on the same HEAD. If it passes, read current Phase, Binding, Verification, Acceptance, Self-Audit, and Required CI while the Issue remains in `execution`. When all are current and PASS, run `issue advance ISSUE verification` and read it back; then run `delivery readiness`, or let `delivery run` do both; on PASS, start `user-review start` automatically. This starts the User Review session only; wait for the user's explicit decision.

## Lifecycle handoff

Follow the [lifecycle standard](../../standards/lifecycle.md) for the order, corrections, Readiness, and the User Review session. Findings are fixed while the phase is `execution`, and the same child reviews every changed HEAD.

After an approved `USER_REVIEW_REWORK` decision, preserve the old User Review session, Readiness, and feedback as history. Edit and push only after the `phase:execution` readback. Then run every gate again at the new HEAD. The decision does not authorize a merge or an Issue close.

### Main integration and generic Owner Recovery

Main integration keeps the epoch's frozen origin separate from the live PR effective base. The current ADC's single canonical `PASES_MAIN_INTEGRATION_AUTH_V3` authorizes only its exact edge; new operations write `PASES_MAIN_INTEGRATION_EVIDENCE_V2`, PRBinding V6, then WorkCheckpoint V3 with direct/list/direct readback after each append. The first edge is V4→V6 and any separately authorized successor is V6→V6. Historical edges are checked from immutable evidence and Git facts; the current resolver checks only the latest proof against the live base, PR, HEAD, ADC, and current Binding. Require execution or verification Phase, a clean worktree, and no User Review session for the exact PR HEAD. The writer does not change Phase or create Phase receipts. Derive path sets from the current marker and Git facts; do not assume fixed final counts. Keep Activation proof and authorization separate.

For an explicitly approved recovery, use the generic `recovery plan` and `recovery apply` routes in the Recovery namespace, not an Issue-specific branch. Planning is read-only and records exact live facts, blockers, allowed paths, target Phase, expiry, one-use limit, and prohibited operations; normal quality gates may remain NOT_RUN. Apply requires the exact canonical plan and a direct matching Owner Decision V4, then revalidates the live Issue/PR/ADC/epoch/branch/HEAD/base/Phase/labels before any write. It records append-only Intent and Applied evidence, performs no more than the one planned phase-label update, and verifies direct/list/direct readback. Exact completed operations are NOOP; uniquely proven partial state resumes only the missing step. Never retry an ambiguous write. `RECOVERY_AUTHORIZED`/`NOT_RUN` is not a normal Phase receipt or quality PASS, and does not grant merge, Ruleset/Admin, Activation, Issue-close, release, or tag authority.

## CLI

~~~sh
python -m p_ases context show 123 --root . --repo OWNER/REPO
python -m p_ases work base 123 --base-ref main --repo OWNER/REPO --root .
python -m p_ases work branch 123 --base-ref main --base-sha auto --branch-ref pases/distribution-migration --repo OWNER/REPO --root .
python -m p_ases work bind 123 --base-ref main --base-sha auto --branch-ref pases/distribution-migration --repo OWNER/REPO --root .
python -m p_ases pr ensure 123 --branch-ref pases/distribution-migration --base-ref main --title 'P-ASES change' --body-file path/to/pr-body.md --repo OWNER/REPO --root .
~~~

## Failure handling and output

Closed Issue, changed ADC pointer, dirty worktree, wrong base SHA, foreign remote, unverified workspace, conflicting binding, or mismatched PR identity blocks execution. Independent Review requires a dedicated child that was actually spawned and joined and returned a valid exact-subject result; absent result, failed/unknown spawn or join, a known implementation-context identity, stale evidence, or an available mismatching binding blocks as `INDEPENDENT_SUBAGENT_UNAVAILABLE` or the exact evidence error. Missing host-reported spawn/session, reviewer, or implementation-binding IDs alone do not block: record them as null/missing with `LIMITED` confidence and ingest the child-authored artifact unchanged. A second prompt to the implementation agent, a human, or User Review is no fallback. Report the exact status and preserve state after errors. Do not claim a PR is ready without current-head verification and required checks.

Next owner: work-checkpoint records and resumes the same frozen context; verification-evidence binds results to the final HEAD. See the [workflow specification](../../../docs/specs/workflow-spec.md).
### Exception and Recovery continuation

For continuation before a PR exists, provide the Issue and `--pre-pr-base` with the published branch checked out. The plan binds the branch HEAD and base and checks that the branch has no PR history. Obtain the exact V4 Owner Decision before applying the plan.

Use the read-only recovery diagnostic even when ADC, Binding, epoch, Verification, Acceptance, Independent Review, or Readiness inputs are broken. Report each independently observed status and provenance; do not let a normal validator failure hide other diagnostics.

If both local execution epoch files are missing, run `issue phase-epoch-rebaseline ISSUE --root PATH --restore-local`. It recreates them only from the verified published epoch and never writes to GitHub. Do not write, copy or edit epoch files by hand. If it blocks, report the reason. Collect quality evidence again at the current HEAD.

Present ordinary Retry, ordinary Recovery, exception continuation, completion with merge, and completion without merge as separate exact plans. Show the current repository/Issue/PR/branch/HEAD/base/ADC, target Phase, affected gates and their current states, rationale, residual risk, allowed paths, expiry/use limit, and prohibited operations. A plan is not approval. The normal Recovery route retains its existing Phase-reentry meaning.

For an exception operation, use the existing canonical owner-plan and V4 Owner Decision flow. Wait for a direct, explicit decision bound to that exact plan and current subject; a previous decision, vague continuation, draft state, or Issue label is not approval. Before apply, recheck the plan, actor, expiry, one-use limit, Issue/PR/branch/HEAD/base/ADC, target Phase, gates, and paths. After continuation, preserve every waived gate as WAIVED or FAILED and return to the normal workflow; rebuild later gates for the current subject.
