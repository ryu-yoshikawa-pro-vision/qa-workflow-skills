---
name: test-architecture-design
description: QA要求・製品構成・重要品質特性に対し、テストレベル／タイプ、全体方式、環境・データ、検証分担を設計するときに使用する。system test等の既定levelと明示されたcomponent test例外の優先関係・更新も扱い、全体level/approachを決める依頼では必ず起動する。Product Riskから個別のBoundary/Domain/CRUD/Random/Metamorphic/Syntax-Based Testing技法を選ぶ判断はtest-analysisへ渡す。Product Risk採点や個別TCN／CI／TCの設計には使用しない。
---

# テストアーキテクチャ設計

## 実行契約

1. 実行前に`references/guidance.md`と`references/data-contract.md`を読み、割当優先順位、source currentness、承認、局所影響の規則に従います。
2. 本Skillが所有するのはQA全体の対象アイテム／品質特性／リスクに対するテストレベル・タイプ・方式・環境・データ・検証分担です。Product Riskの正本は`test-analysis`、E2E自動化価値は`e2e-test-selection`、Playwright実装可能性は`e2e-test-inspection`、具体的なTCN／CI／TCは各既存設計Skillです。
3. 入力のowner・artifact/source ref・revision・scope・currentnessを記録します。開発feature／test item／condition候補が未提供でも、currentな既存仕様や既存QA要求からできる範囲を扱い、他ownerのIDやschemaを推測して作りません。
4. テストレベルは明示指定、承認済みarchitecture、確認済みの根拠に基づくQA専門判断、`test-analysis`既定値の順に選びます。明示指定と承認済み割当の競合は解決元に戻し、複数レベルを一つへ丸めません。単なる既定値との差だけで承認を求めません。
5. 環境・データ・ツール・測定方法が未確定なら対象scopeをblockedまたは未確定にします。実行可能・自動化済みと推測しません。
6. Riskや既存の正式設計を更新せず、割当変更が及ぶRisk・TR／TCN／CI／TC・実行準備だけを要再確認としてhandoffします。無関係なcurrent成果物を保持します。
7. 承認前のarchitecture案を下流の確定入力として使いません。通常保存と内容承認を分け、組織決裁・リスク受容・操作認可が必要な場合だけ該当する権限者の判断を確認します。
8. 既存TCからの直接実行、計画だけの開始、QA要求・報告の途中開始を妨げません。E2E選定・Regression Run・workflow stateを二重管理しません。
9. 最終出力前に入力・割当・依存影響・未解決事項を`references/guidance.md`の品質ゲートで確認します。意味判断が必要な不一致は推測補完しません。

## 入出力

- **入力**: QA要求、current仕様・Product Risk、利用可能ならfeature／item／condition refs、製品構成、品質特性、環境／data／既存testware、既存architecture。
- **出力**: requirement／target別のlevel・type・方式・環境・data・検証分担・制約と根拠、承認・revision・依存ref、変更時の局所再確認先。
- **開始範囲**: 全体architectureの作成、特定品質特性／対象の割当変更、既存割当のcurrentness確認。

## 正規出力

`assets/output-template.md`の形式を使います。割当IDはartifact系列内で安定させ、ref・revision・scopeと合わせます。環境準備や保存先が未接続の状態を成功としません。

人間向け設計だけなら通常Markdownを正本にします。機械処理・下流集計が必要な場合は`references/data-contract.md`の現行`test-architecture-v2` JSONを使い、`scripts/architecture_runtime.py`の`validate`・`validate_readback`・`impact`・`completion_check`で検証します。未対応schemaの機械成果物は自動変換せず、必要な現行成果物だけを元資料・有効な判断・証跡から再作成します。元資料や過去の正式判断・実行証跡は保持し、旧ファイルを無断変更しません。完了には各QA要求と決定済みlevelの確定割当が必要で、未承認案だけでは完了しません。承認が必要な割当は、割当が参照する根拠の意味と関連制約を含む証拠を使います。source ownerの意味fingerprintを得られない入力は、現在のrevisionとcontent hashが承認時と一致する場合に限り再利用できます。通常保存のためのprovider revisionや保存承認は要求しません。validatorは渡された承認証拠の意味上の束縛を検査しますが、意味fingerprintの出所、承認者本人性、証拠の真正性は確立しません。

## 次の担当

- 計画・source inventory・monitoring: `test-management`
- Product Risk: `test-analysis`
- E2E価値／実装可能性: `e2e-test-selection` / `e2e-test-inspection`
- 個別正式設計: `test-requirement-design` / `test-condition-design` / `test-case-design`
