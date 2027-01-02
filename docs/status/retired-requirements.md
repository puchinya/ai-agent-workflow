# Retired requirements

**This record is history. It is not normative, and no procedure in it may be repeated.** [Issue #110](https://github.com/puchinya/ai-agent-workflow/issues/110) removed these requirements, designs, and tests from the normative documents, because they describe the completed work of one Issue. The full text is in commit `84bf104825db9eba95dc724e5a6198aa4ca66ff8`. To read it, run `git show 84bf104825db9eba95dc724e5a6198aa4ca66ff8:docs/specs/workflow-spec.md`, or use another path of the tables. No normative document uses a retired ID again.

A current rule in a removed section moved to the place in the last column before the section was removed.

<!-- contents:start -->
**Contents**
- [1 Retired requirements by ID](#1-retired-requirements-by-id)
- [2 Retired designs by ID](#2-retired-designs-by-id)
- [3 Retired test conditions and Oracles by ID](#3-retired-test-conditions-and-oracles-by-id)
- [4 Removed sections without an ID and removed parts](#4-removed-sections-without-an-id-and-removed-parts)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
<!-- heading-map:end -->


<a id="retired-requirement-ids"></a>
<a id="retired-requirements-by-id"></a>
## 1 Retired requirements by ID

The requirements were in `docs/specs/workflow-spec.md`.

| Retired ID | Original title | Reason | Current rule |
|---|---|---|---|
| REQ-F01-018 | Exact Phase evidence recovery | One recovery of a V3 receipt of Issue #63. The CLI does not reach its writer. | None. The case cannot occur again. |
| REQ-F01-036 | Issue #63 compatibility | Compatibility wording for Issue #63. | [REQ-F01-032](../specs/workflow-spec.md#req-f01-032) has the command alias. |
| REQ-F01-039 | One-time epoch authorization | The one epoch-2 change of Issue #71. Its marker and journal version are not in the writer. | [REQ-F01-071](../specs/workflow-spec.md#req-f01-071) |
| REQ-F01-040 | Append-only epoch journal | The one epoch-2 change of Issue #71. Its marker and journal version are not in the writer. | [REQ-F01-071](../specs/workflow-spec.md#req-f01-071) |
| REQ-F01-041 | One-shot epoch migration | The one epoch-2 change of Issue #71. Its marker and journal version are not in the writer. | [REQ-F01-071](../specs/workflow-spec.md#req-f01-071) |
| REQ-F01-046 | Compatibility and epoch test coverage | Preservation of the records of Issue #63 and pull request #64. | [REQ-WF-002](../specs/workflow-spec.md#req-wf-002) and [REQ-F01-174](../specs/workflow-spec.md#req-f01-174) cover the reading of old records. |
| REQ-F01-047 | Retire the first V1 migration | Retirement of the first change of Issue #71. No code has this behavior. | None. The case cannot occur again. |
| REQ-F01-048 | Exact V2 marker binding | The one epoch-2 change of Issue #71. Its marker and journal version are not in the writer. | [REQ-F01-071](../specs/workflow-spec.md#req-f01-071) |
| REQ-F01-049 | Distinct V2 Intent and Applied records | The V2 epoch records of Issue #71. The runtime now writes V3 records. | [REQ-F01-071](../specs/workflow-spec.md#req-f01-071) |
| REQ-F01-050 | Partial migration is permanently non-retryable | The partial state of the epoch-2 change of Issue #71. | [REQ-F01-071](../specs/workflow-spec.md#req-f01-071) forbids a second write after an unclear one. |
| REQ-F01-051 | Fresh Phase evidence before implementation | The receipt order of one epoch of Issue #71. | [REQ-WF-001](../specs/workflow-spec.md#req-wf-001), [REQ-F01-202](../specs/workflow-spec.md#req-f01-202) |
| REQ-F01-052 | Local Activation V2 implementation scope | The implementation scope of Issue #71. | [REQ-F01-043](../specs/workflow-spec.md#req-f01-043), [REQ-F01-044](../specs/workflow-spec.md#req-f01-044), [REQ-F01-045](../specs/workflow-spec.md#req-f01-045) |
| REQ-F01-053 | Synchronized artifacts and distributions | The list of changed files of Issue #71. | [REQ-DIST-001](../specs/distribution-spec.md#req-dist-001) covers the distributions. |
| REQ-F01-054 | Required focused and regression tests | The list of required tests of Issue #71. | None. The traceability matrix names the current tests. |
| REQ-F01-067 | Epoch-3 predecessor preservation | Preservation of the records before epoch 3 of Issue #71. | [REQ-F01-071](../specs/workflow-spec.md#req-f01-071) |
| REQ-F01-068 | Canonical Phase artifact impact | The artifact rows of one ADC of Issue #71. | [REQ-WF-001](../specs/workflow-spec.md#req-wf-001) |
| REQ-F01-069 | Frozen migration preflight | The checks and the marker of the epoch-3 change of Issue #71. | [REQ-F01-071](../specs/workflow-spec.md#req-f01-071) |
| REQ-F01-070 | Exact successor authorization | The checks and the marker of the epoch-3 change of Issue #71. | [REQ-F01-071](../specs/workflow-spec.md#req-f01-071) |
| REQ-F01-072 | Fresh Phase receipts before implementation | The receipt order of one epoch of Issue #71. | [REQ-WF-001](../specs/workflow-spec.md#req-wf-001), [REQ-F01-202](../specs/workflow-spec.md#req-f01-202) |
| REQ-F01-074 | Supersede the prior implementation PR | The replacement of pull request #74. | None. The work is complete. |
| REQ-F01-075 | Inherited Activation and delivery gates | The gates of Issue #71 after its epoch change. | [REQ-F01-015](../specs/workflow-spec.md#req-f01-015), [REQ-F01-043](../specs/workflow-spec.md#req-f01-043), [REQ-F01-044](../specs/workflow-spec.md#req-f01-044), [REQ-F01-045](../specs/workflow-spec.md#req-f01-045) |
| REQ-F01-090 | Preserve the current execution origin | Preservation of one ADC and of pull request #74. | None. The records are complete. |
| REQ-F01-091 | Exact verification-rework authority | The one phase rework of Issue #71 with pull request #75. | [REQ-F01-172](../specs/workflow-spec.md#req-f01-172) |
| REQ-F01-092 | Bounded bootstrap commits | A limit for fixed commits of Issue #71. | [REQ-F01-167](../specs/workflow-spec.md#req-f01-167) |
| REQ-F01-093 | Exact PR #75 subject | The one phase rework of Issue #71 with pull request #75. | [REQ-F01-172](../specs/workflow-spec.md#req-f01-172) |
| REQ-F01-094 | Fresh exact-head delivery evidence | The evidence of one HEAD of Issue #71. | [REQ-F01-172](../specs/workflow-spec.md#req-f01-172) |
| REQ-F01-095 | One-shot verification-to-requirements rework | The one phase rework of Issue #71 with pull request #75. | [REQ-F01-172](../specs/workflow-spec.md#req-f01-172) |
| REQ-F01-096 | Fresh Phase sequence before implementation | The phase order of one continuation of Issue #71. | [REQ-WF-001](../specs/workflow-spec.md#req-wf-001) |
| REQ-F01-097 | Separate delivery and Admin gates | The exclusions of one authorization of Issue #71. | [REQ-F01-014](../specs/workflow-spec.md#req-f01-014), [REQ-F01-015](../specs/workflow-spec.md#req-f01-015), [REQ-F01-045](../specs/workflow-spec.md#req-f01-045) |
| REQ-F01-098 | Preserve the pending rework operation | Preservation of fixed records of Issue #71. | None. The records are complete. |
| REQ-F01-099 | Bound the Recovery commit | A limit for fixed commits of Issue #71. | [REQ-F01-167](../specs/workflow-spec.md#req-f01-167) |
| REQ-F01-100 | Verify the successor Recovery authorization | The check of one fixed ADC chain of Issue #71. | [REQ-F01-165](../specs/workflow-spec.md#req-f01-165) |
| REQ-F01-101 | Continue the exact pending Intent once | The continuation of one fixed Intent of Issue #71. | [REQ-F01-172](../specs/workflow-spec.md#req-f01-172) stops for an open Intent. |
| REQ-F01-102 | Cover Recovery and no-retry behavior | The test list of one continuation of Issue #71. | [REQ-F01-173](../specs/workflow-spec.md#req-f01-173) has the current time limits. |
| REQ-F01-103 | Require exact-HEAD Recovery gates | The gates of one fixed HEAD of Issue #71. | [REQ-F01-167](../specs/workflow-spec.md#req-f01-167), [REQ-F01-172](../specs/workflow-spec.md#req-f01-172) |
| REQ-F01-104 | Resume the approved Phase sequence | The phase order of one continuation of Issue #71. | [REQ-WF-001](../specs/workflow-spec.md#req-wf-001) |
| REQ-F01-105 | Preserve separate delivery and Admin gates | The exclusions of one authorization of Issue #71. | [REQ-F01-014](../specs/workflow-spec.md#req-f01-014), [REQ-F01-015](../specs/workflow-spec.md#req-f01-015), [REQ-F01-045](../specs/workflow-spec.md#req-f01-045) |
| REQ-F01-106 | Preserve the existing phase journal | Preservation of fixed records of Issue #71. | None. The records are complete. |
| REQ-F01-107 | Bound Applied event and publication time | The time limit of one Applied record of Issue #71. | [REQ-F01-173](../specs/workflow-spec.md#req-f01-173) |
| REQ-F01-108 | Permit one timestamp-reader correction commit | A limit for fixed commits of Issue #71. | [REQ-F01-167](../specs/workflow-spec.md#req-f01-167) |
| REQ-F01-109 | Verify the timestamp-recovery ADC successor | The check of one fixed ADC chain of Issue #71. | [REQ-F01-165](../specs/workflow-spec.md#req-f01-165) |
| REQ-F01-110 | Test exact Applied reconciliation without writes | The test list of one continuation of Issue #71. | [REQ-F01-173](../specs/workflow-spec.md#req-f01-173) has the current time limits. |
| REQ-F01-111 | Gate the exact follow-up HEAD | The gates of one fixed HEAD of Issue #71. | [REQ-F01-167](../specs/workflow-spec.md#req-f01-167), [REQ-F01-172](../specs/workflow-spec.md#req-f01-172) |
| REQ-F01-112 | Resume Phase evidence after reconciliation | The phase order of one continuation of Issue #71. | [REQ-WF-001](../specs/workflow-spec.md#req-wf-001) |
| REQ-F01-113 | Preserve separate authorization boundaries | The exclusions of one authorization of Issue #71. | [REQ-F01-014](../specs/workflow-spec.md#req-f01-014), [REQ-F01-015](../specs/workflow-spec.md#req-f01-015), [REQ-F01-045](../specs/workflow-spec.md#req-f01-045) |
| REQ-F01-120 | Preserve the approved Issue #71 continuation subject | Preservation of fixed records of Issue #71. | None. The records are complete. |
| REQ-F01-121 | Verify the exact continuation ADC chain and marker | The check of one fixed ADC chain of Issue #71. | [REQ-F01-165](../specs/workflow-spec.md#req-f01-165) |
| REQ-F01-122 | Bound the continuation commit lineage | A limit for fixed commits of Issue #71. | [REQ-F01-167](../specs/workflow-spec.md#req-f01-167) |
| REQ-F01-123 | Test authorization, lineage, and no-write behavior | The test list of one continuation of Issue #71. | [REQ-F01-173](../specs/workflow-spec.md#req-f01-173) has the current time limits. |
| REQ-F01-124 | Gate and bind the exact pushed HEAD | The gates of one fixed HEAD of Issue #71. | [REQ-F01-167](../specs/workflow-spec.md#req-f01-167), [REQ-F01-172](../specs/workflow-spec.md#req-f01-172) |
| REQ-F01-125 | Reconcile before issuing Phase evidence | The phase order of one continuation of Issue #71. | [REQ-WF-001](../specs/workflow-spec.md#req-wf-001) |
| REQ-F01-126 | Declare exact Phase artifact paths | The path format in one ADC of Issue #71. | [REQ-WF-001](../specs/workflow-spec.md#req-wf-001) |
| REQ-F01-127 | Preserve operation boundaries | The exclusions of one authorization of Issue #71. | [REQ-F01-014](../specs/workflow-spec.md#req-f01-014), [REQ-F01-015](../specs/workflow-spec.md#req-f01-015), [REQ-F01-045](../specs/workflow-spec.md#req-f01-045) |
| REQ-F01-128 | Preserve the exact reader-continuation subject | Preservation of fixed records of Issue #71. | None. The records are complete. |
| REQ-F01-129 | Verify the exact approved ADC chain | The check of one fixed ADC chain of Issue #71. | [REQ-F01-165](../specs/workflow-spec.md#req-f01-165) |
| REQ-F01-130 | Bound the reader-continuation commit | A limit for fixed commits of Issue #71. | [REQ-F01-167](../specs/workflow-spec.md#req-f01-167) |
| REQ-F01-131 | Repair executable-source traceability | One correction of the traceability matrix. Its test file does not exist. | [REQ-DOC-010](../specs/documentation-tooling-spec.md#req-doc-010) |
| REQ-F01-132 | Gate the exact HEAD and resume Phase transitions | The gates of one fixed HEAD of Issue #71. | [REQ-F01-167](../specs/workflow-spec.md#req-f01-167), [REQ-F01-172](../specs/workflow-spec.md#req-f01-172) |
| REQ-F01-133 | Record the supported execution transition | The execution transition of Issue #71. | [REQ-WF-001](../specs/workflow-spec.md#req-wf-001) |
| REQ-F01-134 | Parse the approved Markdown predecessor digest | The predecessor format of one ADC of Issue #71. | [REQ-F01-165](../specs/workflow-spec.md#req-f01-165) |
| REQ-F01-135 | Preserve exact ADC chain and commit segments | The check of one fixed ADC chain of Issue #71. | [REQ-F01-165](../specs/workflow-spec.md#req-f01-165) |
| REQ-F01-136 | Gate the corrected reader before Phase continuation | The gates of one fixed HEAD of Issue #71. | [REQ-F01-167](../specs/workflow-spec.md#req-f01-167), [REQ-F01-172](../specs/workflow-spec.md#req-f01-172) |
| REQ-F01-137 | Preserve the predecessor ADC as immutable history | Preservation of fixed records of Issue #71. | None. The records are complete. |
| REQ-F01-138 | Verify approved history without reading historical markers | The check of the complete ADC history of Issue #71. The runtime no longer follows this chain. | [REQ-F01-165](../specs/workflow-spec.md#req-f01-165), [REQ-F01-166](../specs/workflow-spec.md#req-f01-166) |
| REQ-F01-139 | Gate approved-history continuation | The gates of one fixed HEAD of Issue #71. | [REQ-F01-167](../specs/workflow-spec.md#req-f01-167), [REQ-F01-172](../specs/workflow-spec.md#req-f01-172) |
| REQ-F01-140 | Verify immutable approved ADC history | The check of the complete ADC history of Issue #71. The runtime no longer follows this chain. | [REQ-F01-165](../specs/workflow-spec.md#req-f01-165), [REQ-F01-166](../specs/workflow-spec.md#req-f01-166) |
| REQ-F01-141 | Parse only the current ADC authorization | The check of the complete ADC history of Issue #71. The runtime no longer follows this chain. | [REQ-F01-165](../specs/workflow-spec.md#req-f01-165), [REQ-F01-166](../specs/workflow-spec.md#req-f01-166) |
| REQ-F01-142 | Preserve bounded continuation and delivery gates | The direct child commit of one continuation of Issue #71. | [REQ-F01-167](../specs/workflow-spec.md#req-f01-167) |
| REQ-F01-143 | Validate the combined current ADC authorization | The combined marker of Issue #71. It is not in the runtime. | [REQ-F01-178](../specs/workflow-spec.md#req-f01-178) |
| REQ-F01-144 | Validate completed historical Phase receipts | The reissue of fixed receipts of Issue #71. | [REQ-F01-202](../specs/workflow-spec.md#req-f01-202) |
| REQ-F01-145 | Reissue only completed predecessor receipts | The reissue of fixed receipts of Issue #71. | [REQ-F01-202](../specs/workflow-spec.md#req-f01-202) |
| REQ-F01-146 | Make Phase receipt reconciliation idempotent | The reissue of fixed receipts of Issue #71. | [REQ-F01-202](../specs/workflow-spec.md#req-f01-202) |
| REQ-F01-147 | Gate the bounded continuation and advance normally | The gates of one fixed HEAD of Issue #71. | [REQ-F01-167](../specs/workflow-spec.md#req-f01-167), [REQ-F01-172](../specs/workflow-spec.md#req-f01-172) |
| REQ-F01-149 | Bind the Issue #71 User Review plan | The User Review of Issue #71 with pull request #75. | [REQ-F01-015](../specs/workflow-spec.md#req-f01-015), [REQ-F01-175](../specs/workflow-spec.md#req-f01-175), [REQ-URR-001](../specs/runtime-spec.md#req-urr-001) |
| REQ-F01-150 | Preserve exact append-only User Review decisions | The User Review of Issue #71 with pull request #75. | [REQ-F01-015](../specs/workflow-spec.md#req-f01-015), [REQ-F01-175](../specs/workflow-spec.md#req-f01-175), [REQ-URR-001](../specs/runtime-spec.md#req-urr-001) |
| REQ-F01-151 | Start User Review and leave its decision pending | The User Review of Issue #71 with pull request #75. | [REQ-F01-015](../specs/workflow-spec.md#req-f01-015), [REQ-F01-175](../specs/workflow-spec.md#req-f01-175), [REQ-URR-001](../specs/runtime-spec.md#req-urr-001) |
| REQ-F01-152 | Enforce the authorization exclusions | The exclusions of one authorization of Issue #71. | [REQ-F01-014](../specs/workflow-spec.md#req-f01-014), [REQ-F01-015](../specs/workflow-spec.md#req-f01-015), [REQ-F01-045](../specs/workflow-spec.md#req-f01-045) |
| REQ-OAC-009 | Self-host bootstrap | The one bootstrap of Issue #81 with pull request #82. | [REQ-OAC-005](../specs/workflow-spec.md#req-oac-005), [REQ-OAC-007](../specs/workflow-spec.md#req-oac-007) |
| REQ-OAC-010 | Recovery after a recorded V5 decision | The one recovery of a recorded decision of Issue #81. | [REQ-OAC-008](../specs/workflow-spec.md#req-oac-008) |

<a id="retired-design-ids"></a>
<a id="retired-designs-by-id"></a>
## 2 Retired designs by ID

The designs with `F01` were in `docs/design/workflow-design.md`. The designs with `OAC` were in `docs/design/runtime-design.md`.

| Retired ID | Original title | Reason | Current rule |
|---|---|---|---|
| DES-F01-018 | Exact Phase evidence recovery | The design of REQ-F01-018. | None. Its requirement is retired. |
| DES-F01-039 | Single exact epoch authority | The design of REQ-F01-039. | [DES-F01-067](../design/workflow-design.md#des-f01-067) |
| DES-F01-040 | Separate append-only journal | The design of REQ-F01-040. | [DES-F01-067](../design/workflow-design.md#des-f01-067) |
| DES-F01-041 | One-shot migration state machine | The design of REQ-F01-041. | [DES-F01-067](../design/workflow-design.md#des-f01-067) |
| DES-F01-046 | Compatibility boundary | The design of REQ-F01-046. | [DES-F01-042](../design/workflow-design.md#des-f01-042) |
| DES-F01-047 | Retired first V1 migration | The design of REQ-F01-047. | None. Its requirement is retired. |
| DES-F01-048 | Exact V2 marker contents | The design of REQ-F01-048. | [DES-F01-067](../design/workflow-design.md#des-f01-067) |
| DES-F01-049 | V2 journal payload | The design of REQ-F01-049. | [DES-F01-067](../design/workflow-design.md#des-f01-067) |
| DES-F01-050 | Partial-state recovery | The design of REQ-F01-050. | [DES-F01-067](../design/workflow-design.md#des-f01-067) |
| DES-F01-051 | Phase re-entry before product work | The design of REQ-F01-051. | [DES-WF-001](../design/workflow-design.md#des-wf-001) |
| DES-F01-052 | Reuse existing Activation V2 machinery | The design of REQ-F01-052. | [DES-F01-043](../design/workflow-design.md#des-f01-043) |
| DES-F01-053 | Canonical artifact generation | The design of REQ-F01-053. | [DES-DIST-001](../design/distribution-design.md#des-dist-001) |
| DES-F01-054 | Failure-oriented verification | The design of REQ-F01-054. | None. Its requirement is retired. |
| DES-F01-090 | Successor ADC bootstrap and active Phase bridge | The design of REQ-F01-090 to REQ-F01-097. | [DES-F01-102](../design/workflow-design.md#des-f01-102), [DES-F01-106](../design/workflow-design.md#des-f01-106) |
| DES-F01-091 | Pending phase-rework continuation | The design of REQ-F01-098 to REQ-F01-106. | [DES-F01-102](../design/workflow-design.md#des-f01-102), [DES-F01-106](../design/workflow-design.md#des-f01-106) |
| DES-F01-092 | Applied timestamp reconciliation and Phase resumption | The design of REQ-F01-107 to REQ-F01-113. | [DES-F01-104](../design/workflow-design.md#des-f01-104) |
| DES-F01-093 | Exact continuation ADC reader and lineage | The design of REQ-F01-120 to REQ-F01-132. | [DES-F01-098](../design/workflow-design.md#des-f01-098) |
| DES-F01-094 | Execution transition readback record | The design of REQ-F01-133. | [DES-WF-001](../design/workflow-design.md#des-wf-001) |
| DES-F01-095 | Exact Markdown predecessor parsing and successor chain | The design of REQ-F01-134 to REQ-F01-136. | [DES-F01-098](../design/workflow-design.md#des-f01-098) |
| DES-F01-096 | Generic approved history reader and successor segment | The design of REQ-F01-137 to REQ-F01-142. | [DES-F01-098](../design/workflow-design.md#des-f01-098) |
| DES-OAC-007 | Self-host bootstrap gate | The design of REQ-OAC-009. | [DES-OAC-005](../design/workflow-design.md#des-oac-005) |
| DES-OAC-008 | V5 recovery after projection failure | The design of REQ-OAC-010. | [DES-OAC-006](../design/runtime-design.md#des-oac-006) |

<a id="retired-test-ids"></a>
<a id="retired-test-conditions-and-oracles-by-id"></a>
## 3 Retired test conditions and Oracles by ID

The conditions with `F01` and `OAC` were in `docs/testing/pases-lifecycle-tests.md`. The conditions with `RT` were in `docs/testing/runtime-tests.md`.

| Retired IDs | Original title | Reason | Current rule |
|---|---|---|---|
| TST-F01-018, ORA-F01-018 | Exact Phase evidence recovery | The test of REQ-F01-018. | None. Its requirement is retired. |
| TST-F01-039, ORA-F01-039 | Exact V2 authorization marker | The test of REQ-F01-039. | [TST-F01-071](../testing/pases-lifecycle-tests.md#tst-f01-071), [TST-RT-026](../testing/runtime-tests.md#tst-rt-026) |
| TST-F01-040, ORA-F01-040 | Append-only V2 journal and attachment | The test of REQ-F01-040. | [TST-F01-071](../testing/pases-lifecycle-tests.md#tst-f01-071), [TST-RT-026](../testing/runtime-tests.md#tst-rt-026) |
| TST-F01-041, ORA-F01-041 | One-shot V2 label transition | The test of REQ-F01-041. | [TST-F01-071](../testing/pases-lifecycle-tests.md#tst-f01-071), [TST-RT-026](../testing/runtime-tests.md#tst-rt-026) |
| TST-F01-046, ORA-F01-046 | Cross-Issue and V1 compatibility | The test of REQ-F01-046. | None. Its requirement is retired. |
| TST-F01-047, ORA-F01-047 | Retired predecessor V1 migration | The test of REQ-F01-047. | None. Its requirement is retired. |
| TST-F01-048, ORA-F01-048 | Marker identity and one-use enforcement | The test of REQ-F01-048. | [TST-F01-071](../testing/pases-lifecycle-tests.md#tst-f01-071), [TST-RT-026](../testing/runtime-tests.md#tst-rt-026) |
| TST-F01-049, ORA-F01-049 | V2 journal cross-link validation | The test of REQ-F01-049. | [TST-F01-071](../testing/pases-lifecycle-tests.md#tst-f01-071), [TST-RT-026](../testing/runtime-tests.md#tst-rt-026) |
| TST-F01-050, ORA-F01-050 | Interrupted migration recovery | The test of REQ-F01-050. | [TST-F01-071](../testing/pases-lifecycle-tests.md#tst-f01-071), [TST-RT-026](../testing/runtime-tests.md#tst-rt-026) |
| TST-F01-051, ORA-F01-051 | Fresh Phase sequence on the epoch | The test of REQ-F01-051. | [TST-WF-001](../testing/workflow-tests.md#tst-wf-001) |
| TST-F01-052, ORA-F01-052 | Activation V2 reuse and operation boundary | The test of REQ-F01-052. | [TST-F01-043](../testing/pases-lifecycle-tests.md#tst-f01-043) |
| TST-F01-053, ORA-F01-053 | Synchronized authored and generated artifacts | The test of REQ-F01-053. | None. The distribution tests cover the packages. |
| TST-F01-054, ORA-F01-054 | Blocked-path zero-write matrix | The test of REQ-F01-054. | None. Its requirement is retired. |
| TST-F01-067, ORA-F01-067 | Epoch-3 predecessor preservation | The test of REQ-F01-067. | [TST-F01-071](../testing/pases-lifecycle-tests.md#tst-f01-071), [TST-RT-026](../testing/runtime-tests.md#tst-rt-026) |
| TST-F01-068, ORA-F01-068 | Canonical successor artifact impact | The test of REQ-F01-068. | [TST-WF-001](../testing/workflow-tests.md#tst-wf-001) |
| TST-F01-069, ORA-F01-069 | Frozen migration preflight | The test of REQ-F01-069. | [TST-F01-071](../testing/pases-lifecycle-tests.md#tst-f01-071), [TST-RT-026](../testing/runtime-tests.md#tst-rt-026) |
| TST-F01-070, ORA-F01-070 | Typed epoch-3 authorization | The test of REQ-F01-070. | [TST-F01-071](../testing/pases-lifecycle-tests.md#tst-f01-071), [TST-RT-026](../testing/runtime-tests.md#tst-rt-026) |
| TST-F01-072, ORA-F01-072 | Fresh Phase evidence sequence | The test of REQ-F01-072. | [TST-F01-071](../testing/pases-lifecycle-tests.md#tst-f01-071), [TST-RT-026](../testing/runtime-tests.md#tst-rt-026) |
| TST-F01-074, ORA-F01-074 | PR #74 supersession ordering | The test of REQ-F01-074. | None. Its requirement is retired. |
| TST-F01-075, ORA-F01-075 | Separate Activation operation gates | The test of REQ-F01-075. | [TST-F01-043](../testing/pases-lifecycle-tests.md#tst-f01-043) |
| TST-F01-090, ORA-F01-090 | Successor ADC bootstrap and Phase rework | The test of REQ-F01-090 to REQ-F01-097. | [TST-F01-104](../testing/pases-lifecycle-tests.md#tst-f01-104) |
| TST-F01-091, ORA-F01-091 | Pending phase-rework Recovery | The test of REQ-F01-098 to REQ-F01-105. | [TST-F01-107](../testing/pases-lifecycle-tests.md#tst-f01-107) |
| TST-F01-092, ORA-F01-092 | Applied timestamp reconciliation | The test of REQ-F01-106 to REQ-F01-113. | [TST-F01-105](../testing/pases-lifecycle-tests.md#tst-f01-105) |
| TST-F01-093, ORA-F01-093 | Exact continuation ADC and commit lineage | The test of REQ-F01-120 to REQ-F01-132. | [TST-F01-098](../testing/pases-lifecycle-tests.md#tst-f01-098) |
| TST-F01-094, ORA-F01-094 | Execution-receipt reader continuation and transition record | The test of REQ-F01-133. | [TST-WF-001](../testing/workflow-tests.md#tst-wf-001) |
| TST-F01-095, ORA-F01-095 | Markdown predecessor reader and exact successor chain | The test of REQ-F01-134 to REQ-F01-136. | [TST-F01-098](../testing/pases-lifecycle-tests.md#tst-f01-098) |
| TST-F01-096, ORA-F01-096 | Approved history reader and bounded continuation | The test of REQ-F01-137 to REQ-F01-142. | [TST-F01-098](../testing/pases-lifecycle-tests.md#tst-f01-098) |
| TST-F01-097, ORA-F01-097 | Combined Phase continuation and pending User Review | The test of REQ-F01-143 to REQ-F01-147, REQ-F01-151, and REQ-F01-152. | [TST-F01-104](../testing/pases-lifecycle-tests.md#tst-f01-104) |
| TST-OAC-006, ORA-OAC-006 | User Review and PR_MERGE host separation | The separate host test of the User Review and the merge of Issue #81. Its requirement REQ-OAC-006 is current. | [TST-OAC-001](../testing/pases-lifecycle-tests.md#tst-oac-001), [TST-APR-003](../testing/runtime-tests.md#tst-apr-003) |
| TST-OAC-009, ORA-OAC-009 | Self-host bootstrap sequence | The test of REQ-OAC-009. | [TST-OAC-007](../testing/pases-lifecycle-tests.md#tst-oac-007) |
| TST-OAC-010, ORA-OAC-010 | Recovery after a recorded V5 decision | The test of REQ-OAC-010. | [TST-OAC-008](../testing/runtime-tests.md#tst-oac-008) |
| TST-RT-027, ORA-RT-027 | Issue #71 successor ADC Phase rework CLI | The test of REQ-F01-091. | [TST-F01-104](../testing/pases-lifecycle-tests.md#tst-f01-104) |
| TST-RT-028, ORA-RT-028 | Issue #71 pending rework Recovery CLI | The test of REQ-F01-100 and REQ-F01-101. | [TST-F01-107](../testing/pases-lifecycle-tests.md#tst-f01-107) |
| TST-RT-029, ORA-RT-029 | Issue #71 Applied timestamp reconciliation CLI | The test of REQ-F01-110. | [TST-F01-105](../testing/pases-lifecycle-tests.md#tst-f01-105) |

<a id="removed-sections-and-parts"></a>
<a id="removed-sections-without-an-id-and-removed-parts"></a>
## 4 Removed sections without an ID and removed parts

The sections in this table without an ID are gone. A section with an ID is still current, and only the named part is gone.

| Document | Section or ID | Removed text | Reason | Current rule |
|---|---|---|---|---|
| `docs/specs/runtime-spec.md` | Scope | The old runtime, two template commands, and the commit status list | The command line no longer has these commands | The same section |
| `docs/specs/runtime-spec.md` | REQ-RT-003 | `start-feature-branch`, its hook, and its cleanup | The command line no longer has these commands | The same section describes `work branch`. |
| `docs/specs/runtime-spec.md` | REQ-RT-004 | `resolve-implementation-base` | The command line no longer has these commands | The same section describes `work base`. |
| `docs/specs/runtime-spec.md` | REQ-RT-005 | `prepare-implementation`, `.agent-state/`, the isolated mode, and the history of Issue #63 | The command line no longer has these commands | The same section describes `work bind` and `work recover`. |
| `docs/specs/runtime-spec.md` | REQ-RT-006 | `ensure-review-pr` with its push and its `phase:review` label | The command line no longer has these commands | The same section describes `pr ensure`. |
| `docs/specs/runtime-spec.md` | REQ-RT-007 | The local mirror, the structure check, and the pointer block in the Issue body | The command line no longer has these commands | The same section describes the `adc` commands. |
| `docs/specs/runtime-spec.md` | REQ-RT-008 | Self-review V2, QA records, `delivery-check`, and the routes of Issue #63 | The command line no longer has these commands | The same section |
| `docs/specs/runtime-spec.md` | REQ-RT-009 to REQ-RT-013 | Hooks, versions, milestones, components, and `.agent-state/` | The runtime checks only the type of these profile fields | The same section |
| `docs/specs/runtime-spec.md`, `docs/design/runtime-design.md` | Gate selection and Bootstrap compatibility; Migration gate policy | The Bootstrap steps of Issues #26 to #32 | These Issues are closed | The same section has a short compatibility text. |
| `docs/specs/runtime-spec.md` | Runtime Ruleset management | The automatic Phase change, pull request #64, and V3 as the standard path | Ordinary Issues use V4 decisions, and the publication does not change the Phase | The same section |
| `docs/specs/runtime-spec.md` | Verification rework and ordinary merge commands | The routes of Issues #57 and #63 | These Issues are closed | The same section |
| `docs/specs/runtime-spec.md` | Owner authorization commands | The bootstrap push and the one recovery of Issue #81 | The Issue is closed | The same section has a short compatibility text. |
| `docs/specs/runtime-spec.md` | Artifact roles of documentation paths | The adoption steps of Issue #63 and the epoch-2 records of Issue #71 | Completed work | [REQ-F01-071](../specs/workflow-spec.md#req-f01-071). The path roles stay in the same section. |
| `docs/specs/runtime-spec.md` | Execution epoch reset; Phase rework after a successor ADC | The limit to Issue #71 and the history of epochs 2 and 3 | The runtime does not read the Issue number | [REQ-F01-071](../specs/workflow-spec.md#req-f01-071), [REQ-F01-172](../specs/workflow-spec.md#req-f01-172) |
| `docs/specs/runtime-spec.md` | Main integration and effective-base evidence | Fixed path counts | The marker of the ADC has the count | The same section |
| `docs/specs/runtime-spec.md` | Shared GitHub and Git object reads | The background and the earlier state of Issue #88 | Diary of completed work | The same section |
| `docs/design/runtime-design.md` | Requirements traceability | 18 rows for modules that do not exist | The modules were removed | The same section |
| `docs/design/runtime-design.md` | DES-RT-001 to DES-RT-006 | Removed modules, hooks, milestones, and the continuation of Issue #63 | The modules were removed | The same section |
| `docs/design/runtime-design.md` | DES-F01-007 | The fixed base and head of the migration pull requests | The migration is complete | None. The case cannot occur again. |
| `docs/design/runtime-design.md` | Alternatives considered | Alternatives for a removed module and for hooks | The modules were removed | The same section |
| `docs/design/runtime-design.md` | DES-OAC-003, DES-OAC-006 | The routes of Issues #57 and #63 | These Issues are closed | The same section |
| `docs/design/runtime-design.md` | DES-F01-128, DES-F01-129 | Fixed path counts and ADC numbers | The marker of the ADC has the count | The same section |
| `docs/design/runtime-design.md` | DES-F01-130 | The sentence that names Issue #86 | Diary of completed work | The same section |
| `docs/design/runtime-design.md` | DES-F01-133 | The choice of an earlier evidence commit | The runtime accepts only the current HEAD | The same section |
| `docs/design/runtime-design.md` | DES-PERF-001 to DES-PERF-003, DES-PERF-005 to DES-PERF-007, DES-PERF-010 | The earlier state and the names of Issues #85 and #86 | Diary of completed work | The same section |
| `docs/design/runtime-design.md` | DES-AID-003, DES-AID-004, DES-RUN-001 to DES-RUN-003 | The state before the work, and notes about other work | Diary of completed work | The same section |
| `docs/specs/workflow-spec.md`, `docs/design/workflow-design.md`, `docs/testing/pases-lifecycle-tests.md`, `docs/testing/runtime-tests.md` | Document status | Progress notes, comment IDs, and commit IDs of Issue #63 and pull request #64 | Diary of completed work | None. They were never rules. |
| `docs/specs/workflow-spec.md` | Scope | The note about the earlier product name | History of the name | None. It was never a rule. |
| `docs/specs/workflow-spec.md` | REQ-WF-002 | The steps of the execution adoption for Issue #63 | The Issue is closed, and the command stops for a closed Issue | The same section has a short compatibility text. |
| `docs/specs/workflow-spec.md` | REQ-WF-005 | Two layers of self-review, QA records, `untested` checklist items, and Final Verification | The runtime no longer has them | The same section |
| `docs/specs/workflow-spec.md` | REQ-WF-008 | The sentence about local hooks | The runtime does not run profile hooks | [REQ-WF-006](../specs/workflow-spec.md#req-wf-006) |
| `docs/specs/workflow-spec.md`, `docs/design/workflow-design.md` | Bootstrap gates | The steps and evidence of Issues #26 to #32 | These Issues are closed | The same section has a short compatibility text. |
| `docs/specs/workflow-spec.md` | REQ-WF-009 | Fixed IDs of Issue #63, and the V3 decision as the standard path | Ordinary Issues use V4 decisions | [REQ-OAC-004](../specs/workflow-spec.md#req-oac-004) |
| `docs/specs/workflow-spec.md` | REQ-WF-010 | The evidence publication, label migration, and typed approval of parent Issue #26 | The Issue is closed | The same section has the rules for the reader. |
| `docs/specs/workflow-spec.md` | REQ-F01-013 | The order of Issue #63 and pull request #64, and checks of a removed module | Completed work of one Issue | The same section |
| `docs/specs/workflow-spec.md` | REQ-F01-015 | The Phase records of Issue #63, and an automatic Phase change after publication | The publication does not change the Phase | The same section |
| `docs/specs/workflow-spec.md` | REQ-F01-032 | The note about the old writer for Issue #63 | No command reaches this writer | The same section |
| `docs/specs/workflow-spec.md` | REQ-F01-038, REQ-F01-042, REQ-F01-045, REQ-F01-071, REQ-F01-073 | Steps and identities of epoch 2 and epoch 3 of Issue #71 | The runtime does not read the Issue number | The same section |
| `docs/specs/workflow-spec.md` | REQ-F01-148, REQ-F01-172, REQ-F01-173 | The limit to Issue #71 | The runtime does not read the Issue number | The same section |
| `docs/specs/workflow-spec.md` | REQ-F01-175, REQ-F01-178 | `phase_edges`, the start HEAD, and the path rules of a continuation marker | Nothing reads these fields | [REQ-F01-181](../specs/workflow-spec.md#req-f01-181), [REQ-F01-198](../specs/workflow-spec.md#req-f01-198) |
| `docs/specs/workflow-spec.md` | REQ-F01-189, REQ-F01-198, REQ-F01-199 | Fixed path counts and ADC numbers | The marker of the ADC has the count | The same section |
| `docs/specs/workflow-spec.md` | REQ-F79-006 | One sentence about Issues #57 and #63 | Completed work | [DES-E2E-001](../design/workflow-design.md#des-e2e-001) |
| `docs/specs/workflow-spec.md` | REQ-OAC-006, REQ-OAC-007 | The host test and the fixed V4 to V5 change of Issue #81 | The Issue is closed | The same section |
| `docs/design/workflow-design.md` | DES-WF-002, DES-WF-004 | QA, Final Verification, and the check of the contract layout | The runtime no longer has them | The same section |
| `docs/design/workflow-design.md` | DES-WF-003 | The adoption steps of Issue #63, and a second copy of three paragraphs | Completed work and a duplicate | The same section |
| `docs/design/workflow-design.md` | DES-WF-006 | The publication steps of parent Issue #26 and of Activation V1 | The Issue is closed | The same section |
| `docs/design/workflow-design.md` | DES-F01-013, DES-F01-015, DES-F01-031, DES-F01-038, DES-F01-042, DES-F01-067 | Steps for Issues #63 and #71 | The runtime does not read the Issue number | The same section |
| `docs/design/workflow-design.md` | DES-F01-106, DES-F01-107 | The continuation fields that nothing reads | Nothing reads these fields | [DES-F01-110](../design/workflow-design.md#des-f01-110) |
| `docs/design/workflow-design.md` | DES-F79-006 | One sentence about Issues #57 and #63 | Completed work | [DES-E2E-001](../design/workflow-design.md#des-e2e-001) |
| `docs/design/workflow-design.md` | Owner authorization in standard hosts | The bootstrap push, the order, and the recovery of Issue #81, with two complete subsections | The Issue is closed | [REQ-OAC-008](../specs/workflow-spec.md#req-oac-008) |
| `docs/testing/pases-lifecycle-tests.md` | TST-F01-002, TST-F01-013, TST-F01-016, TST-F01-017 | The setup, adoption, and deferred close of Issue #63 | Completed work of one Issue | The same section |
| `docs/testing/pases-lifecycle-tests.md` | TST-F01-015 | The automatic Phase change after publication | The publication does not change the Phase | The same section |
| `docs/testing/pases-lifecycle-tests.md` | TST-F01-009, TST-F01-014 | Admin commands for every repository | The commands accept only the Activation of this repository | The same section |
| `docs/testing/pases-lifecycle-tests.md` | TST-UR-003, TST-UR-005, TST-UR-006, TST-UR-007, TST-UR-008 | History of Issues #63 and #79 | Completed work | The same section |
| `docs/testing/pases-lifecycle-tests.md` | TST-F01-031, TST-F01-038, TST-F01-042 to TST-F01-045, TST-F01-071, TST-F01-073, TST-F01-098, TST-F01-099, TST-F01-102, TST-F01-104 to TST-F01-111 | Issue numbers, comment IDs, and steps of Issue #71 | The runtime does not read the Issue number | The same section |
| `docs/testing/pases-lifecycle-tests.md` | TST-F01-123, TST-F01-129, TST-F01-130, TST-F01-131 | Fixed path counts and comment IDs | The marker of the ADC has the count | The same section |
| `docs/testing/pases-lifecycle-tests.md` | TST-OAC-001, TST-OAC-007, ORA-F79-006 | The ownership notes and the steps of Issue #81 | Completed work | The same section |
| `docs/testing/runtime-tests.md` | TST-RT-017, TST-RT-018, TST-RT-019 | The V3 chat approval as the current path, and the example of pull request #64 | Ordinary Issues use V4 decisions | The same section |
| `docs/testing/runtime-tests.md` | TST-RT-020, TST-RT-021 | The detailed adoption steps of Issue #63 | The Issue is closed, and the command stops for a closed Issue | The same section has a short compatibility text. |
| `docs/testing/runtime-tests.md` | TST-RT-025, TST-RT-026, TST-RT-030, TST-RT-031 | Fixtures and steps of Issues #63 and #71 | The runtime does not read the Issue number | The same section |
| `docs/testing/runtime-tests.md` | ORA-RT-032 | Two paragraphs copied from another Oracle | Wrong copy | [ORA-RT-033](../testing/runtime-tests.md#ora-rt-033) |
| `docs/testing/runtime-tests.md` | TST-RT-005, TST-RT-011 | Workflow hooks | The runtime does not run profile hooks | [REQ-WF-006](../specs/workflow-spec.md#req-wf-006) |
| `docs/testing/runtime-tests.md` | V5 recovery runtime coverage | The complete section | It described the completed recovery of Issue #81 | [TST-OAC-008](../testing/runtime-tests.md#tst-oac-008) |
| `docs/testing/runtime-tests.md` | TST-PERF-005, TST-PERF-012 | The numbers of Issues #86 and #98 | Completed work | The same section |
| `docs/testing/workflow-tests.md` | TST-WF-001, TST-WF-002 | Steps and results that differ from the runtime | The tests check another result | The same section |
| `docs/testing/workflow-tests.md` | ORA-F01-202 | Two paragraphs about scope records | Duplicate | [ORA-F01-204](../testing/runtime-tests.md#ora-f01-204) |
