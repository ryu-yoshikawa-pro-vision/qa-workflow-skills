# QA Skill群の運用改善 実装Plan

## 目的

QA Skill群を、通常のAgent環境から直接利用でき、成果物を自動保存・再利用し、既存の合意を用いて専門QA判断を行える構成へ改修する。QA品質、必要な根拠追跡、決定論的技法、実行安全、既存資産の利用性を維持したまま、利用者への質問・承認、初期設定、不要な管理・再検証を削減する。

本Planはレビュー・合意用の実装案である。実装開始の承認、PRのmerge、対象製品の変更、外部環境への送信許可を意味しない。

## 現状と根拠

- 対象repository: `ryu-yoshikawa-pro-vision/qa-workflow-skills`。基準main: `003bbc7a32bf5b4605696564a9254dd5053ccf5f`（#40統合済み）。初回CI確認時点のPR #41 commit: `5e4f4852d5717c2ad95329cd324b49f12ce840dc`（5 CI成功確認済み）。合意対象は[PR #41](https://github.com/ryu-yoshikawa-pro-vision/qa-workflow-skills/pull/41)の最終合意内容とし、最終HEADのCI結果はPRで確認する。
- [改善候補一覧](../reports/2026-11-25_qa-workflow-operating-improvements.md)の運用改善項目（OPS-01〜18）と横断受入シナリオ（AT-01〜25）を全て対象とする。OPSは改善目的、ATは受入時の確認内容を識別する。[共通設計原則](../reference/qa-skill-design-principles.md)、[現行運用契約](../reference/qa-workflow-operating-contract.md)、[成果物マトリクス](../reference/qa-workflow-artifact-matrix.md)、[利用者ガイド](../reference/qa-workflow-user-guide.md)、[EVALS](../../EVALS.md)を参照する。
- 現行39 Skill、runtime-v2 root 6、owner verifier 9。#40の3 kindの保存、開始要求、attempt/run再開、owner検証、横断検索は実装済み。[#40検証記録](../implementation/pr40/verification.md)の未実施事項は当時の記録として保持する。今回は現行2 Skill構成の改修・リポジトリ内回帰・品質評価を行い、過去の構成選定・運用受入は引き継がない。
- 既存ownerの保存承認・配置決定、全scopeの汎用検証、案件単位の並列制約、質問回答のSPEC/DEC/ASM中心の処理が残る。詳細Planに変更箇所と既存契約の根拠を記載する。

## 既存契約と改修後の判断

2026-11-27の合意: 未指定時は人間向けMarkdown、機械処理用JSONを通常のファイル操作で保存する。SQLiteを廃止し、CAS、専用保存provider、全revision履歴、保存receipt、汎用claim/reservationの不要な経路を削除する。作業・出力先・実行環境の分離を優先し、QA上必要な検証、実際の共有操作・外部副作用の安全条件を維持する。DB相当の仕組みをファイル上に再実装しない。リポジトリにない資産の調査・移行・exportは行わない。

PRN-01〜09、Q01〜12、ISTQB・IVECを参照するQA活動の基本原則は維持する。利用者の指定・有効な既存規則を優先し、指定がなければ許可された作業先と標準を使用する。指定・既存契約の矛盾、調査で解消できない仕様決定、必要な内容承認・リスク受容・操作許可・保存先不足など、利用者の判断が不可欠な場合だけ質問する。保存技術の選択や内部metadataを通常の質問にしない。通常の内容承認は依頼者の明示判断で成立するが、別の権限者による決裁・操作認可が必要な経路を対話承認で代替しない。

単発相談・レビュー・調査は対話回答を基本とするが、許可済み保存先があり再利用価値を確認した知識は必要分だけ自律的に保存する。非保存指定・A/B無効指定・機密保護を尊重する。今回の正式実Agent評価はCodexで行い、他clientはリポジトリ内の単体配布・移植性テストで確認する。明示指定がない限りハーネス・モデルの選定、比較、最適化を行わない。

Skillの単体利用、既存のschema・ID・履歴の読取互換、正式仕様のAuthority、実行結果のraw保存と合否、必要な独立検証、開発用Git保護は維持する。形式・配置・Runtimeの変更は本Planで指定する範囲に限り、旧Planを無条件に無効化しない。改修済み経路では旧契約と新契約が同時に有効にならないよう、正本を置き換える。

### 既存契約の置換範囲

- [保存・承認・報告Plan](2026-11-07_170134_qa-full-process-implementation_02_storage-approval-reporting.md) の通常保存・内容承認・認証済み操作の区分は01・02に置換する。組織の厳密な決裁・外部操作と開発用Git保護は維持する。
- [配置Plan](2026-11-07_122247_development-qa-traceability.md) の新規配置合意・root設定は01に置換する。旧ref、UI package、ID、依存・履歴は維持する。[人間編集Plan](2026-11-07_170134_qa-full-process-implementation_08_human-artifact-editing.md) の専用編集契約は対象ownerに限定する。
- [#40のPlan](2026-11-25_123000_context-rule-synthesis.md) の未指定時非起動、固定要求の後続追加不可、SQLite state・一律条件付き更新・全履歴は02・03に置換する。不変batch・候補・run・根拠、分析範囲、反例、正式採用の区別、必要な操作認可を維持する。現行2 Skill構成を維持し、構成比較・最終選定は対象外。
- #22の同一案件並列制約は04の実際の競合条件へ置換する。過去のmerge判断や検証記録は当時の記録として保持する。
- 現行owner契約に残る上記以外の必要条件を文書の簡素化だけを理由に解除しない。

## 対象範囲

含む: `qa-workflow-skills` 内の全39 Skill、Runtime、Helper、validator、schema、reference、template、評価資産、文書・設定・CI。既存fixture・mock・テスト用一時ディレクトリでの実行・保存・再開、リポジトリ内の入力によるCodex評価、必要な外部連携契約の検証。

含まない: 他リポジトリ・案件・利用者環境の調査、Git管理外DB等の調査・移行・export、実運用root・共有writer・外部サービスの実接続受入、対象製品の変更、専用保存サービス・汎用ハーネス・監視/起動サービスの新設、#40の構成比較・最終選定、開発保護の緩和。既存連携契約と安全条件はリポジトリ内で検証する。

## 詳細Plan

<!-- dprint-ignore -->
| 順序 | 正本 | 対象OPS | 主な成果 |
| --- | --- | --- | --- |
| 1 | [01 成果物・コンテキスト](2026-11-27_111830_qa-operating-improvements_01_artifacts-and-context.md) | 09、12、13、14、16、17、18 | 39 Skillの既定配置・正本形式、直接利用・人間編集・保護条件 |
| 2 | [02 保存・質問・承認](2026-11-27_111830_qa-operating-improvements_02_save-questions-approval.md) | 01、02、03、04、06、18 | 既存ownerの保存・内容承認、質問と回答、進行・局所再開 |
| 3 | [03 再利用・完了・横断分析](2026-11-27_111830_qa-operating-improvements_03_workflow-and-reuse.md) | 05、15、18、01、04 | 要求充足、変更影響、補助/必須分析の自律選択 |
| 4 | [04 実行・証跡・連携](2026-11-27_111830_qa-operating-improvements_04_execution-and-integration.md) | 06、07、08、10、16、18 | 競合単位の安全、実行・報告、WCAG修正、外部起動の境界 |
| 5 | [05 専門判断・責務・評価](2026-11-27_111830_qa-operating-improvements_05_qa-judgment-and-validation.md) | 11、18、05、07、09、15、全OPS | QA専門判断の改修、全体の責務整理、実Agent受入と改善効果 |

01と02は同じ保存契約を変更するため、正本形式・保存先・認可境界を01で確定してから02の実保存を接続する。03は01・02の成果物・回答・状態を利用する。04は02・03の操作認可・完了判定を利用する。05のbaseline評価と責務調査は実装前に開始し、専門判断の改修は関連する01〜04の変更と同時に行う。WCAGの現行説明の訂正は独立して先行可能。SQLite依存と正式報告経路は04で一体改修する。必要な変更を工程名に合わせて分割実装することは要求しない。全体を一つの改善作業として扱う。

計画3 Skillの新形式・承認対象の詳細は01の別紙 [06 計画成果物の形式・承認](2026-11-27_111830_qa-operating-improvements_06_planning-artifact-contract.md) に定める。独立した追加工程ではなく01・02・05の実装契約である。

## 実装順序と作業規則

1. 合意済み#41の内容が作業branchに存在することを確認する。最新mainと実装開始HEADを記録し、本Planと異なる変更があれば差分だけ再照合する。Plan作成branch上で実装を始めない。実装は利用者が許可した非protected branchで行う。対象base・作業branch・PRの作成/更新範囲は実装依頼で確定する。
2. 05のリポジトリ内評価資産でbaselineを取得する。定量効率比較は基準mainでも必要な品質・安全を満たして完了できる条件を事前選定し、旧契約で完了不能な経路の解消は機能・受入評価で別に確認する。許可されたCodex実行環境を利用し、実行不能は該当評価を未実施と記録して決定論的検証を続行する。外部製品・運用受入を要求しない。
3. 01〜04の変更を依存関係順に実施する。各詳細Planの対象ファイルで呼出し元・先を確認し、既存契約を置換する。過去Planと実装にある必須条件を変更する場合は、該当範囲・根拠・回帰を改修した正本と実装記録へ反映する。
4. 05に従い専門QA判断・責務を改修する。重複・不要になった処理は利用経路を確認して除く。単体利用に必要な同梱ファイルや既存正本の互換処理を、重複して見えることだけで削除しない。
5. 各詳細Planの独立validationを実行し、最後に05の全体受入を実施する。変更したSkill、reference、template、Helper、validator、fixture、評価資産、README、EVALS、共通運用契約、成果物マトリクス、利用者ガイドを同期する。実装予定を現行利用ガイドに残さない。

実装上の軽微な判断（既存関数の分割、局所的な命名、同等の標準機能）はAgentが行う。利用者の指定がないことを理由に作業を停止しない。目的、意味契約、安全、対象範囲を変える判断が必要な場合だけ根拠を添えて確認し、独立作業は続ける。

## 実装前の確認と実装時の検証

基準mainで確認した事実は各詳細Planと改善候補一覧の追加調査を参照する。全39 Skillの定義と99スクリプト（90固有blob）の保存・履歴・認可・競合関連コードを走査した。SQLite直接利用はproject-contextのartifact_store.pyとqa-workflowのartifact_graph.py。#40の3 kind、検索projection、64 KiB搬送境界、元要求と再開・過去完了と現在採用の区別は必要な機能を再利用し、保存機構は02〜04に置換する。

旧PRE-01〜13の確認目的は改善候補一覧の統合後の確認結果と詳細Planの実装・検証へ移した。独立した事前確認タスク、番号ごとの消化・承認、全件完了の着手条件は設けない。

実装者は開始時のHEADとの差分、変更する呼出し元・先、リポジトリ内のテスト・fixture・契約を確認する。既知の調査を繰り返さない。静的な設計不足はPlanで解消する。01〜04の実保存・再開・回帰と05の変更に関係する実Agent評価・独立Judge・効率測定を既存評価資産で行う。実施不能な必要検証をPASSとしない。外部資産・実接続を着手・完了条件にしない。

## リスク・未確定事項

- 計画3 Skillの通常Markdown/JSON、成果物中心の完了、SQLite廃止を改修契約とする。基準mainのGit treeにSQLite資産はない。旧DB移行・export・永続互換writerは追加しない。既存JSON/Markdownの意味、ID、必要な過去成果物の読取を維持する。
- 全Skill定義、実行用スクリプトの関連コード走査、主要関数・関連テスト・CIを確認した。全reference・fixtureの行単位照合、改修後の回帰・実Agent効果は未確認。変更経路の呼出し元・先と評価資産を照合する。
- 実Agent評価はCodexを使用し、入力はリポジトリ内の評価資産に限定する。他clientは既存単体配布・移植性検証を利用する。実行条件を記録し、実行不能・未認可の評価は未実施とする。外部運用受入やモデル・ハーネス比較を要求しない。

## 検証と完了条件

05の個別コマンド・実Agent受入を実施する。AT-01〜25は05の割当と各詳細Planの受入を用い、同一条件を重複検証しない。元のOPS・ATの識別子と目的を維持する。旧事前確認の目的は該当する実装・受入で確認し、独立管理しない。各OPSについて達成済みの既存処理、必要変更、受入結果、必要な未達を該当Planまたは既存実装記録へ記載する。新しい管理台帳は作らない。

完了は、全18 OPSの目的と適用される受入が満たされ、直接利用・人間編集・自律判断・既存資産再利用・必要な品質/安全保証を実証し、関連するCIと実評価が成功した場合に限る。対象外は本Planの対象範囲に従う。必要な未実施・失敗・blockedを対象外へ読み替えない。実装完了とmerge判断は別である。

## 実装状況と全体検証記録（2026-11-28）

PR #41の合意済みPlanを含む作業branch `feat/qa-operating-improvements-implementation` で実装した。基準main / 実装開始HEADは `003bbc7a32bf5b4605696564a9254dd5053ccf5f` / `9500998b456711ccbe6cc3aac247e7a70e69a6e7`。実装snapshot `c35c38632f9164c689a337a802076d126169a7ec` と後続の評価runner / Skill description修正は作業branch内で固定した。最新formal trigger候補`c24346f4`も未達で、failure clusterに基づくdescription修正が未commit worktreeにある。push・mergeは行っていない。

- OPS-01〜18は、01〜05に割り当てた契約・実装・関連文書と評価資産へ反映した。通常Markdown/JSON保存と指定・既定path、質問回答とオフラインフォーム、意味承認と局所再開、workflow要求・currentness、owner実行・報告、WCAG正式closure、QA専門判断、不要なSQLite state/store・汎用claim/reservation契約の削除を行った。既存ownerの決定論的検証、旧成果物読取、実行安全、必要な保護証跡は維持した。個別OPSのend-to-end受入は未完了で、実Agent受入と効率測定の未達を含む全体完了とは扱わない。
- AT-01〜20、AT-23〜25は、関連詳細Planの回帰・fixture・runtimeに実装し、runtime pytestとunittest discoveryは各1,416/1,416件、決定論suiteは674/674件（1,777 subtests）通過した。loopback bind依存の2テストも個別再実行でPASSした。全横断scenarioの実Agent確認は完了していないため、各ATの最終受入を一律PASSとはしない。AT-21は単体配布・移植性テストとrepository PreToolUse実証が通過したが、c35で31 query、96331d5cで30 query、c19db8b3で27 query、bcf5aca8で28 query、c24346f4で17 query FAIL / 2 insufficient-valid-attemptsとなりformal trigger評価未達。次candidateの固定評価と独立holdoutが残る。AT-22の効率改善は未実証。
- trigger contract 21件、deterministic runner 12件、semantic runner 14件、semantic dataset（39 Skill / 227 cases）、`skills-ref validate`（39 Skill）は通過した。runtime portability 3件、context transport 5件、回答フォームPython 15件・Node 1件、WCAG runtime contract 20件、CI security 2件・patch whitespace 3件も通過した。
- Codex Harnessのclean clone検証は58件PASS、Windows限定8件skip。dev-skill検証は4/4 PASS、hook JavaScript syntax checkもPASS。通常workspaceでのHarness試行はignored local user Skill overlay（`harness-improvement`、`exploratory-qa`、`android-native-local-validation`）との干渉で失敗した。repository `PreToolUse`はCodex CLI `0.172.0`のfresh `--no-daemon --strict-config` runtimeで通常trust UIからreview・trust後、次sessionの`/hooks`でInstalled 1 / Active 1を確認した。Apps disabled・空MCP・workspace-writeで`pwd`成功、read-only nested `bash -c pwd`拒否を実行前に確認し、bypassや危険なGit実行は行っていない。
- runtime pytestとunittest discoveryはいずれも1,416/1,416件PASS。`ActualRunnerTests.test_real_local_http_status_200_with_wrong_body_fails` と静的serverのloopback依存testは個別再実行でもPASSした。WCAG report integrity reviewで修正したfingerprint/closure整合性を新しい決定論回帰testで検証し、決定論suiteは674/674件PASSした。
- 旧trigger run（25 Skill・246 query・738試行、733有効、5 timeout、38 query未達）は外部Apps/MCP呼出し529件が後日判明したため診断値に降格した。ログ41件中の`github.create_branch` 1回はapproval policy `never`で拒否され、GitHubのread-only branch検索でも該当branchなし。他の成功した外部mutationは確認していない。停止candidate rerunもqueries-per-class=5で正式条件と不一致、344 logs中22件に外部`codex_apps`読取・検索184回があり無効。trigger runnerへ`--disable apps`と空の`mcp_servers`設定を追加し、unit 21件・Ruff・隔離local-Skill smokeを再実行してPASSした。Codex `0.172.0`の2-query preflightはApps呼出し0件だったが、repeat=1で正式品質判定には使用しない。安全設定による正式baselineはmain `003bbc7a32bf5b4605696564a9254dd5053ccf5f`から完了した。現行query datasetを用い25 Skill・246 query・各3回・738試行、concurrency 4・`gpt-6-luna`、query SHA-256 `b8cf6357914bd54847f66008d11ad6790f46f3a1952bb582ab926b4e37de6556`で固定。有効734、timeout 4、unique queryは208 PASS / 38 FAIL（正例29・負例9）、正例trigger rate平均0.748、負例0.079。runner exit 1は未達38件による。全ログで外部Apps/MCP 0件、内部Codex resource inventory 50件（結果は空一覧・structured contentなし）、query空の未完了web_search開始イベント1件を確認した。candidateは固定commit後、同じ条件で再評価する。repository Hookのfresh runtime発火・execpolicy分類は上記のとおり確認した。CLIはlegacy `[features].multi_agent` deprecated errorを2件出したが、runtime commandは完了した。
- 固定candidate `c35c38632f9164c689a337a802076d126169a7ec` のtrigger再評価は、baselineと同じ25 Skill・246 query・3回・Codex `0.172.0` / `gpt-6-luna` / concurrency 4 / timeout 180秒で実施した。有効735、timeout 3、215 query PASS・31 FAIL（正例26/123、負例5/123）、平均trigger rateは正例0.751・負例0.051で、baselineより合格queryが7件増えたが合格条件未達。738件全ログのhashが一致し、外部Apps/MCPは0。Codex inventoryは130件で全て空、candidateは3試行で8 web_search（7非空検索、1空query検索）を使った。詳細とSkill別failuresは05に記録した。
- 固定candidate `96331d5c98a0bdd666cfeaab43b4153d8be7bcda` は同じ246 query・738 attemptsで733 valid / 5 timeout、216 PASS / 30 FAIL（positive 98/123、negative 118/123）となり、正式threshold未達だった。Skill別の失敗境界に沿う17 Skillのdescription修正を行い、現行候補を次の固定candidateとして準備中である。比較前に使う未使用holdoutも差し替えた。結果、修正対象、hash、環境制約は05に記録し、AT-21をまだPASSとはしない。
- QA活動5 scenario×baseline/candidate各2試行の意味品質記録は05に保存した。4 scenarioのcandidate試行はruntime/Judgeで通過し、`local_code_change` 2件は不完全で機能完了していない。公式効率比較は、実product commit/source revisionと一部wall/skill-run timing evidenceが不足し比較器の必須契約を満たさないため未実証。無人試行から人手時間を推定せず、利用者選択に従い `human_review_seconds` / `human_approval_seconds` は比較対象外、質問・承認件数は実数で記録する。
- 利用者は`FA-SEM-002`を既存の`test_git_change_coverage.py` Git source fixtureへ替えるPlan変更を承認した。5 scenarioを維持し、既存不完全試行は効率根拠にしない。実base/head commit SHA、document-only scenarioのfixture file SHA、事前固定する受入条件、human time exclusionは05へ記録した。代替fixtureによるbaseline/candidate再試行と効率比較は未実施。
- c35の失敗分布に沿った16 Skillのdescription修正を96331d5cとして固定したが、96331d5cの30 query未達を受けて17 Skillの境界をさらに修正した。当初holdout `e4741026f799a216e55881768d2104f27a56fa6eacc5b023a7b2882396d091a4` は未使用のまま差し替え、現行は25 Skill×positive/negative各1件、50 query、canonical SHA-256 `11b22b6faa50f7e89ea980b53d8757347c65f3c3e347495873daa39fbf03de86`。完全一致はなく、旧train/validation/holdoutとの最大同一Skill内SequenceMatcher類似度は0.569（閾値0.58未満）。holdout schema/balance/non-overlap検証はPASS、formal holdoutは未実施。CI・dataset test・EVALSでAgent workspace非配布と一度限りの使用規則を維持した。
- 8c3da97aの正式trigger評価は738 attemptを記録したが、保存ログ監査でcompound shell Skill-read誤判定と4 attemptのnative W3C web searchを発見したため、222 PASS / 24未達の初回集計を受入値として採用しない。診断再集計は正確なSkill frontmatter read検出前後・repo-only違反の無効化で変動し、正式品質判定には使わない。runnerで外部web/MCPを無効化・検知し、nonzero compound shellでも実際に読めたSkill frontmatterだけを計上する修正を行った。評価ログのSHA・内訳・基準側監査値は05へ記録した。
- 固定candidate `c19db8b3`の正式trigger評価は738件中737 valid / 1 timeout、219/246 query PASS / 27未達（positive 102、negative 117）。同じparser・外部tool gateを適用したbaseline raw log再集計は211 PASS / 35未達で、candidateは+8 query PASSだが正式threshold未達。738 log/stderrのhash・存在・parse、外部web/MCP/network command、Git mutationを監査し、hash mismatch/parse error/external access/Git mutation/error itemは0。Codex internal inventory 31 callは全て空応答。resultと監査hash、metrics、残存失敗分布を05へ記録した。
- c19の27 query未達から18 Skill descriptionを追加調整した固定candidate `bcf5aca8bed82b434a98787eb80d1983565f78fa`は、738 attempt中737 valid / 1 timeout、218/246 query PASS / 28未達（positive 104/123、negative 114/123）で正式threshold未達。続くcandidate `c24346f4`の最初のrunはrunner既定queries-per-class=2で100 query / 300 attemptに留まったため、protocol-incompleteとして別保存し受入には使わなかった。`--queries-per-class 11`を明示した正規runは738 attempt中733 valid / 5 timeout、227 query PASS / 17 FAIL / 2 insufficient-valid-attempts（positive 111/123、negative 116/123）。全JSONL/stderrの存在、event hash、parse、外部web/MCP、shell network、Git mutationを監査し、hash mismatch/parse error/web・外部MCP/Git mutation/error itemは0。shell commandの`command -v curl`は存在確認のみで通信なし。Codex inventory 38 callは空応答。result SHA、protocol-incomplete run、全failure IDs、実行環境は05に記録した。query PASSはbcf5aca8比で9件増えたがformal threshold未達。現在は11 Skillのdescription boundary修正をcommit前に局所検証し、次candidate formal runを準備している。holdoutとremote CIは未実施でありAT-21は未完了。
- 固定candidate `d7d60384`の前段試行は標準sandboxのapp-server read-only failure 738件、sandbox承認付きのdeprecated `web_search_request` error後停止125件で、いずれも品質評価へ算入しない。現行Codex `0.172.0`の`web_search="disabled"` preflightはturn完了・外部tool 0で通過した。詳細とSHAは05に記録した。
- pinned Ruff 0.16.8、dprint 0.55.2による最終`format_tracked.py check`は、read-onlyなrepository indexを変更せず、削除済み7 tracked pathを外し、新規3 pathを含めた`/tmp`の一時Git indexでPASSした。checkで確認した改行のみ異なる既存18ファイルはLFへ正規化し、他の内容差は加えていない。`tests/test_format_tracked.py` 19件もPASS。`git diff --check HEAD`は通過したが、他のWindows作業treeのCRLF→LF警告が残る。patch whitespace validatorはCI event refがないためそのCLI実行を行っておらず、workflow/unit test 3件のみ通過した。実装branchのremote CIはpushをしていないため未実行。

全体では、18 OPSの実装は反映済みだが、再開後の固定candidate評価と独立holdout、効率実証、remote CI、最終差分reviewが未完了である。loopback依存テストは再実行で通過した。必要な未達を対象外へ移さず、完了条件を満たしたとは判定しない。

### 2026-11-29再開時点の全体判定

固定candidate `29e802c3`は224/246 query PASS（positive 106/123、negative 118/123）でformal trigger threshold未達。次snapshot `cf990cea`のrunner rawは237/246 PASSだったが、valid attemptのworkspace外readと全attempt共通workspaceが判明したため、正式受入値として採用しない。詳細なattempt・hash・未達ID・修正とUI query確認はPlan 05へ記録した。Figma/実画面の構造比較は`ui-target-analysis:validation:pos:0`、`neg:0`は別copyの承認者・証拠監査であり、利用者確認に従いnegativeを維持する。query datasetは変更していない。

Codex trigger runnerはattemptごとの独立workspace copy、workspace外path参照時の早期停止・invalid除外を実装した。修正後payload SHA-256は`e34f8e569bcf666fee017511dac82386abb0ee1b8b12220cd42174c9b75e2604`（319 files）、query record SHA-256は`b8cf6357914bd54847f66008d11ad6790f46f3a1952bb582ab926b4e37de6556`のまま。trigger suite 27/27、pinned `skills-ref` 39/39、Ruff 0.16.8 / dprint 0.55.2 tracked format/lint 321 files、description上限39/39、`git diff --check HEAD`はPASS。OS-level read denialはなく、command event監視・停止である限界はPlan 05に記録した。基準HEADは`29e802c3099e563030169b5b4e60c17ac9050a9d`。

このsnapshotのruntime preflightとformal trigger評価、独立holdout、変更Skillの実Agent成果物とJudge採点、5 scenario効率比較、remote CI、最終cross-acceptance reviewは未実施。userは現時点のfeature branch pushを明示承認した。mergeは行っていない。必要な未達を残したまま完了とは判定しない。

### 文書・実装間の差異

作業中に発見したlive guidanceと実装の差は、`test-condition-analysis`の`validate_readback` / `validate_saved_artifact`名、保存可能draftの実ファイル保存・本文再読込、`test-item-analysis`のprovider revision必須記述、`testware-implementation` / `snapshot_guard.py`の予約・CAS説明、`coverage-analysis`のprovider証拠要求、`qa-knowledge`のCAS説明、`qa-workflow`の削除済みclaim/reservation API参照、WCAG正式report保存とtest-only SQLite browser-handoff providerの責務にあった。該当する現行Skill・reference・template・fixture・Planを実際の契約に同期した。過去のcandidate outputにあるprovider revision/CAS記述は変更前の出力証拠として保持し、現行契約と混同しない旨を記録した。最終差分reviewでは`qa-workflow/SKILL.md`のhelper一覧に残ったclaim/reservation label、WCAG handoffに残る削除済みclaim lifecycle・native conditional write・CAS/reservation説明、旧claim error名、および新規handoff rowへ出力していた未使用claim ref/revisionを追加で確認した。これらを削除・修正し、通常workflow stateのJSON保存、`qa-workflow`のidentity/return/closure/resume責務、browser ownerのatomic start/releaseと実際に共有されたresourceの安全条件を区別した。handoffのoutput templateとMarkdown rendererも同じowner start/release・cleanup見出しへ同期した。test-only SQLite browser-handoff fixtureは維持し、formal report保存と分離した。`qa.reservation_root`は既存Contextの読取互換専用で新規Contextでは要求しない。旧APIを記録する2026-11-25調査report、PR #22 implementation record、Plan04の改修前調査記録は歴史的根拠として保持し、現行利用契約として扱わない。現時点の最終検索で追加のlive文書/実装不整合は見つかっていない。
