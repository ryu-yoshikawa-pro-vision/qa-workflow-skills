# 実行安全・証跡・報告・外部接続の改修

## 目的・対象範囲

OPS-06・07・08・10・16・18。独立したQA活動の並行実行を不要な案件全体の排他で止めず、実際に競合する操作だけ安全に制御する。実行前条件、実測結果、原因分析、欠陥候補、統合報告を既存ownerで接続し、結果の改変や誤完了を防ぐ。01〜03の保存・承認・完了契約に従う。対象製品の修正、無認可の実環境操作、未指定の外部起動サービスは対象外。

## 現状と維持する契約

- `qa-workflow/scripts/artifact_graph.py` の `claim_mutable_operation`（L3080〜）、`read_mutable_operation_claim`（L3170〜）、`recover_claim`（L3228〜）、`reserve_shared_resource`（L3252〜）、`release_shared_resource`（L3292〜）には未接続経路がある。`recover_claim` は条件が揃っても `claim_release_provider_not_connected`、予約・解放も実provider未接続の場合blockする。能力フラグだけで実認可・予約を証明しない。
- `qa-workflow/references/guidance.md` と [#22マージ判断](../implementation/pr22/merge-decision-2026-11-14.md) の同一案件並列制約は現行契約である。改修・検証が済むまで回避しない。
- `test-execution`、E2E、testware実行、探索、使用性観測は別の実行ownerを持つ。E2E固有報告と計画母集団に基づく統合報告は別目的。元結果、初回FAIL、retry、cleanup、権限・実行上限、実コードの変更権限を維持する。
- `testware-implementation/scripts/publish_git.py`、`snapshot_guard.py` はコード変更・隔離・許可差分・条件付きGit反映を扱う。通常QA文書の保存簡素化の対象ではない。

## 実装1 競合単位と並行実行

同一案件だけで並行実行を止めない。読取・独立分析・分離済み成果物にclaimや予約不要。同一正本は担当writerを一つにし、別ファイル・worktree・scopeへ分離して必要な結果を統合する。実際に共有する環境、ユーザー、データ、外部サービス、reset、通知は操作の影響を確認し、隔離または既存環境の制御を使用する。

artifact_graph.pyのclaim_mutable_operation/read_mutable_operation_claim/recover_claim/reserve_shared_resource/release_shared_resourceと各ownerのpreflightを改修する。reserve/releaseは現在未接続providerを理由にblockする経路であり、汎用予約基盤を新設しない。既存ownerの実開始・結果・cleanup・必要な冪等性を使い、不要なclaim/reservationの呼出し・設定・テストを除く。結果不明の副作用に必要な記録を保全し、旧claim/予約を勝手に解除しない。

testware-implementationのpublish_git/snapshot_guardは明示された共有先への反映時だけ必要なGit条件を使用する。通常worktree編集に予約不要。testware-executionのcontract.py/runner.pyは独立したローカル実行を不要な予約で止めない。checkout・コマンド・隔離・副作用上限・cleanupを維持する。runner.executeのnative_provider_authorization_required/side_effect_limits_unenforceableは実際の外部副作用・共有資源・上限を保証できない操作に対して維持し、未対応操作を解放するproviderを新設しない。独立実行と拒否条件をリポジトリ内テストで対比する。

defect-managementの外部IssueやA/Bの外部handoffは実際の利用者許可・サービス権限・対象・必要承認を確認し、既存結果を調べて反映する。結果不明の副作用を再実行しない。通常質問・ローカル候補/Knowledge保存に外部claim・認証サービス不要。実際の同時外部操作に重複防止が必要なら既存ownerの一意性または担当分離を使用する。保証できない危険な操作だけ停止する。過去の#22判断・#40検証記録は当時の記録として保持する。

## 実装2 実行から報告までの横断処理

対象Skillは `e2e-test-inspection`、`e2e-test-implementation`、`e2e-test-execution`、`e2e-test-result-analysis`、`e2e-test-reporting`、`test-execution`、`testware-implementation`、`testware-execution`、`regression-testing`、`exploratory-testing`、`defect-management`、`test-reporting`、`test-evaluation`。対応する既存reference・template・runtime/runnerを修正する。

<!-- dprint-ignore -->
| 処理 | 実装上の変更・維持 |
| --- | --- |
| inspection→実装/実行 | 実効設定、対象repo/build、環境・データ、実行許可の確認結果をcurrentであれば再利用。実開始直前に変わり得る条件だけ再確認し、不要な同一調査を削減 |
| 詳細TCの直接実行 | 実行前YAMLの固定、1件ずつのTC準備・実操作・後処理、共有副作用上限・cleanupを維持。最終Markdownに実行前YAMLを保持 |
| E2E・非E2E実行 | 既存runner・reporter・`testware-execution/scripts/contract.py` / `runner.py`を使用。元run、primary結果、attempt、raw、診断、環境/buildを区別。既存runnerの保護領域と実行制約を維持 |
| retry・修正確認 | 初回FAILとattemptを不変にし、再実行後の結果と原因・修正確認を追跡する。修正確認と別目的Regressionを区別 |
| Regression/Exploration | `regression_runtime.py`、`exploratory_runtime.py` のBaseline、Activity、Run、Charter、Session、Findingを維持。元実行ownerの結果を参照し、重複したraw・集計正本を作らない |
| 欠陥候補 | `defect_runtime.py` を利用。観測と期待の差、再現条件、根拠、仮説・確認済み欠陥、影響を分ける。Issue更新は許可済み実経路だけ。未設定なら候補・修正確認依頼まで |
| 報告 | E2E固有報告は対象E2E結果を報告。`test-reporting/scripts/reporting_runtime.py` は計画母集団と実取得の完全性に照らす統合報告。欠落sourceを0件扱いしない。初回結果を修正しない |
| 終了・評価 | 合否、取得完全性、終了基準、必要cleanup、workflow完了、リリース判断を分ける。計画なし/母集団不明では全体率・終了判定undetermined。FAILを含む必要工程完了は可能 |

実際に同じ値を複数成果物へ保存している場合は、独立した正式snapshot・過去結果の再現など保存理由があるか確認し、不要な複製は参照へ置換する。必要な元結果・実行証拠を削らない。テストの実行基盤・既存Playwright選択順は今回の改善で勝手に変更しない。利用者の明示したCLI等の条件がある場合は既存安全契約と両立する形で扱う。

### 引継ぎ時と実行直前の確認

inspectionの成果物から対象build、実効設定、locator/fixture、選定ID、検証可能性、必要環境・データを再利用する。E2Eは現在checkout・runner設定・対象suite・認証/データ隔離を開始直前に確認する。非E2Eはtestwareの許可checkout・manifest・対象test・保護領域・timeout/cleanupを確認する。直接TCはTC ID/期待根拠と実行前YAMLを再利用し実環境・状態・権限・操作上限を確認する。Regressionはbaseline/membership/Run予定の選択と元結果ref、ExplorationはCharter/Session/Finding/観測条件を再利用し、実対象・時点・操作条件を再確認する。build・対象・権限・環境・データが変わったら影響する実行範囲だけ見直す。全ownerで実開始していない結果をPASS/FAILにせず、必要cleanupが不明なら実行完了としない。統合報告には計画母集団と取得・実行・判定状態を引継ぎ、別目的の集計を混ぜない。

## 実装3 証跡保護・結果不明・cleanup

01の保護領域を実行経路へ接続する。実行前条件、実操作上限、環境、raw保存の許可と期限を既知条件から確認する。未知の危険な操作を試して確認しない。認証token、Cookie、秘密実値、個人情報を通常QA成果物、フォーム、公開ログへ入れない。URL queryの認可コード・署名付きURL、HTTP header、DOM・スクリーンショット、console・trace、エラー内容の報告への転載も対象とする。既存の保護された保存先・Git除外設定を利用し、秘密rawはGit追跡・公開対象に含めない。追跡済みファイルやignoreだけでは保護できない保存先は安全な別の許可先を使う。全保存共通の検査Helperや無条件の.gitignore生成は要求しない。安全な要約または許可refに限定し、rawが取得できない場合は証拠不足を明示する。root逸脱・symlink・保護領域外一時script生成を既存安全契約と実行環境で拒否する。

cleanupの成功は実際の対象状態から確認する。失敗・結果不明は該当実行範囲の制約として残す。予定母集団、run、attempt、必要履歴をcleanupで消さない。結果不明の再実行では、副作用が発生した可能性を上限から差し引く既存test-executionの契約を維持する。

共有writerや外部ownerの実運用受入は対象外。既存mock・fixture・一時ディレクトリで独立作業、実際の共有条件、結果不明後のlookup、必要なsemantic handoff keyの再送、重複防止、権限不足時の局所停止を検証する（AT-10/11/14）。実サービスの認可・実運用を検証済みとはしない。

## 実装4 WCAG正式評価の保存・closure（OPS-08・09・14）

現行guidance L276〜278のcaller metadata依存という説明はowner内部実行と不一致。現行契約を正しく説明し、正式評価のSQLite必須条件を解消する。workflow_runtime.pyの_current_project_context、_wcag_state_operation、_execute_and_finalize_wcag_report、_runtime_metadata、_invoke_local_runtime、artifact_graph.pyの評価登録/読取/closure更新とworkflow_state_context_from_project_context、wcag_runtime.pyのclose-reportと_evaluation_statement_with_saved_report、関連renderer・テストを同期する。

許可済み評価ディレクトリにcanonical Plan、実source refs・版、評価対象/環境/scope、sample/variation/process、criterion結果、観測handoffと必要証拠を既存機械契約のJSONで保存する。Contextは有効情報がある場合だけ使用し、なければ評価入力を直接受け取る。未指定rootは01。架空Context ref/revisionを生成しない。

正式報告では実保存Planと現在の評価結果を既存WCAG runtime close-reportへ渡し、実runtime結果と評価ref、評価対象の版、WCAG version/level、criterion ref集合、必要な評価工程・証拠・closureを対応付けてJSON保存する。正式報告Markdownは既存renderer。二段階CAS・別connection・全状態revisionを廃止する。不完全な評価で以前の正式報告を上書きしない。Evaluation Statementでは保存Plan・評価結果・実runtime出力・closureと要求する版/level/scope/criterion集合を照合し、現在の正式評価に合致しなければ生成しない。caller自己申告・偽metadataを証拠にしない。全更新履歴や別DBは不要。

WCAG-EM工程、sample/variation/process、ランダム選択の実結果、現在性、観測probe、HMACの機密locator保護、正式適合主張・EARLの意味は維持する。Contextあり/なし、別評価/別root、source改版、criterion集合不一致、closure不完全、偽候補、実runtime結果不一致、Statement誤生成、保存失敗・再開を既存fixtureで回帰する。削除対象のSQLite固有テストは、formal evaluation/report stateの保存を担う旧契約に限定し、評価結果・証拠の検証へ置換する。browser handoffの開始前安全制御を検証するtest-only SQLite providerは、productionへ配布せず、formal evaluation/report保存にも使わない既存fixtureなので維持する。

### 2026-11-30 P1-14 Partial Evaluation Statement

独立レビュー対象HEAD `6af16be3bdfff9f4b7fb78c3e2c3f8ead22ac7f9` で、Partial Statementの各areaが`not_satisfied_evidence_refs`の部分集合を挙げるだけで、保存済み不適合の説明漏れ・例外対象外の不適合・passing resultの証拠混入を防げない経路を確認した。また、criterion sampleがすべて適合していてもaccessibility-support baselineが言語サポート不足なら正式な不適合が残るため、従前のsample全適合ガードは正当なlanguage Partialを拒否していた。

既存の`materialize_conformance_requirement_results()`が保存済みcriterion結果と正式baselineからPartial対象finding（Success Criterionまたはaccessibility-support）と直接根拠を導出する。Statementは全findingを許容された例外理由に対応付け、area evidenceが各findingの直接根拠であること、language support gapの一致、saved closureとの同一性を検証する。未説明・対象外・根拠不一致はStatementだけをblockし、必要工程を完了した正式report closureは保存可能なまま維持する。Conformance Claim、Partial Conformance、EARLの契約は変更しない。再現・回帰・独立レビュー・CIはPlan 05の本件記録にまとめる。

## 実装5 外部起動・CI入力/結果受渡し（OPS-10）

`qa-workflow/scripts/ci_handoff.py` の `verify`、source ref/build・差分path・成果物ref/hashesの検証、関連 `test_ci_handoff.py` を利用する。直接依頼と外部起動は同じQA意味契約で扱う。指定されたrepository・PR・branch・commit・外部仕様revisionはQA情報源として分析可能。成果物のGit管理や案件選択は外部責務。

- 直接依頼では指定情報源と必要な対象・成果物を使う。CI起動では呼出し側が同等の情報源/版/対象/権限/必要な結果先を供給する。新たな共通設定schemaや監視サービスは作らない。
- 既存ci_handoff入力でsource・差分・必要成果物の確認ができる場合は再利用する。sample CIの分類・列挙対象を全案件共通の要件にしない。未分類差分・不足source・未取得を0件や成功扱いしない。
- 実CI/release/外部Issueサービスの接続・運用受入は対象外。リポジトリ内のci_handoff、既存mock/fixtureで必要な入出力、権限・結果不明・未接続時の扱いを検証する。未対応接続は作らず直接利用を妨げない。

## 検証・完了条件

- `test_qa_operation_claim.py`、`test_context_artifact_store.py`、`test_context_workflow_state.py`、`test_ci_handoff.py`、`test_cross_owner_selection_to_inspection.py`、`test_cross_owner_results_to_reporting.py`、`test_cross_owner_exploration_to_defect.py`、`test_pr32_defect_management.py`、`test_pr32_test_reporting.py`、`test_testware_regression_handoff.py`、`test_workflow_runtime.py`、`test_runtime_workflow_integration.py` を関連変更ごとに個別実行する。WCAG、runner、E2E、直接TCの既存テストは対象Skillの評価資産とruntime全suiteから特定して実行する。
- AT-10/11/12/15/16/17/18/20/21/25: 独立作業、同一正本更新、共有データ操作、結果不明、開始前中断、cleanup失敗、権限不明、未実行・FAIL・retry、母集団漏れ、部分報告、証跡保護を対比する。URL query・console・DOM・trace・報告転載の機密値が通常成果物へ漏れないことと、保護rawがGit追跡・公開対象に入らないことを既存fixture・mock・一時ディレクトリで確認する。
- リポジトリ内のテスト・fixture・mockで直接TC、E2E、非E2E、Regression/Exploration、欠陥候補、統合報告の連携を検証する（05）。実運用接続は要求しない。既存実行安全・raw追跡、独立作業の並行実行、WCAG正式評価の文書・コード整合を完了条件とする。

## 実装結果・検証（2026-11-28）

直接TC/E2E/非E2E実行、raw保護・cleanup・結果不明、既存CI handoff、reportingとowner結果連携を維持した。WCAG正式評価/報告のSQLite依存と不要なCAS/全履歴を除き、実際に保存されたPlan・評価結果・closureを既存runtimeで検証する契約へ同期した。browser handoffの開始前安全制御だけに使うtest-only SQLite providerはproduction保存と分離して維持した。最終差分reviewで見つけた旧claim field、削除済みclaim-provider reason、generic conditional-write/CAS/reservation説明を現行handoff guidance・output template・Markdown rendererから除去し、browser ownerのatomic start/releaseと実際に共有されたresourceのrelease確認を残した。外部runner、owner、issue serviceへの実接続はPlan対象外で未実施。

WCAG runtime contractは19件PASS。非E2E runner、workflow integration、CI handoffを含むruntime suiteは1,415/1,416件PASS。残る `test_real_local_http_status_200_with_wrong_body_fails` はloopback socket bindがsandboxに拒否され、未検証。許可範囲・実接続を広げていない。remote CIはpushをしていないため未実行。

### 2026-11-30 実行raw evidenceと旧機械schema

実際のテスト結果、raw evidence、欠陥情報、cleanup結果、権限・外部副作用の記録は旧schema互換方針の対象外であり保全する。旧機械成果物のschemaを実行Runtimeが読込・変換する必要はない。形式不一致の過去実行artifactから実行結果・cleanup成功を推定・再生成しない。現行実行契約で必要な結果が不足し、再実行が安全かつ必要な場合に限り、担当Skillの現行手順で実施する。機密rawの保護、未実行/FAIL/不明の区別、実際のcleanup確認は維持する。

### 2026-11-30 P1-11 / P1-12 Evaluation Statement整合性修正

レビュー基準HEAD `6c959b809b28d09c12fdcf6a2b6da20fba4a4947` の再現fixtureでは、正式評価結果に `1.1.1=not-satisfied` を含めて報告closureを完了・保存した後、同じevaluation ref/revision・criterion集合のまま呼び出し側のsample/requirement判定だけを全 `satisfied` にすると、修正前RuntimeがFull Evaluation Statementを `generated` とした。保存ファイルのfingerprintは変えていない。

`close-report`へ現在のvariation、complete-process inventory/evidence、accessibility-support baselineとそのrevision/source revision、formal/diagnostic環境、alternate-version結果を渡す現行入力を追加し、既存 `materialize_conformance_requirement_results()` で保存済みcriterion結果から正式判定を導出する。導出結果と入力fingerprintは通常のreport-closure JSONへ保存され、qa-workflowのreadbackでも同じPlan/result/inputから再計算してruntime result・closureと照合する。Evaluation Statementは保存済みclosureを読み直して判定し、呼び出し側が任意の正式判定やclosureを渡しても根拠にしない。根拠が不足・不一致ならStatementをblockする一方、適合未達を含んでも必要な評価・報告工程を完了した正式reportの保存は許可する。

P1-12では、saved evaluation inputsのfingerprint、evaluation ref/revision、product enclosure/scope ref、全scope row/evidence、canonical Planのselected sample/variation/process membership、正式評価時のBaseline ref/source revision、technologies、registered `owner-commitment` sourceを照合する。Statementのscope proseは保存済みproduct scopeを使用し、呼び出し側表示文で評価範囲を拡大できない。scope ref、Baseline、technologies、owner commitment refの個別不一致を局所回帰で確認する。新しい評価DB、履歴管理、承認サービスは追加しない。

修正前の誤生成再現後、現行正式評価の保存・readback・Statement生成を既存WCAG/qa-workflow Runtime経路で確認した。2026-11-30の個別検証は `test_wcag_runtime_contract` 22件、`test_wcag_report_closure_contract` 23件、`test_wcag_handoff_contract` 11件、`test_wcag_formal_contract` 12件、`test_wcag_earl_contract` 6件、`WcagEvaluationArtifactTests` 4件が各PASS。Ruff check/format、変更Runtimeのpy_compile、`git diff --check`も個別PASS。利用可能な独立レビュアーは対象範囲のコード・契約・テストを読み取り確認し、追加findingなしと報告した（レビュアーはテストを実行していない）。commit `8b8e0935a1b17b6b1a5effef9f816299d23f9090` を既存PRへ通常pushし、同HEADの [Code Quality](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46362276899)、[Validate Agent Skills](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46362276789)、[Validate Semantic Output Evals](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46362276809)、[Validate Deterministic Output Evals](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46362276823)、[Codex Harness](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46362276815) はすべて成功した。P1-11/12の修正前後局所検証および同HEAD CIであり、AT-21正式Trigger、独立holdout、実Agent/Judge、AT-22効率比較、Plan 05全体受入の代替ではない。
