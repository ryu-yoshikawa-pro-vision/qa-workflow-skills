"""Stable test-item candidate identity, history, revision and impact contract."""

from __future__ import annotations

import copy
import re
import sys
from typing import Any

from candidate_support import (
    ITEM_ID,
    ITEM_KINDS,
    ITEM_STATUSES,
    ContractError,
    active_source_refs,
    artifact_content_sha256,
    canonical_bytes,
    derive_currentness,
    feature_inventory,
    fingerprint,
    identification_coverage,
    make_result,
    source_identity,
    source_key,
    source_ref,
    source_refs,
    strict_loads,
    string_list,
    text,
)
from candidate_support import (
    validate_item_artifact as _validate_item_artifact,
)

SCHEMA = "test-item-candidates-v1"
OWNER = "test-item-analysis"
DRAFT_REF = re.compile(r"^@draft:([a-zA-Z0-9][a-zA-Z0-9._-]{0,63})$")
IDENTITY_ACTIONS = {"new", "reuse", "split", "merge"}


def _issue(code: str, message: str, *, blocking: bool = True) -> dict[str, Any]:
    return {"code": code, "message": message, "blocking": blocking}


def _sort_sources(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    return sorted(rows, key=source_key)


def _source_union(*groups: list[dict[str, str]]) -> list[dict[str, str]]:
    by_key = {source_key(row): row for group in groups for row in group}
    return [by_key[key] for key in sorted(by_key)]


def _same_source(left: dict[str, str], right: dict[str, str]) -> bool:
    return source_key(left) == source_key(right)


def _core(artifact: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value for key, value in artifact.items() if key != "content_fingerprint"
    }


def validate_artifact(value: Any) -> dict[str, Any]:
    return _validate_item_artifact(value)


def _history_event(
    item_id: str,
    action: str,
    reason: str,
    related: list[str],
    evidence: list[dict[str, str]],
    history: list[dict[str, Any]],
) -> dict[str, Any]:
    event = {
        "item_id": item_id,
        "action": action,
        "reason": reason,
        "related_item_ids": sorted(set(related)),
        "evidence_refs": _sort_sources(evidence),
    }
    event["event_id"] = fingerprint(
        {
            "event": event,
            "sequence": len(history),
            "previous_event_id": history[-1]["event_id"] if history else None,
        }
    )
    if event["event_id"] in {row["event_id"] for row in history}:
        raise ContractError(
            "history_event_id_collision", "history event ID is already allocated"
        )
    return event


def materialize(request: dict[str, Any]) -> dict[str, Any]:
    required = {
        "operation",
        "scope",
        "artifact_ref",
        "feature_inventory",
        "source_refs",
        "previous_artifact",
        "candidates",
        "retirements",
    }
    if set(request) != required or request.get("operation") != "materialize":
        raise ContractError("request_schema", "materialize request fields do not match")
    scope = text(request["scope"], "scope")
    artifact_ref = text(request["artifact_ref"], "artifact_ref")
    inventory = feature_inventory(request["feature_inventory"])
    if inventory["project_ref"] != scope:
        raise ContractError(
            "scope_mismatch", "feature inventory project_ref does not match scope"
        )
    current_sources = active_source_refs(request["source_refs"])
    feature_source = source_ref(inventory["feature_source_ref"])
    if source_key(feature_source) not in {source_key(ref) for ref in current_sources}:
        raise ContractError(
            "feature_source_missing",
            "source_refs must include the current feature inventory ref",
        )
    previous = request["previous_artifact"]
    if previous is not None and not isinstance(previous, dict):
        raise ContractError(
            "previous_artifact_invalid", "previous_artifact must be an object or null"
        )
    if previous is not None:
        validate_artifact(previous)
        if previous["scope"] != scope:
            raise ContractError(
                "previous_artifact_scope_mismatch",
                "previous artifact scope must match the current scope",
            )
    if not isinstance(request["candidates"], list) or not isinstance(
        request["retirements"], list
    ):
        raise ContractError(
            "candidate_list_invalid", "candidates and retirements must be arrays"
        )
    if previous is not None and previous["artifact_ref"] != artifact_ref:
        raise ContractError(
            "artifact_ref_mismatch", "artifact_ref cannot change across revisions"
        )

    old_items = {
        row["item_id"]: copy.deepcopy(row)
        for row in (previous["items"] if previous else [])
    }
    old_history = copy.deepcopy(previous["history"] if previous else [])
    old_ids = set(previous["id_history"] if previous else [])
    historical_sources = previous["source_refs"] if previous else []
    allocated = sorted(old_ids)
    max_id = max((int(value.split("-")[1]) for value in allocated), default=0)
    candidates = request["candidates"]
    if any(not isinstance(row, dict) for row in candidates):
        raise ContractError("candidate_invalid", "each candidate must be an object")
    candidate_fields = {
        "candidate_key",
        "identity_action",
        "item_id",
        "related_item_ids",
        "reason",
        "name",
        "description",
        "kind",
        "status",
        "parent_item_refs",
        "feature_refs",
        "evidence_refs",
    }
    if any(set(row) != candidate_fields for row in candidates):
        raise ContractError("candidate_schema", "candidate fields do not match v1")
    keys = [text(row.get("candidate_key"), "candidate_key") for row in candidates]
    if len(keys) != len(set(keys)):
        raise ContractError(
            "candidate_key_duplicate", "candidate_key values must be unique"
        )
    candidates = sorted(
        candidates, key=lambda row: text(row.get("candidate_key"), "candidate_key")
    )
    assigned: dict[str, str] = {}
    for row in candidates:
        action = row.get("identity_action")
        candidate_key = text(row.get("candidate_key"), "candidate_key")
        if not isinstance(action, str) or action not in IDENTITY_ACTIONS:
            raise ContractError(
                "identity_action_invalid",
                "identity_action must be new, reuse, split, or merge",
            )
        if action == "reuse":
            item_id = text(row.get("item_id"), "item_id")
            if (
                not ITEM_ID.fullmatch(item_id)
                or item_id not in old_items
                or old_items[item_id]["status"] == "retired"
            ):
                raise ContractError(
                    "item_reuse_invalid",
                    "reuse must reference an active current item ID",
                )
            if item_id in assigned.values():
                raise ContractError(
                    "item_reuse_duplicate",
                    "one item ID cannot be reused by multiple candidates",
                )
            assigned[candidate_key] = item_id
        else:
            if row.get("item_id") is not None:
                raise ContractError(
                    "manual_item_id_forbidden",
                    "new stable IDs are allocated from history, not supplied by the candidate",
                )
            max_id += 1
            assigned[candidate_key] = f"ITEM-{max_id:03d}"

    items = copy.deepcopy(old_items)
    events = list(old_history)
    changed_ids: set[str] = set()
    merge_sources: set[str] = set()
    source_map = {source_key(ref): ref for ref in current_sources}
    for row in candidates:
        candidate_key = text(row["candidate_key"], "candidate_key")
        action = row["identity_action"]
        item_id = assigned[candidate_key]
        related = string_list(row.get("related_item_ids", []), "related_item_ids")
        reason = text(row.get("reason"), "reason")
        if action == "reuse" and related:
            raise ContractError(
                "reuse_relations_invalid", "reuse cannot also split or merge IDs"
            )
        if action == "split" and (
            not related
            or any(
                ref not in old_items or old_items[ref]["status"] == "retired"
                for ref in related
            )
        ):
            raise ContractError(
                "split_source_invalid", "split requires active existing item IDs"
            )
        if action == "merge" and (
            len(related) < 2
            or any(
                ref not in old_items or old_items[ref]["status"] == "retired"
                for ref in related
            )
        ):
            raise ContractError(
                "merge_source_invalid",
                "merge requires at least two active existing item IDs",
            )
        if action == "merge":
            if merge_sources.intersection(related):
                raise ContractError(
                    "merge_source_duplicate",
                    "one existing item cannot feed multiple merges in the same update",
                )
            merge_sources.update(related)
        if action == "new" and related:
            raise ContractError(
                "new_relations_invalid",
                "new candidates cannot carry split or merge relations",
            )
        name = text(row.get("name"), "candidate.name")
        description = text(row.get("description"), "candidate.description")
        kind = row.get("kind")
        status = row.get("status")
        if (
            not isinstance(kind, str)
            or kind not in ITEM_KINDS
            or not isinstance(status, str)
            or status not in ITEM_STATUSES - {"retired"}
        ):
            raise ContractError(
                "candidate_classification_invalid",
                "candidate kind or status is invalid",
            )
        parent_refs = string_list(row.get("parent_item_refs", []), "parent_item_refs")
        feature_refs = string_list(row.get("feature_refs", []), "feature_refs")
        if any(ref not in inventory["features"] for ref in feature_refs):
            raise ContractError(
                "candidate_feature_unknown",
                "candidate references a feature outside the current inventory",
            )
        evidence_refs = source_refs(row.get("evidence_refs"), "candidate.evidence_refs")
        if any(source_key(ref) not in source_map for ref in evidence_refs):
            raise ContractError(
                "candidate_evidence_not_current",
                "candidate evidence must reference current input revisions",
            )
        parent_ids: list[str] = []
        for parent_ref in parent_refs:
            match = DRAFT_REF.fullmatch(parent_ref)
            parent_id = assigned.get(match.group(1)) if match else parent_ref
            if not parent_id or not ITEM_ID.fullmatch(parent_id):
                raise ContractError(
                    "candidate_parent_unknown",
                    f"parent reference cannot be resolved: {parent_ref}",
                )
            parent_ids.append(parent_id)
        currentness = derive_currentness(evidence_refs, current_sources)
        updated = {
            "item_id": item_id,
            "name": name,
            "description": description,
            "kind": kind,
            "status": status,
            "parent_item_ids": sorted(set(parent_ids)),
            "feature_refs": sorted(set(feature_refs)),
            "evidence_refs": evidence_refs,
            "currentness": currentness,
        }
        old = old_items.get(item_id)
        if action != "reuse":
            event_action = {"new": "created", "split": "split", "merge": "merged"}[
                action
            ]
            events.append(
                _history_event(
                    item_id, event_action, reason, related, evidence_refs, events
                )
            )
            changed_ids.add(item_id)
        elif old != updated:
            events.append(
                _history_event(item_id, "updated", reason, [], evidence_refs, events)
            )
            changed_ids.add(item_id)
        items[item_id] = updated

    for retirement in request["retirements"]:
        if not isinstance(retirement, dict) or set(retirement) != {
            "item_id",
            "reason",
            "evidence_refs",
        }:
            raise ContractError(
                "retirement_invalid", "retirement row fields do not match v1"
            )
        item_id = text(retirement["item_id"], "retirement.item_id")
        if (
            item_id not in items
            or items[item_id]["status"] == "retired"
            or item_id in assigned.values()
        ):
            raise ContractError(
                "retirement_target_invalid",
                "retirement must target an existing item not updated in this request",
            )
        evidence_refs = source_refs(
            retirement["evidence_refs"], "retirement.evidence_refs"
        )
        if any(source_key(ref) not in source_map for ref in evidence_refs):
            raise ContractError(
                "retirement_evidence_not_current",
                "retirement evidence must be current input",
            )
        reason = text(retirement["reason"], "retirement.reason")
        items[item_id]["status"] = "retired"
        items[item_id]["currentness"] = derive_currentness(
            items[item_id]["evidence_refs"], current_sources
        )
        events.append(
            _history_event(item_id, "retired", reason, [], evidence_refs, events)
        )
        changed_ids.add(item_id)

    unretired_merge_sources = sorted(
        item_id for item_id in merge_sources if items[item_id]["status"] != "retired"
    )
    if unretired_merge_sources:
        raise ContractError(
            "merge_sources_not_retired",
            "merge source items must be explicitly retired in the same update",
        )

    # A source change affects only candidates whose evidence points at the changed artifact.
    active_by_identity = {source_identity(ref): ref for ref in current_sources}
    previous_active_by_identity = (
        {source_identity(ref): ref for ref in previous["active_source_refs"]}
        if previous
        else {}
    )
    for item_id, item in items.items():
        if item_id in changed_ids:
            continue
        currentness = derive_currentness(item["evidence_refs"], current_sources)
        item["currentness"] = currentness
        if item["status"] == "retired":
            # Retired items need no revalidation; keep derived currentness only.
            continue
        if currentness == "stale":
            changed_source = next(
                (
                    active_by_identity.get(source_identity(ref))
                    for ref in item["evidence_refs"]
                    if source_identity(ref) in active_by_identity
                    and source_identity(ref) in previous_active_by_identity
                    and not _same_source(
                        previous_active_by_identity[source_identity(ref)],
                        active_by_identity[source_identity(ref)],
                    )
                    and not _same_source(active_by_identity[source_identity(ref)], ref)
                ),
                None,
            )
            if changed_source is not None:
                events.append(
                    _history_event(
                        item_id,
                        "source_changed",
                        "evidence source revision changed; revalidation is required",
                        [],
                        [changed_source],
                        events,
                    )
                )
                changed_ids.add(item_id)

    current_items = sorted(items.values(), key=lambda row: row["item_id"])
    all_sources = _source_union(historical_sources, current_sources)
    feature_population = [
        {
            "feature_id": feature_id,
            "status": inventory["features"][feature_id]["status"],
        }
        for feature_id in sorted(inventory["features"])
    ]
    feature_population_ref = {
        **feature_source,
    }
    core = {
        "schema_version": SCHEMA,
        "owner": OWNER,
        "scope": scope,
        "artifact_ref": artifact_ref,
        "feature_inventory_ref": feature_population_ref,
        "feature_inventory_context": inventory["feature_inventory_context"],
        "feature_population": feature_population,
        "source_boundary_complete": inventory["source_boundary_complete"],
        "source_refs": all_sources,
        "active_source_refs": current_sources,
        "previous_artifact_revision": (
            previous["content_fingerprint"] if previous is not None else None
        ),
        "items": current_items,
        "id_history": sorted(old_ids | set(items)),
        "history": events,
    }
    candidate = {**core, "content_fingerprint": fingerprint(core)}
    validate_artifact(candidate)
    if previous is not None:
        old_projection = {
            key: value
            for key, value in previous.items()
            if key not in {"content_fingerprint", "previous_artifact_revision"}
        }
        new_projection = {
            key: value
            for key, value in candidate.items()
            if key not in {"content_fingerprint", "previous_artifact_revision"}
        }
    else:
        old_projection = None
        new_projection = None
    no_change = previous is not None and fingerprint(old_projection) == fingerprint(
        new_projection
    )
    live_items = [row for row in current_items if row["status"] != "retired"]
    stale = sorted(
        row["item_id"] for row in live_items if row["currentness"] == "stale"
    )
    unknown = sorted(
        row["item_id"]
        for row in live_items
        if row["currentness"] == "unknown" or row["status"] == "unknown"
    )
    unknown_feature_ids = sorted(
        row["feature_id"] for row in feature_population if row["status"] == "unknown"
    )
    status = (
        "candidate_ready_unpersisted"
        if not stale
        and not unknown
        and not unknown_feature_ids
        and inventory["source_boundary_complete"]
        and inventory["analysis_complete"]
        else "incomplete"
    )
    issues = []
    if stale:
        issues.append(
            _issue(
                "source_stale",
                "source changes require revalidation of affected item candidates",
            )
        )
    if unknown:
        issues.append(
            _issue(
                "source_unknown",
                "some item candidates have unknown status or currentness",
                blocking=False,
            )
        )
    if not inventory["source_boundary_complete"]:
        issues.append(
            _issue(
                "feature_population_incomplete",
                "feature population is partial or unknown",
                blocking=False,
            )
        )
    if not inventory["analysis_complete"]:
        issues.append(
            _issue(
                "upstream_analysis_incomplete",
                "feature analysis has unresolved findings",
                blocking=False,
            )
        )
    if unknown_feature_ids:
        issues.append(
            _issue(
                "unknown_feature_status",
                "some features have unknown status and are not confirmed active",
                blocking=False,
            )
        )
    recheck_item_ids = sorted(set(stale) | set(unknown))
    active_features = {
        row["feature_id"] for row in feature_population if row["status"] != "retired"
    }
    represented = {
        ref
        for row in current_items
        if row["status"] != "retired"
        for ref in row["feature_refs"]
    }
    gap_ids = sorted(active_features - represented)
    if gap_ids:
        issues.append(
            _issue(
                "unrepresented_feature_candidates",
                "known active features have no current item candidate",
                blocking=False,
            )
        )
    analysis_status = (
        "complete"
        if status == "candidate_ready_unpersisted" and not gap_ids
        else "incomplete"
    )
    item_candidate_coverage = identification_coverage(
        feature_population,
        represented,
        population_complete=inventory["source_boundary_complete"]
        and inventory["analysis_complete"],
        items_current=not stale and not unknown,
    )
    if no_change:
        return make_result(
            "no_change",
            valid=True,
            issues=issues,
            analysis_status=analysis_status,
            candidate=previous,
            candidate_item_ids={key: value for key, value in sorted(assigned.items())},
            impacted_item_ids=sorted(changed_ids),
            stale_item_ids=stale,
            unknown_item_ids=unknown,
            recheck_item_ids=recheck_item_ids,
            unrepresented_feature_ids=gap_ids,
            unknown_feature_ids=unknown_feature_ids,
            item_candidate_coverage=item_candidate_coverage,
        )
    return make_result(
        status,
        valid=True,
        issues=issues,
        analysis_status=analysis_status,
        candidate=candidate,
        candidate_item_ids={key: value for key, value in sorted(assigned.items())},
        impacted_item_ids=sorted(changed_ids),
        stale_item_ids=stale,
        unknown_item_ids=unknown,
        recheck_item_ids=recheck_item_ids,
        unrepresented_feature_ids=gap_ids,
        unknown_feature_ids=unknown_feature_ids,
        item_candidate_coverage=item_candidate_coverage,
    )


def validate(request: dict[str, Any]) -> dict[str, Any]:
    if (
        set(request) != {"operation", "artifact"}
        or request.get("operation") != "validate"
    ):
        raise ContractError("request_schema", "validate request fields do not match v1")
    artifact = validate_artifact(request["artifact"])
    return make_result(
        "valid_candidate_model",
        valid=True,
        issues=[],
        artifact_ref=artifact["artifact_ref"],
        scope=artifact["scope"],
        content_fingerprint=artifact["content_fingerprint"],
    )


def impact(request: dict[str, Any]) -> dict[str, Any]:
    if (
        set(request) != {"operation", "artifact", "current_source_refs"}
        or request.get("operation") != "impact"
    ):
        raise ContractError("request_schema", "impact request fields do not match v1")
    artifact = validate_artifact(request["artifact"])
    active = active_source_refs(request["current_source_refs"])
    stale_ids: list[str] = []
    unknown_ids: list[str] = []
    retired_ids: list[str] = []
    for item in artifact["items"]:
        if item["status"] == "retired":
            retired_ids.append(item["item_id"])
            continue
        state = derive_currentness(item["evidence_refs"], active)
        if state == "stale":
            stale_ids.append(item["item_id"])
        elif state == "unknown":
            unknown_ids.append(item["item_id"])
    return make_result(
        "incomplete" if stale_ids or unknown_ids else "current",
        valid=True,
        issues=(
            [
                _issue(
                    "source_stale",
                    "only candidates linked to changed source refs need revalidation",
                )
            ]
            if stale_ids
            else []
        )
        + (
            [
                _issue(
                    "source_unknown",
                    "some candidate evidence sources were not supplied",
                    blocking=False,
                )
            ]
            if unknown_ids
            else []
        ),
        impacted_item_ids=stale_ids,
        source_unknown_item_ids=unknown_ids,
        retired_item_ids=sorted(retired_ids),
        unaffected_item_ids=sorted(
            row["item_id"]
            for row in artifact["items"]
            if row["item_id"] not in set(stale_ids + unknown_ids + retired_ids)
        ),
    )


def validate_saved_artifact(request: dict[str, Any]) -> dict[str, Any]:
    if (
        set(request) != {"operation", "candidate_artifact", "saved_artifact"}
        or request.get("operation") != "validate_saved_artifact"
    ):
        raise ContractError(
            "request_schema", "saved artifact validation fields do not match"
        )
    candidate = validate_artifact(request["candidate_artifact"])
    saved = validate_artifact(request["saved_artifact"])
    matches = canonical_bytes(candidate) == canonical_bytes(saved)
    issues = (
        []
        if matches
        else [
            _issue(
                "saved_artifact_mismatch",
                "saved JSON differs from the validated candidate",
            )
        ]
    )
    return make_result(
        "saved_artifact_matches" if matches else "blocked",
        valid=matches,
        issues=issues,
        content_fingerprint=candidate["content_fingerprint"],
        content_sha256=artifact_content_sha256(saved),
    )


def formal_design_sources(request: dict[str, Any]) -> dict[str, Any]:
    """Project current item candidates to the formal-design-v1 source rows.

    Formal test items keep their own ``TI-*`` IDs, assigned by the formal design
    owner. This only supplies the candidate source refs, revisions and
    currentness; it never adopts a candidate automatically.
    """
    if (
        set(request) != {"operation", "artifact", "current_source_refs"}
        or request.get("operation") != "formal_design_sources"
    ):
        raise ContractError(
            "request_schema", "formal_design_sources request fields do not match v1"
        )
    artifact = validate_artifact(request["artifact"])
    active = active_source_refs(request["current_source_refs"])
    revision = artifact["content_fingerprint"]
    source_refs = []
    item_sources = []
    for item in sorted(artifact["items"], key=lambda row: row["item_id"]):
        if item["status"] == "retired":
            continue
        ref = f"{artifact['artifact_ref']}#{item['item_id']}"
        source_refs.append(
            {
                "ref": ref,
                "revision": revision,
                "currentness": derive_currentness(item["evidence_refs"], active),
            }
        )
        item_sources.append({"candidate_ref": item["item_id"], "source_ref": ref})
    return make_result(
        "current"
        if all(row["currentness"] == "current" for row in source_refs)
        else "incomplete",
        valid=True,
        issues=[],
        artifact_ref=artifact["artifact_ref"],
        candidate_revision=revision,
        source_refs=source_refs,
        item_sources=item_sources,
    )


def run(request: Any) -> dict[str, Any]:
    if not isinstance(request, dict):
        raise ContractError("request_invalid", "request must be a JSON object")
    operation = request.get("operation")
    if operation == "materialize":
        return materialize(request)
    if operation == "validate":
        return validate(request)
    if operation == "impact":
        return impact(request)
    if operation == "validate_saved_artifact":
        return validate_saved_artifact(request)
    if operation == "formal_design_sources":
        return formal_design_sources(request)
    raise ContractError(
        "operation_invalid", "operation must be materialize, validate, or impact"
    )


def main() -> int:
    try:
        request = strict_loads(sys.stdin.buffer.read(16 * 1024 * 1024 + 1))
        result = run(request)
    except ContractError as exc:
        result = make_result(
            "blocked", valid=False, issues=[_issue(exc.code, exc.message)]
        )
    except Exception:
        result = make_result(
            "blocked",
            valid=False,
            issues=[_issue("internal_error", "candidate validation failed closed")],
        )
    sys.stdout.buffer.write(canonical_bytes(result) + b"\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
