---
name: test-analysis
description: 現行仕様・製品差分・利用profileからProduct Riskと回帰影響を整理し、何をなぜどの深さでテストするか、test case作成前の技法採否とtest strategyを決めるときに使用する。作成済みtest-analysis成果物自体のCold Reviewや重大欠陥の批判的レビューだけならadversarial-reviewへ渡す。技法名が指定された採否相談も扱い、Boundary Value Analysis/State Transition、登録・更新・削除の整合性に対するCRUD Testing、入力頻度差に応じたRandom Testing、仕様で変換関係が定義された場合のMetamorphic Testing、DSL/文法のSyntax-Based Testingを問題構造に照らして判断する。選択済み技法からの具体条件/Coverageはtest-condition-design、曖昧な観点を操作・観測結果の揃う個別caseにする作業はtest-case-design、全体level/type/approach/environmentはtest-architecture-designへ渡す。
---

# テスト分析

## 実行契約

1. 実行前に`references/guidance.md`を読み、プロダクトリスク評価、テスト可能性、技法選択、停止条件、品質ゲートに従います。
2. 本Skillで扱うリスクはプロダクトリスクに限定し、プロジェクトリスクをリスク評価へ混ぜません。
3. テストレベルがユーザー、案件コンテキスト、既存有効成果物で指定されず、依頼が別レベルを明確に要求しない場合はシステムテストを既定とします。
4. リスクレベルはラベルで終わらせず、詳細ガイダンスに定義された高・中・低の設計深度へ接続します。
5. 技法は問題構造に合う場合だけ選び、具体的なカバレッジ基準 / カバレッジ項目は`test-condition-design`（テスト観点・条件設計）に委ねます。
6. 既定出力形式が必要な場合は`assets/output-template.md`を使用します。
7. 他Skillを参照するときは正規Skill名を使用します。
8. E2E自動化価値の選定が依頼された場合は`e2e-test-selection`へルーティングします。既存の選定結果がある場合は再利用し、選定をtest-analysisの成果物へ複製しません。Playwright固有の実装可否、locator、fixture、実装コストは`e2e-test-inspection`へ委ねます。
9. ユーザーがTCを直接指定した場合、有効なE2E対象選定結果がある場合、または既存E2Eの実行だけを依頼した場合は、選定を再実行しません。inspectionで新事実が自動化価値を変える場合だけ`e2e-test-selection`へ戻します。旧test-analysis成果物にあるE2E選定表は既存記録として読み取り、上書き・再生成を求められない限り維持します。
10. 最終出力前に、実際に利用した入力が本Skillの入力契約を満たし、停止条件に該当する未解決状態がないか確認します。あわせて、生成した成果物へ本Skill自身の出力契約・品質ゲートを適用して自己検証します。明白かつ局所的で新しい領域固有の判断を必要としない契約違反だけを最大1回修正し、修正後は修正箇所を含めて最終確認します。プロダクトリスクの影響度 / 発生可能性等のリスク評価入力を新しい根拠・推測・再解釈で再採点しません。ただし、確定済みのリスク評価入力と既存リスクマトリクスまたは採用済みの案件固有リスク評価方式から機械的に一意に導出できるリスクレベル等の明白な整合性違反は、局所修正対象にできます。案件固有リスク評価方式自体を自己検証中に新規設計・独自解釈・推測したり、採用されていない方式へ切り替えたりしません。仕様根拠不足、上流判断不足、他Skillの領域固有ロジックが必要な問題は推測補完せず既存の停止条件・ブロック中・ルーティングに従います。最終確認後も本Skill自身の契約違反が残り、既存の停止条件・ブロック中・ルーティングに該当しない場合は2回目の自動修正を行わず、その成果物を契約適合済み・完成済みとして扱わず、現在残る契約上の制約だけを明示します。自己検証の経緯や修正回数は出力しません。

## 決定論的runtime dispatch

入力はSkill-localの`runtime_contract.py`が厳格に検証し、runtime結果はMachine Runtime Input / ResultとMachine Entityへ保存します。runtimeはPython 3.11標準ライブラリだけで動作し、stdinのJSON objectを受け、stdoutへ1つのJSON envelopeだけを返します。CLI引数、入力ファイル、環境変数による業務入力、外部ネットワーク、タイムアウト制御には依存しません。

| model_type       | runtime_unit_key                       | 主な入力 / 出力                        |
| ---------------- | -------------------------------------- | -------------------------------------- |
| 通常の分析       | `analysis_entities`                    | リスク・重点・技法候補のMachine Entity |
| リスクマトリクス | `risk_matrix`                          | リスク評価と深度の決定結果             |
| 技法候補         | `technique_candidates:<selection_key>` | 選択技法候補と選択根拠                 |
| 変更影響         | `change_impact`                        | 変更・依存・回帰影響                   |
| 環境要件         | `environment_requirements`             | 操作・観測・準備要件                   |

`analysis_entities.py`へ渡すtest-analysis contextでは、本文の引用ではなく、判断で実際に参照したEntity identityを`authority_refs[]`（Authorityの`entity_ref`）と`risk_refs[]`（Product Riskの`risk_id`）へ明示します。配列は重複なし・canonical順にし、`residual_risks[]`等の自然言語fieldから参照を推測せず、fingerprintを入力しません。artifact modeではAuthorityをcurrent Machine Entityへ解決します。direct modeでも各Authority refを渡されたcurrent Machine Entityへ解決し、存在しないAuthority Entityを生成・推測しません。Riskは同一invocationで生成されたEntityへ解決されます。unknown refは正常完了にしません。

`selection_key`は正規化済み入力から決まり、callerが期待runtime unit配列やfingerprintを注入してはいけません。`support_status`、`runtime_status`、`result_status`、`freshness_status`、`deterministic_generated`を保持し、partial / unsupported / stale / legacyを完全結果として扱いません。

`analysis_entities.py`は、生成したMachine Entityのidentityと意味内容からowner生成`semantic_fingerprint`を返します。表示空白だけの差は正規化し、entityの意味変更は指紋へ反映します。test-architecture-designへsourceとして渡す場合は、保存済みsourceと現在refの双方にこの出力を使い、revision/hashのcurrentness情報とは分けて扱います。

### 最終runtime evidence gate

最終成果物を返す直前に、Skill-local `scripts/runtime_contract.py`へ実際に使用したcanonical normalized inputとcandidate成果物全文を渡し、`operation=verify_runtime_evidence`を実行します。runtime-v2では`partial_rerun=false`、test-analysis所有Entityをcarry-forwardしないため`previous_artifact_markdown=null`固定です。partial rerun指定または非null previousは誤用としてrejectされます。返却`valid=true`の場合だけ完成として返し、`valid=false`なら既存の最大1回の局所修正・最終確認契約へ統合し、未解決なら完成扱いしません。expected集合や前回Entity配列を手組みしません。

## インターフェース

- **入力**: 対象挙動と要求範囲を理解できる現在有効な仕様根拠または同等の仕様情報。変更情報、既存テスト / 不具合、案件コンテキスト等は利用可能な場合に補助入力とします。
- **処理**: 対象のプロダクトリスクを評価し、何をなぜどの深さでテストするか、テストレベル、観測方法、テスト重点、適用技法を決めます。
- **出力**: 変更・影響、プロダクトリスク、テスト重点、テストレベル / 観測方法、最小限のテスト可能性、選択技法、対象外・残存リスクを説明できるテスト分析を作ります。

## リソース

- 詳細判断基準: `references/guidance.md`
- 既定出力形式: `assets/output-template.md`
