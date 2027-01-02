# Delivery lifecycle standard

This standard is the one source of the lifecycle rules that several Skills and host guides use. A Skill adds only the steps of its own task. When a Skill and this standard differ, stop and report the difference.

The rules apply to ordinary `single` and `child` Issues. Parent Integration and parent User Review stay on their separate route.

## Order

The host runs one sequence:

1. Approved ADC, with a Phase restart or rebaseline only when the ADC authorizes it.
2. Exact frozen Binding.
3. Specification, design, and Test Oracle artifacts with their receipts, then `ready`.
4. `execution` and the implementation.
5. Current Verification, Acceptance, Self-Audit, Required CI, and a current native Independent Review. CI, the local verification, and the review run [at the same time](#checks-of-one-head).
6. `verification` and Review Readiness.
7. `user-review start`.

CLI commands are one-shot mutations and readbacks. Skills and host guides own the orchestration.

`delivery run ISSUE` performs the mechanical part of steps 5 and 6: the Plan, the planned commands, Verification, Acceptance, the saved self-audit and review, the phase, and Readiness. Use it in place of a script of your own. Show its steps first with `--dry-run`. When a step is `NEEDED` or `BLOCKED`, follow its `next_step` and run the same command again. It does not review, approve, start User Review, or merge. The separate commands stay available and give the same results.

## Checks of one HEAD

CI, the local verification, and the Independent Review of one HEAD do not wait for each other:

1. Compare the final difference with the contract and its checklist yourself, and correct what you find. Then push the HEAD and check the pull request. CI starts with the push.
2. Freeze the Verification Plan for this HEAD with `delivery run`. The form of the reviewer needs it. The same command then starts the planned commands. Run it in the background when the host can do this.
3. Let the reviewer start as soon as the Plan is frozen. It reads the contract and the complete difference first, and the records of CI and the local verification when they are finished.
4. Complete the recorded self-audit when the evidence of the local verification exists. The review does not wait for it.
5. When one of them finds a problem, collect the results of the others too, and correct everything in one new HEAD. Correct at once only when the failure is so large that the other results have no use.
6. A new HEAD needs all of them again. No earlier result counts for it.

The rules for these checks:

- A check without a result is `not finished`. Never report it as passed, and never use it as a reason for a pass.
- A review that is `PASS` first opens nothing. The phase, Readiness, and User Review need a passing CI, Verification, Acceptance, and Self-Audit for the same HEAD too.
- Run each test once for each HEAD and environment. The reviewer reads the record of a test that CI or the local verification runs, and does not run it again. Within the local verification, `--check-tests` of `verification plan-form` uses the run of all tests also for evidence of another kind.
- These tests share one computer. Start the complete test suite once and not twice at the same time, and keep the limit of processes of the test runner. A reviewer runs at most one command with tests at a time.
- A reviewer that changes files for a check uses its own copy outside the checkout, because the local verification needs an unchanged checkout.

## Corrections

- Fix review findings while the phase is `execution`. The same child reviews every changed HEAD.
- Advance to `verification` only after the complete current set of evidence is PASS. `issue advance` never goes back from `verification` to `execution`. It stops as `BLOCKED_PHASE_REWORK_DECISION_REQUIRED`.
- Before User Review, the only ordinary correction that returns to `execution` is `issue verification-rework`. It needs a review with the verdict `FAIL` and an unresolved category-A finding, or a Verification result that the runtime evaluates again as failed, for the exact current HEAD. It must run before any edit or push.
- A Phase rework that the current ADC authorizes and an approved Owner Recovery are separate routes. Each needs its own authorization.
- `issue verification-rework` allows at most three corrections for each approved ADC generation. It rejects an absent or mismatched Binding, PR, ADC, or Phase generation, an earlier User Review session, an attention state, and an unchanged HEAD. It never edits earlier receipts.
- Supply the canonical frozen Verification Plan with `--plan`. The failing result must match the repository, approved ADC comment and digest, Issue, PR, Plan SHA, and current HEAD.
- A pending Intent blocks the ordinary phase advance until its Applied record is proven. The next `execution → verification` needs a new descendant commit. Evaluate every quality gate again at the new HEAD and never inherit an earlier PASS.
- After User Review begins, only an authenticated `CHANGES_REQUESTED` decision may authorize edits in the approved scope: `USER_REVIEW_REWORK` in `solo_owner` mode, or, in `external_reviewer` mode, a formal review or an exact `P-ASES-DECISION` comment of an eligible reviewer for the current HEAD.

## Readiness and the User Review session

- Readiness cannot newly PASS outside `verification` or while any `attention:*` label is present. Clear attention only through the existing attention workflow. In `user-review`, Readiness may only reproduce the exact subject and Readiness SHA that the immutable session already holds.
- User Review checks the kind, phase, and attention before it writes a session or feedback snapshot, and reads them again before its label update. When the response of a label write is lost, confirm the complete intended label set by readback and do not repeat a confirmed write.
- In `verification`, `start` may create one session. In `user-review`, only a matching existing session may resume.
- If an interruption leaves the exact session in `verification`, `sync` preserves its `started_at`, completes the snapshot readback, and performs the normal phase update and readback. A missing or mismatched session blocks without an overwrite.
- `PENDING` (exit code 2) is ordinary waiting. Report `WAITING_USER_REVIEW_DECISION` only after you read back the session, the complete feedback snapshot, and `phase:user-review`. This does not record approval.

## Execution identity

- `context show` reports the identity of the work. An ordinary Issue has an ExecutionBinding, and a review names it as `execution-binding:<digest>`.
- When `context show` reports `ACTIVE_EPOCH`, use only that active epoch, its verified attachment, and the Phase receipts of that generation. A review names it as `execution-epoch:<digest>`. Do not run `work base`, `work branch`, `work bind`, or `work recover` to create or rebuild this identity. `pr ensure` records the epoch digest in the PRBinding and the WorkCheckpoint, and Readiness and delivery verify it. Earlier epochs and Bindings are immutable history, and their evidence cannot produce PASS.

## Identifiers

- Do not type, copy, or calculate a SHA, a digest, a comment ID, or the path of a saved result for a command. Write `auto`, or use `--from-records` for a User Review or merge plan. The runtime reads the value from its record and checks it.
- When the result contains `record_problem`, follow its `next_step`. Do not replace the value by hand unless this step asks for it, and do not change a record. When `new_approval_required` is true, create a new plan and ask the owner again.
- Some commands have no `auto` and no `--from-records`, for example `issue verification-rework` and `delivery owner-authorize-resume`. Pass their values unchanged from the output of the command that made them. The runtime specification lists these values (REQ-AID-004).
- The digest that a reviewer reported is the exception. Pass it unchanged, as the [independent-review Skill](../skills/independent-review/SKILL.md) states.

## Live Admin and Activation commands

- Run them only from an owner-controlled local interactive terminal, for example local Codex, local Claude Code, or an owner-controlled local VM. Hosted, cloud, CI, SSH, remote, noninteractive, and unconfirmed contexts stop before any write.
- The only Admin path is `isolated-gh-device` with a fresh private `GH_CONFIG_DIR` of mode 0700. It removes the ambient GitHub token variables from the Admin children. Do not use another credential route.
- Stop before you plan, apply, create a Setup PR, or record Activation when the local confirmation, the device authentication, the owner identity, or the complete Admin policy readback is unavailable. A `403` or an incomplete read is `UNAVAILABLE` or `BLOCKED`, never proof that protection is absent.
- The local confirmation is an operational trust assumption, not a cryptographic proof of the host. Ruleset apply, Setup PR merge, Activation, and Issue close need separate authorizations. The merge of an implementation PR needs the approval of a User Review whose request named this merge, or its own approval.

## Commit and push guard

`python -m p_ases project guard install --root .` adds two Git hooks that stop a commit or push with a path outside the approved edit scope. Run it only when the user agreed. `project guard status` shows the state, and `project guard uninstall` removes only P-ASES hooks. Do not use `--no-verify`.

## Related resources

See the [ADC standard](adc.md) and the [documentation synchronization standard](documentation-sync.md).
