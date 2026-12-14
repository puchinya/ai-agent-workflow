# Issue 86 status

**Snapshot subject:** commit `c914167f19c51ffa393f51c0daed8c1cab9438ae`, tree `9b2f43643817bd9f2c8dd297cf036b0cc86a05e3`. Results below are bound to that exact subject; they do not claim current status for descendant commits.

<!-- contents:start -->
**Contents**
- [1 Approved scope and records](#1-approved-scope-and-records)
- [2 Implementation](#2-implementation)
- [3 Verification evidence](#3-verification-evidence)
- [4 Final delivery sequence](#4-final-delivery-sequence)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
<!-- heading-map:end -->


<a id="approved-scope-and-records"></a>
## 1 Approved scope and records

- Governing ADC: approved comment [#7663023396](https://github.com/puchinya/ai-agent-workflow/issues/86#issuecomment-7663023396), SHA-256 `7b2ecab7e0e7ab530ef1ef617dea721c4c241aa36380ac63dd33ed933f2d3a7c`.
- The ADC separates immutable requirements and bounded path families from append-only implementation-scope records. It preserves the historical `16-skills-package` gate identifier and requires the canonical seventeen-skill distribution.
- Candidate preflight passed with zero writes at source HEAD `44769b499843d28d3b8629aed68524b8958c975e`; report SHA-256 `f7c47d9a1ba822b2ce0ddc29c3aa6eee68156c902585ce03429b14f0e324fe67`.
- The two later paths were planned in comment [#7664377450](https://github.com/puchinya/ai-agent-workflow/issues/86#issuecomment-7664377450) and finalized in [#7664422559](https://github.com/puchinya/ai-agent-workflow/issues/86#issuecomment-7664422559). The Applied record binds evidence HEAD `9f746c761fe0527eb2727be67856337fa8066fda` and scope-chain SHA-256 `59e42e25fe1b47d071e3c2c9a8c9d133779c09619752cf5e034b5633b981632e`.
- Earlier V1 Phase comments [#7663121090](https://github.com/puchinya/ai-agent-workflow/issues/86#issuecomment-7663121090) and [#7663140819](https://github.com/puchinya/ai-agent-workflow/issues/86#issuecomment-7663140819) remain unchanged. They cover only requirements-to-specification and specification-to-design at the original candidate HEAD.
- PR #87 is the single delivery carrier. The live PR is open, non-draft, targets `main`, and its body contains `Closes #86`; the live Issue remains at `phase:execution` until its exact-HEAD gates complete.

<a id="implementation"></a>
## 2 Implementation

- Addressed the current Issue #86 review findings: scope journal readers verify the current owner/publisher identity, ignore verified outsiders before parsing, and compare immutable same-Issue bodies across every direct/list/direct observation. Writers check current authenticated publishing permission before posting.
- Current-worktree audit and Phase artifact collection use the effective REQ/artifact/classification map formed from the approved ADC plus all completed V1/V2 scope entries. New core entries are resolved at the exact evidence commit and rejected before the Applied write if links are missing or ambiguous. Read-only entries participate in traceability and Phase artifacts; immutable V1 history keeps its original structural validation and contributes paths to later exact maps.
- Scope history requires continuous basis/evidence ancestry from the immutable Binding start and rejects completed evidence outside the exact current audit HEAD. Per-commit Phase filtering uses the same ancestry rule.
- V3 Phase Decisions bind the current ADC, Binding, source commit, and relevant per-edge scope digest. Phase restart accepts nullable V3 generation identity and validates post-restart V3 records against the exact Applied generation and historical comment cutoff.
- Canonical distribution and package documentation describe seventeen skills for OpenAI, Claude Code, and Antigravity. The restart-binding test source is linked from the REQ-F01-202 traceability row and covered by V2 scope plan [#7677441605](https://github.com/puchinya/ai-agent-workflow/issues/86#issuecomment-7677441605), whose exact evidence commit is `9b77c3d909333af3061c8ffd09702a13d4879917`. Basis validation includes planned links already present there while allowing the planned edit blob to be absent; evidence validation requires the complete mapping and actual file.
- Scope-plan finalization uses the exact current HEAD as its evidence commit and requires the full basis-to-HEAD diff to equal planned edit entries. The unlisted historical `--evidence-head` selector was removed to match the approved ADC command surface; this correction is included in snapshot commit `c914167f19c51ffa393f51c0daed8c1cab9438ae`.

<a id="verification-evidence"></a>
## 3 Verification evidence

- Exact frozen Verification Plan command: `/Library/Frameworks/Python.framework/Versions/3.13/bin/python3 -m unittest discover -s tests` — 986 tests, PASS (95.245s); log SHA-256 `75cb10c61df2383d9643a5496d64ada1ae53f4f62c26123199359467deea40e7`.
- Corrective source-tree profile: `rtk proxy env PYTHONPATH=runtime:tests python3 -m unittest discover -s tests` — 986 tests, PASS (95.664s); log SHA-256 `060f403937bace9437465f5120b136af76beef6950c09e8efc7ec30128df2bd8`.
- Focused scope-record and CLI suites: `test_adc_intake` + `test_p_ases_cli` — 169 tests, PASS (10.234s).
- `python tools/build_dist.py` generated 308 files across the three packages; `python tools/build_dist.py --check`: PASS. Independent distribution validation: PASS for OpenAI, Claude Code, and Antigravity.
- Parent `16-skills-package` acceptance validator: PASS. `python -m p_ases docs validate --root .`: VALID. `compileall -q runtime tests tools` with a temporary cache directory: PASS. `git diff --check`: PASS.
- PRBinding: generation 4, digest `f9f55db13e930dd7c19963dfabbaf6b58b9e02f6abd4718271d66fa70d065c9f`.
- Scope-record verification: PASS; chain SHA-256 `9c6d4fc162b8d468cf962c73a4d93d43dba095d8745dc824361ea24a9b71d5c9`; plan comments `7664377450`, `7677441605`; applied comments `7664422559`, `7678358781`; zero writes.
- Current-worktree ADC preflight: PASS at `c914167f19c51ffa393f51c0daed8c1cab9438ae`, zero outside paths, zero writes; report SHA-256 `1c1ca46be97c21424ecfd448c06fd237d7f8b2662f659b7ec78db3bea7d74167`.
- V3 Phase reissue: completed at the snapshot subject; receipts `7680142835`, `7680164762`, and `7680186727` were read back. Issue #86 remained at `phase:execution`.
- Exact-HEAD GitHub CI run `49160402970`: all five jobs succeeded (Ubuntu Python 3.10/3.14, Windows Python 3.14, macOS Python 3.14, and pull-request metadata).
- Verification final, Acceptance, Self-Audit, a fresh Independent Review, Readiness, and User Review had not completed for this snapshot. The c914 Independent Review returned CONCERNS with one B finding about the snapshot wording above; this revision resolves that wording. These gates must be rerun or completed against the eventual final HEAD.

<a id="final-delivery-sequence"></a>
## 4 Final delivery sequence

- Plan #7677441605 is finalized at evidence commit `9b77c3d909333af3061c8ffd09702a13d4879917`; its scope record remains immutable.
- This snapshot records the post-correction c914 results listed above. Any later commit changes the exact subject: refresh PRBinding, verify the scope chain/current-worktree audit, reissue current-HEAD V3 Phase receipts, and complete the exact-subject Verification, Acceptance, Self-Audit, fresh Independent Review, Readiness, and User Review gates.
- PR #87 stays open for User Review. This ADC does not authorize merge, Issue close, release/tag, parent activation, or manual Phase-label changes.
