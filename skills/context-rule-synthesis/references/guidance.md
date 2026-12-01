# Context Rule Synthesis ガイダンス

## 1. 検索と入力負荷

1. 実行環境から渡された指定rootと許可範囲に対して、過去batch/candidate/runと既存ownerの検索入口から軽量投影を集めます。project/kindごとのrootを探索・選択・切替せず、root binding・owner/share・権限をAI入力から変更しません。
2. `context_artifacts.py`のprojectionまたはowner固有list/read helperでref/revision/hash、scope、短い主張/観察、属性、状態、鮮度、必要な根拠refだけを確認します。本文全件をAIへ渡しません。
3. 同義概念・表現ゆれ・関連操作・scope外発見も意味的に確認し、タグ不一致だけで除外しません。本文選択後に必要な範囲だけを実行環境が提供する読取入口から読み、保存revision/hash/Authorityを照合します。
4. QA Knowledgeの`read_root_entries`/`scan_knowledge_root`/lookup/currentness等は既存契約を使います。formal applicabilityを弱めません。中央index、embedding store、別DBは追加しません。
5. list/readが取得不能な対象はsnapshotの`unverifiable_sources`へ理由付きで残し、空集合と区別します。絞込みに必要な属性が得られない場合は追加読取または未確認にします。

## 2. identityとsnapshot

`operation_input`は操作種別、artifact ref/content hash/effective Authority fingerprintを対応付けた`input_sources[]`、取得可能性・認可/安全条件・未解決論点の合否必須性など再評価理由に関係する開始時条件を保持します。requested scope、analysis aspect、調査条件、environment/versionはrunの`requested_scope`へ一度だけ保存し、identity helperが`operation_input`と併せてhashします。秘密token、毎回変わる時刻、無関係なHEAD進行を含めません。追加取得・handoffで得た根拠はsnapshotを更新しても開始時operation identityを変えません。

snapshotは直接参照したSPEC/DEC/ASM/Knowledge/回答/調査・実装証拠ごとのref/revision/hash/authority fingerprintと検索条件を保持します。completeは列挙・検索・確認手順が完了した意味で、未知の根拠が絶対に存在しないという保証ではありません。過去revisionをreadbackできない場合、現在本文で当時の完了を代用しません。

## 3. 根拠と仮説

- `identity_key`はdomain、operation axis、rule kind、target scope kind、governing conditions、assertion polarity、normalized assertionで構成します。主張文の言い換えや検索tagだけで同一性を変えず、意味条件・極性が違う候補は分けます。
- 同じcomponent、同じdocument、同じ観察の再取得は独立性を増やしません。訂正前後は歴史として残しても別個の独立根拠ではありません。
- 1候補は1独立仮説です。管理者権限と復元不能性など競合説明は候補を分けて`competing_hypothesis`/`alternative`で関係付けます。
- evidence evaluationの正式値は`supports|counterexample|indeterminate|out_of_scope`です。`unobserved_ranges`は第五の非観察状態です。反例原因は`scope_difference|impl_bug_candidate|spec_change|observation_condition|hypothesis_error|unclassified`から選びます。
- `governing_conditions`と`applicability.cross_cutting_attributes`の構造を整合させます。意味的に属性が法則を限定するかはAIが確認し、固定辞書/スコアに委ねません。
- 同じsignalを別候補で別評価に使えます。source batchへ候補評価を書き戻しません。

## 4. Authorityと既存ownerのrouting

| 発見                                         | 候補状態・扱い                             | owner                                            |
| -------------------------------------------- | ------------------------------------------ | ------------------------------------------------ |
| 有効SPEC/DECが全範囲を裏付け、実装一致       | resolved、SPEC/DEC、conforms               | spec-analysis                                    |
| 有効SPEC/DECが全範囲を裏付け、実装未確認     | resolved、unverified                       | spec-analysis、必要な実装確認Skill               |
| 有効SPEC/DECと既存FAIL/Findingが不一致を確認 | resolved、confirmed_mismatch               | defect-management。仕様質問へ戻さない            |
| コード推論のみで不一致を疑う                 | resolvedのAuthorityは維持、実装unverified  | 対象調査Skillまたはexploratory-testing           |
| Authorityが一部だけ裏付ける                  | investigating/partial、または安全にsplit   | spec-analysisと残範囲調査                        |
| 承認済みASM/Project Contextによる暫定解決    | resolved、正式SPECと区別                   | project-context/spec-analysis                    |
| 実装・探索観察だけ、正式仕様なし             | investigating/INFERENCE                    | 追加調査→spec-analysis UNKNOWN→question-analysis |
| 実装共通構造・画面構造                       | INSPECTIONとして記録、仕様へ昇格しない     | test-target-inspection/ui-target-analysis        |
| 有効仕様競合、scope/例外/合否根拠が不明      | investigating、UNKNOWN/Qの正規参照         | spec-analysis→question-analysis                  |
| 仕様UNKNOWNでない任意確認                    | investigating/deferred、`unknown_ref=null` | question-analysis                                |
| リスク、環境、手順、再利用可能な観察         | 未検証FindingをKNOWLEDGE化しない           | test-analysis/qa-knowledge/project-context       |

仕様UNKNOWNは既存`question_ids.py`の検証を経た正規UNKNOWNだけを参照します。candidate IDをUNKNOWNへ偽装しません。既存質問/回答を使う前に質問artifact、scope、revision、承認状態、現行Authorityを照合します。回答受領だけでは解決しません。

質問・Knowledge・欠陥候補の通常のローカル保存は、各担当ownerの既存契約に従います。既存正本、同一identity・意味上の重複、必要な根拠を確認し、許可rootへ通常の成果物として保存してreadbackします。通常保存にnative CAS、並行作成の一意性保証、専用保存API、保存専用承認は一律に要求しません。正式仕様・判断・リスク受容の変更には担当ownerの意味上の承認を適用します。外部Issue作成や共有資源の更新には、対象操作に必要な認可、重複防止、競合回避、実結果確認を適用します。結果が確認できず安全な再実行もできない場合は、その外部操作だけを`blocked_unverifiable`とし、独立した調査・分析・通常保存を継続します。`question_ids.py`は同一質問artifact内の採番であり、別artifact間のsemantic uniquenessを保証しません。外部defectの重複確認も、並行した外部作成の一意性を証明しません。

## 5. State、freshness、merge/split

candidateは7状態`uninvestigated|investigating|resolved|rejected|deferred|superseded|blocked`を持ち、鮮度・scan completenessは別軸です。resolvedへは必要範囲の有効なowner readbackが必要です。rejectedはowner根拠とauthority basis、supersededは保存済みの現行後継candidate・根拠保持・後継関係のreadbackが必要です。merge/splitは各candidateのidentity・適用範囲・根拠を更新前に確認し、成果物を個別に保存/readbackします。必要な後継が読めない場合や後継循環がある場合は完了にしません。blocked/deferred/resolved/rejectedから条件変化・一時障害解消・合否必須化により安全に再開します。

currentnessは直接参照ref/revision/content hash/effective authority fingerprint/環境・build・権限・Entity条件を比較します。source本文不変でもAuthority失効/置換、情報取得可能化、新規反例/独立支持、過去回答scope・承認変化は再評価理由です。未評価反例を質問省略・PASS/FAILへ使いません。

mergeでは継承先を先に通常保存/readbackし、更新前に読んだ継承元のidentity・根拠・適用範囲と、後継の有効性・根拠保持・関係循環を確認します。各candidateを個別に更新し、更新後の関係先も実readbackします。競合や部分保存があれば元candidateと残作業を明確に保持し、完了扱いしません。splitでは各根拠・resolution/回答を各target scopeへ再評価し、履歴はrelated refsで追跡します。通常保存にexpected revision/CASや全revision履歴は要求しません。

## 6. Run、候補更新、副作用順序

開始時に`workflow_ref`、`operation_input`、要求scope、調査条件、Authority、開始時に実際に読んだsourceのref/revision/hashを固定します。新しいContext Rule Synthesis requestを登録するときは、ローカルのcandidate・signal batchを指定rootからreadbackし、root、kind、identity、revision、content hashを照合します。開始時inputは後から書き換えません。

必要な既存candidateを取得し、更新前にidentity、変更理由、根拠、関係を確認します。candidateはidentityに対応する通常JSONを更新し、更新後の実ファイルをreadbackします。runには実candidate refs、今回の根拠・結果、残作業、handoffを記録します。開始時candidateを同じrunで更新した場合、開始時readbackの記録と更新後のcurrent readbackを区別し、更新後candidateの`last_synthesis_run_ref`が当該runを示すことを確認します。開始時candidateの旧物理revisionが置換後に読めないことだけで完了を拒否しません。開始時readback自体が欠ける場合、無関係な後続更新を当該runの成果と確認できない場合、または更新後内容をreadbackできない場合は該当scopeを未完了にします。

中断・再開では元の要求と開始時inputを維持し、現行candidate/runの実内容から完了済み更新と残作業を照合します。candidate更新後run保存前に中断したときは、現在のcandidateのidentity、根拠、run参照を確認し、確認できる更新だけを再利用します。複数candidateの一部更新や未解決handoffは部分状態として保持します。過去runの完了記録とcandidateの現在の採用可否は別に判断し、後続workflowの更新で過去の完了を書き換えません。

通常のローカル保存に`operation_id`、expected revision、予定payload、write metadata、receipt、CAS、一括更新を要求しません。質問・外部課題・他owner成果物などの副作用前には、既存handoff形式でsemantic handoff key、対象scope、intent、reason、pendingを記録します。外部副作用後に保存が中断したらowner側をreadして同一意図の反映を確認します。既存結果を確認できず、重複操作が有害で冪等性も確保できない場合は再実行せず、認可・結果確認ができるまで該当handoffを未完了にします。Skillはhost、保存方式、branch、認証方式を選択しません。

## 7. 機密情報

raw credentials、個人情報、ユーザー回答全文、最小限のQAに不要なlocator、Git commit metadata内の秘密を記録しません。秘密を含むraw値のhashだけを保存して安全と扱いません。regex検査は全PII保証ではありません。曖昧な箇所は省き、取得確認や人の判断を依頼します。
