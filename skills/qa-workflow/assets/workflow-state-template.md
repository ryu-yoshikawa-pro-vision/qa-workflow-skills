# ワークフロー状態 出力テンプレート

必要な場合だけ使用します。ワークフロー状態はSkill実行の前提ではありません。

- ワークフロー全体状態: 未開始 / 実行中 / 部分完了（ブロック中あり） / ブロック中 / 完了
- 開始Skill:
- 開始対象 / 実行範囲: 複数用途Skillの場合は正規値
- 最終Skill:
- 最終対象 / 実行範囲: 複数用途Skillの場合は正規値
- 入力revision（製品commit、仕様書・コードの版、Authority refなど）:
- 開始時の確認: 新規 / 再利用（入力revision同一） / 一部再実行（変更範囲を列挙） / 中断からの再開（再開した工程）
- 中断・再開の記録: 中断した工程、再開した工程、引き継いだ成果物

## persisted workflow state record

継続管理するworkflowでstateが必要な場合は、許可されたQA rootの`state/<workflow-ref>/`配下に1 `workflow_ref` = 1 artifactで保存します。下記のrecordを案件全体で共有する一枚のstate fileに集約しません。単発作業ではstateを作りません。

```json
{
  "workflow_ref": "opaque UUID",
  "schema_version": "1",
  "state": {
    "overall_state": "実行中",
    "started_source_refs": [],
    "knowledge_entry_refs": [],
    "requested_scopes": [],
    "context_request_contracts": [],
    "context_signal_attempts": [],
    "context_synthesis_run_refs": [],
    "project_context_ref": "",
    "project_context_revision": "",
    "used_project_context_fields": [
      {
        "stable_key": "qa.regression_scope",
        "content_identity": "sha256",
        "affected_scope": "Regression baseline",
        "operation": "Run計画"
      }
    ],
    "source_dependencies": [],
    "handoffs": [],
    "unresolved": [],
    "last_completed_qa_workflow_artifact": null
  }
}
```

`artifact_graph.py`が保存するrecordは`workflow_ref` / `schema_version` / caller提供の`state`からなるenvelopeです。汎用helperはenvelopeとworkflow identityを扱いますが、`state`内部のfield schemaは検証しません。`requested_scopes`は工程開始時の要求集合を保持します。context必須処理では、開始要求・実run参照・未完了理由の対応を`context_workflow_state.py`が検証します。保存済みowner成果物から復元できる内容をstateへ複製しません。stateが必要な場合でも通常JSONで保存し、state全体の条件付き更新、履歴DB、共通claim、共有resource予約を要求しません。このtemplateにないobjective / scope / produced refs等の固定fieldを、現在helperにない契約として追加しません。

file identity・必要なcontent hashは読戻し対象の特定とcurrentness確認に使い、通常保存の条件付き更新・全履歴・共有書込の保証とは扱いません。同じ正本の担当writerを一つにし、独立作業は別成果物へ分けます。Project Context全体revisionはprovenanceとして記録できますが、currentnessは利用したstable keyだけを比較します。実際の共有資源・外部副作用の保護は担当ownerの実操作契約に従います。

要求されないSkillの行は完了前に「省略」へ変更し、完了したワークフローに「未開始」を残しません（承認された対象外は「省略」と承認参照を併記します。定義は`references/guidance.md`を参照）。

| Skill                       | 対象 / 実行範囲                                                       | 状態                                                           | 成果物 / バージョン | ブロッカー / 備考 |
| --------------------------- | --------------------------------------------------------------------- | -------------------------------------------------------------- | ------------------- | ----------------- |
| project-context             |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| context-signal-audit        | 単一sourceのsignal抽出 / 訂正 / 再利用                                | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| context-rule-synthesis      | 横断検索 / 候補分析 / 再評価run                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| feature-analysis            |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| spec-analysis               |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| ui-target-analysis          |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| question-analysis           |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| test-requirements-analysis  |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| test-architecture-design    |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| test-management             |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| test-analysis               | テスト分析 / E2E対象選定のいずれか                                    | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| test-item-analysis          |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| test-condition-analysis     |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| test-requirement-design     |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| test-condition-design       |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| test-case-design            |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| coverage-analysis           | テスト設計 / TC → E2E実装 / E2E実装 → 実行結果のいずれか              | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| adversarial-review          | テスト設計成果物 / E2E実装のいずれか                                  | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| e2e-test-selection          |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| e2e-test-inspection         |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| e2e-test-implementation     |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| e2e-test-execution          |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| e2e-test-result-analysis    |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| e2e-test-reporting          |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| test-target-inspection      |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| test-execution              |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| testware-implementation     |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| testware-execution          |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| qa-workflow                 |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| regression-testing          | baseline / membership / Run計画 / Run結果更新 / 履歴参照のいずれか    | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| exploratory-testing         | exploration / investigation のいずれか                                | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| qa-knowledge                | triage / create / update / revalidation / lookup / history のいずれか | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| defect-management           |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| test-reporting              |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| test-evaluation             |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| usability-evaluation        |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| usability-inspection        | general / scoped / formal-handoff のいずれか                          | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |
| wcag-conformance-evaluation |                                                                       | 未開始 / 実行中 / 要再検証 / ブロック中 / 完了 / 再利用 / 省略 |                     |                   |

## workflow state永続化契約

- 必要な継続workflowだけ、許可済み`qa.workflow_state_root`に`workflow_ref`ごとのJSON artifactを保持します。canonical pathは`artifact_graph.py`で解決します。
- `workflow_ref`は初回作成時にopaque UUIDとして発行します。新しいworkflow stateは`context_workflow_state.py initialize`で作成し、通常更新は同じworkflowの担当writerが行います。
- state envelopeは`requested_scopes`と、再開に必要な`context_request_contracts`、`context_signal_attempts`、`context_synthesis_run_refs`、`unresolved`、必要な外部handoffの参照を保持できます。開始時の必須scope、実際のA/B要求とrunの対応、保存済みbatch/runの読戻しを最終gateで照合します。最終入力から要求scopeが消えても、開始時の要求と実行結果から未達を検出します。
- 通常の独立読取・分析・成果物保存にclaimやresource reservationを要求しません。同じ正本の担当writerを一つにし、独立作業は別scopeまたは別成果物へ保存します。外部副作用や実際に共有するresourceの開始だけ、既存ownerのatomic start、idempotency、認可、cleanup契約を使います。必要な安全保証が無い危険な操作は止め、読取や独立作業は続けます。新しいclaim/reservation providerは追加しません。
- state更新はatomic replace可能な通常JSON操作で、保存後に実体を読み直して確認します。これをCAS・全更新履歴・同時writer保護とは扱いません。外部handoffなど原子性が要件となる操作は、そのownerの既存保証が利用できる場合にだけ開始します。

Context A/Bの状態には、元の要求source・範囲・条件、取得されたsource版、各batch/run refと必要なcontent hash、実scopeと元要求の対応、状態・失敗理由・再開条件を残します。確定済みの要求やsourceを置き換えず、追加・縮小は実際の変更指示と必要な承認へ結び付けます。各ownerは自身の正本と必要なreadbackを検証し、補助scopeや過去結果を必須scopeの完了に数えません。秘密情報やraw locatorはstateへ保存しません。

正式WCAG評価は`register-wcag-evaluation-plan`、`read-wcag-evaluation-state`、`finalize-wcag-report`で処理し、canonical Plan、evaluation inputs、scope/source refs、criteria、current results、runtime output、closure、報告を許可済み`qa/usability/<scope>/<evaluation-ref>/`へ保存します。Project Contextは有効な場合だけ利用し、無い場合にref/revisionを作りません。WCAG正式報告は通常JSON/Markdownの保存・読戻しで検証し、SQLite履歴や二段階CASを要求しません。browser observation handoff自体には別の既存owner安全契約が適用されます。

## runtime状態（runtime dispatch時だけ表示）

| Skill | Runtime Unit Key | Model Key | Support Status                              | Result Status                | Freshness       | Runtime Status                                                               | Runtime Required | Deterministic Generated | Fallback Reason                                 | Blocker / Issue |
| ----- | ---------------- | --------- | ------------------------------------------- | ---------------------------- | --------------- | ---------------------------------------------------------------------------- | ---------------- | ----------------------- | ----------------------------------------------- | --------------- |
|       |                  |           | supported / partial / unsupported / unknown | ready / unresolved / blocked | current / stale | ok / invalid_input / unsupported / limit_exceeded / internal_error / not_run | Yes / No         | Yes / No                | outside_supported_subset / python_unavailable / |                 |

runtime行は保存されたMachine Runtime Input / ResultとMachine Entityから転記し、`can_complete`や人間向け要約から推測しません。scopeが0件の場合はこの表を表示せず、runtimeをdispatchしない既存経路を維持します。
