# QA Workflow Skills

ソフトウェアQA活動を支援する39のAgent Skillsを収録したリポジトリです。QA要求の分析、テスト計画・設計・実行、結果分析、欠陥管理、品質評価、継続的改善まで、必要な工程を組み合わせて利用できます。

各Skillは専門責務を持ち、担当範囲の依頼に直接利用できます。複数工程にまたがる依頼では`qa-workflow`が必要なSkillの選択、成果物の再利用、変更影響の確認、作業の再開・完了判定を担当します。

## 主な対応範囲

- QA要求分析、テスト方式設計、テスト計画・管理
- 機能・仕様・プロダクトリスク分析、テスト要求・条件・ケース設計
- カバレッジ分析、独立レビュー、テスト実装・実行・結果分析・報告
- Playwright E2E、リグレッションテスト、探索的テスト
- UI/UX評価、実画面のユーザビリティ調査、WCAG適合性評価
- 横断コンテキスト分析、QA知識管理、欠陥管理、QA活動の評価・改善

## 特徴

- 依頼内容と有効な既存成果物に応じて、必要な工程だけを実施します。
- 成果物は用途に合った形式で保存し、更新・再利用・別セッションからの再開に活用します。
- AIによる意味判断と、決定論的な生成・検証を分離し、仕様根拠、テスト成果物、実行結果の追跡性を維持します。
- 上流の変更時は影響範囲を特定し、必要な分析・検証を行います。
- 通常保存に不要な質問・承認・専用管理機構を要求せず、正式な判断・外部操作に必要な認可や安全条件は維持します。

## 利用方法

Agent Skillsに対応し、必要なSkillを読み込めるAgent環境を使用します。特定のAgentハーネスは必須ではありません。QAの対象、目的、情報源、成果物、保存先や実行権限など、依頼に必要な条件を自然言語で伝えます。

リポジトリ全体を利用する場合は、`skills/`配下のSkill、共通スクリプト、参照文書を元の相対配置で参照できるようにします。Skillを個別に利用する場合は、対象の`SKILL.md`と同梱資産に加え、参照先や実行に必要な共通Helper・関連Skillを利用できるようにしてください。導入方法は使用するAgent環境のSkill登録手順に従います。

依頼例（CLIコマンドではありません）：

- 「機能Aの仕様を分析し、既存成果物を再利用して詳細テストケースまで作成して。」
- 「PR #123の変更差分を仕様・既存テストと照合し、影響範囲だけ再分析して。」
- 「既存のPlaywrightテストを許可された環境で実行し、結果とcleanupを報告して。」
- 「前回の成果物を参照し、未解決事項から再開して。」

対象と観測事実が確定している単一工程の依頼では、担当Skillを直接利用できます。複合依頼や開始工程の判断が必要な依頼では、`qa-workflow`を利用します。すべてのSkillを順番に実行する必要はありません。

進行は原則`continuous`です。利用者が明示的に指定した場合、または有効な利用者承認済み規則がある場合は`gated`を適用します。利用者による判断・許可が必要な範囲のみ停止し、独立して進められる作業は継続します。

詳細は[利用者マニュアル](docs/reference/qa-workflow-user-guide.md)を参照してください。PRやリリースの監視、定期起動には呼び出し側の仕組みが必要です。Skill自体は監視を開始しません。

## Skill構成

各Skillの定義は`skills/<skill-name>/SKILL.md`にあります。工程固有の判断・成果物・検証方法は担当Skillを正本とし、`qa-workflow`やレビューSkillへ詳細アルゴリズムを複製しません。

<!-- dprint-ignore -->
| Skill | 責務 |
| --- | --- |
| `qa-workflow` | 必要なSkillの選択・順序、成果物の再利用、変更影響、局所停止・再開・完了判定 |
| `project-context` | 案件のQA目的・用語・決定・仮定と既存正本の発見・更新候補、DEC/ASM ID・配置契約 |
| `context-signal-audit` | 単一の情報源から中立的な観察情報（signal）を抽出し、訂正可能な不変batchとして保存・再利用 |
| `context-rule-synthesis` | 複数workflowのsignal・候補・Authorityを横断し、仮説候補、適用条件・差異・反例を分析・再評価 |
| `feature-analysis` | 製品機能の安定ID・階層、情報源の母集団、Git差分分類・履歴 |
| `spec-analysis` | 期待仕様、Authority、US / UC / Behavior / AC、UNKNOWNの管理 |
| `ui-target-analysis` | UI構造・操作・状態・遷移、`ui-target-v1` packageの人間編集・履歴 |
| `question-analysis` | 不明点・矛盾・仮定の整理、質問と回答の正規化 |
| `agent-answer-form` | JSONから回答用HTMLを生成し、回答Markdownを回収（分類・正規化は行わない） |
| `test-requirements-analysis` | QA活動の目的・品質目標・要求元・対象範囲・制約・合意状態（製品のテスト要求とは別） |
| `test-architecture-design` | テストレベル・タイプ・方式・環境・データの全体設計、検証分担 |
| `test-management` | QA計画、開始・終了基準、予定・実行母集団、進捗・差異、プロジェクトリスク、是正処置 |
| `test-analysis` | プロダクトリスク、テストの重点・深度の分析 |
| `test-item-analysis` | テストアイテム候補の分析 |
| `test-condition-analysis` | テスト条件候補の分析 |
| `test-requirement-design` | テスト要求としての検証責務の定義 |
| `test-condition-design` | テスト条件、カバレッジ基準・項目、テスト技法 |
| `test-case-design` | 詳細テストケース、前提条件・手順・期待結果の根拠 |
| `e2e-test-selection` | 技術に依存しないE2E自動化対象の選定・理由・履歴 |
| `coverage-analysis` | カバレッジ、追跡性、閉鎖性、ギャップの確認 |
| `adversarial-review` | 独立した反証レビュー、指摘と重大度の判定 |
| `e2e-test-inspection` | E2E対象、リポジトリ・実対象の事実、実装可能性・安全条件の確認 |
| `e2e-test-implementation` | 確認済み対象のPlaywright E2E実装・静的検証・軽量検証 |
| `e2e-test-execution` | 安全確認、準備、Playwright実行、構造化結果の記録、cleanup |
| `e2e-test-result-analysis` | 実行事実の原因分析、追加証拠、修正・再実行先の判断 |
| `e2e-test-reporting` | 検証済み実行結果・分析結果の人間向け報告 |
| `test-target-inspection` | 実際のテスト対象のUI情報・ふるまいの確認、テスト対象資料の管理 |
| `test-execution` | 詳細テストケースの今回の実行、観測・期待結果比較、構造化結果、cleanup |
| `testware-implementation` | 非E2Eのtestware実装・静的検証・軽量検証 |
| `testware-execution` | 非E2Eのtestware実行、安全確認、構造化結果、cleanup |
| `regression-testing` | リグレッションの基準・構成、実行対象の選択、活動・実行履歴 |
| `exploratory-testing` | Charterに沿った探索、担当が未確定の仮説についての実対象調査 |
| `qa-knowledge` | QA知識候補の分類・評価、知識の登録・更新・検索・再利用 |
| `defect-management` | 欠陥候補、外部Issueの参照・重複照合・認可済み更新、修正確認の再実行依頼 |
| `test-reporting` | 計画母集団・取得の完全性に基づく複数方式の読取専用統合報告 |
| `test-evaluation` | QA活動の5軸評価、改善の採用・正本改版・効果測定・引継ぎ |
| `usability-evaluation` | 保存済み証拠・画面資料に基づくUI/UXの意味評価（ブラウザ操作は行わない） |
| `usability-inspection` | 既存Playwright経路での実Web UI観測、固定probe・測定・一般的なアクセシビリティ確認 |
| `wcag-conformance-evaluation` | WCAG-EM 2.0に沿ったWCAG 2.0 / 2.1 / 2.2の正式評価、サンプリング、報告、適合主張、EARL |

`usability-evaluation`と`usability-inspection`は、保存済み資料の意味評価と実画面の観測を分担する現行の2 Skill構成です。構成の優劣は正式な比較評価で実証していません。

## テスト分析・設計フロー

以下は代表的なテスト分析・設計の経路です。実際の開始工程・終了工程は、依頼された成果物と有効な既存成果物に応じて決めます。不明点や矛盾は各工程から`question-analysis`へ渡し、回答後は影響する工程へ戻ります。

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

修正は原因を担当する最も早い工程へ戻し、上流変更時は影響する範囲だけを再分析・再検証します。

案件の文脈・機能IDは`project-context`と`feature-analysis`、QA活動の目的・方式・計画は`test-requirements-analysis`、`test-architecture-design`、`test-management`が担当します。製品の期待仕様、プロダクトリスク、正式なテスト設計の代わりにはなりません。

UI構造や操作対象の継続管理は`ui-target-analysis`が担当します。`ui-target-v1` packageの編集・履歴・既存の移行契約は担当Skillに従います。実装や観測から得たUI情報を期待仕様のAuthorityへ自動昇格せず、期待仕様やUNKNOWNの判断は`spec-analysis`へ戻します。実対象の観測、保存済み資料のUI/UX評価、実画面のユーザビリティ調査、正式WCAG評価は、それぞれの担当Skillを利用します。

### testware / E2E要求時の条件分岐

`test-item-analysis`と`test-condition-analysis`は候補分析を担当します。正式なテスト要求・条件の設計には`test-requirement-design`と`test-condition-design`を利用します。非E2Eのtestware実装・runner実行は`testware-implementation`と`testware-execution`、詳細テストケースをAgentが今回実行する依頼は`test-execution`が担当します。

E2E自動化対象の選定が必要な場合は`e2e-test-selection`から開始します。選定済みの対象や既存E2Eを指定した依頼では、必要のない選定やテストケース設計を繰り返しません。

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

既存E2Eの実行だけなら`e2e-test-execution`から開始できます。対象リポジトリの既存の実行入口、環境、安全条件を確認し、Playwrightの実行方式やブラウザ操作方式を共通契約として固定しません。本リポジトリは対象製品のCIにE2E実行基盤を新設するものではありません。

実行・探索・レビューから得られた欠陥候補は`defect-management`、計画母集団に対する集計は`test-reporting`、QA活動の評価と改善の効果測定は`test-evaluation`が担当します。元の実行結果・PASS / FAIL・計画を無断で変更せず、再実行は元の実行Skillへ戻します。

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

プロダクトリスクはテストの深度・優先度を決める横断入力です。仕様根拠と実際の観測、候補と正式判断を区別し、成果物間の追跡性を維持します。

## 成果物の保存・再利用・完了

人間が扱う分析・設計・質問・報告は通常Markdownを優先し、機械処理用データにはJSONを利用します。利用者の指定・有効な既存規則を優先し、指定がなければ許可済み作業先と担当Skillの標準配置・形式を利用します。実行証跡・回答フォーム等は用途に応じた形式を使用します。

成果物作成を目的とする依頼では必要な保存を行います。単発の相談・調査・レビューは原則対話回答とし、再利用価値のある知識は許可範囲で必要に応じて保存します。通常保存に専用providerやCAS、保存専用承認を一律に要求しません。正式な内容変更、実際の共有資源の更新、外部副作用には対象の承認・認可・競合回避・結果確認を適用します。

既存の有効な成果物・安定ID・必要な履歴を再利用します。workflow stateは継続・再開に必要な場合に使用します。旧Skillが生成した機械処理用成果物が現行形式に適合しない場合は、元資料・正式判断・実行証跡を保全し、必要な範囲だけ現行形式で再作成します。旧形式との一律な読込互換は保証しません。

`qa-workflow`は機械検証が必要なscopeと、通常相談・分析等の意味判断scopeを区別します。機械検証が必要なscopeはRuntimeまたはowner verifierで検証します。その他は担当Skillの実成果物・意味上の完了条件を元の依頼と照合します。汎用owner verifierへの未登録だけを理由に通常の意味判断を未完了にはしません。必要な検証が未実施のscopeは完了としません。

成果物の完成、実行の完了、テストの合否、終了基準、リリース承認は別の判断です。FAILを含む場合でも、要求された実行・分析・報告、必要な再検証・cleanupが完了し、必須範囲に未処理のブロッカーがなければworkflowは完了できます。現在の採用可否は最新の根拠・Authority・依存関係に基づいて判断し、過去の完了記録とは区別します。

## QA運用・利用者向けガイド

- [利用者マニュアル](docs/reference/qa-workflow-user-guide.md)：依頼、回答、承認、編集、再開、結果確認。
- [共通運用契約](docs/reference/qa-workflow-operating-contract.md)：質問・承認・保存・再開・完了の責務と条件。
- [Skill別成果物マトリクス](docs/reference/qa-workflow-artifact-matrix.md)：各Skillの開始条件、成果物、保存・引継ぎ、利用者対応。
- [QA Skill設計・開発の共通原則](docs/reference/qa-skill-design-principles.md)：QAの基本原則、設計・開発方針。
- [運用改善の実装Plan・検証記録](docs/plans/2026-11-27_111830_qa-operating-improvements_00_index.md)：PR #42の改修範囲、判断、検証結果、残る受入条件。

## Agent Skills仕様と独自拡張

各SkillはAgent Skills Specificationに沿った構造を基本とします。

```text
skills/<skill-name>/
├── SKILL.md
├── references/
├── assets/
└── scripts/      # 必要な場合
```

### 段階的開示

- `SKILL.md`：選択条件、責務、基本手順、入出力契約。
- `references/`：条件に応じて参照する詳細契約・判断基準。
- `assets/`：出力テンプレート・リソース。
- `scripts/`：必要な決定論的処理・検証。

以下はこのリポジトリ独自の開発・評価用の構成です。`evals/`や評価プログラムはAgent Skills Specificationの必須機能ではありません。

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

Skill固有の発火評価データセット・出力フィクスチャ・validator・意味評価ルーブリックは各Skillの`evals/`配下に配置します。`scripts/skills/evals/`は共通評価ランタイム、同配下の`tests/`はランタイム自身のテスト、`tests/skills/evals/`はリポジトリ固有の評価構造・契約・CLI・移植性の検証を担当します。

評価も含めてSkillを移植する場合は対象Skillと`scripts/skills/evals/`に加え、その評価やRuntimeが参照する依存資産を確認してください。個別Skillの直接利用は、関連ファイルを参照できることと区別します。例えば、`context-signal-audit`と`context-rule-synthesis`はリポジトリ直下の`scripts/context_artifacts.py`・`scripts/context_artifact_store.py`を利用します。必須Contextをworkflowとして扱う場合は`skills/qa-workflow/scripts/context_workflow_state.py`も利用します。

## 決定論的runtime

runtime対応Skillは、LLMによる意味判断と再現可能な機械処理を分離します。Skill-localの`runtime_contract.py`とgeneratorはPython 3.11標準ライブラリを使用し、stdinの厳格なJSON objectを受け、stdoutへ1つのruntime envelopeを返します。CLI引数・入力ファイル・環境変数による業務入力・外部ネットワーク・タイムアウト制御には依存しません。

Machine Runtime Input / ResultとMachine Entityは、Skill、runtime unit、Model Key、stable ID、input / model / generation / implementation fingerprint、上流依存、support / runtime / result / freshness statusを保持します。保存済み結果の再利用は`current`かつfingerprint一致を条件とします。`stale` / `legacy` / `deleted` / `unsupported`を完全結果へ昇格しません。

独立validatorは保存済み入力・Entity・Skill-local sourceから期待値を再計算し、actual出力から期待値を推測しません。意味判断をPythonへ複製せず、unsupported subset、undetermined、意味上のカバレッジ不足は理由付きで保持します。移植性は既存テストが対象とするRuntime・契約について検証します。

### qa-workflowのランタイム前提

同一のAgentクライアント上でリポジトリ内の全Skillを利用でき、Agentが必要なSkillを追加で読み込める環境を前提とします。Agent Skills Specificationが共通のSkill-to-Skill APIを保証するとは扱いません。

## 評価

評価の詳細は[EVALS.md](EVALS.md)を正本とします。

### 発火評価

Skillの選択精度を評価します。正規モードは全Skill同時利用、単独・限定Skillは診断モードです。datasetの件数は各Skillのtrain / validationファイルから導出します。リポジトリ内のdataset構造検証と実Agent上の発火評価は別です。

### 決定論的出力評価

ID、参照整合、必須フィールド、closure、freshness、handoff、reportなど、意味解釈なしで判定できる契約を評価します。評価件数は各Skillのmanifestから導出します。`known_*`は既知の参照集合（未指定時は対応する参照検査なし）、`required_*`は出力に必要なEntity・値です。Skillが生成するEntityの扱いは担当契約に従います。

```bash
python scripts/skills/evals/deterministic/run.py \
  --skill test-case-design \
  --eval-id TC-OUT-001 \
  --output path/to/generated-output.md
```

### 意味評価

決定論的評価で確定できない意味上の正しさ・妥当性・十分性・抽象度・根拠整合・明瞭性を、Skill固有のルーブリックとフィクスチャに基づいてLLM Judgeで評価します。Judgeは基準ごとの`rating`と根拠を返し、`status`と全体判定は共通ランタイムが算出します。

```bash
python scripts/skills/evals/semantic/run.py \
  --skill test-case-design \
  --eval-id TC-SEM-001 \
  --output path/to/generated-output.md \
  --judge-command python path/to/judge_adapter.py
```

Agent実行と評価対象出力の生成は評価ランタイムの責務外です。CLI、Judgeの接続契約、検証の境界は[EVALS.md](EVALS.md)に従います。

## 検証

CIでは公式`skills-ref validate`、発火評価データセットの構造、決定論的出力評価、意味評価基盤、Runtime単体・統合テスト、開発用Codexハーネスの契約を検証します。外部LLM APIはCIから呼び出さず、Judgeの実行契約はテスト用Judgeで検証します。

PR #42では実Agent評価を安全な独立環境が確認できなかったため開始前に停止しています。実Agent観測、正式効率比較、独立Judge、実務QA holdout、最終受入は未実施・未達です。CI成功は実際のQA活動の品質・効率改善を証明するものではありません。詳細は[運用改善の検証記録](docs/plans/2026-11-27_111830_qa-operating-improvements_05_qa-judgment-and-validation.md)を参照してください。

## 開発原則: 既存ツールと標準機能を優先

既存機能、リポジトリ内の処理、言語・プラットフォームの標準機能、導入済みライブラリ、信頼できる既存ライブラリの順で必要性を確認し、現行要件を満たせない場合に限って必要な独自実装を追加します。ライブラリの導入は機能適合、重複、ライセンス、保守・互換性、セキュリティ、CI・実行環境への影響から判断します。

テスト技法、安定ID・追跡性、状態遷移・schema validation、WCAG手順・適用判断・sampling、EARL変換、必要な競合・副作用保護、セキュリティ境界、データ保護、回帰テストなどの固有契約は、代替ツールがあるだけでは削除しません。詳細は[共通原則](docs/reference/qa-skill-design-principles.md)と[開発時の作業契約](AGENTS.md)を参照してください。

## Formatter / lintとCodex開発ハーネス

ローカルでformatter、lint、決定論的評価を利用する場合は開発用依存関係を導入します。

```bash
python -m pip install -r requirements-dev-lint.txt -r requirements-dev-evals.txt
```

Ruffのバージョンは`requirements-dev-lint.txt`を正本とし、通常のlint・import整理・formatは`scripts/format_tracked.py`を使用します。`ruff-version`と各Ruff処理ではrequirementsの単一の`ruff==` pinとCLIのバージョン出力を照合します。各Ruff処理で対象のtracked Pythonファイルがない場合は照合しません。この保証は共通スクリプト経由のRuffに限り、専用仮想環境の強制や直接実行の禁止を意味しません。dprintは`0.55.2`を使用します。

```bash
dprint --version
python scripts/format_tracked.py ruff-version
python scripts/format_tracked.py ruff-check
python scripts/format_tracked.py import-fix
python scripts/format_tracked.py format
python scripts/format_tracked.py check
```

Pythonの開発・CI依存関係は`requirements-dev-lint.txt`と`requirements-dev-evals.txt`で管理します。Dependabotの通常のバージョン更新は`weekly`で確認し、両ecosystemの`open-pull-requests-limit: 0`により通常のversion-update PRは作成しません。security updatesは脆弱性advisoryに起因するDependabot alertで起動し、この周期には依存しません。GitHub側でsecurity updatesが有効であることを確認し、更新PRはレビュー・CIを経てmergeします。詳細は[CI依存関係の調査文書](docs/reference/ci-dependency-security-management.md)を参照してください。

開発用Codexハーネスとexecpolicyは特定のCodex CLIバージョンに固定していません。Codex Harness CIはnpmの`latest` stable tagからCLIを導入し、バージョンを記録して実CLIの機能と安全契約を検証します。静的契約は次のコマンドで確認できます。実runtime受入条件・保証範囲は[Codex開発ハーネスの安全契約](docs/reference/codex-safety-harness.md)を参照してください。

```bash
codex --version
python -m unittest discover -s tests/codex -p 'test_*.py' -v
node --check .codex/hooks/pre_tool_use_policy.mjs
```

## 標準との関係

ISTQB、IVEC、ISO/IEC/IEEE 29119等の考え方を目的に応じてテーラリングします。各標準の完全準拠やテストプロセス全体の再現を目的とするものではありません。
