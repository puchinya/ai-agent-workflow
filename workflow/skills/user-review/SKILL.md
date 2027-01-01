---
name: user-review
description: Capture, synchronize, and evaluate human feedback for the exact current PR subject.
---
# User review

## Owner and inputs

Owner: runtime/p_ases/user_review.py, with runtime/p_ases/user_review_relay.py verifying the dedicated self-authored `solo_owner` carrier. Inputs are an open PR, current HEAD, approved ADC, final Verification, completed Acceptance, readiness record, selected repository review mode, and GitHub feedback surfaces or a trusted host-attested direct-chat event. The CLI supplies review mode and owner identity only after reading the repository profile and verifying GitHub identities.

## Workflow

1. Before writing a session, snapshot, or result, read the exact Issue kind, phase, and attention labels. Require one valid kind and phase and no attention state; unknown or multiple attention labels fail closed. Do not clear attention here. In `phase:verification`, `start` may create the one immutable session; in `phase:user-review`, resume only an existing session with the exact same subject and Readiness SHA. Other phases and missing/mismatched sessions block without overwrite.
2. Synchronize conversation comments, formal reviews, inline comments, and review threads with pagination and edit/deletion readback. If interruption left the exact session in `verification`, `sync` preserves `started_at`, persists/readbacks the complete feedback snapshot, and completes the normal Issue phase update/readback. Re-read kind/phase/attention immediately before the label update. If its response is lost, confirm the full intended label set by readback and do not repeat a confirmed update.
3. Treat changed HEAD as stale and restart only from current state. Once any User Review session exists for the current ADC and PR, do not apply `issue verification-rework`; an APPROVED decision or ordinary continuation never authorizes edit/commit/push. Use the existing authenticated, exact-subject CHANGES_REQUESTED path for permitted in-scope rework, then rebuild Verification, Acceptance, Self-Audit, native Independent Review, Readiness, and a new session at the new HEAD. Readiness cannot be newly PASS outside `verification`; in `user-review`, only recompute the same subject/Readiness SHA already bound to the immutable session.
   Finish every report on the pull request and the Issue before `user-review start`, including the Independent Review result. After `user-review start` and until the merge, do not edit or delete an existing comment on the pull request or the Issue. An edit or deletion stops the review, the same HEAD cannot start again, and the work needs an approved rework. If you must correct a report, add a new comment and create a new plan from the new feedback snapshot.
4. Record direct-chat decisions only through a trusted host verifier. Raw caller JSON is not identity authority.
5. Route newly requested scope to requirements; do not silently absorb it into the current contract.
6. In the default `external_reviewer` mode, accept the existing authenticated PR review or verified host-chat approval. An Issue comment does not become an approval in this mode.
7. In explicitly configured `solo_owner` mode, pin the personal repository owner and current PR author; a PR author cannot submit a formal approval on their own PR. Preserve V1 delegated and V2 `owner_local_tty_v1` evidence exactly. The standard V3 `PASES_USER_REVIEW_DECISION_V3` uses `chat_confirmed_gh_v1` after the current user directly approves the displayed exact repository, Issue, PR, HEAD, Readiness, ADC, immutable session, prior feedback, plan and scope in this same conversation. It binds feedback and approval-scope digests and is direct/list/direct verified before typed evidence enters the normal full feedback/thread evaluator. V3 is operator-reported chat approval plus GitHub actor evidence, not a chat-host signature or independent relay. If the host cannot provide actual user-role provenance, return `CHAT_PROVENANCE_UNAVAILABLE` without a write. No owner-local approval TTY, CLI flag, JSON consent, or GitHub UI comment is accepted. User Review does not satisfy independent review or PR merge authorization.

For ordinary Issues in standard Codex and Claude Code, build a `USER_REVIEW` owner plan from the exact session, PASS Readiness, ADC, PR HEAD, and complete feedback snapshot. Show the `presentation` text from the plan output unchanged as the end of one answer, and stop; the runtime accepts only an approval in the user's next message. Invoke `delivery owner-authorize-commit` only after the user directly approves that plan in this conversation. The command writes a separate V4 `PASES_USER_REVIEW_DECISION_V4` carrier, which the existing full evaluator selects against the current complete feedback snapshot and unresolved-thread state. Its `operator_reported_cli_v1` channel reports the agent action and GitHub actor and is not host-attested or cryptographically signed. Keep this approval separate from `PR_MERGE`.

In `solo_owner` mode on standard Codex and Claude Code, in-scope rework after User Review uses the distinct `USER_REVIEW_REWORK` operation. Create one read-only exact plan from the immutable session, PASS Readiness, session ADC/PR HEAD, current approved ADC pointer, full pre-decision feedback snapshot, and remediation targets. Use `python -m p_ases delivery owner-authorize-plan USER_REVIEW_REWORK --target-issue ISSUE --from-records --output REWORK_PLAN_PATH --repo OWNER/REPO --root .`. Keep the full snapshot digest-bound, but select remediation targets only from owner-authored feedback created or last edited after the immutable session began; exclude the exact approval carrier and keep older feedback as history. If no such target remains, block instead of treating the complete history as new work. Show the plan SHA, approval-scope SHA, feedback scope, source/remote HEAD relationship, and resulting action in the user's language. Only after direct approval of that exact plan in this conversation, run `delivery owner-authorize-commit` once, with `--from-records`; it records V5 `CHANGES_REQUESTED`, never an approval. Then run `python -m p_ases user-review sync ISSUE auto --rework-plan REWORK_PLAN_PATH --repo OWNER/REPO --root .` with the same plan, or `status` in place of `sync`. The runtime finds the session and the feedback snapshot. The runtime must re-read complete carrier history, feedback, unresolved threads, ADC, PR, Readiness, and Phase. Only exact evidence may return the Issue from `user-review` to `execution`. `--new-scope`, changed feedback, unresolved threads, stale subjects, or incomplete reads block. Rework does not authorize merge or future approvals. Edit and push only after the `phase:execution` readback, then run every gate again at the new HEAD.

For ordinary `solo_owner` `start`, `sync`, and `status`, validate the full approval/rework carrier history through the shared direct/list/direct history reader. A valid history may have one APPROVED V1–V4 carrier followed immediately by one same-session V5 only if repository, Issue, PR, owner, Readiness, ADC, and HEAD match; V5 never approves. If complete history has no current-session carrier, return `PENDING` only after exact session, Readiness, PR/HEAD, owner/author/verifier, feedback-surface, edit/deletion, and thread checks pass. Keep malformed or incomplete history, stale subjects, changed/deleted feedback, wrong actors, and unresolved threads `BLOCKED`. Approval writers, resume, and Final Delivery require an exact current-session V1–V4 carrier.

Consumer Activation owns provisioning before this later review gate: its setup action prepares the exact policy plan, requests separate chat approval for `RULESET_PLAN_APPLY`, uses isolated browser device Admin authentication when required, verifies policy, and only then creates the Setup PR. Admin authentication, Ruleset approval, User Review, and PR merge decisions remain distinct. No owner-local TTY is required for chat approval.

## Lifecycle handoff

Follow the [lifecycle standard](../../standards/lifecycle.md) for the order, corrections, Readiness, and the session. Findings are fixed while the phase is `execution`, and the same child reviews every changed HEAD.

For `user-review start`, `sync`, and `status`, the native parent and Sub-issue relations of the current GitHub Issue supply the Issue kind. Pass `--kind` only as an explicit assertion; the runtime rejects a mismatch. A `kind:*` label is not required. Missing or invalid relation data, and an unknown, duplicate, or contradicting `kind:*` label, block before session, snapshot, result, or Issue-label writes. Ordinary User Review remains limited to `single` and `child` Issues.

## CLI

~~~sh
python -m p_ases user-review start 123 auto --repo OWNER/REPO --root .
python -m p_ases delivery owner-authorize-plan USER_REVIEW --target-issue ISSUE --from-records --output path/to/review-plan.json --repo OWNER/REPO --root .
python -m p_ases delivery owner-authorize-commit --plan path/to/review-plan.json --from-records --repo OWNER/REPO --root .
python -m p_ases user-review sync 123 auto --repo OWNER/REPO --root .
python -m p_ases user-review status 123 auto --repo OWNER/REPO --root .
python -m p_ases user-review record 123 456 path/to/host-event.json --repo OWNER/REPO --root .
~~~

## Failure handling and output

Edited/deleted feedback history, unresolved threads, stale HEAD, missing user decision, wrong-mode approval carrier, mismatched owner identity, noncanonical Issue permalink, or incomplete Acceptance blocks approval. The current CLI intentionally fails closed for untrusted direct-chat payloads. Output subject, synchronized feedback, decision, and blockers. User Review is not merge authorization.

Next owners: integration-validation handles parent feedback; delivery-control keeps merge permission separate. See the [User Review specification](../../../docs/specs/workflow-spec.md).
