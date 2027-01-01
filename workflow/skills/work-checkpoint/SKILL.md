---
name: work-checkpoint
description: Save and resume the existing immutable work binding and checkpoint history.
---
# Work checkpoint

## Owner and inputs

Owner: runtime/p_ases/checkpoint.py and work.py. Inputs are the current Issue, exact approved ADC, existing ExecutionBinding, PRBinding history, and checkpoint digests.

## Workflow

1. Before resuming, read context and verify the exact ADC pointer.
2. Inspect the existing binding and checkpoint history without rewriting them.
3. Recover only the same Issue, repository, ADC, base ref/SHA, branch, and workspace identity.
4. Use ordinary work routes to append checkpoints after successful state transitions.
5. Never resolve a newer base for a bound execution. A changed or missing checkpoint is not silently reconstructed from current Git state. If the original ExecutionBinding cannot be authenticated, stop as `BLOCKED_BINDING_PROVENANCE_MISSING`; do not infer the frozen tuple from the current branch or `main`.
6. When `context show` reports `ACTIVE_EPOCH`, follow the execution identity rules of the [lifecycle standard](../../standards/lifecycle.md). `work recover` stays read-only.

## Lifecycle handoff

Follow the [lifecycle standard](../../standards/lifecycle.md) for the order, corrections, and Readiness. Findings are fixed while the phase is `execution`, and the same child reviews every changed HEAD.

The `execution -> requirements` restart that an ADC authorizes stays on the separate Phase restart path. It starts a new active evidence generation and never edits earlier receipts. Verified historical OWNER/COLLABORATOR journal authors keep their authority when the authenticated executor changes. An authorized successor can finish the exact pending Applied record without a second label write.

## CLI

~~~sh
python -m p_ases context show 123 --root . --repo OWNER/REPO
python -m p_ases work recover 123 --branch-ref pases/distribution-migration --repo OWNER/REPO --root .
~~~

Checkpoint persistence is owned by work operations. There is no separate public checkpoint namespace.

## Failure handling and output

Missing, corrupt, symlinked, non-contiguous, or mismatched binding/checkpoint records fail closed. A stale ADC or changed worktree must be reported rather than rebound. Output the immutable binding digest, last valid checkpoint, and exact recovery result without exposing unrelated environment data.

Next owner: work-execution continues only after a matching recovery. See the [work design](../../../docs/design/runtime-design.md).
