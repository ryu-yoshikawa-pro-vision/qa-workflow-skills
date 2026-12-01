# 情報源・機能階層・変更の判断

許可された案件rootとsource境界だけを調べます。Issue、仕様、設計、実装、既存テスト、PR差分についてrevision、scope、pagination、拒否、解析不能範囲を保持します。情報源の取得完全性と製品機能の発見完全性を混同しません。

製品→領域→機能→sub-functionのうち必要な階層を持ち、UI、API、batch、認可、data処理、外部連携を含めます。複数の実装要素が一機能を構成できます。path移動や名称変更ではsemantic identityを維持します。split、merge、retireは既存IDとfrom/to履歴を保ちます。

差分は実証拠に基づいて`impact`、`no_impact`、`out_of_scope`、`unclassified`、`unresolved`へ分類します。正式な無影響・対象外への分類には人間の意味判断とその根拠を記録します。実装の観測事実を仕様期待へ昇格しません。承認refは根拠の参照であり、本人性や組織認可の証明ではありません。

## Git情報源

- `git_source_inventory.py`へ許可された同一checkout rootを指定し、full commit SHAでtreeと変更pathを取得します。初回にbaseがない場合はtreeだけを確認し、変更差分を取得済みとしません。
- `reconcile_git_coverage.py`で全Git変更pathと台帳のDIFをsource ID・旧/新revisionごとに照合します。renameはbefore/after pathを保持します。path網羅を機能・hunk・Issue・仕様の網羅とみなしません。
- 各sourceのHEADを独立して確認します。PR更新・rebaseではbase→headとprevious-head→headの差分基準を分けます。merge/releaseでは各sourceの保存済みrevisionから今回のcommitまでを確認します。
- gitlink/submodule内の内容は未取得として扱い、子sourceを取得・検証するまでcompleteにしません。Git以外のsourceが未接続、未取得、pagination未完了ならpartial/unavailableを維持します。
- 保存直前のGit lockやCASは要求しません。分析で使用したfull SHAと実tree/diff証拠を記録し、下流が利用する前に現在sourceとの一致を再検証します。

## 継続分析と保存

前回snapshotと現在のsource revisionを比較し、保存済みDIFの旧revision、分類、根拠を上書きしません。再分類・統合は新DIF ID、`supersedes_id(s)`、独立根拠、理由、正式判断の参照を追加し、旧行を残します。今回の変更impact指標には今回有効なDIFだけを集計し、履歴は別に保持します。

複数repositoryではsource ID別にroot、HEAD、baseを確認します。`snapshot.source_revision`は主イベントrevision、`sources[].revision`はrepository別HEADです。同じSHAだけでrepository identityを決めません。`event_basis.primary_source_id`が必要な場合は明示します。

成果物依頼は既存JSON正本を更新します。初回作成は許可されたQA root内の`features/feature-registry.json`を標準pathとし、既存root・固定名・命名規則があれば優先します。更新前は実ファイルと候補を比較してID・履歴・source refを確認し、通常ファイルとして保存します。保存後は実JSONを再読込し、構造、stable ID、履歴、source revision、hash、現在性を検証します。前回ファイルを失った後に置換前検証まで済んだと主張しません。

同一分析を再実行する場合は同一入力と既存正本を再利用し、意味・source revisionに変更がなければ不要な書換えをしません。保存結果不明では実際の対象を読んでから続行し、盲目的に再試行しません。旧版が必要な実装・実行・過去検証だけ、既存履歴または必要な保存版を保持します。
