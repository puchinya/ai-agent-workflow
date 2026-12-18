# Issue #85 Owner Exception and Recovery 状況

- 状態: execution。実装を保存済み。旧ADCのscope検査と後継ADC事前検査に制約が残る。
- Issue: https://github.com/puchinya/ai-agent-workflow/issues/85
- 承認済みADC comment: 7639717434
- ADC SHA-256: a1f47877adcdfd462db942bd5dea879564b5b523d915bb27d6102debb1c07dbc
- Predecessor ADC: comment 7637243491、SHA-256 7ee5b8e5ad9aa9217aac9377ff6f497dab332f4b733ead363f8502a0eadd74fc
- ADC_SUPERSEDE decision: comment 7639707161、plan SHA-256 a4716b93623f92abcf78556c4370735f98a6a692681a17e7f50de1b7d97ad77a
- 現行Binding: SHA-256 f0281f4de23e0e11d331ed14cd95e6db52a3e72838405dd632168d34d3592787
- scope/Phase改善Issue: [#86](https://github.com/puchinya/ai-agent-workflow/issues/86)
- Gate Selection: comment 7594292719、policy p-ases-v1
- 作業branch: feature/issue-85-owner-exception-recovery
- base: main@7dd50071907600a6c62f941bed2ef8ddbca83736
- worktree: /Users/nabeshimamasataka/.codex/worktrees/issue-85-owner-exception/ai-agent-workflow
- read-only診断の実装commit: e378122b5ba4cf42f300792da6b6649e844d79c6（remote branchへpush済み）

<!-- contents:start -->
**Contents**
- [1 Phase receipts](#1-phase-receipts)
- [2 設計状態](#2-設計状態)
- [3 Verification evidence](#3-verification-evidence)
- [4 別途認可が必要なシナリオ](#4-別途認可が必要なシナリオ)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
<!-- heading-map:end -->


## 1 Phase receipts

| 遷移 | receipt | commit |
|---|---:|---|
| requirements → specification | 7594372813 | ae83412f3f6c28ddad93719eede2351bc9a16dd5 |
| specification → design | 7594762330 | e8fe0e4744debd71e430def94a29fe56c21114ca |

#86 の汎用 phase-reissue により #7848360108 / #7848392504 を再発行した。design→ready の証跡 #7848447506 を使用し、Issue は ready を経て execution に遷移した。従来の Phase receipt は保持する。

## 2 設計状態

仕様では例外継続・例外完了・通常Recovery・通常Retryを別操作として定義し、診断の読取専用性、破損pointerの認可済みappend-only修復、mergeとcloseの分離、通常品質PASSとの分離を定めた。設計では既存Owner Decision V4、Intent/Applied journal、ADC pointer reader、effective-base chainを担当境界として指定した。

独立Oracle、traceability、work-execution/delivery-control Skill、テストソース対応はcanonical文書に存在する。`recovery diagnose ISSUE [--pr PR]`は通常validatorが失敗してもIssue、ADC、ExecutionBinding、PRBinding、PR、active epoch、Verification、Acceptance、Independent Review、Readinessを個別に報告する。診断は`quality_status=NOT_RUN`、`mutation=NONE`を返す。例外継続・完了は既存V4決定、型付きIntent/Applied、ローカル排他ロック、明示的な品質状態を使う。merge policy判定とIssue close writerは`delivery.py`が所有する。

`ADC_POINTER_REPAIR`は完全なIssue comment観測、最後の検証済みapproved anchor、候補SHA/bytes、別個のV4決定を束ねる。候補前に修復Intentを追記し、各append前に観測を再検証する。ローカルattempt journalとprocess lockを使い、readbackで一意に証明できるcheckpoint後の部分処理だけを再開する。既存コメントは編集・削除しない。

## 3 Verification evidence

- `test_adc_intake.py`: PASS（77 tests）
- `test_owner_authorization.py`: PASS（58 tests）
- `test_owner_recovery.py`: PASS（27 tests）
- `test_owner_consent.py`: PASS（10 tests）
- `test_p_ases_cli.py`: PASS（63 tests）
- `test_final_delivery.py`: PASS（10 tests）
- `test_main_integration.py`: PASS（28 tests）
- `test_current_base_advance.py`: PASS（4 tests）
- 全unit discovery: PASS（957 tests、sandbox外。配布物破損/復元テストの一時書込みに必要）
- 実Issue #85の`recovery diagnose 85`: PASS（read-only、Issue/ADC/Binding verified、PRBinding/PR/active epoch/全gate evidence missing、mutation NONE）
- `python -m p_ases docs validate --root .`: PASS（status更新後の最終確認）
- `python -m p_ases docs format --check --root .`: PASS（CLEAN）
- `python tools/build_dist.py`: PASS（3 host、299 generated files）
- `python tools/build_dist.py --check`: PASS（生成path/content一致）
- `python tools/validate_dist.py`: PASS（OpenAI、Claude Code、Antigravityを個別検証）
- `python -m compileall -q runtime tools tests`: PASS（Python 3.13、pycacheは`/private/tmp/issue-85-pycache`）
- `git diff --check`: PASS（status最終編集後に再確認予定）
- P-ASES design→ready evidence（現行ADC）: BLOCKED（`required predecessor phase receipt is missing for this approved ADC generation`）
- 現行ADC `adc verify`: PASS（comment 7639717434、approved）
- 2026-12-18 再開時に実装を 898a482 に保存。全 unit discovery は 957 tests PASS。設計モジュール対応を df16582 / 33e5acd に記録し、生成配布物を再生成した。
- 現行の legacy ADC scope audit は `legacy Exact changes has no unambiguous explicit edit paths` で BLOCKED。旧ADCの日本語パス記述は機械判読できない。
- 後継ADCのローカル草案で preflight を試行した結果、REQ-DOC-001 の docs/design/documentation-tooling-design.md#des-doc-001 に Implementation modules 対応行がなく BLOCKED。現行ADCでは同文書は読み取り専用であり、変更していない。草案は未承認・未公開。
- 後継ADCの事前検査を成立させるための読み取り専用依存の変更には、別途明示的な準備作業の認可が必要。認可後も ADC_SUPERSEDE の正規承認と readback を別途行う。
- 現行ExecutionBindingの履歴は保持する。Base Advance continuation の focused suites は PASS、consumer multi-pair E2E は未実施。
- PR required checks / Self-Audit / Independent Review / Readiness / User Review: NOT RUN（PR未作成、Phase receipt blocker）
- Consumer E2E / Codex / Claude Code: NOT RUN
- Activation V2 setup/update: NOT RUN
- PR: 未作成

## 4 別途認可が必要なシナリオ

consumer/test repositoryでのActivation V2 setup/updateと、外部PR作成・merge・closeは、各操作のexact planに対するOwner Decisionとreadbackが揃ってから行う。本番repositoryのActivation、Ruleset/Admin変更、Issue #71/PR #75の変更、Issue #85のmerge/closeはこの記録では許可されていない。
