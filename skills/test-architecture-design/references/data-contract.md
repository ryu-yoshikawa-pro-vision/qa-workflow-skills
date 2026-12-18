# テストアーキテクチャartifact契約

## Identity・依存

ownerは`test-architecture-design`です。成果物は指定された正本のrefとscopeを持ち、各入力はowner/source ref・revision・scope・currentness・取得状態とともに記録します。必要な承認状態と承認証拠refも保持し、承認済みsourceの承認証拠refと承認済みassignmentの依頼者／承認者・回答refに未設定・未確定・unknown等のplaceholderを認めません。現行の通常内容承認はroleを必須にせず、本人性・組織権限を主張しません。別途正式決裁が必要な場合は、そのownerの権限契約を確認します。`ARCH-001`等のassignment IDはartifact系列内のstable IDであり、global ID registryやcounterを作りません。

## Assignment

各割当は少なくとも次を持ちます。

- assignment ID、対象refと対象種別、QA requirement ref
- level、type、方式、検証分担、method責任
- environment、data、runner／tool、manual／automated、観測／測定方法
- 根拠ref・revision、選択根拠（明示指定／承認architecture／QA専門判断／既定値／未解決）
- constraint、readiness、owner、状態、影響する下流ref

同じtargetに複数levelを割り当てられます。重複判定はartifact ref・scope内の同じtarget／level／type／responsibilityに限定します。

QA requirement refは`<artifact_ref>#<local_id>@<revision>`で固定し、利用できるsource inventory／fixtureでlocal ID、owner、scope、revisionを照合します。単独のlocal IDだけでcurrentnessを推定しません。要求artifactがstale・unknown・未取得・未承認なら、architecture assignmentを確定せずblocked／未確定にします。

同じQA要求artifactの複数要求を参照するときは、`sources[]` に要求ごとの `local_id` を持つ別行を置けます。owner・scope・artifact_ref が同一の行は、すべて異なる要求refで、版・保存本文hash・取得状態・承認状態と証拠refが同一でなければなりません。同一要求の重複、版の混在、QA要求以外の重複は不可です。

`current_source_refs` は owner・scope・artifact_ref に対し引き続き1行です。複数要求の意味指紋は、QA要求ownerの出力 `requirement_semantic_fingerprints`（`requirement_id`・`semantic_fingerprint` の配列）をこの1行に添え、sourceの `local_id` と照合します。重複IDと単一の `semantic_fingerprint` との併用は不可です。従来の単一指紋は、参照される要求が1件のときのみ照合に使えます。必要な要求の指紋がない場合は、そのsourceを `unknown` にします。意味指紋を提供しない場合の完全な版・保存本文hashの照合は変更しません。主要求以外に同一QA要求artifactの別要求を承認根拠に含める場合、承認projectionにはその `local_id` も必要です。

依存sourceがstale・unknown・未取得の場合は、そのsourceに依存する割当だけを未確定にします。同じtargetでも独立したcurrent sourceに基づく割当は保持し、targetごとに既定値・承認済み割当・明示指定との整合を検証します。未確定の依存割当を含むartifactは承認済みとして確定しません。

## 状態・承認・currentness

割当／artifactの状態（草案、承認済み、要再確認、blocked、置換）を、実行stateと混ぜません。承認は実際の回答・決定、対象assignment、適用scopeとその判断内容を結びます。別assignmentや表示だけの変更で無関係な承認を失効させません。承認対象の意味・scope・根拠が変わった場合は、その範囲だけ再判断します。source ref／revisionを再取得できなければ`unknown`、一致しなければ`stale`です。

`test-analysis`の既定levelから別levelを選んだことだけでは承認を要求しません。正式な承認済みarchitecture・scope変更・組織決裁・リスク受容が必要な変更では、対象に必要な承認を確認します。方式・根拠の意味変更がある場合、その割当に依存するProduct Risk／TR／TCN／CI／TCだけを再確認へ戻します。無関係なcurrent成果物を失効させません。

## 保存とhandoff

人間向け設計・編集は通常Markdownで保存します。機械処理が必要な場合は`test-architecture-v2` JSONを正本として保存し、通常のfilesystem write後にcurrent fileを読み戻して構造・fingerprintを確認します。保存承認・CAS・provider revision・全revision履歴は要求しません。承認内容と保存結果を別に扱います。

handoffはowner／artifact ref／revision／scope、assignment IDs、承認とsource refs、再評価対象、保持するcurrent成果物、blocked理由・resume ownerを含みます。

## 正本形式

機械検証・下流集計が必要な成果物は現行`test-architecture-v2` JSONを正本にします。人間向け設計だけの依頼では通常Markdownを正本にし、JSON固有の検証を要求しません。後続で機械処理が必要になった時だけ、Markdownの正本ref・利用時点を機械入力snapshotへ対応付けます。snapshotは実行／報告成果物に保存し、正本候補として探索・更新しません。現行schemaに適合しない旧機械成果物は自動読込・変換せず、必要な現行成果物だけを元資料と有効な判断・証跡から再作成します。旧ファイルと過去の正式判断は無断で削除・上書きしません。

- JSON本文は`json.dumps(sort_keys=True, separators=(",", ":"), ensure_ascii=False)`相当のUTF-8 canonical JSONです。保存本文のexact bytesのSHA-256を読み戻しhashとして照合します。
- `content_fingerprint`は、`content_fingerprint`自身を除いたJSON本文のcanonical SHA-256です。これは内容識別であり、承認証拠や保存条件ではありません。
- v2 readbackはartifact identityと保存本文のcontent hashを照合します。provider revisionを新設せず、`expected_revision`を条件やreadback必須項目にしません。

### packet の構造

| packetの項目                                                      | 対応するMarkdown表                       | 内容                                                                                                                                                                                                                                                                                                                                                                                             |
| ----------------------------------------------------------------- | ---------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `schema`・`owner`・`artifact_ref`・`scope`・`content_fingerprint` | 成果物メタデータ                         | `schema`は`test-architecture-v2`、`owner`は`test-architecture-design`。状態は保存しません（完了判定の結果から導く）。                                                                                                                                                                                                                                                                            |
| `sources[]`                                                       | 入力source・依存                         | `source_id`（`SRC-###`）、`role`（`qa_requirement`／`test_analysis`／`formal_design`／`other`）、owner・scope・artifact_ref・revision・content_hash、任意のowner提供`semantic_fingerprint`、`acquisition`（取得済／部分取得／未取得／取得不能／0件確認済み／不明）、`approval_state`、`approval_evidence_ref`、`local_id`（`qa_requirement`のみ必須）。currentnessは保存せず`impact`で導きます。 |
| `requirement_coverage[]`                                          | テストアーキテクチャ割当（要求との対応） | qa_requirement sourceごとに1行。`coverage`は割当済み／未割当／対象外。`assignment_ids`は参照する割当と完全一致させます。                                                                                                                                                                                                                                                                         |
| `assignments[]`                                                   | テストアーキテクチャ割当                 | 現行項目に`selection_reason`（QA専門判断時のみ必須）を含みます。`selection_basis`は明示指定／承認済みarchitecture／QA専門判断／test-analysis既定値／未確定です。QA専門判断の`basis_source_ids`には確認済み実sourceを含めます。                                                                                                                                                                   |
| `level_priority[]`                                                | レベル優先・競合                         | 現行項目に`specialist_levels`と`specialist_reason`を含みます。専門判断集合が空なら理由はnull、選択時は理由を必須とします。                                                                                                                                                                                                                                                                       |
| `constraints[]`                                                   | 非機能・環境制約                         | `constraint_id`（`CON-###`）、対象、測定方式、`threshold_source_id`、環境・データ、`readiness`、残る制約。                                                                                                                                                                                                                                                                                       |
| `open_items[]`                                                    | 未解決・blocked                          | `open_item_id`（`OPEN-###`）、対象ref、担当owner、state（未解決／blocked／解決済み／対象外）、再開条件。                                                                                                                                                                                                                                                                                         |
| `change_impacts[]`                                                | 変更影響・handoff                        | 変更ref・revision、影響scope、再確認するref、保持するref、resume owner、理由。                                                                                                                                                                                                                                                                                                                   |

IDは成果物系列内で安定させ、global registryやcounterを作りません。`assets/packet-example.json`は、既定値の割当と承認済み割当（同一targetの2 level）を含む例です。

### level優先の規則

v2ではtargetごとに、次の順で決めます。

1. `explicit_levels`（明示指定）があれば、それを使います。
2. なければ`approved_levels`（承認済みarchitecture）を使います。
3. どちらもなければ、根拠のある`specialist_levels`（`QA専門判断`）を使います。
4. 上記がなければ`default_levels`（`test-analysis`既定のシステムテスト）を使います。
5. `explicit_levels`と`approved_levels`が両方あり集合が異なる場合は競合です。`decision`は`未確定`、`conflict_resolution`を必須にし、当該targetの割当を確定扱いにしません。

`levels`は決定された集合と一致させ、同じtargetの割当のlevel集合と一致させます。複数levelを残すには、すべてのlevelを割当として保持します。前版で2 level以上あったtargetから1 levelを落とす変更は、`validate`に前版`previous_artifact`を渡すと`level_collapsed`で不可になります。

`specialist_levels`が空なら`specialist_reason`はnullです。選択時は理由を記録し、対応するassignmentの`selection_basis`・`selection_reason`・`basis_source_ids`が専門判断と整合することを検証します。専門判断の根拠IDはJSON化のためだけに作らず、実sourceを指す場合に限ります。通常のMarkdown相談ではsource IDを必須にしません。

### 承認と完了

- 現行承認は実際に承認された割当の意味へ束縛します。`approval_evidence`にはartifact_ref・scope・assignment_idsと、各assignmentの承認対象projection（level・type・method・検証分担・環境・data・選択理由）、QA要求の安定identity、関係sourceのidentity、source ownerが提供する場合の`semantic_fingerprint`、assignmentに関連する制約を記録します。source ownerが意味fingerprintを提供する場合、表示・整形のみの変更では維持し、意味変更で更新します。その指紋はassignmentが参照するsourceの意味範囲を表す必要があります。source artifactが独立した判断を複数含む場合は、利用できる自然なref/IDで必要な部分を限定し、assignmentがartifact全体へ依存すると判断した場合だけ全体を参照します。特別なsource IDはJSON化のために作りません。指紋を提供しない通常Markdown等のsourceでは、承認evidenceにsource revisionとcontent hashを束縛し、同一bytes・同一revisionのときだけ承認を再利用します。どちらか一方にのみ指紋がある場合、または指紋が変わった場合は現在の意味を確認できず、再確認します。source currentnessは`completion_check`に渡された最新`current_source_refs`で確認します。指紋が一致するsourceは意味が保たれる限りrevision/hashの変更だけで承認を失効させず、指紋がないsourceはrevision/hashの変更を再確認へ戻します。現行packetの`content_fingerprint`はworkflow内のartifact identityとして記録し、provider revisionとは主張しません。validatorはsource ownerの真実性や承認者本人性を認証しません。
- 現行形式でない承認証拠は現在の正式採用に使用しません。過去記録を保全し、現在の採用に必要な判断は適用範囲と根拠を再確認します。承認が必要なのは`selection_basis`が承認済みarchitectureの割当、または別途正式決裁・リスク受容が必要な判断です。`test-analysis`既定値との差や明示指定だけを理由に承認を要求しません。
- LLM出力の`承認済み`表記だけでは承認証拠にしません。承認証拠が無い、別artifact、別scope、別割当または意味の異なる対象向けの場合は`complete: false`です。
- 未承認案（`disposition: 未承認案`）は確定割当に含めず、`unapproved_assignment_ids`として分離します。未解決（`未確定`の目標、`blocked`の割当、未解決のopen item、未割当の要求、準備未完了の確定割当）は完了を阻みます。
- 完了の単位は、packetのscopeに属する各qa_requirement sourceです。`coverage: 割当済み`の要求は、その要求を参照する割当のうち`disposition: 確定`が少なくとも1件なければ完了しません（`requirement_unconfirmed`、subjectは要求ref）。`coverage`の表示だけでは確定とみなしません。未承認案・blocked・対象外の割当だけの要求も同じく完了しません。
- `decision`が`明示指定`・`承認済みarchitecture`・`test-analysis既定値`の目標について、決定されたlevel（`levels`）ごとに、同じ目標の確定割当が少なくとも1件必要です。未承認案だけのlevelは完了しません（`level_unconfirmed`、subjectは目標ref、messageにlevelと決定根拠）。承認済みlevelの確定割当は、現行の割当単位の承認証拠で別途検査します。依頼者・回答refはNFKC・書式文字除去・空白圧縮・casefoldの後に、未設定・未確定・未承認・承認済み等の状態語（`承認済み`・`approved`を含む）でないことを要求します。通常内容承認のroleは任意です。`validate`は割当のlevelが`levels`と一致することを要求するため、未承認案は必ず決定済みlevelに属します。同じlevelに確定割当が既にある追加案（別のtype・methodの変更案）は完了を止めません。`decision: 未確定`（競合）は既存の`level_unresolved`で止めます。
- 割当はscopeを持ちません。割当のscopeは`qa_requirement_ref`で参照するqa_requirement sourceのscopeに属します。要求の充足・決定済みlevelの充足は現scopeの割当だけで判定し、別scopeの確定割当は現scopeの要求やlevelを満たしません。別scopeのqa_requirementと、要求範囲に含まれない未承認案（同じtargetの別levelを含む）は、このpacketの完了を止めません。`coverage: 対象外`は`exclusion_reason`付きの除外として既存の契約に従います。

### 検証の境界

`validate`・`validate_readback`・`impact`・`completion_check`が確認するのは、packetの構造と内部整合、呼出し側が渡した読み戻し・現在source・承認証拠の束縛だけです。source revisionはsource ownerが管理する入力の版です。通常保存のprovider revisionやCAS契約とは別です。次は確立しません。

- 承認主体の本人性・権限、承認証拠の真正性（`approval_authenticity`は常に`not_established_by_this_validator`）。
- 保存先の真正性・保存操作の権限・承認主体の本人性。
- source ownerからの現在revisionの取得手段。取得できない場合は`unknown`として扱います。

通常の保存方式は指定rootへのfilesystem操作です。内容承認と操作認可は区別し、必要な権限判断をvalidatorの成功で代替しません。

### 操作（`scripts/architecture_runtime.py`、JSON stdin → JSON stdout）

| operation           | 入力                                                                                                                                                                                                 | 主な出力                                                                                                                                                                           |
| ------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `validate`          | `artifact`、任意で`previous_artifact`                                                                                                                                                                | `valid`、`status`（valid）、`content_fingerprint`、`assignment_ids`。構造・必須項目・優先順位・複数level・要求対応・承認区別・下流参照を検査します。                               |
| `validate_readback` | `candidate_artifact`、`readback`（owner・scope・artifact_ref・content_hash）                                                                                                                         | `readback_matches`または`blocked`。保存本文のcontent hash、candidate fingerprint、readbackの対象identity。provider revision・provider認証を主張しません。                          |
| `impact`            | `artifact`、`current_source_refs`（owner・scope・artifact_ref・revision・content_hashの配列。sourceがsemantic fingerprintを持つ場合は同値の`semantic_fingerprint`を含める。欠落・型不正は`unknown`） | `current`／`incomplete`／`unknown`。`stale_source_ids`、`unknown_source_ids`、`unconfirmed_*`、`impacted_assignment_ids`、`retained_assignment_ids`、`reconfirm_refs`。            |
| `completion_check`  | `artifact`、`approval_evidence`、最新`current_source_refs`                                                                                                                                           | `complete`（bool）、`status`（complete／incomplete）、assignment結果、`issues`、`approval_authenticity`。承認対象sourceがcurrentで、参照された意味指紋と一致することを照合します。 |

エラーは`status: blocked`、`valid: false`と安定した`issues[].code`で返します。`completion_check`のエラーは`complete: false`です。入力は16MiB以下、各配列は500行以下、未知のキー・重複キー・NaN・NULは拒否します。scriptは外部通信とファイル書込みをしません。
