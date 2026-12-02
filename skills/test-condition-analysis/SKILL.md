---
name: test-condition-analysis
description: 複数feature/item kindで再利用する条件候補、とくに未確認の非機能テスト条件を候補のまま抽出し、不足evidenceと適用可能なitem kindを整理するときに使用する。source/dependency/currentnessを確認し、Authority revision変更後は影響候補だけを特定する。同名異義CONDのID維持や分割・統合・廃止履歴を管理する。
---

# Test Condition Analysis

Identify common test-condition candidates independently of test-item analysis. Conditions may be identified before item candidates are final and may be shared across features or item kinds. They remain candidates until `test-condition-design` determines formal applicability, disposition, TCN, CI, and expected-result candidates.

## Start when

- A user asks to identify or maintain reusable common condition candidates from current sources.
- A changed Authority, source, or known item set requires condition impact analysis.
- Item and condition candidate artifacts are ready for advisory crosscheck.

Do not start for formal TCN / CI / disposition / expected-result design (`test-condition-design`), Product Risk (`test-analysis`), Authority or expected behavior (`spec-analysis`), test items alone (`test-item-analysis`), concrete test cases, or execution.

## Required work

1. Read the exact B snapshot and its separate `feature_registry.analyze()` report as `{ "snapshot": ..., "analysis": ... }`, plus current Authority/source refs. Preserve project/artifact refs, artifact and source revisions, snapshot hash, source inventory, feature IDs, and unknown areas. An `incomplete` report remains incomplete; reject `stale`, `blocked`, `idempotent`, mismatched, or malformed results. Do not replace B's validator.
2. Identify candidates across input constraints, boundaries, authorization, business states, transitions, recovery, external dependencies, data integrity, and nonfunctional concerns. A general checklist helps discovery but is not source evidence or an expected result.
3. Record stable `COND-*` IDs, intent, candidate kind, applicable item kinds, feature/known item refs, Authority entity refs, source refs/revisions, candidate state, unknowns, history, and currentness.
4. Reuse an existing ID only for the same meaning. Same-name candidates with different meaning keep separate IDs. A split or merge creates new IDs and history; retirement is explicit and never permits ID reuse.
5. Use `scripts/condition_candidates.py` for deterministic identity allocation, history, source impact, and non-formal crosscheck. A `materialize` previous artifact is accepted only when its schema and content fingerprint validate and its `scope` and `artifact_ref` match the current request. `no_change` means only that candidate content is unchanged; report the separate analysis state, issues, unresolved condition IDs, and recheck targets. `valid` is structural validity only. The crosscheck considers only supplied candidate pairs; it never expands the full item × condition Cartesian product.
6. Report possible missing item refs, item candidates without a pair proposal, condition candidates without a pair proposal, incomplete source population, and unconfirmed candidates as review prompts. Do not decide applicability, exclusion, duplication, or coverage.
7. Keep candidate counts, E-owned applicability/formal-design results, and execution counts separate. D outputs `null`/not-provided for measurements owned by E or execution owners; zero candidates do not mean 100% coverage.

`feature_inventory_context.current_change_ids` is required for both item and condition candidates and is the exact event population from `feature-analysis.event_change_ids`, including unclassified changes; it is not all retained DIF history. The snapshot and analysis handoff must match, and consumers do not re-fetch Git. Prior machine artifacts without the current context/history contract are not read or migrated automatically; preserve them unchanged and rebuild current candidates from available source material and valid decisions/evidence. Current-format IDs and append-only history remain stable across ordinary updates. A well-formed item ID that is not present is reported as unconfirmed with a recheck request; D does not create the item or decide that it is formally rejected.

## Save and resume

The artifact owner is `test-condition-analysis`; `artifact_ref` is a logical owner ref, not a file path. Save to the allowed root with ordinary filesystem operations. Before replacement, compare the actual current artifact with the candidate and check ID continuity, retirements, reasons, and source changes. After saving, read the current file and validate its structure, identity, content fingerprint, history, and currentness. The helper does not persist data or establish permission and approval. No provider revision, CAS, save approval, or write receipt is required. If a save result is uncertain, read the target file before retrying. Re-evaluate only candidates affected by changed evidence refs.

Use `assets/output-template.md` and the contracts in `references/guidance.md` and `references/data-contract.md`.
