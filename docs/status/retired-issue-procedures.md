# Retired Issue procedures

**This record is history. It is not normative, and no step in it may be repeated.** It lists the procedures for single Issues that were removed from the READMEs, host guides, and Skills by [Issue #109](https://github.com/puchinya/ai-agent-workflow/issues/109). The full text is in commit `36c544628e5e79fe7a32a4f09c68240c835ffdae`. The current rules are in the [lifecycle standard](../../workflow/standards/lifecycle.md) and the Skills.

<!-- contents:start -->
**Contents**
- [1 Removed procedures](#1-removed-procedures)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
<!-- heading-map:end -->


<a id="removed-procedures"></a>
## 1 Removed procedures

| Issue | Procedure | Where the text was | Current rule |
|---|---|---|---|
| #26, #27 to #32 | Migration status, the Bootstrap evaluator and its review waiver, and the label migration of the parent | READMEs, `delivery-control`, `contract-audit`, `independent-review` | The migration is complete. The parent commands stay in `integration-validation`, because the runtime accepts only this parent. |
| #63, pull request #64 | One-time adoption of an execution epoch, its continuation with a successor ADC, and the delivery with a deferred close | Host guides, `delivery-control`, `work-execution`, `work-checkpoint`, `contract-audit`, `independent-review`, `adc-authoring`, `adc-registry`, `user-review` | The adoption is sealed and must not be repeated. The rule of the deferred close does not depend on the Issue number, but the command completes it only for this Issue today; [#140](https://github.com/puchinya/ai-agent-workflow/issues/140) decides the correction. An ordinary PR uses `Closes #N`. The general worktree rules stay in `delivery-control`. |
| #71 | Execution identity of epoch 3 and the boundary for live Admin commands | Host guides, `delivery-control`, `work-execution`, `work-checkpoint`, `acceptance-validation`, `verification-evidence` | The general rules for an active epoch and for live Admin commands are in the lifecycle standard. |
| #81, pull request #82 | One-time push of the bootstrap commit, and the recovery of one recorded decision | Host guides (OpenAI, Claude), `delivery-control`, `work-execution`, `user-review` | The general `USER_REVIEW_REWORK` steps are in the `user-review` Skill. |

The runtime still contains code for some of these Issues, so that their records stay readable. This record does not change that code.

The [record of retired requirements](retired-requirements.md) lists the requirements, designs, and tests of completed Issues.
