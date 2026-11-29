# Context Rule Synthesis 出力形式

依頼された分析範囲、scan completeness、実候補ref、必要な残作業、質問/handoffの状態、runの完了・現在内容確認を短く示してください。要求された操作に対応するcanonical `context-rule-candidate`または`context-synthesis-run`を、次のJSONコードブロックに一つだけ出力します。schema・identity・値の規則は`references/data-contract.md`に従います。runへ候補本文や保存receiptを重複して含めません。

```json
<canonical context-rule-candidate or context-synthesis-run artifact>
```
