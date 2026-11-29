---
name: project-context
description: Project Contextが通常QA作業に必須かを尋ねるだけの質問や、既存資料の一般説明では使用しない。特定済みのProject Context文書で指定section/fieldをread-only確認する依頼、または案件共通の目的、用語、業務ルール、環境制約、合意済みDEC/ASMを記すContext文書を新規作成・更新するときに使用する。
---

# Project Contextの管理

Project ContextはQA判断に必要な案件固有の意味情報をまとめる任意の文書です。他Skillの開始条件や保存許可の証明には使いません。

## 実行手順

1. 利用者が指定した文書、または現在の許可範囲で確認できる既存正本を使います。許可範囲外のrepoやfilesystemを探索しません。アクセス不能は不存在と扱いません。
2. 依頼に関係する項目だけ読みます。業務目的、正式用語、環境、テスト範囲、合意済みDEC/ASMを推測せず、情報不足が判断へ影響する場合だけ質問します。
3. 新規作成が必要で保存が許可されている場合は、既定の`qa/context/PROJECT_CONTEXT.md`または既に使われているQA root内の既存正本を使います。新しい案件登録・配置承認は求めません。Project Contextがなくても他のQA作業は続けます。
4. 既存文書を更新するときは対象と変更差分を確認し、既存path・Section番号・DEC/ASM ID・履歴を維持します。通常保存にCAS、専用provider、認証callback、全revisionを要求しません。内容の意味変更、正式仕様・リスク受容・組織決裁には必要な人間判断を求めます。
5. DEC/ASMの正本を更新する場合は`scripts/project_context_ids.py`へ採番・履歴検証を委譲します。文章だけの修正でDEC/ASM表を再生成しません。
6. 保存後は実ファイルの構造、stable key、ID履歴、変更した意味と必要参照を確認します。保存先や権限を判断できない場合はその操作だけを止め、読取・分析を継続します。

## リソース

- 既存template: `../qa-workflow/assets/project-context-template.md`
- stable key解析: `../qa-workflow/scripts/artifact_graph.py`
- DEC/ASM履歴: `../qa-workflow/scripts/project_context_ids.py`
- 手順: `references/guidance.md`
- helper契約: `references/data-contract.md`
- helper: `scripts/project_context.py`
