---
name: test-case-design
description: 確定済みのTest Conditionや観点を、前提・データ・具体的な操作手順・観測可能な期待結果が揃った個別の手動/自動test caseへ変換・修正するときに使用する。「確認する」だけの曖昧な記載を、実行操作と観測結果が分かるcaseに具体化する依頼も担当する。入力のTest Conditionと観点が定まり、実行可能なcase内容を作ります。仕様からQA工程・観点・条件を選ぶことやCoverage Criteria設計は担当Skillへ渡す。
---

# 詳細テストケース設計

## 実行契約

1. 実行前に`references/guidance.md`を読み、ケース粒度、独立性、期待結果の根拠、統合 / 分離、停止条件、品質ゲートに従います。
2. 出力するすべてのケースは単体で、開始者 / 開始状態、準備対象、操作、入力 / 選択、合格条件を判断できる具体度にします。
3. 完成済みケースの各期待結果は、current Machine Entityとして解決できる現在有効な仕様根拠へ追跡します。Authority refが空、unknown、staleの場合は完成扱いしません。formal expected-result candidateを利用する場合はcandidate ref、Authority、観測方法、副作用、candidate revisionを保持します。未承認`INFERENCE`、プロダクトリスク、実装、既存テスト、一般慣習だけで期待結果の根拠を確定しません。
4. 多段手順では、次操作の成立条件またはPASS / FAIL判定に必要な中間結果を該当手順番号と対応付けます。
5. 別ケースの独立性や再実行性へ影響する場合だけ、事後状態 / 後処理を明示します。
6. 必要なユーザー・データ・状態・環境は原則準備可能として設計しますが、既知の準備不能条件はケース化しません。
7. 既定出力形式が必要な場合は`assets/output-template.md`を使用します。
8. 他Skillを参照するときは正規Skill名を使用します。
9. 最終出力前に、実際に利用した入力が本Skillの入力契約を満たし、停止条件に該当する未解決状態がないか確認します。あわせて、生成した成果物へ本Skill自身の出力契約・品質ゲートを適用して自己検証します。明白かつ局所的で新しい領域固有の判断を必要としない契約違反だけを最大1回修正し、修正後は修正箇所を含めて最終確認します。不足仕様や不明な期待結果の根拠、未解決の仕様根拠を自己検証の名目で創作・補完せず、詳細テストケース完了基準を含む既存契約を正本として扱います。仕様根拠不足、上流判断不足、他Skillの領域固有ロジックが必要な問題は既存の停止条件・ブロック中・ルーティングに従います。最終確認後も本Skill自身の契約違反が残り、既存の停止条件・ブロック中・ルーティングに該当しない場合は2回目の自動修正を行わず、その成果物を契約適合済み・完成済みとして扱わず、現在残る契約上の制約だけを明示します。自己検証の経緯や修正回数は出力しません。
10. currentなテスト対象資料があれば、UI名称・到達方法・具体手順・観測可能性の補助情報として任意に使えます。currentnessは`test-target-inspection`が生きた実対象で確認し、資料上の観測挙動を期待結果の仕様根拠にしません。

## 決定論的runtime dispatch

`case_structure`は、currentなTCN / CIと現在有効な仕様根拠から、独立して実施できるテストケース構造を生成します。ケースID、coverage item、test data requirement、前提・手順・観測・期待結果・根拠をstable IDで追跡し、秘密値を出力へ複製しません。semantic itemが不足するケースは実行可能ケースとしてcompleteにせず、未解決・ブロック中・対象外の扱いを保持します。

`ready`は生成器のstatus・issue配列だけで確定しません。最終runtime evidence gateはcanonical inputとcandidateのMachine Entityを照合し、current CIがケースまたは扱いのどちらか一方へ閉じていること、active caseに手順と期待結果があることを独立確認します。partial rerunでは、同一系列のprevious artifactからruntime freshnessとscopeを検証してcarryしたcase / dispositionだけを閉鎖証拠に加えます。前回ID stateだけではclosureを補いません。

生成器がscope外CIのclosureを確認できず`unresolved`にした場合も、verificationでcarry全体と全current CIの閉鎖が確認できたときだけ、既存`current_structure_state.runtime_results`へclosure違反だけを除いた最終result projectionが返ります。他のblocking issueや手順 / 期待結果不足は残し、`ready`へ昇格しません。最終artifactのMachine Runtime Resultにはこの返却projectionのresult object全体をそのまま使い、statusだけを手で変更しません。そのartifactを同じpartial rerun条件で再verifyし、返却`current_structure_state`を下流workflowへ渡します。

扱いが`重複`の場合、Machine Entityの`covered_by_entity` objectとそのdependencyを保持し、文字列だけへ変換しません。通常出力の「理由 / 根拠」欄には`カバー先: <stable entity ref>`を示します。実体のidentityとfingerprintはMachine Entityを正本とし、文章欄を別の参照元として扱いません。

Machine Runtime Input / Resultは入力・model・generation・implementation fingerprintとupstream Entity fingerprintを持ち、`runtime_status=ok`かつ`result_status=ready`、`freshness_status=current`、`deterministic_generated=true`の結果だけを通常のケース生成へ使います。実行時のPASS / FAILはケース設計の期待結果を置き換えません。

### 最終runtime evidence gate

最終成果物の直前にSkill-local `scripts/runtime_contract.py`の`operation=verify_runtime_evidence`へ、実際に使用したcanonical normalized inputとcandidate成果物全文、固定booleanの`partial_rerun`を渡します。full buildでは`partial_rerun=false`かつ`previous_artifact_markdown=null`、partial rerunではscope外primary Entityの有無にかかわらず`partial_rerun=true`と同一成果物系列の直前artifact全文を渡します。Disposition-onlyのscope外Entityもpreviousから検証するためです。判定やprevious Entity配列を手組みしません。初回verificationで`current_structure_state.runtime_results`がcandidateと異なる場合は、返却されたresult object全体をcandidateへ適用して再verifyし、最終candidateに対する返却`valid=true`の場合だけ完成として返します。`valid=false`は既存の最大1回の局所修正・最終確認契約へ統合し、未解決なら完成扱いしません。

## インターフェース

- **入力**: 対象テスト条件、必要なカバレッジ項目またはカバレッジ項目内包済みの具体テスト条件、期待挙動を判断できる現在有効な仕様根拠。
- **処理**: テスト条件 / カバレッジ項目を、第三者が単独実施してPASS / FAILを判断できる詳細テストケースへ変換し、ケース化しない項目は明示した扱いへ閉じます。
- **出力**: 安定ID、目的、関連テスト条件 / カバレッジ項目 / テスト要求、前提条件、テストデータ、実施手順、具体的期待結果、現在有効な仕様根拠、必要時の事後状態を持つ詳細テストケースを作ります。

## リソース

- 詳細判断基準: `references/guidance.md`
- 既定出力形式: `assets/output-template.md`
