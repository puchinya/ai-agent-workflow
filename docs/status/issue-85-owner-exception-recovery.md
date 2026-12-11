# Issue #85 Owner Exception and Recovery 状況

- 状態: 実装前の設計完了
- Issue: https://github.com/puchinya/ai-agent-workflow/issues/85
- 承認済みADC comment: 7637243491
- ADC SHA-256: 7ee5b8e5ad9aa9217aac9377ff6f497dab332f4b733ead363f8502a0eadd74fc
- Predecessor ADC: comment 7593667725、SHA-256 7de55b3dc3e409b3e016d4368f0cb601c80bf42c5e129880414d479db54ac7ef
- ADC_SUPERSEDE decision: comment 7637232152、plan SHA-256 b74ffe9123d0920962fccc242c277bfce51c1c2394c48ad659a851ef2429f5e5
- Gate Selection: comment 7594292719、policy p-ases-v1
- 作業branch: feature/issue-85-owner-exception-recovery
- base: main@7dd50071907600a6c62f941bed2ef8ddbca83736
- worktree: /Users/nabeshimamasataka/.codex/worktrees/issue-85-owner-exception/ai-agent-workflow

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

現在のIssue Phase labelはdesign。旧ADC用のrequirements→specificationおよびspecification→design receiptは履歴として維持する。後継ADCはREQ-DOC-001の既存spec/design/test/sourceを読み取り専用traceability依存として含む。後継ADCに結び付いたrequirements/specification/design証跡をP-ASESで再構成し、readyへ進める。

## 2 設計状態

仕様では例外継続・例外完了・通常Recovery・通常Retryを別操作として定義し、診断の読取専用性、破損pointerの認可済みappend-only修復、mergeとcloseの分離、通常品質PASSとの分離を定めた。設計では既存Owner Decision V4、Intent/Applied journal、ADC pointer reader、effective-base chainを担当境界として指定した。

独立Oracle、traceability、work-execution/delivery-control Skill、テストソース対応を用意した。docs検証とdesign→ready receiptを完了後、実装を開始する。

## 3 Verification evidence

- docs format --check: PASS（Oracle追加後、再確認前）
- git diff --check: PASS（Oracle追加後、再確認前）
- Focused/unit/full tests: NOT RUN
- docs validate: PASS（Oracle追加後、再確認前）
- P-ASES design→ready evidence（旧ADC）: BLOCKED（REQ-DOC-001のspecification targetが旧Artifact Impact外）
- 後継ADC `adc verify`: PASS（comment 7637243491、approved）
- 後継ADCのphase receipts: PENDING
- Consumer E2E / Codex / Claude Code: NOT RUN
- Activation V2 setup/update: NOT RUN
- PR: 未作成

## 4 別途認可が必要なシナリオ

consumer/test repositoryでのActivation V2 setup/updateと、外部Issue/PR作成・merge・closeは、各操作のexact planに対するOwner Decisionとreadbackが揃ってから行う。本番repositoryのActivation、Ruleset/Admin変更、Issue #71/PR #75の変更、Issue #85のmerge/closeはこの記録では許可されていない。
