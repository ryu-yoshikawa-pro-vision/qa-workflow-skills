# Project Contextの整理・更新

Project Contextは案件固有のQA意味情報を持つMarkdown文書です。通常のQA依頼では、必要な資料を直接参照し、このSkillやContext文書の作成を前提にしません。

## 情報の確認

- 指定されたrefと許可された作業範囲を使います。重複候補や読取不能を「不存在」と扱わず、曖昧な正本の上書きだけを止めます。
- 依頼に必要な目的、仕様Authority、用語、環境条件、テスト範囲、既存決定だけを確認します。全Sectionを毎回読む必要はありません。
- 現行のSPEC、適用範囲が合うDEC、明示承認済みASMを優先します。適用範囲外、失効、競合、根拠不明は解決済みとせず、該当ownerへ引き継ぎます。
- secret値、個人情報、推測したrevisionや承認を本文へ記録しません。

## 作成・更新

- 新規文書の標準配置はQA root内の`context/PROJECT_CONTEXT.md`です。通常のQA成果物はQA root直下のSkill別既定pathを使います。Project Contextの作成や登録が未完でも通常作業を続けます。
- 利用者が指定したroot、形式、命名、履歴、運用規則を優先します。指定がなく保存が必要な場合は、書込み許可のある作業rootの`qa/`を使います。読取許可だけのrepoや外部情報源を保存先にしません。
- 既存文書は同じpathとIDで更新します。既存内容を統合・移動・改名せず、変更前の差分を見て必要な箇所だけ修正します。意味変更に承認が必要な場合は草案を保存し、正式反映を保留します。
- 保存後は実ファイルを読み、Markdown構造、更新したstable key、DEC/ASM履歴、参照、内容の現在性を確認します。通常の保存にCAS、provider選定、独立認証callback、全履歴保存は求めません。
- 中断時に再開情報が既存成果物から復元できる場合は重複記録しません。再開情報がなければ、元依頼、完了済み、未解決、再開先だけを通常Markdown/JSONへ保存します。

## SectionとID

- Sections 1〜11、15は案件の意味情報・環境・QA条件です。確認済みの事実だけを記録します。
- Sections 12/13はDEC/ASMの正本である場合のみ更新します。stable IDの割当と履歴検証には`project_context_ids.py`を使い、既存IDを再利用・削除しません。
- Section 14/16は既存参照・stable keyの読取互換を保ちます。旧`qa.workflow_state_root`と`qa.reservation_root`を新規設定として要求しません。未設定rootは呼出し元の明示値またはPlan所定のQA rootから解決します。
- 文章の更新ではDEC/ASM表やstable keyを再生成せず、Section 16の空欄は未設定として扱います。
