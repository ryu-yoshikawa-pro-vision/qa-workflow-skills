---
name: context-rule-synthesis
description: 複数workflowのsignal・候補・Authority・回答・Knowledgeを横断して法則、反例、差異条件を分析する必要があり、有効な既存Knowledge・合意・batchで足りない場合に補助分析として使用する。通常の複数資料参照や新機能QA開始だけでは起動しない。明示要求・必須分析runにも対応し、利用者の無効指定を尊重する。反例のあるcandidateだけ再評価し、同一観察の再取得を支持根拠に数えない。単一Knowledge参照や単一sourceのsignal抽出・訂正はqa-knowledge・context-signal-auditへ渡す。正式仕様、Product Risk、Test Condition、質問発行自体の決定は担当ownerへ渡す。
---

# Context Rule Synthesis

異なるworkflowで得た観察から再利用可能な仮説と差異条件をまとめ、必要な追加調査・質問・既存ownerへの局所handoffを管理します。候補はAuthorityではありません。候補の未解決自体はworkflow全体を失敗させませんが、必須分析、保存、認可、必要handoffの証明が欠ければscopeは未完了です。

## 起動と保存

未指定時は、複数source/workflowの法則・反例・差異条件の分析がQA判断に必要で、有効な既存成果物で足りない場合だけ補助として起動します。単なる資料参照や新機能QA開始を理由に毎回再分析しません。利用者の明示無効は尊重します。非保存指定では新規永続candidate/runを作らず、許可された一時分析だけを行います。正式保存が必須ならscopeを未完了にします。対象、範囲、必須/補助の明示指定は優先します。

## 実行手順

1. `references/guidance.md`、`references/data-contract.md`、`assets/output-template.md`を読みます。`assets/candidate-example.json`と`assets/run-example-v2.json`は現行の構造例、`assets/run-example.json`は旧v1 JSONの読取fixtureです。
2. 開始時の`workflow_ref`、対象ref/content hash、要求scope・観点・調査条件・環境、現行Authority・取得可否等から`operation_input`を固定し、`workflow_operation_id` / `run_identity`を再計算できる形で保持します。自己更新、後から追加した根拠、時刻、無関係なHEAD/tokenはidentityに混ぜません。
3. 実行環境が渡す指定root内のlistと軽量projectionから必要本文だけを選択取得します。scopeが異なるという理由だけで候補を落としません。機械tag不一致や一覧取得不能は無関係の証明ではありません。
4. snapshotへ検索root・条件・取得完全性・直接参照した全ref/revision/hash・Authority fingerprint・取得不能/除外範囲を記録します。取得不能を空検索と扱いません。
5. sourceの独立性、訂正batch、適用scopeを照合してから、共通則と差異条件、独立仮説、支持/反例/未観察/判定不能/対象外を区別します。反例原因を特定できなければ`unclassified`を保持します。
6. 有効SPEC/DEC/承認済みASM、回答、Knowledge、implementation evidenceと照合し、`references/guidance.md`のrouting表に従います。観察数、候補score、実装推論で有効仕様を上書きしません。
7. 必要な候補を通常のJSONファイルとして指定rootへ保存し、runには実際のcandidate ref、必要な残作業、結果、未完了・handoff refを記録します。全候補payloadや書込receiptをrunへ複製しません。質問・外部課題・他owner成果物などの副作用前には既存handoff形式でintentをpending保存します。
8. candidateはidentityに対応する既存ファイルを確認し、更新前に変更理由・根拠・関係を照合してから、必要な意味変更だけを通常のJSONで保存し、現行ファイルをreadbackします。開始時candidateを同じrunで更新するときも、開始時inputを変更せず、開始時の実readbackと更新後candidateを区別します。更新後candidateはrunのcandidate ref・snapshotと対応させ、`last_synthesis_run_ref`を確認します。更新後の実readbackができない場合や、別runの変更を区別できない場合は完了にしません。統合・分割では関係する現行候補と根拠を読んで参照整合を確認し、個別に更新します。複数ファイルの同時更新や条件付き書込は要求しません。共有更新・外部操作・正式仕様変更は既存ownerの認可・承認・実結果確認を維持します。
9. runの現在内容から要求範囲・snapshot・candidate refs・残作業を読み直して再開します。candidateの実体が同じrefで当該runにより更新されていれば現在内容を確認し、snapshotを今回の出力として同期します。開始時の実readbackが欠けていた場合や、更新を当該runへ帰属できない場合は推測で完了にしません。旧revision履歴や全更新receiptを再構成しません。run完了後のcurrentness/adoptionは、履歴上の完了と分けて最新候補・Authorityから判定します。
10. すべての予定、readback、必要handoff、完全性を確認した後にrunを完了します。0件の場合も今回の検索を証明するrunを保存します。未更新sourceは現在readbackを照合し、開始時candidateは初回request登録時の実readback記録を保持します。同一runで更新したcandidateは、その開始時記録を現行内容で置き換えず、runと対応する更新後candidateの現行readbackを確認します。必須要求は最初のA/B実行前に`context_workflow_state.py build-request-scope`で開始時の全operation input・analysis scope・target batch refsからB要求契約と仮scopeを作り、A/B要求すべてと`context_request_contracts`をqa-workflowの既存stateへ登録します。開始時に未確定なA生成batchは、同一workflow・同一rootのrequired A attemptで保存されref/revision/hashを独立readbackできた後、その正確なsource/target refとしてB contractへ具体化できます。他の要求を実行済みでもstart contractと元`request_scope`を維持して再登録します。既存のsource、operation type、investigation conditions、analysis aspect/scope、environment/version conditionsを変えず、source置換やscope縮小、条件変更、確定済みversionの上書きは拒否します。後続runは各時点のcontract input/target refsをsnapshotに保持し、split runでの部分scopeは最終gateが全要求のsource×scopeとtarget batch coverageを覆う場合だけ完了として扱います。各run保存要求にはそのrunが対応する元`request_scope`を渡し、同一の開始要求を分割するB run groupには安定したrequest identityと各runの開始時input/target snapshotを保持します。
    - B scopeの`normalized_input.context_workflow_state`には呼出し側の`artifact_root`・`workflow_state_root`、元`request_scope(s)`、分割前の元`requested_operation_input`・`requested_scope`を渡します。Bのrun refと必要な現在内容hashは`context_workflow_state.py`からqa-workflowの既存stateへ保存し、stateに同じ成果物rootのbindingを保持します。
    - A scopeも元`request_scope(s)`を保持し、attemptのbatch ref/revision/hashと担当rangeを保存成果物・owner verifier・実readbackへ結びます。同一最終scopeを複数元要求で共有する場合も各request identityをstateに残し、別batch/runや補助実行を要求充足に転用しません。
    - 途中runは候補の実保存前でも`in_progress`として記録でき、再開時は現在の保存済みrunと開始時inputを照合します。仮targetから実refへ具体化した後、qa-workflow最終runtimeには永続stateの対応で裏付けられた実scope集合を`requested_scopes`と`workflow_scopes`へ渡し、独立fieldの`context_workflow_state_root`も指定します。これにより最終runtimeからA/Bの要求・scope・nested state参照が全て欠落しても元要求を検出します。`completion-check-workflow`はA/B開始要求の全件、実scope、owner verifier記録、全current runの完了、snapshot・batch・候補・handoff・開始sourceの必要な現在内容確認をまとめて再確認します。`returned`は返却結果のreadbackを必要としますが、handoff成立を意味しません。通常の許可済みroot保存に専用認証hostは要求しません。必要な共有認可・外部owner証拠が未確認の場合は該当scopeだけを未完了にし、独立して可能な読み取り・分析・owner調査は継続します。

## 判断境界

- SPEC/DEC/Authorityの正本は`spec-analysis`、Product Risk/正式重点は`test-analysis`、質問正本は`question-analysis`、QA knowledge正本は`qa-knowledge`、Finding/外部Issueは`defect-management`が担当します。
- 実装観察のみは`INFERENCE`として保持し、正式仕様・PASS/FAILへ昇格しません。未承認回答だけで候補を解決・却下しません。
- 同一観察の再取得、同じcomponent/document由来のsignal、訂正前後のsignalを独立根拠として重複計上しません。
- mergeが安全にできない場合、候補を無理に統合せず独立保持します。分割先へ正式根拠・解決結果を範囲再評価なしに継承しません。
- fixtureの自己申告だけで正式完了としません。許可rootへの通常保存は`context_artifact_store.py`のJSON file operationを使い、要求・identity・source currentness・必要な現在内容を検証します。共有更新・外部操作・正式仕様変更は各ownerの既存認可境界へ渡します。

## リソース

- 検索、推論、Authority、routing、handoff、鮮度: `references/guidance.md`
- batch/candidate/run schema・identity・完了: `references/data-contract.md`
- 候補例: `assets/candidate-example.json`
- 現行run例: `assets/run-example-v2.json`（`assets/run-example.json`は旧v1読取fixture）
- 出力形式: `assets/output-template.md`
- 共通pure contract helper: `scripts/context_artifacts.py`
- 指定rootの通常JSON保存・list/current read: `scripts/context_artifact_store.py`
- qa-workflow stateの試行・run参照: `skills/qa-workflow/scripts/context_workflow_state.py`
- 単一sourceのsignal抽出: `skills/context-signal-audit/SKILL.md`
