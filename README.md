# QAテスト分析・設計・コンテキスト抽出・UI/UX評価・WCAG・Regression・Exploration・知識管理・E2Eワークフロー Agent Skills

設計・開発の共通前提：[QA Skill設計・開発の共通原則](docs/reference/qa-skill-design-principles.md)。Skillは専門QAに集中し、不要な作り込み・過剰防衛・管理責務を削減します。コード・Skill・文書は有効な正本に同期し、不要な旧実装・旧記述を残しません。

新規・変更機能のQA成果物作成を中心に、workflowをまたぐ中立signalの蓄積と仮説候補の再利用、UI/UX評価、live usability inspection、WCAG-EM 2.0適合性評価、Regression baseline / Run履歴、Charterに沿った探索・Investigation、QA knowledge lifecycle、要求されたPlaywright E2E実装・実行・分析・報告を成果物ベースで扱うAgent Skills群です。

## Formatter / lintとCodex開発ハーネス

Pythonのformatter/lint・決定論的評価ツールをローカルで使う場合は、次のコマンドで検証依存関係を導入します。

```bash
python -m pip install -r requirements-dev-lint.txt -r requirements-dev-evals.txt
```

Ruffのversion pinは`requirements-dev-lint.txt`を唯一の正本とし、version表示を含む通常のlint / import整理 / formatは`scripts/format_tracked.py`から実行します。`ruff-version`はCLI versionを照合して表示します。各Ruff処理もtracked Python fileへ操作を行う直前に、requirements内の唯一の空でない`ruff==` pinとCLIの`ruff --version`出力全体を照合します。Ruff処理の対象となるtracked Python fileがない場合はCLI version照合を行いません。この保証は共通scriptが起動するRuffに対するもので、専用仮想環境の強制や、script外でのRuff直接実行を禁止・防止するものではありません。dprintは`0.55.2`を使用します。

```bash
dprint --version
python scripts/format_tracked.py ruff-version
python scripts/format_tracked.py ruff-check
python scripts/format_tracked.py import-fix
python scripts/format_tracked.py format
python scripts/format_tracked.py check
```

Pythonの開発・CI依存関係は`requirements-dev-lint.txt`と`requirements-dev-evals.txt`で管理します。Dependabotの`weekly`は通常のversion updatesに対するチェックscheduleです。両ecosystemの`open-pull-requests-limit: 0`で通常のversion-update PRは作成しません。security updatesは脆弱性advisoryに起因するDependabot alertで起動し、このweekly scheduleでは周期を定めません。security update PRもreviewとCIを通してからmergeします。GitHub側でDependabot security updatesが有効であることを確認してください。presetの対象範囲は[CI依存関係の調査文書](docs/reference/ci-dependency-security-management.md)に記録しています。

Codex開発ハーネスとexecpolicyは特定のCodex CLI versionに固定していません。Codex Harness CIはnpmの`latest` stable tagからCLIを導入し、使用versionを記録したうえで実CLIの機能と安全contractを検証します。静的contractは次で確認できます。実runtime受入の条件と保証範囲は[`docs/reference/codex-safety-harness.md`](docs/reference/codex-safety-harness.md)を参照してください。

```bash
codex --version
python -m unittest discover -s tests/codex -p 'test_*.py' -v
node --check .codex/hooks/pre_tool_use_policy.mjs
```

## Skill構成

```text
skills/
├── qa-workflow/
├── project-context/
├── context-signal-audit/
├── context-rule-synthesis/
├── feature-analysis/
├── spec-analysis/
├── ui-target-analysis/
├── question-analysis/
├── agent-answer-form/
├── test-requirements-analysis/
├── test-architecture-design/
├── test-management/
├── test-analysis/
├── test-item-analysis/
├── test-condition-analysis/
├── test-requirement-design/
├── test-condition-design/
├── test-case-design/
├── e2e-test-selection/
├── coverage-analysis/
├── adversarial-review/
├── e2e-test-inspection/
├── e2e-test-implementation/
├── e2e-test-execution/
├── e2e-test-result-analysis/
├── e2e-test-reporting/
├── test-target-inspection/
├── test-execution/
├── testware-implementation/
├── testware-execution/
├── regression-testing/
├── exploratory-testing/
├── qa-knowledge/
├── defect-management/
├── test-reporting/
├── test-evaluation/
├── usability-evaluation/
├── usability-inspection/
└── wcag-conformance-evaluation/
```

各Skillは`skills/<skill-name>/SKILL.md`を持つ独立Skillです。`qa-workflow`も1 Skillとして扱います。

## 開発原則: 既存ツールと標準機能を優先

変更前に、既存機能で解決できるか、リポジトリ内の処理を再利用できるか、言語標準、browser / platform / framework / SDK、導入済みライブラリ、信頼できる既存ライブラリの順で確認します。それでも現在の要件を満たせない場合だけ、満たせない具体的な契約を説明したうえで必要最小限の独自実装を追加します。同等以上の正確性、安全性、互換性、保守性、検証可能性を保ち、取得できない情報を推測値で埋めず、完了条件に必要な情報が不足するときは未確定・未完了として扱います。

既存ライブラリの導入は自動的に選ばず、必要機能との適合、重複、ライセンス、保守状況、互換性、セキュリティ、CI / 実行環境への影響を確認します。独自実装を避けること自体は目的にしません。テスト技法、成果物ID / traceability、実際に必要な更新競合・副作用保護、state transition、schema validation、WCAG procedure / applicability、WCAG-EM sampling、EARL変換、security boundary、data protection、regression testなど、プロジェクト固有の決定論的契約は、代替ツールがあるだけでは削除しません。通常のMarkdown/JSON保存へ一律にprovider CAS・予約・認証処理を要求しません。

<!-- dprint-ignore -->
| Skill                         | 責務                                                                                           |
| ----------------------------- | ---------------------------------------------------------------------------------------------- |
| `qa-workflow`                 | 開始点、再利用、ルーティング、ブロック中、再開、変更伝播、完了                                 |
| `project-context`             | 案件Project Contextの既存正本の発見・差分更新候補、DEC/ASM ID・配置契約                    |
| `context-signal-audit`        | 単一sourceから中立signalを抽出し、訂正可能な不変batchとして保存・再利用                   |
| `context-rule-synthesis`      | 複数workflowのsignal・候補・Authorityを横断し、独立仮説・差異条件・再評価runを管理          |
| `feature-analysis`            | 製品機能の安定IDと階層、情報源母集団・Git差分分類・履歴の正本                                   |
| `spec-analysis`               | 期待仕様 / Authority / US / UC / Behavior / AC / UNKNOWN lifecycle                              |
| `ui-target-analysis`          | UI構造・操作・状態・遷移、ui-target-v1 packageとhuman editing / history                         |
| `question-analysis`           | 未解決事項分類 / 仮定 / 回答正規化                                                             |
| `agent-answer-form`           | JSONからの回答用HTML生成・Markdown回答回収（分類・正規化はしない）                             |
| `test-requirements-analysis`  | QA活動の目的・品質目標・要求元・対象 / 制約・合意状態（製品TRは扱わない）                      |
| `test-architecture-design`    | テストレベル / タイプ・方式・環境・データの全体設計と検証分担                                  |
| `test-management`             | QA計画、開始 / 終了基準、予定source・実行母集団、進捗・差異、プロジェクトリスク、是正処置      |
| `test-analysis`               | プロダクトリスク / 重点 / 深度                                                                 |
| `test-item-analysis`          | テストアイテム候補の分析                                                                       |
| `test-condition-analysis`     | テスト条件候補の分析                                                                           |
| `test-requirement-design`     | テスト要求としての検証責務                                                                     |
| `test-condition-design`       | テスト条件 / カバレッジ基準 / カバレッジ項目                                                   |
| `test-case-design`            | 詳細テストケース / 期待結果の根拠の具体化                                                      |
| `e2e-test-selection`          | 技術非依存のE2E自動化対象の選定・理由・履歴                                                    |
| `coverage-analysis`           | カバレッジ / 閉鎖性 / ギャップ                                                                 |
| `adversarial-review`          | 独立レビュー / 重大度                                                                          |
| `e2e-test-inspection`         | E2E対象、repo / 実対象の事実、実装可能性、安全条件                                             |
| `e2e-test-implementation`     | 確認済み対象のPlaywright E2E実装と静的 / 軽量検証                                              |
| `e2e-test-execution`          | 実行安全確認、準備、Playwright実行、構造化結果、cleanup                                        |
| `e2e-test-result-analysis`    | 実行事実の原因分析、追加証拠、修正routing                                                      |
| `e2e-test-reporting`          | 検証済み実行・分析結果の人間向け報告                                                           |
| `test-target-inspection`      | 生きた実対象のUI情報・ふるまい確認とテスト対象資料管理                                         |
| `test-execution`              | 詳細TCの今回run、観測・比較、構造化結果とcleanup                                               |
| `testware-implementation`     | 非E2E testwareの実装と静的 / 軽量検証                                                         |
| `testware-execution`          | 非E2E testwareの安全確認、runner実行、構造化結果とcleanup                                      |
| `regression-testing`          | Regression baseline / membership / Run selection / Activity / history                          |
| `exploratory-testing`         | Charterベースのexplorationとowner不明hypothesisのinvestigation                                 |
| `qa-knowledge`                | QA knowledge candidate triage / entry lifecycle / lookup                                       |
| `defect-management`           | 欠陥候補、外部Issueの参照・重複照合・認可済み更新、修正確認の再実行依頼                        |
| `test-reporting`              | 計画母集団と取得完全性に基づく複数方式の読取専用統合報告snapshot                              |
| `test-evaluation`             | QA活動の5軸評価、改善の採用・正本改版・効果測定・引継ぎの追跡                                  |
| `usability-evaluation`        | 保存済みevidence・画面資料をreferenceと照合する意味上のUI/UX評価。browserを操作しない          |
| `usability-inspection`        | 既存Playwright経路でlive Web UIを観測し、fixed probe・measurement・general accessibilityを扱う |
| `wcag-conformance-evaluation` | WCAG-EM 2.0に沿ったWCAG 2.0 / 2.1 / 2.2のformal evaluation、sampling、report、claim、EARL      |

PR #40ではこの2 Skill構成を維持します。導入前・1 Skill・2 Skillの正式比較による最終構成選定は、本格利用後に実測して行うため、現在の登録を最適構成の選定結果とはみなしません。

## QA運用・利用者向けガイド

通常のQA成果物は、指定がなければ許可済み作業先へMarkdown/JSONとして保存します。workflow stateは必要な継続・再開に限り、実際の共有副作用には担当ownerの排他・権限条件を適用します。[実装Plan](docs/plans/2026-11-27_111830_qa-operating-improvements_00_index.md)と[利用者向けガイド](docs/reference/qa-workflow-user-guide.md)に現行の範囲と契約を記載しています。

- [共通運用契約](docs/reference/qa-workflow-operating-contract.md): 質問・承認・保存・再開・完了の責務とタイミング。
- [Skill別成果物マトリクス](docs/reference/qa-workflow-artifact-matrix.md): QA Skillの開始条件、成果物、保存・引継ぎ、利用者対応。
- [利用者マニュアル](docs/reference/qa-workflow-user-guide.md): 依頼、回答、承認、編集、再開と結果確認。

## テスト分析・設計フロー

以下は、このSkill群が扱う全体ワークフローの代表経路です。実際には要求成果物と有効な既存成果物に応じて開始工程を決め、途中工程からの開始、既存成果物の再利用、不要工程の省略を行います。

基本フローを主経路とし、ブロック中、修正ルーティング、上流変更による`要再検証`は下段の制御フローへ分離しています。不明点・矛盾はどの工程からでも`question-analysis`へルーティングでき、解消後は影響する再開先工程へ戻ります。

```mermaid
flowchart TB
    subgraph MAIN["基本フロー"]
        direction LR
        A[対象・スコープ確認]

        subgraph UNDERSTAND["① 対象を理解する"]
            direction LR
            B[仕様整理・仕様分析] --> C[不明点・矛盾整理] --> D[テスト分析]
        end

        subgraph DESIGN["② テストを設計する"]
            direction LR
            E[テスト要求設計] --> F[テスト観点・条件設計] --> G[テストケース設計]
        end

        subgraph VERIFY["③ 設計を検証する"]
            direction LR
            H[網羅性・追跡性確認] --> I[反証レビュー]
        end

        J{完了条件を満たすか}
        O[完了]
        P[部分完了<br/>ブロック中あり]
        Q[ブロック中]

        A --> UNDERSTAND
        UNDERSTAND --> DESIGN
        DESIGN --> VERIFY
        VERIFY --> J
        J -->|はい| O
        J -->|局所ブロック中あり| P
        J -->|全体ブロック中| Q
    end

    subgraph CONTROL["問題・変更がある場合"]
        direction LR
        K[影響範囲を特定]
        L[影響する工程へルーティング]
        M[必要範囲のみ<br/>継続・修正・再検証]
        N[必要な網羅性・追跡性確認 /<br/>反証レビューを実行・再実行]
        K --> L --> M --> N
    end

    MAIN -->|問題・変更 / ブロック中 / 要再検証| CONTROL
    CONTROL -->|必要範囲の対応後| MAIN
```

修正が必要な場合は最も早い責任工程へ、ブロック解除後は回答に応じた再開先工程へルーティングします。上流変更時は影響する範囲だけを担当工程へ戻します。

UI構造、画面・操作・状態・遷移を分析して継続利用する`ui-target-v1` packageを作成・更新する場合は、`ui-target-analysis`を使います。既存writer、validator、runtime、共通helperを再利用し、単一writer、履歴、migration、既存`ui-target-v1`互換性を維持します。期待仕様、Authority、US / UC / Behavior / AC、UNKNOWNは引き続き`spec-analysis`の責務です。実装や観測で得たUI構造を期待仕様のAuthorityへ昇格しません。不明点への回答は`question-analysis`を経て`spec-analysis`へ戻します。current live UIの観測、保存済み画面資料のUI/UX評価、live usability inspection、formal WCAG評価は、それぞれ既存の`test-target-inspection`、`usability-evaluation`、`usability-inspection`、`wcag-conformance-evaluation`が担当します。

### testware / E2E要求時の条件分岐

すべてのSkillを常に通すわけではありません。要求成果物と有効な既存成果物に応じ、必要な依存だけを実行します。

`test-item-analysis`と`test-condition-analysis`は候補分析を担当し、正式なテスト要求・テスト条件の設計を置き換えません。正式設計は`test-requirement-design`と`test-condition-design`へ進みます。非E2Eのtestware実装・runner実行は`testware-implementation`と`testware-execution`が担当し、詳細TCをAIが今回runとして実行する要求は`test-execution`へ進めます。repoへ残すPlaywright E2Eのinspection・実装・既存runner実行は既存の`e2e-test-inspection`、`e2e-test-implementation`、`e2e-test-execution`が担当します。

案件の配置・編集方針と製品機能IDは`project-context`と`feature-analysis`、QA活動の目的・全体方式・計画は`test-requirements-analysis`→`test-architecture-design`→`test-management`が担当します。これらは製品の期待仕様（`spec-analysis`）、Product Risk（`test-analysis`）、正式TR / TCN / CI / TC（既存設計Skill）を置き換えません。E2E自動化の価値で対象を選ぶ要求は`e2e-test-selection`から開始し、選定結果を`e2e-test-inspection`以降へ渡します。既存E2Eの実行やTC直接指定のE2E実装は選定を経由しません。実行・探索・静的レビューで得たFAIL / Finding / Observationの欠陥候補化と外部Issue引継ぎは`defect-management`、計画母集団に照らした横断集計は`test-reporting`、QA活動の評価と改善の効果測定は`test-evaluation`が担当します。いずれも元の実行結果・PASS / FAIL・計画を書き換えず、再実行は元の実行Skillへ戻します。`qa-workflow`はこれらをrouting・停止・再開の対象にしますが、owner verifierを登録していないscopeは`unverified_scopes`に残し、完了とは判定しません。

```text
詳細TC / 明示E2E対象 / 既存E2E参照
  ↓（inspection相当情報がなければ）
e2e-test-inspection
  ↓
e2e-test-implementation
  ↓
adversarial-review（対象: E2E実装）
  ↓ 必要時
coverage-analysis（対象: TC → E2E実装）
  ↓
e2e-test-execution
  ├─ 正常かつ分析不要 → 必要なら e2e-test-reporting
  └─ 異常 / 未実行 / cleanup問題 / 分析要求 → e2e-test-result-analysis
                                      ↓ 必要ならexecutionへrouting
                                      ↓ 必要ならe2e-test-reporting
```

既存E2Eの実行だけなら`e2e-test-execution`から開始できます。TCなしの明示E2E対象・既存E2E更新では、対象選定自体が要求されない限り`test-analysis`を必須にせず、TC作成のためだけに`test-case-design`へ戻しません。`qa-workflow`はオーケストレーションだけを担当し、Playwright固有の実装・実行・原因分析・報告再解釈は各E2E Skillへ閉じます。

この拡張はSkillの責務・成果物・評価契約を対象とし、対象プロダクトのCIへE2E実行基盤を新設するものではありません。browser projectや実行方式は対象repoの既存入口を確認して扱い、特定のブラウザ操作方式を共通契約として固定しません。

ワークフロー完了と全E2EテストPASSは別です。FAILでも、要求された実行・分析・報告、cleanup確認、必要な再検証が完了し、未処理のブロッカーがなければワークフローは完了できます。

全体ワークフローは、要求成果物が必要な品質条件を満たし、必要なカバレッジ分析 / 反証レビューが完了し、対象スコープ内にブロック中・`要再検証`・利用停止が必要な未処置指摘が残っていないときに完了します。詳細な完了条件、修正ルーティング、再開先の判断は`qa-workflow`を正本とします。

### 各工程の役割

`qa-workflow`は独立した前後工程ではなく、開始工程の決定から既存成果物の再利用、ブロック中・再開・ルーティング・変更伝播・`要再検証`・修正ルーティング・完了判定までワークフロー全体を横断して管理します。

| #  | 工程                       | 実際にやること                                                                                                                                           | 主な成果物                                           | 対応Skill                 |
| -- | -------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------- | ------------------------- |
| 1  | 対象・スコープ確認         | 対象とする機能・挙動・範囲を確認し、要求成果物と利用可能な既存成果物から必要な開始工程を決める                                                           | 対象範囲の確認結果、開始 / 再開先、ワークフロー状態  | `qa-workflow`             |
| 2  | 仕様整理・仕様分析         | Figma、要件書、Q&A、リポジトリ、リリース資料などを確認し、現在有効な仕様と根拠を整理する                                                                 | 現在有効な仕様根拠、仕様分析                         | `spec-analysis`           |
| 3  | 不明点・矛盾整理           | 仕様やQA成果物の不足・矛盾・曖昧さを整理し、ブロック中範囲、継続可否、回答後の再開先を決める                                                             | ブロッカー、要確認、仮定可能事項、再開先             | `question-analysis`       |
| 4  | テスト分析                 | 変更影響とプロダクトリスクを分析し、何をなぜどの深さでテストするかを決める                                                                               | プロダクトリスク、テスト重点、テストレベル、観測方法 | `test-analysis`           |
| 5  | テスト要求設計             | 現在有効な仕様根拠とプロダクトリスクから、何を検証・保証すべきかを定義する                                                                               | テスト要求                                           | `test-requirement-design` |
| 6  | テスト観点・条件設計       | テスト要求を、どの条件・観点・組合せで検証するかへ展開する                                                                                               | テスト条件、カバレッジ基準、カバレッジ項目           | `test-condition-design`   |
| 7  | テストケース設計           | 第三者が単独で実施し、PASS / FAILを判断できる具体的な前提条件・手順・期待結果へ落とし込む                                                                | 詳細テストケース                                     | `test-case-design`        |
| 8  | 網羅性・追跡性確認         | 仕様根拠からテストケースまでの意味上のつながり、カバレッジ基準充足、未カバー・重複・根拠不足を確認する                                                   | カバレッジ分析、ギャップ、残存リスク                 | `coverage-analysis`       |
| 9  | 反証レビュー               | 成果物を独立レビューし、誤り・抜け・過剰・根拠不足・追跡性欠陥を重大度付きで検出する                                                                     | 反証レビュー結果                                     | `adversarial-review`      |
| 10 | 修正ルーティング・完了判断 | 指摘を最も早い責任工程へルーティングし、影響範囲だけが担当Skillで修正・再検証されるよう制御し、ブロック中 / 要再検証を含むワークフロー全体状態を判定する | 完了 / 部分完了（ブロック中あり） / ブロック中       | `qa-workflow`             |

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

プロダクトリスクは深度・優先度の横断入力です。

## 工程固有ロジックの正本

工程固有ルールは担当Skillを正本とし、`qa-workflow`やレビューSkillへ詳細アルゴリズムを複製しません。

| 工程固有ロジック                                            | 正本                         |
| ----------------------------------------------------------- | ---------------------------- |
| 案件Project Context / 成果物配置・編集方針の合意            | `project-context`            |
| 製品機能ID / 情報源母集団 / 開発差分分類                    | `feature-analysis`           |
| 現在有効な仕様根拠 / SPEC・DECISION・ASM                    | `spec-analysis`              |
| UI構造・画面・操作・状態・遷移、human editing               | `ui-target-analysis`         |
| 不明点 / 仮定                                               | `question-analysis`          |
| QA要求 / 品質目標 / 合意状態                                | `test-requirements-analysis` |
| テストレベル・タイプ・方式・環境の全体設計                  | `test-architecture-design`   |
| QA計画 / 開始・終了基準 / 進捗・差異 / プロジェクトリスク   | `test-management`            |
| プロダクトリスク                                            | `test-analysis`              |
| テストアイテム候補                                          | `test-item-analysis`         |
| テスト条件候補                                              | `test-condition-analysis`    |
| テスト要求                                                  | `test-requirement-design`    |
| カバレッジ基準 / カバレッジ項目 / テスト技法                | `test-condition-design`      |
| 詳細テストケース / 期待結果の根拠                           | `test-case-design`           |
| E2E自動化対象の選定・理由・履歴                             | `e2e-test-selection`         |
| 生きたテスト対象のUI情報・ふるまい収集 / 管理               | `test-target-inspection`     |
| AIによる詳細TC実行・期待結果比較・結果記録                  | `test-execution`             |
| 非E2E testware実装・静的 / 軽量検証                         | `testware-implementation`    |
| 非E2E testware runner・実行結果・cleanup                    | `testware-execution`         |
| カバレッジ / ギャップ                                       | `coverage-analysis`          |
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
| ルーティング / ブロック中 / 再開 / ワークフロー完了         | `qa-workflow`                |

## 段階的開示

- `SKILL.md`: 常に必要な契約
- `references/`: 条件付き / 詳細判断
- `assets/`: 出力テンプレート / リソース

## Agent Skills仕様と独自拡張

Agent Skills仕様ベース:

```text
skills/<skill-name>/
├── SKILL.md
├── references/
├── assets/
└── scripts/      # 必要な場合
```

このリポジトリ独自の開発・評価拡張:

```text
EVALS.md

skills/<skill-name>/evals/
├── trigger/
├── output/
├── deterministic/
│   └── validator.py
└── semantic/
    ├── rubric.json
    ├── evals.json
    └── cases/
        ├── case-001/
        │   ├── input.md
        │   └── reference.md
        └── case-002/
            ├── input.md
            └── reference.md

scripts/skills/evals/
├── deterministic/
│   ├── run.py
│   ├── loader.py
│   ├── markdown_parser.py
│   ├── common.py
│   ├── runtime_validator.py
│   ├── result.py
│   ├── ASSERTIONS.md
│   ├── README.md
│   └── tests/
└── semantic/
    ├── run.py
    ├── loader.py
    ├── prompt_builder.py
    ├── result.py
    ├── validate.py
    ├── README.md
    └── tests/

tests/skills/evals/
├── deterministic/
├── semantic/
└── trigger/
```

Skill固有の発火評価データセット、出力フィクスチャ、決定論的validator、意味評価ルーブリック / フィクスチャは各Skillの`evals/`配下に置きます。

`scripts/skills/evals/deterministic/tests/`と`scripts/skills/evals/semantic/tests/`は共通ランタイム固有の移植可能な自己テストを保持します。`tests/skills/evals/`はこのリポジトリ固有のSkill構造、評価データセット、validator契約、CLI、移植性を検証します。

Skillを利用するだけの場合は`skills/<skill-name>/`のみをコピーします。評価も含めてSkillを移植する場合は、`skills/<skill-name>/`（Skill Package）と`scripts/skills/evals/`（共通Skill評価ランタイム）をコピーします。`scripts/skills/evals/`はAgent Skills Specificationが要求する標準ディレクトリではなく、このリポジトリ独自の評価ランタイムです。

`evals/`や評価プログラムはAgent Skills Specificationの必須標準機能ではありません。

## 決定論的runtime

runtime対応Skillは、LLMによる意味判断と、再現可能な機械処理を分離します。Skill-localの`runtime_contract.py`とgeneratorはPython 3.11標準ライブラリだけで動作し、stdinの厳格なJSON objectを受け、stdoutへ1つのruntime envelopeを返します。CLI引数・入力ファイル・環境変数による業務入力・外部ネットワーク・タイムアウト制御には依存しません。

Machine Runtime Input / ResultとMachine Entityは、Skill、runtime unit、Model Key、stable ID、input / model / generation / implementation fingerprint、upstream dependency、support / runtime / result / freshness statusを保持します。保存済み結果の再利用は`current`かつfingerprint一致の場合だけ許可し、`stale` / `legacy` / `deleted` / `unsupported`を完全結果へ昇格しません。独立validatorは保存済み入力・Entity・Skill-local sourceから期待値を再計算し、actual出力から期待値を推測しません。

runtimeのためにLLMの意味判断をPythonへ複製せず、unsupported subset、undetermined、semantic coverage不足は理由付き状態として保持します。Skill単体の移植では`skills/<skill-name>/`と、そのSkillに同梱された`scripts/runtime_contract.py`だけでruntimeが成立することを検証します。

## 評価

### 発火評価

repositoryにあるすべてのSkillの選択精度を評価します。正規モードは全Skill同時利用、単独・限定Skillは診断モードです。datasetの件数は各Skillのtrain / validationファイルから導出します。repo内データセット検証と実Agentクライアント上の実発火評価は別物です。

### 決定論的出力評価

各Skillの正規出力について、責務に対応したID、参照整合、必須フィールド、closure、freshness、handoff、reportなど、意味解釈なしで判定できる契約を評価します。評価件数は各Skillのmanifestから導出します。

- `known_*`: フィクスチャ側で既知の参照集合。Skill自身が出力内で生成するEntityの扱いは各Skill契約に従う。キー未指定なら対応する参照検査を行わない。
- `required_*`: 出力に実際に存在しなければならないEntity / 値。

```bash
python scripts/skills/evals/deterministic/run.py \
  --skill test-case-design \
  --eval-id TC-OUT-001 \
  --output path/to/generated-output.md
```

### 意味評価

決定論的評価では確定できない意味的正しさ、妥当性、十分性、適切な抽象度、根拠整合、明瞭性を、Skill固有のルーブリックと意味評価フィクスチャに基づくLLM Judgeで評価します。Judgeは評価基準ごとの`rating`と根拠だけを返し、各評価基準の`status`と全体判定は共通ランタイムが算出します。

```bash
python scripts/skills/evals/semantic/run.py \
  --skill test-case-design \
  --eval-id TC-SEM-001 \
  --output path/to/generated-output.md \
  --judge-command python path/to/judge_adapter.py
```

Agent実行と評価対象出力の生成は決定論的 / 意味評価ランタイムの責務外です。詳細な評価契約、評価データセット、CLI、Judge契約、決定論的評価 / 意味評価の境界は`EVALS.md`を正本とします。

## qa-workflowのランタイム前提

同一のAgentクライアント上でrepositoryの全Skillが利用可能で、Agentが必要なSkillを追加で読み込み / 利用できる環境を前提とします。Agent Skills Specificationが共通Skill-to-Skill APIを保証するとは扱いません。

## 検証

CIで、公式`skills-ref validate`、発火評価データセット構造、決定論的出力評価、意味評価を分離して検証します。外部LLM APIはCIから呼ばず、意味評価Judgeの実行契約はテスト用Judgeで検証します。

## 標準との関係

ISTQB、IVEC、ISO/IEC/IEEE 29119等は、このワークフローの目的に必要な考え方だけをテーラリングして利用し、完全準拠やテストプロセス全体の再現は目的としません。
