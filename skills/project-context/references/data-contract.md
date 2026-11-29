# Project Context helper契約

`python scripts/project_context.py` はUTF-8 JSONを標準入力から読み、JSONを標準出力へ返します。重複JSON key、不正な16節構造、壊れたstable key、DEC/ASM ID履歴の不整合を拒否します。helperはファイルを保存せず、返す候補は呼出し元が許可された通常ファイルへ保存します。

| operation          | 入力                                                        | 結果                                                                 |
| ------------------ | ----------------------------------------------------------- | -------------------------------------------------------------------- |
| `inspect`          | `markdown`, `required_keys[]`                               | `current` / `incomplete` / `blocked`。指定項目と既存ID履歴だけを検証 |
| `prepare-create`   | `project_name`, 任意の`section_updates`                     | 既存templateに確認済みの値を適用したdraft                            |
| `prepare-sections` | `markdown`, `section_updates`                               | Section 1〜11/15の限定更新。DEC/ASMとstable keyは保持                |
| `prepare-update`   | `markdown`, `updates`                                       | 文書に登録済みのstable keyだけを更新                                 |
| `prepare-ids`      | `markdown`, `artifact_mode`, `decisions[]`, `assumptions[]` | 既存ID helperが採番した候補と履歴検証                                |

既存parserはstable keyを表示名や行番号から独立して解決し、`scalar`、`path`、`ordered_text`、`ordered_lines`を正規化します。必須fieldは実際に利用するoperationが限定して指定します。Section 16に未設定のfieldがあるだけで文書全体を無効にしません。

`prepare-update`は既存文書にあるkeyだけを更新します。path値には相対pathを使い、絶対path、drive指定、`..`、URI、home参照を拒否します。Section 12/13の採番と履歴更新では旧IDを維持し、既存文書の表外の文章・他Sectionを残します。

通常保存はCASや認証済みproviderを必要としません。更新前に実際の対象と差分を確認し、曖昧な正本・書込み権限不足・意味変更の承認待ちでは該当操作を保留します。保存後は実ファイルを読み、必要な構造・stable key・ID・参照を検証します。helperへのrefやapproval文字列の入力は権限・承認の証明ではありません。

旧Section 14/16、stable key、DEC/ASM表は読み取り互換を維持します。旧state rootやreservation rootは新規文書の設定条件にしません。過去文書から設定を無断削除・移行しません。
