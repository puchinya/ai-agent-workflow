# Issue #85 Owner Exception and Recovery 状況

- 後継 ADC [#8233580548](https://github.com/puchinya/ai-agent-workflow/issues/85#issuecomment-8233580548) は、検証済み Activation を持つ consumer の通常 User Review と通常 Delivery、および欠落したローカル epoch 記録の復元を認可した。実装と回帰テストを追加した。
- 旧作業 worktree のローカル証跡は一時領域とともに失われた。epoch 以外の品質証跡は現 HEAD で再取得する。
- consumer 2 件の通常 User Review は live で PENDING に到達した。詳細は 4.5 節に記録した。Owner の承認、通常 Delivery、例外継続、例外完了、Claude Code の通常 workflow は UNVERIFIED。

- 後継 ADC [#8070681404](https://github.com/puchinya/ai-agent-workflow/issues/85#issuecomment-8070681404) は隔離 Ruleset-skip V3 Setup の明示的 solo_owner review 選択を認可した。通常の独立レビュー要件は維持する。
- 隔離 [PR #2](https://github.com/puchinya/pases-issue85-consumer-e2e/pull/2) の必須チェックは PASS。Owner 判断を含む exact PR_MERGE 計画の承認と Activation readback は別途必要。live E2E と現 HEAD の最終ゲートは未完了。
- ローカル全ユニットは 1,078 件中 1 skipped で PASS。文書検証、format、3 ホスト配布物の生成・検証も PASS。

- Ruleset スキップ対応の後継 ADC は [#8067577595](https://github.com/puchinya/ai-agent-workflow/issues/85#issuecomment-8067577595) で承認済み。SHA-256 は `57498527726151ca8e9aad0fad75386ccddd1a1465840ca0b553e00ffc01488f`。Phase 証跡を再発行し、既存 epoch を保持した。
- Ruleset の読取または書込が HTTP 403 で拒否された場合にスキップを提示する。書込拒否時は計画不変の readback を要する。明示選択後の V3 記録は Ruleset を検証済みとしない。独立レビューと trusted checks は引き続き必要。
- ローカル全 unit discovery は PASS（1,077 tests、1 skipped）。Activation focused tests は PASS（35 tests）。文書、traceability、3 host 配布物の検証は PASS。隔離 consumer の live V3 Activation と Codex/Claude Code の live E2E は UNVERIFIED。

- 状態: execution。PR #90 の main 取り込み後、独立レビュー指摘を修正。
- Issue: https://github.com/puchinya/ai-agent-workflow/issues/85
- PR: https://github.com/puchinya/ai-agent-workflow/pull/90
- 承認済みADC comment: 8063734678
- ADC SHA-256: 8c4128f411ba8ad57e1cd8532b277bd7ef9d8b101490bc017d04abf64ae6ded9
- ADC_SUPERSEDE decision: comment 8063724010
- Execution epoch: d211d154e3f8784cbe3fa733625cc9c8ed26ba4b16276848ae5c60527fc4427c。旧 Binding の履歴は UNVERIFIED。
- 作業branch: feature/issue-85-owner-exception-recovery
- frozen base: main@48315d6da8d6273681b80248043ee45b04d7f570
- 独立レビュー対象 HEAD: 228b515d5787986dd863e2325aeb56b11785346c。全体テスト 1,059 件中 1 件スキップ、GitHub checks 5 件成功。レビュー後の変更は新 HEAD で再検証する。
- 隔離 consumer 2 組、Activation V2、Codex と Claude Code の live E2E は UNVERIFIED。別途認証された consumer identity と操作ごとの Owner 認可が必要。
- レビュー対応では旧 ADC の epoch 証跡を後継チェーンで照合し、例外継続の各コミットを許可パスと照合する。必須チェックは App ID も照合し、例外 plan の作成に gate 失敗を要求しない。生の観測結果と免除対象を区別する。
- 実 Issue の履歴確認で、epoch 以前の V3 Phase 証跡には検証可能な旧 Binding がないことを確認した。承認済み epoch が履歴を UNVERIFIED と明示した場合に限り、旧証跡を履歴に残し、現 epoch の検証済みチェーンから再発行する。
- consumer の recovery/exception 認可は GitHub の repository/Owner ID と検証済み Gate Selection に結び付ける。本番限定の Issue 番号制約は consumer に適用しない。rename の両端を検査する。隔離 consumer の実行経路は UNVERIFIED であり、REQ-E2E-001 は完了扱いにしない。
- レビュー修正後の全 unit discovery は 1,071 tests PASS（1 skipped）。文書検証・format check、3 host の配布物検証、spec/design/test-oracle traceability と親パッケージ acceptance は PASS。

<!-- contents:start -->
**Contents**
- [1 Phase receipts](#1-phase-receipts)
- [2 設計状態](#2-設計状態)
- [3 Verification evidence](#3-verification-evidence)
  - [3.1 Review remediation for PR #90](#31-review-remediation-for-pr-90)
- [4 別途認可が必要なシナリオ](#4-別途認可が必要なシナリオ)
  - [4.1 Consumer verification plan](#41-consumer-verification-plan)
  - [4.2 Scope audit blocker and separate design proposal](#42-scope-audit-blocker-and-separate-design-proposal)
  - [4.3 Review remediation for the epoch paths](#43-review-remediation-for-the-epoch-paths)
  - [4.4 2026-12-25 隔離 consumer の実測結果](#44-2026-12-25-隔離-consumer-の実測結果)
  - [4.5 2026-12-31 隔離 consumer の再実測](#45-2026-12-31-隔離-consumer-の再実測)
  - [4.6 2026-12-31 GitHub 読取の削減](#46-2026-12-31-github-読取の削減)
  - [4.7 2026-12-31 例外完了の実測と時刻の修正](#47-2026-12-31-例外完了の実測と時刻の修正)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
<!-- heading-map:end -->


## 1 Phase receipts

| 遷移 | receipt | commit |
|---|---:|---|
| requirements → specification | 7594372813 | ae83412f3f6c28ddad93719eede2351bc9a16dd5 |
| specification → design | 7594762330 | e8fe0e4744debd71e430def94a29fe56c21114ca |

#86 の汎用 phase-reissue により #7848360108 / #7848392504 を再発行した。design→ready の証跡 #7848447506 を使用し、Issue は ready を経て execution に遷移した。後継 ADC の receipt #7849135064 / #7849183232 / #7849224518 を再発行した。従来の Phase receipt は保持する。

## 2 設計状態

仕様では例外継続・例外完了・通常Recovery・通常Retryを別操作として定義し、診断の読取専用性、破損pointerの認可済みappend-only修復、mergeとcloseの分離、通常品質PASSとの分離を定めた。設計では既存Owner Decision V4、Intent/Applied journal、ADC pointer reader、effective-base chainを担当境界として指定した。

独立Oracle、traceability、work-execution/delivery-control Skill、テストソース対応はcanonical文書に存在する。`recovery diagnose ISSUE [--pr PR]`は通常validatorが失敗してもIssue、ADC、ExecutionBinding、PRBinding、PR、active epoch、Verification、Acceptance、Independent Review、Readinessを個別に報告する。診断は`quality_status=NOT_RUN`、`mutation=NONE`を返す。例外継続・完了は既存V4決定、型付きIntent/Applied、ローカル排他ロック、明示的な品質状態を使う。merge policy判定とIssue close writerは`delivery.py`が所有する。

`ADC_POINTER_REPAIR`は完全なIssue comment観測、最後の検証済みapproved anchor、候補SHA/bytes、別個のV4決定を束ねる。候補前に修復Intentを追記し、各append前に観測を再検証する。ローカルattempt journalとprocess lockを使い、readbackで一意に証明できるcheckpoint後の部分処理だけを再開する。既存コメントは編集・削除しない。

## 3 Verification evidence

The following entries record earlier verification snapshots. Current evidence is bound to the exact PR HEAD. Earlier results remain historical.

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
- 旧 legacy ADC の scope audit は日本語パス記述を解釈できず BLOCKED。後継 ADC は明示的なパスマップと分類を追加し、Owner Decision 後に公開・VERIFIED。
- 個別に許可された DES-DOC-001 の実装モジュール対応行のみを更新した。現行 ADC の candidate preflight と current-worktree scope audit は PASS。
- docs validate、docs format --check、compileall、build_dist --check、validate_dist、git diff --check は PASS。
- 修正前の PR ensure は `Activation base advance requires one exact existing target PR` で BLOCKED。修正後は初回観測を V7 PRBinding に保存し、frozen base からの祖先関係と live refs を検証する。
- Scope plan #7849459093 / Applied #7849613154。実装 commit 29ce9a5。初回 PR の base 観測は merge 済みの証明として扱わず、さらに base が進んだ場合は別の証跡を要求して停止する。ExecutionBinding と履歴は保持する。
- 全 unit discovery: PASS（961 tests）。初回 PR、応答喪失、HEAD/ADC 後継、再度の base 変更、分岐拒否、Final Delivery 証跡の回帰を追加した。
- PR required checks / Self-Audit / Independent Review / Readiness / User Review: NOT RUN（PR未作成、Phase receipt blocker）
- Consumer E2E / Codex / Claude Code: NOT RUN
- Activation V2 setup/update: NOT RUN
- PR: 未作成

<a id="review-remediation-for-pr-90"></a>
### 3.1 Review remediation for PR #90

- Review [#7850508802](https://github.com/puchinya/ai-agent-workflow/pull/90#issuecomment-7850508802) and [#7860432233](https://github.com/puchinya/ai-agent-workflow/pull/90#issuecomment-7860432233) requested current quality verdicts, resumable exception writes, historical ref validation and a pre-PR subject.
- Current quality observations include validated subject and record digests and recheck frozen plan sources. A current PASS blocks an exception request.
- A proven label update resumes at Applied. Completed retries verify the active epoch root. Historical PR ref changes require ancestry and verified binding history.
- Pre-PR continuation binds the published branch and base and checks complete PR history. It uses the V4 Owner Decision path.
- Live consumer E2E, Activation V2 and Codex/Claude Code runs remain UNVERIFIED. Repository and Owner IDs are pinned to the production repository; no dedicated consumer with an independently authorized identity was found in the owner's repository inventory. A separate consumer identity and its authorization design are required before those operations.
- The approved-scope audit still reports main-only paths introduced by the merge of main. The PR diff does not modify those paths. Current-head quality and delivery receipts remain pending while this audit is blocked.
- Full unit discovery: PASS (1,034 tests, 1 skipped). The generated package tree matches 314 expected files.

## 4 別途認可が必要なシナリオ

consumer/test repositoryでのActivation V2 setup/updateと、外部PR作成・merge・closeは、各操作のexact planに対するOwner Decisionとreadbackが揃ってから行う。本番repositoryのActivation、Ruleset/Admin変更、Issue #71/PR #75の変更、Issue #85のmerge/closeはこの記録では許可されていない。

<a id="consumer-verification-plan"></a>
### 4.1 Consumer verification plan

1. Identify an isolated consumer repository and its actual repository and owner IDs. If none exists, propose a dedicated repository for separate owner authorization. Review a consumer identity profile that preserves production identity checks.
2. Prepare exact Activation V2 setup and update plans for that identity. Obtain separate owner decisions and readbacks before applying them.
3. Prepare two consumer Issues and PRs. Exercise normal and exception continuation with Codex and Claude Code, recording subject hashes, host outputs, and gate results. Obtain separate decisions for any exception merge and Issue close.
4. Record the resulting evidence and report any unverified gates. No consumer repository or external operation has been authorized by this plan.

### 4.2 Scope audit blocker and separate design proposal

Review [#7860832712](https://github.com/puchinya/ai-agent-workflow/pull/90#issuecomment-7860832712) identified the audit's frozen-start tree comparison as a cross-cutting defect. The approved scope does not authorize changes to `runtime/p_ases/adc_preflight.py`. Keep the audit BLOCKED until a separate Issue and approved scope cover the correction.

The proposed change is to validate each authorized main-integration edge using its immutable PRBinding, integration proof, Git parents and approved ADC. Account for inherited paths only on those verified edges; continue auditing issue changes before and after each edge, including changes to the same path. Preserve the original frozen start and reject unapproved merges, missing proofs and changes to read-only paths. The separate scope should cover the audit module, its regression tests and specification and design evidence. After approval, run tests for inherited main paths, issue edits on those same paths, unapproved merges and read-only changes, then rerun #85's unmodified scope audit on its current HEAD.

### 4.3 Review remediation for the epoch paths

The PRBinding history successor now reuses the validated epoch and checks its identity before main-integration validation. The real Git history fixture checks this without permitting another epoch read. An absent or invalid epoch blocks exception planning before any writes; V1 migration requires separate authorization. The pre-PR test exercises normal epoch PR ensure and frozen-binding validation after an authorized exception. No V1 Binding is converted.

Full unit discovery: PASS (1,034 tests, 1 skipped). Documentation and distribution validation: PASS. The scope audit and live consumer verification remain separate completion gates.

隔離 consumer [Issue #1](https://github.com/puchinya/pases-issue85-consumer-e2e/issues/1) と [PR #2](https://github.com/puchinya/pases-issue85-consumer-e2e/pull/2) を、明示スキップの承認後に準備した。Ruleset 書き込みと PR マージは未実施。V3 設定 PR の検証を consumer の実 ID に対応させ、既存の PR_MERGE 認可経路で正確な HEAD と base を確認する。独立した人間の承認と実 Activation は未検証。

<a id="2026-12-25-隔離-consumer-の実測結果"></a>
### 4.4 2026-12-25 隔離 consumer の実測結果

- [Activation Issue #1](https://github.com/puchinya/pases-issue85-consumer-e2e/issues/1) と [Setup PR #2](https://github.com/puchinya/pases-issue85-consumer-e2e/pull/2) は Ruleset スキップの明示選択後に検証した。PR #2 は Owner Decision [#8072528870](https://github.com/puchinya/pases-issue85-consumer-e2e/issues/1#issuecomment-8072528870) により HEAD `60ec5973150bcb48592a13c5ae2d903f49923645` を一度だけ merge し、merge commit `170740eb98e1484ac00cece2a9654f09ef99d683` を確認した。Activation [#8072560967](https://github.com/puchinya/pases-issue85-consumer-e2e/issues/1#issuecomment-8072560967) は ACTIVATED、Ruleset は SKIPPED、required checks は VERIFIED。Issue #1 は OPEN。
- [Issue #3](https://github.com/puchinya/pases-issue85-consumer-e2e/issues/3) / [PR #5](https://github.com/puchinya/pases-issue85-consumer-e2e/pull/5) の HEAD は `76d1fa224d948af9387d936c9b824d73f216161b`。ADC [#8072865310](https://github.com/puchinya/pases-issue85-consumer-e2e/issues/3#issuecomment-8072865310) を承認済み。CI 5 件、focused tests 68 件、Verification、Acceptance、Self Audit、Independent Review、Readiness は PASS。
- [Issue #4](https://github.com/puchinya/pases-issue85-consumer-e2e/issues/4) / [PR #6](https://github.com/puchinya/pases-issue85-consumer-e2e/pull/6) の HEAD は `2f72d4ed6f5df096ff6cd8666d1a6fed828180a1`。ADC [#8072888403](https://github.com/puchinya/pases-issue85-consumer-e2e/issues/4#issuecomment-8072888403) を承認済み。CI 5 件、focused tests 68 件、Verification、Acceptance、Self Audit、Independent Review、Readiness は PASS。
- 両 Independent Review は新規 native child が実施し、host の spawn/session と reviewer ID が取得できないため provenance confidence は LIMITED。両 User Review の開始は BLOCKED。Activation Setup の `solo_owner` 設定が通常 Issue に残り、専用 verifier の repository 制限に一致しない。通常 review 設定への変更案は `.agent/project.json` が現 ADC preflight の許可パス外で BLOCKED。両 PR とも未 merge、Issue は verification のまま。PENDING User Review、通常 Delivery、例外継続・完了の全 live シナリオは UNVERIFIED。
- Claude Code の追加確認は依頼に従い実施していない。Claude Code の通常 workflow は NOT RUN。Codex 環境からの CLI 実行と独立レビューは上記の範囲で確認した。
- PR #90 の実装 HEAD `8de0701487f2c0cb3eb491d36dd93fa2ee6de3b3` で全 unit discovery は 1,081 件中 1 件 skipped、残り PASS。CI 5 件 PASS。現行 ADC の current-worktree scope audit は PASS、outside paths は空。状況報告の追加後は新 HEAD の CI と品質証跡を再確認する。

<a id="2026-12-31-隔離-consumer-の再実測"></a>
### 4.5 2026-12-31 隔離 consumer の再実測

- 失われた consumer の作業領域を元の path に clone し直し、通常の `work bind` を実行した。Issue #3 と #4 の Binding digest は、公開済み Phase receipt の digest と一致した。
- 現 HEAD の Verification と Acceptance を取り直して公開した。Self Audit と Independent Review も取り直し、Readiness は両 Issue とも PASS となった。
- Independent Review は Issue ごとに新規 native child が実施し、どちらも PASS。host ID を取得できないため provenance confidence は LIMITED。指摘は重大度 D の 3 件で、未対応として残した。
- 指摘の 1 件は証跡の名称に関する。`e2e_verification` と記録した観測の実体は、fixture の focused unit test 1 件である。
- 最初の `user-review start` は BLOCKED となった。Owner Decision 履歴の読取だけが本番の固定 identity と照合していたためである。commit `54b9aeb` で修正し、回帰テストを追加した。
- 修正後の `user-review start` は両 Issue とも PENDING を返した。readback した Issue label は `phase:user-review` である。
- 両 Issue の USER_REVIEW 計画は、直接承認の後に一度だけ公開した。記録は Issue #3 の [#8234756413](https://github.com/puchinya/pases-issue85-consumer-e2e/issues/3#issuecomment-8234756413) と Issue #4 の [#8234756424](https://github.com/puchinya/pases-issue85-consumer-e2e/issues/4#issuecomment-8234756424)。readback はどちらも APPROVED。
- Final Delivery は両 PR とも READY_FOR_EXPLICIT_MERGE_AUTHORIZATION となった。最初の PR_MERGE 計画は BLOCKED となった。merge 情報の読取が、検証済みの consumer identity の外で動いていたためである。commit `23affb2` で修正し、回帰テストを追加した。
- 通常 Delivery は PR #5 で完了した。計画 `3827a5cc3ea777fbe6749c35566e328d97e4a558cbe8ee2ae98520c2be5b8b48` の直接承認後、Owner Decision [#8235653581](https://github.com/puchinya/pases-issue85-consumer-e2e/issues/3#issuecomment-8235653581) により一度だけ merge した。merge commit は `71ab8dd9fb8d20c8a30a0d4ba0c7a38c4d8be326`。Issue #3 は自動で CLOSED となり、`delivery finalize` は FINALIZED を返した。
- PR #6 は未 merge。PR #5 の merge 後、`docs/testing/traceability.md` と `tests/test_p_ases_cli.py` が競合する。作成済みの PR_MERGE 計画は base の変更により使用できない。
- Issue #4 の `recovery diagnose` は GitHub へ書き込まずに完了し、active epoch を missing と報告した。`recovery exception-plan continue` は、有効な execution epoch がないため BLOCKED となった。
- Issue #4 では例外操作を測定できない。V1 Binding があり、Phase は user-review で、ADC に epoch reset の認可がない。例外継続と例外完了は、認可を ADC に含む別の consumer Issue で測定する必要があり、UNVERIFIED のままである。
- User Review の V4 記録は、どの repository でも Issue 番号 57 と 63 を拒否する。この番号の consumer Issue は承認段階で停止する。
- commit `23affb2` の全 unit test は 1,093 件中 1 件 skipped、失敗なし。CI 5 件 PASS。
- 後継 ADC に対する Issue #85 の Phase receipt は未発行。最終 HEAD で発行する。

<a id="2026-12-31-github-読取の削減"></a>
### 4.6 2026-12-31 GitHub 読取の削減

- [Issue #96](https://github.com/puchinya/ai-agent-workflow/issues/96) の改善を、2026-12-31 のユーザーの直接指示により PR #90 に含めた。Issue #96 専用の ADC、Phase receipt、独立した PR は作成していない。
- 同じ直接指示の中で `runtime/p_ases/github.py` の変更も許可された。このファイルは runtime の保護対象であり、ADC の編集対象に加えることはできない。候補 ADC の事前検査は `initial edit path is protected` で BLOCKED となった。commit `2ccc84e` の scope audit も、このファイルだけを理由に BLOCKED となった。
- 続く直接指示により、hash で検証した手元の Git object を使う変更を加えた。`runtime/p_ases/immutable_object_reads.py` も現行 ADC の編集対象に含まれない。`runtime/p_ases/git.py` は変更していない。
- 規範は REQ-PERF-006 に記載した。REQ-PERF-003 の「既存の live 読取をすべて残す」規定には、その例外を明記した。
- 隔離 consumer の Issue #7 で、`issue phase-evidence 7 requirements specification` を書き込み拒否の状態で測定した。改善前は HEAD `6e6a56c` を使い、改善後と同じ時間帯に実行した。

| 測定項目 | 改善前 | 改善後 |
|---|---|---|
| POST 直前までの時間 | 135.5 秒 | 32.6 秒 |
| `gh` の呼び出し | 253 件 | 110 件 |
| うち 304 応答 | 0 件 | 62 件 |
| 304 以外の応答 | 253 件 | 48 件 |
| 送信前に拒否した POST 入力の SHA-256 | `00d88616ca7cb2bc35eb60b026c2f46b69396895d2b6323a1df04448d60d4103` | 同じ |

- 304 応答が primary rate limit の使用数を増やさないことは、5 種類の endpoint を各 3 回読み、応答 header の使用数で確認した。
- Issue #8 の `issue advance 8 verification` は、label の PUT 直前まで 24.1 秒、`gh` 95 件、うち 304 応答 62 件だった。改善前の値は測定していない。
- 測定は各 1 回である。確認の途中で変わり、終了前に元へ戻った変更は検出できない。
- 手元の Git object を使う変更の後、同じ測定は 27.0 秒、`gh` 92 件、うち 304 応答 62 件、それ以外 30 件となった。拒否した POST 入力の SHA-256 は上の表と同じである。
- 全 unit test は 1,118 件中 1 件 skipped、失敗なし。

<a id="2026-12-31-例外完了の実測と時刻の修正"></a>
### 4.7 2026-12-31 例外完了の実測と時刻の修正

- 隔離 consumer の Issue #8 で、直接承認された計画 `6203d9c88cacdca56396d8432b7bb2746b828f1801d660cf45d0ec91872bd862` を適用した。Owner Decision [#8238059309](https://github.com/puchinya/pases-issue85-consumer-e2e/issues/8#issuecomment-8238059309) は AUTHORIZED となった。
- `recovery exception-apply` は Intent [#8238099693](https://github.com/puchinya/pases-issue85-consumer-e2e/issues/8#issuecomment-8238099693) を公開した後、`owner exception event/publication time is outside 0..300 seconds` で BLOCKED となった。Applied は未公開である。label、PR #9、Issue の状態は変わっていない。
- 原因は、Intent の `created_at` に計画の作成時刻を記録していたことである。計画から300秒を超えて適用すると必ず停止した。公開時刻を記録するように修正し、再開時は既存の Intent の時刻を維持する。
- 既存の test は、record 本文の時刻を fake GitHub の投稿時刻に使っていたため、この不具合を検出できなかった。fake の時計を独立させると、修正前の実装では 3 件が同じ理由で失敗した。
- Issue #8 の Intent は変更も削除もしない。Issue #8 の例外完了は BLOCKED のままとする。例外完了の成功は、まだ実環境で確認していない。Issue #85 への適用は行っていない。
- 隔離 consumer の Issue #7 で、直接承認された例外継続の計画 `0ade013e498d309c96bbec123dbb5ca7d6324291e9081da45c879e69a3310c10` を適用した。Owner Decision は [#8238429972](https://github.com/puchinya/pases-issue85-consumer-e2e/issues/7#issuecomment-8238429972)、Intent は [#8238481415](https://github.com/puchinya/pases-issue85-consumer-e2e/issues/7#issuecomment-8238481415) である。
- 1回目の適用は Intent の公開後に `Owner Exception decision changed during direct/list/direct readback` で BLOCKED となった。GitHub は、同じ comment の `user.avatar_url` を個別取得と一覧取得で異なる表記で返す。Owner Exception と Owner Recovery の照合が `user` 全体を比べていたため、改変と誤判定した。comment の ID・本文・時刻と、author の ID・login・type だけを比べるように修正した。
- fake GitHub に同じ表記差を加えると、修正前の実装では 2 件が同じ理由で失敗した。
- 修正後、GitHub への書き込みを memory 上で模擬した実行で残りの手順を確認し、同じ計画と同じ Owner Decision の続きとして適用した。Applied [#8238748400](https://github.com/puchinya/pases-issue85-consumer-e2e/issues/7#issuecomment-8238748400) が公開され、label は `phase:requirements` から `phase:execution` へ変わった。結果は `EXCEPTION_CONTINUED`、quality は `NOT_RUN` で、前工程の記録は missing のままである。Owner Decision と Intent は各 1 件で、追加していない。
- Issue #85 の例外完了からマージ、読み戻し、`ISSUE_CLOSE` の計画作成までを、実データの読み取りと memory 上の模擬書き込みで確認した。GitHub への書き込みは行っていない。
- 模擬実行では、例外 `PR_MERGE` の計画作成が `exception PR_MERGE plan differs from its exact completion and PR` で BLOCKED となった。計画作成側と検査側で、日本語などの non-ASCII 文字を含む subject の hash 計算が異なっていた。`PR_MERGE` の subject は一つの共通関数で計算するように修正した。ASCII だけの subject の hash は変わらない。
- 例外操作の GitHub 読み取り回数の削減は、直接の Owner 指示により PR #90 の merge 後に別の変更として行う。
