# カバレッジ完了をテスト条件ごとの正本で照合する

## 目的

1つの検証scopeで複数のテスト条件を扱うとき、正当に別々に生成されたmaterialize成果物を、重複扱いせずに検証する。

## 現状と契約

- Scenario Shop購入QAでは、TCN-002とTCN-004のmaterializeが別々に存在するにもかかわらずcoverage-analysisとqa-workflowの両方が停止した。
- 条件別に分割した既存回帰ケースを同じscopeにまとめ、元のowner stateを変えずに両CLIで再現できる。
- モデルの所属は現在のtest-condition-design model Entityと正規化済み入力から決める。集計対象の出力自身から決めない。
- 単一条件、対象外の条件を含む共有state、unsupported、欠落・鮮度・閉鎖の既存ルールは維持する。

## 範囲

- 共通runtime contractの9配布コピーと、coverage-analysis・qa-workflowの入口を使う回帰テスト。
- 製品、CI設定、別PR、Vitestフィルタ、正式QA計画やリリース承認は対象外。

## 実装順序

1. 現行の両CLIで複数の条件を1 scopeに置いたときの停止を再現する。
2. 条件ごとのruntime unitを照合し、モデルと条件の所属を検証する。既存のfingerprint、対象閉鎖とCI照合は維持する。
3. 2条件が揃った場合と、同一単位の重複、モデル欠落、別条件への取り違えを両入口で検証する。
4. 9コピー同期、関連runtime、決定論的eval、意味eval、フォーマッタを個別に確認する。既存Runでの再検証と独立コードレビューを行う。

## 完了条件

- 複数条件は正しい証拠が全てある場合だけ完了する。不完全・矛盾は未解決または無効として止まる。
- 単一条件などの既存回帰、9コピーの一致、対象CIにリグレッションがない。
- Scenario Shopの対応するruntime再実行結果はTraining Store側に保存し、正式QA計画の承認と区別する。
