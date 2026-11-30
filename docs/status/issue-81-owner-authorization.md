# Issue 81 status

- 更新: 2026-12-01 JST。
- Issue #81のPhaseとPR #82のopen/merge状態はライブ状態を参照する。現在のPR HEADは[PR #82](https://github.com/puchinya/ai-agent-workflow/pull/82)で確認する。
- 現行の承認ADCはIssue comment [#7255561938](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7255561938)、SHA-256 `483365f836715a2a37f7a2593e9d40fa30101527a9e3471e76855607bab57e7f`。
- このページはIssue #81のRecoveryと実装経緯を記録する。検証ゲートの有効性は、常にライブPR HEADと同一subjectに結び付いた最新P-ASES結果で判断する。下記の `4ff73ee` に対する結果は、そのHEADに限る履歴であり、後続HEADのPASSとして再利用しない。

<!-- contents:start -->
**Contents**
- [1 Recovery record](#1-recovery-record)
- [2 Implementation state](#2-implementation-state)
- [3 Verification evidence](#3-verification-evidence)
  - [3.1 `4ff73ee` の履歴](#31-4ff73ee-の履歴)
  - [3.2 `4443eaf` のexact-subject記録](#32-4443eaf-のexact-subject記録)
  - [3.3 Recovery scope SHAの訂正と旧ゲート証跡](#33-recovery-scope-shaの訂正と旧ゲート証跡)
- [4 Remaining gates](#4-remaining-gates)
<!-- contents:end -->

<!-- heading-map:start -->
**Stable heading map**
<!-- heading-map:end -->


<a id="1-recovery-record"></a>
## 1 Recovery record

- Recovery V1 plan SHA-256 `8ba2117a42b6f2f7ec703e7e2093bffd1961aa0355a3a90563021d4f7ba25ee1`、approval-scope SHA-256 `09e9d89761f3d638886fc011f02a7e13c6384174420032404c040125a870a7bb` は個別に直接承認された。Recovery decisionはIssue comment [#7256316257](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7256316257) に一度記録され、`phase:user-review -> execution` を読み戻した後、bootstrap commit `db900a4575f9abc525b937bfb8131f949318a336` をPRへ一度だけpushした。
- 復旧対象の元User Review V5 [#7253466549](https://github.com/puchinya/ai-agent-workflow/pull/82#issuecomment-7253466549) とplanは不変。ADCにbindした唯一の追加feedbackはPR comment [#7253706085](https://github.com/puchinya/ai-agent-workflow/pull/82#issuecomment-7253706085)、body SHA-256 `bb5465b76dedb6ac7ce4f2487911c3e765e3f0fd5fd2dcb4cc279d839c494510`。
- 後続のUser Review V5 `CHANGES_REQUESTED` はIssue comment [#7286489022](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7286489022)。USER_REVIEW_REWORK plan SHA-256 `0601e4dea0fedaa8a0f4f5f6b2e76623a19eb6e8dc080cbf43d745bf3f09db87`、scope SHA-256 `376243ee1c605425c06805a5a648b7ca65394869b7df1fd673e6acf3449c9ac5` を直接承認し、再指摘への修正を実行した。実装HEAD `4ff73ee7cabfb3977c885948eba4cde882af0171` は直前の `51ab75c008ddd14e61477a014bcd73ece9fd6f14` の子commit。

<a id="2-implementation-state"></a>
## 2 Implementation state

- User Review履歴検証を共有化し、既存の有効なV4からV5への履歴を受理する。現行carrierがない場合と、有効履歴に新しいdecisionがない場合を区別して `None` / `PENDING` を返し、rework feedbackの対象選択を正す修正を `4ff73ee` に含めた。
- `4ff73ee` は承認済みADC #7255561938、main base `c325dc839c38b49d2cac31a3dae230fae72e86ae` に結び付く。statusページ更新commitはこのページだけの変更であり、実装コードを変更しない。
- Phase移行はライブIssue labelと現行exact-headのP-ASES結果に従う。User Review承認、PR_MERGE、mergeはそれぞれ独立したライブreadbackで確認する。

<a id="3-verification-evidence"></a>
## 3 Verification evidence

### 3.1 `4ff73ee` の履歴

- 729件のunittest、`compileall`、dist 281件照合、OpenAI/Claude Code/Antigravity配布物検証、docs/traceability検証、`git diff --check` はPASS。GitHub Actions [run #46475583438](https://github.com/puchinya/ai-agent-workflow/actions/runs/46475583438) は5/5 jobs success。
- P-ASES Verification PASS: result SHA-256 `ad22680a231d0aefdd242089d9c7de7dfeb8528a6262fdad720a13572e8ad61e`、Issue comment [#7287554308](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7287554308)。Acceptance PASS: result SHA-256 `f82d6cb9f252e5ab002e25de53301a559e50c96dfeea51a25b76cf7115c8b0df`、Issue comment [#7287601700](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7287601700)。これらは `4ff73ee` のみを対象とする。
- 旧Self-Audit記録 `8c0ecd04164ac842b343c048ee905864f4a53f3e38fcab482d8dad393315788b` はPASSと出力されたが、status同期を見落としたため現行ゲートPASSとして扱わない。
- 独立レビューはBLOCKED。P-ASES review SHA-256 `f7c88635e58e86ec5ca9b7c5749587be4813524bf66c910a1d19d404d4cddc95`、未編集child artifact SHA-256 `10360d017eb3f293fb01db1f24f406097d02f96de0ff145bfa49096c2341e290`。所見 `A-OAC-STATUS-001` によりChecklist 12がFAILとなったため、4ffのreadinessはBLOCKED。spawn session IDは取得できず、provenance confidenceはLIMITED。

### 3.2 `4443eaf` のexact-subject記録

- PR #82のHEADとbranch refは `4443eafb82d24536d8ed287b94c17fd3f83b9c33` で一致。worktree clean。これはstatusページだけを更新した `4ff73ee` の子commit。
- 729件のunittestはPASS。ログSHA-256 `cb664cca1fc86b83fd6112fe29a42fff29e596fe8ef1a72ea62e06018afc8819`。GitHub Actions [run #46489013248](https://github.com/puchinya/ai-agent-workflow/actions/runs/46489013248) は5/5 jobs success。
- P-ASES Verification PASS: result SHA-256 `989ac55e96b86f2f5a745e8cda0b5e51fd0d11f4f7948bf15301ec921040f8f9`、Issue comment [#7288809322](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7288809322)。Acceptance `feature_manual` PASS: result SHA-256 `9cef92d8ae0e49c4fc6e3387ba8d5a38bd29daf1633b3726ff70f79241657328`、Issue comment [#7288864295](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7288864295)。
- Self-Audit PASS、22/22 units: SHA-256 `f84816572ebd32759dad38ae54a92b9633e9c73aa81525f10b3e112db50241c7`。Verification evidenceには25件のexact-subject observationsを使用。
- 独立レビュー結果は `4443eaf` の当時のstatus文面に対しBLOCKED、22 units。P-ASES review SHA-256 `c060f153b6fd022f7706f5605248b01778dde5cc86a77e8189873faba2b4c398`、未編集child artifact SHA-256 `dd591afe3dbdd8c0ba5a0ccaaedd215707d1797f688207fc24cfff25472bca28`、provenance confidence `LIMITED`（spawn session IDなし）。所見 `A-OAC-STATUS-002` は、PASS済みのVerification、Acceptance、Self-Audit、CIをstatusが未完了扱いした点。このページの今回の修正に反映した。レビュー結果は修正前のstatus文面に結び付くため、新しいHEADのPASSとして扱わない。

### 3.3 Recovery scope SHAの訂正と旧ゲート証跡

- 正規Recovery V1 plan `user-review-rework-recovery-db900a4.json` とIssue comment [#7256316257](https://github.com/puchinya/ai-agent-workflow/issues/81#issuecomment-7256316257) は、approval-scope SHA-256 `09e9d89761f3d638886fc011f02a7e13c6384174420032404c040125a870a7bb` で一致する。
- 旧手入力観測のTST-OAC-001/TST-OAC-010には別の65文字SHA `09e9d89761f3d638886fc01102f7a7e13c6384174420032404c040125a870a7bb` が記録されている。この誤記は `4ff73ee`、`51ab75c`、`4443eaf`、`35e5090` 用の観測に存在する。過去のP-ASES Verification/Acceptance/Self-Audit結果は記録のまま保持するが、これらの観測を含むため現行ゲートPASSとして再利用しない。
- `35e5090` の独立レビューはBLOCKED、22 units中21 PASS。P-ASES review SHA-256 `6bd8a7873d8f15511d59039a14c9b1bc3a5f582b6053359a26c7b8059a4e7842`、child artifact SHA-256 `dd124cbe10272f1029e06cbb9f92b2be995ad88382611574c6be088b98c60bfc`、provenance confidence `LIMITED`。`A-OAC-STATUS-003` はこのRecovery scope不一致をstatusが記載していない点を指摘し、Checklist 12をFAILとした。
- この節のRecovery scope表記は正規planとV1の値に修正した。後続HEADでは正しいscope SHAを含む新しいexact-subject観測とVerification、Acceptance、Self-Audit、Independent Review、CI、Readinessを作成する。

この節の結果は記載した各commitだけに結び付く履歴であり、別HEADのPASSとして再利用しない。現行ゲートと残件は、ライブPR HEAD、IssueのPhase、subject一致を確認したうえで、P-ASESのVerification、Acceptance、Self-Audit、Independent Review、Required CI、Readinessの最新結果から判断する。このページはゲート状態のライブ表示を代替しない。

<a id="4-remaining-gates"></a>
## 4 Remaining gates

- 現在の残件とPhaseは、[Issue #81](https://github.com/puchinya/ai-agent-workflow/issues/81)とPR #82のライブ状態、および現行exact subjectに結び付いたP-ASES結果から読む。Statusページに特定HEADのゲートを「現在」として固定しない。
- Issue完了前のFinal Delivery要件: Claude Code smokeはユーザーの指示でNOT RUN（host gateでは非blocking）。標準Codex User Reviewと別個のPR_MERGE host smokeはReadiness後に実施する。
- PR #82はopen・未マージ。PR merge、Issue close、release、tag pushは実施・承認されていない。
