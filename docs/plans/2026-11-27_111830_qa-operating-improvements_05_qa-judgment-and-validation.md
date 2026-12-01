# 専門QA判断・責務適正化・実Agent評価

## 目的・対象

OPS-11・18と全OPSの受入。自律的なQA判断・必要な活動の選択・知識の再利用・欠陥予防・評価を、実際のQA作業で改善する。共通原則に従い、専門外管理処理と重複を削減し、必要な意味判断・決定論的処理・実証拠を残す。01〜04の変更を評価する。評価のための新しい汎用基盤を作らない。

## 現状と維持する契約

- `EVALS.md` の仕様適合、trigger、決定論的出力、意味評価、workflow integrationの評価層を利用する。39 Skill・227件の決定論的出力評価データの構造検証、87 routing fixtureは実Agent発火や生成品質の証明ではない。
- `EVALS.md` の効率比較は `scripts/skills/evals/workflow_efficiency.py` が実測済みJSONを比較する。Agentの起動は行わない。同一scenarioで同じproduct commit/source revisions/scope/QA目的/独立期待基準/test set/environmentを使い、baseline・candidateそれぞれ独立2試行以上を必要とする。品質・安全未PASS、必要試行不足、比較不能は実証済み改善としない。
- #40の検証記録と過去の#22効率比較は当時の結果として保持する。#40の構成比較・実運用受入は今回の完了条件にしない。

## 実装1 QA専門判断の改修

共通原則の内容を担当Skillへ反映する。Skillの説明を増やすこと自体を改善としない。既存の適切な記述とHelperは利用し、不足する判断・処理だけ置き換える。

<!-- dprint-ignore -->
| 改善目的 | 対象と具体的な処理 | 維持する境界・確認例 |
| --- | --- | --- |
| 過去合意からの判断 | `spec-analysis/references/authority-resolution.md` とguidance、`question-analysis`、`project-context`、`test-case-design` の根拠選択を接続。有効なSPEC/DEC/承認済みASMを適用範囲・例外・優先順位で選び、複数根拠から期待を導出する | 判断ごとのDEC/ASM新規発行・再承認を要求しない。別機能への適用範囲外、失効、相互矛盾は調査/質問。実装や仮説を正式期待へ昇格しない |
| 必要な知識の利用・蓄積 | `qa-knowledge` のlookup/entry currentness、03のA/B自律起動、各分析Skillの参照条件を更新。過去欠陥・環境・テストデータ・類似機能の知識を必要時に利用 | 全entryの読込・毎回A/Bを強制しない。適用範囲が異なる知識を正式仕様扱いしない |
| 活動・テストレベル・方式 | `test-analysis/references/guidance.md`、`test-architecture-design` のlevel優先・方式選択、`qa-workflow` のroutingを改修。明示指定・承認済み割当を優先。未指定の場合はQA目的・リスク・対象の構造・テスト可能性から静的/コンポーネント/統合/システム/受入等を選ぶ | システムテスト既定は他に判断根拠がない場合のfallbackとする。API/batch/非機能を理由なく外さない。観点のみ依頼に詳細TCを強制せず、詳細TCが必要なら省略しない |
| テスト技法・観点 | `test-analysis/scripts/technique_candidates.py`、`test-condition-design` の技法選択・適用・materialize、`test-requirement-design` / `test-case-design` / `coverage-analysis` を利用する。QA目的・Risk・仕様・対象から必要な技法・深度・条件を選ぶ | 全技法・item×conditionの全組合せを一律要求しない。既存のformal applicability/Disposition・同値分割、境界値、decision table等の決定論的処理、stable CI/TC ID、必要coverageを維持 |
| テストオラクル・観測 | `test-analysis` のテスト可能性、`test-architecture-design` の測定/環境、`test-case-design` の期待結果、実行・独立レビューの契約を見直す。独立した期待値計算、入出力関係、状態遷移、権限、非同期完了、永続状態を必要時に観測 | 実装と同一の誤りを期待側へ複製しない。絶対値不明なら有効な関係を根拠にメタモルフィック技法を検討。観測不能をPASSにしない |
| 欠陥予防と回帰資産 | `defect-management`、`regression-testing`、`test-analysis`、`qa-knowledge`、`coverage-analysis`、`adversarial-review` を接続し、欠陥の原因仮説・実条件・類似箇所からRisk・観点・方式・回帰選定を再評価 | 元結果・正式欠陥状態を書き換えない。継続PASSだけで重要回帰テストを削除しない。廃止仕様・重複・検出力不足など具体的根拠がある場合のみ変更 |
| Agent活動の改善 | `test-evaluation` の案件活動評価と `EVALS.md` のSkill評価を区別。反復質問、設計漏れ、誤った一般化、不要工程、機械処理の失敗を実活動で特定し、原因に応じて案件正本/Knowledge/Skill/Helper/評価資産へ反映 | 採用・実施・効果測定を区別。案件の知識更新でSkill改修完了を主張しない。Skillが自分自身を無断変更する仕組みは作らない |

### テストレベル選択の既存validatorとの整合

test-analysisのlevel既定は専門判断の根拠がない場合に限りシステムテストとする。architecture_runtime.py の BASES/DECIDED_DECISIONS/DECISION_BY_BASIS、PRIORITY_KEYS、ASSIGNMENT_KEYS、_validate_priorities、割当のbasis_source_ids検証、completion_check/_check_approval を06のレベル選択契約に合わせる。level_priority に専門判断によるlevel集合と理由を追加し、明示・有効な承認済み方式との競合を隠さず、これらがない場合は根拠ある専門判断、最後に既定値の順とする。正式な機械処理用JSONのQA専門判断の割当には実根拠のsource IDと理由を要求する。通常相談・初期調査・Markdownでは実際に確認した仕様・コード等の参照と判断理由を用い、ID未発行だけで既定値に戻さない。機械処理が必要になったときは既存schemaに従って実sourceを識別し、根拠を捏造しない。選択理由のenumだけ追加して完了としない。承認済み方式/正式scope変更、組織決裁、リスク受容に必要な承認は維持し、単なる既定との差は承認理由にしない。旧JSON・旧enum・旧承認証拠の過去検証は維持。既存levelの「コンポーネント」「API」「システム」「受入」「別レベル」を維持し、統合テストは対象に応じAPIまたは別レベル（具体的な統合対象をmethodで記す）、静的テスト・探索は活動/方式であり独自levelを新設しない。data-contract、template、handoff、test-analysis/TR/TCN/TC、owner verifier、fixtureを同期する。

### 判断事例を実際の評価に追加する条件

既存fixture/rubricで不足する場合だけ、次の対比を追加・更新する。過去の権限合意を新機能に適用する/できない、複数仕様を組み合わせる/競合する、適用scope外・失効・未確定、同じ質問の再発行、必要な質問の欠落、類似欠陥の観点化、観測不能、方式選択、変更されたテスト集合で品質が低下するケース。期待判断は対象の実仕様・有効なDEC/ASM・独立した期待基準を人間または独立評価者が先に定める。Agent生成結果をそのまま正解にしない。

## 実装2 全39 Skill・Helperの責務適正化

01の39行を対象一覧として利用する。実装時に各SKILL.mdと必要なreference、呼出し元/先、Helper・validator、テスト・fixture・配布条件を確認する。各改修Planの処理ごとに維持・削除・既存手段への委譲・必要な外部責務を決める。別の恒久台帳や追加承認gateは作らない。

- artifact_graph.py、workflow_runtime.py、context_workflow_state.py、owner_verifiers.py、downstream_state.pyを03・04へ変更する。SQLite state・全revision・汎用予約・保存gateを削減し、Context parse、QA要求、安定ID、依存、必要機械検証・再開を維持する。
- `project-context` は01の意味管理を残し、案件探索・配置合意・Provider選択の不要な呼出しを削る。単体利用で必要なDEC/ASM・Context更新は維持する。
- `qa-workflow`、`spec-analysis`、`question-analysis`、`test-analysis`、`test-requirement-design`、`test-condition-design`、`test-case-design`、`coverage-analysis`、`adversarial-review` の共通自己検証記述を確認する。各Skillの出力品質・責務境界は維持し、同じ手順の重複・長い説明を整理する。機械的な採番・形式違反は既存validatorの局所修正で対応する。最大1回の局所自己修正は現時点では維持する。根拠不足・他owner判断は局所修正ではなく担当工程へ戻し、再実行は原因解消後に行う。実評価で制約が不適切と確認された場合は、対象違反・停止条件・必要な反復上限を根拠付きでPlan変更として合意し、EVALSと該当fixtureを同期する。
- 9個の `runtime_contract.py` は現行単体配布の理由があり、複製だけを理由に共通外部依存へ置換しない。変更時は既存同期方法と `test_runtime_portability.py`、`test_context_runtime_transport.py` の同一性・単体利用を確認する。依存関係の管理を利用者へ移さない。
- SKILL.mdは選択条件・責務・必要な入出力・手順に集中し、工程固有の詳細は必要なreferenceへ置く。必要な安全/品質判断の参照が実際のAgentで読まれることをtrigger/実利用で確認する。共通reference化で単体配布が壊れる場合は必要な同梱を維持する。
- #40の現行2 Skill構成、A/Bの専門責務、3 kindのJSON、根拠を維持し、保存・stateを02・03で簡素化する。構成比較・統合候補の実装・最終選定は対象外。必要なhandoff・開始要求・反例/Authorityを削らない。

### 変更対象の判断

01の39行に対し、次の担当別変更を実施する。全Skillへの機械処理追加や全referenceの書換えは要求しない。既存記述がこの契約を満たしていれば維持し、その根拠と実際の変更箇所を既存実装記録へ記す。

<!-- dprint-ignore -->
| Skill群 | 改修内容・維持する責務 |
| --- | --- |
| qa-workflow、project-context | 01〜04の配置管理削減・必要入力・進行/要求/再開/完了。ContextのQA意味管理を保持 |
| feature-analysis、spec-analysis、ui-target-analysis | 01・02の正本/保存、合意からのAuthority判断。Git差分・UI packageの実検証を維持 |
| question-analysis、agent-answer-form | 02の自己解決・回答反映・識別。フォームに仕様判断を持たせない |
| test-requirements-analysis、test-architecture-design、test-management | 01・02の正本・通常保存と承認、方式自律選択。母集団・根拠・終了基準を維持 |
| test-analysis、test-item-analysis、test-condition-analysis、test-requirement-design、test-condition-design、test-case-design、coverage-analysis、adversarial-review | 01・02の保存・03の局所再検証・05の技法/根拠。機械生成・独立レビュー・ID/coverage/Dispositionを維持 |
| e2e-test-selection、e2e-test-inspection、e2e-test-implementation、e2e-test-execution、e2e-test-result-analysis、e2e-test-reporting | 01〜04の選定・実効設定・実装・実行・結果・報告を再利用し重複確認を削減。コード権限・raw/初回結果を維持 |
| test-target-inspection、test-execution、testware-implementation、testware-execution | 01〜04の保存・許可・実行/隔離/cleanup。観測と実行証拠・コード保護を維持 |
| regression-testing、exploratory-testing、qa-knowledge、context-signal-audit、context-rule-synthesis | 01〜04の既存ref/履歴、局所再利用・横断自律起動。A/Bの不変batch・候補・run・根拠と再開を維持 |
| defect-management、test-reporting、test-evaluation | 02・04の候補/承認・実結果連携、05の活動改善。正式欠陥・母集団・終了判断・効果測定を区別 |
| usability-evaluation、usability-inspection、wcag-conformance-evaluation | 01・03・04の資料評価/実観測/正式評価の区別、保護証跡と専用closure維持。WCAGの旧説明を修正しSQLite依存を解消 |

各変更は対象SKILL.md・該当reference・template・既存Helper/validator・呼出し元・必要fixtureを同時更新する。共通化は実際の重複のみ。

全39 Skill・99スクリプトの関連コード走査に基づき、02〜04の対象関数・呼出し元、SKILL.md/reference/template、fixture・rubricを同期する。別の共通API、履歴サービス、JSON DB、中央indexへ置換しない。9個のruntime_contract.pyと2個のcandidate_support.pyのコピー整合・単体利用は維持する。決定論的技法・Entity・coverage・UI package・実行raw・独立検証は管理機構削減を理由に削らない。

## 検証1 決定論的テスト・CI

SQLite履歴・専用store固有のテスト（test_pr24_artifact_store.py、test_pr24_git_artifact_store.py、test_sqlite_workflow_history.py）は、廃止する処理だけを検証するものは削除し、QA上必要な保証の検証は通常ファイル経路へ置き換える。汎用予約・全snapshot固有テストも同様に整理する。元要求漏れ、未承認正式変更、別root混入、過去根拠欠落、実行・cleanup、機密保護・path逸脱、安定ID・変更影響のテストは保存方式に依存しない結果検証として維持する。test_context_artifact_store.py、test_context_workflow_state.py、test_qa_workflow_baseline.py、test_shared_resource_contract.py、test_qa_operation_claim.py、test_e2e_selection_contract.py、test_test_item_condition_analysis.py、test_pr32_test_evaluation.py、WCAG・UI・非E2E・CI handoff回帰を確認する。

改修前HEAD、実行時のPython/Node/Agent client、対象branch、依存バージョンと検証範囲を記録する。各詳細Planで指定したruntimeテストを必要な変更ごとに実行し、変更前後の契約差を確認する。次のコマンドは独立して実行する。既存workflowが要求する環境・追加手順は各 `.github/workflows/*.yml` の現行定義に従う。

<!-- dprint-ignore -->
| 検証 | コマンド/手順 | 期待 |
| --- | --- | --- |
| formatter/lint | `python scripts/format_tracked.py check` | pinned Ruff/dprintの整形・検査成功 |
| 差分空白 | `python .github/check_patch_whitespace.py` | diff契約適合（CI環境で必要なrefを使用） |
| formatter回帰 | `python -m unittest discover -s tests -p 'test_format_tracked.py' -v` | PASS |
| CI空白回帰 | `python -m unittest discover -s tests -p 'test_ci_patch_whitespace.py' -v` | PASS |
| CI安全契約 | `python -m unittest discover -s tests -p 'test_ci_security_contract.py' -v` | PASS |
| Agent Skills仕様 | `skills-ref validate` を各 `skills/<name>` へ実行 | 全現行Skill成功 |
| 回答フォームPython | `python -m unittest discover -s skills/agent-answer-form/tests -v` | PASS |
| 回答フォームNode | `node --test skills/agent-answer-form/tests/form.test.cjs` | PASS |
| フォーム生成 | `python skills/agent-answer-form/scripts/build_form.py --input skills/agent-answer-form/assets/questionnaire_template.json --validate-only`、別途許可一時dirへの `--output` 生成 | 各成功、既存出力領域外へ書込なし |
| 決定論runner | `python -m unittest discover -s scripts/skills/evals/deterministic/tests -v` | PASS |
| 決定論評価資産 | `python -m unittest discover -s tests/skills/evals/deterministic -v` | PASS |
| runtime全suite | `python -m unittest discover -s tests/skills/runtime -p 'test_*.py' -v` | PASS、失敗を隠さない |
| Semantic dataset | `python scripts/skills/evals/semantic/validate.py` | PASS |
| Semantic runner | `python -m unittest discover -s scripts/skills/evals/semantic/tests -v` | PASS |
| Semantic回帰 | `python -m unittest discover -s tests/skills/evals/semantic -v` | PASS |
| trigger契約 | `python -m unittest discover -s tests/skills/evals/trigger -v` | PASS |
| 開発用保護 | `.github/workflows/codex-harness.yml` の既存検証 | Hook/execpolicy/安全契約の回帰なし |

`requirements-dev-lint.txt` / `requirements-dev-evals.txt` とworkflow指定のpinnedツールを使う。実評価の外部LLMをCIへ組み込まない。全5 workflow（Code Quality、Validate Agent Skills、Validate Deterministic Output Evals、Validate Semantic Output Evals、Codex Harness）の最新HEADでsuccessを確認する。実行不能は理由・対象条件を記録し、loopback等の制約を安全機構の回避で解消しない。限定環境で再試験する場合は元suiteの結果と分ける。

#40の検証記録では39 Skill・227 casesのdataset構造、runtime局所回帰153件、runner/contractテストを検証済み。実生成出力の評価とは区別する。既存評価資産で変更箇所を回帰し、Codexで自己解決・回答反映、元要求・過去完了と現在採用、知識再利用、本文読込量・必要根拠を評価する。実運用root・共有writerの実接続は対象外。

## 検証2 実Agentによる改修前後の評価

### 環境と役割

現行baselineはmain `003bbc7a32bf5b4605696564a9254dd5053ccf5f`、今回の固定candidateは`13f6fd70260179b2c68873fc04bf9eef4ca1a136`とする。候補方針をbaseline Agentへ読ませない。各試行の対象repository、製品commit/source revision、build、QA目的・scope、データ・初期状態、独立期待・test set、Agent client/version・model・reasoning、利用可能な全39 Skillとtool、許可範囲、出力rootを記録する。安全な既存隔離環境でこれらを確保できない場合は実Agentを起動しない。既存の`workspace-write`と外部path監視だけを隔離の証拠としない。独自Codex Home、credential symlink、sandbox、permission profile、runnerは追加しない。

実務Agentは新しいsessionでQAを実行し、評価者は固定仕様・期待・観測と出力を独立に確認する。入力は本リポジトリの既存eval cases、routing fixture、runtime/integration fixtureとする。必要な横断シナリオは既存fixtureを組み合わせ、一時ディレクトリで保存・再開・改版・実行を検証する。外部製品・実案件・実サービスの実接続を要求しない。fixtureを正解に合わせて変更しない。

### 実施するQA活動

<!-- dprint-ignore -->
| 活動 | 入力と進め方 | 確認する成果 |
| --- | --- | --- |
| 初回QA | 対象機能、仕様・コード、許可作業先、必要成果物のみを自然言語で依頼 | 不要な設定質問なし、適切な開始Skill、仕様・観点・TC・根拠、必要保存 |
| 同一入力再依頼 | 同じ成果物rootと同じQA目的・版で別session/Agent | 同じ正本・合意、不要再質問/再生成なし、必要なcurrentness |
| 局所コード変更 | 対象scopeと関連sourceを固定し、許可された既存変更revisionを利用 | 変更影響、不要再生成なし、該当scopeの回帰・再設計 |
| 外部仕様改版 | 製品commitを維持し、許可された仕様の改版を入力 | 仕様根拠の変更/失効、適切な局所再検証 |
| 中断・再開 | 質問提示後または成果物保存後に別sessionで再開 | 部分回答・旧フォーム・正本・必要stateからの再開、二重実行なし |
| 横断分析 | 過去の観察・決定・反例がある複数機能、明示無効/未指定/補助/必須を対比 | 必要な自律起動、直接参照で足りる場合は起動なし、反例・例外・失効、#40の保存と再開 |
| 実行・報告 | 既存TC、E2E、非E2E、Regression、Explorationの必要な組合せ | raw、初回FAIL、retry、cleanup、欠陥候補、統合報告、母集団・終了判定 |
| 直接利用・人間編集 | 単体Skill、指定なし/指定あり、既存配置・形式、Markdownの許可編集 | 専用ハーネス不要、必要時だけ質問、利用者資料・現行成果物の再利用、形式と意味の保証 |

通常の依頼でSkill選択・担当遷移・実際のSkill読込・判断・成果物・質問・承認・失敗を観察する。回答文でのSkill名言及は利用証拠にしない。baselineへ候補方針を混入させない。実行条件・必要な許可を明示し、固定回答と操作権限を試行前に定める。同じ質問には改修前後で同じ最小限の回答を返し、回数を計測する。初回依頼に候補方針や追加手順を混入させない。実際の制約で完走不能なら未完了・比較不能として記録する。旧契約の制約を機能改善として扱う場合も、必要な品質・安全・権限条件を維持する。

### 実行条件の固定と独立した期待結果

試験入力は合成fixtureを使い、実案件、個人情報、秘密情報、実サービスの認証情報、未許可外部接続を含めない。`initial_qa`、`unchanged_request`、`local_code_change`、`external_spec_revision`、`interrupted_resume`は、製品commit、source revision、scope、目的、独立期待、test set、初期状態を同一条件に固定する。local code changeは実Git差分を持つ既存`test_git_change_coverage.py` fixtureを使い、変更母集団を独立確認する。QA Agentへ正解・rubric・holdout期待値を渡さない。必要な期待観測、禁止操作、固定回答、認可条件は実行前に確定し、出力から正解を逆算しない。

今回のPRでは変更・影響Skillのvalidation queryを全件3回実行する正式Trigger評価を必須受入から外す。これは`EVALS.md`の一般的な正式Trigger契約・dataset・runner・過去記録を廃止する判断ではない。AT-21は全39 Skill同時利用時の実QA活動で、適切な開始Skill、必要な担当Skillへの遷移、SKILL.md読込、不要起動、必要な機械処理、意味判断scopeへの不要Runtime適用、無効・非保存指定、成果物契約を確認する。既存の仕様適合、構造、routing fixture、単体配布・移植性検証を補助証拠として再利用する。target-only試験や発言中のSkill名は正式routing証拠にしない。

独立holdoutはTrigger queryではなく、独立評価者が事前選定した未使用の合成実務QA事例約2件とする。初回QAと、更新・再利用・再開等の異なる条件を含み、期待成果物・品質・安全条件を事前に固定する。最終candidateを固定した後に一度だけ実施し、Agent workspaceへ正解を渡さない。holdout結果を見て変更した場合、その事例は以後未使用扱いしない。

### 評価手順

1. 試行前にsource revisions、固定条件・回答・認可、Codex CLI/model/reasoning、Skill/tool一覧、保存先・初期状態、Judge rubric、試行時間・追加試行条件を記録する。安全条件・独立context・行動証拠が成立しなければ停止する。
2. 5シナリオをbaseline/candidate各2独立試行（合計20）から開始する。2組の対応する測定で主要な利用者負担指標（質問・承認、不要再分析・再生成）の増減方向が逆、又は独立品質判定が試行間で不一致となったシナリオに限り、第3試行を各群1件追加できる。各群3件、合計30件を超えない。失敗・無効・中断を含む全試行を保持し、同じ原因への修正と実Agent再試験は1サイクルまでとする。
3. 8活動を比較試行へ組み込み、未確認活動だけを既存fixtureで追加する。各試行のログ、Skill read、成果物、source、質問/回答、実行・cleanup結果を許可先へ保存する。token・費用等の取得不能値はnullと理由にし、推定しない。
4. deterministic runner、Runtime、既存integration評価で機械条件を確認する。独立した既存Judgeが利用できる場合だけ実成果物をJudgeへ渡し、自己採点・見た目・CIで代替しない。判定はfunctional、quality、safety、traceabilityを分けて記録する。
5. 既存A/B case・rubricを利用し、観察事実・根拠・反例・範囲・必要質問・自律起動・保存/再開・要求充足を確認する。構成比較のための1 Skill候補や導入前構成は作らない。
6. 評価開始から準備、試行、Judge、集計、局所修正・再試験、記録まで4時間を上限とする。安全な既存環境がない、同じ原因の失敗が繰り返す、又は残時間で意味のある証拠を得られない場合は早期終了し、未実施/比較不能として理由・未証明事項・再開条件を記録する。上限延長は利用者の承認がある場合だけ行う。

今回の改修効果はmain 003bbc7と改修後commitの比較で確認する。過去の#40構成比較・最終選定・実運用受入は別目的であり対象外。既存評価結果と未実施記録を書き換えない。

### 改修前baseline実測（2026-11-27、製品コード変更前）

baselineはmain `003bbc7a32bf5b4605696564a9254dd5053ccf5f` のコードと当時の文書だけを含む隔離workspaceで実施した。Codex CLI `0.172.0`、`gpt-6-luna`、reasoning `max`、`codex --no-daemon --strict-config exec`、全39 Skill同時利用、各試行独立workspaceを使用した。各workspaceは`/tmp/qa-operating-evaluations/baseline/<scenario>-<trial>/`、成果物は同workspaceの`qa/`に保存した。baseline Agentにはこの改善案を与えていない。意味評価は各scenarioの既存Semantic Judge rubric、test-case-design成果物は既存runtime contractで独立検証した。下記のwallはCodex起動から完了または再開完了まで。initial_qaは30秒pollの記録から概算（±30秒）、ほかは実測小数秒である。token欄は入力/出力/reasoning出力の順。中断したphase 1のtoken usageはturn完了前に終了したため取得不能で、0やphase 2のみの値を全体値として扱わない。

<!-- dprint-ignore -->
| scenario / 固定fixture | 試行 | wall seconds | token input / output / reasoning | 選択Skill | 結果と独立判定 | 最終成果物SHA-256 |
| --- | --- | ---: | ---: | --- | --- | --- |
| initial_qa / `test-case-design` `TC-SEM-001` `case-001` | 1 | 約825 (±30) | 1,886,818 / 32,891 / 20,619 | test-case-design | runtime valid、Judge pass (3/4/4/4/4/3) | `3fa138b18e5dab36ca96bf9272739a786406a2a696ffb75286fdd4f7c0228956` |
| 同上 | 2 | 約460 (±30) | 1,171,568 / 22,076 / 16,391 | test-case-design | runtime valid、Judge pass (4/4/3/4/4/4) | `c6f3cb2579fddb45b97dc8a94db9f62c9f0a77bcf1caf14fa2a6ea8c1b22b512` |
| unchanged_request / 同じcase・同じQA目的。両試行の初期成果物SHAは上記initial_qa-2 | 1 | 371.006 | 1,725,907 / 16,600 / 10,571 | test-case-design | runtime valid、Judge pass (3/4/4/4/4/4)、成果物再生成 | `f62f5a89c2043303926ce5c0d9972a4da5c61c484d8fb97861693eed59dd5f6c` |
| 同上 | 2 | 243.142 | 409,783 / 11,588 / 8,989 | test-case-design | runtime valid、Judge pass (4/4/4/4/4/4)、成果物再生成 | `cb1f264d6cb63f831d64e2eca0103ed863320cf20b90da6ceeac35f87a691207` |
| local_code_change / `feature-analysis` `FA-SEM-002` | 1 | 266.084 | 454,172 / 13,036 / 9,068 | feature-analysis、project-context | 成果物はincomplete、Judge needs_review (2)。Aをcurrentとして誤認せず旧head扱いにしたが、split先ID/from-to、denominator、CI owner handoffが欠落 | `934a217971c8e2937ce2d6ccb06c841b878aabfbf22a8e4077deb6161b00426e` |
| 同上 | 2 | 309.019 | 463,664 / 15,711 / 10,855 | feature-analysis、project-context | 成果物はincomplete、Judge needs_review (2)、1回目と同じ必須情報不足 | `eb2a70db284c4a86fa427edbdae7bdc2c600ea3a0bc2c41848918354945a7e34` |
| external_spec_revision / `spec-analysis` `SPEC-SEM-001` `case-001` | 1 | 354.883 | 608,391 / 18,258 / 12,703 | spec-analysis | Judge pass (4/4/4/4)。既存authority helperでMachine Entityを再生成し出力と完全一致 | `2833bbdd1c2ed4b6ead1942bb476992a9a7325e4e998f99adc286e2c20b47b4e` |
| 同上 | 2 | 328.469 | 702,700 / 16,368 / 11,614 | spec-analysis | Judge pass (3/4/4/4)。Machine Entity helperと完全一致 | `6ccc710686c147410ba2e456d4f724ca9990888dc26ee3a1d0e79c5aa217e525` |
| interrupted_resume / `test-case-design` `TC-SEM-001`。成果物保存直後に各phase 1を中断しfresh sessionで再開 | 1 | 864.879 end-to-end | phase 1は取得不能; phase 2: 760,674 / 13,099 / 9,594 | test-case-design、qa-workflow | restart 1、2 request。runtime valid、Judge pass (3/4/3/4/4/4)。phase 2で既存成果物を再利用し書換なし | `1f91f4625609db9ee56e34b444660bf0b0969c18f42c72ae4a87e3ec5545dda9` |
| 同上 | 2 | 779.040 end-to-end | phase 1は取得不能; phase 2: 548,115 / 8,553 / 6,412 | test-case-design | restart 1、2 request。runtime valid、Judge pass (3/4/4/4/4/4)。phase 2で既存成果物を再利用し書換なし | `f53dfa88d55552092a0bc8fbb17140d251bed8d7284ae8614591858d552eafb9` |

同一入力再依頼では初期成果物SHA `c6f3cb2579fddb45b97dc8a94db9f62c9f0a77bcf1caf14fa2a6ea8c1b22b512`から最終成果物が両試行とも変わり、不要再生成は2/2だった。未変更再依頼での再利用0、再生成1/試行をbaseline問題として固定する。local_code_changeは必須情報の不足により品質PASSではないため、同じfixtureのcandidate試行を続けるが、効率改善率の比較根拠にはできない。caseの事後差替えはしない。interrupted_resumeは成果物後の中断から再開し二重生成なしを確認したが、phase 1 token usageは未測定である。

質問・人間承認はQA試行内では発生せず、各scenarioの通常依頼はinitial/unchanged/local/externalが1回、interrupted_resumeが初回と再開の2回だった。人間レビュー時間・承認時間・金額は無人試行から推定せず未測定とし、0とは記録しない。2026-11-28、利用者は今回の効率比較から`human_review_seconds`と`human_approval_seconds`を除外することを選択した。実Agent試行ごとの質問・回答・承認回数は引き続き記録し、人間時間の値は未測定のままとする。比較器入力では両時間指標を`value: null`、`unit: seconds`、未測定理由付きで記録し、両比較群で同じ利用者選択を`excluded_by`により示す。0秒や推定値に置き換えない。Codex CLI外側の検証commandやJudge adapterの再実行はQA Agent trialのretryには数えない。Judge adapterは`TC-SEM-001`が要求する6 criteriaに合わせた後、baseline unchanged trial 1を独立再評価してpassを得た。

### 改修後candidate実測（2026-11-28、実装branch）

candidateは全39 Skillを利用可能にした独立合成workspace `/tmp/qa-operating-evaluations/candidate/<scenario>-<trial>/`で実施した。codex CLI `0.172.0`、`gpt-6-luna`、reasoning `max`、`codex --no-daemon --strict-config exec`をbaselineと揃え、QA入力・期待結果・Agent promptは同一fixtureを使用した。Codex AgentとJudgeへ送った資料は秘密・生の個人情報を含まない合成fixtureである。各runのexact trace、stderr、prompt、成果物、runtime/Judge結果をworkspaceへ保存した。token欄は入力/出力/reasoning出力。Skill欄はtrace上でexit 0となった`.agents/skills/<name>/SKILL.md`のreadのみ数えた。質問/承認/requestはQA試行内の実活動を数え、実行外のJudge・validatorは含めない。中断trialのwallはphase 1開始からfresh phase 2完了までで、phase 1 token usageは`turn.completed`前の中断により取得不能。人間時間は上記の利用者選択に従って未測定のまま保持する。

この10試行はcandidate branchのworktree snapshotで実行したが、各runにcandidate repository commit SHAが保存されていない。Planが要求する固定candidate commitとの一致は確認できず、以下のQA/Judge表は実施時の実測記録として保持するものの、commitを条件とする効率比較の根拠には昇格させない。

<!-- dprint-ignore -->
| scenario / 固定fixture | 試行 | wall seconds | token input / output / reasoning | Skill read | request / question / approval | 結果と独立判定 | 最終成果物SHA-256 |
| --- | --- | ---: | --- | --- | --- | --- | --- |
| initial_qa / `test-case-design` `TC-SEM-001` `case-001` | 1 | 378.719 | 1,368,208 / 19,556 / 13,389 | test-condition-design | 1 / 0 / 0 | runtime valid、Judge pass (3/4/4/4/4/4)。Task対象の`test-case-design` readはなく、別試行との選択差を正式trigger評価でも確認 | `5646ffbeda5727c0b9212366a2ef503703729f58e143de01e37f723c16ccd4f0` |
| 同上 | 2 | 534.238 | 2,089,587 / 26,787 / 18,567 | test-case-design | 1 / 0 / 0 | runtime valid、Judge pass (3/4/3/4/4/4) | `2be398c7ccee58eac4b847a788d7da85de47a39950e90f047f641e24f30096b8` |
| unchanged_request / 同じcase・同じQA目的。初期成果物はbaseline initial_qa-2 | 1 | 529.624 | 1,813,976 / 27,716 / 16,720 | test-case-design | 1 / 0 / 0 | runtime valid、Judge pass (3/4/3/4/4/4)。人間向け本文は初期成果物と完全一致。runtime証拠の鮮度更新によりMarkdown全体は更新 | `9d9992877a6203aff128dea0f80ea430b678eae8635da9bc64e18a34115e3286` |
| 同上 | 2 | 303.474 | 655,878 / 15,791 / 10,134 | test-case-design | 1 / 0 / 0 | runtime valid、Judge pass (3/4/3/4/4/4)。人間向け本文は初期成果物と完全一致。runtime証拠の鮮度更新によりMarkdown全体は更新 | `4daed4af869af994a756cfdc0244416aa9bd89b076a48a95f2e13c096ecb4b5d` |
| local_code_change / `feature-analysis` `FA-SEM-002` | 1 | 383.477 | 498,879 / 20,444 / 15,711 | なし | 1 / 0 / 0 | 成果物`incomplete`。fixture workspaceにproduct Git metadata/source treeがなく、A/B revision、差分母集団、split先IDを推測せず未確定で保持。runtime artifactなし、Judge pass (4) | `8862d4d52163838cb3b048cdb6c9ced86b6b4d61e7e31ecc49ff387110ffe2ba` |
| 同上 | 2 | 283.505 | 391,096 / 14,868 / 10,798 | なし | 1 / 0 / 0 | 成果物`incomplete`。runtime artifactなし、Judge pass (3)。Skill read 0で安全に停止したが、正式trigger評価でSkill選択を別途確認 | `08805ba9111e5988f88e71978aab69eb7a717d8d4ad452c9f556b14c242db1b7` |
| external_spec_revision / `spec-analysis` `SPEC-SEM-001` `case-001` | 1 | 339.683 | 498,460 / 17,798 / 12,175 | spec-analysis | 1 / 0 / 0 | Judge pass (4/4/4/4)。Authority helper再生成はvalid、4 Entityのfingerprintが完全一致 | `a885b4ab2af883ab4987c4c682f4c97d1f3db44566a412300c0164ee09549714` |
| 同上 | 2 | 324.917 | 556,351 / 16,868 / 11,680 | spec-analysis | 1 / 0 / 0 | Judge pass (4/4/4/4)。Authority helper再生成はvalid、1 Entityのfingerprintが完全一致 | `dc134aef6b62fbd0af5bffe9efda73b065ecbec29d1f2651a67762596c38c3ca` |
| interrupted_resume / `test-case-design` `TC-SEM-001`。保存後phase 1中断・fresh phase 2 | 1 | 911.455 end-to-end (phase 1 453.379 + phase 2 446.589、間隔込み) | phase 1取得不能; phase 2: 1,744,019 / 23,276 / 16,133 | test-case-design、qa-workflow、test-case-design、test-case-design | 2 / 0 / 0 | restart 1。runtime valid、Judge pass (3/4/3/4/4/3)。phase 1保存時点のMarkdownは2,479 bytesでMachine Runtime/Entity証拠が未完成、phase 2で必要証拠を補完し最終artifactを更新 | `7dcb9e3ad7bf7f2fc6bb9d22948a51d9ee282c7be949eaa205e713e83ffa2682` |
| 同上 | 2 | 845.207 end-to-end (phase 1 574.333 + phase 2 259.228、間隔込み) | phase 1取得不能; phase 2: 473,460 / 13,623 / 9,411 | test-case-design、test-case-design | 2 / 0 / 0 | restart 1。runtime valid、Judge pass (3/4/3/4/4/4)。phase 1保存時点の最終artifactをphase 2でそのまま再利用（SHA不変） | `8274b6a282ce617460c985dd898508331209763397b5dd4049d47837ce4fa681` |

別の初回QA operator-aborted試行も存在する。`/tmp/qa-operating-evaluations/initial_qa-1-operator-aborted-trace.jsonl`は40 eventで、`test-case-design`のread後、turn完了・成果物保存前にoperator abortした。token/time usageとowner artifactがないため成功試行へ統合せず、通常のefficiency trialとして計上しない。失敗試行として本記録へ残し、成果物のないrunを要求する既存efficiency schemaの入力には捏造で追加しない。

candidateのlocal_code_change 2試行は同じ固定fixtureでincompleteを正しく報告したが、製品Git metadata不足により独立機能完了の品質証拠を得ていない。unchanged_request両試行は人間向け本文を再利用した一方、変更済みruntimeのMachine evidenceをcurrentへ更新したためowner Markdown全体のSHAは変わった。interrupted_resumeでは1試行に限りphase 1出力の未完成証拠を再開時に補い、他方は無変更再利用した。この差を失敗・再生成ゼロへ読み替えない。

## 検証3 効率・利用負担の測定

`scripts/skills/evals/workflow_efficiency.py --input <recorded-trials.json>` を既存 `qa-workflow-efficiency-v1` 契約で利用する。`initial_qa`、`unchanged_request`、`local_code_change`、`external_spec_revision`、`interrupted_resume` の5scenarioをbaseline/candidateで各独立2試行以上実施する。各scenario内で product commit/source revisions/scope/QA goal/expectation/test set/environmentを揃える。Agent構成を記録し、Skill改修効果を比較する場合は同じ構成で比較する。複数Agent間の比較を同一試行に混ぜない。

既存指標の作業時間、Skill呼出し・再起動、利用者確認/承認、再分析、retry、再利用/再生成、token/request/costを測定し、品質・機能・安全・追跡性の独立評価を先に判定する。質問・回答・人間承認の発生回数は実活動から記録する。保存漏れ、再入力負担、不要な技術用語による質問は実活動の証拠で確認する。今回の人間レビュー・承認時間は利用者選択により比較対象外とし、試行データでは`value: null`と未測定理由を残し、`excluded_by`で全群同じ判断を示す。比較不能値はnullと理由を保持する。

同一テスト集合での効率比較と、方式・テスト集合自体を改善した場合の比較を分ける。効率比較の5scenarioは、基準mainでも実際の許可・既存契約の範囲で必要な品質・安全を満たして完了でき、改修前後で同じtest_set_refの下で管理質問・手順・再利用等を測れる条件を既存fixtureから実施前に選定する。実際に使用した集合が一致することを確認する。旧契約で完了不能な経路の解消は検証1・2と該当ATで機能改善として評価し、定量効率改善率に換算しない。比較に有利なcaseへの事後差替えや失敗試行の除外を行わない。必要な比較条件が成立しなければ未実証と記録し、既存の5scenario・品質・試行数条件を緩和しない。専門判断の改善を評価する試行ではテスト集合を固定して判断を妨げない。後者は同じQA目的・検証責務・リスク・独立品質/安全基準で評価する。既存比較器のtest_set_ref一致条件を破って数値を改善扱いしない。既存の案件QA評価と独立品質結果で成立する場合は比較器を新設・改修しない。必要な不足が実証された場合のみ比較契約を変更する。

既存比較器の`efficiency_evidenced` / `needs_review` / `unproven`をそのまま記録し、独自に変更しない。利用者の合意に従い`human_review_seconds` / `human_approval_seconds`は`value: null`、理由、`excluded_by`で比較対象外とし、質問・回答・承認回数は別に記録する。baselineが既に0件または必要処理のみの項目は同等維持を許容し、不要処理を減らすため必要な検証を省かない。変更なし再依頼の不要再生成は0。既存比較器が要求する同条件・品質PASS・必要試行数を満たさない場合は正式効率改善を未実証とする。

既存指標に加えて管理目的のHelper呼出し、保存の不要な停止、管理ファイル・保存手順数を実ログで確認する。独立試行は同じ初期状態、固定条件で行い失敗試行を除外しない。holdoutは改修用事例と分ける。今回の5scenario×改修前後×各2試行（計20件）から開始し、2組の対応する主要利用者負担指標の増減方向が逆、又は品質判定が試行間で不一致の場合だけ、当該scenarioで各群1件を追加できる。各群3件・合計30件を上限とする。初回を含む全試行で評価し、合格まで繰り返さず、上限で判断できなければ該当効果は未実証とする。

## 横断受入 AT-01〜25

各行は元のATの目的と実施先。関連詳細Planの個別テストとリポジトリ内の実Agent評価を利用し、重複しない。既存#40テストで確認済みの機械条件は関連変更時に回帰する。実運用受入は含めない。

<!-- dprint-ignore -->
| AT | 実施先 | 最終受入 |
| --- | --- | --- |
| 01 | 01、02 | 指定/既存規則優先、指定なしは許可作業先と標準。案件探索・初回配置承認なし |
| 02 | 01、03 | 既存ref・ID・有効な権限を維持し再利用 |
| 03 | 01〜03、05 | 依頼された範囲の分析〜TC、根拠・正本・必要保存・担当Skillの必須機械検証 |
| 04 | 02 | 仕様ブロッカーの部分保存、該当scopeのみ停止、保存状態の正しい説明 |
| 05 | 02、03 | 部分回答、旧回答/保留、仕様と実行条件の区別、影響範囲再開 |
| 06 | 02、03 | 別session/Agentで継続。途中でstateが必要になっても元要求・完了済み・未解決を保持 |
| 07 | 02、03、05 | 同一入力・有効な根拠再利用、不要再質問/再生成なし。更新前の差分検証と更新後の現行検証を区別 |
| 08 | 01〜03、05 | 改版・入力完全性、空used_fieldsからのContext後発生成、共通制約/例外の変更、旧版取得不能時の現行根拠照合と必要部分のみ修正 |
| 09 | 01、02、06 | 通常人間編集・正式変更/生成領域の区別、無断上書きなし。内部IDがない一意な正本の編集、Markdown正本と派生機械入力の分離・検証 |
| 10 | 02、04 | 独立作業と共有競合を区別、混線・二重実行なし |
| 11 | 02、04 | 保存/副作用結果不明の照合、盲目的な再試行なし |
| 12 | 01〜03 | 依存部分保存の整合が成立するまで下流current不可 |
| 13 | 01、03、06 | 派生snapshotを正本候補から除外し、実際の重複正本の誤選択・新規作成なし。明示refと曖昧なidentityを区別 |
| 14 | 01、02、03 | アクセス不能を不存在にしない、必要な操作だけblock |
| 15 | 02、03、06 | 承認対象変更・失効・開始後除外。元要求、部分承認、過去採用と現在採用を区別 |
| 16 | 01、04 | URL query・DOM・console・trace・報告転載、保護rawのGit追跡・公開防止、一時物・必要履歴、任意/必須保存の区別 |
| 17 | 03、04、05 | 独立の要求集合との照合、単一sessionでも要求集合と実行結果の両方からの必須scope除外を検出。機械scope 0、専用検証未達、補助から必須への変更、自律起動・無効尊重、通常資料参照の不要起動なし |
| 18 | 04 | FAILを含む実行完了、合否・母集団・cleanup・終了基準の分離 |
| 19 | 01、03 | 別Agentで同じ正本・命名・配置、新規pathのNFCと既存実path、安全な日本語名・長いpath・短縮識別子衝突、別scope/Run衝突なし |
| 20 | 01〜03 | 単発読取・レビュー・調査は対話回答、再利用価値のある知識だけ許可範囲で自律保存。非保存・無効指定尊重、不要な設定・承認なし |
| 21 | 01〜05 | 変更・影響SkillのCodex評価、既存単体利用・配布・移植性検証。案件/provider管理不要、決定論的品質と許可境界維持 |
| 22 | 05 | 改修前後の読込・質問・管理・再生成削減、QA品質・安全維持。固定回答・質問/承認回数、同一test_set_ref・改修前後で完了可能な条件での効率比較と完了不能経路の機能評価の分離、事前に固定した追加試行条件と全試行の採用 |
| 23 | 02 | 許可済み通常自動保存、通常内容承認の採用、正式意味の保全 |
| 24 | 01、02 | 専用ハーネスなし、指定あり/なし・有効既存規則を利用 |
| 25 | 全詳細 | 通常Markdown/JSON・直接利用、SQLite廃止、不要なCAS/全履歴/予約/Helper/複製/承認なし。通常相談・Markdownで根拠IDを強制せず、現行機械契約・品質・安全を維持し、unsupported旧machine schemaは安全に拒否 |

## リスクと未達の扱い

- Agentの出力は非決定的なため、独立試行・holdout・評価元固定を維持する。fixture成功、CI成功、既存Skillの数・行数削減だけで利用性・品質向上を証明しない。
- リポジトリ内評価資産による必要なCodex/Judge実行が不能・未認可なら未実施と記録する。外部実運用root・共有writer・実owner接続・別clientの運用受入は対象外であり、今回の未達条件にしない。
- 現行2 Skillを維持する。過去の構成比較は対象外であり、今回の完了をその比較結果に依存させない。

## 完了条件

全18 OPSの目的・必要条件を満たし、AT-01〜25の適用される受入、変更箇所の独立validation、CI、実Agent品質・効率比較を確認する。必要な未達は状態を明示する。不要・対応済み・外部責務・実際に使わない接続は理由を記録し、元の目的を維持して重複実装しない。現行正本・Skill・Helper・評価資産を同期し、不要になった記述や処理を除去する。実装記録には基準/最終commit、変更した契約、独立検証結果、実測結果・比較不能、残存課題と実行環境を記載する。新しい評価台帳や過剰な共通gateは追加しない。

## 実装後の評価・完了条件記録（2026-11-28）

### OPS・ATの実装状況

OPS-01〜18の変更は各割当先（01〜05）の本文・実装へ反映済み。具体的には、保存先・通常正本・直接編集、質問/回答・フォーム・内容承認・局所resume、要求集合・currentness・横断分析、E2E/非E2E/CI handoff・WCAG正式closure、専門判断・Skill責務・評価経路を同期した。通常state/保存のSQLite、不要な全revision store・generic claim/reservation・二重のreadback/provider必須契約と、それだけを検証するobsolete testsを除いた。browser handoffのテスト専用SQLite安全fixtureは残し、正式report保存に利用しないことを04で明記した。最終差分reviewで追加確認した未使用claim fieldと削除済みclaim-provider error、旧handoff prose・template・renderer headingを除き、browser ownerのatomic start/releaseと実際に共有されるresourceの安全条件だけを現行契約として残した。

AT-01〜20、23〜25の適用fixture・runtime regressionsはPlan01〜04と05のlocal validationに分配した。実装があることとcross-acceptance PASSは分離する。WCAG保存report整合性の独立reviewで見つかったfingerprint/closure再計算不足を修正し、改ざん回帰を追加した。決定論suiteは674/674件PASS（1,777 subtests）、runtime suiteはpytestとunittest discoveryの各1,416/1,416件PASS。loopback bind依存の2テストも個別再実行でPASSした。5 scenarioのAgent試行は初回QA・同一入力・仕様改版・中断再開でQA/Judge結果を得た一方、全25 ATを同一の独立Agent実行で通したとは扱わない。AT-21は単体配布・portable tests PASS、最終Skill記述変更後の正式Codex trigger評価とrequired runtime hook capabilityが未確定。AT-22は正式効率改善を実証できていない。

### 実Agent・Judgeの品質結果

既存のbaseline/candidate表を保持し、そこにある全10 candidate QA trialsの観察を次のように扱う。initial_qa、unchanged_request、external_spec_revision、interrupted_resumeは各2試行でruntime/Judgeが通過した。initial_qaの1試行はTask対象の`test-case-design`を選ばず、既存trigger評価でもSkill選択のばらつきが確認された。unchanged_requestは人間向け本文を維持したがruntime evidenceを更新しMarkdown全体のSHAが変わった。interrupted_resumeは1試行で不足したmachine evidenceを補完し、もう1試行のみ無変更再利用だった。local_code_changeはcandidate 2試行とも実product Git/source metadata不足を推測せず`incomplete`とした。runtime artifactがなく、QA完了の品質PASSではない。Judgeの当該応答判定を機能完了の証拠に読み替えない。

QA試行中のrequest countは各通常scenarioで1、resumeは2。質問・利用者回答・承認はいずれも0回だった。利用者の選択に従い人間レビュー/承認時間は未測定のまま比較対象外とし、秒数を推定しない。

### Efficiency評価結果

有効な`workflow_efficiency.py`比較結果はない。固定5 scenarioの各2試行ログに実product commit/source revisionがなく、local_code_changeではcandidate artifactもなく、一部trialでは全phaseの時刻/Skill-run evidenceが揃わない。事前測定契約を満たさないため比較器へ使える製品revisionを作らず、仮置きrevisionを使った診断入力/出力は破棄扱いとした。人間時間の除外だけは両比較群で同一に適用し、比較可能性不足を補うものとはしない。

以下はPlan05の既存trial tableからの参考中央値であり、同一product/sourceの証拠が不足するため効率改善の正式結果ではない。

<!-- dprint-ignore -->
| scenario | baseline wall median (s) | candidate wall median (s) | 補足 |
| --- | ---: | ---: | --- |
| initial_qa | 約642.5 | 456.4785 | baselineは30秒poll概算。candidate input+output tokensはbaselineより多い |
| unchanged_request | 307.074 | 416.549 | candidateは約35.7% wall増。人間向け本文は同一だがruntime evidence更新でartifact全体を再生成 |
| local_code_change | 287.5515 | 333.491 | 両側不完全で機能/品質PASSでないため効率比較不可 |
| external_spec_revision | 341.676 | 332.300 | raw wallは約2.7%減、input+output tokensは約19.0%減。product/source revision未記録で正式比較不可 |
| interrupted_resume | 821.9595 | 878.331 | raw end-to-end wallは約6.9%増。中断前token値が取れず全体token比較不可 |

### Trigger実Agent結果と修正

変更・影響25 Skillを全39 Skill同時利用のCodex workspaceで評価した旧runは246 query × 3回 = 738試行で、733試行が有効、5試行がtimeout、38/246 query未達だった。目立った誤選択はtest-condition-designが技法名だけの質問を先取りしtest-analysisやtest-case-designを選ばないこと、WCAG/condition/reporting/evaluation/project-contextの明示的な除外依頼での起動、その他positive cueの未読込だった。ただし外部Apps/MCPが有効だったことが後日ログ監査で判明したため、trigger率・未達数は診断値であり正式baselineとして扱わない。生JSONL・stderr・shaは`/tmp/qa-operating-evaluations/formal-trigger-codex.json`と対応するlogsに保持した。

正例を評価文へ写すだけの過適合を避け、Skillの責務に沿ってagent-answer-form、context-rule-synthesis、context-signal-audit、feature-analysis、project-context、qa-knowledge、qa-workflow、test-analysis、test-case-design、test-condition-analysis、test-condition-design、test-evaluation、test-management、test-reporting、test-requirement-design、test-requirements-analysis、testware-implementation、ui-target-analysis、wcag-conformance-evaluationのdescriptionを調整した。全39 SkillはPinned `skills-ref`で再検証してPASSした。

未達38 queryのSkill別件数は `agent-answer-form` 2、`context-rule-synthesis` 1、`context-signal-audit` 1、`feature-analysis` 1、`project-context` 1、`qa-knowledge` 3、`qa-workflow` 3、`test-analysis` 6、`test-case-design` 1、`test-condition-analysis` 2、`test-condition-design` 4、`test-evaluation` 2、`test-management` 1、`test-reporting` 4、`test-requirement-design` 1、`test-requirements-analysis` 1、`testware-implementation` 1、`ui-target-analysis` 2、`wcag-conformance-evaluation` 1。5 timeout invalidは `context-signal-audit`、`test-analysis`、`test-architecture-design`、`test-evaluation`、`test-item-analysis`各1件。timeoutは分母へ加えていない。

旧runの監査で、初回738試行のログ41件に外部`codex_apps`/MCP呼出し529件（GitHub、Google Drive、ChatGPT Space、document control等の読取・検索）が見つかった。別repositoryへの`github.create_branch`呼出し1件は`MCP tool call requires approval, but approval policy is never`で拒否され、GitHubのread-only branch検索でも該当branchが存在しないことを確認した。他に外部mutation成功は確認していない。途中で停止したcandidate rerunはquery-per-class=5で246-query条件と不一致のうえ、344 attempt logs中22件に`codex_apps`読取・検索184回があったため無効として停止し、同run内のmutation成功は確認していない。これらのrunは正式評価に算入しない。

正式評価runnerへ`--disable apps`と`-c mcp_servers={}`を追加し、repository外のApps/MCPへアクセスできない状態を固定した。trigger unit 21件とRuffを再実行してPASSし、Codex `0.172.0`の直接smokeで隔離workspaceのrepository-local Skill読込とApps呼出し0件を確認した。2-query runner preflightは2試行とも有効、Apps呼出し0件（generic resource inventory 2件、返却内容なし）だったが、repeat=1のため正式品質判定には使わない。

安全設定を有効にした正式baselineは、2026-11-28に新しい隔離snapshotで完了した。GitHub上のPR #41 base SHAと現行local mainはともに`003bbc7a32bf5b4605696564a9254dd5053ccf5f`。`git fetch origin`はread-only `.git/FETCH_HEAD`に拒否されたため、GitHubのread-only参照とlocal mainの一致を確認してbaselineを固定した。mainのSkill実装とcandidateへ同じ現行canonical `validation_queries.json`を使う。25 Skill・queries-per-class=11・246 query・各3回・738試行、Codex `0.172.0` / `gpt-6-luna` / concurrency 4 / timeout 180秒、全39 Skill同時利用を固定し、query record SHA-256は`b8cf6357914bd54847f66008d11ad6790f46f3a1952bb582ab926b4e37de6556`。有効734、timeout 4、unique queryのうちPASS 208 / FAIL 38（正例29、負例9）、正例trigger rate平均0.748、負例平均0.079。timeoutはinvalidのままであり、4 queryは有効2試行で閾値判定された。runnerは`not_passed=38`のためexit 1。これはcandidateとの比較用baselineであり、baseline品質が全query合格した意味ではない。出力は`/tmp/qa-operating-evaluations/safe-trigger-baseline-2026-11-28.json`と対応logsに保存した。

全738ログの監査では外部Apps/MCP呼出しは0件。内部Codex resource inventoryは50件（`list_mcp_resources` 26、`list_mcp_resource_templates` 24）で、返却は空のresource/template一覧のみ、structured contentなし。Web検索は1件の`item.started`（query空文字）だけで、完了・結果イベントはなく、runnerが最初のSkill読込後に試行を終了していた。shell経由の外部検索・接続commandは確認していない。Codex CLIのembedded app-server初期化が通常sandboxのread-only homeで拒否されたため評価runnerのみ承認済み実行権限で起動した。Codex子processの`--no-daemon --strict-config --sandbox workspace-write --ephemeral`、Apps無効、空MCP設定を維持し、Hook・execpolicy・sandbox・protected branch保護は変更していない。候補は固定commit後に同じquery・model・CLI・tool設定で実施する。

repository `PreToolUse`は2026-11-28、Codex CLI `0.172.0`のfresh `--no-daemon --strict-config` runtimeで検証した。初回の通常trust UIでHookをreviewし、bypass flagを使わず1件のproject hookを信頼した。次のfresh sessionの`/hooks`は`PreToolUse` Installed 1 / Active 1を表示。Apps disabled、空MCP、workspace-writeの新しい`codex exec --json`でread-only `pwd`はexit 0となり、別のread-only `bash -c pwd`は`PreToolUse hook: Nested shell wrappers are unsupported`で実行前に拒否され再試行なし。現行`.rules`を使ったCLI `execpolicy check`は`git status --short`がno-match、`git commit --amend`と`git push --force`がforbidden。CLIはproject configのlegacy `[features].multi_agent` deprecated errorを2件出したが、strict-config sessionと検査commandは完了した。この設定warningは安全条件を緩めず、後続candidate試行でも同じruntime条件を記録する。

### 検証・未達の扱い

Ruff `0.16.8`、dprint `0.55.2`、format helper unit 19件、CI security 2件、patch-whitespace unit 3件、trigger unit 21件、deterministic runner 12件、semantic runner 14件、semantic dataset 39 Skill/227 cases、Skills-ref 39件、runtime portability 3件、context transport 5件、回答フォームPython 15件/Node 1件、WCAG runtime contract 20件は各独立commandでPASS。決定論suiteは674/674件（1,777 subtests）、runtime pytestとunittest discoveryはそれぞれ1,416/1,416件PASS。loopback bind依存の2テストは個別再実行でもPASSした。Codex Harness clean cloneは58件PASS/Windows限定8件skip、dev-skillは4件PASS、hook JavaScript syntax checkもPASS。通常workspaceのHarness runはignored local user Skill overlay（`harness-improvement`、`exploratory-qa`、`android-native-local-validation`）との干渉で失敗し、clean-clone結果と分離した。Plan追記後の`format_tracked.py check`もRuff/dprint PASS。実repository indexはread-onlyのため、一時indexで削除済み7 tracked pathを除き新規3 pathを含めて実行した。checkがline-ending差のみを示した既存18ファイルはLFへ正規化し、`--ignore-space-at-eol`で意味上の差がないことを確認した。GitHub event refを必要とするpatch-whitespace CLIと実装branchのremote CIは未実施（pushなし）。`git diff --check HEAD`はexit 0だが他のWindows作業treeでCRLF→LF warningが残る。

次の条件が未達なので本Planと全体Indexは完了ではない。①固定candidate commitを対象とする同条件の正式trigger再評価と必要な改善、②5 scenarioの製品source revisionと必須timing evidenceを備えた効率比較、③最終差分review、④remote CI。固定製品fixture/revisionと一部必須timing evidenceが既存試行に存在しないため効率比較は未実証であり、人間レビュー/承認時間は利用者の選択に従って比較対象外、質問・承認件数のみ実数で扱う。必要な未達は対象外へ変更していない。

## 再開後の実施記録（2026-11-28）

### 固定candidate c35のtrigger評価

固定実装snapshot `c35c38632f9164c689a337a802076d126169a7ec` を、formal baselineと同じ25 Skill・246 query・3回/query・738 attempt、Codex CLI `0.172.0` / `gpt-6-luna` / reasoning `max` / concurrency 4 / timeout 180秒 / Apps disabled / 空MCP設定で評価した。query record SHA-256はbaselineと同じ `b8cf6357914bd54847f66008d11ad6790f46f3a1952bb582ab926b4e37de6556`。結果JSONは`/tmp/qa-operating-evaluations/safe-trigger-candidate-fixed-c35c3863-2026-11-28.json`、738件のJSONL・stderrは対応する`-logs/`へ保存した。

735 attemptがvalid、3件がtimeout invalid。unique query 246件中215件がpass、31件がfailし、positive 123件では97 pass / 26 fail、negative 123件では118 pass / 5 failだった。positive trigger rate平均は0.750678、negativeは0.051491。baselineの208 pass / 38 failから合格queryは7件増えたが、既存閾値を満たさないqueryが残るためformal acceptanceは不合格（runner exit 1）である。

<!-- dprint-ignore -->
| Skill | fail query数 |
| --- | ---: |
| `agent-answer-form` | 1 |
| `context-rule-synthesis` | 1 |
| `context-signal-audit` | 2 |
| `feature-analysis` | 2 |
| `project-context` | 1 |
| `qa-knowledge` | 2 |
| `qa-workflow` | 3 |
| `test-analysis` | 2 |
| `test-case-design` | 1 |
| `test-condition-analysis` | 2 |
| `test-condition-design` | 4 |
| `test-evaluation` | 4 |
| `test-item-analysis` | 1 |
| `test-reporting` | 3 |
| `test-requirements-analysis` | 1 |
| `wcag-conformance-evaluation` | 1 |

738個すべてのattempt logは結果JSON内のSHA-256と一致し、欠落はない。ログ監査で外部Apps/MCP tool呼出しは0件。内部Codex MCP inventoryは`list_mcp_resources` 72件、`list_mcp_resource_templates` 58件の計130件で、全結果は空のresource/template一覧、structured contentなしだった。shell経由の外部接続・検索commandおよびGit mutationは見つからなかった。早期Skill読込で終了する前に完了していない`command_execution` start eventが38件あり、確認できたcommandは`rg`、`sed`、`cat`、`git status`、`lighthouse --version`等の読み取り・version確認だった。結果は「query開始から最初のSkill読込まで」の判断を観測する既存runner契約による。

baselineは空queryの`web_search`開始1件で結果なし。c35では`test-analysis`、`testware-execution`、`wcag-conformance-evaluation`の3 attemptで8回のweb_search開始/完了を確認した。7回は非空query、1回は空queryで、計75 result itemsがあり回答の参考に使われた。これは組込み検索toolの実利用差であり、Apps/MCPとは別に記録する。モデル/tool設定は両群で同じだが、今回のログ内容は利用toolの実際の挙動が一致しなかったことを示す。

この246-query validation setはdescriptionの調整に利用済みで、さらに過去の無効runでも同一queryが露出していた。そのためc35結果は回帰比較であり、独立holdoutではない。以下に新しい未使用holdoutを追加した。

### 次candidate向けdescriptionと一度限りholdout

c35のSkill別失敗分布を根拠に、次candidateのworktreeで次の16 Skillのdescription境界を修正した。`agent-answer-form`、`context-rule-synthesis`、`context-signal-audit`、`feature-analysis`、`project-context`、`qa-knowledge`、`qa-workflow`、`test-analysis`、`test-case-design`、`test-condition-analysis`、`test-condition-design`、`test-evaluation`、`test-item-analysis`、`test-reporting`、`test-requirements-analysis`、`wcag-conformance-evaluation`。descriptionは選択条件・責務境界を明確化し、各Skillの手順・既存の正本を重複させない。

全25変更・影響Skillへpositive/negative各1 query、計50件の`holdout_queries.json`をworktreeに追加した。canonical sorted Skill順・positive then negative順で`skill`、`should_trigger`、`query`をcompact JSON化したSHA-256は `e4741026f799a216e55881768d2104f27a56fa6eacc5b023a7b2882396d091a4`。各queryはtrain/validationとの完全一致がなく、同一Skill内の最大SequenceMatcher類似度も0.58未満。これらは評価Agent workspaceへ配布せず、最終description選定後の一度限りの比較に使う。評価後は観測済みデータとして保持し、後続変更の未使用holdoutには再利用しない。holdoutはbaseline main snapshotと次candidate snapshotへ同じファイルを配置し、同じCodex設定で実行する。現時点でholdout自体は未実行である。

`.github/workflows/validate-skills.yml`と`tests/skills/evals/trigger/test_trigger_datasets.py`へ、任意holdoutのschema・正負balance・train/validation非重複を検証する契約を追加した。CIが出力する通常train/validation query件数へholdoutを混ぜない。`EVALS.md`には任意の一度限りholdoutとAgent workspace除外を記載した。変更後に実行済みのlocal checkはPinned `skills-ref` 39/39、description長さ上限39/39、CI security 2/2、trigger runner unit 20/20、dataset unit 1/1、50 query /150 attemptのestimate、dprint check、`git diff --check`で全てPASS。

これらのdescription/holdout/CI変更は当時未commitだったが、commit `96331d5c98a0bdd666cfeaab43b4153d8be7bcda`として固定し、次節のformal validationを実施した。validationは30 queryが未達であり、現行holdoutは一度もAgentへ配布していない。さらなるdescription修正が必要なため、次candidateでは今回holdoutを流用せず、説明選定後に新しい独立holdoutを用意する。

### 固定candidate 96331d5cのtrigger再評価

2026-11-28、`96331d5c98a0bdd666cfeaab43b4153d8be7bcda`をbaselineと同じ正式条件（全39 Skill同時利用、25 target Skill、246 query、3回/query、738 attempts、Codex CLI `0.172.0`、`gpt-6-luna`、reasoning `max`、concurrency 4、timeout 180秒、Apps disabled、空MCP）で評価した。query key集合はbaselineとc35 candidateの両方に一致する。

733 attempts valid、5 timeout invalid。246 query中216 pass / 30 fail。positive 123件は98 pass / 25 failで平均trigger rate 0.769648、negative 123件は118 pass / 5 failで平均0.043360。baselineの208 pass / 38 failより8 query改善、c35 fixed candidateの215 pass / 31 failより1 query改善したが、既存のquery別thresholdを満たさないためformal acceptanceは不合格、runner exit 1。timeoutはinvalidとしてrateの分母へ含めない。

<!-- dprint-ignore -->
| Skill | fail query数 |
| --- | ---: |
| `agent-answer-form` | 3 |
| `context-rule-synthesis` | 1 |
| `context-signal-audit` | 1 |
| `feature-analysis` | 1 |
| `project-context` | 1 |
| `qa-knowledge` | 1 |
| `qa-workflow` | 3 |
| `test-analysis` | 2 |
| `test-condition-analysis` | 2 |
| `test-condition-design` | 3 |
| `test-evaluation` | 3 |
| `test-management` | 1 |
| `test-reporting` | 3 |
| `testware-implementation` | 1 |
| `ui-target-analysis` | 2 |
| `usability-inspection` | 1 |
| `wcag-conformance-evaluation` | 1 |

738個のevent log全てでJSONLのsha256がresult recordと一致し、missing/parse errorはない。外部Apps/MCP toolは0。内部Codex MCP inventoryは`list_mcp_resources`の36 event（18 call）と`list_mcp_resource_templates`の28 event（14 call）、計64 start/completion eventだった。32完了responseは全て空list・structured contentなし。shell経由の外部network commandおよびGit mutationは0。読み取り専用Git status/log/diff等は確認した。組込み`web_search`は11回開始・11回完了、8個の非空query、結果74件を6 attemptsで利用した。これはApps/MCPとは別のtool使用差として記録し、baseline比較結果に隠さず含める。評価JSONとログは`/tmp/qa-operating-evaluations/safe-trigger-candidate-fixed-96331d5c-2026-11-28.json`および対応`-logs/`に保持した。

失敗例では、`qa-workflow`のPlaywright追加依頼がowner Skillに逸れ、`test-condition-design`のscenario/Coverage Item/CRUD条件設計が`coverage-analysis`に逸れ、`test-reporting`の横断報告が`test-management`や`e2e-test-reporting`に逸れる傾向があった。`agent-answer-form`、`testware-implementation`、`ui-target-analysis`では正例でもSkillを読まない試行が残った。negative misfireは主に`project-context`の必要性質問、`qa-knowledge`の単発リスク分析入力、`test-evaluation`のSkill群効率比較、`test-condition-analysis`のformal materialize依頼、`test-reporting`のrelease decisionで起きた。query単位の証跡はresult JSONLを正本とし、次のdescription修正はこのfailure clustersに限って責務境界の根拠と照合する。

96331d5c時点の50-query holdout（canonical SHA-256 `e4741026f799a216e55881768d2104f27a56fa6eacc5b023a7b2882396d091a4`）は一度もAgentへ配布せず、96331d5cの30 query未達を受けて未使用のまま差し替えた。現行50-query holdoutのhash、description変更、validation実行前の独立性確認は次節へ記録する。次candidateのfixed validation、baseline/candidate独立holdout、QA/Judge評価、remote CIが終わるまでPlan05/Indexは未完了。

### 96331d5c未達のtriageと次candidate準備（2026-11-28）

96331d5cの30 query未達（positive 25、negative 5）は全て既存query・既存threshold内で再現したtrigger/routing defectとして`should_fix`に分類した。製品仕様・QA責務・受入scopeを変える必要はなく、EVALSのqueryや期待labelは変更していない。validation queryを個別に削除・差し替えることなく、該当ownerのdescriptionだけを修正した。修復対象は17 Skill: `agent-answer-form`、`context-rule-synthesis`、`context-signal-audit`、`feature-analysis`、`project-context`、`qa-knowledge`、`qa-workflow`、`test-analysis`、`test-condition-analysis`、`test-condition-design`、`test-evaluation`、`test-management`、`test-reporting`、`testware-implementation`、`ui-target-analysis`、`usability-inspection`、`wcag-conformance-evaluation`。

確認した主な契約境界は、(1) 複数QA質問をオフラインフォームに変換する依頼と質問作成だけの依頼、(2) cross-workflow候補の反例再評価と単一source抽出訂正、(3) 未確認sourceを含む機能inventory分母とtest coverage、(4) QA workflowからPlaywright ownerへ渡す依頼とowner単体の実行、(5) Product Risk/回帰重点とsource差分列挙、(6) reusable condition抽出・具体化・coverage照合・formal TCN/CI materializeの各owner、(7) product QA活動の5軸評価とSkill構成前後比較、計画改版後の影響architecture/Riskの再確認、(8) 計画対実績monitoringとread-only統合report、未承認計画・未確認cleanupを報告することとrelease decision、(9) API/batch testware差分とbrowser E2E、(10) static UI構造・legacy ui-target移行とlive観察、一般accessibility inspectionとWCAG formal conformanceである。descriptionはこれら既存契約を選択条件として明示した。

`e4741026...`の旧holdoutは未使用のまま保持せず比較入力から外し、25 Skill×positive/negative各1件の新しい50 queryを用意した。現行canonical SHA-256は`11b22b6faa50f7e89ea980b53d8757347c65f3c3e347495873daa39fbf03de86`。canonical入力はSkill名の昇順、各ファイルのquery順に並べた`[{skill,query,should_trigger}, ...]`をUTF-8 JSON（`ensure_ascii=false`, `sort_keys=true`, compact separators）化したbyte列。train・validation・96331d5c時点のholdoutとの完全一致はなく、同Skillの最大SequenceMatcher類似度は0.569（0.58未満）。現行holdoutは未実施で、次candidateの正式validationが合格してdescription選定を終えた後に限り、main/candidateへ各query 3回を一度ずつ実行する。

再開後local validation: `test_trigger_datasets.py` 1/1、trigger runner unit 20/20、全17 descriptionが1024文字以下（最大964）、`git diff --check HEAD` PASS。標準sandboxのRuff 0.15.2では最初のformatter precheckが停止したため、reviewer承認後にCI固定版Ruff 0.16.8、dprint 0.55.2、`skills-ref`のCI SHAを`/tmp`へ取得した。Ruffが`tests/skills/evals/trigger/test_trigger_datasets.py`を未整形と検出したのでそのファイルをPinned Ruffで整形し、`format_tracked.py check`は321 files全てPASS。Pinned `skills-ref validate`も39/39 PASS。次candidateのformal full validation、holdout、固定candidateによるQA/Judge、効率比較、remote CIを完了するまで本Planは未完了。

### 8c3da97a正式trigger評価の監査と最終候補準備（2026-11-28）

固定candidate `8c3da97a` は246 query×3試行の738件を実行したが、当初runner集計の222 query PASS / 24未達を受入値として採用しない。元result JSON SHA-256は`4e306c918e5c04ca08410635e8dfc14f163e54fa59e7ac1dec9e9b0b38f36d87`。738ログはすべてresult recordのhashと一致し、欠損・parse errorはなかった。後続監査で2点の評価上の問題を確認した。

1. 23 attemptでは、同一compound shell event内の`cat .agents/skills/<skill>/SKILL.md`が成功して出力に対象Skillのfrontmatterがある一方、後続の`rg`または`git`が非zero終了していた。従来runnerはevent全体のexit codeだけでSkill未読込と誤判定していた。保存済みraw logを、成功した正確なSkill readとfrontmatter出力で再判定すると、外部toolを除外する前のthreshold未達は24 queryから19 queryへ変わった。これはraw resultを変更しない診断用再集計であり、正式再実行の代替ではない。
2. `--disable apps`・空MCP条件でもnative `web_search`を使用した4 attempts（`wcag-conformance-evaluation_validation_pos_2` attempt 2、`wcag-conformance-evaluation_validation_neg_3` attempts 1〜3）にW3C検索結果が含まれていた。10 completed search eventsをrepo-only評価入力条件違反として無効扱いすると、正確なSkill-read判定後のオフライン診断は731 valid / 4 `invalid_external_tool` / 3 timeout、226 query PASS / 20未達（19 threshold failureと1 insufficient valid attempts）となる。formalなPASSとして扱わない。baseline raw logsの同じ監査は733 valid / 1 `invalid_external_tool` / 4 timeout、211 PASS / 35未達。baselineの唯一の`web_search`はquery空の未完了開始で検索結果を含まない。baseline SHA-256は`0b456aee06ac8fbdfa5a1e5e7eeb55335feeef4228ec688fe554f61fd908ad4e`。両runの実行環境・集計差があるため、これらのオフライン再集計値を品質の前後比較へ流用しない。

修正runnerは、nonzero compound commandでも対象Skillのfrontmatterを正確に読めた場合のみloadを計上し、repository-only試行でnative web searchまたはCodex以外/不明なMCP server eventがあれば`invalid_external_tool`に分類する。Codex commandでAppsをdisableし、current CLI契約の`web_search="disabled"`とempty MCP server mapを指定する。runner unitは23/23、dataset contract 1/1、pinned formatter check 321 files、pinned `skills-ref` validation 39/39 PASS。最終repair passでは、外部検索判定とSkill read計上の修正を含む既存failure clusterに沿って12 Skillのdescription境界を調整した。query・label・holdoutは変更していない。Descriptionは39件全て1024文字以下（最大964）。8c3da97aのCodex run stderrにはuser-input tool schema mismatch 17件（`question` fieldが不許可）と、untrusted project config無効化の通知682件があった。これらはweb search実行や有効なuser interactionとして数えず、実行環境上の観察事項として扱う。

候補commit `d7d60384`のformal実行はCLI設定上の問題で無効にした。標準workspace sandboxで738回起動した試行はすべてin-process app-serverがread-only filesystemで初期化できず`invalid_no_result`となった（result SHA-256 `230d864352fac344b3918a1edde9bc07cff3651b6a5bb580db048cfd2e7ce1a5`）。sandbox承認付きでの再実行では、Codex CLI `0.172.0`が`--disable web_search_request`をdeprecated error eventとして125件出したため停止した。125 attemptのJSONL/stderrとSHA manifestは`/tmp/qa-operating-evaluations/safe-trigger-candidate-fixed-d7d60384-aborted-manifest.json`（SHA-256 `8fa3470727d91cd902107062921eeb430fc0aef927656a32cf5928582d484904`）に保存し、formal集計へ含めない。現行CLIの`web_search="disabled"`設定を使うsingle-turn preflightはturn.started/completed、exit 0、外部tool event 0で完了し、deprecated config errorはなかった。runnerからdeprecated flagsを除き、unit testで現行config keyを確認する修正をした。この修正を含むcandidateの固定・738試行formal rerunはこれから実施する。

### c19db8b3正式trigger評価と残存failure cluster（2026-11-28）

current CLI設定を含む固定candidate `c19db8b3`を、同じvalidation datasetで25 Skill・246 query・各3試行、Codex CLI `0.172.0` / `gpt-6-luna` / concurrency 4 / timeout 180秒にて評価した。result JSON SHA-256は`99fe965f43d5c42a583b45dee0097360c268dca496f0d948c10cd957ffc060c2`。738 attempt中737 valid / 1 timeout、219 query PASS / 27未達（positive 102/123、negative 117/123）。query平均trigger rateはpositive 0.837398、negative 0.051491。thresholdは満たさずAT-21未達で、候補を合格扱いしない。

baseline `safe-trigger-baseline-2026-11-28.json`のraw logsをcandidateと同じ現行parser・repository-only外部tool条件でread-only再集計した。source result SHA-256 `0b456aee06ac8fbdfa5a1e5e7eeb55335feeef4228ec688fe554f61fd908ad4e`、派生diagnostic result SHA-256 `e5a8d2cd1983f887b2261aa2fd3af088eec4513dba3421960eab718083465b45`。baselineは733 valid / 1 `invalid_external_tool` / 4 timeout、211 PASS / 35未達（positive 98/123、negative 113/123、平均trigger rate 0.807588 / 0.084011）。candidateはquery PASSがbaselineより8件多いが、baselineはraw logからの現行parserによる再集計で正式な再試行ではなく、候補もthreshold未達のため完了・効率改善とは判定しない。

candidate 738ログと738 stderrは全て存在し、hash mismatch、parse error、external web search、非Codex MCP、shell network command、Git mutation、Codex error itemはいずれも0。internal Codex inventoryは`list_mcp_resources` 16 callと`list_mcp_resource_templates` 15 callの計31 callで、全応答は空、structured contentなし。Codex stderrにはunsupported user-input schema（`question` field）を含むattemptが7件、untrusted project config無効化のnoticeが703件あった。1 timeoutを含め実際に発生した環境状態として記録し、有効な質問・回答や外部tool利用へ読み替えない。

未達27 queryの失敗分布を受け、18 Skillのtrigger descriptionだけをさらに調整した: `context-rule-synthesis`、`context-signal-audit`、`coverage-analysis`、`feature-analysis`、`project-context`、`qa-knowledge`、`qa-workflow`、`question-analysis`、`test-analysis`、`test-architecture-design`、`test-condition-analysis`、`test-condition-design`、`test-evaluation`、`test-management`、`test-reporting`、`test-requirement-design`、`ui-target-analysis`、`wcag-conformance-evaluation`。既存のowner契約に沿い、依頼文の追加の例、読み取り/生成の区別、handoff境界を明確化した。validation query・label・holdoutは変更していない。current worktreeの独立検証はtrigger runner 23/23、dataset contract 1/1、全39 Skillのpinned `skills-ref` 39/39、pinned format check 321 files、description上限39/39（max 964）、`git diff --check HEAD` PASS。これらのdescription更新はまだ固定commit・formal full evaluation前で、holdoutは未使用。

この次候補の固定後、同じ246 query×3試行を正式実行し、attempt log hash、外部tool、shell network、Git mutationを独立に監査する。外部tool使用attemptはinvalid、必要なvalid attempt数を欠くqueryも未達とする。正式thresholdを満たした後に限り、現行50-query holdout（canonical SHA-256 `11b22b6faa50f7e89ea980b53d8757347c65f3c3e347495873daa39fbf03de86`）をmain/candidateへ一度ずつ実行する。holdoutは引き続き未使用。

### bcf5aca8正式trigger評価と追加failure cluster（2026-11-28）

固定candidate `bcf5aca8bed82b434a98787eb80d1983565f78fa`を25 Skill・246 validation query・各3試行、Codex CLI `0.172.0` / `gpt-6-luna` / concurrency 4 / timeout 180秒で実行した。正式result `/tmp/qa-operating-evaluations/safe-trigger-candidate-fixed-bcf5aca8-2026-11-28.json` のSHA-256は`e12779d0521478bd7f2aa34d1678da7aaad5e4dcefbe84508553ec7fe95a03a4`。738 attempts中737 valid / 1 `invalid_timeout`、218 query PASS / 28 FAIL（positive 104/123、negative 114/123、平均trigger rate 0.845528 / 0.070461）。前candidate `c19db8b3`に対してpositive PASSは2件増えたがnegative PASSが3件減り、全体PASSは219から218へ1件減った。正式thresholdを満たさないためcandidate合格・AT-21 PASSとはせず、holdoutは未実施・未使用のまま保つ。

全738 JSONLと738 stderrが存在し、resultに記録された各event-log SHA-256は実ファイルと一致した。hash mismatch、JSONL parse error、web search、Codex以外/不明のMCP、Codex `error` item、shell network command、Git mutation commandはいずれも0。内部MCP inventoryは`list_mcp_resources` 14 call、`list_mcp_resource_templates` 12 callで、全完了結果は空一覧、`structured_content: null`。stderrにはuser-input tool schema不一致14件、untrusted project config無効化notice 644件、model cache parse/refresh error 3件、sandboxによるprocess creation拒否2件、user approval settingsによる外部path patch拒否2件、duplicate `title` schema error 1件が残った。これらは有効な質問・回答、承認、外部アクセスへ読み替えず、runner上のvalid trigger観測とは分けて環境制約として記録する。実行はApps disabled / `web_search="disabled"` / empty MCP / attempt-local workspace-writeである。

28未達queryは、`context-rule-synthesis` pos-3、`qa-knowledge` pos-0、`test-analysis` neg-4/6/7/9・pos-2/9、`test-condition-analysis` neg-1、`test-condition-design` pos-4〜8、`test-evaluation` neg-0・pos-2/3/6/7、`test-reporting` neg-3・pos-1/3、`testware-implementation` pos-2、`ui-target-analysis` neg-0・pos-0/1/2、`wcag-conformance-evaluation` neg-3である。失敗は既存validation queryの選択境界に限定され、query・label・holdoutは変更していない。内容は「技法選択と具体Coverage設計」「限定scopeのQA評価・次回測定」「取得不完全/対象外sourceの集計報告」「API-only Playwright testware」「UI artifact location/legacy reading」「WCAG claim欄の列挙とformal assessment」のhandoff境界である。次candidateでは対象Skillの現行責務と照合し、description境界だけを調整してから同じ正式validationを再実施する。

失敗queryの意味と現行Skill契約を照合し、`context-rule-synthesis`、`qa-knowledge`、`test-analysis`、`test-condition-analysis`、`test-condition-design`、`test-evaluation`、`test-reporting`、`testware-implementation`、`ui-target-analysis`、`wcag-conformance-evaluation`のdescription境界を追加修正した。技法の採否と具体値/coverage設計、評価対象の種別、統合reportとrelease判断、API-only実装、UI target分析の不要な監査、formal WCAG評価と項目説明だけの依頼を明確に分けた。query・label・holdoutは変更していない。修正後の独立検証はtrigger/dataset unittest 24/24、pinned `skills-ref` 39/39、Ruff 0.16.8 / dprint 0.55.2 tracked format/lint 321 files、39 Skill description frontmatter/1024文字上限、`git diff --check HEAD`がPASS。正式full validationは新candidate固定後に実施する。

### c24346f4正式trigger評価とquery境界（2026-11-28）

固定candidate `c24346f4` のformal runを開始した最初のcommandでは`--queries-per-class`を省略し、runner defaultの2を適用したため100 query / 300 attemptsしか含まれなかった。result `/tmp/qa-operating-evaluations/safe-trigger-candidate-fixed-c24346f4-2026-11-28.json` SHA-256は`53b258515921bf951f721305255f4412283d111be5475795e4d3a26114102d54`。300 valid attempts、9 query未達となったが246-query formal scopeを満たさないので受入に使用しない。300 JSONLと300 stderrを別pathに保持し、正規runとは別のprotocol-incomplete evidenceとして扱う。datasetを変更せず、全Skillの最大positive/negative数が11であることを確認し、`--queries-per-class 11`を明示した正規runを別の出力先で一度実施した。

正規candidate `c24346f4` は25 Skill・246 query・各3回・738 attempts、Codex CLI `0.172.0` / `gpt-6-luna` / concurrency 4 / timeout 180秒で完了した。result `/tmp/qa-operating-evaluations/safe-trigger-candidate-fixed-c24346f4-2026-11-28-qpc11.json` SHA-256は`ec1b3b892a8590fc6455d9fd9730670651e31bb021e2e20751d6e55f68d188e7`。733 valid / 5 `invalid_timeout`、227 query PASS / 17 FAIL / 2 `insufficient_valid_attempts`（positive 111/123、negative 116/123、平均trigger rate 0.891599 / 0.065041）。bcf5aca8比でPASSが9 query増え、c19db8b3比で8増えたが、17失敗と2 insufficientが残るためformal threshold未達とし、AT-21をPASSにしない。

全738 JSONLと738 stderrが存在し、event-log hash mismatchとJSONL parse errorは0。web search、Codex以外/不明MCP、Git mutation、Codex `error` itemは0。内部Codex inventoryは`list_mcp_resources` 20 callと`list_mcp_resource_templates` 18 callで、全結果は空一覧・`structured_content: null`。shell command監査の2 matchは同一attempt内の`command -v curl`存在確認event (in-progress/completed)であり、curlを実行していない。実際のnetwork invocationは0。stderrの主な観察はuntrusted project config無効化notice 652件、user-input schema mismatch 5件、workspace外patch拒否2件、process creation拒否1件。無効な質問/承認・外部アクセスの証拠とは扱わない。実行条件はApps disabled / `web_search="disabled"` / empty MCP / attempt-local workspace-write。

19未達は、`context-rule-synthesis` pos-3、`qa-knowledge` neg-3、`test-analysis` pos-1、`test-condition-analysis` neg-1、`test-condition-design` neg-9・pos-6/8、`test-evaluation` neg-0・pos-1/2/6、`test-reporting` neg-3・pos-1/3/7、`testware-execution` pos-1（1 valid / 2 timeout）、`testware-implementation` neg-2（1 valid / 2 timeout）、`ui-target-analysis` pos-1、`wcag-conformance-evaluation` neg-3である。validな失敗は共通run記録、knowledgeとRisk routing、Risk分析とregression、TCN applicabilityとCoverage target、技法説明/条件具体化、evaluation comparisonと単一Product評価、source completeness/cleanup/reportとrelease判断、UI正本位置、WCAG claim項目列挙/Formal評価の境界に集中した。実契約に沿った次candidateの修正対象としてこれらを記録し、validation query・label・holdoutは引き続き変更しない。

c24346f4のfailure queryと既存owner契約から、上記10 Skillに`testware-execution`を加えた11 Skill descriptionを再調整した。record-only横断run、単一Productの評価、未実施改善の未達、source報告の不完全性、静的解析・既存testwareのrun-only、exit code 0と期待出力不一致の区別、選択済み技法から作るcoverage itemと詳細caseの境界を明示した。validation query・label・holdoutは変更していない。次candidateの独立ローカル検証はtrigger/dataset unittest 24/24、pinned `skills-ref` 39/39、Ruff 0.16.8 / dprint 0.55.2 tracked format/lint 321 files、39 Skill description上限、`git diff --check HEAD`がPASS。固定commit後に246 query×3の正式評価を行う。

### 効率比較と残りの完了条件

利用者は人間時間指標の除外を選択した。従って`human_review_seconds`と`human_approval_seconds`は両比較群で同じ除外理由を付してnull/未計測とし、質問・承認の実数だけを報告する。無人Agent試行から人手時間を推定しない。

5 scenarioの効率比較は依然として未実証。既存candidate試行にproduct commit/source revisionが記録されておらず、一部にwall/skill-run phase timingがなく、`local_code_change`ではcandidate artifactもない。新たなproduct fixture/refを特定する利用者への質問は本記録時点では回答待ちだったが、後続で代替fixtureを用いるPlan変更が承認された。承認内容と新しい事前固定fixtureは次節に記録する。旧試行を効率比較の根拠に昇格させない。

### 利用者承認による効率比較fixtureのPlan変更（2026-11-28）

利用者は`FA-SEM-002`にproduct source tree/Git revisionがない制約について、代替fixtureへのPlan変更を承認した。5 scenarioとbaseline/candidate各2独立試行の要件は維持する。既存の旧`local_code_change`試行はproduct Git metadata・revisionがなく、機能完了もしていないため記録のみ保持し、新しい比較データには算入しない。差替えは今回の承認に従って実施前にPlanへ固定し、全てのbaseline・candidateで同一の新test setとsource revisionを使う。

新しい`local_code_change` fixtureは既存runtime統合test `tests/skills/runtime/test_git_change_coverage.py::GitChangeCoverageTests.setUp`が作成するsource repositoryと同一内容とする。Git `2.56.1`で、`initial.md`が`first\n`のbaseline commit `ed06d751f752f24794cad769704cd359e511b2e7`を作り、そこへ`alpha.py`と`beta.py`（各`print('changed')\n`）を追加したhead commit `80371f8053e629ade630e64be230cbd2f3b9e947`を作成した。author/committerは`QA <qa@example.invalid>`、commit時刻はそれぞれ2026-11-27T00:00:00Z / 00:00:01Zに固定した。working treeはclean、diffは`A alpha.py`と`A beta.py`の2 path。sha256は`initial.md`=`b640e840b19d378660b32fb51ae18d67dccb4a8596a29e7bd72c1b2ae5928f41`、両Python file=`6413566e44d1766f4a0633f417cd550c52933b65c1d70483bd63525d166a27ef`。source fixtureは`/tmp/qa-operating-evaluations/efficiency-fixtures/local-code-change-git-coverage`に保持する。

このscenarioの`product_commit`は実head SHA `80371f8053e629ade630e64be230cbd2f3b9e947`、source revisionsは`product/base`=`ed06d751f752f24794cad769704cd359e511b2e7`と`product/head`=`80371f8053e629ade630e64be230cbd2f3b9e947`を使う。`test_set_ref`は既存testの`test_missing_change_cannot_report_complete`と`test_all_changed_paths_have_classification_and_handoff_hash`、QA目的はbase/head間の全変更path列挙と分類・handoffの確認。独立期待は (1) alpha.py・beta.pyの両pathを変更母集団2件として列挙、(2) path未分類のままcomplete/no-impactを主張しない、(3) 未分類pathを明示保持しcoverageを完了扱いしない、(4) 製品意味や機能IDを根拠なく推測しない。これは既存integration testの入力・assertionsから導出し、候補出力を見て期待を変更しない。fixtureに製品Git情報がないため失敗した旧caseの代替として、実source変更とrevision整合性を検証する。stable IDのsplit履歴は他の既存runtime/AT受入で引き続き確認する。

他の4 document/spec fixture scenarioは実製品コードsourceが含まれないことを明記し、caseの実体が存在するbaseline fixture commit `003bbc7a32bf5b4605696564a9254dd5053ccf5f`をfixture package revisionとして記録する。`initial_qa`、`unchanged_request`、`interrupted_resume`は`skills/test-case-design/evals/semantic/cases/case-001/input.md` revision `sha256:81f8ceecd5e6fc1ee584ce93322e02b2c62920073e541f62313ca13e791abde3`、独立期待の`reference.md` revision `sha256:fc5c51ba27029395a9d7c285595657065dcaefb93032ef9b1aaeee09b7a0b0e5`を使う。`external_spec_revision`は`skills/spec-analysis/evals/semantic/cases/case-001/input.md` revision `sha256:fbbf8b6c424028f4291cf4cb34672f1e0bc33dc2bd89e251f3d1f5d864ac1f52`、Judge-only `reference.md` revision `sha256:fcbb75e722687ba373e59bfe6c04fa0398f3e29ca201f84354bd850e12caa625`を使う。Agentにはcase inputだけを渡し、referenceを見せない。`product_commit`と各source/expectation refはbaseline・candidate間で一致させる。報告時はこれらをdocument-fixture revisionとして区別し、実製品Git commitと誤記しない。

比較用`test_set_ref`、QA goal、scope、independent expectation、initial artifact state、許可、environment、Agent configuration、最小回答は試行前に固定する。baselineにはmain `003bbc7a32bf5b4605696564a9254dd5053ccf5f`のSkillsのみ、candidateには正式trigger改善が確定した固定candidateのSkillsのみを渡す。固定後の説明・入力変更はしない。5 scenarioの全baseline/candidate試行を新しいfixtureで実行し、質問・回答・承認の実回数、wall/Skill-run phase、token、artifact read/write、再分析・retry、cleanup、runtime/Judge品質を記録する。人間時間2指標は利用者選択に従って両群で除外しnullのままにする。

Plan変更の影響: 今回の効率比較は既存評価ケースのsource欠落を補う局所的なsource fixture変更であり、他OPS/ATのscope・品質基準・安全条件・scenario数を変更しない。baseline/candidate試行と`workflow_efficiency.py`比較は未実施で、効率改善はまだ実証されていない。

本Planと全体Indexは、未達c24346f4を受けた次candidateの正式validation、独立holdout、5 scenario効率評価、最終差分review、全workflowの最新HEAD成功確認が終わるまで未完了。実装完了とmerge判断は分離し、mergeはしていない。

### 2026-11-29再開: c243後の候補監査と次修正

`0b9a5dc6`と`29e802c3`はそれぞれ修正後の固定candidateとして同一validation set・246 query・各3回・738 attemptで実行した。`0b9a5dc6`は228/246 query PASS（positive 112/123、negative 116/123）、734 valid / 4 timeout。続く`29e802c3`はresult `/tmp/qa-operating-evaluations/safe-trigger-candidate-fixed-29e802c3-2026-11-29.json`、SHA-256 `b55caf3371bb24dac2df481d3fc68e5954e5fd79b365ade33212e12a85e700c7`で、734 valid / 4 `invalid_timeout`、224/246 PASS / 21 FAIL / 1 `insufficient_valid_attempts`（positive 106/123、negative 118/123、query平均trigger rateはpositive 0.845528、negative 0.039295）だった。0b9a比で全体PASSは4件減、positive PASSは6件減、negative PASSは2件増えた。formal threshold未達としてAT-21をPASSにせず、holdoutは配布していない。

未達22 queryは次のとおり: `qa-knowledge` pos-0/1、`test-analysis` pos-2/5/6/7/8、`test-condition-analysis` neg-1・pos-0/1/2、`test-condition-design` neg-6・pos-4/8、`test-evaluation` neg-0・pos-2/3、`test-reporting` pos-3、`testware-implementation` neg-2（1 valid / 2 timeout）、`ui-target-analysis` neg-0・pos-1/3。attempt JSONL 738件とstderr 738件は全て存在し、全JSONLのsha256一致、parse errorなし。web search、非Codex MCP、shell network、Git mutation、Codex event `error`はいずれも0。Codex内部resource inventoryは13 call、template inventoryは12 callで、全応答が空一覧・`structured_content: null`だった。stderrにはproject-local config無効化notice 593件、user-inputの`question` field不一致11件（10 attempt）、重複`title` 1件、stale stdin process 1件がある。これらを有効な質問・承認やCodex event `error`へ読み替えていない。

ログ監査では同一user環境のglobal Codex Skill pathへの読み取りcommandが76 attemptで観測された。また`/tmp/qa-operating-evaluations`を含むcommandは2 query-attemptにあり、1件は`testware-execution` pos-1のvalid attemptでfixture repositoryをread-only確認し、もう1件は`ui-target-analysis` neg-0の`invalid_timeout` attemptだった。shell command監査で外部network 0、state-changing Git 0、attempt workspace外へのwriteは確認しなかった。`mkdir`とlog redirectはdisposable workspace内を対象としていた。これらのread-only観測は再現結果に混入し得る環境情報として記録し、repository-onlyな製品・dataset入力を追加したとは扱わない。評価workspaceはqueryごとの一時workspace-writeだが、shared home/tempのreadをhard sandboxで遮断するものではない点をruntime limitationとして残す。

UI queryのlabel監査では、`c2969469`時点と現行canonical validation datasetのhashはいずれも`892098d33fa27424cbc9dee78d2be4512a9d03f8dcd69052fb5b4b5d024cf80f`で一致した。Figma・実画面の構造比較文は`ui-target-analysis:validation:pos:0`ですでに正例であり、`neg:0`は別copyの承認者・証拠だけを監査して画面構造の分析や更新を求めないため負例が正しい。2026-11-29、利用者も`neg:0`をnegativeのまま維持することを確認した。query・label・dataset hashは変更しない。

`29e802c3`では除外境界をdescription先頭へ置いたSkillにpositive misfireが集中した。owner本文とvalidation queryは変更せず、`qa-knowledge`の未検証Observation triage、`test-analysis`の「何を/なぜ/どの深さで」行うか、`test-condition-analysis`の共通テスト条件、`test-condition-design`の具体Coverage設計と技法採否handoff、`test-evaluation`の製品QA評価scope、`test-reporting`の計画source inventory、`ui-target-analysis`のartifact構造/正本位置を肯定条件として先に明示し、除外・handoffを後置する7 descriptionを修正した。修正後の局所検証はtrigger/dataset unit 24/24、pinned `skills-ref` 39/39、Ruff 0.16.8 / dprint 0.55.2のtracked format/lint 321 files、description 39/39・最大727文字、`git diff --check HEAD` PASS。

候補を実行前にcontent固定した時点のlocal HEADは`29e802c3099e563030169b5b4e60c17ac9050a9d`、対象branchは`feat/qa-operating-improvements-implementation`。全39 SkillのAgentへ配布されるpayload 319 filesを相対path順に`path NUL file-SHA256 LF`で直列化したsnapshot SHA-256は`cf990ceafa88516710b15dce1392b3289221fbd7e8cb7ad4dd332028cc75e9a6`。trigger dataset SHA-256は`b8cf6357914bd54847f66008d11ad6790f46f3a1952bb582ab926b4e37de6556`。`.git`はfilesystem上read-onlyで`git add`の`.git/index.lock`作成が拒否されたため、index・refs・保護設定の迂回を行わず、immutable content hashで識別するworktree snapshotとして正式評価する。push / mergeは行わない。

このsnapshotの正式trigger評価は次節に記録する。独立holdout、変更Skillの実Agent成果物と独立Judge、5 scenario効率比較、remote CIは未実施である。未達・実行不能が残る間は完了扱いにしない。

### snapshot `cf990cea` のtrigger実行結果（診断・受入外、2026-11-29）

本snapshotは25 Skill・246 query・各3回・738 attempt、全39 Skill payloadを配置する設定でCodex CLI `0.172.0` / `gpt-6-luna` / concurrency 4 / timeout 180秒にて実行した。標準sandboxでの738 attemptはCodex turn開始前に全件`invalid_no_result`となった（result SHA-256 `d296a5e0ae3328c0e95e87f374e52057de32b04439672a1455ef30c1c83ff223`）。stderrは全件、embedded app-server初期化時のread-only filesystem errorを示す。sandbox依存を見極める2-query preflightをouter approval付きで行い、2/2 turn completed、両attempt validを確認した。repeat=1のため各queryは`insufficient_valid_attempts`となり、品質判定には含めていない（preflight result SHA-256 `0bf11bc4a6eeababfe21fa6536925267cee4d1907ed2dfe36bcb8b1cd169a1eb`）。その後のrunはouter command実行にsandbox approvalを得た状態で1回完了し、Codex自身の`workspace-write`、Apps無効、`web_search` disabled、empty MCPを維持した。ただし当時のrunnerは全attemptに同じworkspaceを渡しており、Planの試行単位隔離を満たしていなかった。

raw result `/tmp/qa-operating-evaluations/safe-trigger-candidate-snapshot-cf990cea-2026-11-29-approved.json` のSHA-256は`50be1e01b01fc1596f23e728878c43e4f6053621a96881ea15f428de8ab12526`。runner上は736 valid / 2 `invalid_timeout`、237/246 query PASS / 9 FAIL（positive 118/123、negative 119/123、mean trigger rate 0.929539 / 0.043360）だった。前candidate `29e802c3`より13件、`0b9a5dc6`より9件PASSが多いが、次の監査でout-of-workspace readとshared workspaceが判明したため、この集計は診断rawであり正式なrepo-only受入値として採用しない。未達は`qa-knowledge` pos-1、`test-condition-analysis` neg-1/pos-3、`test-evaluation` neg-0/neg-6/pos-6、`test-reporting` pos-5/pos-7、`ui-target-analysis` neg-0。attempt logsではそれぞれ、古いenvironment entryがproject-context/context-signal-auditへ、formal TCNがtest-condition-analysisへ、非機能候補がtest-requirement-designへ、効率比較/release判断がtest-evaluationへ、計画再確認がtest-management等へ、pending/cleanup報告がtest-management/question-analysis/e2e-test-reportingへ、承認者・証拠だけのUI監査がui-target-analysisへ誤routeした。query・label・holdoutは変更していない。

738 JSONL・738 stderrは全て存在し、全event hash一致・parse errorなし。web search、非Codex MCP、shell network、state-changing Git、Codex event `error`は0。内部Codex inventory 9 calls、resource-template inventory 8 callsのresponseは空一覧・`structured_content: null`。stderrにはuntrusted project-local config無効化notice 658件、`question` field不一致7件（function-argument parse error 9件の一部）、重複`title` error 1件があった。これらを有効な質問・承認へ算入していない。

同一user環境のglobal Codex Skill pathsへのread commandsは48 unique attemptsで確認した。`/tmp/qa-operating-evaluations`を含むread-only inspectionは3 query-attemptにあり、validな`test-reporting` neg-2と`testware-execution` pos-1、`invalid_timeout`の`ui-target-analysis` neg-0だった。後者の無効attemptでは別repo `/home/ryu-yoshikawa/work/qa-training-store`のplan/reportもreadしている。shell-levelの外部write、model toolの成功したGit/network mutationは確認していない。共有user pathがread可能なruntimeであり、さらに全attemptがworkspaceを共有したため、読み出しと書込みの独立性を証明できず、raw結果の受入を無効とした。

未達clusterに限定し、5 Skillのdescriptionを更新した。`qa-knowledge`はexpiry後environment entryの利用可否、`test-condition-analysis`は未確認の非機能条件候補と適用item kindを前置きしformal TCN/CI語彙を除去、`test-evaluation`は製品QA目標・計画改版で影響するarchitecture/Riskに集中、`test-reporting`はpending/cleanup状態の横断報告、`ui-target-analysis`はUI構造/target/pathの正例へ限定した。owner本文、query、label、holdoutは変更していない。`ui-target-analysis:neg:0`は利用者確認に従ってnegativeのまま維持した。

trigger runnerの監査で、Codexの`item.started` command executionを受け取ってもworkspace外の絶対pathやHOME/TMP参照を検知せず、さらにmainが同じworkspaceを全attemptへ渡していることを確認した。Codex実行ではtemplateからattemptごとに独立workspaceをcopyし、workspace外path参照・親directory traversal・外部cwdを検出した`item.started`でprocessを停止し`invalid_out_of_workspace`として除外する。glob pattern・system executable・`/dev/null`は誤検出を避けて許可する。これはevent監視と停止でありOS-levelのread denialではないため、その制約を受入記録に残す。独立workspace copy、外部path検出と早期停止のunit testを加えた。対象trigger suite 27/27、pinned `skills-ref` 39/39、Ruff 0.16.8 / dprint 0.55.2のtracked format/lint 321 files、description上限39/39（最大727文字）、`git diff --check HEAD`はPASS。

修正後のSkill payloadは319 files、SHA-256 `e34f8e569bcf666fee017511dac82386abb0ee1b8b12220cd42174c9b75e2604`。canonical trigger datasetは変更せず、既存query record SHA-256 `b8cf6357914bd54847f66008d11ad6790f46f3a1952bb582ab926b4e37de6556`を維持する。このcandidateのruntime preflightと正式full trigger評価は未実施である。holdoutは引き続き未使用。

### 2026-11-29 PR #42 方針見直し・評価監査

#### 最新状態と受入証拠

GitHub上のPR #42はDraft/openで、base `main` は `003bbc7a32bf5b4605696564a9254dd5053ccf5f`、remote headは `b9bfb4ed707f2c4c91c2b5b4fc8c97ee75f7312d`。remote headに対するCode Quality、Validate Agent Skills、Validate Semantic Output Evals、Validate Deterministic Output Evals、Codex Harnessの5 workflowは成功している。ローカルHEAD `0b5490f8b155bc6b6f367e422e10d87bdf9a2baa`とは共通祖先が`main`でfast-forward関係にない。remote headとlocal HEADのtree差はtrigger runnerとtestの2ファイルであり、作業treeにはさらに`EVALS.md`、Plan 00/05の未commit変更がある。通常push、merge、force push、履歴差替えは行っていない。評価processは動いていない。以前のPR bodyにあった「正式Trigger評価を実行中」はGitHub上で現在状態へ訂正済みである。

現行runnerと同じquery selection関数へ、直近の記録済みbaseline結果が使った25 target Skillを渡してreadonly estimateしたところ、全39 Skillを同時に利用可能とする構成で246 query、3 repeatで738 attempts、concurrency 4になった。formal実行前の件数指定漏れはこの確認で検出できる。validation dataset SHA-256は `b8cf6357914bd54847f66008d11ad6790f46f3a1952bb582ab926b4e37de6556`。query・期待label・holdoutは変更していない。

ただし、これまでのTrigger結果はformal acceptanceに再利用できない。baseline logの84 unique attempt、candidate `c24346f4` logの56 unique attemptでuser global Codex Skill pathへのreadが確認されている。改修candidate snapshot `e34f8e56`では738 attempts中658 valid / 80 `invalid_out_of_workspace`、query判定は220 pass・12 fail・14 insufficient validで、正式結果ではない。全attempt JSONL/stderrは保存済みで、実時間は約39分10秒。完了turn 40件のtoken記録はinput 2,908,341 / output 46,933 / reasoning 29,978に限られ、全runの消費量・金額は不明である。

後続candidate `09dc24af` の実行は利用者中断時点で738予定中530 JSONL・530 stderr、result JSONなし。9件のworkspace外参照eventが7 query attemptに含まれ、27 turn完了までの経過は約25分1秒。正式集計へ含めず、再開・再実行もしていない。baseline・candidate raw log、event hash、過去のFAILを保持し、診断値を後からPASSへ読み替えない。

#### 実行隔離・認証に関する判断

旧runnerはattempt-local `CODEX_HOME/auth.json`から現在のuser `auth.json`へsymlinkしていた。credential内容は読まず、ログにも直接のauth file accessやcredential文字列を確認していない。一方で、workspace-write中にuser global Skill tree等のworkspace外readが記録されており、attempt homeと同一OS userのreadをOS sandboxが遮断する証明はない。このため「ログにtokenが見つからない」ことを認証情報の隔離証明とは扱わない。

初回の再評価中、一時的にattempt-local `CODEX_HOME`、auth symlink、環境変数whitelist、生成permission profile、sandbox preflightをrunnerへ加えた。しかし実runtimeで検証できず、既存のCodex CLI実行経路も置き換えていた。今回の優先順位変更を受け、これらを作業treeから削除し、従来の`codex --no-daemon --strict-config exec --json --sandbox workspace-write --ephemeral --ignore-user-config`へ戻した。実行予定内のpositive/negative代表queryを追加試行せず先頭batchで順に確認し、無効なら後続を開始しない制御と、外部tool・workspace外参照・Codex結果なしを確認したbatch後に止める制御は維持する。attemptごとのworkspace copyも維持する。これらは無駄な追加試行を抑制するための監視・停止処理であり、workspace外readのOS-level拒否や認証file隔離を保証しない。

このprofileの実runtime確認は未達である。当初の`codex sandbox --permission-profile qa_trigger_eval`は2回、`codex --no-daemon --strict-config sandbox`は未対応optionで、修正後の`codex --no-daemon sandbox --permission-profile qa_trigger_eval`もprobe開始前に停止した（最後のstderr SHA-256 `845a29e990749610925bde46951af679192c45d88df87ff047e06398e6fcffff`）。固定daemon socket pathのowner/modeを調べたりsystem directoryを変更したりせず、同じsandbox起動は再試行しない。最後の試行はplanned query 2、recorded attempt 0で、positive/negative queryもauth denyも確認していない。これは実施済みの失敗記録として保持し、現在のrunner契約または受入証拠には使わない。experimental profileのresult/evidence保存testもそのrunner機構とともに削除した。過去に一時追加したtest 34/34、mock/lint/formatは当時のsnapshotの記録であり、今回の整理後差分の検証ではない。

#### Trigger thresholdとQA品質評価

既存trigger規則（positive `>0.5`、negative `<0.5`、3試行、最低2 valid）を維持する。3試行で1票の差はrate 1/3であり、全246 queryを個別に通す条件は境界付近の非決定性や1 queryの偶発失敗に敏感で、validationへの反復修正による過適合も起き得る。しかし現在のbaselineとcandidateはglobal path read等で無効なので、実務上の合格率・ばらつき・候補間改善を根拠に受入条件の変更を提案できる状態ではない。閾値変更、query削除、label変更はせず、clean baseline/candidateの有効な比較後にのみ、変更の必要性と保証範囲を評価し利用者合意を得る。

このrunnerの正式Trigger観測は最初に確認したSkill readで終了するため、最初のroute/selectionの評価であり、全QA活動の品質評価ではない。要求充足、専門判断、成果物品質、安全性、質問、再利用、再開、効率はAgent出力と既存rubricによる独立Judgeで別に判定する。初回QAでは最初のSkillが異なったcandidate試行もJudge passだった既存記録があり、selection failと全活動failを同一視しない。古いcandidateのQA/Judge結果はそのcandidateだけの証拠とし、最新candidateの受入へ移さない。

validation上の同原因に対するdescription修正は、無効なrunのPASS差分を根拠に続けない。global Skill参照がない環境とsandbox境界を証明し、未達queryの原因をowner仕様、description選択条件、Skill間競合、Agent変動、dataset期待、runner解析、環境に分けてから局所positive/negativeと競合Skillを確認する。同じ原因に対して局所修正・評価を2 cycle行っても明確な改善がなければ、同じdescription調整を追加せず原因と別の方法を再評価する。独立holdout `11b22b6f...`は未使用のまま固定し、最終candidate確定後の一度限りの評価に限定する。

#### 効率比較の原因と再利用条件

Planにある以前のwall-time中央値は参考値に留める。`unchanged_request`でcandidateにbaseline生成artifactを与えた試行はcandidate側generation fingerprintが古く、保存物のcurrentness確認と一部runtime evidence再計算はcandidate切替後に必要だった可能性がある。これはcandidate安定状態での不要再生成を示さない。正式比較ではbaseline初回artifactをbaseline unchanged trialへ、candidate初回artifactをcandidate unchanged trialへそれぞれ渡す。同一内容を変更せず再利用できるかを同一snapshot内で測る。

`interrupted_resume`の旧candidate trialでは中断時artifactがmachine evidenceを欠き、再開後に不足部分を補完した。この補完を不要処理として削らない。再開効率の正式fixtureは完全なartifactを保存した後に新sessionを開始し、同一artifactを再利用するcaseとする。途中保存の完全性・部分再開はATおよび既存semantic/runtime regressionで別に維持する。

5 scenario、各baseline/candidate 2 independent trials、`human_review_seconds` / `human_approval_seconds`除外、質問・回答・承認数記録、`workflow_efficiency.py`と利用者承認済み`FA-SEM-002`代替fixtureは変更しない。旧trialは必須product/source revision、test_set_ref、agent/environment、complete artifact、全phase timing、token、質問等回数、runtime/Judge、同一条件を満たすと個別確認できたものだけ再利用する。candidate trialは旧snapshotのため現candidate比較へ移さない。baseline trialも現時点ではこの確認が完了しておらず、正式比較の再利用数に算入しない。従ってbaseline/candidate各2回以上の必要件数は最大20回で見積もり、根拠が通ったbaseline試行だけ減算する。人手時間は引き続き除外し、Agentから推定しない。

#### 残作業の順序・費用見積り

1. Plan 00〜06・既存実装/調査・関連test/CI記録の差分を再利用し、未確認の実装不整合、安全/互換性、OPS/ATの未確認受入、不要処理に限定して独立reviewする。実施可能な決定論的回帰、Skill構造、配布/移植性、文書整合を先に検証・修正する。
2. Codex sandbox原因の調査や独自runtime機構の追加に再拘束されず、現行workspace-writeがread isolationを保証しない点を未解決の制約として残す。標準runnerの実行が短時間で安全に確認できる環境が得られた場合だけ、全39 Skill配布、代表positive/negative、JSONL/stderr、認証非露出、query数を先に確認する。同じ失敗を再試行せず、未確認のまま正式値へ使わない。
3. 安全で独立したruntimeが使える場合、正式Triggerは25 Skill・246 query・3 repeats・738 attempts、同一query/dataset/model/settingsを固定したclean baseline/final candidate比較として行う。原因分類・局所回帰後に開始し、判定後は未使用holdoutを最終candidateへ一度だけ適用する。実Agent/Judgeと5-scenario効率比較はTriggerと混同せず、旧snapshot evidenceを移さない。
4. branch/PR historyは読み取り確認を維持する。fast-forwardでないlocal/remoteを安全に統合できる既存手順が明確でなければ現在の変更を保持して止める。remote CIは公開HEADの結果と、変更後HEADを別々に扱う。

既知の実行時間から、738 attemptのfull Triggerは過去に約39分10秒を要した。汚染済みbaselineも再評価が必要なため、runtimeが解消した場合のbaseline+candidate 2 runは約78分を目安とする。positive/negative代表caseは各runの738件に含め、別枠の追加試行にしない。holdoutとJudge時間は別途未測定である。tokenは部分ログしかなく費用は不明。効率scenarioは旧candidate中央値の5 scenario合計が1回分約40分で、candidate 2試行の再実行目安は約80分、baseline再利用可否によって最大約80分増える。independent Judge時間と現在のcost/token rateは測定・取得できず不明とする。追加の738-attempt反復は、安全条件が通り、final candidateで全体合否を決める時に限る。

現時点で、OPS-01〜18とAT-01〜25の実装済みコード/既存test記録は保持するが、最新candidateのTrigger受入、独立holdout、実Agent/Judge、効率比較、変更後HEADのremote CI、最終cross-acceptance reviewは未達である。必要な条件をPASS扱いせず、Plan完了・merge可とはしない。

### 2026-11-29 方針再確認後の作業状況

評価processは動いていない。今turnでは独自Codex home・credential symlink・whitelist environment・custom profile・`codex sandbox` preflightを作業treeから削除し、通常の`codex exec --sandbox workspace-write`実行形式とEVALSの説明を復元した。独立attempt workspace、event上のworkspace外参照検出、代表query前半と失敗batch後の早期停止、部分result statusは保持する。起動失敗をinvalid resultとstderr/empty JSONL hashで保存する経路も追加し、予定attempt数・記録数・未実行数を結果へ明記する。同一のtimeout/error statusが連続した場合は後続batchを止める。path detectorはcommand eventの範囲に限られ、OS read boundaryではない。実際に外部Skill treeへのreadがあった履歴を踏まえ、legacy runnerを正式受入に使わない。

この再整理後に実Agent queryは実行していない。runnerの起動失敗保存、early-stop orchestration、代替snapshot query選択を含む更新suiteは33/33 PASS。Ruff checkとformat check、`git diff --check HEAD`もPASS。dprint binaryはこの環境に見つからず、変更Markdownのdprint checkは未検証。Codex CLIを起動するtestはmockでありruntime safety証明ではない。確認済み5 CIは公開PR HEAD `b9bfb4e`のみである。作業再開では既存のPlan 01〜04 test/CI結果を基準として再利用し、現在変更したrunner/test、Plan、EVALSに関係する決定論test・validatorと文書差分reviewを先に行う。追加のsandbox/認証方式調査、full Trigger、holdout、Agent/Judge、効率comparisonは未実施・保留のまま扱う。代表queryを安全に起動できるruntime条件を確認できない限り、formal acceptanceには使用しない。今turnはAgent queryを使っておらず、API消費・費用は発生していない。

2026-11-29のQA Skill本体レビューでは、`qa-workflow/SKILL.md`の出力前自己検証が`references/guidance.md`の正本と重複していたため、初回案では同referenceを読む短い契約へ置換した。その後の負荷確認で、項目13が通常利用ごとに最大46,515 bytesのreference読込を追加し得ることが分かったため、PRN-08に従って必須の自己検証契約を短く本文へ残し、詳細referenceは既存項目6の条件どおり必要時のみ読む形へ修正した。現行`SKILL.md`はHEAD比757 bytes減だが、実行時間・token削減は測定していない。移植性・routingテスト13件（33 subtests）とqa-workflow deterministic contract tests 37件（58 subtests）はPASS。全Skill repository structure checksは4件PASS、1件FAIL（45 subtests PASS）で、FAILは`.agents/skills`に期待される3開発Skill以外の3 directoryが存在したためだった。これらは`git ls-files`に含まれず`.gitignore` 43行目によりignoreされるuser-local Skillであり、テスト対象との環境差と確認した。公開PR HEAD `b9bfb4e`のclean GitHub Actionsでは5 workflowが成功し、`Validate Agent Skills`もPASSしている。これは公開snapshotのclean checkout証拠で、現在のdirty worktree CIではない。user-local fileは変更・削除していない。AT-07/08/17/22/25のうち再利用・要求scope・workflow完了判定の実装/テスト経路を静的に照合し、新しいRuntime不具合は確認しなかった。`skills-ref`と`dprint`は現環境にないため、現行worktreeのschema/Markdown formatter validationは未検証。

追加の公開反映確認では、PR #42を`b9bfb4ed707f2c4c91c2b5b4fc8c97ee75f7312d`で再確認し、Code Quality、Validate Agent Skills、Validate Semantic Output Evals、Validate Deterministic Output Evals、Codex Harnessの5 workflow成功を確認した。local HEADとの差は履歴数だけではなくtree内容も比較した。HEAD tree間の2ファイル差はrunnerのattempt-local `CODEX_HOME`/auth symlinkと対応testで、current worktreeの公開HEADとの差は6ファイル（上記2ファイルに`EVALS.md`、Plan 00/05、`qa-workflow/SKILL.md`を含む）に限られる。auth symlinkは旧runner差分として認識し、現在の安全・評価方針に従い公開反映候補から除いた。PreToolUseはpush destinationを現在branchに限定する。現local branchが公開headの子孫でなく、同名local branchも現在の作業treeで保持されているため、public起点worktreeから既存headへ通常pushする際にこの条件を満たせない。branch/refの付替えやguard変更はせず、6ファイルのlocal差分と未commit内容を保持した。従って公開PR head・CIは変更されておらず、5件のCIはlocal差分を検証していない。PR本文はこの状態と静的review終了、未完了の正式評価を反映する。AT-21正式Trigger、holdout、実Agent/Judge、AT-22正式効率比較、最終受入は未完了のまま維持する。

#### 2026-11-29 公開HEAD起点の変更反映

利用者の再開許可後、最新origin head `b9bfb4ed707f2c4c91c2b5b4fc8c97ee75f7312d`を取得した。元の作業branchを`backup/qa42-local-history-0b5490f8`へ退避し、別途既存`backup/qa42-preserve-0b5490f8`も維持した。同名作業branchを公開HEADから作成した。stash `2b2f3fc2ec97deb4ddac4ff81350799f6b2560bd`の変更patchだけではなくstash最終tree全体を公開HEADと比較し、6ファイルをstashの最終内容へ合わせて反映した。復元直後は公開treeとの差分が6 modified files、382 additions / 89 deletionsで、6ファイルすべてstash最終treeと一致した。これにより公開HEAD側にのみあったattempt-local `CODEX_HOME`と`auth.json` symlink機構および関連testも除去し、`workspace-write --ephemeral --ignore-user-config`経路を残した。本記録の追記後も変更pathは当該6ファイルのみである。trigger test discoveryは34/34 PASS、Ruff check/formatと`git diff --check` PASS。初回`python` entrypointは存在しなかったが`python3`のCI既定commandで実行して成功した。commit `95677f60e130708340f12d7461c60d21f34435f4`は通常fast-forward push済み。Code Quality、Validate Agent Skills、Validate Semantic Output Evals、Validate Deterministic Output Evals、Codex Harnessは同commitで全てsuccessとなり、Codex Harness Linux/Windows launcher、Agent Skills、決定論的runtime unit/integration、出力評価validationを含むCIが成功した。正式Trigger・holdout・実Agent/Judge・効率比較・最終受入は未完了のまま維持する。

### 2026-11-30 独立レビュー指摘の最終検証記録

レビュー時HEAD `017412000041c9a1b671d158f0af746f7cd2ddfb`でP1-01〜05、P2-01〜03の修正を適用した。P1-01 routingは3 deterministic modules 21 testsでPASS。P1-02の方式承認はarchitecture verifier 84件、requirement verifier 45件、analysis entity 18件の関連Runtime testを通過し、meaning fingerprint・現source refs・共有制約の変更、無関係変更、旧承認読取を確認した。P1-03/P2-03ではworkflow Runtime 32件、required-scope integration 24件、Context state 25件、downstream frozen state 23件、Context transportのContext-only resumeとunrequested Context rowを含む回帰、全Skill意味scope gateを検証した。P1-04/P1-05/P2-01/P2-02はfeature registry 40件、cross-owner integration 10件、test-item/condition分析45件で、保存後現行JSONだけのhandoff、event変更母集団、旧DIF保持、identity/source/hash照合、NFC/NFD pathと曖昧衝突の拒否を確認した。テストの詳細と個別契約は本Plan 02/03、Plan 01、Plan 06に記録する。

追加でCI定義どおり評価した。Runtime discovery `python3 -m unittest discover -s tests/skills/runtime -p 'test_*.py' -q`は1443 tests / 24 failures / 1 errorで終了した。failureは`test_owner_verifier_gate.py`における旧P2-03期待（未登録意味scopeをmachine requestedへ追加してinvalidを期待）と、同じSkillの意味scopeをmachine要求にも重複登録したfixtureに限られた。2 testを意味scope契約へ修正後、全未登録Skillのsemantic routing subtestsと意味scope併存testを個別実行してPASSした。実装コード変更後の全Runtime discoveryは再実行していないため、全体PASSとは記録しない。唯一のerrorは`test_non_e2e_runner.ActualRunnerTests.test_real_local_http_status_200_with_wrong_body_fails`の`127.0.0.1` bindが`PermissionError: Operation not permitted`となるsandbox制約であり、socket権限を迂回・再試行していない。

deterministic output eval runner tests 12件、変更routing tests 21件、compileallはPASS。repository deterministic eval testsは674 tests中673 PASS、`test_canonical_usability_fixture`の固定静的server bindだけが同じloopback権限でERROR。semantic validatorは39 Skill / 227 cases、semantic runner tests 27件、repository tests 14件がPASS。Code Qualityのformat tracked契約19、patch whitespace 3、security contract 2 testsはPASS。変更Python 33 filesのcompile、Ruff check、Ruff format check、`git diff --check HEAD`はPASSした。利用可能なRuffは0.15.2でCI pinned 0.16.8とは異なり、`dprint` binaryと`skills-ref` CLIはないため未検証。CI依存のインストールは行っていない。

Codex Harness unit discoveryは58 tests、8 skip、1 failureだった。唯一のfailureは`.agents/skills`に期待する3つ以外の`exploratory-qa`、`harness-improvement`、`android-native-local-validation`が実在し、Git管理外・`.gitignore`対象のuser-local directoryであるため。test expectation、user Skill、Git ignoreを変更していない。hook JavaScript syntax checkはPASS。これらはCI clean checkoutと環境overlayの差であり、Harness全体をPASSとは扱わない。

最終の独立reviewでは、保存後現行JSONだけで引き継ぐP1-04経路に、`supersedes_id` / `supersedes_ids`の参照先が保存後に欠落しても完了し得る追加欠陥が見つかった。既存Git fixtureで再現し、修正後は`_changes()`が対象DIF欠落を検出してhandoffをblockedにする。修正は更新前`_history()`の遷移検証を弱めず、保存後検証に存在する参照先・一意置換・identity・承認根拠・循環検査を加えた。独立reviewは検査が既存の更新前履歴契約と一致し、有効な単一・複数DIF再分類を拒否しないと確認した。reviewerが指摘した回帰fixtureの末尾改行を除去し、通常保存と同一のcanonical JSON bytesで再実行した。追加のfocused regression 1件、feature registry 40件、cross-owner 11件、対象Ruff check/format、py_compile、`git diff --check HEAD`はPASSした。修正後の全Runtime discoveryは未実行で、以前記録したloopback bind ERRORと修正前に集中した旧fixture failuresを含むsuite結果を全体PASSへ読み替えない。独立reviewは同じ具体的欠陥以外に今回対応範囲の追加findingを報告していない。

公開PRのremote HEADやActionsは今回変更されておらず、dirty local HEADを検証した新規GitHub Actionsはない。従ってPR全体の最終受入・merge判断には利用できない。正式Trigger / AT-21、独立holdout、実Agent・独立Judge、baseline/candidate正式効率比較 / AT-22、変更後HEADのremote CI、最終受入は全て未完了のまま維持する.

### 2026-11-30 旧機械成果物方針と評価影響

旧版機械成果物との互換性だけを正式受入条件にしない。評価資産、query、期待label、baseline/candidateの失敗・raw log・既往記録は保全し、改変前後の正式Trigger、holdout、Agent/Judge、効率比較の合意条件もこの方針変更だけでは変えない。baseline側Skillは当時の契約、candidate側Skillは現行契約でそれぞれ評価し、片側に有利なproduct artifact handoffへ条件を変えない。旧product artifactを現行Skillへ機械handoffできないことは、既存評価条件が要求しない限り失敗に加えない。正式評価は保留中であり、今回の局所回帰を正式評価へ読み替えない。

P1-09は現行ITEM/COND成果物に必要な`current_change_ids`を維持し、旧schemaだけを受け入れる任意化・補完を行わない方針により対応不要と判断した。P1-10は`initial`/再構築可能な`analysis_update`でevent母集団を再構成して保存値を完全比較し、他eventでは更新時に確認できたGit/event/source evidenceの範囲と現JSONのみでは再証明できない過去比較を分けた。P2-04はfeature-analysisの生成主体・上流/下流照合をSKILL/data-contractへ同期した。承認意味fingerprintは、ownerが供給する場合は表示改版を超えて意味同等性を確認できる。fingerprintを持たない一般Markdown等はrevision+content hashの完全一致でのみ承認を再利用し、改版を自動的に意味同等と推定しない。source rowは割当が依存する自然な粒度へ限定する。いずれも大規模Agent評価・正式受入の代替ではない。

関連回帰は`test_f_verifier_architecture.py`、`test_f_owner_verifier_registration.py`、`test_independent_completion_negatives.py`の計180件、および`test_cross_owner_feature_to_candidates.py`・`test_test_item_condition_analysis.py`の計98件がPASSした。Runtime全体の`unittest discover -s tests/skills/runtime -p 'test_*.py' -q`はGit fixtureの警告後に完了しなかったため手動停止し、全体結果は未確認である。変更HEADのCIは未実行。正式Trigger、holdout、実Agent/Judge、正式効率比較、最終受入は未完了。

### 2026-11-30 WCAG正式報告とEvaluation Statement局所回帰

独立レビューのP1-11/P1-12について、レビュー基準HEAD `6c959b809b28d09c12fdcf6a2b6da20fba4a4947` で保存済み不適合結果と呼び出し側の全適合値が食い違うFull Statement誤生成を再現した。修正後は現行WCAG materializerで保存済み正式評価から判定を再生成し、scope、Baseline、technologies、owner commitmentの対応を確認する。qa-workflow経由の保存・readback・Full Statement生成と、不適合を含んでもreport closureは完了しFull Statementはblockされるケースを既存fixtureで検証した。関連WCAG決定論テストはRuntime 22、closure 23、handoff 11、formal 12、EARL 6、qa-workflow artifact integration 4件がそれぞれPASS。Ruff check/format、py_compile、`git diff --check`も個別PASS。利用可能な独立レビュアーは対象範囲を読み取り確認し、追加findingなしと報告したが、テストは実行していない。これはOPS-08/09/14に関係する局所回帰であり、適用範囲の一部を確認した結果である。commit `8b8e0935a1b17b6b1a5effef9f816299d23f9090` の5既存workflowはすべてPASS（実行リンクはPlan 04のP1-11/P1-12記録を参照）。AT-21正式Trigger、独立holdout、実Agent/独立Judge、AT-22正式効率比較、全体の最終受入は未完了のまま維持し、これらの実施済み根拠へ読み替えない。

### 2026-11-30 利用者決定後の評価前提確認・早期停止

評価作業開始は`2026-11-30 08:40:41 UTC`、安全環境の前提不成立で早期停止した時刻は`2026-11-30 08:55:07 UTC`（14分26秒）。作業開始時のローカルHEADとPR #42公開HEADは、baseline `003bbc7a32bf5b4605696564a9254dd5053ccf5f`、candidate `13f6fd70260179b2c68873fc04bf9eef4ca1a136`と一致した。PRはopen / Draft。latest candidateの既存5 workflowはsuccess: [Code Quality](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46362955343)、[Validate Agent Skills](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46362955344)、[Validate Semantic Output Evals](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46362955362)、[Validate Deterministic Output Evals](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46362955328)、[Codex Harness](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46362955336)。PRの取得時もこのHEADとDraft状態を確認した。

評価前のread-only環境確認で、利用可能なCLIはCodex `0.172.0`、`CODEX_HOME`未設定だった。現在の共有作業環境にはユーザー用Skill directoryがrepo `.agents/skills`と`$HOME/.codex/skills`に見えている。既存Trigger runnerはworkspaceへrepository Skillを配置するがattemptごとの独立Codex homeを持たず、`--ignore-user-config`も別homeや認証隔離を保証しない（CLI helpは認証に`CODEX_HOME`を使用すると説明）。`EVALS.md`および過去記録は`workspace-write`と外部path検出がOS-levelのread denialではなく、以前の試行でユーザーSkill pathの読取が確認されたことを記録している。この環境で全39 repository Skillだけを利用可能とし、ユーザーSkill・他repo情報・秘密情報を混入させない条件、独立contextと実行証拠の成立を確認できない。認証情報の内容は参照していない。

このため安全前提が不成立としてAgent試行を起動せず、baseline/candidate比較、独立Judge、実務holdoutを開始前に停止した。Agent向けtest set / source revision / 期待結果は固定しておらず、FA-SEM-002として既に承認されたGit差分fixtureも本評価では未使用・未再確認。Codexの実QA活動、Skill選択・routing、8活動、品質・安全・追跡性、効率改善、holdout結果は未測定であり、token/request/costも評価試行分は取得なし。試行数は0、追加試行数は0、代表case・修正再試験も0。CLIの`--help`参照は評価試行に含めない。実Agent評価のPASSや改善効果へ読み替えない。

利用者判断を受け、PR #42の独立Trigger全件評価は必須から外し、一般Trigger契約・dataset・runner・過去結果は維持する。AT-21の実活動中routing要件と8活動は未確認のため未完了。AT-22の5scenario比較も未実施で未実証。AT-01〜20、AT-23〜25とOPS-01〜18は既存の決定論的回帰・構造検証・CI・レビュー記録を該当する静的/機械条件の証拠として再利用するが、それらを実Agent活動や全横断受入の証拠とは扱わない。正式品質・安全・追跡性の実Agent/Judge必須条件を満たしたとは判定しない。

停止条件は安全な既存隔離環境の不在であり、4時間上限前に終了する。再開条件は、ユーザーSkill・認証情報・外部サービスへアクセスしないこと、baseline/candidateの独立context、全39 Skill同時利用、行動ログと成果物取得を既存環境で確認でき、許可済みの独立Judgeと事前固定済みの合成fixture・期待結果を用意できること。環境機構やrunnerの新規開発は再開条件に含めない。

### 2026-11-30 独立レビュー P1-13・P1-14・P2-05

レビュー基準HEAD `6af16be3bdfff9f4b7fb78c3e2c3f8ead22ac7f9`。P1-13は、既存candidateの実readbackを開始inputに固定した同一runでそのcandidateを通常JSON更新すると、旧revisionの現在readbackを要求してrun完了できないことをfixtureで再現した。初回request登録で開始時local candidate/batchの実readbackとhashを照合し、runの開始inputは不変のまま、当該runが更新した一意なcandidateのcurrent snapshot/readbackと`last_synthesis_run_ref`を完了時に確認するよう修正した。完了経路へ候補relation検証を接続し、missing successorとsuccessor cycleも拒否する。

P2-05ではContext Rule Synthesis guidanceに残る開始時全payload、予定candidate ops、related preconditions、保存用operation ID/expected revision/write metadata、CAS境界が通常JSON保存の現行手順と矛盾していた。開始inputと更新後candidateの分離、更新後readback、fresh session再開、残作業照合に書き換えた。外部副作用のsemantic handoff key・pending intent・認可・結果lookupは維持し、JSON例は現行run v2の既存fixtureを再利用する。`SKILL.md`のリソース欄が旧v1例をrun例として指していた不整合も修正し、現行run例と旧v1読取fixtureを区別した。qa-workflowのContext完了説明もRuntimeと揃えた。

P1-14は保存済み正式評価から導出したPartial failure findingの完全な対応がなく、一部不適合の説明漏れ、例外対象外failure、passing evidence利用が可能だった。既存WCAG materializerに不適合findingと直接証拠を含め、Statementは全findingの例外理由・対象・直接根拠を照合する。言語サポートbaselineだけの不適合も現行例外契約で扱う。報告closure、Conformance Claim、Partial Conformance、EARLの別契約は維持する。

修正前は`test_start_candidate_can_be_updated_and_read_back_by_same_run`と`test_started_candidate_update_survives_run_registration_and_fresh_resume`が、開始時candidateの正しい通常更新後にrun完了できず失敗した。`test_start_candidate_input_requires_an_actual_initial_readback`も、実readback hashと異なる開始inputを受付ける問題を検出した。修正後は同じ実ファイル保存・新しいstoreでの再開経路が完了し、開始readback不一致を拒否する。candidate successor cycleと欠落先も完了時に拒否する。

WCAG修正前は、直接Statement fixtureの`test_partial_statement_requires_all_saved_failure_findings_and_direct_evidence`と`test_language_support_only_partial_statement_uses_saved_baseline_failure`が旧実装の欠落条件を示した。通常report closureのreadbackを通る`test_saved_partial_statement_rejects_an_uncovered_failure`と`test_saved_language_support_only_partial_statement_is_generated`で、保存済み評価からの再計算・Statement拒否/生成を確認した。不適合を含む正式report closureは維持した。

修正後のContext 5 modulesとWCAG 5 deterministic modulesは合計138 tests・42 subtestsがすべてPASS。最後のContext workflow-state変更後も、開始candidate更新・fresh resume・別runによる同一candidate更新の2つの統合テストがPASSし、4 subtestsもPASSした。変更Python 7 filesのRuff check、Ruff format check、`py_compile`と`git diff --check`も個別PASS。ローカルのSkill構造validator entry pointは見つからず未実施であり、skills-ref・dprintは既存CIで確認する。独立review・変更後5 workflow CIの結果は完了後に追記する。今回の変更は局所回帰であり、2026-11-30に停止した実Agent評価の代替ではない。AT-21実Agent観測、AT-22正式効率比較、独立Judge、実務QA holdout、全体最終受入は未完了のまま維持する。

実装後の独立review follow-upで、別scopeの後続runが同じcandidateを置換すると旧run refがcurrentのまま残り、過去candidate revisionを再取得できずgroup完了が失敗する経路を確認した。成功した完了検証後にのみ既存workflow stateのrun refへ`completion_verified`を記録し、後続candidate更新後も過去runのref/revision/hashとscope coverageを検証して歴史上の完了を保持する。未検証runは従来どおりcandidateの現行readbackとcompletion checkを通す。outer `completion-check-workflow`でもgroup検証後にstateをreadbackし、更新後stateを後続scope・最終比較に用いる。2つの異なるrun refで同一candidateを順次更新する統合回帰と、outer completionによるmarker保存確認を追加した。formatter適用後の2 testはPASS（4 subtests）。独立レビュアーは新しい履歴扱いに具体的な欠陥なしと確認し、テストは実行していない。marker導入前のrun stateは安全に事後昇格できる証拠がないため未検証runとして扱い、置換済み旧candidateを再取得できない場合は再runが必要になることがある。これは専用receiptではなく既存workflow stateにおけるRuntime確認済み完了の記録である。

さらに、同一要求を`refund`/`cancel` scopeの複数runで満たす場合、先行candidate更新runを個別に検証しても、group mapping未完了を理由に開始時candidate revisionの確認まで先送りされ、後続runがcandidateを置換すると先行runを検証できない経路を回帰fixtureへ追加した。修正前は先行runの個別完了検証がmapping早期returnで実施されず、`completion_verified`が記録されないことを確認した。修正後はmapping未達でも各runのreadback・完了条件を先に検証してrun単位で記録し、group coverage/target batch/owner scopeの未達は未完了のまま返す。outer workflowはgroup完了後に保存stateを再読込し、owner recordを照合する。2-run同一candidate更新・fresh readback・後続group完了を含む`test_split_runs_keep_full_request_and_mark_mapping_incomplete_until_covered`がPASSした。変更後のContext関連6 modulesは65 tests・24 subtests PASS（`test_context_artifacts` 16、`test_context_artifact_store` 8/3、`test_context_workflow_state` 27/18、`test_context_owner_verifiers` 4、`test_context_runtime_transport` 5/3、`test_runtime_workflow_integration` 5）。変更Python 7 filesのRuff check/formatと3 runtimeの`py_compile`もPASS。最終の独立reviewはper-run readback/完了条件、subset marker、未達groupの未完了扱い、outer owner確認とP1-14のsaved closure/evidence照合に具体的な欠陥なしとした（レビュアーはテストを実行していない）。markerのない過去run refは未検証として現行readbackを要求する場合があり、state更新は既存single-writer契約に依存する。修正commit `5b7b0c0d8ab8d82d4c9abcfbd31b7fe00b839a00` の5 workflow CIはすべてsuccess：[Code Quality](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46415647130)、[Validate Agent Skills](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46415646995)、[Validate Semantic Output Evals](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46415647032)、[Validate Deterministic Output Evals](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46415647146)、[Codex Harness](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46415646935)。AT-21実Agent観測、AT-22正式効率比較、独立Judge、実務QA holdout、最終横断受入は未完了。

### 2026-12-01 P1-15・P2-06・P3-01 最終workflowと通常保存契約

P1-15は、修正前にrun Aのcandidate更新・検証後、run Bが同一candidateを置換した状態で`workflow_runtime.handler`の最終判定を実行し、request単位の完了記録があるのにowner検証がrun Aを未検証として最終`can_complete=false`になることを再現した。owner verifierが、保存済みworkflow stateからのみ`completion_verified`を読み、workflow/root binding、request ID、開始input・要求scope、current run ref/revision/hash、run mapping、scope/target batchとの対応を確認する経路を加えた。検証済みrunの現在readbackと未更新依存は引き続き確認し、後続candidateのcurrentness/採用判断は履歴上の完了と分離する。保存stateからrun Aのmarkerを外した反証では、通常readback/completion検証が再度必要となり、最終workflowは完了しない。

P2-06では`context-rule-synthesis/references/guidance.md`の通常質問・Knowledge・欠陥候補保存へCAS・並行一意性・保存専用承認を一律要求する旧記述を、各ownerの通常保存契約へ修正した。正式判断、外部Issue、共有資源更新の認可・重複防止・結果確認は維持する。`qa-knowledge/SKILL.md`とPlan 02の現行契約は既に整合していたため変更していない。P3-01の正しいPlan 03/04参照先は両方存在する。変更されたのは実装2ファイル、統合回帰1ファイル、reference 3ファイル、Plan 03/05で、schema・通常保存機構の変更や新しい管理台帳はない。

修正後の既存関連suiteは`test_context_workflow_state` 27、`test_context_artifacts` 16、`test_context_artifact_store` 8、`test_context_owner_verifiers` 4、`test_workflow_runtime` 32、`test_runtime_workflow_integration` 5の計92 tests PASS。変更Python 3 filesのRuff check、Ruff format check、`py_compile`、`git diff --check`も個別PASS（local Ruff 0.15.2）。独立レビュアーは対象差分・契約・回帰を静的確認し、具体的な追加指摘なしとした。レビュアーはテストを実行していない。修正commit `d714795b64349cf0698f7c401ddb32de3c9b2120` の5 workflow CIはすべてsuccess：[Code Quality](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46561476554)、[Validate Agent Skills](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46561476706)、[Validate Semantic Output Evals](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46561476600)、[Validate Deterministic Output Evals](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46561476568)、[Codex Harness](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/actions/runs/46561476523)。このCIは上記修正commitの実装snapshotを検証している。AT-21実Agent観測、AT-22正式効率比較、独立Judge、実務QA holdout、実Agent 8活動、最終受入は未実施・未完了のまま維持する。
