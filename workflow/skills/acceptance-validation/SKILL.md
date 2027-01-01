---
name: acceptance-validation
description: Evaluate whether a produced artifact satisfies its independent acceptance plan.
---
# Acceptance validation

## Owner and inputs

Owner: runtime/p_ases/acceptance.py. Inputs are the exact ADC and PR subject, frozen Verification Plan, typed artifact-specific observations, final Verification result, and acceptance Oracles.

## Workflow

1. Confirm the artifact type and current PR HEAD.
2. Prepare the subject-bound observations. `acceptance prepare` copies them from the stored evidence of the exact subject and lists the kinds that have no clear evidence in `missing_observations`. Collect that evidence and prepare again; fill a value by hand only from an actual observation.
   `delivery run` with `--artifact-type` prepares, validates, and publishes the result from the stored evidence.
3. Validate every acceptance case against its independent Oracle and final Verification.
4. Publish and verify the recomputed result after all required observations pass.
5. Keep P-ASES parent acceptance separate from child acceptance and ordinary User Review.

When `context show` reports `ACTIVE_EPOCH`, require that active epoch and a PRBinding with its exact digest, as the [lifecycle standard](../../standards/lifecycle.md) states. Acceptance from an earlier Binding or Phase generation cannot satisfy the current subject.

## CLI

~~~sh
python -m p_ases acceptance prepare 123 auto spec_change path/to/observations.json --repo OWNER/REPO --root .
python -m p_ases acceptance validate 123 auto spec_change path/to/observations.json auto --repo OWNER/REPO --root .
python -m p_ases acceptance publish 123 auto --repo OWNER/REPO --root .
python -m p_ases acceptance verify 123 auto --repo OWNER/REPO --root .
~~~

## Failure handling and output

Missing evidence, changed artifact, stale subject, failed Verification, wrong artifact type, or mismatched publication readback remains non-success. Do not convert incomplete or manually asserted data to PASS. Output each case status, result digest, and evidence reference.

Next owner: integration-validation combines completed child evidence. See the [acceptance design](../../../docs/design/workflow-design.md).
