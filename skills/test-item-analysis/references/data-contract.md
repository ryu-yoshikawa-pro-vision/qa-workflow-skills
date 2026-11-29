# Test item candidate data contract

## B input

The `feature_inventory` request value is the B-owned snapshot paired with the separate result of `feature_registry.analyze()`:

```json
{
  "snapshot": { "schema_version": "feature-inventory-v1" },
  "analysis": {
    "status": "complete",
    "reasons": [],
    "metrics": {},
    "handoff": {}
  }
}
```

`snapshot` is the exact object analyzed by B. D requires its `project_ref`, `artifact_ref`, `artifact_revision`, `source_revision`, `expected_source_ids`, `sources`, `features`, `candidates`, `changes`, and `unknown_areas`. B's `analysis` result and handoff field sets are checked against the published contract; the snapshot SHA-256, identity/revision tuple, source inventory, feature projection, IDs, boundary state, and derived metrics must agree. D does not invoke B's persistence path or duplicate B's full validator.

The only current analysis statuses accepted by D are `complete` and `incomplete`. An incomplete analysis can be used for local candidate work, but D stores `analysis_status: incomplete`, preserves partial sources and `unknown_areas`, and does not treat the population as complete. `stale`, `blocked`, and `idempotent` results have no current handoff and are rejected. `project_ref` must equal D's scope.

## JSON input boundary

The standalone CLI accepts strict UTF-8 JSON up to 16 MiB. Duplicate object keys, malformed JSON, non-finite constants such as NaN or Infinity, and inputs beyond the byte limit return a blocked result. Canonical serialization also rejects non-finite values; item and condition packages carry byte-identical parsing helpers.

D derives the feature source ref as `{owner: "feature-analysis", scope: project_ref, artifact_ref, revision: artifact_revision, content_hash: handoff.snapshot_sha256}`. It separately preserves B's `source_revision`, source inventory, expected source IDs, feature IDs, and unknown areas in `feature_inventory_context`. This ref's stored artifact revision and snapshot hash are not the source revision and are not D's candidate fingerprint.

Other source refs use `{owner, scope, artifact_ref, revision, content_hash}`. Within a current invocation, each logical source `(owner, scope, artifact_ref)` may have one revision/hash only; duplicate exact refs and competing current revisions are rejected. Historical `source_refs` may retain older source versions. Currentness is derived from logical source identity and the exact revision/hash, independent of input order.

## Candidate artifact

Schema `test-item-candidates-v1` contains owner, scope, logical artifact ref, feature inventory ref and context, feature population and boundary state, historical and active source refs, item rows, retained ID history, change events, and a canonical content fingerprint. The legacy-named `previous_artifact_revision` field stores the prior artifact's `content_fingerprint`; it is not a provider revision. Item rows contain stable item ID, name, description, kind, status, parent IDs, multiple feature refs, evidence refs, and derived currentness.

The content fingerprint is SHA-256 over canonical UTF-8 JSON with sorted keys and compact separators, excluding only `content_fingerprint`. It identifies this candidate payload and supplies the candidate source revision to downstream formal design; it is not an approval or proof of persistence. Stable IDs are never allocated from names or reused after retirement.

Older v1 artifacts without `feature_inventory_context` remain readable if their semantic fields, history, refs, and fingerprint validate. They cannot establish a complete B population in crosscheck. A later materialization attaches the current B context while preserving existing IDs and history; it does not rewrite historical events. Legacy event IDs are checked against their legacy event-body fingerprint. New appended event IDs bind the event body, sequence, and previous event ID, so repeated updates with the same reason/evidence remain unique and deterministic.

An explicit merge records the new ID's links to its source IDs. Each merge source must also be explicitly retired in the same update with current evidence; otherwise the merge is rejected so the old and merged items cannot remain active together. Retired IDs remain in `id_history` and are never recycled.

## Materialization result

`valid` means that the request and candidate artifact satisfy D's structural contract. It does not mean the analysis is complete, the candidate is approved, or an artifact was saved. `status: no_change` means only that the candidate content is unchanged. The result separately returns `analysis_status` (`complete` or `incomplete`), current issues, stale/unknown/recheck item IDs, unrepresented feature IDs, and the item identification metric. `item_candidate_coverage` is `{status, basis, numerator, denominator, rate, zero_denominator}` over confirmed active features only: features that are neither `retired` nor `unknown`. Only when `status` is `measured` are `numerator` (confirmed active features represented by non-retired items), `denominator` and `rate` set. In every `not_measurable_*` state (`zero_denominator`, `incomplete_population`, `unknown_feature_status`, `stale_or_unknown_items`, checked in that order) numerator, denominator and rate are all null, so an unconfirmed population is never reported as measured or 100%. `test-condition-analysis` crosscheck uses the same shared rule and returns an identical metric. It is a candidate identification metric only and does not change Authority, TCN/CI, Disposition, or formal coverage. A known active feature without an item candidate keeps `analysis_status: incomplete` and an `unrepresented_feature_candidates` issue, even when no candidate content changed. A feature whose B status is `unknown` is not confirmed active: it is returned in `unknown_feature_ids` with a non-blocking `unknown_feature_status` issue, keeps `analysis_status: incomplete`, and makes the identification metric `not_measurable_unknown_feature_status` (null rate and denominator). Retired items are excluded from `stale_item_ids`, `unknown_item_ids`, `recheck_item_ids`, and the `source_stale` and `source_unknown` issues, and a source change appends no `source_changed` event to them; their stored `currentness` remains derived from their evidence so existing artifacts keep validating. `impact` likewise reports retired items in `retired_item_ids`, not in `impacted_item_ids`, `source_unknown_item_ids`, or `unaffected_item_ids`.

For `no_change`, `candidate` is the prior validated artifact unchanged: stable IDs, history, and fingerprint are preserved and no event is appended. Diagnostics and metrics are recomputed from the current input and candidate projection so a repeated request cannot hide an incomplete B analysis, source/currentness uncertainty, or candidate gap. Candidate identification metrics remain separate from formal coverage and execution.

## Storage handoff

The candidate helper does not persist files, select a provider, or carry a generic save claim. Save the validated candidate to the allowed root using ordinary file operations. Before replacing an existing artifact, compare the actual current file to the candidate and check stable IDs, key changes, retirements, and evidence. After saving, read the current file and check it with `validate_saved_artifact` and the owner `validate` / `impact` operations. A content hash identifies bytes; source revisions identify upstream versions; neither creates a provider revision or CAS contract. Do not claim that the validator authenticated permissions, approvals, persistence, or the readback source.

Existing feature, Authority, TR, TCN, CI, TC, and workflow artifacts remain owned by their existing Skills and are read by ref only.

## Formal design handoff

`item_candidates.py`の`formal_design_sources`操作は、検証済みの候補artifactを`formal-design-v1`の根拠source行へ投影します。各active候補は`{ref: "<artifact_ref>#ITEM-xxx", revision: <候補のcontent_fingerprint>, currentness}`になり、currentnessは候補のevidence refを現在のsource refと照合して決まります。正式なtest item（`TI-*`）は`test-condition-design`が採番し、D候補の行を`source_ref`として引用します。候補を自動で正式採用しません。
