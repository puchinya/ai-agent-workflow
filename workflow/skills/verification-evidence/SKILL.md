---
name: verification-evidence
description: Freeze an exact-subject verification plan and record evidence from independent Oracles.
---
# Verification evidence

## Owner and inputs

Owner: runtime/p_ases/verification_plan.py, oracle_trace.py, verification.py, evidence_store.py, and test_evidence.py. Inputs are the approved ADC, specification and test-specification digests, independent Oracles, test cases, exact PR HEAD, and typed execution observations.

## Workflow

1. Freeze requirement, source, Oracle, and test identities before collecting results.
2. Require each normative requirement to map to a test and an independent Oracle. Freeze the test specifications that define the test items of the changed requirements. They need no line with a `REQ-ID` when the frozen `docs/testing/traceability.md` links their items to a required requirement.
3. Name only `source_ref` in an Oracle or a test, and leave `output_sha256` out of an observation. The runtime calculates both digests from the files. Collect observations only for the exact repository, Issue, PR, HEAD, and Plan.
4. When the repository has `docs/testing/test-map.json`, freeze it as the source kind `test_map`, and freeze `docs/testing/traceability.md`. Plan every test item that the matrix links to each requirement. Require `test_results` evidence for each mapped test item, run all tests once at the exact HEAD, and collect the same results file for each entry. Do not run the tests again for each requirement or for another kind of evidence: when mapped tests already show this kind, for example `e2e_verification`, name them in `--check-tests` in place of a second command in `--check`. Report which requirements are mapped, manual, and migrating.
   `verification plan-form` writes the Plan input from the matrix. Check the file before you freeze it: it must contain each check that the Issue needs, with a command that really shows the result. `delivery run` then freezes the Plan, runs each planned command once at the exact HEAD, and records the evidence. Give `--environment` only for an environment that this machine is. Git must ignore the Plan input and every file that a command writes, so keep them below `.p_ases/`. When the test runner writes the name of its environment, give it the same name. Do not write a script for these steps.
5. Re-evaluate final evidence after implementation changes. Empty plans and skipped checks remain non-passing.
6. Publish only the recomputed exact-subject result and read it back.
7. For a pre-User-Review, in-scope correction from verification, the distinct `issue verification-rework` operation requires `--plan` pointing to the current canonical frozen Plan and a failure artifact matching the repository, Issue, PR, ADC comment/digest, Plan SHA and HEAD. Never treat a failure from a different Plan as correction authority. Revalidate the canonical Plan and complete independent Oracle/Test/requirement coverage using the ordinary Verification evaluator, and live-recompute any claimed mandatory FAIL from current evidence and trusted checks before label mutation or Applied recovery; after a new HEAD regenerate the entire required gate set.

When `context show` reports `ACTIVE_EPOCH`, require that active epoch and a PRBinding with its exact digest, as the [lifecycle standard](../../standards/lifecycle.md) states. Artifacts from a retired generation cannot produce PASS.

## Approved path-scope gate

Run the current-worktree ADC scope audit before accepting Verification evidence and report its exact ADC SHA, Binding initial HEAD, current source HEAD, changed paths, and result:

~~~sh
python -m p_ases adc preflight ISSUE --current-worktree --root ROOT --repo OWNER/REPO
~~~

When the ADC has Implementation change boundaries, first run `python -m p_ases issue scope-record verify ISSUE --root ROOT --repo OWNER/REPO`. The audit includes only completed, fully verified edit entries; plans without applied records do not authorize source changes.

The audit must also run before the normal transition to phase:verification and inside Readiness. Any read-only, unclassified, unapproved, deleted, or ambiguous changed path keeps Verification blocked.

## CLI

~~~sh
python -m p_ases verification plan-form 123 .p_ases/plan-input.json --environment NAME --test-command "python path/to/run_tests.py --environment NAME --output .p_ases/results.json" --check e2e_verification="python path/to/check.py" --check-tests integration_test=test_module.Class.test_name --repo OWNER/REPO --root .
python -m p_ases delivery run 123 --plan-input .p_ases/plan-input.json --environment NAME --artifact-type TYPE --repo OWNER/REPO --root .
python -m p_ases verification plan 123 path/to/plan-input.json --repo OWNER/REPO --root .
python -m p_ases verification collect 123 auto path/to/observation.json --output-file path/to/output.log --repo OWNER/REPO --root .
python -m p_ases verification collect 123 auto path/to/observation.json --test-results path/to/results.json --repo OWNER/REPO --root .
python -m p_ases verification validate 123 auto --repo OWNER/REPO --root .
python -m p_ases verification final 123 auto --repo OWNER/REPO --root .
~~~

## Failure handling and output

A changed source digest, stale HEAD, missing case, mapped test that failed, was skipped, or did not run, skipped/neutral required check, fabricated observation, wrong App ID, incomplete Actions job/step, or failed command blocks PASS. Report exact status, subject digest, evidence references, and unverified platforms.

Next owner: acceptance-validation consumes final Verification. See the [Verification specification](../../../docs/specs/runtime-spec.md).
