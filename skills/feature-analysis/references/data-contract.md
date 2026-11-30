# feature-inventory-v1

`python scripts/feature_registry.py` はUTF-8 JSON objectをstdinから受け、結果をstdoutへ返します。重複keyと16 MiB超の入力を拒否します。

入力トップレベルは`snapshot`、`previous_snapshot`（初回null）、`observed_head_revision`です。snapshotには`schema_version`、`project_ref`、`artifact_ref`、`artifact_revision`、`source_revision`、`previous_artifact_revision`、`operation_id`、`event`、`expected_source_ids`、`sources[]`、`features[]`、`candidates[]`、`changes[]`、`history[]`、`unknown_areas[]`を含めます。保存済みsnapshotには、今回のeventで影響分析するDIF IDを`event_change_ids[]`として保持します。

| collection   | 主な項目                                                                                                                                             |
| ------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| `sources`    | `id`, `kind`, `ref`, `scope`, `status`, `revision`, `evidence_ref`, `enumeration_complete`, `unretrieved[]`, `reason`                                |
| `features`   | `id`, `identity`, `name`, `kind`, `status`, `parent_id`, `source_ids[]`, `implementation_refs[]`, `spec_refs[]`, `qa_refs[]`                         |
| `candidates` | `id`, `source_ids[]`, `evidence_ref`, `status`, `feature_id`, `reason`, `approval_ref`                                                               |
| `changes`    | `id`, `source_id`, `before_revision`, `after_revision`, `locator`, `evidence_ref`, `classification`, `feature_ids[]`, `reason`, 必要時`approval_ref` |
| `history`    | `event_id`, `kind`, `revision`, `evidence_ref`, `from_ids[]`, `to_ids[]`。既存行を編集・削除しない                                                   |

IDはSRC/FEAT/CAND/DIFと3桁以上の数字を使います。sourceのcompleteにはrevision、evidence_ref、`enumeration_complete=true`、`unretrieved=[]`が必要です。正式な無影響/対象外判断には理由と承認根拠refを残しますが、このhelperは利用者本人性や組織権限を認証しません。

結果は`complete`、`incomplete`、`stale`、`idempotent`、`blocked`です。change分類率は今回の有効DIF IDを分母とし、置換済み履歴を混ぜません。候補対応率も分子/分母IDと未知領域を分けます。分母0はrate=nullです。`all_product_features_discovered`は常にnullであり、completeは申告source境界内の検証結果です。

## Git sourceの照合

code sourceを含む保存では`git_inventory_requests[]`を渡します。entryは`source_id`、`repository_root`、`authorized_root`、`base_sha`、`head_sha`を持ち、必要なPR更新/rebaseでは`previous_head_base_sha`と明示的なgitlink source対応を含みます。rootは許可rootと一致し、SHAはfull SHAでなければなりません。helperは`git_source_inventory.py`と`reconcile_git_coverage.py`で実tree・差分・各sourceのrevisionを再検証し、取得未完了、未分類path、旧HEAD、未照合DIFをcompleteとして保存しません。

初回baseがnullの場合はtree一覧だけを確認し、code差分を取得済みとしません。PR更新/rebaseではbase→headとprevious-head→headを区別します。merge/releaseでは各sourceの保存済みrevisionから今回のcommitまでを照合します。gitlink/submoduleは内部sourceを解決するまで未取得です。

## 通常JSONの保存・handoff

`persist_snapshot(request, root=..., artifact_ref=..., git_inventory_requests=...)`は担当Skillが検証済み候補を許可済みQA root内の通常JSONへ保存するための関数です。置換前に実ファイルと`previous_snapshot`を照合し、初回に既存pathがあれば上書きしません。candidate保存後に実ファイルを再読し、snapshot・JSON hash・分析結果を確認します。通常保存にCAS、provider、認証callback、operation receiptは要求しません。

`event_change_ids[]`は、feature-analysisが今回のeventで分析対象とした有効なDIF IDです。更新前は前回正本、event basis、source revision、必要な実Git差分から母集団を計算し、`persist_snapshot`が検証後の値を現行JSONへ保存します。保存時点で過去DIFは履歴として維持し、今回の分子・分母へ混ぜません。

読込時・handoff時は`event_change_ids`の型、順序、重複、既存の有効DIFとの対応、supersession、分析metricとhandoffの一致を確認します。`initial`は現在の全有効DIF、`analysis_update`は現在のsource revisionに対応する有効DIFから母集団を再構成し、保存値との完全一致を確認します。他のeventは保存時に前回正本・event basis・Git差分で確定した保存値を利用します。過去の更新に使ったprevious snapshotやGit差分を再取得できない場合、その過去の完全性までは現行JSONだけから証明できません。保存済み母集団とsource currentnessの構造検証は継続し、再利用のたびにGit差分を取り直しません。

現行契約に適合しない旧機械成果物は自動変換・補完せず、元sourceと既存の正式判断・証跡を参照して必要な現行成果物を再作成します。旧ファイルを無断で削除・上書きしません。人間向けMarkdown、仕様、コード、承認、raw evidenceは機械schema互換とは別に必要範囲で再利用します。
