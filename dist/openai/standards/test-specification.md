# Test specification standard

A test specification owns test conditions, procedures, inputs, expected results, independent Oracles, and the evidence source that can demonstrate each result. It is not a second normative specification.

## Stable identifiers

- TST-AREA-NNN identifies a reproducible test condition and procedure.
- ORA-AREA-NNN identifies an expected result derived from an approved requirement, independently of the implementation being tested.
- Each test/Oracle pair links to one or more REQ and DES owners and to an executable evidence source.

## Test case fields

Record setup, action, expected result, failure boundaries, and evidence source. Manual or host-specific procedures state the environment and remain unverified until executed there. Tests that do not apply to a requirement state a technical reason and an alternative acceptance condition.

The traceability matrix in docs/testing/traceability.md provides a complete path REQ to DES to ORA/Test to Evidence. Do not describe an implementation detail as an Oracle.

A repository can name the test functions of each test item in `docs/testing/test-map.json`. When the file exists, each new test item is `mapped` with its functions or `manual` with a reason. Only items that are older than the file can be `migrating`.

For P-ASES phase evidence, commit test and Oracle artifacts before entering `ready`. The ready receipt verifies that every linked canonical document and anchor exists in the same branch commit, matches the approved ADC artifact path or explicit unchanged decision, and names an existing executable test source. That source may be a failing scaffold awaiting implementation: `ready` binds its path and bytes but does not claim a passing test result. Execution may implement or extend the source; Verification establishes the outcome. If the source file does not yet exist in the branch commit, `ready` remains blocked. Earlier specification and design receipts bind only the artifacts complete at their respective stages; later receipts must preserve their hashes and validate the predecessor chain.

## Related resources

Use the [test specification template](../templates/test-spec-template.md), [product specification standard](product-specification.md), and [technical design standard](technical-design.md).
