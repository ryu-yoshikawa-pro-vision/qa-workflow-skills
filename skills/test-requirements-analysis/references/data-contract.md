# QA要求artifact契約

## Artifact identity

各成果物はowner `test-requirements-analysis`、正本を特定する`artifact_ref`、意味上の`revision`、対象`scope`を持ちます。内部`QAR-001`形式のIDは一つのartifact系列内だけで安定させ、削除・置換履歴を再利用しません。人間向け要求整理だけならMarkdownを正本にし、JSONは既存機械処理や下流集計が必要な場合に使います。

## 必須内容

- `QA目的・成功条件`テーブルにQA目的、品質目標、対象・対象外、活動の成功条件、根拠を記録する。値を取得できない草案／blockedでは`未取得`、`unknown`、`未確定`等の既存状態と不足理由を明示し、根拠欄を空欄・`-`・状態placeholderだけで済ませない。承認済みartifactの必須欄に未確定状態を残さない。
- QA要求ごとのID、statement、要求元、source ref・revision、scope、priority、状態、根拠
- source inventoryと取得範囲、owner・ref・revision・scope、currentness (`current` / `stale` / `unknown`)、取得状態・未取得理由
- 未解決QA要求に対応する未決事項ID、影響scope、担当、状態、再開条件。影響scopeは要求scopeを含め、未決事項の状態は既存の`未取得`、`確認待ち`、`未解決`、`要再確認`、`blocked`を使う。
- architecture／planのowner ref・revisionへのリンク
- approval statusと、承認時は対象scope・artifact ref・revision・実際の依頼者回答ref。組織決裁が必要な場合は担当ownerが必要な権限・証拠を別途記録
- 履歴: 新revision、置換するref/revision、変更理由、影響scope、再確認対象

## 状態と承認

要求の状態（提案、確認待ち、合意済み、対象外、要再確認、置換）とartifactの保存状態を混ぜません。通常内容の`合意済み`は、実際の依頼者による明示回答を対象scopeとartifact ref・revisionに結び付けて記録した場合に使います。回答者の本人性や組織上の決裁権限をこの記録・validatorが認証したとは扱いません。組織決裁、リスク受容、外部操作許可が必要なら、そのownerの承認契約を別に満たします。revisionや適用範囲が変われば旧回答を再利用しません。

承認欄では`承認済み`、`未承認`、`失効`、`不要`、`未設定`、`未取得`、`unknown`を区別します。承認済みを示す場合は、対象scope・artifact ref・revision、依頼者、実際の回答refを記録します。`role`と`expiry_condition`は組織決裁等で必要な場合に保持しますが、通常内容承認では必須にしません。静的validatorは記録値の形式・対応関係を確認するだけで、回答者の本人性・権限・証拠真正性を認証しません。認証済み決裁が必要な場合は担当ownerの手続を別に確認します。

合意済み／対象外にする要求は、owner・ref・revision・scopeがsource inventoryと一致し、そのsourceがcurrent・取得済みであることを確認します。stale／unknown／未取得sourceを使う要求は提案・要再確認・未解決またはblockedに保ちます。未解決要求・不完全なsource inventoryがあるartifactは、要求全体を確定済みとして閉じません。特に、承認対象scope内に状態`未解決`のQA要求を残したartifactは承認済みにしません。未決事項の担当・scope・状態・再開条件を記録しても、この承認条件は満たされません。部分範囲はcurrentとして維持できます。

## 下流handoff

handoffにはowner、artifact ref、revision、scope、要求ID、currentness、承認状態、関連するsource refsを含めます。下流ownerはこのrefを読み直してcurrentnessを判断します。本文の転記を正本参照の代わりにしません。

## 保存正本（JSON packet v1）と検証入口

機械処理を必要とする場合は`schema: test-requirements-analysis-v1`のcanonical JSON packetを使います。人間向け要求整理では`assets/output-template.md`のMarkdownを正本として保存できます。後続の機械処理用snapshotは実際の利用目的と利用時点を正本refへ結び付け、別の正本として探索・更新しません。`assets/packet-example.json`は形の例で、保存済み証拠ではありません。

| packetフィールド                                                                                                                                       | 対応するMarkdown表・内容                                                                                                                      |
| ------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------- |
| `owner`、`artifact_ref`、`revision`、`scope`、`status`、`target_period`                                                                                | 成果物メタデータ                                                                                                                              |
| `purpose`（`qa_purpose`、`quality_goals`、`in_scope`、`out_of_scope`、`success_conditions`、`basis`）                                                  | QA目的・成功条件（対象・対象外は`in_scope`と`out_of_scope`へ分ける）                                                                          |
| `sources[]`（`owner`、`scope`、`artifact_ref`、`revision`、`content_hash`、`acquisition`、`unacquired_reason`）                                        | 情報源・取得範囲。currentnessは保存せず、`impact`で現在のsourceと照合して導出する                                                             |
| `requirements[]`（`requirement_id`、`statement`、`requester`、`source_ref`、`source_revision`、`scope`、`priority`、`state`、`basis`、`open_item_id`） | QA要求                                                                                                                                        |
| `open_items[]`（`item_id`、`requirement_id`、`impact_scope`、`owner`、`state`、`resume_condition`）                                                    | 未決事項                                                                                                                                      |
| `approval`（`state`、`not_required_reason`、`record`）                                                                                                 | 確認・承認。`record`は`scope`、`artifact_ref`、`revision`、`approver`、`evidence_ref`を必須とし、`role`と`expiry_condition`は必要な場合に記録 |
| `downstream[]`（`owner`、`artifact_ref`、`revision`、`scope`、`requirement_ids`）                                                                      | 下流handoff。currentnessと承認は導出し、保存しない                                                                                            |
| `history[]`（`revision`、`replaces_ref`、`replaces_revision`、`change_reason`、`impact_scope`、`rechecks`）                                            | 履歴                                                                                                                                          |

### 保存と読戻し

- JSONを保存する場合、本文は`ensure_ascii=false`、キー昇順、区切り`,`と`:`のcanonical JSON（UTF-8）とします。`content_hash`はその保存バイト列のSHA-256です。
- 未知のキー、重複キー、NUL文字、非有限数、16MiBを超える入力は拒否します（fail-closed）。
- packetの`revision`は1以上の意味上の整数で、保存先のprovider revisionとは別です。通常readbackはowner・scope・artifact_ref・保存本文の`content_hash`を確認し、保存用`expected_revision`は受け取りません。

### 検証入口（`scripts/qa_requirement_runtime.py`）

入力・出力はJSON stdin / JSON stdoutです。外部通信、ファイル書込み、他Skillのimportは行いません。出力は入力に対して決定論的です。

| operation           | 入力                                                                                           | 主な戻り値                                                                                                                                                                                   |
| ------------------- | ---------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `validate`          | `artifact`                                                                                     | `status`: `valid` / `blocked`、`issues`                                                                                                                                                      |
| `validate_readback` | `candidate_artifact`、`readback`（owner、scope、artifact_ref、content_hash）                   | 一致時 `status: readback_matches`、`storage_content_sha256`、`readback_authenticity: not_established_by_this_validator`                                                                      |
| `impact`            | `artifact`、`current_source_refs`（owner、scope、artifact_ref、revision、content_hash の配列） | `status`: `current` / `stale` / `unknown`、currentness結果、`requirement_semantic_fingerprints`                                                                                              |
| `completion_check`  | `artifact`、`current_source_refs`（省略可、省略時は未確認としてincomplete）                    | `complete`（bool）、`status`: `complete` / `incomplete` / `blocked`、`issues`、`requirement_semantic_fingerprints`、承認済みのとき`approval_authenticity: not_established_by_this_validator` |

- `impact`は、packetの`sources`と`current_source_refs`を`owner`、`scope`、`artifact_ref`で同一identityとして比較します。revisionまたはcontent_hashが違えば`stale`、現在側になければ、または未取得ならば`unknown`です。`stale`/`unknown`のsourceに依存するQA要求だけを`impacted_requirement_ids`へ列挙します。packetのsourceに含まれない現在sourceの変更は無関係として扱います。`current_source_refs`が欠落・空・型不正・identity重複のときは`unknown`です。
- 両operationは、担当ownerがpacketのscope・期間・目的・各要求・対応する未決事項から計算した`requirement_semantic_fingerprints[]`を返します。各行は`requirement_id`とSHA-256の`semantic_fingerprint`です。fingerprintは表示上の連続空白だけを正規化し、意味を持つ値・配列順・未決状態を含みます。source revisionや保存byte hashを意味指紋へ混ぜません。方式設計へ渡すsource行には、その行の`local_id`に対応するfingerprintを転記します。同じartifactを複数要求から参照する場合、方式設計のcurrent refは1行にまとめ、最新の`requirement_semantic_fingerprints`を添えます。
- `completion_check`は、必須項目と検証の後、次をすべて満たす場合だけ`complete: true`にします。
  - `status`が`草案`または`承認済み`で、承認状態が`承認済み`のときはartifactの`status`も`承認済み`である。
  - すべてのQA要求が`合意済み`または根拠付きの`対象外`で、未決事項がない。
  - 目的欄に未確定値の表記（unknown、未取得、未設定、未確定、未確認、取得不能、stale、blocked、expired、失効）が残っていない。
  - すべてのsourceが取得済みで、`current_source_refs`に対し`current`である。
  - 承認状態が`不要`（理由あり）、または`承認済み`で、`record`の`scope`、`artifact_ref`、`revision`がpacketと完全一致し、`approver`と`evidence_ref`が具体的である。`role`や`expiry_condition`の記載だけで組織権限・回答者本人性を確立しない。

### 承認と認証の境界

- このvalidatorが確認するのは、呼出し側が渡した承認recordとpacketの束縛、readback hash、記録の整合だけです。承認主体の認証、承認証拠の真正性、source ownerからの取得の真正性は確認しません。結果の`approval_authenticity`と`readback_authenticity`は`not_established_by_this_validator`です。
- 通常保存のためproviderや保存承認を要求しません。組織決裁・認証済み操作権限が必要な場面は別の正本・手順に従います。
- Agentが推測した「承認済み」という記述は承認証拠になりません。実際の依頼者回答refと対象scope・artifact identityがない承認recordは不可です。
- owner_verifiersには登録済みです。保存済みJSONを検証する場合に利用し、通常Markdownの編集・保存だけには要求しません。
- 対象外や例外承認の要否は、このvalidatorでは判定しません。要否の判断は`references/guidance.md`の品質ゲートに従います。
