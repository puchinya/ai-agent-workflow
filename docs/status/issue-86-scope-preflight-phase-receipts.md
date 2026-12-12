# Issue 86 status

- Governing ADC SHA-256: `92992776e8cb94e15ee30cebe0cf4e0acaafa6d80aea76e60cb92a880e4ccbe2`, superseding approved ADC `4359af7254a781b97a13d88fb20fd7d2c3c78d53c91b534d01b41e2c74ae2f04`.
- The successor Owner Decision is comment #7652613945 and the approved ADC is comment #7652620173. Its exact bytes were read back as approved.
- Work remains on the dedicated Issue #86 branch and preserves the original base, branch, worktree, and initial HEAD. The new ADC generation is appended to the binding history.
- Current implementation adds exact-byte candidate scope preflight, approved edit/read-only path auditing at Verification, `phase:verification`, and Readiness, and append-only predecessor receipt re-establishment for the current ADC generation.
- Receipt re-establishment preserves Issue labels and historical comments. It requires a verified earlier complete receipt chain and resumes only an exact current-generation prefix.

<!-- contents:start -->
**Contents**
- [1 Verification evidence](#1-verification-evidence)
- [2 Remaining gates](#2-remaining-gates)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
<!-- heading-map:end -->


<a id="verification-evidence"></a>
## 1 Verification evidence

- The approved candidate preflight for SHA `92992776e8cb94e15ee30cebe0cf4e0acaafa6d80aea76e60cb92a880e4ccbe2` passed at source HEAD `5a836d47b2a892ac7f0bc13390f7d78905a9f3f5`; report SHA-256 `9891b807819ee1dc071c92714da09a9a7eca39e413193502b57aca4a288b880f`; zero writes.
- Focused tests pass: ADC intake (82), Issue phase evidence (49), P-ASES CLI (64), Verification CLI (6), and the updated owner-authorization plan fixture (1).
- The preflight path parser recognizes `tools/` and the exact root files `README.md` and `README.ja.md`; unknown roots and root files still fail closed. ADC intake tests cover both outcomes. This does not grant edit permission for any unclassified path.
- Documentation validation: VALID with no errors; documentation format check: CLEAN; `git diff --check`: PASS.
- `python tools/build_dist.py` generated 305 files across the three independent host packages; `python tools/build_dist.py --check` passed.
- Distribution tests: 12 tests, 1 failure and 1 error with sandbox escalation. `tools/validate_dist.py` still pins 16 skills and rejects the newly approved `adc preflight` CLI examples.
- Parent acceptance tests: 4 tests, 1 failure because `tools/validate_parent_acceptance.py` still pins 16 skills.
- The earlier full profile ran 950 tests with 2 failures and 5 errors before the distribution integration changes. It is not a verification result for the current source. The focused distribution and parent acceptance runs above identify the remaining path gaps.
- `issue phase-reissue` is BLOCKED before writing because local Git HEAD does not match the Issue branch commit on GitHub. No comments or labels were written by that attempt.
- No changes were made to `tools/validate_dist.py` or `tools/validate_parent_acceptance.py`; neither path is in the approved successor ADC.
- External CI, host IDE validation, consumer E2E, and activation are NOT RUN.

<a id="remaining-gates"></a>
## 2 Remaining gates

- A successor ADC is required before changing `tools/validate_dist.py` and `tools/validate_parent_acceptance.py`; these are the remaining validator blockers for the 17-skill package and the new CLI examples.
- To keep current package instructions consistent after adding `self-review`, the successor ADC should also cover `README.md`, `README.ja.md`, `adapters/openai/README.md`, `adapters/claude/README.md`, `docs/design/distribution-design.md`, and `docs/testing/distribution-tests.md`. Historical Issue #63/parent evidence and the stable `16-skills-package` gate identifier remain unchanged.
- After all contracted validators and tests pass, synchronize the Issue branch with its exact local HEAD, rerun the current-worktree audit, and retry `issue phase-reissue`.
- Distribution validation and parent acceptance remain BLOCKED by the two unapproved validator paths. Do not claim the full profile as passing.
- External CI, host IDE validation, consumer E2E, and activation are NOT RUN.
- No PR merge, Issue close, release, tag push, consumer activation, or Phase label change is authorized by this ADC.
