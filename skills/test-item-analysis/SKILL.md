---
name: test-item-analysis
description: 画面・API・batch・component・event・data flowなどをtest itemとして一覧化し、階層・stable ID・機能との対応・source根拠・status・変更履歴・影響を維持するときに使用する。未実装画面や予定APIも対象候補として根拠付きで整理する。機能inventory自体の抽出はfeature-analysis、仕様・Risk・formal condition・実行は各ownerへ渡す。
---

# Test Item Analysis

Manage test items as a separate, stable inventory. A test item is a product element to be tested; it is not a product feature, UI structure, specification, risk, test requirement, formal test condition, coverage item, test case, or execution result.

## Start when

- A user asks to identify, create, update, split, merge, retire, or trace test items.
- A current product feature inventory or authorized specification/UI source needs candidate test items.
- A source revision changed and the affected item candidates need impact analysis.

Do not start for product feature discovery alone (`feature-analysis`), UI structure alone (`ui-target-analysis`), expected behavior or Authority (`spec-analysis`), Product Risk (`test-analysis`), TR (`test-requirement-design`), formal item-specific TCN/Disposition/CI (`test-condition-design`), concrete test cases (`test-case-design`), or test execution.

## Required work

1. Read the exact B snapshot and its separate `feature_registry.analyze()` report as `{ "snapshot": ..., "analysis": ... }`. Preserve project/artifact refs, artifact and source revisions, snapshot hash, source inventory, feature IDs, and unknown areas. Accept `incomplete` only as incomplete input; reject `stale`, `blocked`, `idempotent`, mismatched, or malformed results. Do not replace B's validator.
2. Read the current prior `test-item-candidates-v1` artifact when one exists and compare its IDs and history before replacing it. `materialize` accepts a previous artifact only when its schema and content fingerprint validate and its `scope` and `artifact_ref` match the current request. Never use a path, name, test level, or display title as an item ID.
3. Identify candidate items from their evidence. Keep UI, API, batch, component, event, integration, data, security, and nonfunctional targets in scope where supported. Reuse one stable item ID across test levels.
4. Decide identity from meaning and evidence. Reuse an active ID only when the candidate is the same item. A split or merge creates new IDs with explicit relation history; retire old IDs only through an explicit retirement with evidence. Names are not identity: same-name items may remain separate, and differently named items are not silently merged.
5. Retain parent/child references, multiple feature references, implementation status (`planned`, `unimplemented`, `implemented`, `unknown`), source evidence, and append-only history. Reject missing references and parent cycles.
6. Use `scripts/item_candidates.py` for deterministic allocation and contract checks. `no_change` means only that candidate content is unchanged; report the separate analysis state, issues, gaps, currentness/recheck IDs, and metrics. `valid` is structural validity only. The helper creates only a candidate payload; it does not write the artifact or establish permission and approval.
7. Report uncovered known feature candidates and source uncertainty separately. Only calculate feature-to-item candidate identification over a complete, nonempty, current feature inventory. Do not turn unknown scope, unknown-status features, stale items, or a zero denominator into 100%. Retired items are excluded from stale/unknown/recheck state and need no revalidation.
8. Hand `ITEM-*` refs, candidate revision fingerprint, source refs/revisions, validator evidence, gaps, and unknowns to `test-condition-analysis` and `test-condition-design`. Candidate correspondence is advisory; do not decide item-condition applicability, formal coverage, expected results, or execution.

`feature_inventory_context.current_change_ids` is required and is the exact event population produced as `feature-analysis.event_change_ids`, including unclassified changes; it is not the full retained DIF history. The saved B snapshot and analysis handoff must agree, and consumers do not re-fetch Git. A prior machine artifact that does not meet this current contract is not read or migrated automatically; preserve it unchanged and rebuild a current candidate only from available source material and still-valid decisions/evidence. Current-format items keep stable IDs and append-only history across ordinary updates.

## Save and resume

The artifact owner is `test-item-analysis`; `artifact_ref` is a logical owner reference, not a file path. Save to the allowed root with ordinary filesystem operations. Before replacement, compare the actual current artifact with the candidate and check ID continuity, retirements, reasons, and changed conditions. After saving, read the current file and validate its structure, identity, content fingerprint, history, and currentness. No provider revision, CAS, save approval, or write receipt is required. If a save result is uncertain, read the target file before retrying. Revalidate only impacted items.

Use the output format in `assets/output-template.md` and detailed contracts in `references/guidance.md` and `references/data-contract.md`.
