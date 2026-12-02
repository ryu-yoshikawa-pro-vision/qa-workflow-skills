# Repository・QA Skillレビュー指摘と削減候補の追対応

## Goal

[直前のrepository・QA Skillレビュー](2026-12-02_195836_repository-and-skills-review-repair.md)で残った指摘と、今回提示された削減候補を、既存契約を保ちながら修正する。各修正後に差分を再レビューし、actionable findingがなくなるまで修正とレビューを反復する。

## Current state

- 直前Planでは8件を実装済みだが、記録上、case `重複` dispositionのruntime `HANDLINGS`・`covered_by_entity`とdeterministic validator・guidanceの定義が同期していない。
- `publish_git.py`はdefault branchをfetch側remoteで検査し、ref・push・readbackを別コマンドで行う。各操作が同一の保存先と期待OIDを指すことを防御的mockで固定する。
- `context_artifact_store.py`の`write`は保存後に同じrefを`read`し、canonical本文一致を検証してreadbackを返す。context-signal-auditの手順には同じ保存への追加`read`も記載されており、機械側readbackとの重複を解消する。
- test-case-design、item/condition analysis、context-signal-auditには既存runtime・validator・testがある。新しい共通runtimeやvalidatorを追加せず、現在の経路を確認して修正する。
- 読取専用の状態確認ではbranch `review/repository-and-skills`、HEAD `c433841020d96b080d501716b394edd743858f71`を確認した。tracked diffはなく、直前Planはindexにないuntracked fileとして存在する。従ってHEADとの不一致はtracked変更ではなく、PlanファイルがHEAD外である状態に由来する。

## Existing contracts

- [AGENTS.md](../../AGENTS.md)、[PLANS.md](../../PLANS.md)、[QA Skill設計・開発の共通原則](../reference/qa-skill-design-principles.md)、[CODE_REVIEW.md](../../CODE_REVIEW.md)に従う。特にPRN-01〜09、Q01〜12、既存runtime・標準機能の優先、不要な防御と重複の削減、実装・文書・test・CIの同期を適用する。
- 直前Planと未改修Skillの契約を維持する。修正は既存入力、出力、ID・scope、freshness、partial rerun、readback、CI check nameの互換性を壊さない。
- publish testはGit command境界をmockして保存先の同一性と拒否順序を確認する。実remoteへの接続・push、commit、merge、release、外部review serviceは行わない。
- reviewはrepository内の差分と契約に対する再レビューを指す。各iterationで修正と検証を終えたdiffを再確認し、ゼロ actionable findingsになるまで続ける。

## Scope

### Included

1. **testware publishの検査・公開・readback同一性** — `skills/testware-implementation/scripts/publish_git.py`、`tests/skills/runtime/test_non_e2e_publish.py`、`skills/testware-implementation/references/guidance.md`。fetch/preflightで見た保存先、実push先、OID/ref、readback先が一致しない構成をpush前に拒否する。mock testはendpoint/ref/OIDの不一致と、拒否時にpushが呼ばれないことを確認する。guidanceはOIDが証明する範囲を実装に合わせる。
2. **test-case-designのverificationとclosure** — `skills/test-case-design/scripts/runtime_contract.py`、`case_structure.py`、`evals/deterministic/validator.py`、`evals/output/evals.json`、重複dispositionを扱う`evals/output/cases/case-003/{input.md,expected.json}`、`SKILL.md`、`references/guidance.md`、`tests/skills/runtime/test_case_structure.py`、`test_case_runtime_v1_cutover.py`、`test_runtime_contract.py`、workflow integration tests。verification時に`ready`を現在のcanonical input・candidate・runtime evidenceから再判定し、partial rerunでcarryされたscope外CIもclosure判定へ反映する。`重複` dispositionの扱い、validatorの許可値、covered-by参照、guidance、fixture/testを同じ契約に同期する。inactive TCの同一runtime内の冗長処理だけを削減し、ID保持、inactive/reactivation/deletion、partial scopeの意味を維持する。
3. **item/condition previous artifact検証** — `skills/test-item-analysis/scripts/item_candidates.py`、`skills/test-condition-analysis/scripts/item_artifact_contract.py`、`condition_candidates.py`と`tests/skills/runtime/test_test_item_condition_analysis.py`等の既存focused test。previous artifactの構造・revision・scopeを現行requestと照合し、既存key定義で重複identity/keyを拒否する。既存の単体利用/copy契約を維持し、別の共通validatorを作らない。
4. **context-signal-audit保存readbackの重複** — `skills/context-signal-audit/SKILL.md`、`references/guidance.md`と`tests/skills/runtime/test_context_artifact_store.py`。既存`write`の内部readback・content照合を保存確認の正本として説明し、同じ保存へのAgent側追加`read`指示を削る。write返却readbackと直接readの完全一致を確かめる既存testは維持し、signal batchでも確認する。後続の再利用・訂正時に必要なreadは残す。
5. **semantic CIの重複** — `.github/workflows/validate-skills.yml`、`deterministic-output-evals.yml`、`semantic-output-evals.yml`とworkflow契約test。専用semantic jobと同じevents・対象pathで重複するsemantic commandsだけを集約し、standalone semantic jobと他の既存job/status名を保つ。path filterは追加しない。
6. **READMEのCLI重複** — `README.md`の重複した評価CLI説明を一箇所へ整理し、必要なら正本の`EVALS.md`や各runtime READMEへリンクする。CLIの実際の引数・検証境界は維持する。
7. **同一runtimeの重複同期assert** — 関連する既存runtime contract testのみ。重複したassertを整理するが、runtimeを単体copyして利用できる契約と、その複製/移植性を守るassertは残す。新しい同期機構は追加しない。

### Excluded

- 新規Skill、共通validator/helper、保存基盤、認証、lock/CAS、追加承認gate、関係のないcleanup。
- 実remote・実公開先への接続や更新、Git state mutation、CI設定の外部変更、branch protectionの変更。
- 削減を理由に必要なfailure/readback証拠、copy/移植性契約、既存required check、inactive/partial rerun semanticsを取り除くこと。

## Risks and assumptions

- **確認済み**: 現行CIはstandalone semantic workflowに加えてdeterministic workflow内でもsemantic validation/testを実行している。実path coverageとstatus名を照合してから重複を除く。
- **確認済み**: 直前Planは`重複`をruntime経路で保持した一方、validator/guidanceへ同期していないと記録している。意味は既存`HANDLINGS`・`covered_by_entity`と対応するtestから導出し、新しいdisposition意味を作らない。
- **仮定**: previous artifactの最小検査は既存artifact parser・identity・scope keyで実施できる。不足が判明した場合も対象Skill内の最小変更に留める。
- mock testでendpointまたはOIDの一致を証明できない構成は、そのpublish操作を拒否する。独立した他の作業は続行できる。

## Implementation order and ownership

Parentはscope、agentへの実装担当割当、差分統合、iterationごとの再レビューと完了判定を保持する。各担当は割当pathに限り、共有workspaceの既存差分を戻さない。

1. **Publish担当** — item 1のscript・test・guidance。
2. **Test-case担当** — item 2のruntime・validator・Skill文書・focused tests。
3. **Item/condition担当** — item 3のruntimeとfocused tests。test-case担当の共有runtime変更とは別ファイルownerを維持し、必要な統合はParentへ報告する。
4. **Context/docs/CI担当** — items 4〜7のcontext-signal-audit、workflow、README、重複assert test。重複同期assertの対象ファイルは着手時に実コード上で特定し、item 3のcopy契約を残す。
5. **Parent integration/review** — 各担当のfocused validationを個別判定し、全差分をレビューする。findingまたはscope内の削減漏れがあれば担当へ修正を戻し、再検証後に全体再レビューする。scope外判断が必要なfindingはその範囲だけblockedとして報告する。

## Validation

各コマンドは個別に実行・判定し、aggregate statusで失敗を隠さない。

- Publish: `python -m unittest discover -s tests/skills/runtime -p 'test_non_e2e_publish.py' -v`。mockでfetch/push/readbackのendpoint/ref/OID一致と不一致時のpush未実行を確認する。
- Test-case: `python -m unittest discover -s tests/skills/runtime -p 'test_case_structure.py' -v`、`python -m unittest discover -s tests/skills/runtime -p 'test_case_runtime_v1_cutover.py' -v`、必要なworkflow integration test。false-ready、partial rerun carry、`重複` disposition closure、inactive TCの既存lifecycleを確認する。
- Item/condition: `python -m unittest discover -s tests/skills/runtime -p 'test_test_item_condition_analysis.py' -v`および関連generator-focused test。previous artifactの不一致・scope mismatch・duplicate keyを拒否し、有効なcopy/reuseを維持する。
- Context: `python -m unittest discover -s tests/skills/runtime -p 'test_context_artifact_store.py' -v`、`python -m unittest discover -s tests/skills/runtime -p 'test_context_owner_verifiers.py' -v`、関連workflow state test。write自身が保存後readbackを返すこと、返却readbackと直接readが一致すること、後続のreuse/readback契約を確認する。
- CI/README/docs: semantic/deterministic workflow contract test、READMEのCLI正本との整合、`python scripts/skills/evals/semantic/validate.py`を個別確認する。semantic workflowの既存required status名と実対象pathを維持する。
- 統合後: `python -m unittest discover -s tests/skills/runtime -p 'test_*.py' -v`、`python -m unittest discover -s tests/skills/evals/deterministic -v`、`python -m unittest discover -s scripts/skills/evals/semantic/tests -v`、`python -m unittest discover -s tests/skills/evals/semantic -v`、`python scripts/format_tracked.py check`を個別に実行する。
- 各repair pass後にdiffをCODE_REVIEW.mdと本Planへ照合する。actionable findingが残る場合は修正・個別検証・再レビューを続け、findingがゼロになるまで完了にしない。

## Review iterations

- publish endpointの有効fetch/push URLを一度照合し、後続操作が同じremote名を使う実装を確認した。並行Git設定変更の防止、URL直渡し、追加照会は通常契約で必要な制御と確認できず追加しない。Gitのrewrite・認証helperとの相互作用を増やさないため、公開中は対象remote設定を変更しない運用前提をguidanceへ明記した。mock testは同一endpoint/ref/OIDとreadback、不一致時のpush未実行を検証し、再レビューでactionable findingなし。
- **P2修正**: normal partial rerunで不完全なcarried TCがある場合、そのTCの未解決理由が消える問題を修正した。carried TCの`test_case_steps_missing`等をreadiness再判定後も保持し、同じcaseへcoverage closureを誤って割り当てない。`tests/skills/runtime/test_case_structure.py`の`test_partial_rerun_counts_only_verified_complete_carried_ci_closure`がcarried-only closureと不完全carryの理由保持を確認し、修正後の独立レビューで解消を確認した。
- **Low修正**: malformed closure CI referenceの型をclosure対象として照合する前に拒否し、invalid値が通常のCI identityへ流れないことを追加検証した。`test_malformed_closure_ci_reference_returns_invalid_evidence`がunresolved resultの保持と不正evidence拒否を確認し、修正後の独立レビューで解消を確認した。
- **最終validation PASS**: `python3 -m unittest discover -s tests/skills/runtime -v` は1,464 tests / 1,457.295秒、`python3 -m unittest discover -s tests/skills/evals/deterministic -v` は684 tests / 343.482秒で完了した。`scripts/skills/evals/deterministic/tests`は12 tests、`scripts/skills/evals/semantic/tests`は27 tests、`tests/skills/evals/semantic`は14 testsがそれぞれPASSし、semantic validatorは39 skills / 227 casesを受理した。CI contract testsは3 tests PASS。
- **format/lint/diff PASS**: Ruff 0.16.8とdprint 0.55.2を使い、`python3 scripts/format_tracked.py check`は`All checks passed!` / 321 files already formatted。`git diff HEAD --check`はexit 0で、GitのCRLF→LF normalization warningのみ。Plan自体はuntrackedのため、更新後にdprintで個別確認する。
- **Git状態・scope確認**: branch `review/repository-and-skills`、HEAD `c433841020d96b080d501716b394edd743858f71`。Plan作成時のtracked diffなし・旧Plan untrackedという状態を保持し、旧Planの削除・書換えはしていない。現在のread-only statusは49 tracked modifications（削除なし）と、旧Plan、新Plan、TC-OUT-003のinput/expected各1件のuntracked pathsである。旧Plan記載のexploratory/regression/Project Context変更とそのtestsは同Plan scope、TC-OUT-003 fixtureは本Plan item 2 scope。formatter起因のscope外変更は見つからなかった。
- **文書と実装の同期**: context-signal-auditの重複read指示をwrite内部readbackに合わせて修正し、READMEの評価CLI重複をEVALS参照へ整理した。`重複` dispositionのruntime・validator・guidance・fixtureを同期し、item/condition previous artifact契約も文書とtestへ反映した。公開中のremote設定不変条件はscriptが排他lockを提供するという意味ではなく、guidanceで明示した通常運用上の前提であり、URL直渡しやGit設定lockは追加しない。現在、未対応の文書・コード差異はない。

## Blocked conditions

- 検査先・push先・readback先またはOID/refの同一性を確認できないpublish条件はpush前に拒否する。
- existing contractからpartial rerun carry、disposition、previous artifactの意味を決められない箇所は勝手に補わずParentへ戻す。その箇所以外の独立作業は続行する。
- semantic path filterがrequired statusを安定して維持できるか確認不能ならpath filterを加えず、job/status名と全triggerを保つ。
- 必須validation失敗・未実行、またはactionable findingが残る間は完了にしない。新たな外部操作やscope変更が必要な場合は当該項目をblockedにする。

## Completion criteria

- 直前レビューの全findingと今回の全削減候補がmust-fix / should-fix / defer / reject / needs-humanのいずれかに根拠付きで整理され、scope内の必要対応が完了している。
- publish検査・公開・readbackは同じ保存先/ref/OIDを扱うことがmockで証明され、不一致時にpushを呼ばない。実remoteへの接続・公開はない。
- test-case ready再判定、partial rerunのcarried CI、`重複` disposition、item/condition previous artifactとscope/key検証が既存contract・Skill文書・validator・testsで同期し、inactive/copy semanticsが保持される。
- context-signal-auditではwrite内部のsave後readbackを使い、重複するAgent側readを要求しない。READMEのCLI単一説明、semantic CIの非重複化、同一runtime同期assertの削減が成立する。readback比較test、standalone copy契約、必須CI statusは維持される。
- 記載したvalidationがすべてPASSし、最終diffを再レビューした結果actionable findingがゼロである。未実行・失敗や残件をPASSまたは完了扱いしない。
