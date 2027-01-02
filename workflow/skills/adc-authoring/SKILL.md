---
name: adc-authoring
description: Author measurable Agent Development Contracts from an explicit user request.
---
# ADC authoring

## Owner and inputs

Owner: runtime/p_ases/adc.py. Inputs are an explicitly authorized request, repository and Issue identity, applicable product specifications, and the canonical ADC template. Requirements must state observable acceptance conditions; include scope, architecture decisions, affected artifacts, exact changes, invariants, non-goals, verification obligations, checklist, and completion gates.

Write ADC prose in the user's language for the current request, including the scope, requirements, approval presentation, and decision effects. Keep parser-required section headings, requirement IDs, schema names, operation names, command arguments, repository names, paths, and hashes in their canonical forms; translate the surrounding explanations, not those machine-readable tokens. If the user explicitly requests another language, follow that request.

## Workflow

1. Confirm the request's source and execution intent with request-intake.
2. Read the current approved pointer before proposing a successor. Preserve immutable predecessor comments and their exact bytes.
3. Draft requirement IDs and measurable outcomes without deriving the Oracle from the implementation.
   For a contract that leads to `ready`, name `docs/testing/traceability.md` in the Testing entry of Artifact impact, together with the test documents. This applies also when the work does not edit that file. Do not write `unchanged` or `not applicable` in an entry that names a path. The candidate preflight stops when the path is missing.
   Write the section `## Approval summary` for the owner, in plain words and without a SHA: what changes, what stays the same, and what to know. The [ADC template](../../templates/adc-template.md) has its form. The request for the approval shows this section and has [at most 1,900 characters](../../../docs/specs/runtime-spec.md#req-apr-005). `adc preflight --candidate` names a wrong summary under `blockers` and little space for the Issue title under `notices`. Correct both before the contract is reviewed.
4. Validate the local candidate. Structural validation does not approve content. For a new approved publication, also run the shared approval-ready preflight against the current verified pointer; it rejects draft/proposal titles, draft-only headers or status, malformed predecessor declarations, and stale predecessor IDs/SHAs.
5. Present the complete final candidate for the user's decision. Show the complete text through `adc propose`, which writes it as a comment before the approval, and keep the contract out of the Git repository. A summary or a SHA alone is not enough. Publish only after explicit approval for those exact bytes; never normalize or edit the candidate after approval.

## CLI

~~~sh
python -m p_ases adc validate 123 path/to/contract.md --repo OWNER/REPO
python -m p_ases adc propose 123 path/to/contract.md --repo OWNER/REPO
python -m p_ases adc publish 123 path/to/contract.md --state draft --repo OWNER/REPO
python -m p_ases adc publish 123 path/to/contract.md --state approved --repo OWNER/REPO
~~~

Approved publication requires an exact user approval and a passing approval-ready preflight tied to the live approved predecessor. For an ordinary Issue, `adc publish --state approved` stops with `PENDING_APPROVAL` until the owner decision for these exact bytes exists; `delivery owner-authorize-commit` normally writes the decision and publishes in one step. The preflight is separate from structural `adc validate`; a draft publication remains unchanged. Use supersede only for a final candidate whose declared predecessor matches the exact current approved pointer.

## Failure handling and output

Malformed sections, duplicate requirement IDs, secret-like content, wrong repository or Issue, changed source bytes, stale pointer history, or uncertain approval blocks publication. Report the candidate hash and byte length only after validation. Never alter historical ADC comments or claim that validation grants execution authority.

Next owner: adc-registry verifies the published pointer; issue-decomposition consumes approved requirements. See the [ADC specification](../../../docs/specs/workflow-spec.md).
