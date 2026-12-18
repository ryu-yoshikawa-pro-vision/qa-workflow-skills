# 非E2E実行・診断ガイダンス

## 起点と方式

- ブラウザE2Eはe2e-test-execution、browser直接TC操作はtest-execution。API-only Playwright Test、Vitest、component、batch、event、非機能、許可された静的解析ツールは本Skill。
- 永続testwareの作成・更新はtestware-implementation。今回は実行のみなら作成を前提にしない。
- 永続testwareなしの非ブラウザTCでは、Given/When/Thenに相当する開始状態・操作・期待結果・観測方法・cleanupを事前固定する。実操作やraw結果から期待値を作り直さない。
- 仕様Authority、非機能閾値、測定条件が欠ければ該当判定は未確定とする。既存専門SkillのUI/UX、WCAG判定を非機能の一般合格として転用しない。

## Preflightと実runner

1. 対象repoとcommit、TCまたは明示testware ref、必要run、build、対象環境・権限、実行入口chain、設定、fixture/hook、データ準備・依存先を確認する。
2. scriptやpackage managerの入口とpre/post chainを読み、runner管理setup/teardownとrun外の準備・cleanupを区別する。静的解析も外部I/O・ファイル変更・秘密情報に関する権限を確認する。
3. 副作用はscope単位で最大回数とcleanupを記録する。実行状態不明のattemptも起こり得る副作用を消費したものとし、未確認なら再実行しない。隔離されたlocal実行に汎用reservationを要求しない。実際に外部共有resourceを使う場合だけ、そのownerが提供する取得・readback・権限・解放を確認し、単なるflagやoperation claimで代用しない。
4. 実runnerを開始したことをprocess/API等の証拠で確定し、runner stdout、machine-readable reporter、開始/終了、timeout、exit code、attemptをその実run refへ結び付ける。artifactの鮮度を検査し、旧runを採用しない。
5. reporterを自動変換して元runner statusを書き換えない。cleanup失敗は元のテストFAILへ書き換えず、対象runの安全な完了を別に制限する。

## Vitestの識別と完全性

- 固定source commit、repo相対path、suite／title path、実効filterと選択集合で個別testを照合する。ファイル移動や改名、同じtitle、パラメータ化testでは旧版へ自動対応しない。
- `contract.reconcile_vitest()`はVitest JSON reporterの選択集合を照合する。reporter中の絶対pathは渡された検証済みrepo rootとの一致を確認して正規化する。suite statusと個別assertion statusの矛盾・集計不一致は取得完全としない。
- `vitest-json`のsuite・title内のLFとCRLFはそのまま照合し、文字列`\n`や空白に置換しない。`skipped`は`numPendingTests`に含め、個別の結果は`skipped`のまま残す。
- selection_verifiedは実コマンドと列挙完全性の証拠があるときだけtrueとする。Vitest 4の`vitest list --json`にはskip／todoが含まれない場合があるため、事前に対象testwareと突き合わせ、実結果から選択集合を補完しない。重複名の解決不能、missing／unplannedは選択集合の取得完全としない。絞り込んだ集合の取得完全は、ファイル全件の実行・PASSを意味しない。
- Vitest JSONの名前絞り込みは、対象ファイルの列挙済み全testを、実行前に選択集合と除外集合へ分離する。選択集合は `selected`、余分なreporter行を返す除外集合は任意の `vitest_name_filter_exclusions: {pattern, tests}` で渡す。実際のreview済みargvの `--` より前にある名前filter 1個と `pattern` が完全一致し（先頭の `-` とreporter出力pathの置換は不可）、`tests` は同じproject・選択済みファイル内の `path`／`title_path`／`expected_raw_status`（`skipped` または、継承されたtodo等の `todo`）を指定する。名前付きprojectの場合は `project_name` と実効 `--project` を一致させ、指定なしなら実効 `--project` なしに限る。Vitestのバージョンによってprojectの別名になる `-p` とその別表記は受理せず、標準の `--project` を使う。Vitest CLIが値や指定先を変えうる数値表記、否定・ドット指定・混在表記や短縮flagの連結は、この照合の対象外とする。filter付き `list --json` や実行後reportだけから除外集合を作らない。固定版testwareと同じ環境・projectの事前資料を `selection_evidence_ref` に保持する（呼出元宣言であり実行providerの認証ではない）。
- 選択外行の照合に成功した場合も生reportと全行集計を保持し、別欄 `filtered_out` にraw statusを記録する。これは実行前の除外宣言との一致を示し、Vitestが報告しないskip／todoの発生理由を確定したものではない。除外行を選択済みのSKIPやPASSに加えない。選択済みのskip／todoはSKIPのまま。宣言の重複・選択との重複、未宣言の追加行・欠落、raw statusや集計の不一致を取得完全としない。別reporterや名前filter以外にはこの宣言を使用しない。
- retry/attemptをJSON reporterが提供しない場合、attemptの取得完全性は不明と記録する。1件の最終statusを複数attemptへ捏造しない。raw passedはassertion品質やTC合格を証明しない。
- Vitestのtest-control境界を一般HTTP APIの受入証拠に使わない。独立HTTP fixtureと実製品の結果を分けて保管する。

## 直接観測・静的解析・診断

- 直接観測は各期待結果の実観測値・不一致・観測不能を保存する。HTTP 200でも本文が異なればFAIL。必要な副作用を観測できなければ判定不能。最初の実操作前に停止なら未実行。
- 静的解析は適用ルール/設定、対象ファイル、実ツールのref・version、raw出力、取得件数・未解析範囲を記録する。stdoutの構造化結果は予定したtool ref・version・rules・configとの一致を確認する。これらの一致は実ツールの署名・認証を意味しない。意味レビューの誤検出・仕様矛盾はadversarial-reviewに渡す。
- 診断はSUT/testware/fixture/environment/runner/仕様不明を原因候補とし、観測事実、仮説、反証、確度、次のownerを記録する。元runの判定と欠陥候補は分離する。
- 実装しただけのtestwareや独立fixtureのPASSは実製品runの証拠ではない。

## 下流の引継ぎ

H/Jが読む単位はrun ref＋source/build/testware revision、個別test path/title、任意の元TC ref、実効選択条件、attempt、raw evidence、取得完全性、cleanup、診断とする。`regression-testing`のtestware route／補助routeへ渡すときは、runner manifestをそのまま渡さず`scripts/contract.py::regression_source_execution()`でRegressionのsource execution契約（`start_state`・`actual_start_confirmed`・`result_finalized`・`source_result`・`implementation_revision`・`attempt_ref`・`raw_capture_complete`・`cleanup_status`）へ投影する。投影は証拠を格上げせず、実開始・raw取得・プロセス終了・clean workspaceのいずれかが確認できなければ未確定・`未確認`のまま残し、`source_result`はrunnerの`outcome`文字列を変換しない。通常成果物は許可rootへの標準file操作で保存し、必要な保存本文・raw・実行状態を確認する。正式公開や共有先への反映にowner固有の権限条件がある場合はそれに従う。A〜J成果物の実参照をつないだ全体受入はPR #22で行う。

## 実行CLIと独立検証の範囲

`python skills/testware-execution/scripts/runner.py --plan /path/to/run-plan.json --artifacts /outside/source/artifacts` で、事前に全コマンド連鎖とfixture・副作用を確認した単独対象を実行する。CLIは指定したcheckoutの固定HEADとclean状態を確認し、開始プロセス、終了コード、timeout、各attemptのstdout／stderr、任意のVitest JSON reporterとrun外cleanupを専用ディレクトリへ保存する。実runnerの成功と正式TCのPASSは別。実行前に止まった場合は証拠を捏造しない。

入力JSONは `repo_path`（絶対path）、`repo_revision`（Git HEAD SHA）、`runner_kind`（vitest／playwright-api／component／batch／event／nonfunctional／static）、`argv`、同値の `reviewed_argv`、`preflight`、任意の `timeout_seconds`・`attempts`・`cleanup_argv`・`reviewed_cleanup_argv` からなる。コマンドはshellを介さず起動する。相対実行pathは起動元のcwdではなく`repo_path`から解決し、相対pathでcheckout外の実行ファイルを参照する場合は拒否する。実行されるsourceはこのcheckoutの固定revisionとして照合し、現在の単独runnerでは`preflight.source_revision`と`repo_revision`の不一致を開始前に拒否する。別repoのsourceとtestwareを対応付ける認証済みprovider経路はPR #22の受入に引き継ぐ。Vitestでは、実reporterの出力pathを `{reporter_file}` としてrunnerコマンドに明示し、固定された `selected`、実選択を証明できる場合のみ `selection_verified`、実checkout rootを使用して照合する。CLIが製品テストや依存関係を自動導入することはない。

非ブラウザTCで出力の直接比較を行う場合、`direct_expectations` に `{"id":"exit_code","expected":0}`、`{"id":"stdout_json","expected":{"ok":true}}` 等を列挙する。これらの期待値は実行前の仕様Authority・TCに由来するものとし、stdoutのJSON／終了コードから取得した実測と比較する。異なる場合はraw終了コード0でも `observed_FAIL`、必須観測を取得できない場合は `observations_incomplete`。結果は元attempt・rawと区別する。外部サービス・DBの副作用を実際に観測できない場合、入力だけで観測済みとしない。

非機能は `runner_kind=nonfunctional` に `metric_criteria`（id、characteristic、unit、minimum／maximum）、`threshold_authority_ref`、`measurement_condition_ref`、確認済みの `measurement_conditions_verified` を渡し、実runnerのstdout JSONで得た数値だけを比較する。測定値不足は `判定不能`、閾値違反は `FAIL`。採用基準・計測条件を実測から推測しない。実採用のツール／計測・fixtureや条件の妥当性自体は別途レビューする。

`preflight` の確認済みbooleanは**承認や共有予約のprovider認証ではない**。本CLIはshared／外部副作用を常に拒否する。隔離checkoutはOSのサンドボックスではないため、未信頼コマンドの実行、未確認のpackage lifecycle、認証情報の利用、インターネット通信を安全化しない。全script chainの検査と実環境の許可・隔離・秘密情報保護は起動担当が行う。rawログには機密情報が含まれ得るため、自動commit・共有を禁止する。cleanupや試行状態が不明な場合は自動retryしない。

独立fixtureでのPython subprocess、Vitest形式の固定JSON、Git fast-forward競合試験は、固定qa-training-storeの実Vitest／API-only Playwright／バッチ・イベント・非機能計測の受入とは区別する。これらの本物のrunnerと実providerの検証は対象commit・必要な許可が確認できたときに行う。

## 実runnerの確認条件と取得完全性

- `preflight.external_side_effects` と `preflight.shared_resource` は省略せず真偽値で指定する。いずれかがtrueなら本CLIは認証済みproviderがないため実行を拒否する。任意subprocessに対する副作用回数をOSレベルで保証できないため、`side_effects` が空でない場合も `side_effect_limits_unenforceable` として開始しない。これは副作用上限機能を実装したという意味ではなく、providerが接続されるまでの安全な停止である。
- 実行前、各attemptの直前、cleanup後のcheckout HEADを確認する。終了後に別commitへ進んだ場合、作業ツリーがcleanでも `blocked_revision_changed` として元revisionの結果を完了扱いしない。ignored fileや外部状態についてはGit statusだけではcleanupを証明できないため、必要な環境では別の実証を要求する。
- run manifestには `source_ref/source_revision`、`build_revision`、`repo_revision`、`environment_ref`、`runner_ref`、任意の `testware_ref/testware_revision`・`tc_ref/tc_revision`、予定scopeと選択根拠、個別attempt、raw、cleanup、結果収集を保持する。argvにはsecretが含まれ得るためコマンド全体は書き戻さず、実argvのSHA-256を保存する。入力で宣言された選択根拠をrunner自身の認証済み根拠に昇格しない。下流へ渡す際に必要な識別子・version・選択根拠が未取得ならそのまま未検証とする。
- `direct_tc: true` は `direct_expectations`、`tc_ref`、`tc_revision`、`expected_authority_ref` に加え、`direct_tc_authority_file`を必須とする。この相対pathは実行repoの固定HEADに**通常ファイルとしてGit追跡済み**の期待結果snapshotを指定する。ファイルのJSON objectは `tc_ref`、`tc_revision`、`expected_authority_ref`、`direct_expectations` の4項目を含む。実行入力がそのsnapshotにある**全期待結果と完全一致しない**場合は開始前に拒否する。存在・版・期待値の照合元はGit blobであり、ignored/untrackedファイルや単なる自己申告は使用しない。manifestには元revisionとblob SHAを記録する。ただし**Git追跡の確認は仕様Authorityのprovider認証・承認を証明しない**。このCLIの直接比較は `direct_observation_verdict` に記録し、実providerの承認が検証できない間は正式な `tc_verdict` をnullとする。外部Authorityしかない場合は該当TCをblockedとし、A／PR #22の実provider認証へ渡す。任意出力比較は正式 `tc_verdict` にしない。非機能には別途閾値根拠と測定条件を必須とする。
- 静的解析の実行は `runner_kind: static` と `static_analysis`（`tool_ref`、`tool_version`、`rules_ref`、`config_ref`、`expected_paths`、許可された `accepted_exit_codes`）を必須とする。実ツール／既存の許可済みadapterがstdoutへJSON objectとして `findings_count`、`analyzed_paths`、空の `skipped_paths`、同じ`tool_ref`・`tool_version`・`rules_ref`・`config_ref`を出力した場合だけ取得完全とする。未実行・欠損・toolのrawだけではFinding 0件としない。各種tool固有の出力をこのJSONへ適合させるadapterは別途対象toolに沿った検証を要する。
- `diagnosis_hypotheses` を指定した場合はrunの元観測と独立して原因候補・確度・証拠・次の担当を保持する。これは確定した製品欠陥でも元runの再採点でもない。

## 個別reporterの照合と実行結果

- 自動testwareでは終了コードだけで取得完全を宣言しない。`reporter_format`は`vitest-json`（Vitest／対応component）、`playwright-json`（Playwright API-only／対応component）、`case-json`（batch／eventの採用済みadapter）から選ぶ。未対応・欠落時はexit 0でも`outcome=incomplete`、`collection_verified=false`とする。
- reporterを使うrunには`testware_ref`・`testware_revision`・`runner_version`・`selected[]`・`selection_verified=true`・`selection_evidence_ref`・`planned_scope_ref`を必須とする。`selected`はrepo相対`path`・`title_path`と必要な`project_name`を持つ。選択の根拠は起動担当の宣言であり、このCLIによる認証済みprovider readbackではない。
- `vitest-json`は実起動引数に`{reporter_file}`を含める。Vitest 4は`vitest run --reporter=json --outputFile={reporter_file}`でJSONを出力できる。公式JSONの`ancestorTitles`先頭に含まれる空のroot名を1個だけ比較時に除外し、選択集合・case-jsonの空タイトルは除去せず拒否する。suite・個別status・集計・選択集合の一致を照合する。Vitest 4の公式JSONには個別`project_name`がないため、project指定の選択集合は1projectだけ認め、レビュー済み実行引数に厳密に1つだけ同一`--project`指定がない場合（複数指定・glob・欠落を含む）は開始前に拒否する。複数projectは別runに分け、選択根拠と結果をPR #22の受入で確認する。
- `jest-json`はcomponentのNativeテスト用。Jestの`--json --outputFile={reporter_file}`によるJest互換JSONをVitestと共通の個別assertion照合で処理する。Jestの実CLI／環境での受入は別に確認する。
- `playwright-json`は公式`PLAYWRIGHT_JSON_OUTPUT_FILE`を子プロセスに設定する。CLIの`--reporter=json`、Playwright TestのAPI-only実行であること（ブラウザ利用のないテストコードとscript chain）を実行前に確認する。suite/spec/test/project・個別retry・global error・statsを照合する。公式JSONの`spec.file`は`config.rootDir`相対なので、repo root直下の絶対pathと照合し、repo外／root不明を拒否する。
- `case-json`は採用済みbatch/event adapterが`{reporter_file}`へ固定schema `non-e2e-cases/v1`のJSONを出す。必須rootは`schema`、`source_revision`、`testware_revision`、`runner_version`、`complete`、`results[]`。個別resultは`path`、`title_path`、`status`（passed/failed/pending/todo/skipped/timedOut/interrupted）、`attempt_results`（`status`と0始まりの連続した`retry`を保持する配列）。各itemのstatusと最終attemptが食い違えば拒否する。変換前の実ツールrawも保存する。
- source/testware revision、選択集合、個別statusの重複・欠落、未取得attempt、raw失敗と終了コード0の矛盾は完全としない。Vitest／Jestの公式reporterでrootの`success`が欠落・不正な場合も、終了コード0だけでは成功としない。任意の`direct_expectations`だけを自動testwareの個別取得の代わりに使わない。正式直接TCは`direct_tc=true`とTC ref・revision・仕様Authority refを必要とする。
- 実装済みの個別reporterテストはPython subprocessで固定JSONを模擬生成した独立fixture。固定`qa-training-store`の実Vitest／Playwright／採用済みbatch・event実runを証明しない。

## reporter異常とcleanup

reporter JSONが型不正・未対応・不完全、または解釈中に例外を起こしたときは、元raw・終了コードを保持し、`result_collection=invalid`および必要に応じて例外の型名を記録する。解釈の成否に関係なく許可済みcleanupと実行後のHEAD／作業ツリー確認を試み、manifestを保存する。cleanupそのものが失敗した場合は`failed_or_unknown`として安全な完了・自動再実行を拒否する。Linuxでは専用runnerをchild subreaperとして設定し、元のprocess groupだけでなく別sessionに移動した子孫を採用・検出・終了／reapする。実行scopeの終了検査は必ずcleanupの前に行い、確認不能ならcleanupの安全実行を拒否する。cleanup実行自体も同じ子孫終了検証を通し、残存workerがいれば安全な完了を拒否する。Linuxのsubreaper／実procfs mount（`statfs`のfilesystem type検査）が利用できない環境（Windowsやその他POSIX、空の`/proc`ディレクトリを含む）では、ローカルrunnerは`process_supervision_unavailable`で開始前に停止し、実環境受入はPR #22で行う。これはWindows実実行の受入済みを意味せず、PR #22側で隔離・後処理を確認する。独立fixtureでの実行成功を固定`qa-training-store`の実Vitest／Jest／Playwright受入とみなさない。

## 固定qa-training-store Vitest受入の再開手順

- 実行planのひな形：`assets/qa-training-store-pricing-vitest.plan.json`。固定Git revision `2a8bcf57ff091e84a8b3bf7b123568e967000d88` にある `tests/unit/pricing.test.ts` の3件すべてを選択する。実行planは意図的に `script_chain_reviewed=false`、`permissions_verified=false`、`isolated_environment=false`、`selection_verified=false` としてあり、そのままでは実行できない。
- ひな形の`environment_ref`・`operation_ref`・`selection_evidence_ref`は未設定の空文字列であり、実際の環境・run・母集団の検証結果を取得してから記入する。booleanをtrueにするだけでは実行できない。実行担当は、製品repoを本番開発環境から分離した新規checkoutへ固定SHAで取得する。実行前に対象repoの `package.json`、`vitest.config.ts`、`tests/setup.ts`、対象testwareと依存先、`pnpm`の実行入口／package lifecycle、Node・Vitestのversion、無視ファイル・外部I/O・認証情報、fixtureと後処理を実際に確認する。依存導入も許可・副作用確認前には実施しない。
- 対象testwareの3つの `it` と実際に列挙される選択集合が完全に一致すること、実効filter、環境、必要権限、sandbox、side effect／cleanupの許容範囲を確認したうえで、planの`repo_path`と空欄の証拠ref、4つのbooleanを根拠に基づいて更新する。falseを根拠なくtrueにしない。
- 参照元の固定版とcheckout HEAD／cleanが一致したら、成果物保存先をrepo外の保護された絶対pathに指定し、`python skills/testware-execution/scripts/runner.py --plan /abs/path/to/verified-plan.json --artifacts /abs/path/to/private-artifacts` で実runnerを起動する。プランの`--outputFile={reporter_file}`はrunnerが試行単位の固有pathへ置換する。stdout／stderrと生JSON、選択した3テストの個別結果、run manifest、exit・skip・retry、HEAD／cleanupの結果を別々に検証する。
- 同一run ref、revision、検証済み選択集合、実raw、cleanup／副作用、必要なAuthority証拠が揃って初めて本物のVitestの単独受入として記録する。選択不一致、スクリプト副作用、未検証のignored残存物、機密情報流出のおそれ、環境・認証の不足があればblockedで停止する。実runnerが成功してもTC PASSや他方式の受入を自動確定しない。
