"""Validate source inventory, feature IDs, change classification and history.

The caller owns semantic decisions. This validator never fetches sources or writes
artifacts, and never claims that all product functions have been discovered.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import sys
import tempfile
import unicodedata
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

MAX_INPUT = 16 * 1024 * 1024
ID = re.compile(r"^(SRC|CAND|FEAT|DIF)-[0-9]{3,}$")
EVENTS = {
    "initial",
    "analysis_update",
    "pr_update",
    "rebase",
    "merge",
    "release",
    "external_revision",
}
SOURCE_STATES = {"complete", "partial", "denied", "unavailable"}
FEATURE_KINDS = {"ui", "api", "batch", "integration", "authorization", "data", "other"}
FEATURE_STATES = {"planned", "implemented", "retired", "unknown"}
CHANGE_STATES = {"impact", "no_impact", "out_of_scope", "unclassified", "unresolved"}
HISTORY_KINDS = {"added", "changed", "renamed", "split", "merged", "retired"}
COMMIT = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")


class ContractError(ValueError):
    pass


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ContractError("duplicate_json_key")
        result[key] = value
    return result


def _text(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise ContractError(f"{name}_invalid")
    return value


def _list(value: Any, name: str) -> list[Any]:
    if not isinstance(value, list):
        raise ContractError(f"{name}_invalid")
    return value


def _refs(value: Any, name: str, required: bool = False) -> list[str]:
    values = _list(value, name)
    if any(not isinstance(v, str) or not v.strip() for v in values):
        raise ContractError(f"{name}_invalid_ref")
    if len(values) != len(set(values)) or (required and not values):
        raise ContractError(f"{name}_duplicate_or_empty")
    return values


def _rows(value: Any, name: str, prefix: str) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for row in _list(value, name):
        if not isinstance(row, dict):
            raise ContractError(f"{name}_invalid_row")
        rid = _text(row.get("id"), f"{name}_id")
        if not ID.fullmatch(rid) or not rid.startswith(prefix + "-"):
            raise ContractError(f"{name}_invalid_id")
        if rid in rows:
            raise ContractError(f"{name}_duplicate_id")
        rows[rid] = row
    return rows


def _source_inventory(snapshot: dict[str, Any]) -> tuple[dict, list[str]]:
    sources = _rows(snapshot.get("sources"), "sources", "SRC")
    issues: list[str] = []
    for sid, row in sources.items():
        _text(row.get("kind"), f"{sid}_kind")
        _text(row.get("ref"), f"{sid}_ref")
        _text(row.get("scope"), f"{sid}_scope")
        _refs(row.get("unretrieved"), f"{sid}_unretrieved")
        if row.get("status") not in SOURCE_STATES:
            raise ContractError(f"{sid}_status_invalid")
        if row["status"] == "complete":
            _text(row.get("revision"), f"{sid}_revision")
            _text(row.get("evidence_ref"), f"{sid}_evidence")
            if row.get("enumeration_complete") is not True or row["unretrieved"]:
                raise ContractError(f"{sid}_false_completion")
        else:
            _text(row.get("reason"), f"{sid}_reason")
            issues.append(f"source_incomplete:{sid}")
    expected = _refs(snapshot.get("expected_source_ids"), "expected_source_ids")
    if not expected:
        issues.append("source_boundary_unconfirmed")
    for sid in expected:
        if not ID.fullmatch(sid) or not sid.startswith("SRC-"):
            raise ContractError("expected_source_id_invalid")
        if sid not in sources:
            issues.append(f"source_missing:{sid}")
    return sources, issues


def _features(snapshot: dict[str, Any], sources: dict) -> tuple[dict, list[str]]:
    features = _rows(snapshot.get("features"), "features", "FEAT")
    issues: list[str] = []
    identities: set[str] = set()
    for fid, row in features.items():
        identity = _text(row.get("identity"), f"{fid}_identity")
        if identity in identities:
            raise ContractError("duplicate_semantic_identity")
        identities.add(identity)
        _text(row.get("name"), f"{fid}_name")
        if (
            row.get("kind") not in FEATURE_KINDS
            or row.get("status") not in FEATURE_STATES
        ):
            raise ContractError(f"{fid}_kind_or_status_invalid")
        parent = row.get("parent_id")
        if parent is not None and parent not in features:
            raise ContractError(f"{fid}_missing_parent")
        source_ids = _refs(row.get("source_ids"), f"{fid}_source_ids")
        if any(sid not in sources for sid in source_ids):
            raise ContractError(f"{fid}_unknown_source")
        for field in ("implementation_refs", "spec_refs", "qa_refs"):
            _refs(row.get(field), f"{fid}_{field}")
        if row["status"] != "retired" and not source_ids:
            issues.append(f"feature_unverified:{fid}")
    visited: set[str] = set()
    visiting: set[str] = set()

    def check(fid: str) -> None:
        if fid in visiting:
            raise ContractError("feature_parent_cycle")
        if fid in visited:
            return
        visiting.add(fid)
        parent = features[fid].get("parent_id")
        if parent is not None:
            check(parent)
        visiting.remove(fid)
        visited.add(fid)

    for fid in features:
        check(fid)
    return features, issues


def _candidates(
    snapshot: dict[str, Any], sources: dict, features: dict
) -> tuple[dict, list[str]]:
    candidates = _rows(snapshot.get("candidates"), "candidates", "CAND")
    issues: list[str] = []
    for cid, row in candidates.items():
        ids = _refs(row.get("source_ids"), f"{cid}_sources", required=True)
        if any(sid not in sources for sid in ids):
            raise ContractError(f"{cid}_unknown_source")
        _text(row.get("evidence_ref"), f"{cid}_evidence")
        status = row.get("status")
        if status not in {"mapped", "unresolved", "excluded"}:
            raise ContractError(f"{cid}_status_invalid")
        if status == "mapped" and row.get("feature_id") not in features:
            raise ContractError(f"{cid}_missing_feature")
        if status != "mapped" and row.get("feature_id") is not None:
            raise ContractError(f"{cid}_unexpected_feature")
        if status == "excluded":
            _text(row.get("reason"), f"{cid}_reason")
            _text(row.get("approval_ref"), f"{cid}_approval_ref")
        if status == "unresolved":
            issues.append(f"candidate_unresolved:{cid}")
    return candidates, issues


def _superseded_ids(row: dict[str, Any]) -> list[str]:
    """Return explicit, mutually exclusive supersession references."""
    one = row.get("supersedes_id")
    many = row.get("supersedes_ids")
    if one is not None and many is not None:
        raise ContractError("change_supersession_schema_ambiguous")
    if many is not None:
        ids = _refs(many, "supersedes_ids", required=True)
        if len(ids) < 2:
            raise ContractError("change_supersession_group_too_small")
        return ids
    return [_text(one, "supersedes_id")] if one is not None else []


def _changes(
    snapshot: dict[str, Any],
    sources: dict,
    features: dict,
    previous: dict | None,
) -> tuple[dict, list[str]]:
    changes = _rows(snapshot.get("changes"), "changes", "DIF")
    old = _rows(previous.get("changes"), "previous_changes", "DIF") if previous else {}
    issues: list[str] = []
    superseded = {parent for row in changes.values() for parent in _superseded_ids(row)}
    for did, row in changes.items():
        if row.get("source_id") not in sources:
            raise ContractError(f"{did}_unknown_source")
        for field in ("before_revision", "after_revision", "locator", "evidence_ref"):
            _text(row.get(field), f"{did}_{field}")
        cls = row.get("classification")
        if cls not in CHANGE_STATES:
            raise ContractError(f"{did}_classification_invalid")
        ids = _refs(row.get("feature_ids"), f"{did}_feature_ids")
        if any(fid not in features for fid in ids):
            raise ContractError(f"{did}_unknown_feature")
        if cls in {"impact", "no_impact", "out_of_scope"}:
            _text(row.get("reason"), f"{did}_reason")
            if cls == "impact" and not ids:
                raise ContractError(f"{did}_impact_feature_missing")
            if cls in {"out_of_scope", "no_impact"}:
                _text(row.get("approval_ref"), f"{did}_approval_ref")
        elif did not in superseded:
            issues.append(f"change_unclassified:{did}")
    seen: dict[tuple[str, str, str, str], str] = {}
    superseders: dict[str, str] = {}
    supersession_edges: dict[str, list[str]] = {}
    for did, row in changes.items():
        parents = _superseded_ids(row)
        if not parents:
            continue
        supersession_edges[did] = parents
        if row.get("classification") not in {"impact", "no_impact", "out_of_scope"}:
            raise ContractError(f"change_supersession_classification_invalid:{did}")
        _text(row.get("approval_ref"), f"{did}_approval_ref")
        _text(row.get("approval_revision"), f"{did}_approval_revision")
        _text(row.get("reason"), f"{did}_change_reason")
        for parent in parents:
            prior = changes.get(parent)
            if prior is None:
                raise ContractError(
                    f"change_supersession_target_missing:{did}:{parent}"
                )
            if parent in superseders:
                raise ContractError(f"change_supersession_target_reused:{parent}")
            if any(
                row.get(field) != prior.get(field)
                for field in (
                    "source_id",
                    "before_revision",
                    "after_revision",
                    "locator",
                )
            ):
                raise ContractError(f"change_supersession_target_mismatch:{did}")
            if row.get("evidence_ref") == prior.get("evidence_ref"):
                raise ContractError(f"change_supersession_evidence_not_new:{did}")
            superseders[parent] = did

    visit_state: dict[str, int] = {}

    def visit_supersession(did: str) -> None:
        state = visit_state.get(did, 0)
        if state == 1:
            raise ContractError("change_supersession_cycle")
        if state == 2:
            return
        visit_state[did] = 1
        for parent in supersession_edges.get(did, []):
            visit_supersession(parent)
        visit_state[did] = 2

    for did in supersession_edges:
        visit_supersession(did)

    for did, row in changes.items():
        if did in superseded:
            continue
        identity = (
            row["source_id"],
            row["before_revision"],
            row["after_revision"],
            row["locator"],
        )
        if identity in seen:
            previous_id = seen[identity]
            if (
                did in old
                and previous_id in old
                and old[did] == row
                and old[previous_id] == changes[previous_id]
            ):
                issues.append(f"legacy_duplicate_active_change:{previous_id}:{did}")
                continue
            raise ContractError(f"duplicate_active_change:{previous_id}:{did}")
        seen[identity] = did
    return changes, issues


def _primary_code_source_id(snapshot: dict[str, Any]) -> str | None:
    """Identify the event's owning source, not just a shared Git SHA."""
    if snapshot["event"] not in {"pr_update", "rebase", "merge", "release"}:
        return None
    matching = [
        row
        for row in snapshot["sources"]
        if row["kind"] == "code" and row.get("revision") == snapshot["source_revision"]
    ]
    chosen = snapshot["event_basis"].get("primary_source_id")
    if chosen is not None:
        if not any(row.get("id") == chosen for row in matching):
            raise ContractError("event_primary_source_invalid")
        return chosen
    if len(matching) != 1:
        raise ContractError("event_primary_source_ambiguous")
    return matching[0]["id"]


def _current_changes(
    snapshot: dict[str, Any],
    previous: dict | None,
    changes: dict[str, dict[str, Any]],
    sources: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Scope current QA impact to this event, preserving append-only history."""
    superseded = {parent for row in changes.values() for parent in _superseded_ids(row)}
    stored_ids = snapshot.get("event_change_ids")
    if previous is None and snapshot["event"] != "initial":
        if not isinstance(stored_ids, list):
            raise ContractError("current_change_population_unavailable")
        if (
            any(not isinstance(did, str) for did in stored_ids)
            or stored_ids != sorted(set(stored_ids))
            or not set(stored_ids).issubset(changes)
            or set(stored_ids).intersection(superseded)
        ):
            raise ContractError("current_change_population_invalid")
        if snapshot["event"] == "analysis_update":
            current_source_revisions = {
                sid: source.get("revision")
                for sid, source in sources.items()
                if source.get("status") == "complete"
                and isinstance(source.get("revision"), str)
            }
            active = set(changes) - superseded
            if all(
                changes[did]["source_id"] in current_source_revisions for did in active
            ):
                expected = sorted(
                    did
                    for did in active
                    if changes[did]["after_revision"]
                    == current_source_revisions[changes[did]["source_id"]]
                )
                if stored_ids != expected:
                    raise ContractError("current_change_population_mismatch")
        return {did: changes[did] for did in stored_ids}
    previous_ids = (
        set(_rows(previous.get("changes"), "previous_changes", "DIF"))
        if previous is not None
        else set()
    )
    current: dict[str, dict[str, Any]] = {}
    for did, row in changes.items():
        if did in superseded:
            continue
        # A correction of a saved DIF is not a new Git change. Only a
        # same-revision analysis update can include it in current QA impact.
        if _superseded_ids(row) and (
            snapshot["event"] != "analysis_update"
            or row["after_revision"] != sources[row["source_id"]]["revision"]
        ):
            continue
        if previous is None or snapshot["event"] == "initial":
            current[did] = row
        elif did not in previous_ids:
            current[did] = row
        elif snapshot["event"] == "analysis_update" and row[
            "after_revision"
        ] == sources[row["source_id"]].get("revision"):
            current[did] = row
    if stored_ids is not None and stored_ids != sorted(current):
        raise ContractError("current_change_population_mismatch")
    return current


def _change_revisions(
    snapshot: dict[str, Any],
    previous: dict | None,
    sources: dict,
    changes: dict,
    *,
    current_change_ids: set[str] | None = None,
) -> list[str]:
    """Check only newly observed differences against the current source revision.

    Historical differences are append-only and retain their original revisions.
    """
    prior = (
        _rows(previous.get("changes"), "previous_changes", "DIF")
        if previous is not None
        else {}
    )
    issues: list[str] = []
    basis = snapshot.get("event_basis") or {}
    primary = _primary_code_source_id(snapshot)
    for did, row in changes.items():
        if did in prior or _superseded_ids(row):
            continue
        if current_change_ids is not None and did not in current_change_ids:
            continue
        source = sources[row["source_id"]]
        if source["status"] != "complete":
            issues.append(f"change_source_incomplete:{did}")
            continue
        if row["after_revision"] != source["revision"]:
            raise ContractError(f"change_source_revision_mismatch:{did}")
        if snapshot["event"] in {"pr_update", "rebase"} and source["kind"] == "code":
            if row["source_id"] == primary:
                permitted = {basis["base_sha"], basis["previous_head_sha"]}
                if row["before_revision"] not in permitted:
                    raise ContractError(f"change_before_revision_mismatch:{did}")
            elif not COMMIT.fullmatch(row["before_revision"]):
                # For a second repository the actual base/previous HEAD are
                # validated against its own Git diff at persistence time.
                raise ContractError(f"change_before_revision_not_sha:{did}")
        elif (
            snapshot["event"] == "external_revision"
            and source["ref"] == basis["document_ref"]
        ):
            if row["before_revision"] != basis["before_revision"]:
                raise ContractError(f"document_change_before_revision_mismatch:{did}")
    return issues


def _history(
    snapshot: dict[str, Any],
    previous: dict | None,
    features: dict,
    *,
    idempotent: bool = False,
    current_only: bool = False,
) -> None:
    events = _list(snapshot.get("history"), "history")
    event_ids: set[str] = set()
    for event in events:
        if not isinstance(event, dict):
            raise ContractError("history_event_invalid")
        eid = _text(event.get("event_id"), "history_event_id")
        if eid in event_ids:
            raise ContractError("history_event_duplicated")
        event_ids.add(eid)
        if event.get("kind") not in HISTORY_KINDS:
            raise ContractError("history_kind_invalid")
        _text(event.get("revision"), "history_revision")
        _text(event.get("evidence_ref"), "history_evidence")
        from_ids = _refs(event.get("from_ids"), "history_from_ids")
        to_ids = _refs(event.get("to_ids"), "history_to_ids")
        if any(fid not in features for fid in from_ids + to_ids):
            raise ContractError("history_unknown_feature")
        if event["kind"] == "split" and (not from_ids or len(to_ids) < 2):
            raise ContractError("split_requires_multiple_descendants")
        if event["kind"] == "merged" and (len(from_ids) < 2 or not to_ids):
            raise ContractError("merge_requires_multiple_ancestors")
    if previous is None and current_only:
        if snapshot.get("event") == "initial":
            raise ContractError("current_only_initial_snapshot_invalid")
        if snapshot.get("previous_artifact_revision") is None:
            raise ContractError("saved_previous_artifact_revision_missing")
        # The current file cannot prove how its past update was performed. Its
        # event history is parsed above, while transition checks remain a
        # pre-save responsibility when the actual previous file is available.
        return
    if previous is None:
        if any(_superseded_ids(row) for row in snapshot["changes"]):
            raise ContractError("change_supersession_without_predecessor")
        if snapshot.get("previous_artifact_revision") is not None:
            raise ContractError("unexpected_previous_artifact_revision")
        new_features = set(features)
    else:
        new_features = set(features) - set(
            _rows(previous.get("features"), "previous_features", "FEAT")
        )
    for fid in new_features:
        if not any(
            event["kind"] in {"added", "split", "merged"} and fid in event["to_ids"]
            for event in events
        ):
            raise ContractError(f"feature_creation_evidence_missing:{fid}")
    if previous is None:
        return
    if snapshot.get("project_ref") != previous.get("project_ref"):
        raise ContractError("project_changed")
    if snapshot.get("artifact_ref") != previous.get("artifact_ref"):
        raise ContractError("artifact_changed")
    if not idempotent and snapshot.get("previous_artifact_revision") != previous.get(
        "artifact_revision"
    ):
        raise ContractError("previous_artifact_revision_conflict")
    if (
        not idempotent
        and snapshot["artifact_revision"] == previous["artifact_revision"]
    ):
        raise ContractError("artifact_revision_reused")
    old_sources = _rows(previous.get("sources"), "previous_sources", "SRC")
    new_sources = _rows(snapshot.get("sources"), "sources", "SRC")
    for sid in old_sources.keys() & new_sources.keys():
        if any(
            old_sources[sid].get(field) != new_sources[sid].get(field)
            for field in ("kind", "ref", "scope")
        ):
            raise ContractError(f"source_identity_reused:{sid}")
    old_candidates = _rows(previous.get("candidates"), "previous_candidates", "CAND")
    new_candidates = _rows(snapshot.get("candidates"), "candidates", "CAND")
    for cid in old_candidates.keys() & new_candidates.keys():
        if any(
            old_candidates[cid].get(field) != new_candidates[cid].get(field)
            for field in ("source_ids", "evidence_ref")
        ):
            raise ContractError(f"candidate_identity_reused:{cid}")
    old_changes = _rows(previous.get("changes"), "previous_changes", "DIF")
    new_changes = _rows(snapshot.get("changes"), "changes", "DIF")
    if set(old_changes) - set(new_changes):
        raise ContractError("historical_changes_removed")
    for did in old_changes.keys() & new_changes.keys():
        if old_changes[did] != new_changes[did]:
            raise ContractError(f"change_history_rewritten:{did}")
    replaced = {
        parent for row in old_changes.values() for parent in _superseded_ids(row)
    }
    for did in new_changes.keys() - old_changes.keys():
        row = new_changes[did]
        parents = _superseded_ids(row)
        if not parents:
            continue
        if any(parent not in old_changes or parent in replaced for parent in parents):
            raise ContractError(f"change_supersession_invalid:{did}")
        fields = ("source_id", "before_revision", "after_revision", "locator")
        for parent in parents:
            prior = old_changes[parent]
            if any(row.get(key) != prior.get(key) for key in fields):
                raise ContractError(f"change_supersession_target_mismatch:{did}")
            if row.get("evidence_ref") == prior.get("evidence_ref"):
                raise ContractError(f"change_supersession_evidence_not_new:{did}")
        if len(parents) > 1:
            identity = tuple(row[key] for key in fields)
            old_matching = {
                oid
                for oid, old_row in old_changes.items()
                if oid not in replaced
                and tuple(old_row.get(key) for key in fields) == identity
            }
            if set(parents) != old_matching:
                raise ContractError(f"change_supersession_group_incomplete:{did}")
        if row.get("classification") not in {"impact", "no_impact", "out_of_scope"}:
            raise ContractError(f"change_supersession_classification_invalid:{did}")
        _text(row.get("approval_ref"), f"{did}_approval_ref")
        _text(row.get("approval_revision"), f"{did}_approval_revision")
        _text(row.get("reason"), f"{did}_change_reason")
        replaced.update(parents)
    old_features = _rows(previous.get("features"), "previous_features", "FEAT")
    old_history = _list(previous.get("history"), "previous_history")
    if events[: len(old_history)] != old_history:
        raise ContractError("history_rewritten")
    new_events = events[len(old_history) :]
    for fid, old in old_features.items():
        if fid not in features:
            raise ContractError(f"historical_feature_removed:{fid}")
        if old.get("identity") != features[fid]["identity"]:
            raise ContractError(f"historical_identity_reused:{fid}")
        changed_fields = {
            key
            for key in (
                "name",
                "kind",
                "status",
                "parent_id",
                "source_ids",
                "implementation_refs",
                "spec_refs",
                "qa_refs",
            )
            if old.get(key) != features[fid].get(key)
        }
        if changed_fields and not (
            changed_fields == {"status"} and features[fid]["status"] == "retired"
        ):
            acceptable_kinds = (
                {"renamed", "changed"} if changed_fields == {"name"} else {"changed"}
            )
            if not any(
                event["kind"] in acceptable_kinds
                and fid in event["from_ids"]
                and fid in event["to_ids"]
                and event["revision"] == snapshot["source_revision"]
                for event in new_events
            ):
                raise ContractError(f"feature_change_history_missing:{fid}")
        if old.get("status") == "retired" and features[fid]["status"] != "retired":
            raise ContractError(f"retired_identity_reactivated:{fid}")
        if old.get("status") != "retired" and features[fid]["status"] == "retired":
            if not any(
                e["kind"] in {"retired", "split", "merged"} and fid in e["from_ids"]
                for e in events[len(old_history) :]
            ):
                raise ContractError(f"retirement_evidence_missing:{fid}")


def _event_basis(
    snapshot: dict[str, Any], previous: dict | None, *, current_only: bool = False
) -> None:
    """Require actual event-bound revisions before calling a snapshot current."""
    event = snapshot["event"]
    basis = snapshot.get("event_basis")
    if event == "initial":
        if previous is not None and snapshot != previous:
            raise ContractError("initial_event_with_previous_snapshot")
        if basis not in (None, {}):
            raise ContractError("initial_event_basis_unexpected")
        return
    if not isinstance(basis, dict):
        raise ContractError("event_basis_required")
    if not isinstance(snapshot.get("sources"), list) or any(
        not isinstance(row, dict) for row in snapshot["sources"]
    ):
        raise ContractError("event_sources_invalid")
    if previous is not None and (
        not isinstance(previous.get("sources"), list)
        or any(not isinstance(row, dict) for row in previous["sources"])
    ):
        raise ContractError("event_previous_sources_invalid")
    keys: dict[str, set[str]] = {
        "analysis_update": {"source_revision", "evidence_ref"},
        "pr_update": {"base_sha", "head_sha", "previous_head_sha"},
        "rebase": {"base_sha", "head_sha", "previous_head_sha", "previous_base_sha"},
        "merge": {"merge_commit_sha", "target_ref", "previous_head_sha"},
        "release": {"commit_sha", "build_ref", "target_ref"},
        "external_revision": {
            "document_ref",
            "before_revision",
            "after_revision",
            "evidence_ref",
        },
    }
    allowed = keys[event].copy()
    if event in {"pr_update", "rebase", "merge", "release"}:
        allowed.add("primary_source_id")
    if not keys[event] <= set(basis) or not set(basis) <= allowed:
        raise ContractError("event_basis_schema_invalid")
    for name, value in basis.items():
        _text(value, f"event_basis_{name}")
        if name.endswith("_sha") and not COMMIT.fullmatch(value):
            raise ContractError(f"event_basis_{name}_not_full_sha")
    if event == "analysis_update":
        if basis["source_revision"] != snapshot["source_revision"]:
            raise ContractError("analysis_update_source_revision_changed")
        if previous is None and not current_only:
            raise ContractError("analysis_update_requires_previous_snapshot")
        if previous is None:
            return
        if previous.get("source_revision") != snapshot["source_revision"]:
            raise ContractError("analysis_update_source_revision_changed")
        old_sources = _rows(previous["sources"], "previous_sources", "SRC")
        new_sources = _rows(snapshot["sources"], "sources", "SRC")
        if set(old_sources) != set(new_sources) or any(
            old_sources[sid].get("revision") != new_sources[sid].get("revision")
            for sid in old_sources
        ):
            raise ContractError("analysis_update_source_revisions_changed")
        return
    if event in {"pr_update", "rebase", "merge", "release"}:
        head = basis.get(
            "head_sha", basis.get("merge_commit_sha", basis.get("commit_sha"))
        )
        if snapshot["source_revision"] != head:
            raise ContractError("event_source_revision_mismatch")
        code_sources = [row for row in snapshot["sources"] if row.get("kind") == "code"]
        if not code_sources or not any(
            row.get("revision") == head for row in code_sources
        ):
            raise ContractError("event_code_source_revision_mismatch")
        if event == "rebase" and basis["base_sha"] == basis["previous_base_sha"]:
            raise ContractError("rebase_base_unchanged")
        if previous is None and not current_only:
            raise ContractError("event_previous_snapshot_required")
        if previous is None:
            return
        if event in {"pr_update", "rebase", "merge"}:
            if previous.get("source_revision") != basis["previous_head_sha"]:
                raise ContractError("event_previous_head_mismatch")
        primary_id = _primary_code_source_id(snapshot)
        if event in {"pr_update", "rebase", "merge"}:
            old_sources = _rows(previous["sources"], "previous_sources", "SRC")
            if (
                primary_id not in old_sources
                or old_sources[primary_id].get("revision") != basis["previous_head_sha"]
            ):
                raise ContractError("event_primary_previous_source_mismatch")
    else:
        if basis["before_revision"] == basis["after_revision"]:
            raise ContractError("document_revision_unchanged")
        target = [
            row
            for row in snapshot["sources"]
            if row.get("ref") == basis["document_ref"]
        ]
        if len(target) != 1 or target[0].get("revision") != basis["after_revision"]:
            raise ContractError("document_current_revision_mismatch")
        if previous is None and not current_only:
            raise ContractError("document_previous_snapshot_required")
        if previous is None:
            return
        old = [
            row
            for row in previous.get("sources", [])
            if row.get("ref") == basis["document_ref"]
        ]
        if len(old) != 1 or old[0].get("revision") != basis["before_revision"]:
            raise ContractError("document_previous_revision_mismatch")


def analyze(request: Any, *, current_only: bool = False) -> dict[str, Any]:
    if not isinstance(request, dict) or set(request) != {
        "snapshot",
        "previous_snapshot",
        "observed_head_revision",
    }:
        raise ContractError("request_schema_mismatch")
    snapshot = request["snapshot"]
    previous = request["previous_snapshot"]
    if not isinstance(snapshot, dict) or (
        previous is not None and not isinstance(previous, dict)
    ):
        raise ContractError("snapshot_invalid")
    if snapshot.get("schema_version") != "feature-inventory-v1":
        raise ContractError("schema_version_invalid")
    for field in (
        "project_ref",
        "artifact_ref",
        "artifact_revision",
        "source_revision",
        "operation_id",
    ):
        _text(snapshot.get(field), field)
    if snapshot.get("event") not in EVENTS:
        raise ContractError("event_invalid")
    _event_basis(snapshot, previous, current_only=current_only)
    if (
        _text(request["observed_head_revision"], "observed_head_revision")
        != snapshot["source_revision"]
    ):
        return {"status": "stale", "reasons": ["source_head_changed"], "metrics": None}
    idempotent = previous is not None and snapshot["operation_id"] == previous.get(
        "operation_id"
    )
    if idempotent and snapshot != previous:
        raise ContractError("operation_id_reused")
    sources, issues = _source_inventory(snapshot)
    features, more = _features(snapshot, sources)
    issues.extend(more)
    candidates, more = _candidates(snapshot, sources, features)
    issues.extend(more)
    changes, more = _changes(snapshot, sources, features, previous)
    issues.extend(more)
    current_changes = _current_changes(snapshot, previous, changes, sources)
    issues.extend(
        _change_revisions(
            snapshot,
            previous,
            sources,
            changes,
            current_change_ids=set(current_changes) if current_only else None,
        )
    )
    _history(
        snapshot,
        previous,
        features,
        idempotent=idempotent,
        current_only=current_only,
    )
    unknown = _refs(snapshot.get("unknown_areas"), "unknown_areas")
    if unknown:
        issues.append("unknown_areas_present")
    classified = sorted(
        did
        for did, row in current_changes.items()
        if row["classification"] in {"impact", "no_impact", "out_of_scope"}
    )
    mapped = sorted(cid for cid, row in candidates.items() if row["status"] == "mapped")
    if not current_changes:
        issues.append("change_denominator_zero")
    if not candidates:
        issues.append("candidate_denominator_zero")
    if idempotent:
        return {
            "status": "idempotent",
            "reasons": sorted(set(issues)),
            "metrics": None,
        }
    snapshot_sha256 = hashlib.sha256(
        json.dumps(
            snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
    ).hexdigest()
    return {
        "status": "complete" if not issues else "incomplete",
        "reasons": sorted(set(issues)),
        "metrics": {
            "change_classification": {
                "numerator_ids": classified,
                "denominator_ids": sorted(current_changes),
                "rate": (
                    len(classified) / len(current_changes) if current_changes else None
                ),
            },
            "observed_candidate_mapping": {
                "numerator_ids": mapped,
                "denominator_ids": sorted(candidates),
                "rate": len(mapped) / len(candidates) if candidates else None,
            },
            "source_boundary_complete": not unknown
            and not any(v.startswith("source_") for v in issues),
            "unknown_areas": unknown,
            "excluded_candidate_ids": sorted(
                cid for cid, row in candidates.items() if row["status"] == "excluded"
            ),
            "all_product_features_discovered": None,
        },
        "handoff": {
            "snapshot_sha256": snapshot_sha256,
            "source_inventory": [
                {
                    "id": sid,
                    "ref": row["ref"],
                    "status": row["status"],
                    "revision": row.get("revision"),
                    "unretrieved": row["unretrieved"],
                }
                for sid, row in sorted(sources.items())
            ],
            "artifact_ref": snapshot["artifact_ref"],
            "artifact_revision": snapshot["artifact_revision"],
            "source_revision": snapshot["source_revision"],
            "current_change_ids": sorted(current_changes),
            "feature_ids": sorted(features),
            "feature_refs": [
                {
                    "id": fid,
                    "kind": row["kind"],
                    "status": row["status"],
                    "parent_id": row["parent_id"],
                    "source_ids": row["source_ids"],
                    "implementation_refs": row["implementation_refs"],
                    "spec_refs": row["spec_refs"],
                    "qa_refs": row["qa_refs"],
                }
                for fid, row in sorted(features.items())
            ],
            "impacted_feature_ids": sorted(
                {
                    fid
                    for row in current_changes.values()
                    if row["classification"] == "impact"
                    for fid in row["feature_ids"]
                }
            ),
            "approval_required_change_ids": sorted(
                did
                for did, row in current_changes.items()
                if row["classification"] in {"no_impact", "out_of_scope"}
            ),
            "unknown_areas": unknown,
            "unclassified_change_ids": sorted(set(current_changes) - set(classified)),
            "expected_source_ids": snapshot["expected_source_ids"],
        },
    }


def _verify_git_evidence(
    request: dict[str, Any],
    report: dict[str, Any],
    inputs: list[dict[str, Any]] | None,
) -> None:
    """Reread the authorized Git tree before accepting a code-backed write.

    Paths in these requests must be chosen by the trusted caller, not the
    feature inventory or an untrusted PR description.
    """
    snapshot = request["snapshot"]
    code_sources = {
        row["id"]: row for row in snapshot["sources"] if row.get("kind") == "code"
    }
    if not code_sources:
        if inputs is not None:
            raise ContractError("git_evidence_without_code_source")
        return
    if not isinstance(inputs, list) or len(inputs) != len(code_sources):
        raise ContractError("git_coverage_required")
    event = snapshot["event"]
    primary_id = _primary_code_source_id(snapshot)
    if event != "external_revision" and not any(
        row["revision"] == snapshot["source_revision"] for row in code_sources.values()
    ):
        raise ContractError("event_primary_code_source_missing")
    if event in {"pr_update", "rebase"}:
        event_basis = snapshot["event_basis"]
        if not any(
            entry.get("source_id") == primary_id
            and entry.get("head_sha") == snapshot["source_revision"]
            and entry.get("base_sha") == event_basis["base_sha"]
            and entry.get("previous_head_base_sha") == event_basis["previous_head_sha"]
            for entry in inputs
            if isinstance(entry, dict)
        ):
            raise ContractError("event_primary_git_evidence_missing")
    from git_source_inventory import handle as read_git  # noqa: PLC0415
    from reconcile_git_coverage import handle as reconcile  # noqa: PLC0415

    previous_sources = {
        row["id"]: row
        for row in (request.get("previous_snapshot") or {}).get("sources", [])
    }
    previous_snapshot = request.get("previous_snapshot") or {}
    verified: set[str] = set()
    inventories: dict[str, dict[str, Any]] = {}
    entries: dict[str, dict[str, Any]] = {}
    for entry in inputs:
        keys = {
            "source_id",
            "repository_root",
            "authorized_root",
            "base_sha",
            "head_sha",
        }
        optional = {"previous_head_base_sha", "gitlink_sources"}
        if (
            not isinstance(entry, dict)
            or not keys <= set(entry)
            or not set(entry) <= keys | optional
        ):
            raise ContractError("git_evidence_schema_invalid")
        sid = entry["source_id"]
        if sid not in code_sources or sid in verified:
            raise ContractError("git_source_evidence_duplicate_or_unknown")
        verified.add(sid)
        if sid not in snapshot["expected_source_ids"]:
            raise ContractError("git_source_not_in_expected_inventory")
        if (
            code_sources[sid]["status"] != "complete"
            or entry["head_sha"] != code_sources[sid]["revision"]
        ):
            raise ContractError("git_evidence_source_revision_mismatch")
        tree_request = {key: entry[key] for key in keys if key != "source_id"}
        tree = read_git(tree_request)
        if tree["status"] == "blocked":
            raise ContractError(
                "git_source_listing_incomplete:" + tree.get("reason", "unknown")
            )
        if tree["status"] not in {"complete", "incomplete"}:
            raise ContractError("git_source_listing_incomplete")
        inventories[sid] = tree
        entries[sid] = entry

    def resolved_git_tree(tree: dict[str, Any], sid: str) -> dict[str, Any]:
        if tree["status"] == "complete":
            return tree
        markers = tree.get("unretrieved")
        associations = entries[sid].get("gitlink_sources", {})
        if (
            not isinstance(markers, list)
            or not markers
            or not isinstance(associations, dict)
        ):
            raise ContractError("gitlink_source_evidence_required")
        for marker in markers:
            if (
                not isinstance(marker, str)
                or not marker.startswith("gitlink:")
                or "@" not in marker
            ):
                raise ContractError("git_source_listing_incomplete")
            child_id = associations.get(marker)
            if child_id == sid or child_id not in code_sources:
                raise ContractError("gitlink_source_evidence_missing:" + marker)
            child_revision = marker.rsplit("@", 1)[1]
            current = inventories.get(child_id)
            saved = previous_sources.get(child_id)
            verified_current = (
                current is not None
                and current["status"] == "complete"
                and entries[child_id]["head_sha"] == child_revision
            )
            verified_saved = (
                saved is not None
                and saved.get("kind") == "code"
                and saved.get("revision") == child_revision
                and saved.get("status") == "complete"
                and saved.get("enumeration_complete") is True
                and saved.get("unretrieved") == []
            )
            if not verified_current and not verified_saved:
                raise ContractError("gitlink_source_revision_unverified:" + marker)
        return {
            **tree,
            "status": "complete",
            "complete_file_listing": True,
            "unretrieved": [],
            "resolved_gitlinks": sorted(markers),
        }

    # Resolve children first when another source points at a nested submodule.
    unresolved = set(inventories)
    for _ in inventories:
        progress = False
        for sid in sorted(unresolved):
            try:
                inventory = resolved_git_tree(inventories[sid], sid)
            except ContractError as exc:
                if str(exc).startswith("gitlink_source_revision_unverified:"):
                    continue
                raise
            inventories[sid] = inventory
            unresolved.remove(sid)
            progress = True
        if not unresolved or not progress:
            break
    if unresolved:
        raise ContractError("gitlink_source_evidence_incomplete")

    for entry in inputs:
        sid = entry["source_id"]
        tree = inventories[sid]
        keys = {
            "source_id",
            "repository_root",
            "authorized_root",
            "base_sha",
            "head_sha",
        }
        tree_request = {key: entry[key] for key in keys if key != "source_id"}
        if entry["base_sha"] is None:
            if any(row["source_id"] == sid for row in snapshot["changes"]):
                raise ContractError("git_change_diff_not_enumerated")
            if snapshot["event"] in {"pr_update", "rebase", "merge", "release"}:
                if (
                    sid == primary_id
                    or sid in previous_sources
                    or event in {"merge", "release"}
                ):
                    raise ContractError("event_git_base_required")
            continue
        coverage_request: dict[str, Any] = {
            "git_inventory": tree,
            "registry_request": request,
            "source_id": sid,
        }
        previous_head: str | None = None
        if event in {"pr_update", "rebase"}:
            if sid == primary_id:
                previous_head = snapshot["event_basis"]["previous_head_sha"]
            elif sid in previous_sources:
                previous_head = previous_sources[sid]["revision"]
            if entry.get("previous_head_base_sha") != previous_head:
                raise ContractError("previous_head_git_base_required")
            if sid != primary_id:
                coverage_request["source_event_basis"] = {
                    "base_sha": entry["base_sha"],
                    "head_sha": entry["head_sha"],
                    "previous_head_sha": previous_head,
                }
        elif event == "analysis_update":
            # A same-HEAD correction must re-verify every Git diff baseline
            # represented in the last saved current-revision DIFs.
            prior_changes = previous_snapshot.get("changes", [])
            replaced = {
                parent for row in prior_changes for parent in _superseded_ids(row)
            }
            baselines = {
                row["before_revision"]
                for row in prior_changes
                if row["source_id"] == sid
                and row["after_revision"] == entry["head_sha"]
                and row["id"] not in replaced
            }
            if previous_snapshot.get("event") in {"pr_update", "rebase"}:
                if sid == _primary_code_source_id(previous_snapshot):
                    old_basis = previous_snapshot["event_basis"]
                    baselines.update(
                        (old_basis["base_sha"], old_basis["previous_head_sha"])
                    )
            supplied = {
                value
                for value in (entry["base_sha"], entry.get("previous_head_base_sha"))
                if value is not None
            }
            if supplied != baselines or len(baselines) > 2:
                raise ContractError("analysis_git_baselines_mismatch")
            previous_head = entry.get("previous_head_base_sha")
            if previous_head is not None:
                coverage_request["source_event_basis"] = {
                    "base_sha": entry["base_sha"],
                    "head_sha": entry["head_sha"],
                    "previous_head_sha": previous_head,
                }
        elif "previous_head_base_sha" in entry:
            raise ContractError("previous_head_git_base_unexpected")
        if previous_head is not None:
            previous_request = dict(tree_request)
            previous_request["base_sha"] = previous_head
            previous_diff = read_git(previous_request)
            if previous_diff["status"] == "blocked":
                raise ContractError(
                    "previous_head_git_listing_incomplete:"
                    + previous_diff.get("reason", "unknown")
                )
            if previous_diff["status"] == "incomplete":
                previous_diff = resolved_git_tree(previous_diff, sid)
            coverage_request["previous_head_git_inventory"] = previous_diff
        coverage = reconcile(coverage_request)
        extra = set(coverage.get("reasons", [])) - set(report.get("reasons", []))
        if coverage["coverage"] is None or extra:
            raise ContractError("git_coverage_not_verified:" + ",".join(sorted(extra)))


def _artifact_path(root: str | Path, artifact_ref: str) -> Path:
    if not isinstance(artifact_ref, str) or not artifact_ref.strip():
        raise ContractError("artifact_ref_invalid")
    relative = PurePosixPath(artifact_ref)
    if (
        relative.is_absolute()
        or PureWindowsPath(artifact_ref).drive
        or PureWindowsPath(artifact_ref).is_absolute()
        or "\\" in artifact_ref
        or any(part in {"", ".", ".."} for part in artifact_ref.split("/"))
    ):
        raise ContractError("artifact_ref_unsafe")
    try:
        base = Path(root).expanduser().resolve(strict=True)
    except (OSError, TypeError, ValueError) as exc:
        raise ContractError("artifact_root_unavailable") from exc
    if not base.is_dir():
        raise ContractError("artifact_root_invalid")
    current = base
    for part in relative.parts:
        wanted = unicodedata.normalize("NFC", part)
        try:
            children = list(current.iterdir()) if _path_exists(current) else []
        except OSError as exc:
            raise ContractError("artifact_ref_unreadable") from exc
        matches = [
            child.name
            for child in children
            if unicodedata.normalize("NFC", child.name) == wanted
        ]
        if len(matches) > 1:
            raise ContractError("artifact_ref_normalization_ambiguous")
        current = current / (matches[0] if matches else wanted)
        if current.is_symlink():
            raise ContractError("artifact_ref_symlink")
    resolved = current.resolve(strict=False)
    if not resolved.is_relative_to(base):
        raise ContractError("artifact_ref_outside_root")
    return resolved


def _same_artifact_ref(left: Any, right: Any) -> bool:
    return (
        isinstance(left, str)
        and isinstance(right, str)
        and bool(left.strip())
        and bool(right.strip())
        and unicodedata.normalize("NFC", left) == unicodedata.normalize("NFC", right)
    )


def _artifact_ref_for_path(root: str | Path, path: Path) -> str:
    try:
        base = Path(root).expanduser().resolve(strict=True)
        return path.resolve(strict=False).relative_to(base).as_posix()
    except (OSError, ValueError, TypeError) as exc:
        raise ContractError("artifact_ref_outside_root") from exc


def _path_exists(path: Path) -> bool:
    try:
        path.lstat()
        return True
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise ContractError("artifact_path_unavailable") from exc


def _canonical_snapshot(snapshot: dict[str, Any]) -> str:
    return json.dumps(
        snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )


def _read_snapshot(path: Path) -> tuple[dict[str, Any], str]:
    try:
        content = path.read_text(encoding="utf-8")
        value = json.loads(content, object_pairs_hook=_pairs)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ContractError) as exc:
        raise ContractError("saved_snapshot_unreadable") from exc
    if not isinstance(value, dict):
        raise ContractError("saved_snapshot_invalid")
    return value, hashlib.sha256(content.encode("utf-8")).hexdigest()


def persist_snapshot(
    request: dict[str, Any],
    *,
    root: str | Path,
    artifact_ref: str,
    git_inventory_requests: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Validate and save the feature inventory as its ordinary JSON source of truth."""
    try:
        if not isinstance(request, dict) or not isinstance(
            request.get("snapshot"), dict
        ):
            raise ContractError("snapshot_invalid")
        work_request = copy.deepcopy(request)
        snapshot = work_request["snapshot"]
        target = _artifact_path(root, artifact_ref)
        if not _same_artifact_ref(artifact_ref, snapshot.get("artifact_ref")):
            raise ContractError("artifact_identity_mismatch")
        target_exists = _path_exists(target)
        physical_ref = _artifact_ref_for_path(root, target)
        if not _same_artifact_ref(artifact_ref, physical_ref):
            raise ContractError("artifact_identity_mismatch")
        if target_exists:
            if not _same_artifact_ref(snapshot.get("artifact_ref"), physical_ref):
                raise ContractError("artifact_identity_mismatch")
            previous = work_request.get("previous_snapshot")
            if isinstance(previous, dict) and "event_change_ids" in snapshot:
                if snapshot["event_change_ids"] != previous.get("event_change_ids"):
                    raise ContractError("current_change_population_mismatch")
                # This field is derived from the validated event. A copied
                # previous snapshot carries the prior event's population.
                snapshot.pop("event_change_ids")
        else:
            # A new path is created in NFC form. Existing paths retain their
            # actual spelling and are never renamed as a side effect of update.
            snapshot["artifact_ref"] = physical_ref
        report = handle(work_request)
        if report["status"] not in {"complete", "incomplete"}:
            return report
        if target_exists:
            current, _ = _read_snapshot(target)
            previous = work_request.get("previous_snapshot")
            if previous is None or current != previous:
                raise ContractError("previous_snapshot_not_current")
            if not _same_artifact_ref(artifact_ref, current.get("artifact_ref")):
                raise ContractError("artifact_identity_mismatch")
        elif work_request.get("previous_snapshot") is not None:
            raise ContractError("previous_snapshot_missing")

        current_ids = report.get("handoff", {}).get("current_change_ids")
        if not isinstance(current_ids, list):
            raise ContractError("current_change_population_unavailable")
        if (
            "event_change_ids" in snapshot
            and snapshot["event_change_ids"] != current_ids
        ):
            raise ContractError("current_change_population_mismatch")
        snapshot["event_change_ids"] = current_ids
        report = handle(work_request)
        if report["status"] not in {"complete", "incomplete"}:
            return report
        _verify_git_evidence(work_request, report, git_inventory_requests)
        target.parent.mkdir(parents=True, exist_ok=True)
        content = _canonical_snapshot(snapshot)
        temporary: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                dir=target.parent,
                prefix=f".{target.name}.",
                delete=False,
            ) as stream:
                temporary = stream.name
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, target)
            temporary = None
        finally:
            if temporary is not None:
                try:
                    os.unlink(temporary)
                except OSError:
                    pass
        saved, digest = _read_snapshot(target)
        if saved != snapshot:
            raise ContractError("saved_snapshot_readback_mismatch")
        current_report = analyze(
            {
                "snapshot": saved,
                "previous_snapshot": None,
                "observed_head_revision": saved["source_revision"],
            },
            current_only=saved.get("event") != "initial",
        )
        if current_report["status"] not in {"complete", "incomplete"}:
            raise ContractError("saved_snapshot_current_validation_failed")
        if (
            current_report["handoff"]["snapshot_sha256"]
            != hashlib.sha256(content.encode("utf-8")).hexdigest()
        ):
            raise ContractError("saved_snapshot_analysis_mismatch")
        return {
            "status": "stored",
            "artifact_ref": snapshot["artifact_ref"],
            "revision": snapshot["artifact_revision"],
            "sha256": digest,
            "analysis_status": report["status"],
            "snapshot_sha256": report["handoff"]["snapshot_sha256"],
        }
    except (ContractError, KeyError, OSError, TypeError, ValueError) as exc:
        return {"status": "blocked", "reasons": [str(exc)], "metrics": None}


def candidate_handoff(
    *,
    root: str | Path,
    artifact_ref: str,
    previous_snapshot: dict[str, Any] | None,
    observed_head_revision: str,
) -> dict[str, Any]:
    """Read the saved JSON inventory and build a source-bound downstream handoff."""
    try:
        target = _artifact_path(root, artifact_ref)
        if not _path_exists(target):
            raise ContractError("saved_snapshot_missing")
        snapshot, digest = _read_snapshot(target)
        physical_ref = _artifact_ref_for_path(root, target)
        if not _same_artifact_ref(artifact_ref, physical_ref) or not _same_artifact_ref(
            snapshot.get("artifact_ref"), physical_ref
        ):
            raise ContractError("artifact_identity_mismatch")
        if not isinstance(snapshot.get("event_change_ids"), list):
            raise ContractError("current_change_population_unavailable")
        analysis = analyze(
            {
                "snapshot": snapshot,
                "previous_snapshot": previous_snapshot,
                "observed_head_revision": observed_head_revision,
            },
            current_only=previous_snapshot is None
            and snapshot.get("event") != "initial",
        )
        if analysis["status"] not in {"complete", "incomplete"}:
            return {
                "status": "blocked",
                "reasons": [f"analysis_{analysis['status']}", *analysis["reasons"]],
                "metrics": None,
            }
        if analysis["handoff"]["snapshot_sha256"] != digest:
            raise ContractError("snapshot_not_canonical")
        if (
            analysis["handoff"]["artifact_ref"] != snapshot["artifact_ref"]
            or analysis["handoff"]["artifact_revision"] != snapshot["artifact_revision"]
            or analysis["handoff"]["source_revision"] != snapshot["source_revision"]
        ):
            raise ContractError("handoff_identity_mismatch")
        return {
            "status": analysis["status"],
            "feature_inventory": {"snapshot": snapshot, "analysis": analysis},
            "feature_ref": {
                "owner": "feature-analysis",
                "scope": snapshot["project_ref"],
                "artifact_ref": snapshot["artifact_ref"],
                "revision": snapshot["artifact_revision"],
                "content_hash": digest,
            },
        }
    except (ContractError, KeyError, OSError, TypeError, ValueError) as exc:
        return {"status": "blocked", "reasons": [str(exc)], "metrics": None}


def handle(request: Any) -> dict[str, Any]:
    try:
        return analyze(request)
    except (ContractError, KeyError, TypeError, RecursionError) as exc:
        return {"status": "blocked", "reasons": [str(exc)], "metrics": None}


def main() -> int:
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        if len(raw) > MAX_INPUT:
            raise ContractError("input_too_large")
        request = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs)
        result = handle(request)
    except (
        ContractError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        RecursionError,
    ) as exc:
        result = {"status": "blocked", "reasons": [str(exc)], "metrics": None}
    sys.stdout.write(json.dumps(result, ensure_ascii=False, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
