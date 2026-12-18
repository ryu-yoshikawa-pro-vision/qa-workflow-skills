# QAワークフロー オーケストレーション詳細

## 目的

複数QA Skillを成果物ベースでルーティングし、開始点、再利用、ブロック中 / 再開、変更伝播、修正先、ワークフロー全体状態を管理します。

工程固有の判断規則は担当Skillを正本とし、本ガイダンスへ複製しません。

## 入力

必須:

- ユーザー要求
- 要求する最終成果物
- 識別可能な対象範囲

利用可能なら情報源、既存QA成果物、案件コンテキスト、進行モード、既知のブロック中 / 残存リスク / `要再検証`状態、正本一覧も使います。

情報源や既存QA成果物がまだないこと自体は`qa-workflow`の起動を妨げません。担当Skillへルーティング後、そのSkillの必須入力を満たさない範囲をブロック中として扱います。

## ランタイム前提

全体ワークフローでは、repositoryの全Skillが同一のAgentクライアント上で利用可能であることを前提とします。

- `qa-workflow`
- `spec-analysis`
- `question-analysis`
- `test-analysis`
- `test-requirement-design`
- `test-condition-design`
- `test-case-design`
- `coverage-analysis`
- `adversarial-review`
- `e2e-test-inspection`
- `e2e-test-implementation`
- `e2e-test-execution`
- `e2e-test-result-analysis`
- `e2e-test-reporting`
- `test-target-inspection`
- `test-execution`
- `regression-testing`
- `exploratory-testing`
- `qa-knowledge`
- `defect-management`
- `e2e-test-selection`
- `feature-analysis`
- `project-context`
- `context-signal-audit`
- `context-rule-synthesis`
- `test-architecture-design`
- `test-condition-analysis`
- `test-evaluation`
- `test-item-analysis`
- `test-management`
- `test-reporting`
- `test-requirements-analysis`
- `testware-execution`
- `testware-implementation`
- `ui-target-analysis`
- `usability-evaluation`
- `usability-inspection`
- `wcag-conformance-evaluation`

Agent Skills Specificationは共通Skill-to-Skill呼び出しAPIを規定しません。本ワークフローは、Agentクライアントが必要なSkillを追加で読み込み / 利用できる実装で動作することを前提とします。

必要Skillを利用できない場合は、そのSkillの責務を別Skillへ肩代わりさせず、必要範囲をブロック中として扱います。

## 工程固有ロジックの正本

| 工程固有ロジック                                            | 担当Skill                    |
| ----------------------------------------------------------- | ---------------------------- |
| 案件共通のQA意味情報・DEC/ASMの管理                         | `project-context`            |
| 単一sourceから中立signalを抽出・訂正・再利用                | `context-signal-audit`       |
| 複数workflowの横断法則・差異条件・候補run                   | `context-rule-synthesis`     |
| 製品機能ID / 情報源母集団 / 開発差分分類                    | `feature-analysis`           |
| 現在有効な仕様根拠の解決                                    | `spec-analysis`              |
| UI構造・画面・操作・状態・遷移、human editing               | `ui-target-analysis`         |
| 不明点分類 / 回答正規化                                     | `question-analysis`          |
| QA要求 / 品質目標 / 合意状態                                | `test-requirements-analysis` |
| テストレベル・タイプ・方式・環境の全体設計                  | `test-architecture-design`   |
| QA計画 / 開始・終了基準 / 進捗・差異 / プロジェクトリスク   | `test-management`            |
| プロダクトリスク / リスクマトリクス / 設計深度              | `test-analysis`              |
| テスト要求粒度 / 上流閉鎖                                   | `test-requirement-design`    |
| テストアイテム候補                                          | `test-item-analysis`         |
| テスト条件候補                                              | `test-condition-analysis`    |
| カバレッジ基準 / カバレッジ項目 / テスト技法                | `test-condition-design`      |
| 詳細テストケース / 期待結果の根拠の具体化                   | `test-case-design`           |
| E2E自動化対象の選定・理由・履歴                             | `e2e-test-selection`         |
| 生きたテスト対象のUI情報・ふるまい収集 / 管理               | `test-target-inspection`     |
| AIによる詳細TC実行・期待結果比較・結果記録                  | `test-execution`             |
| 非E2E testware実装・静的 / 軽量検証                         | `testware-implementation`    |
| 非E2E testware runner・実行結果・cleanup                    | `testware-execution`         |
| カバレッジ / 閉鎖性 / ギャップ                              | `coverage-analysis`          |
| 独立レビュー / 重大度                                       | `adversarial-review`         |
| E2E対象、repo / 実対象の事実、実装可能性、安全条件          | `e2e-test-inspection`        |
| Playwright E2Eコード変更、静的 / 軽量検証                   | `e2e-test-implementation`    |
| 実行安全確認、準備、Playwright実行、構造化結果、cleanup     | `e2e-test-execution`         |
| 実行事実からの原因分析、追加証拠要求、修正routing           | `e2e-test-result-analysis`   |
| 検証済み結果の人間向け報告                                  | `e2e-test-reporting`         |
| Regression baseline / membership / Run selection / Activity | `regression-testing`         |
| Charterに沿った探索・owner不明hypothesisの実対象調査        | `exploratory-testing`        |
| QA knowledge candidate triage / entry lifecycle / lookup    | `qa-knowledge`               |
| 欠陥候補 / 外部Issue引継ぎ / 修正確認依頼                   | `defect-management`          |
| 計画母集団に基づく統合報告snapshot                          | `test-reporting`             |
| QA活動の評価・改善の効果測定                                | `test-evaluation`            |
| ルーティング / ブロック中 / 再開 / 変更伝播 / 完了          | `qa-workflow`                |

### 現在有効な仕様根拠への依存

製品期待挙動の現在有効な仕様根拠が必要な場合は、`spec-analysis`の有効成果物を使用します。

既存`spec-analysis`成果物が対象範囲の現在有効な仕様根拠を十分に解決していない、古い、または競合を残している場合は`spec-analysis`へ戻します。

`qa-workflow`自身は、SPEC / DECISION / ASMの優先関係、バージョン選択、情報源優先順位、仕様根拠の競合解消を行いません。

Project ContextのSection 12 / 13が案件の決定事項・仮定の正本ownerである場合、DEC / ASMのstable IDと履歴は`project_context_ids.py`でmaterialize / validate-historyします。別の正本ownerが明示されている場合はProject Contextへ複製・再採番しません。runtime-v1からの移行順序、UI target package migration、scope ownership normalizationの次工程は`migration_preflight.py`のstatusと`cutover_next_action`を正本とし、Agentがartifact versionやscope readinessから再判断しません。

### 横断コンテキスト分析

単一sourceから得られる事実を後続workflowで再利用する必要があり、有効な既存batchやKnowledgeで足りない場合は`context-signal-audit`へ補助routingします。通常の資料参照、既存batchの再利用、既に確認済みの知識の参照では起動しません。明示要求・保存済みbatchの訂正にも対応します。1回のA実行は単一sourceに限定し、別sourceや候補を横断した法則判断はしません。

複数workflowのsignal・候補・Authority・回答・調査・Knowledgeを横断して法則、反例、差異条件を調べる必要があり、有効な既存Knowledge・合意・batchだけでは足りない場合は`context-rule-synthesis`へ補助routingします。通常の複数資料参照、一機能の仕様整理、新機能QA開始という理由だけでは起動しません。明示要求にも対応し、通常のA実行後に自動起動しません。complete 0件batchだけでBを起動せず、必須または明示要求のB実行が変更0件でも`completed_zero_changes` runとreadbackで今回の分析を区別します。

候補は独立仮説として保存し、正式仕様・Product Risk・テスト期待結果にはしません。Authorityの有効性は`spec-analysis`、未解決の仕様質問は`question-analysis`、実対象の調査は既存の`exploratory-testing`や適切なinspection ownerへ戻します。過去回答はQ / UNKNOWN、scope、revision、承認状態と現行Authorityをownerで確認し、回答受領だけで候補を解決しません。Knowledge・Risk・Project Context・defectは各既存ownerのread/lookup、意味的重複確認、承認経路、保存/readbackを使います。

利用者の明示無効は起動しません。非保存指定では新規の永続batch/candidate/run/Knowledgeを作らず、既存成果物の参照や許可された一時分析だけを行います。明示された対象・範囲・必須/補助指定を優先します。未指定時は再利用価値と横断分析の必要性に基づき補助起動し、通常の資料参照では起動しません。有効な既存成果物で足りる場合は再分析しません。補助分析の保存先不明・失敗は分析上の制約として報告し、独立QAを継続します。必須分析は根拠不足・保存不能・検証未達なら該当scopeだけ未完了にします。Aの各試行状態は既存`state.context_signal_attempts`、Bのrun refは`state.context_synthesis_run_refs`へ記録します。第4 storeや独自workflow engineは追加しません。

#### context stateとreadback

許可されたartifact root内のA/B成果物は`context_artifact_store.py`と`context_artifacts.py`の既存3 kind形式を利用します。batchは不変、candidateとrunは担当writerが通常JSONとして更新します。複数候補の同時CAS、全revision履歴、write receiptは要求しません。保存後に実fileを読み、root・artifact ref・正規本文・content hashを照合します。file identityやreadback revisionは読戻した版の識別情報であり、CAS tokenや保存権限・承認証拠ではありません。B requestの初回登録時は開始時candidate・batchを実readbackし、開始inputのprovenanceを固定します。同一runがcandidateを更新した場合は、開始時inputと更新後candidateを別の情報として扱い、run refに対応する更新後candidateの実readbackを確認します。統合・分割では関係する現行candidateと根拠を確認し、個別に更新します。複数fileを一括確定できない場合は部分状態を正確に残し、該当runだけを未完了にします。

`context_workflow_state.py`は必要なworkflow envelopeを通常JSONで読み書きします。必須A/Bの開始前に全`requested_scopes`と開始時のrequest contractを登録し、`context_signal_attempts[]`と`context_synthesis_run_refs[]`に要求対応、実scope、batch/run refs、状態、再開条件を記録します。Context Aは元source・requested/assigned range・観測条件を維持し、実行後に分かったsource版だけを根拠付きで具体化します。Context Bは開始時operation input、requested scope、target batch refsをrunと照合し、candidate更新後はsnapshot/current readbackをそのrunへ対応付けます。開始時inputを更新後の値で書き換えず、旧物理revisionの再取得を要求しません。古いrequest contractを再送して具体化済みstateを巻き戻しません。

run refの`completion_verified`は、当該runの必要readback・完了条件をRuntimeが確認した後にrun単位で記録します。要求groupのsource×scope coverageやworkflow全体が未完了でも、個別runの検証済み履歴を保持できます。groupの未達を完了扱いする記録ではありません。後続runが同じcandidateを更新した場合も、検証済みrunの保存済み完了はrun ref/revision/hashで保持し、旧candidate revisionを再取得できないことだけで過去完了を取り消しません。最終workflowのowner verifierは、同じworkflow stateから完了記録を読み、workflow/request/run ref・revision・content hash・mappingを現在のrun readbackと照合して、この検証済みrunの過去完了を利用します。呼び出し側の自己申告だけでは検証を省略しません。完了記録がないrunはcurrent candidateを含む必要なreadbackで確認します。この記録は現在のcandidate採用・currentnessを保証しません。過去runの完了、要求groupの完了、現行candidateの有効性は別々に判断します。

最終gateは開始時の全必須要求、最終`requested_scopes`、実batch/run、scope mapping、owner検証、保存成果物と実readbackを照合します。補助scope・過去run・別workflow/rootの証拠は必須完了に数えません。result不明、要求漏れ、source不一致、partial/failed scan、保存不一致は該当scopeだけ未完了です。通常JSON stateには追加の全履歴や書込競合防止を求めません。同じworkflow envelopeは一人の担当writerが更新し、別作業は別fileへ分離します。

### その他の工程固有ロジックへの依存

- プロダクトリスクの採点が必要 → `test-analysis`
- テスト要求の粒度判断が必要 → `test-requirement-design`
- BVA / Pairwise / 状態遷移等の具体カバレッジ判断が必要 → `test-condition-design`
- テストケースの期待結果の根拠 / 具体性判断が必要 → `test-case-design`
- カバレッジ判定が必要 → `coverage-analysis`
- 重大度付き独立レビューが必要 → `adversarial-review`

currentな画面名称・到達方法・操作可能性・観測可能性が必要なら、必要範囲を`test-target-inspection`で実対象確認してから設計Skillへ戻します。既存のテスト対象資料は補助情報として再利用できますが、資料やrepoだけで今回のcurrentnessを判定せず、実対象の挙動を期待結果の仕様根拠にしません。詳細TCの実操作・比較が要求された場合だけ`test-execution`へ進みます。

## 成果物チェーン

```text
現在有効な仕様根拠
  ↓
テスト要求
  ↓
テスト条件
  ↓
カバレッジ項目
  ↓
テストケース
  ↓
カバレッジ分析
```

プロダクトリスクは深度・優先度の横断入力です。反証レビューは各成果物層に適用できます。

## testware / E2E要求時の分岐

すべてのSkillを固定順に実行しません。要求成果物と有効な成果物から必要な依存だけを選びます。

- 生きたテスト対象の情報収集・更新・鮮度確認だけが必要 → `test-target-inspection`
- 設計前にcurrentな対象情報が必要 → `test-target-inspection` → 必要な設計Skillへ戻る
- `test-item-analysis` / `test-condition-analysis`は候補分析だけを担当し、正式な要求・条件設計は`test-requirement-design` / `test-condition-design`へrouting
- 非E2Eのtestware implementation / runner execution → `testware-implementation` / `testware-execution`
- 詳細TCをAIが今回runとして実行・観測 → `test-execution`
- どの業務経路・機能をE2E自動化するかの選定 → `e2e-test-selection`。再利用できるcurrent選定結果がなければ選定し、選定済み対象だけを`e2e-test-inspection`へ渡す。TC直接指定、既存E2E実行のみ、有効な選定結果がある場合は選定を再実行しない
- repoへ残すPlaywright E2Eのinspection / 実装 / 正式runner実行 → 既存の`e2e-test-inspection` / `e2e-test-implementation` / `e2e-test-execution`

- 詳細TCからE2E実装: `e2e-test-inspection` → `e2e-test-implementation` → `adversarial-review`（対象: `E2E実装`） → `coverage-analysis`（対象: `TC → E2E実装`）
- TCなしの明示E2E対象 / 既存E2E更新: 確認済みinspection情報がなければ `e2e-test-inspection` → `e2e-test-implementation`。E2E対象選定が要求されない限り`test-analysis`を必須にせず、TC生成のためだけに`test-case-design`へ戻さない
- 既存E2Eの実行だけ: `e2e-test-execution`から開始できる。実行安全条件を確認できない場合だけinspectionへ戻す
- 設計からE2E実行: 既存の設計経路 → `e2e-test-inspection` → `e2e-test-implementation` → E2E実装のreview / coverage → `e2e-test-execution`
- 実行異常、未実行、run-level error、cleanup失敗 / 未確認、明示分析要求がある場合: `e2e-test-result-analysis`。正常runかつ分析要求なしなら省略できる
- 追加実行が必要な場合: result-analysisはPlaywrightを直接起動せず、仮説・取得証拠・範囲を示して`e2e-test-execution`へ戻す
- 確定済み結果の報告だけ: `e2e-test-reporting`から開始できる。reportingは原因再判定や仕様再解釈をしない

`e2e-test-inspection`、`e2e-test-implementation`、`e2e-test-execution`等のPlaywright固有契約は各Skillを正本とし、本Skillへ複製しません。

## 状態と完了

状態表の一意性はSkill名ではなく`(Skill, 対象 / 実行範囲)`で判定します。複数用途Skillの正規対象は次です。

| Skill                | 正規対象 / 実行範囲                                  |
| -------------------- | ---------------------------------------------------- |
| `test-analysis`      | `テスト分析` / `E2E対象選定`（旧成果物の読取互換）   |
| `coverage-analysis`  | `テスト設計` / `TC → E2E実装` / `E2E実装 → 実行結果` |
| `adversarial-review` | `テスト設計成果物` / `E2E実装`                       |

単一用途Skillの対象欄は空欄にできます。開始Skill、最終Skill、`question-analysis`回答後の再開Skillが複数用途Skillなら対象 / 実行範囲も必須です。

追加した複数用途Skillの正規対象:

| Skill                  | 正規対象 / 実行範囲                                                |
| ---------------------- | ------------------------------------------------------------------ |
| `regression-testing`   | `baseline / membership` / `Run計画` / `Run結果更新` / `履歴参照`   |
| `exploratory-testing`  | `exploration` / `investigation`                                    |
| `qa-knowledge`         | `triage` / `create / update` / `revalidation` / `lookup / history` |
| `usability-inspection` | `general` / `scoped` / `formal-handoff`                            |

単独baseline、Regression membership、Run計画、履歴参照だけなら`regression-testing`から開始できます。manual / E2E実行まで要求されたRegressionは`qa-workflow`が全体を追跡し、`regression-testing`と既存execution Skillを接続します。変更影響候補 / Product Riskは`test-analysis`、Regression Run selectionは`regression-testing`の責務です。

Explorationは未知領域のCharterベース探索、Investigationは既存ownerで解けないsymptom / hypothesisの実対象検証に限ります。current UI収集、既知TC実行、E2E failure分析は既存ownerへ直接送ります。

`qa-knowledge`はknowledge lifecycle要求の入口です。既存knowledgeを入力に使うだけならgatewayにせず、candidateが仕様 / Risk / current UI / formal designへ属する場合は正本ownerへ戻します。

要求された成果物 / workflowの担当Skillが自身の完了条件を満たし、対象scopeに未解決の`ブロック中` / `要再検証`がなく、必要な追跡性とcurrentness確認が閉じている場合に完了できます。実操作を含む場合は、必要なcleanupとunresolved stateも閉じていることを確認します。全E2E結果のPASSは共通条件ではありません。

工程固有の完了条件は担当Skillを正本とし、`qa-workflow`へ複製しません。要求内容に応じ、次を条件付きで確認します。

- 新規・改修のテスト設計を要求する場合だけ、仕様根拠、Risk、TR、TCN、TC、coverage等の該当契約を要求します。
- E2Eを要求する場合だけ、E2E実行・分析・報告・cleanupの該当契約を確認します。
- Regressionは`regression-testing`、Exploration / Investigationは`exploratory-testing`、QA Knowledgeは`qa-knowledge`の完了条件を正本とします。
- Project Contextの意味情報・DEC/ASM、機能ID、QA要求・方式・計画、E2E選定、欠陥、統合報告、活動評価は各担当Skillの完了条件を正本とします。機械検証対象に登録されたowner scopeはowner verifierで検証します。意味判断だけのSkillは`semantic_scopes`として記録し、generic owner verifierが未登録という理由だけで完了を妨げません。

要求された分析・報告と安全なcleanupが完了し、追加修正が要求されていなければ、FAILを含む実行結果でも完了できます。

## 共通の扱い

### `対象外`

ユーザー、案件コンテキスト、または現在有効な対象範囲から外れる根拠がある場合に使用します。低プロダクトリスクだけを理由に使用しません。

### `別テストレベル`

現在レベルでは適切に検証できず、より適切なテストレベルを説明できる場合に使用します。

### `残存リスク`

対象範囲内だが意図的に未カバーとする場合に使用します。理由、関連プロダクトリスク、未カバー内容を明示します。

### `ブロック中`

必要な仕様根拠、重大な矛盾、必須入力不足等により、妥当な設計判断を確定できない範囲に使用します。

工程固有の扱い（例: `成立不能`、`重複`）の詳細条件は担当Skillを正本とします。

## 継続管理workflowのproduction helper checkpoint

`qa.workflow_state_root`は必要な継続workflowのJSON envelope rootです。Regression Activity、Exploration Session、通常QA成果物の汎用history rootではありません。既存artifactはProject Contextの既存QA成果物欄または要求で渡されたdirect ref / 明示rootから解決し、入口がないhistoryは推測しません。

### workflow開始 / resume

継続workflowでは`artifact_graph.py`の`canonical_state_path`、`create_workflow_state`、`read_workflow_state`、`write_workflow_state`で通常JSON stateを扱います。workflow_refごとのidentity、symlink/path安全、初回create-if-absent、保存後の実体readbackを確認します。`write_workflow_state`は同一writer用の通常保存で、CAS・履歴・同時writer保証として扱いません。`compare_used_context`は実際に利用したContext stable keyだけを比較します。固定root scanが要求される場合は`scan_fixed_root`を使い、scan failure/truncationをcomplete扱いしません。通常QA成果物やContextが無いことだけで独立作業をblockしません。

### UIテスト対象分析

UI構造・画面・操作・状態・遷移を分析し、継続利用する`ui-target-v1` packageを作成・更新する要求は`ui-target-analysis`から開始します。単一表に収まる小規模な対象でも、継続利用・更新する目的があれば独立packageを使います。package作成や構造理解だけが要求されている場合、`test-analysis`以降へ自動進行しません。`ui-target-analysis`は既存writerとhelperを利用し、single writer、必要な履歴、migration、`ui-target-v1`互換性を維持します。期待仕様、Authority、US / UC / Behavior / AC、UNKNOWNの正本は`spec-analysis`です。UI構造、画面観測、repository factを期待仕様のAuthorityへ昇格しません。

- packageに未解決事項があり回答整理も要求された場合は`question-analysis`へ進みます。正式回答は対応するUNKNOWN IDを保持して記録し、`spec-analysis`へ戻ってcurrent UNKNOWNとpackageを更新してから後続を再開します。暫定回答を正式なDECISIONへ昇格しません。
- packageが既にあり、不明点への回答を反映する要求は、`question-analysis`の解消処理後に`spec-analysis`で期待仕様を更新し、`ui-target-analysis`で必要なUI packageを再開します。回答済み論点は根拠がcurrentな間は再質問しません。
- repository調査は補助入力として`spec-analysis`のRepository確認へ記録し、UI構造の分析は`ui-target-analysis`へ渡します。repository factを仕様Authorityへ昇格したり、implementation gapを仕様変更として扱ったりしません。
- current live UIの表示・到達性・実画面状態を観測する要求は`test-target-inspection`へ進みます。repositoryを読むだけの調査はこのSkillへrouteしません。
- 保存済みFigma / screenshot等の画面資料をbrowser操作なしでUI/UX評価する要求は`usability-evaluation`へ進みます。live browserで使用性、focus、responsiveを観測する要求は`usability-inspection`へ進みます。WCAG 2.xと適合レベルを指定したformal評価は`wcag-conformance-evaluation`へ進みます。
- UI仕様理解packageが完成しても、テスト設計が不要ならそこで終了します。ready scopeとblocked scopeが混在する場合、packageの`scope_readiness[].blocking_unknown_ids[]`だけを`question-analysis`へ渡し、独立してreadyなscopeの進行をUNKNOWN総数だけで停止しません。

### WCAG formal evaluation state

WCAG canonical Plan、evaluation inputs、scope/source refs、criteria、current results、runtime result、closureを、許可済み評価ディレクトリの通常JSONとして保存・読戻しします。workflow_runtime.pyの`register-wcag-evaluation-plan` / `read-wcag-evaluation-state` / `finalize-wcag-report`は、既存のWCAG runtimeと`artifact_graph.py`の評価固有file contractを利用します。既定pathは`qa/usability/<scope>/<evaluation-ref>/`です。Contextの有効入力があれば利用し、ない場合にfake Context ref/revisionを作りません。

`finalize-wcag-report`は保存済みPlan、current result集合、closure入力を再検証し、ownerが公式`wcag_runtime.py close-report`を実行した実runtime envelopeを同じ保存評価・Plan・criteria・resultsと照合してからreport JSON/Markdownを作成します。Evaluation Statement対象では、closure入力に正式なvariation/process inventory、Baseline、formal/diagnostic環境、alternate-version結果を含め、既存WCAG materializerが保存済みcriterion結果から導出したconformance requirement結果をreport closureへ保存します。report readbackは同じ入力で再計算しruntime結果と照合します。完了済みreportは異なる再実行で上書きせず、不完全な評価は完了にしません。Evaluation Statementは再計算済みの保存結果と評価ref/revision、version/level、scope、Baseline、technology、owner-commitment sourceの対応を確認します。適合未達や正式根拠の未解決はStatementを阻止しますが、必要な報告工程が完了した正式report自体は無効化しません。WCAG評価ファイルの通常保存はSQLite、workflow全履歴、二段階CASを必要としません。必要なbrowser observation handoffには下記の別契約を適用します。

### mutable operation開始直前

独立した読取・分析・ローカル成果物作成に汎用claimを要求しません。同じfileや共有workspaceに複数writerがいる場合は担当writerを一人にし、独立成果物は別pathへ分離します。外部副作用や実際に共有するresourceの操作は担当execution ownerが対象、権限、操作上限、実開始、結果不明時の照会、retry、cleanupを既存契約で確認します。operation identityの二重開始を防ぐ既存owner機能があればそれを使います。既存provider保証が必要なのに使えない場合は危険な操作だけを停止し、その他の作業を続けます。計画metadataだけでpath排他や外部認可を証明した扱いにしません。

### shared resource使用前

共有resourceが実際に対象範囲へ含まれる場合だけ、そのresource ownerが定める隔離、認可、競合防止、結果照会、解放、cleanupを使います。別root・別worktree・別user/dataに分離された作業は独立して進めます。計画上の文字列や能力flagを予約取得・使用許可として扱いません。新たな共通予約providerは作りません。安全な操作制御が存在しない共有外部操作は停止し、その影響する範囲をblockedにします。

### current完了直前 / current成果物再利用直前

利用したProject Context stable keyとsource dependency revisionを、`compare_used_context`を含む既存currentness契約で再確認します。変更・欠落・曖昧さ・helper failureをLLMで補わず、影響範囲を`unresolved` / `blocked` / `要再検証`へ戻します。

## 開始点

要求成果物を作るために必要な、最も早い担当Skillから開始します。

例:

- 仕様整理だけ → `spec-analysis`
- 有効な仕様分析がありテスト重点を決める → `test-analysis`
- 有効なテスト条件 / カバレッジ項目がありケースだけ作る → `test-case-design`
- 成果物チェーンの抜け・閉鎖性を見る → `coverage-analysis`
- 成果物を重大度付きで独立レビューする → `adversarial-review`
- 案件共通のQA目的・用語・業務ルール・環境制約・決定・仮定を整理または更新する → `project-context`
- PR / merge / release / 資料改版から機能IDと変更分類を更新する → `feature-analysis`
- QA活動の目的・品質目標を定める → `test-requirements-analysis`。有効なQA要求があり方式だけ決める → `test-architecture-design`。有効な要求・方式があり計画・進捗だけ扱う → `test-management`
- E2E自動化対象を選ぶ → `e2e-test-selection`
- FAIL / Finding / Observationから欠陥候補・外部Issue引継ぎを扱う → `defect-management`
- 確定済みの複数方式の結果を計画母集団に照らして横断報告する → `test-reporting`。E2E結果だけの人間向け報告は`e2e-test-reporting`
- QA活動を評価し改善の効果を確認する → `test-evaluation`

常に`spec-analysis`から開始しません。

## 既存成果物の再利用

既存成果物は次を軽量確認して再利用します。

1. 現在の対象範囲に適合する
2. 関連上流成果物に対して陳腐化していない
3. 担当Skillの意味上の出力契約を満たす
4. 後続判断に必要な追跡情報がある
5. `要再検証` / ブロック中のまま利用可能扱いされていない

工程固有の妥当性が疑わしい場合は、詳細規則を`qa-workflow`で再評価せず担当Skillへ戻します。

### 開始時の既存成果物確認と再開

依頼を受けたら、担当Skillへ進む前に次を順に行います。

1. 既存のworkflow stateと成果物の置き場（保存先、`qa-state/`など）を最初に読みます。何も無いときだけ新規に開始します。
2. 入力revisionの比較には`scripts/input_revision.py`を使います。`python3 <Skill>/scripts/input_revision.py compare --root <入力のroot> --state <保存先>/input-revisions.json <対象path...>`で比べ、helperが使える場合は自前の補助scriptを書きません。`record`の`--state`は`input-revisions.json`という名前で、保存先（`qa-state/`など）の中に置きます。保存先の外へファイルを書きません。
3. `status`が`same`なら、保存済み成果物を**再利用**し、再生成しません。stateへ「再利用（入力revision同一）」と今回の確認を記録して終えます。
4. `changed`・`added`・`removed`なら、そのpathに依存する成果物だけを`要再検証`にして再実行し、他は再利用します。再利用と再実行の別をstateへ記録し、実行後に`input_revision.py record`で記録を更新します。`no_record`なら新規として扱い、完了後に`record`で記録します。
5. 前回が途中で中断していれば、stateが示す最後に完了した工程の次から再開し、完了済みの工程を最初からやり直しません。中断した事実、再開した工程、引き継いだ成果物をstateへ記録します。

## 既定フロー

```text
spec-analysis
  ↓
question-analysis
  ↓
test-analysis
  ↓
test-requirement-design
  ↓
test-condition-design
  ↓
test-case-design
  ↓
coverage-analysis
  ↓
adversarial-review
```

これは依存関係を理解するための既定経路です。要求成果物と有効な既存成果物に応じて途中から開始・終了できます。

## 進行モード

### `continuous`

既定モード。現在Skillの成果物が次工程へ利用可能で、局所ブロッカーがなければ要求成果物まで継続します。非ブロッカーは可視化したまま進めます。

### `gated`

ユーザーまたは案件コンテキストが指定した場合に使用します。現在Skillの成果物を提示した時点で停止し、次Skillを自動実行しません。

優先順位:

1. ユーザーの明示指示
2. 案件コンテキスト
3. `continuous`

## 不明点・矛盾のルーティング

どの工程でも、下流成果物の妥当性を阻害する未解決事項を発見した場合は`question-analysis`へ送れます。

分類自体は`question-analysis`を正本とし、`qa-workflow`は返されたブロック中範囲、継続可否、再開先をワークフロー状態へ反映します。

一部範囲だけがブロック中なら、妥当性を維持できる他範囲は継続します。

## 修正ルーティング

カバレッジ分析 / 反証レビュー等で欠陥を見つけた場合は、最も早い責任Skillへ戻します。

- 仕様モデル / 現在有効な仕様根拠 → `spec-analysis`
- 不明点 / 仮定 / 期待結果の根拠不明 → `question-analysis`
- プロダクトリスク / テスト重点 → `test-analysis`
- テスト要求 → `test-requirement-design`
- テスト条件 / カバレッジ基準 / カバレッジ項目 → `test-condition-design`
- テストケース → `test-case-design`
- カバレッジ判定自体 → `coverage-analysis`
- E2E対象選定の価値判断 → `e2e-test-selection`。旧`test-analysis`成果物のE2E選定表は既存記録として`test-analysis`（対象: `E2E対象選定`）で読み取り、新規選定には使わない
- currentな実対象UI情報・テスト対象資料の鮮度 → `test-target-inspection`
- E2E対象選定後のrepo構造、Playwright設定、実装可能性、安全条件 → `e2e-test-inspection`
- Playwright E2E実装 → `e2e-test-implementation`
- E2E実装レビュー → `adversarial-review`（対象: `E2E実装`）
- TC → E2E実装追跡 → `coverage-analysis`（対象: `TC → E2E実装`）
- 詳細TCの今回run条件、preflight、実行不足、TC後処理 / cleanup → `test-execution`
- 既存repo Playwright E2Eのrunner実行条件、状態準備、cleanup → `e2e-test-execution`
- E2E実行結果の原因分析 / 証拠不足 → `e2e-test-result-analysis`
- 確定済み結果の報告 → `e2e-test-reporting`
- QA目的・品質目標・合意状態 → `test-requirements-analysis`
- テストレベル・タイプ・方式・環境・データの割当 → `test-architecture-design`
- 計画・開始 / 終了基準・予定母集団・差異・プロジェクトリスク・是正処置 → `test-management`
- 欠陥候補の成熟度・外部Issue照合・修正確認依頼 → `defect-management`。再実行・判定は元の実行Skillへ戻す
- 複数方式の横断集計・取得完全性 → `test-reporting`。元結果の再判定はしない
- QA活動の評価・改善の採用 / 効果測定 → `test-evaluation`。採用された改善の正本改版は各正本ownerへ戻す
- 機能ID・情報源母集団・開発差分分類 → `feature-analysis`
- Project ContextのQA意味情報・DEC/ASM stable key・履歴 → `project-context`

レビューSkill自身や`qa-workflow`が担当層を直接再設計しません。

## 上流変更の伝播

上流成果物の意味が変わった場合は、影響する下流成果物を`要再検証`として扱います。

1. 変更した最も早い成果物を特定する
2. 直接・間接に依存する下流の影響範囲を特定する
3. 影響範囲だけを担当Skillへ戻す
4. 担当Skillで再検証・必要修正する
5. カバレッジ確認が要求される場合は`coverage-analysis`を再実行する
6. 独立レビューが要求される場合は意味が変わった範囲を`adversarial-review`で再確認する

無関係な下流成果物まで全再生成しません。

## WCAG observation handoff

`wcag-conformance-evaluation` がformal sample / criterion / procedureに必要なlive browser evidenceを要求した場合、persistent handoffとresumeをこのSkillが所有します。formal Skillから `usability-inspection` のscriptやassetをimport / 実行せず、inspectionへtyped required scopeを渡してください。Browser/session ownerは `usability-inspection` です。同じsessionの操作を並行させません。

`state.handoffs` は既存 `workflow_ref / schema_version / state` envelopeに追加するpayloadです。`artifact_graph.py`はhandoff identity、期待観測集合、返却結果、closureの整合を導出します。workflow stateは通常のJSONとして保存し、汎用claim・reservation・CASを追加しません。実際の共有browser sessionの開始・解放・排他は担当owner側のatomic controlで行います。ownerが必要なatomic start/releaseとoperation identityの確認を提供できない場合はbrowserを開始せずblockedにします。canonical repository E2EのSQLite providerはtest専用です。

handoff identityはorigin artifact/revisionとartifact-local handoff refの組です。`operation_ref`、expected observation集合、current result集合、lineage、close readinessはhelperが導出します。handoffの開始・終了と必要な共有resource制御をatomic owner controlが確定してからbrowser操作へ進みます。owner resultはimmutable evidence refとcleanup状態を持ち、read-onlyに返します。started operationを同じidentityでbrowser再実行しません。再観測時はformal ownerが新handoff refと`retry_of_handoff_ref`をmaterializeします。

結果をresumeへ返す前に、origin currentness、expected/returned集合、duplicateまたはsupersedes lineage、cleanup、実際に必要だった共有resourceの解放を確認し、owner controlが確定した状態を再読込してからresume可否を判断します。owner controlの失敗や不一致はblockedへ閉じ、再browser実行で隠しません。開始前failureでも副作用開始有無や必要な共有resourceの解放を確定できない場合は、そのoperationをblockedのまま保持します。

## ワークフロー全体状態

- `完了`: 対象スコープ内にブロック中と`要再検証`が残らず、要求成果物の完了条件を満たす
- `部分完了（ブロック中あり）`: ブロック中以外は完了しているが、対象スコープ内に局所ブロック中が残る
- `ブロック中`: ブロック中により要求成果物について意味のある完了範囲を確定できない

## 全体ワークフロー完了条件

要求された成果物 / workflowについて次を満たしたとき`完了`です。

- 要求された成果物 / workflowの担当Skillが、自身の完了条件を満たしている
- 対象scopeに未解決の`ブロック中` / `要再検証`が残っていない
- 必要な追跡性が閉じている
- 必要なcurrentness確認が完了している
- 実操作を含む場合、必要なcleanupとunresolved stateが閉じている

要求内容に応じて、次の条件を追加します。

- 新規・改修のテスト設計を要求する場合だけ、必要な仕様根拠、Risk、TR、TCN、TC、coverage等の契約を確認します。
- E2Eを要求する場合だけ、必要なE2E実行・分析・報告・cleanup契約を確認します。primary / resolved TestCase / retry attemptも混同しません。
- Regressionは`regression-testing`、Exploration / Investigationは`exploratory-testing`、QA Knowledgeは`qa-knowledge`の完了条件に従います。各Skillのdomain完了条件を本Skillへ複製しません。

重大度の詳細条件や残存リスク受容条件は`adversarial-review`を正本とします。

## 要求集合と「省略」

- `workflow state.requested_scopes`は、継続workflowで再開に必要な場合にだけ保存する元要求集合です。各要素は`skill / target / execution_range / requirement`を持ちます。`requirement`は`required`（必須）または`excluded_by_approval`（明示変更・owner判断により対象外）です。対象外行には`scope_change_ref`、`scope_change_reason`、`impact_summary`を付けます。開始時の要求集合は仮targetを含めて保持し、ref具体化で元要求を上書きしません。
- `workflow_runtime.py`へ渡す`started_requested_scopes`はContext A/B以外の機械検証必須scopeについて実行前に確定した独立集合、`requested_scopes`は今回の最終機械検証集合です。開始集合は元依頼・既存計画・既存stateから固定し、最終結果から作り直しません。開始scopeを最終要求から落とす場合は対象・理由・影響を伴う変更記録を要求し、追加には`added`/`reinstated`を要求します。Context A/Bだけの要求では既存context stateの開始要求・実batch/run・readbackが独立照合元となるため、同じ要求を`started_requested_scopes`へ重複記録する必要はありません。Context A/Bの実artifact refへの具体化は既存state mappingとreadbackで照合します。最終runtimeの`workflow_scopes`と`requested_scopes`の双方からscopeが消えても、開始集合との照合で未達を検出します。通常の機械検証scopeで開始集合を取得できない場合は完了不可です。
- Context A/B以外で仮targetを実artifact refへ解決する場合は、final `requested_scopes`に`scope_change_action: concretized`、開始時の`original_target`（nullを含む）、具体的な変更参照・理由・影響を記録します。開始scopeから最終scopeへのmappingは一対一で照合し、`workflow_scopes`の実refとowner検証を通過するまで完了にしません。resume inputの検証も同じmapping契約を使います。
- 要求集合は`workflow_runtime.py`の完了判定に必須の入力です。未宣言・空の集合は完了できません。呼び出し側が「全工程確認済み」と自己申告しても、要求集合の代わりにはなりません。
- 完了判定の対象は要求集合に含めたscopeだけです。QA計画だけ、報告だけ、欠陥だけ、既存成果物を使う途中開始は、要求集合を小さく宣言して表します。qa-workflowは他Skillを推論で追加しません。
- `excluded_by_approval`行は変更参照・理由・影響がすべて具体的な場合に限りscopeを除外できます。`approval_ref`だけ、placeholder、欠落した説明では除外しません。qa-workflowはこれらの欄を実際の利用者によるscope変更、または適用される担当ownerの正式判断から記録します。runtimeは利用者本人性・組織認可を検証せず、認証済み決裁が必要なscopeでは担当ownerの実承認確認を別途満たす必要があります。必要情報が不足すると`scope_change_missing`または`scope_change_incomplete`、approval refだけの場合は`approval_unverifiable`となり、対象scopeは必須のまま残ります。
- 状態値「省略」は、最終要求集合で有効な変更記録により除外したscope、または要求集合に含まれないSkillの行に使います。要求されたscopeが未実行・未完了・未検証のままなら「省略」にはできません。元要求は維持し、除外理由と影響を残します。
- 完了したワークフローに「未開始」の行を残してはいけません（`WF-D004`）。
- `workflow_runtime.py`の出力で、機械検証要求集合に含まれず`workflow_scopes`にあるscopeは`semantic_scopes`として記録され、担当Skillの実成果物と完了条件で判断します。同じSkillでもscope identityごとに機械検証要否が異なり、generic owner verifier未登録という理由だけで意味判断scopeの完了を妨げません。保存済みv2の再開でも要求scope identityを使って同じ区別を検証します。

## 保存済みworkflowの再開（runtime-v2）

- runtime-v2 rootを持つscopeは、`current_structure_state`を担当Skillの構造検証で確認し、そのまま`workflow_scopes[]`へ転記します。
- owner verifier対象のscope（`test-item-analysis`、`test-condition-analysis`、`e2e-test-selection`、`test-reporting`、`test-requirements-analysis`、`test-architecture-design`、`test-management`）は`current_structure_state=null`です。保存済みresultの`verified_owner_scopes`の記録と1対1に対応し、登録Skill、`verified_artifact`（artifact_ref・artifact_revision・content_hash）、保存済み証拠の本文のsha256、targetが一致する場合だけ再開で受理します。
- root以外のscopeに非nullの構造stateがある場合、rootのscopeにnullがある場合は拒否します。v1は従来の検査のままで、新しい完了baselineにしません。
- この照合は保存された記録を信頼する境界の内側の整合性確認です。保存本文・記録・証拠を一式で偽造された場合は検出できません。owner verifierは現行readbackを再取得しないため、古いrevisionの自己整合した組も受理されえます。呼出し側が現行のreadbackを再取得する責務です。

## 品質ゲート

- オーケストレーション以外の工程固有ロジックを再定義していない
- 要求成果物に対して適切な開始Skillを選んでいる
- 有効な既存成果物を不要に再生成していない
- 必要Skillの欠如を別Skillで肩代わりしていない
- ブロック中を必要以上に全体へ広げていない
- 修正を最も早い責任Skillへ戻している
- 上流修正後の影響下流だけを`要再検証`している
- 完了判定が成果物の存在だけでなく状態・閉鎖性・各担当Skillの契約を見ている
- E2E固有の判断を`qa-workflow`へ複製していない

## 出力前自己検証

最終出力前に、実際に利用した入力が本Skillの入力契約を満たし、入力・仕様根拠・判断状態に停止条件へ該当する未解決状態がないか確認します。あわせて、生成したオーケストレーション成果物へ本Skillの出力契約と既存の品質ゲートを再適用します。品質基準は本ガイダンスの既存定義を正本とし、自己検証専用のルーブリックやチェックリストを別定義しません。

確認対象は開始Skill、既存成果物の再利用、ブロック中 / 再開、変更伝播、修正ルーティング、ワークフロー完了判定など、本Skillが所有するオーケストレーション契約に限ります。他Skillの工程固有ロジックを再評価・再設計しません。

1. 実際に利用した入力が入力契約を満たし、停止条件へ該当する未解決状態がないか確認する
2. 生成したオーケストレーション成果物が出力契約と既存の品質ゲートを満たしているか確認する
3. 明白かつ局所的で、新しい工程固有の判断を必要としないオーケストレーション契約違反だけを最大1回修正する
4. 修正後は修正箇所を含めて最終確認する。解消に新しい仕様根拠、上流判断、他Skillの工程固有ロジックが必要な場合は自力で補完せず、既存の停止条件・ブロック中・ルーティングに従う
5. 最終確認後も本Skill自身のオーケストレーション契約違反が残り、既存の停止条件・ブロック中・ルーティングに該当しない場合は、2回目の自動修正を行わず、その成果物を契約適合済み・完成済みとして扱わない。現在残っている契約上の制約だけを明示する

既存の`ブロック中`定義を自己検証の未解消ローカル違反へ広げません。自己検証の実行経緯、修正回数、修正前状態、PASS / FAIL等の評価ログは通常成果物へ出力せず、現在有効な状態と未解消の契約上の制約だけを返します。
