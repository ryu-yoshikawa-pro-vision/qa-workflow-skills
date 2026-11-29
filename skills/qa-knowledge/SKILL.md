---
name: qa-knowledge
description: QA Knowledge entryのexpiry後currentness確認、environment/versionを含む適用条件と利用可否の再判定、dependency変更後の影響entryだけの部分再検証に使用する。未検証Observationを既存QA正本とQA Knowledge entryへ分類・triageし、semantic identityを保つ同refへの結果更新も担当する。既存knowledgeをProduct Riskなど別分析の入力として使うだけなら起動しない。仕様・Test Condition・current UIの正本化は担当ownerへ渡す。
---

# QA Knowledge

QA活動のcandidateが既存QA正本へ属するか、継続利用するknowledgeとして保存できるか、既存entryを更新・再検証・置換するか、currentなentryを検索します。既存knowledgeを他の分析の入力として使うだけなら、本Skillをgatewayにしません。

## 実行契約

1. `references/guidance.md`を読み、owner routing、triage、entry lifecycle、currentness、保存条件に従います。
2. source refs / revisions、scope、environment / version applicability、currentness dependency、completeなfixed-root listingを確認します。不足時はcandidateを元Activity / Finding / Follow-upに残し、entry化しません。
3. 仕様候補は`spec-analysis`、Product Risk / test focusは`test-analysis`、current UI factは`test-target-inspection`、formal design artifactは該当design Skillへ戻します。第二の正本を作りません。
4. knowledge root配下は1 entry = 1 artifactです。stable `entry_ref`はsemantic identityから決定論的に作り、central manifest、global counter、relation indexを追加しません。
5. `有効`entryはcurrentness dependencyが確認済みのときだけcurrent判断へ返します。root / repository HEAD変更だけで全entryをstaleにしません。
6. 同一identityはcanonical target pathへ保存し、既にentryがあれば現在の内容を読み、別refを作りません。通常保存にCAS・専用provider・revision条件は要求しません。同じ正本のwriterを一つにし、並行作業は別出力先で行ってから統合します。
7. 同一identityの再検証・更新は同じentry refを保ちます。replacementはsemantic identity変更等に限り、旧entryを置換済みにして新entryを作る個別の保存として扱います。途中で中断したら両entryの現在内容を読み、未完了の保存だけを再開します。意味の自動mergeはしません。
8. secret実値、未検証Finding / Observationを保存しません。
9. `identity.kind` / `identity.scope_refs`は直下の`kind` / `scope_refs`と一致が必要で、不一致entryはcreate / read / update / lookupのすべてで拒否します。lookupは適用範囲が確実に異なるentryの依存不明では停止せず、適用範囲を判断できないentryとroot列挙不完全（切り詰め・読取不能・非canonical名・entry候補の`.md`symlink）だけを`incomplete`にします。現在のdependency revisionが欠落・null・空・配列・objectのときは変更確認済みのstaleではなく`unresolved`で、有効な文字列の現在revisionが保存revisionと異なるときだけstaleです。`entry_revision`は保存後に確認した現在ファイルのcontent hashであり、更新条件や履歴取得tokenではありません。create / updateは書込み後に現在ファイルを読み直して内容を確認します。scalar項目へのJSON配列・objectや非objectのentryは例外にせず、blocked / incomplete / rejectedにします。`plan_revalidation()`は現在内容を読めた対象だけを返し、不正入力（適用scope内entryの保存済みdependencyが空list・非object・ref／revisionが空でない文字列でない、を含む）は無言で除外・「変更なし」にせず`rejected`（status `incomplete`）にします。対象外scopeのentryは依存を検証しません。他ownerへの引継ぎは`improvement_reference()`のstate（current / stale / blocked）・validation・resume・承認欄つきの参照だけです。

## 正規対象

- `triage`
- `create / update`
- `revalidation`
- `lookup / revalidation`

## リソース

- lifecycle / routing / storage境界: `references/guidance.md`
- entry schema: `references/data-contract.md`
- 正規出力形: `assets/output-template.md`
- entry schema template: `assets/entry-template.md` (JSON block is the machine-readable body)
- production helper: `scripts/knowledge_runtime.py`
- deterministic validator: `evals/deterministic/validator.py`
