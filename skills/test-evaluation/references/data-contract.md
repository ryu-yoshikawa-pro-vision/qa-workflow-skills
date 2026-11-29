# Test Evaluation data contract

## 入力

- `inputs[]`：`ref`、`revision`、`content_hash`（必須。ないものは未検証）、`kind`（`report` / `plan` / `defect` / `coverage` / `effort` / `history` / `handoff`）。
- `metrics[]`：`metric_id`、`axis`（`traceability` / `quality` / `efficiency` / `process` / `reusability`）、`definition_version`、`unit`、`numerator`、`denominator`、`value`、`direction`（`higher_is_better` / `lower_is_better`）、`source_refs[]`（`ref`・`revision`）、`conditions{scope_ref, environment_ref, population_ref}`、`previous{value, definition_version, unit, conditions}`、`unmeasured_reason`。
- `claims[]`：`axis`、`assertion`（`improved` / `partially_improved` / `mixed` / `worsened` / `measured` / `metric_improved`）。`metric_improved`は`metric_id`を伴い、その指標が主張の`axis`に属し、かつ改善している場合だけ採用する（別の軸の指標の改善は根拠にならない。同じ`metric_id`が複数の軸にある場合は軸ごとに判定する）。
- `improvements[]`：`improvement_ref`、`state`、`change_kind`（`plan` / `architecture` / `design`）、`scope_ref`、`proposal_revision`、`baseline_activity_ref`、`knowledge_candidate_ref`。
- 通常の採用確認（`confirmation`）：`source=requester_response`、`confirmation_ref`、`confirmed_by`、`decision=adopt`、`operation=adopt_improvement`、`improvement_ref`、`artifact_revision`、`scope_ref`。依頼者の実際の明示回答を表し、本人認証・組織権限は主張しない。組織決定または外部操作に正式認証が必要な場合はownerの承認記録を使う。
- 旧承認（`approval`）：`source=trusted_approval_service`等の認証record。既存artifact読取の互換用で、新規の通常内容採用に必須ではない。
- `handoffs[]`：`item_ref`、`receiver`、`artifact_revision`、`confirmation`。通常確認は`source=receiver_response`、`confirmation_ref`、`confirmed_by`（`receiver`と一致）、`decision=accept_handoff`、`operation=confirm_handoff`、`item_ref`、`artifact_revision`を持つ。旧認証recordは互換用に読み取る。

## 出力（`evaluation_report`）

`artifact_type`、`schema_version=1`、`evaluation_status`（`final` / `provisional`）、`raw_results_modified=false`、`release_decision=not_determined_by_this_skill`、`inputs[]`、`input_check{status, stale_refs, unverified_refs}`、`metrics[]`（評価済み指標：`status` = `measured` / `unmeasured` / `improved` / `worsened` / `unchanged` / `not_comparable`、`value`、`delta`、`reasons`）、`axes{5軸: status, trend, unresolved_metrics, metrics}`（`trend`：`improved` / `partially_improved` / `mixed` / `worsened` / `invalid` / `no_change_or_baseline` / `not_comparable` / `unmeasured`。軸のすべての指標から導出）、`invalid_metrics[]`（無効または5軸に属さない指標。`final`にできない）、`composite_score=null`、`claims[]`、`rejected_claims[]`、`improvements[]`、`improvement_summary{counts, achieved, not_complete}`、`handoff{items, closed, open_items}`。

改善のstateと証拠：`adopted`以降は`adoption_ref`、通常の依頼者回答では`adoption_source=requester_response`と`adopted_by`も記録する。旧認証recordは`adoption_source=trusted_approval_service`で識別する。`handed_off`以降は`owner_skill` / `request_ref` / `base_revision`、`implemented`以降は`new_revision`（`base_revision`と異なる）、測定済みは`effect_metric`（`status`がstateに対応）。

## 保存・履歴

評価reportはsource revisionを参照して、既存の案件保存先へ通常のMarkdownまたはJSONとして保存する。構造、artifact identity、入力refとrevisionを確認する。provider CAS、専用保存provider、全revision履歴、保存receiptは通常保存の条件にしない。改善の採用・引継ぎ・実施の正本は各ownerの成果物にあり、本Skillはその参照とrevisionだけを保持する。
