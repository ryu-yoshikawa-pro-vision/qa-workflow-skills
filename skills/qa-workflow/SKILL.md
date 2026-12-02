---
name: qa-workflow
description: 「既存Playwright testを修正して」や既存TCをPlaywrightでE2E化する依頼など、対象選定やinspection根拠が未提示の単独依頼では最初に使用し、範囲・根拠・順序を決めてownerへhandoffする。E2E対象選定・画面inspectionからPlaywright実装・修復・実行までの複合workflow、Regression / Exploration / QA Knowledgeの再利用、局所停止・再開も扱う。対象と観測事実が確定しowner内の実行だけを求める場合はownerへ直接渡す。
---

# QAワークフロー

## 実行契約

1. 本Skillはオーケストレーションだけを担当し、工程固有ロジックを再定義しません。
2. ユーザー要求、要求成果物、対象範囲から最も早い開始Skillを判断します。継続・再開依頼では既存workflow state（存在する場合）と成果物を読み、依頼・source・意味上の依存・現在性から再利用可否を判断します。単発作業にstateを要求せず、stateがない場合は元依頼と実成果物から再開可能な情報を確認します。入力が変わった範囲だけを再実行し、必要な未完了情報だけを既存stateへ記録します。
3. 必要Skillが利用できない、または担当Skillの必須入力が不足する場合は、そのSkillが必要な範囲だけをブロック中として扱います。
4. 上流成果物の意味が変わった場合は、影響する下流だけを`要再検証`へ戻します。
5. Skillを参照するときは正規Skill名を使い、番号だけの参照は使用しません。
6. 開始点、再利用、ブロック中 / 再開、変更伝播、修正ルーティング、ワークフロー完了判定の詳細が必要な場合は`references/guidance.md`を読みます。
7. 案件固有情報を新規整理する場合は必要に応じて`assets/project-context-template.md`を利用できます。
8. ワークフロー状態を明示する必要がある場合だけ`assets/workflow-state-template.md`を使用します。
9. 同一Skillを複数用途で使う場合は、状態を`Skill + 対象 / 実行範囲`で識別し、開始・最終・再開の対象も正規値で保持します。
10. Project ContextのQA意味情報・DEC/ASM、機能ID、QA要求・方式・計画、欠陥・統合報告・活動評価は各担当Skillへroutingし、本Skillで工程固有の判断をしません。`workflow_runtime.py`は機械検証が必要な登録scopeだけを検証します。その他のscopeは担当Skillの実成果物・意味上の完了条件をqa-workflowが元依頼と照合し、未登録を理由に一律blockedへしません。
11. E2E固有のlocator、Playwrightコード、実行command、原因分析、報告再解釈は担当E2E Skillへ委譲します。本SkillはE2Eを要求しない既存経路も維持します。
12. ワークフロー完了と全E2EテストPASSを同一視しません。必要な実行・分析・報告・cleanup確認・再検証が完了しているかで判定します。
13. 最終出力前に、入力・停止条件・成果物を本Skillの契約に照らして確認します。明白かつ局所的で工程固有判断の不要な違反のみ1回修正し、修正箇所も再確認します。根拠不足や他Skill固有の問題は補完せず既存停止・ブロック・ルーティングに従います。残存違反は完了扱いせず制約を示し、自己検証の経緯・回数は出力しません。

## 横断コンテキスト分析

- 利用者が無効化した場合はA/Bを起動しません。非保存指定がある場合は新規永続成果物を作らず、既存知識の参照と許可された一時分析だけを行います。明示された対象・範囲・必須/補助の指定はそのまま適用します。
- 通常の資料参照ではA/Bを起動しません。未指定でも、後続workflowで再利用する価値がある単一sourceの観察が必要なら`context-signal-audit`（A）を補助として起動します。複数source/workflowの法則、反例、差異条件を分析しないとQA判断が不足する場合は`context-rule-synthesis`（B）を補助として起動します。
- 有効なKnowledge・過去合意・既存batchの参照で足りる場合は再分析しません。Aの後にBを無条件起動しません。分析がなければ必須成果物を成立させられない場合だけ、開始前に必須scopeとして登録します。
- 両Skillの候補は仮説であり、期待仕様・正式Product Risk・テスト期待結果へ昇格させません。Authorityは`spec-analysis`、未知事項は`question-analysis`、調査は対応する既存調査ownerへ渡します。
- 補助分析の保存先不明・失敗は、その分析の制約を示して独立したQAを継続します。必須分析の根拠不足・保存不能・検証未達は該当scopeを未完了にします。単体利用でも担当Skillの既存保存・readback・owner検証契約を守ります。
- A試行とB run refは既存workflow stateへ記録します。指定されたrootにOS権限でアクセスできる場合、通常保存は既存ファイル操作で行い、専用認証hostや保存ごとの承認を要求しません。root不明・書込権限不足・必要な共有/外部owner認可の不足は該当scopeだけを未完了にし、独立した調査を続けます。

## 決定論的runtime統合

本Skillは工程固有generatorを再実装せず、対象scopeが1件以上ある場合だけ担当Skillのruntime dispatch結果を統合します。scope 0ではruntimeをdispatchせず、既存のworkflow契約を維持します。統合するMachine Runtime Input / ResultとMachine Entityは、Skill名・runtime unit・Model Key・stable ID・fingerprint・freshnessを持つ機械証拠です。

`workflow_runtime.py`へのnormalized inputは、既存workflow stateと同じcanonical UUIDの`workflow_ref`を必須で渡します。Result payloadも同じ値を返し、別workflowのevidence混在を許しません。
`workflow_runtime.py`へ渡す`started_requested_scopes`は実行前に確定した機械検証必須scopeの独立した開始集合、`requested_scopes`は今回の最終判定集合です（各要素は`skill / target / execution_range / requirement`）。開始集合は元依頼・既存計画・既存workflow stateから作り、最終集合から再構築しません。Context A/Bだけの要求は、既存context stateの開始時要求mappingと実batch/run readbackを独立照合元として使えます。他の機械検証scopeで開始集合を確認できない場合は完了判定を通しません。最終集合から開始scopeを削除するには対象・理由・影響を伴う明示変更記録が必要で、追加scopeにも既存の`added`/`reinstated`契約を適用します。Context A/Bの仮targetから実artifact refへの具体化は、既存context stateの要求mappingとreadbackで照合します。元要求は削除せず、対応がない要求を黙って落としません。再開条件は`references/guidance.md`の「要求集合と「省略」」に従います。要求外のSkillを推論で機械検証へ追加せず、状態値「省略」は明示された要求範囲に対してだけ使います。

Context A/B以外の開始scopeも、仮targetから実artifact refへ具体化する場合は、最終要求行に`scope_change_action: concretized`、開始時の`original_target`（nullを含む）、具体的な変更参照・理由・影響を記録します。開始要求から最終scopeへの対応は一対一で、最終`workflow_scopes`にある実refとowner検証結果も一致する必要があります。

context A/Bが必須scopeに含まれるworkflowでは、最初のcontext処理前に同じ`workflow_ref`・指定artifact rootで`context_workflow_state.py register-requested-scopes`を呼び、開始時の全要求集合とA/Bの要求契約を既存stateへ保存します。既に初期stateへ保存済みなら同一内容の登録を再利用します。A契約には元source ref、既知ならrevision/hash、要求範囲、観測条件を、B契約には開始時のoperation input、analysis scope、target batch refsを固定します。識別可能な未確定要求は開始contractと元`request_scope`を保持したまま、他要求のattempt/run後でも既知情報を具体化できます。Aの取得で判明したsource版/hashは、元の要求identityを維持したworkflow state更新でcontractへ具体化し、保存後に読み直して確認します。Bの要求には同一workflow・同一artifact rootのrequired A attemptで保存され、ref/revision/hashを独立readbackしたbatchだけを後から追加できます。既存の開始条件を維持し、source置換、scope/range縮小、観測/調査条件変更、確定済みversionの上書きは拒否します。古い開始contractの再送は現在の具体化を巻き戻しません。A attemptの`request_scope`、B run groupの`request_scopes`と各runの開始時input/target snapshotには開始時の元scope identityを残し、仮targetを実refへ具体化した後はstateの要求mappingと実readbackに対応するartifact scopeを最終`requested_scopes`と`workflow_scopes`へ渡します。

同じ必須context workflowの最終runtime inputには、`context_workflow_state_root`を`requested_scopes`と`workflow_scopes`とは独立して渡します。runtimeはこのrootから開始時の要求を再読込し、最終入力からA/Bの要求・scope・state参照がすべて落ちていても未完了にします。共通workflow runtimeでこのfieldは任意なので、Context A/Bを使わない単体・補助実行には追加しません。最終gateは開始要求、永続attempt/run group、最終scope集合を一体で照合します。補助実行と過去履歴は必須要求の充足に数えません。

runtimeの`can_complete`はオーケストレーションの要約であり、下流のsemantic coverage、実行結果、報告、cleanup確認を置き換えません。`current`でない上流Entityやruntime結果は再利用せず、変更があれば依存fingerprintから影響対象だけを`要再検証`へ伝播します。

### UIテスト対象分析とscope readiness

UI構造・画面・操作・状態・遷移を分析し、継続利用する`ui-target-v1` packageを作成・更新する要求は`ui-target-analysis`へroutingします。既存writer、validator、runtime、共通helperを再利用し、single writer、履歴、migration、`ui-target-v1`互換性を維持します。期待仕様、Authority、US / UC / Behavior / AC、UNKNOWNは`spec-analysis`が所有します。repository factや実装状態から期待仕様を推定しません。

package作成・更新後は必ず`ui_target_package.py inspect`を実行し、`current_scope_ids[] / ready_scope_ids[] / blocked_scope_ids[]`をそのまま使います。current UNKNOWN全件や手作業で選んだscope集合からready状態を推定しません。

- migrationが必要なartifactでは`migration_preflight.py`の`migration_status / cutover_next_action`に従い、runtime-v2 cutoverを固定Skill順で先に完了します。TCDの内部phaseは同Skillの`runtime_v1_cutover.py phase=resume`へ委譲します。
- 既存downstreamにscope ownershipがなく、migration preflightが`scope_ownership_baseline_required`を返した場合は、全current scopeがreadyの時だけ全scopeを含む初回TRD→TCD→TC normalizationを実施します。blocked scopeへownershipを推測配分しません。
- `ready_scope_ids[]`が1件以上なら、ready scope全件を一括handoffし、test-analysis→TRD→TCD→TC→coverage-analysisを1回ずつ進めます。blocked scopeをhandoffへ含めず、同一Skillをscopeごとに重複dispatchしません。
- `current_scope_ids[]`がnon-emptyで`ready_scope_ids[]`が空なら全scope blockedです。empty batchやdownstream runtimeを起動せず、最後に完了したbaselineを保持し、question-analysis等の必要な回答先とresume先だけをworkflow stateへ残します。
- `current_scope_ids[]`が空なら全scope retireです。全blocked経路へ戻しません。既存baselineがあれば`downstream_state.py`でterminal deletionを導出し、owner generatorのdeletion-only path、coverage-analysis、通常のqa-workflow final gateを通します。bindingがない初回workflowは削除runtimeなしでpackageをcompleteにできます。

previous downstream stateはcurrent workflow stateの`last_completed_qa_workflow_artifact` bindingからだけ復元します。local filesystemでは`artifact_graph.py`のexact historical revision readbackを行い、Markdown SHAとworkflow_refを検査してから`downstream_state.py`へ渡します。能力フラグやraw artifactの最新値だけでprevious baselineを選びません。

通常のblocked scopeは`scope_refs[]`に交差するEntityだけをinactiveへ移し、last-active snapshotをhelper出力どおり各generatorへ渡します。inactive自身はcurrent Entity / runtimeへ含めず、それだけでready scopeを停止させません。retired scopeはsemantic ownerのreuse / deletion判断とgenerator適用stateをhelperで照合するまで解決済みにしません。再ready時はEntity history / materialize historyをsemantic identityの比較とstable ID復元に使います。

candidate qa-workflow artifactの`verify_runtime_evidence.valid=true`とruntime payloadの`can_complete=true`を確認した後にだけbaselineを保存します。baseline artifactはcontent-addressed immutable snapshotとして保存し、完全なreadbackを確認した後にworkflow stateのbaseline bindingを通常JSONで更新・readbackします。同じworkflow stateは担当writer一人が更新します。失敗・blocked・unresolvedでは直前のbindingを保持します。

### 最終runtime evidence gate

最終成果物の直前にqa-workflow-local `scripts/runtime_contract.py`の`operation=verify_runtime_evidence`へ、実際に使用したcanonical normalized inputとcandidate成果物全文を渡し、`partial_rerun=false`かつ`previous_artifact_markdown=null`に固定します。qa-workflowは自Skill Entityをcarry-forwardしません。`workflow_runtime.py`の前に、runtime-v2 rootを持つscopeの担当Skill verifierを実行し、`valid=true`で返った`current_structure_state`を変更せず`workflow_scopes[]`へ転記します。owner verifier対象のscopeは構造stateを返さず`current_structure_state=null`のため転記せず、`workflow_runtime.py`の`verified_owner_scopes`の判定に委ねます。stateやexpected Entityを組み立てません。最終gateの`valid=false`は既存の最大1回の局所修正・最終確認契約へ統合し、未解決なら完成扱いしません。`verify_runtime_evidence`は`workflow_runtime.py`のworkflow全体検証を置き換えず、両方を実行します。

### 新設Skillのowner verifier

機械検証を必須とするrequested scopeのうち、runtime-v2 rootを持たないscopeは`owner_verifiers.py`に登録されたowner validatorが保存済み成果物を検証できた場合だけ`verified_owner_scopes`になります。通常Markdownの相談・分析は機械scopeとして要求せず、担当Skillの実成果物と完了条件で判断します。同じSkillでも、機械JSON成果物を要求したscopeだけowner verifierを通します。登録済みownerは`test-item-analysis`、`test-condition-analysis`（保存本文のhash、owner validator、source currentness）、`e2e-test-selection`（owner validator、保存本文のhash）、`test-reporting`（入力からの再計算との一致、完全性、currentness）です。F 3 Skillの`test-requirements-analysis`・`test-architecture-design`・`test-management`も登録済みで、canonical JSON packetの保存本文を`validate`・`validate_readback`・`impact`・`completion_check`で検証します。`context-signal-audit`はcanonical batch、current source、要求範囲に対するreadback batchの和集合を検証し、`context-rule-synthesis`はrun identity、現行candidate refs、直接根拠、handoffと必要な保存readbackを検証します。検証済みrunは保存済みworkflow stateの完了記録とrunのidentity・revision・hash等を照合した場合に限り、履歴上の完了を再利用します。現在の候補採用可否は別途確認します。Context 2 Skillのowner verifierは必要なreadbackと保存済みstateを照合し、専用providerへの接続を要求しません。通常の指定root保存はローカル実filesystem上の保存/readbackを含むテストで確認済みですが、運用rootは未指定で、共有writerと外部owner認可は未検証です。未検証・stale・未完了は完了扱いしません。

機械検証scopeの証拠は`normalized_input.owner_verification`に、保存境界がhashした**保存本文そのもの（JSON文字列）**で渡します。runtimeは構造化入力を並べ替えるため、構造化データではhashの元のbytesを保てません。本文のhash、ownerのvalidator、source currentnessのどれかが確認できない、ownerのscriptが無い・失敗する、scopeのtargetと成果物のrefが違う場合はその機械scopeを未検証のままにし、自己申告の`verified`や`can_complete`は証拠になりません。`requested_scopes`のscope identityが機械検証境界です。同じSkillの別scopeでも、この集合に含まれない通常相談・意味判断scopeは`semantic_scopes`に記録し、generic owner verifierの登録有無にかかわらず担当Skillの実成果物と完了条件で照合します。保存済みv2の再開も同じscope identityで機械検証scopeと意味scopeを区別します。fixtureだけでは運用rootの権限や外部owner認可を証明しません。
requested scopeとのidentityが一致しないscopeは、Skill名がowner verifier登録済みでもこのruntimeから機械検証しません。意味判断scopeは担当Skillの成果物・完了条件と元依頼で判定し、混合workflowでは機械scopeの結果と合わせてqa-workflowが全体を照合します。
保存済みv2 workflowを再開するときは、runtime-v2 rootのscopeの`current_structure_state`を従来どおり検証します。owner完了scopeは`current_structure_state=null`で、保存済みresultの`verified_owner_scopes`の記録と1対1に対応し、登録Skill、記録の`verified_artifact`（artifact_ref・artifact_revision・content_hash）、保存済み証拠の本文のsha256、targetが一致する場合だけ受理します。root以外のscopeに非nullの構造stateがある場合、rootのscopeにnullがある場合は拒否します。v1は従来の検査のままで（owner scopeのnullは従来どおり拒否）、新しい完了baselineにしません。この照合は保存された記録を信頼する境界の内側の整合性確認で、保存本文・記録・証拠を一式で偽造された場合は検出できません（残る制約）。

## 継続管理workflowの決定論的処理

必要なpersisted workflowでは、許可された`qa.workflow_state_root`と`workflow_ref`に対応する通常JSON envelopeを`artifact_graph.py`で作成・読取・更新します。Contextに有効なstable keyがあれば今回使う値だけcurrentness確認に利用し、Contextが無い場合は必要な情報を依頼や既存成果物から受け取ります。全案件の初期化、案件登録、SQLite DB、全更新履歴は前提にしません。

通常の独立読取・分析・成果物保存をclaimやreservationで止めません。同じ正本は担当writerを一つにし、別scope・別fileへの作業を並行して必要な結果だけ統合します。実際に共有するresourceや外部副作用には、そのownerが提供する認可、idempotency、開始、結果照会、cleanupの保証を適用します。保証が無い危険な操作は止めますが、独立作業は継続します。既存helperの能力フラグやstate書込は外部実行の安全証拠として扱いません。

Context A/Bを必須scopeとして使うときは、元の要求・対象・範囲を開始前に保存し、batch/runの実scopeと要求対応、currentな根拠、実際の保存成果物を最終gateで照合します。最終入力から必須scopeが消えても開始時の要求から未達を検出します。A/Bが不要な通常workflowでは横断分析やstate作成を要求しません。WCAG formal reportは評価ディレクトリの通常JSON/Markdown契約を使い、browser observation handoffには別途そのownerの安全契約を適用します。

## インターフェース

- **入力**: ユーザー要求、要求する最終成果物、識別可能な対象範囲。情報源、既存QA成果物、案件コンテキスト、進行モード、既知のブロック中 / 残存リスク / `要再検証`状態は利用可能な場合に補助入力とします。
- **処理**: 要求成果物に必要な開始Skillを決め、既存成果物の再利用可否、Skillのルーティング、ブロック中 / 再開、上流変更の伝播、修正ルーティング、ワークフロー完了状態を制御します。
- **出力**: ユーザーが要求した最終QA成果物と、必要に応じてワークフロー状態、ブロック中範囲、残存リスク、`要再検証`対象、再開先Skill / 対象を返します。

## 工程固有ロジックの担当

| 工程固有ロジック                                          | 担当Skill                     |
| --------------------------------------------------------- | ----------------------------- |
| 案件共通のQA意味情報・DEC/ASMの管理                       | `project-context`             |
| 単一sourceから中立signalを抽出・訂正                      | `context-signal-audit`        |
| 横断法則・差異条件の分析と候補run                         | `context-rule-synthesis`      |
| 製品機能ID / 情報源母集団 / 開発差分分類                  | `feature-analysis`            |
| 現在有効な仕様根拠                                        | `spec-analysis`               |
| UI構造・画面・操作・状態・遷移、human editing             | `ui-target-analysis`          |
| 不明点・矛盾 / 仮定                                       | `question-analysis`           |
| QA要求 / 品質目標 / 合意状態                              | `test-requirements-analysis`  |
| テストレベル・タイプ・方式・環境の全体設計                | `test-architecture-design`    |
| QA計画 / 開始・終了基準 / 進捗・差異 / プロジェクトリスク | `test-management`             |
| プロダクトリスク / テスト重点                             | `test-analysis`               |
| テスト要求                                                | `test-requirement-design`     |
| テストアイテム候補                                        | `test-item-analysis`          |
| テスト条件候補                                            | `test-condition-analysis`     |
| テスト条件 / カバレッジ基準 / カバレッジ項目              | `test-condition-design`       |
| 詳細テストケース / 期待結果の根拠の具体化                 | `test-case-design`            |
| E2E自動化対象の選定・理由・履歴                           | `e2e-test-selection`          |
| 生きたテスト対象のUI情報・ふるまい収集 / 管理             | `test-target-inspection`      |
| AIによる詳細TCの実行・期待結果比較・結果記録              | `test-execution`              |
| 非E2E testware実装・静的 / 軽量検証                       | `testware-implementation`     |
| 非E2E testware runner・実行結果・cleanup                  | `testware-execution`          |
| カバレッジ / ギャップ                                     | `coverage-analysis`           |
| 独立レビュー / 重大度                                     | `adversarial-review`          |
| E2E対象・実装可能性・安全条件                             | `e2e-test-inspection`         |
| Playwright E2E実装・静的 / 軽量検証                       | `e2e-test-implementation`     |
| E2E安全確認・実行・構造化結果・cleanup                    | `e2e-test-execution`          |
| E2E実行結果の原因分析・修正routing                        | `e2e-test-result-analysis`    |
| 検証済みE2E結果の報告                                     | `e2e-test-reporting`          |
| Regression baseline / membership / Run / Activity         | `regression-testing`          |
| Charterに沿ったExploration / Investigation                | `exploratory-testing`         |
| 継続QA knowledgeのtriage / lifecycle / lookup             | `qa-knowledge`                |
| 欠陥候補 / 外部Issue引継ぎ / 修正確認依頼                 | `defect-management`           |
| 計画母集団に基づく統合報告snapshot                        | `test-reporting`              |
| QA活動の評価・改善の効果測定                              | `test-evaluation`             |
| referenceや既存evidenceに基づくUI / UX評価                | `usability-evaluation`        |
| live Web UIの操作・観測・ユーザビリティ検査               | `usability-inspection`        |
| WCAG-EM 2.0によるformal WCAG conformance evaluation       | `wcag-conformance-evaluation` |

## ランタイム前提

本Skillは、同一のAgentクライアント上でrepositoryの全Skillが利用可能で、Agentが必要なSkillを追加で読み込み / 利用できる環境を前提とします。これはAgent Skills Specificationが共通Skill-to-Skill APIを保証しているという意味ではありません。

## リソース

- オーケストレーション詳細: `references/guidance.md`
- 製品CI向け成果物受渡しの決定論的検証と信頼境界: `references/ci-handoff.md`、`scripts/ci_handoff.py`。保存先・承認元未選定時の実CI接続はblocked。
- artifact graph / workflow state / currentness helper: `scripts/artifact_graph.py`
- Project ContextがDEC / ASM正本ownerの場合のID materialize / 履歴検証: `scripts/project_context_ids.py`
- runtime-v2 migration / scope ownershipのnext action: `scripts/migration_preflight.py`
- previous downstream scope ownership / inactive history / scope removal resolution: `scripts/downstream_state.py`
- 案件コンテキスト既定形: `assets/project-context-template.md`
- 任意のワークフロー状態表: `assets/workflow-state-template.md`
