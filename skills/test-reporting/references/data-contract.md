# Test Reporting data contract

## 入力

- `plan`：`plan_ref`、`plan_revision`、`approval_state`（`approved` / `draft` / `expired` / `revoked`）、`scope_ref`、`build_ref`、`environment_ref`、`period{from, to}`（対象期間。ISO 8601、`from <= to`）、`planned_sources[]`、`exit_criteria[]`。
  - `planned_sources[]`：`source_id`、`owner_skill`、`kind`（`general_tc` / `e2e` / `regression` / `exploration` / `api` / `batch` / `component` / `nonfunctional` / `uiux` / `wcag` / `static_review` / `static_analysis` / `defect`）、`unit`、`expected_refs[]`または`expected_count`、`no_target_confirmed`、任意で`build_ref` / `environment_ref` / `period`（計画の値を上書き）。
  - `exit_criteria[]`：`criterion_id`、`metric`（`pass_rate` / `executed_rate` / `fail_count` / `unexecuted_count` / `review_completion` / `cleanup_complete`）、`operator`、`threshold`、`source_ids[]`。
- `scope`（計画なしの直接依頼）：`scope_ref`、`discovery_roots[]`、`build_ref`。
- `retrievals[]`：`source_id`、`status`（`complete` / `partial` / `failed` / `not_attempted`）、`pagination_complete`、`permission_ok`、`source_revision`、`retrieved_at`、`records[]`。
  - `records[]`：`result_ref`、`unit_ref`、`unit`、`state`（PASS / FAIL / 未実行 / SKIP / 判定不能 / blocked、静的は`reviewed` / `not_reviewed` / `tool_failed`）、`build_ref`、`environment_ref`、`executed_at`（実行・レビュー時刻。対象期間の照合に使う）、`result_finalized`、`cleanup_status`、`attempt_no`（attempt単位。整数）。静的sourceのfindingは`unit=finding`のrecord。
- `current_source_revisions`（source id→現在revision）、`current_plan_revision`（取得できなければ未指定。未確認として扱う）、`defects[]`（`candidate_ref`、`external_issue_ref`）。

## 出力（`report_snapshot`）

`artifact_type`、`schema_version=1`、`snapshot_ref`（`RPT-`+snapshot本体全体のhash）、`population_basis`（`planned` / `unknown_direct_request`）、`plan_ref` / `plan_revision` / `plan_approval_state` / `plan_currentness`（`current` / `superseded` / `unverified` / `not_applicable`）/ `period`、`scope_ref`、`build_ref`、`sources[]`、`unplanned_retrieved_sources[]`、`by_unit`、`overall{complete, population_known, pass_rate=null}`、`exit_criteria[]`、`exit_judgement`（`satisfied` / `unsatisfied` / `undetermined`）、`defect_projection{read_only=true}`、`release_decision`、`issues[]`。

`sources[]`：`source_id`、`kind`、`unit`、`planned_total`、`retrieved_total`、`unretrieved`、`missing_unit_refs[]`、`unplanned_unit_refs[]`、`conflicting_unit_refs[]`、`records_digest`、`excluded[]`（理由：`build_mismatch` / `environment_mismatch` / `record_source_revision_mismatch` / `period_mismatch` / `period_unverified`）、`counts{raw state→件数}`、`source_revision`、`retrieved_at`、`empty_set`（`confirmed_no_target` / `unknown_not_zero` / `not_empty`）、`closure{population_complete, source_current, results_observable, cleanup_closed}`、`complete`、`issues[]`、実行方式は`pass_rate` / `executed_rate` / `unexecuted` / `retrieved_only_pass_rate`、静的方式は`review_completion` / `finding_count` / `zero_findings_claim_allowed`。

## 保存・履歴

報告snapshotはsource revisionに紐づくimmutableな通常JSON artifactとして許可済み保存先に保存する。同じ`snapshot_ref`の再保存は同一内容なら再利用し、異なる内容ならconflictにする。保存後に実体を読み、identity・content hash・構造を照合する。保存権限不足や読戻し不一致は保存scopeだけを未完了とし、集計結果の提示は続ける。他ownerの正本（計画、元結果、欠陥）を複製して第二の正本にしない。

## 各ownerの結果の投影（PR #22）

recordは各ownerの`reporting_records()`で作ります。元の結果は変えず、集計用の読み取り投影だけを行います。

- `testware-execution`（`scripts/contract.py`）：runner manifestの個別test結果を`unit=test`、`unit_ref=<path>::<title > path>`のrecordにします。Playwrightの`default`以外のprojectでは、未収集時も含め`project:<UTF-8でパーセント符号化したproject_name>::`を先頭に付け、計画の`expected_refs`にも同じ識別子を使います。`passed`→PASS、`failed`→FAIL、`pending`／`disabled`／`skipped`／`todo`→SKIP、未収集→未実行。Playwrightの個別testは、照合済みの`unexpected`（失敗・タイムアウト・予期しない成功）→FAIL、`expected`かつ全attemptが`passed`→PASSとし、期待した失敗や`flaky`は`判定不能`に留めます。実開始・raw収集・process終了・fixtureでない証拠のどれかが確認できなければ、PASS／FAILにせず`判定不能`・非確定とし、合格率を上げません。reporterを回収できなかった場合（timeout等）は、選択済みtestを`判定不能`（開始済み）または`未実行`で残します。
- `regression-testing`（`scripts/regression_runtime.py`）：Activityのroute結果を`unit=tc_route`と`auxiliary_route`のrecordにします。実行済みで結果確定のsource result（`PASS`／`runner_pass`→PASS、`FAIL`／`runner_fail`／`observed_FAIL`／`measurement_FAIL`→FAIL）だけが結果になり、Activity状態（`完了`等）は結果にしません。未実行・blockedはそのまま、写像できないsource resultは`判定不能`です。build・環境はRunの計画から呼出し側が渡します。
- `exploratory-testing`（`scripts/exploratory_runtime.py`）：検証済みSessionを`unit=session`・`判定不能`のrecordにします。探索はPASS／FAILの方式ではないため、合格率にしません。Findingは欠陥候補の経路で扱い、このunitのrecordにはしません。
