---
name: coverage-analysis
description: 既存の仕様根拠・Risk・Test Requirement・Test Condition・Coverage Item・Test Caseの追跡と意味coverageをread-onlyで監査し、未カバー・孤立・重複・根拠不足や閉鎖性を確認するときに使用する。Coverage Criteria/Itemや条件の新規作成・拡張はtest-condition-designへ渡す。仕様から全ケース設計・レビューまでの一連workflow実行を求められた場合はqa-workflowから始め、このSkillを直接起動しない。
---

# カバレッジ分析

## 実行契約

1. 実行前に`references/guidance.md`を読み、比較モード、追跡性、閉鎖性、カバレッジ基準充足、扱いの妥当性、停止条件、品質ゲートに従います。
2. ケース件数やリンク数だけでカバレッジを判断せず、意味上の対応を確認します。
3. 現在有効な仕様根拠 / プロダクトリスクからテストケースまで、各対象項目が下流成果物または明示した扱いへ閉じているか確認します。
4. 選択技法のカバレッジ基準とカバレッジ候補の扱いが実際に妥当か確認します。
5. テストケースがカバレッジの証拠として使える最低限の具体性と期待結果の根拠を持つか確認します。詳細なケース品質レビューは`adversarial-review`（反証レビュー）へ委ねます。
6. E2E自動化が要求された場合は、TCあり経路で`TC ID | 扱い | E2E実装参照 | 根拠 / 備考`を持たせます。TCなし経路へTC IDを創作して要求しません。
7. `E2E実装 → 実行結果`を部分分析する場合は、E2E実装参照からresolved primary TestCaseまたは実行結果参照、結果 / 未実行理由へ辿れることを確認します。既存QA IDグラフへE2E用IDを追加しません。
8. ギャップを発見しても本Skill自身が他層成果物を再設計せず、`qa-workflow`を介して意味が変わる最も早い責任Skillへ戻します。
9. 既定出力形式が必要な場合は`assets/output-template.md`を使用します。
10. 他Skillを参照するときは正規Skill名を使用します。
11. 最終出力前に、実際に利用した入力が本Skillの入力契約を満たし、停止条件に該当する未解決状態がないか確認します。あわせて、生成した成果物へ本Skill自身の出力契約・品質ゲートを適用して自己検証します。明白かつ局所的で新しい領域固有の判断を必要としない契約違反だけを最大1回修正し、修正後は修正箇所を含めて最終確認します。自己検証でカバレッジ基準や他層成果物を再設計せず、責務外問題は既存ルーティングへ戻します。仕様根拠不足、上流判断不足、他Skillの領域固有ロジックが必要な問題は推測補完せず既存の停止条件・ブロック中・ルーティングに従います。最終確認後も本Skill自身の契約違反が残り、既存の停止条件・ブロック中・ルーティングに該当しない場合は2回目の自動修正を行わず、その成果物を契約適合済み・完成済みとして扱わず、現在残る契約上の制約だけを明示します。自己検証の経緯や修正回数は出力しません。

## 決定論的runtime dispatch

`traceability`は、正規化されたcanonical scopeから、期待されるruntime unitと派生対象を決めます。callerがexpected root、stable ID、fingerprintを注入してはいけません。runtime結果、Machine Entity、target mapping、coverage item、test caseの各層を、同じModel Key・generation fingerprint・freshnessで比較します。

`current`だけを有効な証拠として扱い、`stale` / `legacy` / `deleted` / `unknown`は未閉鎖または要再検証へ分類します。件数、リンク数、`can_complete`だけで閉鎖済みと判定せず、semantic coverage itemと期待根拠が揃わない場合は完全カバレッジへ昇格しません。

`can_complete`は、提供されたanalysis scopeと関連するcoverage入力がこの局所runtimeの検証を通過したことを示します。正式設計の保存・承認済みcurrent artifactの存在を単独で証明する契約ではありません。`formal_design_summaries[]`はitem×共通condition候補の別分母を検証し、`formal_design_metrics[]`として返します。summaryの自己申告値だけでは完了にせず、`test-condition-design`の`formal_design_record`を受け取り、design ref／revision、source currentness、候補母集団、全pair判断、Authority参照、履歴からcoverageを再計算します。recordがない、履歴／pair母集団が不完全、集計値とrecordが異なる場合は完了しません。この局所検証だけでは保存済みMachine Entityや承認を証明せず、readback取得元・保存先の真正性も確立しません。workflow完了時にowner evidenceが必要な場合は、`qa-workflow`の共通runtimeと担当owner verifierが既存契約に従って入力との整合性を確認します。provider認証やCASを通常保存へ追加する意味ではありません。この候補表をAuthority／Risk／TR／TCN／CI／TCのnode・edgeへ混ぜません。0 denominator、不完全なitem/condition discovery、stale dependency、unconfirmed／blocked pairはcompleteにしません。正式設計summaryを渡さない既存のCI coverage経路は従来どおり分析します。

### 最終runtime evidence gate

最終成果物の直前にSkill-local `scripts/runtime_contract.py`の`operation=verify_runtime_evidence`へ、実際に使用したcanonical normalized inputとcandidate成果物全文を渡し、`partial_rerun=false`かつ`previous_artifact_markdown=null`に固定します。coverage-analysisは自Skill Entityをcarry-forwardしません。各`analysis_scopes[]`には担当Skill verifierの`valid=true`で返った`current_structure_state`を変更せず転記し、`runtime_results[]`や`carry_forward_entities[]`を組み立てません。`valid=false`なら既存の最大1回の局所修正・最終確認契約へ統合し、未解決なら完成扱いしません。

## インターフェース

- **入力**: 部分実行では比較対象となる成果物と期待する上流 / 下流関係またはカバレッジ基準。全体ワークフローでは対象範囲の現在有効な仕様根拠からテストケースまでの利用可能な成果物、カバレッジ基準、扱いの情報。
- **処理**: 各層の意味上の追跡関係、閉鎖性、カバレッジ基準充足、扱いの妥当性を確認し、未カバー・不正な扱い・孤立・重複・根拠不足を検出します。
- **出力**: カバレッジ範囲、仕様根拠 / プロダクトリスクの閉鎖状況、追跡マトリクス、カバレッジ基準充足、カバレッジ候補の扱いの妥当性、カバレッジ項目の扱い、未カバー / 不正な扱い / 孤立 / 重複 / 根拠不足、残存リスク / ブロック中、推奨修正先を示します。

## リソース

- 詳細判断基準: `references/guidance.md`
- 既定出力形式: `assets/output-template.md`
