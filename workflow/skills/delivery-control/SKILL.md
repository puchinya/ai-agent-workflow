---
name: delivery-control
description: Evaluate Review Readiness and Final Delivery without merging or publishing.
---
# Delivery control

## Sandboxed GitHub CLI

Keep GitHub API calls behind `runtime/p_ases/github.py`. Live Admin and Activation commands follow the rules of the [lifecycle standard](../../standards/lifecycle.md). Do not bypass the runtime guard or use another credential route.

## Owner and inputs

Owner: runtime/p_ases/delivery.py and gate_policy.py. Inputs are current PR identity, exact HEAD, final Verification and Acceptance, audit and review evidence, User Review, trusted Required Checks, mode-specific external formal-review evidence, and explicit user permissions. Ordinary workflow gates do not inspect Ruleset inventory or effective policy.

## Workflow

1. Read the gate policy for the Issue.
2. After a PASS from the dedicated host-native Independent Review child, report its `PASES_INDEPENDENT_REVIEW_V3` provenance confidence (`HIGH` or `LIMITED`), exact reviewed-unit IDs, and any missing host IDs. `LIMITED` alone does not block. Re-read current Phase, Binding, Verification, Acceptance, Self-Audit, and Required CI. Keep the Issue in `execution` while checking those inputs. Before you leave `execution`, check that no fixable problem is left: every finding is resolved, or its description gives the reason after `Cannot be fixed in this work: `, and every problem that you noticed during the work is fixed. After the phase change, a normal correction needs an unresolved A finding or a failed Verification result. Only when all inputs are current and PASS, run `issue advance ISSUE verification` and read back the phase before evaluating ordinary Review Readiness from those exact-subject inputs. `delivery run` reads the inputs, moves the phase, and evaluates Readiness in this order. Pass it the review result only after you checked that no fixable problem is left.
3. Require the Issue to be in `phase:verification` with no `attention:*` state before `delivery readiness` can PASS. Any attention label blocks; clear it only through the existing attention workflow. When readiness returns PASS, automatically run `user-review start` for the same repository, Issue, PR, approved ADC, HEAD, and Readiness digest without asking for extra confirmation to start. This records an active session only. Obtain and record the user's explicit final decision separately; never fabricate it. ChatGPT may be the Owner-selected User Review method for code review, so do not demand a duplicate code review, but the chat review alone is not the formal User Review approval record.
   Tell the owner in the review request each problem that stays and its reason.
   Finish every report on the pull request and the Issue before this start, including the Independent Review result. After `user-review start` and until the merge, do not edit or delete an existing comment on the pull request or the Issue. An edit or deletion stops the review, and the same HEAD cannot start again.
4. For final delivery, re-read User Review, mode-specific GitHub review evidence, trusted Required Checks, PR identity, and mergeability. Do not query Rulesets or require managed ownership/effective policy. `solo_owner` emits `PASES_FINAL_DELIVERY_V3` with `review_mode=solo_owner` and a null branch-policy digest; V1/V2 stored bytes and hashes remain unchanged. External-reviewer V1 keeps its existing formal-review behavior. GitHub enforces native branch and merge constraints when merge is requested.
5. Verify the ordinary auto-close with the finalize command.
6. Write the approval summary into the pull request text before User Review starts ([form](../../../docs/specs/runtime-spec.md#req-apr-001)). A successful check is not user merge permission.

## Standard-host owner authorization for ordinary Issues

For an ordinary Issue, create an exact plan with `delivery owner-authorize-plan` and show its request before asking for approval. The request names the work, what changes, the limits, the results, and the effect, without a SHA. Write ADC prose, the approval summary of the contract, and the approval summary of the pull request text in the user's language; retain the ADC template's parser-required headings and canonical IDs, operation names, CLI arguments, paths, and hashes. For ADC publication use `ADC_APPROVE` only when no pointer exists and `ADC_SUPERSEDE` only with the exact current approved predecessor. Supply the same ADC file to `owner-authorize-commit` after the user directly and explicitly approves those exact bytes in this conversation. When any ADC byte changes, create a new plan, present it, and ask for a new approval. An approval of an older SHA does not transfer. Use the same operation files that you used to make the plan. For a User Review or merge plan, `--from-records` finds them.

For a contract, first run `python -m p_ases adc propose ISSUE CONTRACT_PATH`, so that the request links to the complete text. When this comment cannot be written, add `--attach-contract` to the plan command and send the file under `attachment` to the owner before the dialog opens, or with the same answer on a host without the dialog. Do not commit the contract to the Git repository.

When the output of a plan command has `request_details`, the request names only the number of the open findings. Send the owner these complete texts before the dialog opens, or with the same answer on a host without the dialog.

The plan output contains `approval_question`, which is the input of the question dialog, and `presentation`, which is the text of the request. Ask for every approval with a button. Only `RULESET_PLAN_APPLY` does not use this input ([Consumer Activation](#consumer-activation-request)). On Claude Code, first write each link of the request in the chat, then call `AskUserQuestion` with the unchanged `approval_question`, and add no other question, button, or answer. The dialog shows the complete request, so do not repeat it in the chat. Open one dialog at a time. Never ask for the approval of a plan with your own question or with text only when the dialog exists. When the host has no such dialog, as on Codex, show `presentation` unchanged as the end of one answer, present only one plan in it, and stop. The runtime then accepts the approval only when the next message of the owner is exactly one of the approval phrases that the text names. When the owner closes the dialog or types other words, answer them first, and then open the same dialog again. When they ask to wait, end the answer, and open the dialog after their next message. When a hook says that an answer is not recorded as an approval, do not run the command; follow its next step.

An approval without `approval_question` in an output, for example of a release, a tag, a parent activation or close, or a Ruleset decision, also gets buttons: call `AskUserQuestion` with the complete subject that this approval needs, one button that names the action, such as `release を承認する`, and one button `承認しない`. The approval hooks do not record this answer, and its own rules stay in force.

Do not ask for approval before the plan exists. If another answer came in between, present the same plan again. When the output says `approval_hooks_observed` is false, the host hooks may be inactive: ask the owner to run `python -m p_ases delivery owner-authorize-confirm --plan PLAN_PATH` in their own terminal. Never run that command for the owner and never edit the local approval records. An `APPROVAL_ORDER_*` error means that nothing was written; follow its next step.

Run `python -m p_ases delivery next ISSUE` to see which conditions are missing before the merge, in order. It is read-only advice and replaces no gate.

The standard-host route also supports ordinary-Issue `USER_REVIEW` and `PR_MERGE` plans. The request for User Review says that the approval also merges the pull request. After this approval, record it, run `user-review sync`, and create the `PR_MERGE` plan. When its output has `approval_required: false`, run `owner-authorize-commit` with this plan and then `delivery finalize`, without another question. When it is true, ask with its `approval_question` and wait for a separate approval, for example after the base moved. When the owner asks in any words to wait or to stop after an approval, do not merge; ask what to do next. The agent invokes `owner-authorize-commit` only after observing an approval that covers the plan. It accepts no consent text, flags, file, or stdin value. The V4 `operator_reported_cli_v1` record reports the agent's action and authenticated GitHub actor; it is not a signed or host-attested chat event. `owner-authorize-resume` is read-only. The Activation Issue uses its own route (see [Consumer Activation request](#consumer-activation-request)) and cannot use ordinary-Issue V4 authorization.

For an in-scope `solo_owner` change request after User Review starts, follow the `USER_REVIEW_REWORK` steps of the [user-review Skill](../user-review/SKILL.md). That decision records `CHANGES_REQUESTED`. It is never an approval, a merge permission, or a general Phase restart.

Ordinary PR deliveries retain one standalone `Closes #N` line and GitHub's normal auto-close behavior. The generic `PR_MERGE` authorization plan binds the ordinary target Issue as its own carrier, the current open non-draft PR's exact HEAD and target base ref/SHA, standalone close association, merge method, title/body digests and the complete Final Delivery digest/subject. Use `--from-records` when you prepare `owner-authorize-plan PR_MERGE`. The runtime then finds all final gate results; no plan may be published until the current Final Delivery gates pass. Re-evaluate the same full gate digest and base immediately before the single merge call. The authenticated canonical PR_MERGE owner decision is a machine control record, not new human User Review feedback; never exclude ordinary comments or untrusted mimics from feedback readback. Its Owner decision comes from a User Review whose request named this merge, or from its own approval. It cannot be inferred from Readiness PASS. Ordinary Issues use V4 `operator_reported_cli_v1`. Every merge rechecks Final Delivery at that exact HEAD. If a verification-phase defect is found before User Review begins, use the bounded `issue verification-rework` correction and re-run all gates at the new HEAD; after User Review starts, only the authenticated CHANGES_REQUESTED lifecycle may authorize edits. P-ASES does not merge an ordinary PR that uses `Refs #N`. After a person merged such a PR and a later Activation V2 or V3 became effective, `delivery finalize` can close its Issue one time. Run it only after all other work of the Issue is complete, such as other PRs and releases, because the command does not check this. It does not close a parent Issue, the Activation Issue, an Issue without a valid Gate Selection, or the Issue of an exception completion. Report its reasons, and do not close such an Issue yourself. When the evidence for a close is missing or its result is unclear, leave the Issue open and do not repeat the write.

## Work identity and Phase restart

For ordinary V1 work, when an approved successor ADC makes the existing ExecutionBinding stale, inspect it first with `python -m p_ases context show ISSUE --repo OWNER/REPO --root WORKTREE`. Keep the current approved ADC, and run with the base ref and the branch ref of that output `python -m p_ases work bind ISSUE --base-ref BASE_REF --base-sha auto --branch-ref BRANCH_REF --repo OWNER/REPO --root WORKTREE`. `auto` keeps the base SHA of the existing binding. `work bind` appends the new ADC generation while retaining the original base SHA, branch, worktree, and initial HEAD; then confirm `context show` reports `BOUND` and verify the prior binding-history prefix is unchanged. Do not run `work base` to select a replacement base or recreate the binding. Keep the original PRBinding unchanged. Only after the rebind is verified, publish and independently verify the current generation's `requirements → specification → design → ready` Phase receipts. Do this before Activation.

An ordinary Issue can return from `execution` to `requirements` only when its exact current approved ADC contains one canonical `PASES_PHASE_RESTART_AUTHORIZATION_V1` block. Verify the current binding generation, complete labels, ADC and Phase history before using `python -m p_ases issue phase-restart ISSUE`. The command appends Intent/Applied records, performs at most one full label update, and starts a new Phase evidence generation. Do not treat prose or a separate approval comment as authorization. Preserve prior receipts.

## Consumer Activation request

The Activation Issue is the `activation_issue_number` of the project profile. Only for the repository `puchinya/ai-agent-workflow`, the runtime fixes it to #57. That number stays in this section until the runtime reads it from a setting.

A typed current-base proof is available when Activation precedes the merge of a PR. Preserve the original ExecutionBinding and V1 PRBinding bytes, and never use general base drift as a substitute for the exact typed proof.

### Worktree boundaries

Keep two checkouts distinct:

- **Implementation worktree:** stay on the feature branch of the Issue. Run `context show`, `work bind`, and the Phase evidence here. Preserve its branch, HEAD, `ExecutionBinding`, and `PRBinding` when you prepare Activation.
- **Activation worktree:** a separate, clean checkout of the repository's default branch at the exact current remote HEAD. Run `consumer-activation-setup` only with this worktree as `--root`. The setup preflight rejects a feature branch, dirty worktree, detached HEAD, or stale default-branch commit before any GitHub write.

Before running Activation, inspect available checkouts with `git worktree list`, then perform a read-only preflight on the selected Activation worktree:

```sh
git -C ACTIVATION_WORKTREE status --porcelain --untracked-files=all
git -C ACTIVATION_WORKTREE symbolic-ref --short HEAD
git -C ACTIVATION_WORKTREE rev-parse HEAD^{commit}
git -C ACTIVATION_WORKTREE ls-remote origin refs/heads/DEFAULT_BRANCH
gh api repos/OWNER/REPO/branches/DEFAULT_BRANCH --jq .commit.sha
```

Require an empty status, the symbolic branch equal to the repository's default branch, and the local HEAD, `git ls-remote` SHA, and `gh api` SHA to match exactly. If no checkout satisfies these conditions, create/select a separate worktree through Git's existing worktree boundary; do not reset or rebase the implementation worktree. If the default ref needs updating, update only the separate Activation worktree with a verified fast-forward, then repeat the full preflight. Do not infer the Activation root from the current directory.

When the user directly requests Consumer Activation, run it against the explicitly selected Activation worktree:

```sh
python -m p_ases delivery consumer-activation-setup --repo OWNER/REPO --root ACTIVATION_WORKTREE
```

The command resolves the repository and Activation identity, validates the committed profile and Required Checks, and returns the persisted stage, setting inventory, checkpoint, and next step. Do not ask the user for an Issue number or for manual GitHub edits. `PENDING_APPROVAL`, `ADMIN_AUTH_REQUIRED`, `BLOCKED`, and `SETUP_PENDING` are resumable states, never Activation success.

When setup returns `RULESET_SKIP_DECISION_REQUIRED`, show the observed blocker and ask whether to skip Ruleset configuration and continue Activation. Ask with two buttons as described above for an approval without `approval_question`. Only after an explicit user choice to skip, rerun the same setup command with `--skip-ruleset`. A refusal or missing answer stops setup. `ADMIN_AUTH_REQUIRED` with a PR number offers no skip: complete the administrator login and run setup again. The command rechecks the failure and subject before preparing the V3 setup PR. Report Ruleset as skipped and retain the ordinary checks, review and separate exact-HEAD merge authorization.

Ruleset planning, ownership proof, and effective-policy verification belong only to Consumer Activation. If Activation needs a write, preview the exact Activation plan and ask for a separate chat approval showing the repository, the Activation Issue as the target, operation `RULESET_PLAN_APPLY`, exact plan SHA, and diff. Because this request must show them, do not use the `approval_question` of its plan: ask with two buttons that name the action, as described above for an approval without `approval_question`. The approval hooks are not used for it. Only a direct user-role approval in this same chat can create the V3 owner record and existing exact two-line approval on the Activation Issue. The record is operator-reported chat approval plus authenticated GitHub actor evidence; it is not a signed chat event. Vague continuation, assistant text, an older approval, CLI flag, or JSON/file consent is invalid. If user-role provenance is unavailable, stop without a GitHub write. The existing single writer, isolated Admin flow, and effective-policy readback remain inside Activation.

```sh
python -m p_ases delivery owner-authorize-plan RULESET_PLAN_APPLY --ruleset-plan PLAN_PATH --output OWNER_PLAN_PATH
```

For `RULESET_PLAN_APPLY`, `owner-authorize-commit` is intentionally fail-closed. The in-process chat integration must revalidate the exact plan and authenticated owner, post via `gh`, and direct/list/direct read back both the V3 record and the existing two-line approval on the Activation Issue. The result of the integration contains both comment IDs. Pass both to the existing Admin apply continuation: `owner_decision_comment_id` is the V3 record, and `ruleset_approval_comment_id` is the two-line approval.

```sh
python -m p_ases delivery consumer-activation-admin-apply --plan CHECKPOINT_PLAN_PATH --owner-decision-comment-id OWNER_DECISION_COMMENT_ID --approval-comment-id RULESET_APPROVAL_COMMENT_ID
```

Admin browser-device authentication is the only supported mode. It runs `gh auth login --hostname github.com --web --git-protocol https --insecure-storage` with a fresh mode-0700 private `GH_CONFIG_DIR`; an owner-controlled local interactive terminal must display and complete the device flow. The login and Admin API children remove all ambient GitHub token variables, and normal `gh` configuration remains unchanged. If locality, device authentication, owner identity, or complete Admin policy readback is unavailable, stop without an Admin request that could write state. There is no PAT, App, Network-secret, ordinary-auth, or SDK fallback. Cleanup deletes only the private config and does not revoke the OAuth grant. Never request, print, or store an Admin credential in chat.

Activation verifies or provisions the exact managed Ruleset, unless the user chose to skip it, and creates or reuses the V2 Setup PR from the current default branch. Obtain a separate review and an exact-HEAD `PR_MERGE` approval for the Setup PR. That decision authorizes no other merge and no Issue close. Ordinary Final Delivery and the owner merge evaluation never inspect Ruleset policy.

After merge, update the Activation worktree to the new default branch HEAD and run setup again. For a skipped Ruleset, add `--skip-ruleset`. Setup continues with the merged PR, records the Activation, and returns `ACTIVE`. It creates no other PR. The direct form is:

```sh
python -m p_ases delivery consumer-activation-verify PR
```

When setup cannot verify the merged PR, it stops and can run again. Use the next command only when the user decides to give up a merged V2 setup PR. It starts a new setup, and later commands do not use this option. For a skipped Ruleset, revise the Activation ADC instead.

```sh
python -m p_ases delivery consumer-activation-setup --new-setup-pr --repo OWNER/REPO --root ACTIVATION_WORKTREE
```

The verifier reconstructs the merge, Required Checks, ADC journal, admin identity, default-branch ancestry, and effective policy before appending Activation history. V2 and V3 become effective only at the Activation record comment's GitHub `created_at`, not at setup PR merge time. If verification blocks, report the exact reason and do not claim Activation. Once verified, a later Issue can be selected with:

```sh
python -m p_ases delivery gate-policy ISSUE
```

Pre-Activation Issues remain untouched. Subsequent policy approval uses a successor setup PR; existing Gate Selections remain pinned to their original Activation record.

An already-owned matching Ruleset is read back as `NOOP` inside Consumer Activation. `external_reviewer` keeps its existing V1 formal-review behavior and does not receive unauthorized solo-owner policy writes. Activation shows its mode-specific setting inventory and blocks unsupported or unmet mandatory settings. Existing V1 records and Gate Selections remain read-only history.

## Lifecycle handoff

Follow the [lifecycle standard](../../standards/lifecycle.md) for the order, corrections, Readiness, the User Review session, and the execution identity. Findings are fixed while the phase is `execution`, and the same child reviews every changed HEAD. The Activation V2 schema is separate and never identifies the execution epoch.

## CLI

~~~sh
python -m p_ases delivery run 123 --dry-run --plan-input .p_ases/plan-input.json --environment NAME --artifact-type TYPE --repo OWNER/REPO --root .
python -m p_ases delivery run 123 --plan-input .p_ases/plan-input.json --environment NAME --artifact-type TYPE --repo OWNER/REPO --root .
python -m p_ases delivery run 123 --environment NAME --artifact-type TYPE --independent-review path/to/independent-review.json --output-sha256 DIGEST --repo OWNER/REPO --root .
python -m p_ases delivery readiness 123 auto --repo OWNER/REPO --root .
python -m p_ases delivery final 123 auto --repo OWNER/REPO --root .
python -m p_ases delivery owner-authorize-plan PR_MERGE --target-issue ISSUE --from-records --output path/to/merge-plan.json --repo OWNER/REPO --root .
python -m p_ases delivery owner-authorize-commit --plan path/to/merge-plan.json --from-records --repo OWNER/REPO --root .
python -m p_ases delivery finalize 123 auto --repo OWNER/REPO --root .
~~~

## Failure handling and output

Stale evidence, missing required checks, wrong App ID, draft/foreign PR, blocked user review, or unavailable branch protection is not ready. Report the exact blocker and evidence refs. Never merge without an approval that covers the merge. Never tag, publish a Release, activate a parent, or close a parent Issue without its separate authorization.

Next owners: integration-validation supplies parent gates; user-review supplies current feedback. See the [delivery design](../../../docs/design/workflow-design.md).

## Current ADC path scope and receipt continuity

Before Verification acceptance, before advancing an ordinary Issue to phase:verification, and during Readiness, run the read-only approved-scope audit:

~~~sh
python -m p_ases adc preflight ISSUE --current-worktree --root ROOT --repo OWNER/REPO
~~~

It compares the complete committed diff from the immutable Binding initial HEAD with the current approved edit set. Read-only, unclassified, unapproved, deleted, or unsupported renamed paths block. Preserve dirty or ambiguous state as a blocker; do not omit paths.

For an ADC that declares implementation-change families, the edit set also includes only completed entries from a verified `issue scope-record` chain. Prepare each new exact path before editing; finalize only after a clean commit whose changed paths exactly match the plan. A dangling plan is not permission, and `verify` must pass before Verification, phase:verification, or Readiness.

After an approved successor ADC has been read back and appended to the existing work binding, restore the current generation's already-completed Phase evidence with:

~~~sh
python -m p_ases issue phase-reissue ISSUE --root ROOT --repo OWNER/REPO
~~~

Receipt recovery must preserve the current Issue Phase. It verifies the newest complete predecessor chain, then appends receipts bound to the exact current ADC, Binding, source HEAD, and per-edge relevant scope-record digest. Old source-subject receipts remain unchanged. If only one REQ/artifact-role mapping changes, refresh only the intersecting receipt edge; an exact retry for a current subject is read-only.

The command must verify a complete earlier-generation chain through the live Phase, then append missing current-generation receipts in order. It does not edit old comments or change labels. Use it before the next normal Phase transition; never move labels backwards to recreate receipts.

## Exception completion

Keep exception disposition, merge, and Issue close as separate operations. A no-merge completion records its exact PR disposition and risks; it does not merge, close the Issue, or report delivery/quality PASS.

For merge completion, present the exact exception record and current PR subject, then obtain a separate current-subject PR_MERGE decision. Re-run mergeability, required checks, branch protection, permissions, Issue association, branch, HEAD, and base checks. Use the normal GitHub merge endpoint without force or Admin override. On a denied or ambiguous result, reconcile by reads and do not retry.

Close an Issue only under a separate ISSUE_CLOSE plan and direct Owner Decision after a fresh readback proves that the same authorized PR merged at the authorized HEAD. Revalidate the Issue/PR/HEAD/base, write one close intent, close once, and verify the complete closed state. Any drift, denial, or ambiguous write blocks the next operation. Exception completion never creates a normal quality PASS or User Review approval.
