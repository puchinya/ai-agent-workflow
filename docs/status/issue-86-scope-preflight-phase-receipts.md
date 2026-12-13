# Issue 86 status

- Governing ADC: approved comment [#7663023396](https://github.com/puchinya/ai-agent-workflow/issues/86#issuecomment-7663023396), SHA-256 `7b2ecab7e0e7ab530ef1ef617dea721c4c241aa36380ac63dd33ed933f2d3a7c`.
- The ADC separates immutable requirements and bounded path families from append-only implementation-scope records. It preserves the historical `16-skills-package` gate identifier and requires the canonical seventeen-skill distribution.
- The Issue remains open at `phase:execution`. The approved ADC is bound to branch `feature/issue-86-scope-preflight-phase-receipts`, whose candidate source HEAD is `b3c95d1b75a2cb5caaece5f6f60ac3be84c8f12d`.
- Existing comments [#7663121090](https://github.com/puchinya/ai-agent-workflow/issues/86#issuecomment-7663121090) and [#7663140819](https://github.com/puchinya/ai-agent-workflow/issues/86#issuecomment-7663140819) are immutable V1 receipts at the candidate source HEAD. They establish only the requirements-to-specification and specification-to-design edges; the completed current-ADC receipt chain still needs to be reissued with the current Binding and affected scope-record digests.

<!-- contents:start -->
**Contents**
- [1 Implementation progress](#1-implementation-progress)
- [2 Verification evidence](#2-verification-evidence)
- [3 Remaining gates](#3-remaining-gates)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
<!-- heading-map:end -->


<a id="implementation-progress"></a>
## 1 Implementation progress

- Candidate preflight now validates explicit path-family boundaries, protected exclusions, exact initial edits, implementation module mappings, and the legacy exact-path behavior.
- Scope-record prepare/finalize/verify and V3 Phase Decision support are implemented in the current worktree. Initial exact-ADC files are being reviewed and verified before commit.
- `phase_restart.py` and `adapters/antigravity/README.md` require plan-before-edit scope records because they are within approved path families but are not initial Exact changes paths. The runtime design and traceability module map will include `phase_restart.py` after its scope record is finalized.
- The append-only partial V1 receipts will remain unchanged. No Phase label write is part of receipt re-establishment.

<a id="verification-evidence"></a>
## 2 Verification evidence

- ADC intake: 87 tests passed.
- P-ASES CLI: 64 tests passed.
- Issue phase: 52 tests passed; Phase restart: 45 tests passed; owner authorization: 56 tests passed.
- Python AST parsing: 8 changed Python files passed. `git diff --check`: passed.
- Documentation validation: VALID; documentation format check: CLEAN.
- Distribution generation and validation and the full contracted test profile remain to be run against the completed implementation.
- External CI, host IDE validation, consumer E2E, and activation are NOT RUN.

<a id="remaining-gates"></a>
## 3 Remaining gates

- Commit and push the exact initial ADC paths, then rerun the candidate preflight on the clean committed tree.
- Append and finalize the two-entry implementation-scope record before changing `runtime/p_ases/phase_restart.py` or `adapters/antigravity/README.md`.
- Run `issue phase-reissue 86` only after the full issue branch is synchronized; verify that it appends the missing V3 receipts and leaves Issue labels unchanged.
- Generate `dist/**` only through `python tools/build_dist.py`; run the complete contracted local tests, documentation checks, generated-distribution check, and independent validators, and report any failing or NOT RUN gates.
- No PR merge, Issue close, release, tag push, consumer activation, or manual Phase label update is authorized by this ADC.
