---
name: self-review
description: Check the final implementation diff against the approved ADC path classes and Reviewer Checklist.
---
# Self-review

## Owner and inputs

Owner: runtime/p_ases/adc_preflight.py and the approved ADC. Inputs are the exact approved ADC generation, frozen work binding, committed diff from the immutable initial HEAD, current HEAD, Reviewer Checklist, tests, and evidence.

## Workflow

1. Run the current-worktree ADC preflight and retain its exact SHA, source HEAD, path classifications, and result.
2. Compare every changed path from the immutable binding initial HEAD through current HEAD with the approved edit set. Check read-only, unclassified, deleted, renamed, generated, and untracked paths; fail closed on ambiguity.
   For an ADC with bounded implementation-change families, run `python -m p_ases issue scope-record verify ISSUE --root ROOT --repo OWNER/REPO` and include only applied records in the allowed edit set. Confirm each added path had a plan before its first changed commit and that the applied record matches the full diff.
3. Before the push, inspect every Reviewer Checklist item against the exact diff. Check the items that need evidence of the HEAD when this evidence exists. The Independent Review does not wait for them, as the [lifecycle standard](../../standards/lifecycle.md#checks-of-one-head) states. Verify changed documentation against the approved Specification, Design, Testing, and Status artifact-impact decisions.
4. Report contract violations, ambiguity, newly discovered requirements, and optional improvements separately. Fix each one that the work can fix, of any severity, before the handoff to the User Review, and the problems of the diff before the push. Corrections follow the [lifecycle standard](../../standards/lifecycle.md). A scope change requires a new exact ADC before edits outside the approved set.

## CLI

~~~sh
python -m p_ases adc preflight ISSUE --current-worktree --root ROOT --repo OWNER/REPO
~~~

## Failure handling and output

Report the exact ADC generation, binding initial HEAD, current HEAD, allowed edit paths, changed paths, and each blocked path. Never treat an edit-classified path as permission to violate its approved behavior. Distribution outputs are generated only by python tools/build_dist.py.
