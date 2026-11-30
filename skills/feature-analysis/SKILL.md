---
name: feature-analysis
description: 機能・source inventoryの抽出完全性、網羅率と分母（未確認sourceを0件扱いしないこと）を確認するときに使用する。初回QA、PR更新、merge/release、仕様改版でUI・API・batch・連携・認可・data処理の機能ID、source境界、差分と影響も分析し、機能IDの分割・統合・廃止履歴を更新する。source抽出とtest coverageは区別し、テスト網羅率だけの確認はcoverage-analysisへ渡す。
---

# 製品機能と開発差分の分析

## 実行契約

1. 利用者が指定したsource、許可された作業範囲、既存機能台帳を確認します。Issue、仕様、設計、コード、既存テスト、PR差分のrevision・scope・取得制限・未知領域をsource別に保持します。
2. UI、API、batch、外部連携、認可、data処理を含む意味上の機能を階層化します。file pathを機能IDにせず、実装refは別に記録します。
3. 機能IDはsemantic identityに結び付け、renameやpath移動で再採番しません。split、merge、retireは旧IDと履歴を残します。
4. 差分を`impact`、`no_impact`、`out_of_scope`、`unclassified`、`unresolved`に分類します。正式な対象外・無影響判断には必要な人間の判断と根拠を記録し、単なるapproval文字列で認証済みと主張しません。
5. Git sourceは`scripts/git_source_inventory.py`でfull SHAのtreeとbase→head差分を取得し、`scripts/reconcile_git_coverage.py`で全変更pathとDIFを照合します。pagination・submodule・権限・未解析pathを隠しません。
6. `scripts/feature_registry.py`でsource母集団、機能階層、候補、変更分類、履歴、分母0、今回のevent変更母集団を検証します。completeは申告した境界内の機械検証であり全製品機能の発見保証ではありません。
7. 成果物依頼は既存正本を更新し、指定がなければ許可されたQA root内の`features/feature-registry.json`へ保存します。更新前に実ファイルと差分を確認し、既存ID・履歴を保ちます。通常保存にCAS、専用provider、認証callbackを要求しません。
8. 保存後は実JSONを読み、schema・ID・履歴・event変更母集団・source refs・snapshot hash・現在性を検証します。現行schemaに適合しない旧機械成果物は自動変換せず、旧ファイルを保全して元sourceと有効な判断から現行形式を再作成します。保存不能や曖昧な正本は正しく報告し、読取・分析を続けられる範囲は続けます。
9. 下流へ機能ID、同一の`event_change_ids`母集団、source refs/revisions、未分類・未知領域、成果物ref・revisionを渡します。仕様Authorityは`spec-analysis`、Product Riskは`test-analysis`、正式TCNは`test-condition-design`のowner責務です。

## リソース

- 分析手順: `references/guidance.md`
- JSON契約: `references/data-contract.md`
- 出力例: `assets/output-template.md`
- 機能一覧・履歴検証: `scripts/feature_registry.py`
- Git tree・差分列挙: `scripts/git_source_inventory.py`
- Git差分照合: `scripts/reconcile_git_coverage.py`
