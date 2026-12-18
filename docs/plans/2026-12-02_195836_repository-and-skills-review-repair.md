# QA workflow・Skillに対するレビュー8件の修正

## Goal

前回レビューで指摘された8件を、既存の実行契約・QA Skill責務・評価正本に沿って修正する。誤った完了証明を防ぎ、README、qa-workflow、Skill、Runtime、validator、fixture、EVALS.mdの説明を現行状態へ同期する。

## Current state

- 現在の作業branchは`review/repository-and-skills`、HEADは`c4338410`。このPlan作成時点でproduction codeや実remoteの変更は行っていない。
- `skills/testware-implementation/scripts/publish_git.py`は`main` / `master`と取得できた`refs/remotes/<remote>/HEAD`を保護するが、remote default branchを取得できない場合は保護集合に追加せず、その他のbranchへの公開を続けられる。現行の局所テストはtemporary bare repositoryを使う。
- `regression_runtime.py`のDiscoveryと`scan_activity_files()`は`bool(...)`で完全性を判定し、文字列`"false"`が`true`になる。`exploratory_runtime.py`の`complete_session()`も`exit_condition_reached`をtruthinessで扱う。
- `case_structure.py`は手順・期待結果のlistを正規化するが、空listを拒否しない。current CIのcase/disposition closureが欠けた入力と最終`verify_runtime_evidence`の照合を回帰で固定する。
- `project-context` Skillは既にQA目的・用語・業務ルール・決定・仮定等の意味管理を担当し、一般の配置管理は責務としていない。一方、README、qa-workflowのSkill表・guidance、`WF-PROCESS-001` fixtureは配置・編集方針をProject Contextへ含めている。
- EVALS.mdにはPR #16の追加件数とPR #22の効率受入に関する旧状態の記述が残る。現行の効率比較・受入契約は[Plan 07](2026-11-07_170134_qa-full-process-implementation_07_process-efficiency-acceptance.md)にある。
- `ui-target-analysis`にはsemantic manifestと専用複数Markdown投影helperがあり、package/runtime・投影・下流closureの横断テストもある。Skill-localの`evals/output/evals.json`と`evals/deterministic/validator.py`は登録されていないため、現行の横断評価が検証する範囲と未検証のpackage出力不変条件を区別する必要がある。

## Existing contracts

- [Repository Agent Working Agreement](../../AGENTS.md)、[Planの保存と実装契約](../../PLANS.md)、[QA Skill設計・開発の共通原則](../reference/qa-skill-design-principles.md)を適用する。既存runtime・validator・test fixtureを優先し、必要な範囲だけ直す。失敗をPASSへ昇格させず、文書・code・test・evaluationを同期する。
- [QA全工程Plan 05](2026-11-07_170134_qa-full-process-implementation_05_testware-execution-and-quality.md)と[実行安全・証跡Plan 04](2026-11-27_111830_qa-operating-improvements_04_execution-and-integration.md)が定める隔離、許可差分、期待HEAD、lease、readback等のpublish契約を維持する。main/masterおよび他のprotected branchへの拒否も維持する。
- [test-case-design SKILL.md](../../skills/test-case-design/SKILL.md)が定めるcurrent Machine Entity・仕様根拠・独立実施可能性・最終runtime evidence gateを正本とする。実行可能なcomplete caseは単独で開始状態・操作・入力・観測可能な合格条件を判断できる必要がある。
- [QA運用改善Plan 01](2026-11-27_111830_qa-operating-improvements_01_artifacts-and-context.md)のproject-context責務分離を継続する。QAの意味管理とDEC/ASMの整理・更新は維持し、配置・provider管理をProject Contextへ戻さない。qa-workflowはSkill選択・順序・成果物再利用・停止/再開・完了判定を担い、案件配置・保存技術を所有しない。
- PR #16の過去件数とPR #22の旧受入判断は履歴としてのみ扱う。現行の開発時評価・効率受入は[Plan 07](2026-11-07_170134_qa-full-process-implementation_07_process-efficiency-acceptance.md)と現在の評価dataset/runnerに従う。
- UI packageの複数file投影は[UI target analysis Plan 04](2026-10-01_201500_ui-test-target-analysis-mode_04_evaluation-ci-implementation-order.md)および同Planの[LLM / deterministic境界](2026-10-01_201500_ui-test-target-analysis-mode_05_llm-deterministic-boundaries.md)に従う。repository-only projectionをproduction Skillのhelperへ移さない。

## Scope

### Included

1. **testware publish default branch** — `publish_git.py`でremoteのdefault branchをその時点で信頼できる方法で確認できた場合にだけ、非defaultかつ非protected branchへの公開を許可する。確認不能・曖昧・不正な結果ならpush前に`not_attested`で拒否する。remoteが`HEAD`のsymrefを公開する場合はその情報を使い、`refs/heads/<branch>`として一意に検証する。`main` / `master`と既存のprotected branch拒否、fast-forward/lease/readback条件を弱めない。
2. **test-case-design current CI closure** — 各current CIについて、current TCの`ci_refs`によるcase closure、または既存契約に適合するdisposition closureのどちらかを要求する。どちらにも閉じていないcurrent CIを`ready`にせず、candidate出力の`verify_runtime_evidence`もvalidにしない。非current/inactive Entityと既存のpartial rerun・disposition-only scope契約を維持する。
3. **test-case-design executable contents** — complete/readyな実行可能caseに具体的な手順と期待結果を最低1件ずつ要求する。未解決・blocked・対象外として正当に閉じた上流項目まで機械的にcase化させない。runtime generatorと最終verificationの両方で同じ契約を確認する。
4. **regression completeness flags** — Discovery入力と`scan_activity_files()`の`listing_complete`はnative booleanの`true`だけを完全列挙の証拠として扱う。文字列`"false"`でbaseline/activityをcompleteにしない。既存のfalse・scan failure・truncated listingの扱いを保つ。
5. **exploratory exit flag** — `complete_session()`でnative booleanの`true`だけをexit condition達成の証拠にする。文字列`"false"`でsessionを完了させない。cleanupなど他の契約は変更しない。
6. **project-context responsibilities** — READMEのSkill catalog、`qa-workflow/SKILL.md`と`references/guidance.md`のrouting記述、`WF-PROCESS-001`とcandidate fixtureを同期する。Project ContextはQA意味情報の管理・更新を担当し、QA成果物の配置・編集方針の合意を担当しない。semanticなProject Context要求のroutingは維持する。新しい配置管理Skillやworkflow stateは作らない。
7. **EVALS historical/current boundary** — EVALS.mdからPR #16の追加件数を現行要件として読める記述を取り除くか、該当Plan等の履歴へ明確に分離する。PR #22の旧効率受入状態を現行完了条件として記述せず、現行の効率比較・受入基準をPlan 07へ委ねる。現行runnerの入力・出力契約として必要な説明は維持する。
8. **ui-target-analysis evaluation alignment** — `ui-target-analysis`のsemantic cases、runtime/package tests、`ui_target_projection.py`、下流`spec-analysis` / `test-requirement-design` closure testsの責務を個別にEVALS.mdへ正確に記述する。投影helperをpackage validatorと誤記しない。package出力で未検証の決定論的不変条件が残る場合だけ、既存eval runtimeへ最小のoutput manifest/assertionを登録する。既存横断テストで既に証明されるassertionを複製しない。現在の6件はUI semantic criteria IDであり、4つのsemantic case IDと混同しない。

### Excluded

- 実repository branch、GitHub remote、PR、Issue、公開先へのpush・commit・merge・releaseその他のGit mutation / 外部操作。publish regression testは既存のtemporary bare repositoryだけを使い、実remoteへ接続しない。
- PR #16 / #22の過去Plan・報告・会話記録の書換え、実Agent効率評価、独立Semantic Judge、通常入力範囲を超えるfuzz/property stress test。
- 新しい共有boolean helper/framework、汎用validator、保存/provider/認証機構、配置管理Skill、追加承認gate、無関係なcleanup。
- 既にある二つのvalidator最適化のrevert・再設計。現在の基準実装と速度・呼出し経路を維持し、必要な契約修正・回帰testを追加する。

## Risks and assumptions

- **Confirmed**: `publish_git.py`の既定branch検出失敗が安全に失敗することを保証できない。既定branchの確認は現在のremoteが示す情報を根拠とし、取得不能・一意に解決不能なら該当publishのみ停止する。既存`main` / `master`拒否は独立に残す。
- **Confirmed**: `bool("false")`は真になる。修正は完全性・完了証拠flagの現行契約に限り、広範な入力正規化・例外化を追加しない。
- **Confirmed**: project-contextの意味管理は現在の必要責務である。配置責務を外すことを理由にSkill、DEC/ASM履歴、QA目的・用語・制約の評価を削らない。
- **Assumption**: UI packageの出力eval不足は、cross-skill testsと現行eval contractの差分を列挙して初めて判断できる。欠落がないならEVALS説明のみ修正し、専用validatorを新設しない。欠落がある場合も不足assertionに限った最小のmanifest/validatorとし、現行runtime/parserを重複実装しない。
- EVALSの歴史的記述を削除・移動する場合は過去の結論・証拠を消さず、正本のPlan/履歴への参照に切り替える。

## Implementation order and ownership

Parentはscope、変更統合、完了判定を保持する。並行agentには次の互いに分離した範囲を割り当てる。

1. **Runtime safety group** — `publish_git.py`と`test_non_e2e_publish.py`; `regression_runtime.py`および`exploratory_runtime.py`とその既存回帰test。default branch不明時の拒否と3つのboolean証拠flagだけを直す。担当Skillの既存公開・完全性契約を更新する必要がある場合は該当referenceだけ同期する。
2. **Test-case group** — `case_structure.py`、test-case-designの必要なlocal runtime/validatorと、`test_case_structure.py`・`test_case_runtime_v1_cutover.py`・workflow integration tests。current CI closureとcomplete executable caseの必要条件を正規生成/検証へ一貫して追加し、partial rerunと既存のcase/disposition semanticsを回帰する。
3. **Docs/evaluation group** — README、`skills/qa-workflow/SKILL.md`、`skills/qa-workflow/references/guidance.md`、`WF-PROCESS-001`の期待・candidate fixtureと契約test、EVALS.md、およびUI target eval coverage inventory/真の不足分。既存Test-case/runtime編集ファイルへ手を入れない。
4. **Parent integration** — 変更範囲の重複・差分・二つのvalidator最適化の保持を確認し、各workstreamの独立validationを個別判定した後に全体をレビューする。

## Validation

すべてのfocused validationを独立に実行し、aggregate exit codeだけでPASS判定しない。

### Focused regression

- Publish: `python -m unittest discover -s tests/skills/runtime -p 'test_non_e2e_publish.py' -v`。不明/未advertised default branchがpush前に拒否されること、確認済みnon-default branchと既存protected branch拒否をtemporary bare remoteで確認する。
- Regression discovery / activity: `python -m unittest discover -s tests/skills/evals/deterministic -p 'test_qa_artifact_graph_skills.py' -v` と `python -m unittest discover -s tests/skills/evals/deterministic -p 'test_regression_routing.py' -v`。native `true` / `false`と文字列`"false"`を対比し、文字列で完全性を証明できないことを確認する。
- Exploration completion: `python -m unittest discover -s tests/skills/runtime -p 'test_cross_owner_exploration_to_defect.py' -v`および必要に応じて`test_qa_artifact_graph_skills.py`。`exit_condition_reached="false"`は完了を許可せず、boolean `true`とcleanup契約は維持する。
- Test-case generation / cutover: `python -m unittest discover -s tests/skills/runtime -p 'test_case_structure.py' -v`、`python -m unittest discover -s tests/skills/runtime -p 'test_case_runtime_v1_cutover.py' -v`、`python -m unittest discover -s tests/skills/runtime -p 'test_runtime_workflow_integration.py' -v`。current CIごとのcase/disposition closure、閉鎖漏れや空steps/expected resultsを`ready`にしないこと、整合する`unresolved`証拠と偽装された`ready`の検証結果を区別することを確認する。
- Routing/context: `python -m unittest discover -s tests/skills/evals/deterministic -p 'test_qa_process_routing_contract.py' -v`。Project ContextのQA意味管理routeを保持し、配置・編集方針をProject Contextに含めない。
- EVALS/evaluation: `python -m unittest discover -s tests/skills/evals/semantic -p 'test_semantic_datasets.py' -v`、`python -m unittest discover -s tests/skills/evals/deterministic -p 'test_ui_target_output_contract.py' -v`。EVALSのcase/criteria・関連評価記述と現在のdataset、投影helper、cross-skill testsの登録を照合する。

### Repository CI contracts

変更の最終確認で次を別々に実行する。

- `python -m unittest discover -s tests/skills/evals/deterministic -v`
- `python -m unittest discover -s tests/skills/runtime -p 'test_*.py' -v`
- `python scripts/skills/evals/semantic/validate.py`
- `python -m unittest discover -s scripts/skills/evals/semantic/tests -v`
- `python -m unittest discover -s tests/skills/evals/semantic -v`
- `python scripts/format_tracked.py check`

`.github/workflows/deterministic-output-evals.yml`、`semantic-output-evals.yml`、`validate-skills.yml`、`code-quality.yml`の対応するCI契約を確認する。GitHub Actions実行・外部確認はこのPlanのローカル検証に含めず、未実行なら未実行と記録する。

## Blocked conditions

- Remote default branchを一意に確認できない場合、`publish_git`のそのpublishだけを拒否して`not_attested`を返す。これで残りの7件を停止しない。
- 既存current Entity・previous artifactの意味が不明で、case/disposition closureを現在の公開契約から確定できない場合は、そのclosure変更だけを完成扱いせずParentへ報告する。既存のexplicit disposition semanticsを無断で変更しない。
- 必須local validationが環境要因で実行不能または失敗した場合、その項目をPASSとせず該当validationをblockedとして残す。後段のsuccessで埋め合わせない。

## Completion criteria

- 8 findingすべてに変更と通常のinput regression coverageがあり、上記の独立validation結果を個別に確認できる。
- Unknown default branchは公開を通さず、確認済みの非default branchだけが既存fast-forward/lease/readback契約の下で許可可能である。今回の修正作業で実remoteへの公開は起きていない。
- current CIの閉鎖漏れ、または手順/期待結果を欠く実行可能caseは`ready`にならず、blocking issue付きの`ready`主張は`verify_runtime_evidence.valid=false`になる。真正な`unresolved`/`blocked`証拠は整合性のあるevidenceとして`valid=true`になり得るが、成果物の準備完了とは区別する。適正なdisposition、inactive Entity、partial rerunは従来契約を保つ。
- `"false"`の文字列はregression discovery/activityやexploratory sessionの完了証拠にならず、native booleanの既存経路は維持される。
- Project ContextはQA意味管理を引き続き担い、配置責務を持たないことがREADME、qa-workflow文書、routing fixtureに反映される。
- EVALS.mdはPR #16/#22の履歴を現行受入条件と混同せず、Plan 07と現行datasetへの参照を持つ。UI targetの既存横断評価の責務と実際の追加不足が区別され、重複validator/抽象化は追加されない。
- 二つの既存validator最適化が保持され、全差分がこのPlanのscope内である。

## 実装・検証記録（2026-12-02）

- 8件の修正を実装し、各ownerの差分を保持した。test-case-designではcurrent CI closureと実行可能caseの手順・期待結果をblocking gateにし、適正なdisposition、inactive Entity、partial rerunは維持した。未解決/blocked evidenceの整合性`valid`と成果物`ready`を区別し、blocking issue付き`ready`主張と実装fingerprintが古いready artifactをverifyで拒否するテストを追加した。
- `重複`はruntime `HANDLINGS`およびcurrent `covered_by_entity`経路を維持した。runtime test `test_tc_dependency_freshness_tracks_each_explicit_machine_entity_ref`がcurrent CI mappingでreadyを確認する。一方、既存のdeterministic output validator `DISPOSITIONS`とguidanceのclosure一覧は`重複`を含まない。出力上の`重複`表記とcovered-by参照を結ぶ正本契約がないためvalidator/guidanceは拡張していない。この既存差異は修正ではなく残存事項として扱う。
- Remote default branchは`git ls-remote --symref <remote> HEAD`の一意な`refs/heads/<branch>`とobject IDの両方を検証し、確認できない場合はpush前に`not_attested`で拒否する。temporary bare repositoryの`test_non_e2e_publish.py` 11件がPASSし、実remoteへの接続・公開はしていない。
- Focused regression: `test_case_structure.py` 14件、`test_case_runtime_v1_cutover.py` 2件、`test_runtime_workflow_integration.py` 5件、`test_non_e2e_publish.py` 11件、`test_qa_artifact_graph_skills.py` 39件、`test_regression_routing.py` 128件、`test_cross_owner_exploration_to_defect.py` 7件がそれぞれPASS。
- Repository suites: deterministic eval tests 683件、runtime tests 1,457件、semantic validator 39 skills / 227 cases、semantic CLI tests 27件、semantic eval tests 14件、deterministic script tests 12件が各PASS。format-tracked tests 19件、CI whitespace tests 3件、CI security tests 2件も各PASS。
- システムPATHのRuffは0.15.2（`requirements-dev-lint.txt`は0.16.8）、dprintは未導入。所定配布元のRuff 0.16.8 wheelとdprint 0.55.2を`/tmp`に隔離して実行し、`python3 scripts/format_tracked.py check`はPASS（321 files already formatted）。新規untracked Planは別途dprint checkでPASS。ユーザー環境へはインストールしていない。
- `git diff --check`はexit 0。対応するGitHub Actions、外部サービス、実publishはPlan scope外として実行していない。
