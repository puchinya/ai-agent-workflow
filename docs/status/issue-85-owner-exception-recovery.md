# Issue #85 Owner Exception and Recovery 状況

- 状態: 実装中。read-only recovery診断を追加済み。例外Owner Decisionとactive epoch対応は追加ADCの承認待ち。
- Issue: https://github.com/puchinya/ai-agent-workflow/issues/85
- 承認済みADC comment: 7637243491
- ADC SHA-256: 7ee5b8e5ad9aa9217aac9377ff6f497dab332f4b733ead363f8502a0eadd74fc
- Predecessor ADC: comment 7593667725、SHA-256 7de55b3dc3e409b3e016d4368f0cb601c80bf42c5e129880414d479db54ac7ef
- ADC_SUPERSEDE decision: comment 7637232152、plan SHA-256 b74ffe9123d0920962fccc242c277bfce51c1c2394c48ad659a851ef2429f5e5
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

現在のIssue Phase labelはdesign。旧ADC用のrequirements→specificationおよびspecification→design receiptは履歴として維持する。現行ADC comment 7637243491はREQ-DOC-001の既存spec/design/test/sourceを読み取り専用traceability依存として含む。後継ADC世代でdesign→readyを試した結果、同世代のrequired predecessor phase receiptがないためBLOCKEDとなった。labelやreceiptは手作業で変更・作成しない。

## 2 設計状態

仕様では例外継続・例外完了・通常Recovery・通常Retryを別操作として定義し、診断の読取専用性、破損pointerの認可済みappend-only修復、mergeとcloseの分離、通常品質PASSとの分離を定めた。設計では既存Owner Decision V4、Intent/Applied journal、ADC pointer reader、effective-base chainを担当境界として指定した。

独立Oracle、traceability、work-execution/delivery-control Skill、テストソース対応を用意した。`recovery diagnose ISSUE [--pr PR]`を追加し、通常validatorが失敗してもIssue、ADC、ExecutionBinding、PRBinding、PR、active epoch、Verification、Acceptance、Independent Review、Readinessを個別に報告する。診断は`quality_status=NOT_RUN`、`mutation=NONE`を返す。例外継続のV4 operationを受け付けるowner_consent.pyと、例外Appliedをactive execution startとして検証するcurrent_epoch.pyは現行ADCのExact changes外なので、編集せず後継ADC案に含めた。

## 3 Verification evidence

- docs format --check: PASS（Oracle追加後、再確認前）
- git diff --check: PASS（Oracle追加後、再確認前）
- `test_owner_recovery.py`: PASS（19 tests）
- `test_p_ases_cli.py`: PASS（61 tests）
- 実Issue #85の`recovery diagnose 85`: PASS（read-only、Issue/ADC/Binding verified、PRBinding/PR/active epoch/全gate evidence missing、mutation NONE）
- docs validate: PASS（status更新後に再確認予定）
- `git diff --check`: PASS
- その他unit/full tests: NOT RUN
- P-ASES design→ready evidence（現行ADC）: BLOCKED（承認済みADC世代のrequired predecessor phase receiptがない）
- 後継ADC `adc verify`: PASS（comment 7637243491、approved）
- 現行ADCで許可された実装: read-only recovery診断のみ
- 追加変更を含む次期ADCのphase receipts: PENDING
- 例外継続を実装するにはowner_consent.pyとcurrent_epoch.pyのExact changes追加が必要。次期ADC案とread-only ADC_SUPERSEDE planを準備中。
- Consumer E2E / Codex / Claude Code: NOT RUN
- Activation V2 setup/update: NOT RUN
- PR: 未作成

## 4 別途認可が必要なシナリオ

consumer/test repositoryでのActivation V2 setup/updateと、外部Issue/PR作成・merge・closeは、各操作のexact planに対するOwner Decisionとreadbackが揃ってから行う。本番repositoryのActivation、Ruleset/Admin変更、Issue #71/PR #75の変更、Issue #85のmerge/closeはこの記録では許可されていない。
