# 非E2E testware実装の判断

## 対象と根拠

- 有効な正式TCを使用する場合、TC revision、仕様Authority、期待結果、テスト方式、対象buildを固定する。
- TCなしの場合、明示した自動testwareの対象、採用基準と検証する期待挙動、source revisionを記録し、TC IDを作らない。
- API-only Playwright Testも非E2E。ブラウザpage/locator/操作を含むE2Eは既存E2E Skillの正本へ戻す。
- 方式を無断でブラウザE2Eに置換しない。非機能の測定条件・品質特性・閾値がない場合、適合判定を実装しない。

## 書込みの安全確認

1. 変更対象repo、branch/HEAD、許可path、作業用隔離copy、既存dirty対象、既存コード・helper・fixture・依存設定を保存する。
2. 作業開始時点の各対象pathの内容hashと欠落状態、共通設定・lockfileを含む変更対象集合を固定する。既存利用者変更の上書きは不可。
3. 隔離copyで実装・lint等の非破壊検証を行う。commandのpre/post chain、既存fixtureのside effectを先に検査する。Product SUTと正式仕様には書かない。
4. 共有先へ反映する直前にbranch HEADと対象ファイル全てを再取得してhashを照合する。snapshot_guard.check_snapshot()は競合の早期検知に使えるが、原子的なcommit/pushは保証しない。
5. 反映はGitHub APIの期待HEAD更新やgit pushのfast-forward等、実際の保存先の条件付き確定と独立readbackを必要とする。HEADや対象内容が変われば新しい前提で再計画し、元の変更を上書きしない。
6. 共有workspaceを直接編集する場合は、保存先ownerが定める書込み主体・権限・競合回避・cleanupの契約を確認します。必要な制御が無い場合は隔離worktreeで作業し、許可された公開経路を使います。qa-workflowの汎用reservationは要求せず、予約の取得を確認していないのに共有可能とは扱いません。
7. commitの応答が消失したら同じoperation_refで変更先HEADとファイル内容を調べ、成功・失敗を推測しない。force push、reset --hard、強制cleanを使わない。

## 独立品質

生成したassertionと各期待結果、データ・mock・fixture依存、分岐、観測方法の対応をadversarial-reviewで独立確認する。runner成功だけではassertion品質を満たさない。正式TCとのcoverageの正本はcoverage-analysisに残す。実runner実行結果はtestware-executionが保存する。

既存E2E側の同時編集と変更反映の保証は詳細Plan 05に従うが、共有e2e-test-implementationの編集ownerとの照合を要するため、このSkillの安全検査だけで全体保証としない。

## 隔離commitの変更確定

`snapshot_guard.py` は共有先への反映前検査であり、書込みの原子性を保証しない。共有branchに対する変更確定には、既存Git remoteを使う `python skills/testware-implementation/scripts/publish_git.py --plan /path/to/publish-plan.json --publish` を使用できる。push前に `git remote get-url --all <remote>` と `git remote get-url --push --all <remote>` の実効URLを取得し、それぞれが一つで完全一致する場合だけ続行する。以後は同じremote名でdefault branch、対象ref、push、readbackを扱う。公開中は対象remoteの設定を変更しない。URLとGitのstderrは結果へ出力しない。

default branchはremoteが広告する`HEAD` symrefが一つの`refs/heads/<branch>`を指すことと、`HEAD`のOID行が40文字の小文字hex（SHA-1）の形式であることを確認する。これはOIDの形式検査であり、HEAD OIDとsymref先refのOID一致やcommit objectの追加fetch・解決を行うものではない。symrefが未広告・曖昧・非branch ref、OID形式不正、または確認に失敗した場合は`not_attested`としてpush前に停止する。`main` / `master` とdefault branchへの更新も拒否する。

publish planには、`repo_path`、設定済みの `remote` 名、`branch`、検査時に取得した `expected_head`、隔離workspaceで作成した単一親の `candidate` commit、`allowed_prefixes`、変更した全pathの変更前 `sha256:` hash（未存在ならnull）を明示する。差分・許可path・HEAD・対象ファイルの通常ファイル性を確認し、**候補が`expected_head`を単一親に持つfast-forward commitであること**を検査し、`--force-with-lease=refs/heads/<branch>:<expected_head>`で共有refが検査時のHEADと原子的に一致する場合にだけ更新する。フラグ上はlease付き更新だが、許すcommitは必ず検査済みHEADの直系子なので、履歴を上書きするnon-fast-forwardは許可しない。保護branchがleaseフラグを拒否する場合は公開をblockedとし、保護設定を変更・回避しない。先行commitによりremoteが進んでいた場合はrejectし、最新commitを取り込み、対象差分と期待内容を再検証してから新しいcandidateを作り直す。

更新前の対象branch OIDが `expected_head` と一致することを確認し、lease付きpushで同じrefを候補OIDへ更新する。更新後は同じremote/refを再照会し、OIDがcandidateと完全一致することを確認する。さらに同じremote/refをfetchし、`FETCH_HEAD`のOIDとcandidateの一致、変更pathのtree entry一致を確認する。いずれかの照合ができない場合は成功扱いしない。更新応答が失われた場合は成功・未実施を推測せず、保存先を再取得する。隔離commitやsnapshot照合だけで直接共有workspaceの排他を証明しません。Git以外の共有先では、保存先ownerの既存契約が要求する認可・条件付き更新・結果照合・cleanupを使い、必要な制御が利用できない変更だけを停止します。通常の分離済みMarkdown/JSON保存へ汎用CASを要求しません。
