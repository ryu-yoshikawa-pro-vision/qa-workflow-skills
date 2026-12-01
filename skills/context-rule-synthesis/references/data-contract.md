# context-rule-candidate / context-synthesis-run 契約

candidateはUTF-8 canonical JSON（sort済みkeys、compact separators、`ensure_ascii=false`、`allow_nan=false`、末尾改行なし）、`schema_version="1.0"`、top-level `artifact_ref`です。現行runは同じencodingで`schema_version="2.0"`を使います。run v1 JSONは旧契約で読み取れますが、新規出力には使いません。refは指定root相対の`<kind>/<lowercase SHA-256 identity>.json`です。root bindingは実際の保存・検証条件で扱い、成果物本文・identityに案件IDを含めません。同じ相対refでも異なるroot間で証拠を混ぜません。

## context-rule-candidate

`candidate_identity = SHA256(canonical(identity_key))`です。identity keyは`domain`, `operation_axis`, `rule_kind`, `target_scope_kind`, `governing_conditions`, `assertion_polarity`, `normalized_assertion`です。検索tagはidentityから分離します。

必須fields: `schema_version`, `artifact_ref`, `candidate_identity`, `identity_key`, `rule_statement`, `applicability`, `related_candidate_refs`, `evidence_links`, `unobserved_ranges`, `currentness_dependencies`, `evaluation_status`, `resolution_state`, `resolution_links`, `implementation_conformance_refs`, `question_refs`, `handoff_records`, `rejection_or_deferral_detail`, `investigation_history`。optional fieldは`search_tags`だけです。

- related relation: `competing_hypothesis|alternative|replaced_by|merged_into|split_into`。自己参照不可。比較relationの相互参照は可能です。後継3種のみ循環禁止です。
- evidence link: `signal_ref`または`direct_source_ref`。候補ごとに`supports|counterexample|indeterminate|out_of_scope`で評価し、counterexampleには6分類（`unclassified`を含む）を付けます。未観察は`unobserved_ranges`です。
- currentness: `target_ref`, `dependency_content_hash`, `effective_authority_fingerprint`, `source_revision`, `dependency_freshness=current|changed|unverifiable|deleted`。
- evaluation status: `scan_completeness=complete|partial|failed`, `revalidation_required`, `revalidation_reasons`, `last_synthesis_run_ref`。
- resolution: 7状態`uninvestigated|investigating|resolved|rejected|deferred|superseded|blocked`。`resolution_links`はowner/type/ref/revision/content hash/coverageです。implementation conformanceは`conforms|confirmed_mismatch|unverified`とverified証拠refを区別します。
- question refsは既存UNKNOWNまたはnullの任意確認です。handoff statusは`pending|confirmed_by_readback|returned|blocked_unverifiable`で、確認target ref/revision/hashはreadback済みの場合のみ持ちます。`returned`だけを反映成立とみなしません。`rejected`はauthority basis、`deferred`は判断詳細、`superseded`は後継relationを必須にします。

## context-synthesis-run

`workflow_operation_id = SHA256(canonical({workflow_ref, operation_input, requested_scope}))`、`run_identity = workflow_operation_id`です。`operation_input`は`operation_type`, `input_sources[]`（artifact ref/source revision/content hash/effective Authority fingerprintの対応）, `investigation_conditions`を持ちます。source revisionは開始時readbackのprovenanceとして保持しますが、identityにはartifact ref/content hash/effective Authority fingerprintを使用するため、同じ内容・Authorityのrevision番号だけが変わってもoperation identityは変わりません。要求scope・観点・environment/versionはrunの`requested_scope`に一度だけ保存し、helperは開始時の値からidentityを再計算します。rootやproject identityは含めません。開始後にidentity算出元を変更しません。

必須fields: `schema_version`, `artifact_ref`, `run_identity`, `workflow_ref`, `workflow_operation_id`, `operation_input`, `requested_scope`, `inspected_scope`, `scan_completeness`, `snapshot`, `triage_plan`, `result_summary`。

- snapshotは`snapshot_hash`（self除外）、検索root/scope、条件、直接参照source ref/revision/content hash/authority fingerprint、取得不能一覧、除外範囲を保持します。開始時`operation_input.input_sources[]`は開始時に実際に取得した内容のprovenanceとして固定します。初回の要求登録ではローカルContext sourceを指定rootからreadbackし、そのref/revision/hash/Authorityを照合します。通常の変更されていないinput sourceはsnapshotと開始時inputで一対一に一致し、実行中に追加した根拠は開始時inputと分けてsnapshotへ追加します。開始時candidateを同一runで更新したときだけ、同一refがv2 `candidate_refs[]`に一意に含まれ、snapshotに現行candidateのsourceが一つあり、更新後candidateの`last_synthesis_run_ref`がrun refと一致することを条件に、開始時sourceとの差を許容します。snapshot hashは更新後に再計算します。target batch refは開始時input sourceとsnapshotの同一revision/hashに存在しなければなりません。
- v2の`triage_plan`は`target_batch_refs[]`と`candidate_refs[]`を持ちます。candidate refsは実在する候補ファイルを指し、snapshot sourceと現行readbackのref/revision/hash/root/kindを照合します。開始時candidateの旧revisionが通常置換後に取得不能でも、開始時の実readback記録を更新後の内容で置き換えず、当該runが更新したcurrent candidateの実readbackと`last_synthesis_run_ref`で今回の出力を確認します。開始時の実readbackがなかった場合や、別runによる更新を区別できない場合は完了としません。予定payload、operation id、base revision、related precondition、write receiptをrunへ複製しません。候補の実更新・統合・分割は候補ファイルとその関係refを通常のJSON操作で個別に確認します。旧v1の`planned_candidate_ops`は旧run読取のみに使い、新規v2契約では要求しません。
- `result_summary.status`は`in_progress|completed|completed_zero_changes|blocked_incomplete`です。zero reasonは`no_related_candidates|existing_candidates_sufficient|all_evidence_known|empty_search`です。partial/failed scan、未完了作業、必須handoff未解決は完了できません。
- zero-change runも今回の要求・検索・readbackを証明するrunです。過去workflowのrunは今回の完了証拠になりません。

## 独立readback

helperは`project`でref・現在内容hash・scope・状態・短い抜粋だけのprojectionを返します。候補本文は必要なrefだけを選択取得し、runに全候補payloadを内包しません。通常更新で書込operation idや条件付きrevision gateを要求しません。

readbackは`[{artifact_ref, revision, sha256, content, kind?, root_binding?}, ...]`です。revisionは実際に現在読んだ内容を特定する値として扱い、ファイルに存在しない過去revisionを生成しません。run本体のreadback revisionは`run_readback_revision`として明示し、run自身の本文に含む自己申告値で代用しません。snapshot source、target batch、候補、候補のsignal/direct evidence、resolution link、currentness dependency、質問、verified implementation evidence、confirmed handoffも必要な内容を確認します。未更新sourceは現在内容を照合し、同一runで更新した開始時candidateはrequest開始時の実readback provenanceを保持したうえで、current candidateのrun対応readbackを確認します。context artifactはroot bindingとkindを確認し、異なるrootの同じ相対refを同一成果物として扱いません。v1 runは旧`confirmed_result`等をその当時の契約で読みます。現在採用する候補は現行候補とAuthorityでもう一度評価します。保存された自己申告だけでcompleteにしません。

`context_request`はowner scopeの`normalized_input`に含めます。Bでは`workflow_ref`、開始時`operation_input`、開始時`requested_scope`、`target_batch_refs`を正確にrun本文と一致させます。分割runではqa-workflow stateのrequest recordに開始時要求と各runの実scope対応を保持し、全要求source×scopeがrun集合で覆われるまでmappingをincompleteとします。更新済みcandidateのcurrent readbackは、開始時inputとは別にsnapshotとrunのcandidate refで対応付けます。別sessionの再開は元の要求・開始時inputを保ち、現在のrun/candidate readbackと残作業を照合します。

qa-workflow stateのrun refにある`completion_verified`は、当該runの必要readbackと完了条件をRuntimeが確認した後にrun単位で記録します。要求groupの全source×scopeやtarget batch coverageが未完了でも、個別に検証済みのrunは履歴として保持できますが、request/workflow全体は未完了のままです。後続runが同じcandidateを通常更新して旧物理revisionを置換した場合、検証済みrunの完了履歴はrun ref/revision/content hashで保持し、旧candidate本文を再取得できないことだけで過去完了を取り消しません。最終workflowのowner verifierは同じ保存済みworkflow stateから完了記録を読み、workflow/request/run identity、run revision/hash、root、現在のrun mappingを照合した場合に限り、そのrunの履歴上の検証結果を再利用します。完了記録がないrunは引き続き現行candidateを含む必要なreadbackを検証します。この記録は過去のrun完了を示し、request/workflow完了、candidateの現在採用可否やcurrentnessを証明しません。現在採用は現行candidate・Authority・依存関係で別途確認します。

指定rootへの保存・列挙・現在内容の読取は共通の`scripts/context_artifact_store.py`で行います。通常保存はOS権限と標準filesystem操作で成立し、専用認証hostや全revision履歴は不要です。共有rootや外部owner操作の安全条件は各owner境界で別途満たします。
