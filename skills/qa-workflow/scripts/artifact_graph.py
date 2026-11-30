"""Deterministic QA workflow identity and project-local artifact helpers.

This module is intentionally skill-local and uses only the Python standard
library. Ordinary state and evaluation artifacts use local JSON files. This
module does not provide a generic claim, reservation, or concurrent-update
service. Live WCAG browser handoff requires a separate owner-backed atomic
start/release control; an unsupported control leaves that browser operation
blocked rather than simulating atomicity with read-then-write.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import os
import re
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any

_FIELD_START = re.compile(
    r"<!--\s*qa-context-field:start\s+key=([a-zA-Z0-9_.-]+)\s+type=(scalar|path|ordered_text|ordered_lines)\s*-->",
    re.IGNORECASE,
)
_FIELD_END = "<!-- qa-context-field:end -->"
_UUID = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
)
_HANDOFF_REF = re.compile(r"^HANDOFF-\d{3,}$")
_WCAG_REQUEST_KINDS = {"wcag-machine-probe", "semantic-observation"}


def _json_bytes(value: Any) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def content_identity(value: Any) -> str:
    return hashlib.sha256(_json_bytes(value)).hexdigest()


def wcag_observation_key(value: dict[str, Any]) -> dict[str, Any]:
    """Validate and canonicalize the request identity carried by a handoff."""
    required = {
        "sample_ref",
        "variation_ref",
        "process_ref",
        "requirement_ref",
        "request_kind",
        "observation_request_ref",
    }
    if not isinstance(value, dict) or set(value) != required:
        raise ValueError("wcag_observation_key_schema_mismatch")
    for field in (
        "sample_ref",
        "variation_ref",
        "requirement_ref",
        "observation_request_ref",
    ):
        if not isinstance(value[field], str) or not value[field].strip():
            raise ValueError(f"wcag_observation_key_missing:{field}")
    if value["process_ref"] is not None and (
        not isinstance(value["process_ref"], str) or not value["process_ref"].strip()
    ):
        raise ValueError("wcag_observation_key_invalid:process_ref")
    if value["request_kind"] not in _WCAG_REQUEST_KINDS:
        raise ValueError("wcag_observation_key_invalid:request_kind")
    return {field: value[field] for field in sorted(required)}


def wcag_observation_key_identity(value: dict[str, Any]) -> str:
    return content_identity(wcag_observation_key(value))


def wcag_observation_operation_ref(
    origin_artifact_ref: str, origin_artifact_revision: str, handoff_ref: str
) -> str:
    if not all(
        isinstance(item, str) and item.strip()
        for item in (origin_artifact_ref, origin_artifact_revision, handoff_ref)
    ):
        raise ValueError("wcag_handoff_identity_incomplete")
    if not _HANDOFF_REF.fullmatch(handoff_ref):
        raise ValueError("wcag_handoff_ref_invalid")
    digest = content_identity(
        {
            "origin_artifact_ref": origin_artifact_ref,
            "origin_artifact_revision": origin_artifact_revision,
            "handoff_ref": handoff_ref,
        }
    )
    return "wcag-observation:sha256" + digest


def materialize_wcag_observation_handoff(
    *,
    handoff_ref: str,
    origin: dict[str, Any],
    expected_observations: list[dict[str, Any]],
    retry_of_handoff_ref: str | None = None,
    existing_handoffs: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Create the fixed qa-workflow handoff row for the caller's workflow state."""
    if not _HANDOFF_REF.fullmatch(handoff_ref):
        raise ValueError("wcag_handoff_ref_invalid")
    origin_fields = {"skill", "artifact_ref", "artifact_revision", "resume_operation"}
    if (
        not isinstance(origin, dict)
        or set(origin) != origin_fields
        or origin.get("skill") != "wcag-conformance-evaluation"
    ):
        raise ValueError("wcag_handoff_origin_schema_mismatch")
    if not all(
        isinstance(origin.get(field), str) and origin[field].strip()
        for field in ("artifact_ref", "artifact_revision", "resume_operation")
    ):
        raise ValueError("wcag_handoff_origin_incomplete")
    if not isinstance(expected_observations, list) or not expected_observations:
        raise ValueError("wcag_handoff_expected_observations_empty")
    keyed: dict[str, dict[str, Any]] = {}
    for raw in expected_observations:
        key = wcag_observation_key(raw)
        identity = content_identity(key)
        if identity in keyed:
            raise ValueError("wcag_handoff_duplicate_expected_observation")
        keyed[identity] = key
    expected = [keyed[key] for key in sorted(keyed)]
    rows = list(existing_handoffs or [])
    identity = (origin["artifact_ref"], origin["artifact_revision"], handoff_ref)
    for row in rows:
        row_origin = row.get("origin", {})
        row_identity = (
            row_origin.get("artifact_ref"),
            row_origin.get("artifact_revision"),
            row.get("handoff_ref"),
        )
        if row_identity == identity:
            if row_origin != origin or row.get("expected_observations") != expected:
                return {
                    "status": "conflict",
                    "reason": "handoff_identity_expected_set_mismatch",
                }
            return {"status": "existing", "handoff": row}
    if retry_of_handoff_ref is not None:
        if not _HANDOFF_REF.fullmatch(retry_of_handoff_ref):
            raise ValueError("wcag_retry_handoff_ref_invalid")
        old = next(
            (row for row in rows if row.get("handoff_ref") == retry_of_handoff_ref),
            None,
        )
        if (
            old is None
            or old.get("origin", {}).get("artifact_ref") != origin["artifact_ref"]
            or old.get("origin", {}).get("artifact_revision")
            != origin["artifact_revision"]
        ):
            raise ValueError("wcag_retry_origin_unresolved")
        for row in rows:
            same_retry_origin = (
                row.get("origin", {}).get("artifact_ref") == origin["artifact_ref"]
            )
            same_retry_revision = (
                row.get("origin", {}).get("artifact_revision")
                == origin["artifact_revision"]
            )
            if (
                row.get("retry_of_handoff_ref") == retry_of_handoff_ref
                and same_retry_origin
                and same_retry_revision
                and row.get("expected_observations") == expected
                and row.get("status") in {"pending", "in-progress", "returned"}
            ):
                return {"status": "existing_open_retry", "handoff": row}
    operation_ref = wcag_observation_operation_ref(
        origin["artifact_ref"], origin["artifact_revision"], handoff_ref
    )
    handoff = {
        "handoff_ref": handoff_ref,
        "handoff_kind": "wcag-observation",
        "retry_of_handoff_ref": retry_of_handoff_ref,
        "origin": dict(origin),
        "owner_skill": "usability-inspection",
        "operation_ref": operation_ref,
        "expected_observations": expected,
        "returned_results": [],
        "resource_reservations": [],
        "status": "pending",
        "blocked_reason": None,
    }
    return {"status": "created", "handoff": handoff}


def record_wcag_observation_results(
    handoff: dict[str, Any], results: list[dict[str, Any]]
) -> dict[str, Any]:
    """Apply immutable owner results idempotently without starting browser work."""
    required = {
        "handoff_ref",
        "origin_artifact_ref",
        "origin_artifact_revision",
        "observation_key",
        "result_ref",
        "result_revision",
        "previous_result_ref",
        "supersedes_result_ref",
    }
    current = list(handoff.get("returned_results", []))
    known_exact = {
        (row.get("result_ref"), row.get("result_revision")) for row in current
    }
    appended = []
    unexpected = []
    expected_ids = {
        wcag_observation_key_identity(row)
        for row in handoff.get("expected_observations", [])
    }
    for result in results:
        if not isinstance(result, dict) or required - set(result):
            raise ValueError("wcag_observation_result_schema_mismatch")
        origin = handoff.get("origin", {})
        if (
            result["handoff_ref"] != handoff.get("handoff_ref")
            or result["origin_artifact_ref"] != origin.get("artifact_ref")
            or result["origin_artifact_revision"] != origin.get("artifact_revision")
        ):
            raise ValueError("wcag_observation_result_origin_mismatch")
        if not all(
            isinstance(result[field], str) and result[field].strip()
            for field in ("result_ref", "result_revision")
        ):
            raise ValueError("wcag_observation_result_identity_missing")
        for field in ("previous_result_ref", "supersedes_result_ref"):
            if result[field] is not None and (
                not isinstance(result[field], str) or not result[field].strip()
            ):
                raise ValueError(f"wcag_observation_result_invalid:{field}")
        if result["previous_result_ref"] != result["supersedes_result_ref"]:
            raise ValueError("wcag_observation_result_lineage_mismatch")
        key = wcag_observation_key(result["observation_key"])
        key_id = content_identity(key)
        if key_id not in expected_ids:
            unexpected.append(key)
        exact = (result["result_ref"], result["result_revision"])
        if exact in known_exact:
            continue
        same_ref = [
            row
            for row in current + appended
            if row.get("result_ref") == result["result_ref"]
        ]
        if same_ref:
            raise ValueError("wcag_result_ref_revision_conflict")
        group = [
            row
            for row in current + appended
            if content_identity(row["observation_key"]) == key_id
        ]
        if group:
            open_heads = {row["result_ref"] for row in group} - {
                row.get("supersedes_result_ref")
                for row in group
                if row.get("supersedes_result_ref")
            }
            if (
                len(open_heads) != 1
                or result.get("supersedes_result_ref") not in open_heads
            ):
                raise ValueError(
                    "wcag_observation_current_result_requires_explicit_supersedes"
                )
        row = {
            "observation_key": key,
            "result_ref": result["result_ref"],
            "result_revision": result["result_revision"],
            "previous_result_ref": result["previous_result_ref"],
            "supersedes_result_ref": result["supersedes_result_ref"],
        }
        appended.append(row)
        known_exact.add(exact)
    return {
        "status": "applied" if appended else "idempotent_noop",
        "handoff": {**handoff, "returned_results": current + appended},
        "unexpected_observation_keys": unexpected,
    }


def wcag_handoff_closure(
    handoff: dict[str, Any],
    *,
    current_origin_revision: str,
    result_currentness: dict[str, str],
    owner_execution_state: str,
    cleanup_status: str,
    required_reservations: list[dict[str, Any]],
) -> dict[str, Any]:
    """Derive expected/returned closure and safety gates from current immutable refs."""
    origin = handoff.get("origin", {})
    origin_current = current_origin_revision == origin.get("artifact_revision")
    expected: dict[str, dict[str, Any]] = {}
    for row in handoff.get("expected_observations", []):
        key = wcag_observation_key(row)
        expected[content_identity(key)] = key
    returned: dict[str, list[dict[str, Any]]] = {}
    for row in handoff.get("returned_results", []):
        key = wcag_observation_key(row.get("observation_key", {}))
        returned.setdefault(content_identity(key), []).append(row)
    missing = sorted(expected.keys() - returned.keys())
    unexpected = sorted(returned.keys() - expected.keys())
    current_result_refs: list[str] = []
    ambiguous: list[str] = []
    stale_results: list[str] = []
    for key_id in sorted(expected.keys() & returned.keys()):
        group = returned[key_id]
        superseded = {
            row.get("supersedes_result_ref")
            for row in group
            if row.get("supersedes_result_ref")
        }
        heads = [row for row in group if row.get("result_ref") not in superseded]
        if len(heads) != 1:
            ambiguous.append(key_id)
            continue
        head = heads[0]
        if result_currentness.get(head["result_ref"]) != "current":
            stale_results.append(head["result_ref"])
        else:
            current_result_refs.append(head["result_ref"])
    cleanup_ok = cleanup_status in {"success", "not-required"}
    reservations_ok = all(
        row.get("status") == "released" for row in required_reservations
    )
    owner_complete = owner_execution_state == "complete"
    close_ready = (
        origin_current
        and not missing
        and not unexpected
        and not ambiguous
        and not stale_results
        and owner_complete
        and cleanup_ok
        and reservations_ok
    )
    unsafe = bool(
        unexpected
        or ambiguous
        or stale_results
        or (owner_execution_state == "complete" and not cleanup_ok)
        or (owner_execution_state == "complete" and not reservations_ok)
    )
    if not origin_current:
        status = "stale"
    elif close_ready:
        status = "closed"
    elif unsafe:
        status = "blocked"
    elif current_result_refs:
        status = "returned"
    elif owner_execution_state == "in-progress":
        status = "in-progress"
    else:
        status = "pending"
    return {
        "status": status,
        "close_ready": close_ready,
        "origin_current": origin_current,
        "expected_count": len(expected),
        "returned_key_count": len(returned),
        "unfulfilled_observation_keys": missing,
        "unexpected_observation_keys": unexpected,
        "lineage_ambiguities": ambiguous,
        "stale_result_refs": stale_results,
        "current_result_refs": sorted(current_result_refs),
        "cleanup_ok": cleanup_ok,
        "required_reservations_released": reservations_ok,
        "owner_execution_complete": owner_complete,
    }


def wcag_handoff_resume_decision(
    handoff: dict[str, Any], closure: dict[str, Any], *, current_origin_revision: str
) -> dict[str, Any]:
    """Recheck resume after the owner has closed and reread the handoff state."""
    origin = handoff.get("origin", {})
    same_origin = current_origin_revision == origin.get("artifact_revision")
    may_resume = (
        handoff.get("status") == "closed"
        and closure.get("status") == "closed"
        and closure.get("close_ready") is True
        and same_origin
        and closure.get("origin_current") is True
    )
    if not may_resume:
        return {
            "may_resume": False,
            "reason": "handoff_not_closed_or_origin_stale"
            if same_origin
            else "origin_revision_stale",
        }
    return {
        "may_resume": True,
        "origin_artifact_ref": origin["artifact_ref"],
        "origin_artifact_revision": origin["artifact_revision"],
        "resume_operation": origin["resume_operation"],
        "result_refs": closure["current_result_refs"],
    }


def _normalize(value: str, kind: str) -> Any:
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    if kind in {"scalar", "path"}:
        return value.strip()
    if kind == "ordered_text":
        return value.strip()
    if kind == "ordered_lines":
        return [line.strip() for line in value.strip().split("\n") if line.strip()]
    raise ValueError(f"unsupported Project Context field type: {kind}")


def parse_project_context(text: str) -> dict[str, Any]:
    """Resolve explicit stable-key blocks without relying on labels or line numbers."""
    fields: dict[str, dict[str, Any]] = {}
    unresolved: list[dict[str, str]] = []
    starts = list(_FIELD_START.finditer(text))
    for match in starts:
        key, kind = match.group(1), match.group(2).lower()
        end = text.find(_FIELD_END, match.end())
        next_start = _FIELD_START.search(text, match.end())
        if end < 0 or (next_start is not None and next_start.start() < end):
            unresolved.append({"key": key, "reason": "missing_or_ambiguous_end_marker"})
            continue
        if key in fields:
            unresolved.append({"key": key, "reason": "duplicate_key"})
            fields.pop(key, None)
            continue
        if any(
            item["key"] == key and item["reason"] == "duplicate_key"
            for item in unresolved
        ):
            continue
        normalized = _normalize(text[match.end() : end], kind)
        fields[key] = {
            "type": kind,
            "value": normalized,
            "content_identity": content_identity({"type": kind, "value": normalized}),
        }

    if text.count("<!-- qa-context-field:end -->") > len(starts):
        unresolved.append({"key": "<unknown>", "reason": "orphan_end_marker"})
    return {"fields": fields, "unresolved": unresolved, "complete": not unresolved}


def validate_required_context_fields(
    parsed: dict[str, Any], required_keys: list[str]
) -> dict[str, Any]:
    fields = parsed.get("fields", {})
    missing: list[str] = []
    unresolved = list(parsed.get("unresolved", []))
    for key in required_keys:
        item = fields.get(key)
        if item is None:
            missing.append(key)
            continue
        value = item.get("value")
        empty = value in (None, "", [], "UNKNOWN", "N/A", "（未設定）")
        if empty:
            missing.append(key)
    return {
        "status": "resolved" if not missing and not unresolved else "unresolved",
        "missing_keys": missing,
        "unresolved": unresolved,
    }


def compare_used_context(
    snapshot: dict[str, Any], current: dict[str, Any]
) -> dict[str, Any]:
    """Compare only keys used by a workflow; unrelated field changes do not stale it."""
    unresolved = list(snapshot.get("unresolved", [])) + list(
        current.get("unresolved", [])
    )
    changed: list[str] = []
    used = snapshot.get("used_fields", [])
    old_fields = snapshot.get("fields", {})
    new_fields = current.get("fields", {})
    for key in used:
        if key not in old_fields or key not in new_fields:
            unresolved.append({"key": str(key), "reason": "missing_or_ambiguous_key"})
            continue
        if old_fields[key].get("content_identity") != new_fields[key].get(
            "content_identity"
        ):
            changed.append(str(key))
    return {
        "status": "unresolved" if unresolved else ("stale" if changed else "current"),
        "changed_keys": sorted(set(changed)),
        "unresolved": unresolved,
    }


def new_workflow_ref() -> str:
    """Return an opaque identifier for a workflow; never a global counter."""
    return str(uuid.uuid4())


def canonical_state_path(workflow_root: str | Path, workflow_ref: str) -> Path:
    value = workflow_ref.lower()
    if not _UUID.fullmatch(value):
        raise ValueError("workflow_ref must be a canonical UUID")
    return Path(workflow_root) / f"{value}.json"


def create_if_absent(path: str | Path, content: bytes) -> dict[str, Any]:
    """Publish a complete local file with an atomic same-filesystem hard-link create."""
    target = Path(path)
    temporary: str | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=target.parent, prefix=f".{target.name}.", delete=False
        ) as stream:
            temporary = stream.name
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, target, follow_symlinks=False)
        return {"status": "created", "path": str(target), "atomic": True}
    except FileExistsError:
        if target.exists() and target.is_file() and not target.is_symlink():
            return {"status": "conflict", "path": str(target), "atomic": True}
        return {
            "status": "blocked",
            "path": str(target),
            "atomic": False,
            "reason": "target_parent_unavailable",
        }
    except OSError as exc:
        return {
            "status": "blocked",
            "path": str(target),
            "atomic": False,
            "reason": f"atomic_create_unavailable:{type(exc).__name__}",
        }
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
            except OSError:
                pass


def create_workflow_state(
    workflow_root: str | Path, workflow_ref: str, state: dict[str, Any]
) -> dict[str, Any]:
    if not isinstance(state, dict):
        return {"status": "blocked", "reason": "workflow_state_invalid"}
    path = canonical_state_path(workflow_root, workflow_ref)
    try:
        _reject_local_symlink_components(path, "workflow_state")
    except _LocalBaselineError:
        return {"status": "blocked", "reason": "workflow_state_symlink_unsupported"}
    document = {
        "workflow_ref": workflow_ref.lower(),
        "schema_version": "1",
        "state": state,
    }
    raw = _json_bytes(document)
    result = create_if_absent(path, raw)
    if result["status"] == "created":
        current = read_workflow_state(workflow_root, workflow_ref)
        if current.get("status") != "current" or current.get("state") != state:
            return {
                "status": "blocked",
                "reason": "workflow_state_create_verification_failed",
            }
        result.update({"state": current["state"]})
    return result


def write_workflow_state(
    workflow_root: str | Path, workflow_ref: str, state: dict[str, Any]
) -> dict[str, Any]:
    """Write the current workflow envelope as an ordinary JSON artifact."""
    if not isinstance(state, dict):
        return {"status": "blocked", "reason": "workflow_state_invalid"}
    try:
        path = canonical_state_path(workflow_root, workflow_ref)
        _reject_local_symlink_components(path, "workflow_state")
        if path.is_symlink():
            return {"status": "blocked", "reason": "workflow_state_symlink_unsupported"}
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = _json_bytes(
            {
                "workflow_ref": workflow_ref.lower(),
                "schema_version": "1",
                "state": state,
            }
        )
        temporary: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=path.parent, prefix=f".{path.name}.", delete=False
            ) as stream:
                temporary = stream.name
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
            temporary = None
        finally:
            if temporary is not None:
                try:
                    os.unlink(temporary)
                except OSError:
                    pass
        reread = read_workflow_state(workflow_root, workflow_ref)
        if reread.get("status") != "current" or reread.get("state") != state:
            return {
                "status": "blocked",
                "reason": "workflow_state_write_verification_failed",
            }
        return {
            "status": "written",
            "path": str(path),
            "state": reread["state"],
        }
    except (OSError, TypeError, ValueError, _LocalBaselineError):
        return {"status": "blocked", "reason": "workflow_state_write_failed"}


def read_workflow_state(
    workflow_root: str | Path,
    workflow_ref: str,
) -> dict[str, Any]:
    path = canonical_state_path(workflow_root, workflow_ref)
    try:
        _reject_local_symlink_components(path, "workflow_state")
        if path.is_symlink():
            return {"status": "blocked", "reason": "workflow_state_symlink_unsupported"}
        if not path.exists():
            return {"status": "blocked", "reason": "workflow_state_not_found"}
        raw = path.read_bytes()
        document = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, _LocalBaselineError):
        return {"status": "blocked", "reason": "workflow_state_unreadable"}
    if (
        not isinstance(document, dict)
        or document.get("schema_version") != "1"
        or not isinstance(document.get("state"), dict)
    ):
        return {"status": "blocked", "reason": "workflow_state_unreadable"}
    if document.get("workflow_ref") != workflow_ref.lower():
        return {"status": "blocked", "reason": "workflow_state_identity_mismatch"}
    return {
        "status": "current",
        "state": document.get("state"),
    }


class _LocalBaselineError(RuntimeError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _local_baseline_identity(workflow_ref: str) -> str:
    if not isinstance(workflow_ref, str) or not _UUID.fullmatch(workflow_ref):
        raise _LocalBaselineError("workflow_ref_invalid")
    return workflow_ref


def _local_baseline_root(workflow_root: str | Path, *, create: bool) -> Path:
    root = Path(os.path.abspath(workflow_root))
    _reject_local_symlink_components(root, "workflow_state_root")
    try:
        if create:
            root.mkdir(parents=True, exist_ok=True)
        _reject_local_symlink_components(root, "workflow_state_root")
        if not root.is_dir():
            raise _LocalBaselineError("workflow_state_root_unavailable")
        return root.resolve(strict=True)
    except OSError as exc:
        raise _LocalBaselineError("workflow_state_root_unavailable") from exc


def _reject_local_symlink_components(path: Path, reason: str) -> None:
    current = Path(os.path.abspath(path))
    while True:
        if current.is_symlink():
            raise _LocalBaselineError(reason + "_symlink")
        if current.parent == current:
            return
        current = current.parent


def _assert_local_regular_file(path: Path, reason: str) -> None:
    _reject_local_symlink_components(path, reason)
    if not path.is_file():
        raise _LocalBaselineError(reason + "_unavailable")


def _ensure_local_directory(path: Path, *, reason: str) -> None:
    _reject_local_symlink_components(path, reason)
    try:
        path.mkdir(exist_ok=True)
    except OSError as exc:
        raise _LocalBaselineError(reason + "_unavailable") from exc
    _reject_local_symlink_components(path, reason)
    if not path.is_dir():
        raise _LocalBaselineError(reason + "_unavailable")


def _baseline_document_bytes(document: dict[str, Any]) -> bytes:
    try:
        return _json_bytes(document)
    except (TypeError, ValueError) as exc:
        raise _LocalBaselineError("workflow_state_not_serializable") from exc


def _read_local_workflow_document(
    path: Path, workflow_ref: str
) -> tuple[bytes, dict[str, Any]]:
    _assert_local_regular_file(path, "workflow_state")
    try:
        raw = path.read_bytes()
        document = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise _LocalBaselineError("workflow_state_unreadable") from exc
    if (
        not isinstance(document, dict)
        or set(document) != {"workflow_ref", "schema_version", "state"}
        or document.get("workflow_ref") != workflow_ref
        or document.get("schema_version") != "1"
        or not isinstance(document.get("state"), dict)
    ):
        raise _LocalBaselineError("workflow_state_identity_mismatch")
    return raw, document


def commit_qa_workflow_baseline_local(
    workflow_root: str | Path,
    workflow_ref: str,
    desired_state: dict[str, Any],
    artifact_markdown: str,
) -> dict[str, Any]:
    """Commit a verified qa-workflow artifact as this workflow's local baseline."""
    try:
        ref = _local_baseline_identity(workflow_ref)
        if not isinstance(desired_state, dict) or not isinstance(
            artifact_markdown, str
        ):
            raise _LocalBaselineError("workflow_baseline_input_invalid")
        artifact_bytes = artifact_markdown.encode("utf-8")
        if len(artifact_bytes) > 16 * 1024 * 1024:
            raise _LocalBaselineError("workflow_artifact_limit_exceeded")

        root = _local_baseline_root(workflow_root, create=True)
        state_path = canonical_state_path(root, ref)
        _read_local_workflow_document(state_path, ref)
        artifact_digest = hashlib.sha256(artifact_bytes).hexdigest()
        artifact_ref = f"qa-workflow-local:{ref}"
        artifact_revision = f"sha256:{artifact_digest}"
        binding = {
            "artifact_ref": artifact_ref,
            "artifact_revision": artifact_revision,
            "artifact_sha256": artifact_digest,
        }
        state_candidate = dict(desired_state)
        state_candidate["last_completed_qa_workflow_artifact"] = binding
        document_bytes = _baseline_document_bytes(
            {"workflow_ref": ref, "schema_version": "1", "state": state_candidate}
        )

        artifact_root = root / "artifacts"
        workflow_artifact_root = artifact_root / ref
        qa_artifact_root = workflow_artifact_root / "qa-workflow"
        _ensure_local_directory(artifact_root, reason="workflow_artifact_root")
        _ensure_local_directory(workflow_artifact_root, reason="workflow_artifact_root")
        _ensure_local_directory(qa_artifact_root, reason="workflow_artifact_root")
        artifact_path = qa_artifact_root / f"{artifact_digest}.md"
        if artifact_path.is_symlink():
            raise _LocalBaselineError("workflow_artifact_symlink")
        published = create_if_absent(artifact_path, artifact_bytes)
        if published["status"] == "blocked":
            raise _LocalBaselineError("workflow_artifact_publish_unavailable")
        try:
            existing_artifact = artifact_path.read_bytes()
        except OSError as exc:
            raise _LocalBaselineError("workflow_artifact_readback_failed") from exc
        if (
            existing_artifact != artifact_bytes
            or hashlib.sha256(existing_artifact).hexdigest() != artifact_digest
        ):
            raise _LocalBaselineError("workflow_artifact_immutable_conflict")

        current_raw, current_document = _read_local_workflow_document(state_path, ref)
        if (
            current_raw == document_bytes
            and current_document["state"] == state_candidate
        ):
            return {
                "status": "committed_replay",
                "workflow_ref": ref,
                "artifact_ref": artifact_ref,
                "artifact_revision": artifact_revision,
                "artifact_sha256": artifact_digest,
            }

        temporary: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", dir=root, prefix=f".{ref}.", suffix=".tmp", delete=False
            ) as stream:
                temporary = stream.name
                stream.write(document_bytes)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, state_path)
            temporary = None
        except OSError as exc:
            raise _LocalBaselineError("workflow_state_replace_failed") from exc
        finally:
            if temporary is not None:
                try:
                    os.unlink(temporary)
                except OSError:
                    pass

        try:
            reread_raw, reread_document = _read_local_workflow_document(state_path, ref)
        except _LocalBaselineError as exc:
            raise _LocalBaselineError("workflow_state_readback_failed") from exc
        if reread_raw != document_bytes or reread_document["state"] != state_candidate:
            raise _LocalBaselineError("workflow_state_readback_failed")
        return {
            "status": "committed",
            "workflow_ref": ref,
            "artifact_ref": artifact_ref,
            "artifact_revision": artifact_revision,
            "artifact_sha256": artifact_digest,
        }
    except _LocalBaselineError as exc:
        return {"status": "blocked", "reason": exc.reason}
    except (OSError, ValueError):
        return {"status": "blocked", "reason": "workflow_baseline_io_failed"}


def read_qa_workflow_artifact_revision_local(
    workflow_root: str | Path,
    workflow_ref: str,
    artifact_ref: str,
    artifact_revision: str,
) -> dict[str, Any]:
    """Refetch an immutable local qa-workflow artifact from its fixed binding."""
    try:
        ref = _local_baseline_identity(workflow_ref)
        if (
            artifact_ref != f"qa-workflow-local:{ref}"
            or not isinstance(artifact_revision, str)
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", artifact_revision)
        ):
            raise _LocalBaselineError("historical_artifact_binding_invalid")
        root = _local_baseline_root(workflow_root, create=False)
        digest = artifact_revision.split(":", 1)[1]
        artifact_root = root / "artifacts"
        workflow_artifact_root = artifact_root / ref
        qa_artifact_root = workflow_artifact_root / "qa-workflow"
        for path in (artifact_root, workflow_artifact_root, qa_artifact_root):
            if path.is_symlink() or not path.is_dir():
                raise _LocalBaselineError("historical_artifact_path_unavailable")
        artifact_path = qa_artifact_root / f"{digest}.md"
        _assert_local_regular_file(artifact_path, "historical_artifact")
        raw = artifact_path.read_bytes()
        if len(raw) > 16 * 1024 * 1024 or hashlib.sha256(raw).hexdigest() != digest:
            raise _LocalBaselineError("historical_artifact_revision_mismatch")
        try:
            artifact_markdown = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise _LocalBaselineError("historical_artifact_not_utf8") from exc
        return {
            "status": "current",
            "workflow_ref": ref,
            "artifact_ref": artifact_ref,
            "artifact_revision": artifact_revision,
            "artifact_sha256": digest,
            "artifact_markdown": artifact_markdown,
        }
    except _LocalBaselineError as exc:
        return {"status": "blocked", "reason": exc.reason}
    except (OSError, ValueError):
        return {"status": "blocked", "reason": "historical_artifact_read_failed"}


_SHA256_REF = re.compile(r"^sha256:[0-9a-f]{64}$")
_CONTENT_IDENTITY = re.compile(r"^[0-9a-f]{64}$")
_SAFE_STORED_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}$")
_HMAC_DOCUMENT_IDENTITY = re.compile(r"^hmac-sha256:[0-9a-f]{64}$")


def _safe_stored_ref(value: Any) -> bool:
    return (
        isinstance(value, str)
        and bool(_SAFE_STORED_REF.fullmatch(value))
        and "://" not in value
        and "?" not in value
        and "#" not in value
    )


def _unique_ref_rows(
    value: Any, label: str, *, fields: tuple[str, ...]
) -> list[dict[str, str]]:
    if not isinstance(value, list) or not value:
        raise ValueError(f"{label}_missing")
    result: list[dict[str, str]] = []
    seen: set[tuple[str, ...]] = set()
    for row in value:
        if not isinstance(row, dict) or any(
            not _safe_stored_ref(row.get(key)) for key in fields
        ):
            raise ValueError(f"{label}_invalid")
        identity = tuple(row[key] for key in fields)
        if identity in seen:
            raise ValueError(f"{label}_duplicate")
        seen.add(identity)
        result.append({key: row[key] for key in fields})
    return sorted(result, key=lambda row: tuple(row[key] for key in fields))


def _canonical_wcag_basis(plan: Any) -> dict[str, Any]:
    if not isinstance(plan, dict) or plan.get("status") != "ready":
        raise ValueError("canonical_wcag_plan_unavailable")
    basis = plan.get("plan_basis")
    expected = {
        "wcag_version",
        "level",
        "samples",
        "variations",
        "process_memberships",
        "evaluation_ref",
        "evaluation_revision",
    }
    if not isinstance(basis, dict) or set(basis) != expected:
        raise ValueError("canonical_wcag_plan_basis_invalid")
    if basis.get("wcag_version") not in {"2.0", "2.1", "2.2"} or basis.get(
        "level"
    ) not in {"A", "AA", "AAA"}:
        raise ValueError("canonical_wcag_target_invalid")
    if not _safe_stored_ref(basis.get("evaluation_ref")) or not _safe_stored_ref(
        basis.get("evaluation_revision")
    ):
        raise ValueError("canonical_wcag_evaluation_identity_invalid")
    samples = basis.get("samples")
    variations = basis.get("variations")
    memberships = basis.get("process_memberships")
    if (
        not isinstance(samples, list)
        or not samples
        or not isinstance(variations, list)
        or not variations
        or not isinstance(memberships, dict)
    ):
        raise ValueError("canonical_wcag_selection_invalid")
    normalized_samples: list[dict[str, str]] = []
    sample_refs: set[str] = set()
    for row in samples:
        if not isinstance(row, dict) or set(row) - {
            "sample_ref",
            "identity_fingerprint",
            "target_identity",
            "sample_kind",
        }:
            raise ValueError("canonical_wcag_sample_invalid")
        sample_ref = row.get("sample_ref")
        identity = row.get("identity_fingerprint")
        target = row.get("target_identity")
        sample_kind = row.get("sample_kind")
        if (
            not _safe_stored_ref(sample_ref)
            or not isinstance(identity, str)
            or not _SHA256_REF.fullmatch(identity)
            or not isinstance(target, str)
            or not _HMAC_DOCUMENT_IDENTITY.fullmatch(target)
            or (sample_kind is not None and not _safe_stored_ref(sample_kind))
            or sample_ref in sample_refs
        ):
            raise ValueError("canonical_wcag_sample_invalid")
        sample_refs.add(sample_ref)
        normalized_samples.append(
            {
                "sample_ref": sample_ref,
                "identity_fingerprint": identity,
                "target_identity": target,
                **({"sample_kind": sample_kind} if sample_kind is not None else {}),
            }
        )
    normalized_samples.sort(key=lambda row: row["sample_ref"])
    normalized_variations: list[dict[str, str]] = []
    variation_identities: set[tuple[str, str]] = set()
    variations_by_sample: dict[str, int] = {ref: 0 for ref in sample_refs}
    for row in variations:
        if not isinstance(row, dict) or set(row) != {
            "sample_ref",
            "variation_ref",
            "identity_fingerprint",
        }:
            raise ValueError("canonical_wcag_variation_invalid")
        sample_ref, variation_ref, identity = (
            row.get("sample_ref"),
            row.get("variation_ref"),
            row.get("identity_fingerprint"),
        )
        pair = (sample_ref, variation_ref)
        if (
            sample_ref not in sample_refs
            or not _safe_stored_ref(variation_ref)
            or not isinstance(identity, str)
            or not _SHA256_REF.fullmatch(identity)
            or pair in variation_identities
        ):
            raise ValueError("canonical_wcag_variation_invalid")
        variation_identities.add(pair)
        variations_by_sample[sample_ref] += 1
        normalized_variations.append(
            {
                "sample_ref": sample_ref,
                "variation_ref": variation_ref,
                "identity_fingerprint": identity,
            }
        )
    if any(count == 0 for count in variations_by_sample.values()):
        raise ValueError("canonical_wcag_sample_variation_missing")
    normalized_variations.sort(
        key=lambda row: (row["sample_ref"], row["variation_ref"])
    )
    normalized_memberships: dict[str, str] = {}
    for sample_ref, process_ref in memberships.items():
        if sample_ref not in sample_refs or not _safe_stored_ref(process_ref):
            raise ValueError("canonical_wcag_process_membership_invalid")
        normalized_memberships[sample_ref] = process_ref
    criterion_rows = plan.get("criteria")
    if not isinstance(criterion_rows, list) or not criterion_rows:
        raise ValueError("canonical_wcag_criterion_rows_missing")
    normalized_criteria: list[dict[str, Any]] = []
    criterion_refs: set[str] = set()
    for row in criterion_rows:
        if not isinstance(row, dict):
            raise ValueError("canonical_wcag_criterion_row_invalid")
        fields = (
            "criterion_evaluation_ref",
            "evaluation_ref",
            "evaluation_revision",
            "sample_ref",
            "variation_ref",
            "criterion_ref",
        )
        if any(not _safe_stored_ref(row.get(key)) for key in fields):
            raise ValueError("canonical_wcag_criterion_row_invalid")
        process_ref = row.get("process_ref")
        if process_ref is not None and not _safe_stored_ref(process_ref):
            raise ValueError("canonical_wcag_criterion_row_invalid")
        ref = row["criterion_evaluation_ref"]
        if (
            ref in criterion_refs
            or row["evaluation_ref"] != basis["evaluation_ref"]
            or row["evaluation_revision"] != basis["evaluation_revision"]
        ):
            raise ValueError("canonical_wcag_criterion_row_duplicate_or_mismatched")
        if (
            row["sample_ref"] not in sample_refs
            or (row["sample_ref"], row["variation_ref"]) not in variation_identities
        ):
            raise ValueError("canonical_wcag_criterion_row_selection_mismatch")
        if row["process_ref"] != normalized_memberships.get(row["sample_ref"]):
            raise ValueError("canonical_wcag_criterion_row_process_mismatch")
        criterion_refs.add(ref)
        normalized_criteria.append(
            {key: row[key] for key in fields} | {"process_ref": process_ref}
        )
    normalized_criteria.sort(key=lambda row: row["criterion_evaluation_ref"])
    normalized_basis = {
        "wcag_version": basis["wcag_version"],
        "level": basis["level"],
        "samples": normalized_samples,
        "variations": normalized_variations,
        "process_memberships": dict(sorted(normalized_memberships.items())),
        "evaluation_ref": basis["evaluation_ref"],
        "evaluation_revision": basis["evaluation_revision"],
    }
    return {
        "basis": normalized_basis,
        "criteria": normalized_criteria,
        "criterion_evaluation_refs": sorted(criterion_refs),
    }


def _build_wcag_evaluation_record(
    *,
    evaluation_initialization: dict[str, Any],
    evaluation_inputs: dict[str, Any],
    product_scope_ref: str,
    scope_coverage: dict[str, Any],
    source_artifacts: list[dict[str, Any]],
    canonical_criterion_plan: dict[str, Any],
) -> dict[str, Any]:
    if (
        not isinstance(evaluation_initialization, dict)
        or evaluation_initialization.get("status") != "ready"
    ):
        raise ValueError("wcag_evaluation_initialization_not_ready")
    target = evaluation_initialization.get("target")
    if not isinstance(target, dict) or target.get("status") != "supported":
        raise ValueError("wcag_evaluation_target_unavailable")
    evaluation_ref = evaluation_initialization.get("evaluation_ref")
    evaluation_revision = evaluation_initialization.get("revision")
    input_fingerprint_value = evaluation_initialization.get("input_fingerprint")
    required_inputs = {
        "artifact_ref",
        "artifact_revision",
        "evaluator",
        "evaluation_date",
        "live_web_target",
        "commissioner",
        "wcag_version",
        "level",
        "product_scope",
        "product_enclosure",
        "accessibility_support_baseline",
        "browser_user_agent_baseline",
        "role_permission_environment",
        "side_effect_scope",
        "cleanup_scope",
        "evaluation_period",
    }
    optional_inputs = {"technologies_relied_upon"}
    version, level = target.get("version"), target.get("level")
    if (
        not _safe_stored_ref(evaluation_ref)
        or not _safe_stored_ref(evaluation_revision)
        or not isinstance(input_fingerprint_value, str)
        or not _SHA256_REF.fullmatch(input_fingerprint_value)
        or version not in {"2.0", "2.1", "2.2"}
        or level not in {"A", "AA", "AAA"}
        or not _safe_stored_ref(product_scope_ref)
    ):
        raise ValueError("wcag_evaluation_source_invalid")
    if (
        not isinstance(evaluation_inputs, dict)
        or not required_inputs <= set(evaluation_inputs)
        or set(evaluation_inputs) - required_inputs - optional_inputs
        or "sha256:" + content_identity(evaluation_inputs) != input_fingerprint_value
        or evaluation_inputs.get("artifact_ref") != evaluation_ref
        or evaluation_inputs.get("artifact_revision") != evaluation_revision
        or evaluation_inputs.get("wcag_version") != version
        or evaluation_inputs.get("level") != level
        or evaluation_inputs.get("product_enclosure") != product_scope_ref
        or not _safe_stored_ref(evaluation_inputs.get("evaluator"))
        or not _safe_stored_ref(evaluation_inputs.get("commissioner"))
        or (
            "technologies_relied_upon" in evaluation_inputs
            and (
                not isinstance(evaluation_inputs["technologies_relied_upon"], list)
                or any(
                    not isinstance(value, str) or not value.strip()
                    for value in evaluation_inputs["technologies_relied_upon"]
                )
                or len(evaluation_inputs["technologies_relied_upon"])
                != len(set(evaluation_inputs["technologies_relied_upon"]))
            )
        )
    ):
        raise ValueError("wcag_evaluation_initialization_source_mismatch")
    if not isinstance(scope_coverage, dict) or scope_coverage.get("status") != "ready":
        raise ValueError("wcag_scope_not_confirmed")
    scope_rows = scope_coverage.get("scope_coverage")
    if not isinstance(scope_rows, list) or not scope_rows:
        raise ValueError("wcag_scope_evidence_missing")
    compact_scope: list[dict[str, Any]] = []
    scope_refs: set[str] = set()
    scope_keys: set[str] = set()
    scope_evidence: set[str] = set()
    for row in scope_rows:
        if not isinstance(row, dict) or row.get("decision") not in {
            "in-scope",
            "out-of-product",
        }:
            raise ValueError("wcag_scope_unresolved")
        scope_ref, scope_key, evidence_refs = (
            row.get("scope_ref"),
            row.get("scope_key"),
            row.get("evidence_refs"),
        )
        if (
            not _safe_stored_ref(scope_ref)
            or not _safe_stored_ref(scope_key)
            or scope_ref in scope_refs
            or scope_key in scope_keys
            or not isinstance(evidence_refs, list)
            or not evidence_refs
            or any(not _safe_stored_ref(ref) for ref in evidence_refs)
            or len(evidence_refs) != len(set(evidence_refs))
            or (
                row["decision"] == "out-of-product"
                and not isinstance(row.get("reason"), str)
            )
        ):
            raise ValueError("wcag_scope_evidence_invalid")
        scope_refs.add(scope_ref)
        scope_keys.add(scope_key)
        scope_evidence.update(evidence_refs)
        compact = {
            "scope_ref": scope_ref,
            "scope_key": scope_key,
            "decision": row["decision"],
            "evidence_refs": sorted(evidence_refs),
        }
        if row["decision"] == "out-of-product":
            compact["reason"] = row["reason"]
        compact_scope.append(compact)
    compact_scope.sort(key=lambda row: row["scope_key"])
    sources = _unique_ref_rows(
        source_artifacts,
        "wcag_source_artifacts",
        fields=("artifact_ref", "artifact_revision", "purpose"),
    )
    if (
        any(
            row["purpose"]
            not in {
                "evaluation",
                "scope",
                "sample-selection",
                "variation",
                "process",
                "accessibility-support-baseline",
                "owner-commitment",
            }
            for row in sources
        )
        or not any(
            row["artifact_ref"] == evaluation_ref
            and row["artifact_revision"] == evaluation_revision
            and row["purpose"] == "evaluation"
            for row in sources
        )
        or not any(
            row["artifact_ref"] == product_scope_ref and row["purpose"] == "scope"
            for row in sources
        )
        or not any(row["purpose"] == "sample-selection" for row in sources)
    ):
        raise ValueError("wcag_evaluation_source_artifact_mismatch")
    plan = _canonical_wcag_basis(canonical_criterion_plan)
    basis = plan["basis"]
    if (
        basis["evaluation_ref"] != evaluation_ref
        or basis["evaluation_revision"] != evaluation_revision
        or basis["wcag_version"] != version
        or basis["level"] != level
    ):
        raise ValueError("wcag_plan_does_not_match_initialized_evaluation")
    return {
        "schema_version": "2",
        "evaluation_ref": evaluation_ref,
        "evaluation_revision": evaluation_revision,
        "wcag_version": version,
        "level": level,
        "evaluation_inputs": evaluation_inputs,
        "initialization_fingerprint": input_fingerprint_value,
        "evaluator_ref": evaluation_inputs["evaluator"],
        "commissioner_ref": evaluation_inputs["commissioner"],
        "product_enclosure_ref": evaluation_inputs["product_enclosure"],
        "product_scope_ref": product_scope_ref,
        "scope_coverage": compact_scope,
        "scope_evidence_refs": sorted(scope_evidence),
        "source_artifacts": sources,
        "selected_samples": basis["samples"],
        "presentation_variations": basis["variations"],
        "process_memberships": basis["process_memberships"],
        "canonical_plan_basis": basis,
        "canonical_plan_fingerprint": "sha256:"
        + content_identity(canonical_criterion_plan),
        "criterion_rows": plan["criteria"],
        "criterion_evaluation_refs": plan["criterion_evaluation_refs"],
        "record_status": "plan-finalized",
        "report_status": "open",
        "report_fingerprint": None,
        "report_result_refs": [],
        "report_criterion_evaluation_refs": [],
    }


def _wcag_evaluation_directory(value: str | Path) -> Path:
    directory = Path(os.path.abspath(Path(value).expanduser()))
    _reject_local_symlink_components(directory, "wcag_evaluation_directory")
    return directory


def _wcag_json_path(directory: Path, name: str) -> Path:
    if name not in {
        "evaluation.json",
        "canonical-plan.json",
        "results.json",
        "runtime-result.json",
        "report-closure.json",
        "report.md",
    }:
        raise ValueError("wcag_evaluation_file_name_invalid")
    _reject_local_symlink_components(directory / name, "wcag_evaluation_artifact")
    return directory / name


def _write_wcag_json(
    directory: Path, name: str, value: Any, *, replace: bool = False
) -> dict[str, Any]:
    path = _wcag_json_path(directory, name)
    raw = _json_bytes(value)
    try:
        directory.mkdir(parents=True, exist_ok=True)
        if path.is_symlink():
            return {"status": "blocked", "reason": "wcag_evaluation_artifact_symlink"}
        if not replace:
            result = create_if_absent(path, raw)
            if result["status"] == "created":
                return result
            if result["status"] != "conflict":
                return result
            existing = json.loads(path.read_text(encoding="utf-8"))
            return {
                "status": "existing" if existing == value else "conflict",
                "path": str(path),
            }
        temporary: str | None = None
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=directory, prefix=f".{name}.", delete=False
        ) as stream:
            temporary = stream.name
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        return {"status": "written", "path": str(path)}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError):
        return {"status": "blocked", "reason": "wcag_evaluation_save_failed"}
    finally:
        if "temporary" in locals() and temporary is not None:
            try:
                os.unlink(temporary)
            except OSError:
                pass


def _read_wcag_json(directory: Path, name: str) -> Any:
    path = _wcag_json_path(directory, name)
    if path.is_symlink() or not path.is_file():
        raise ValueError("wcag_evaluation_artifact_missing")
    return json.loads(path.read_text(encoding="utf-8"))


def _write_wcag_text(directory: Path, name: str, value: str) -> dict[str, Any]:
    if name != "report.md" or not isinstance(value, str):
        return {"status": "blocked", "reason": "wcag_report_text_invalid"}
    path = _wcag_json_path(directory, name)
    try:
        directory.mkdir(parents=True, exist_ok=True)
        if path.is_symlink():
            return {"status": "blocked", "reason": "wcag_evaluation_artifact_symlink"}
        encoded = value.encode("utf-8")
        if path.exists():
            return {
                "status": "existing" if path.read_bytes() == encoded else "conflict",
                "path": str(path),
            }
        temporary: str | None = None
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=directory, prefix=f".{name}.", delete=False
        ) as stream:
            temporary = stream.name
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path, follow_symlinks=False)
        return {"status": "created", "path": str(path)}
    except OSError as exc:
        return {
            "status": "blocked",
            "reason": f"wcag_report_save_failed:{type(exc).__name__}",
        }
    finally:
        if "temporary" in locals() and temporary is not None:
            try:
                os.unlink(temporary)
            except OSError:
                pass


def register_wcag_evaluation_plan(
    evaluation_directory: str | Path,
    *,
    evaluation_initialization: dict[str, Any],
    evaluation_inputs: dict[str, Any],
    product_scope_ref: str,
    scope_coverage: dict[str, Any],
    source_artifacts: list[dict[str, Any]],
    canonical_criterion_plan: dict[str, Any],
) -> dict[str, Any]:
    """Save the current WCAG Plan and its source/scope contract as ordinary JSON."""
    try:
        directory = _wcag_evaluation_directory(evaluation_directory)
        record = _build_wcag_evaluation_record(
            evaluation_initialization=evaluation_initialization,
            evaluation_inputs=evaluation_inputs,
            product_scope_ref=product_scope_ref,
            scope_coverage=scope_coverage,
            source_artifacts=source_artifacts,
            canonical_criterion_plan=canonical_criterion_plan,
        )
    except (AttributeError, OSError, TypeError, ValueError, _LocalBaselineError):
        return {"status": "blocked", "reason": "wcag_evaluation_registration_invalid"}
    plan_saved = _write_wcag_json(
        directory, "canonical-plan.json", canonical_criterion_plan
    )
    if plan_saved["status"] not in {"created", "existing"}:
        return {
            "status": plan_saved["status"],
            "reason": plan_saved.get("reason", "canonical_wcag_plan_conflict"),
        }
    evaluation_saved = _write_wcag_json(directory, "evaluation.json", record)
    if evaluation_saved["status"] not in {"created", "existing"}:
        return {
            "status": evaluation_saved["status"],
            "reason": evaluation_saved.get(
                "reason", "wcag_evaluation_revision_conflict"
            ),
        }
    verified = read_wcag_evaluation_state(
        directory,
        record["evaluation_ref"],
        evaluation_revision=record["evaluation_revision"],
    )
    if verified.get("status") != "current":
        return {
            "status": "blocked",
            "reason": "wcag_evaluation_registration_readback_failed",
        }
    return {
        "status": "registered",
        "evaluation_ref": record["evaluation_ref"],
        "evaluation_revision": record["evaluation_revision"],
        "evaluation_directory": str(directory),
        "canonical_plan_fingerprint": record["canonical_plan_fingerprint"],
        "idempotent": plan_saved["status"] == "existing"
        and evaluation_saved["status"] == "existing",
    }


def read_wcag_evaluation_state(
    evaluation_directory: str | Path,
    evaluation_ref: str,
    *,
    evaluation_revision: str | None = None,
) -> dict[str, Any]:
    try:
        directory = _wcag_evaluation_directory(evaluation_directory)
        record = _read_wcag_json(directory, "evaluation.json")
        plan = _read_wcag_json(directory, "canonical-plan.json")
        if not isinstance(record, dict) or record.get("schema_version") not in {
            "1",
            "2",
        }:
            raise ValueError("wcag_evaluation_state_corrupt")
        if record.get("evaluation_ref") != evaluation_ref:
            return {"status": "conflict", "reason": "wcag_evaluation_identity_mismatch"}
        if (
            evaluation_revision is not None
            and record.get("evaluation_revision") != evaluation_revision
        ):
            return {"status": "conflict", "reason": "wcag_evaluation_revision_changed"}
        expected_record = record
        if record.get("schema_version") == "2":
            expected_record = _build_wcag_evaluation_record(
                evaluation_initialization={
                    "status": "ready",
                    "evaluation_ref": record.get("evaluation_ref"),
                    "revision": record.get("evaluation_revision"),
                    "input_fingerprint": record.get("initialization_fingerprint"),
                    "target": {
                        "status": "supported",
                        "version": record.get("wcag_version"),
                        "level": record.get("level"),
                    },
                },
                evaluation_inputs=record.get("evaluation_inputs"),
                product_scope_ref=record.get("product_scope_ref"),
                scope_coverage={
                    "status": "ready",
                    "scope_coverage": record.get("scope_coverage"),
                },
                source_artifacts=record.get("source_artifacts"),
                canonical_criterion_plan=plan,
            )
            expected_record.update(
                {
                    key: record.get(key)
                    for key in (
                        "record_status",
                        "report_status",
                        "report_fingerprint",
                        "report_result_refs",
                        "report_criterion_evaluation_refs",
                    )
                }
            )
        if (
            (record.get("schema_version") == "2" and expected_record != record)
            or record.get("record_status") != "plan-finalized"
            or record.get("canonical_plan_fingerprint")
            != "sha256:" + content_identity(plan)
            or validate_wcag_plan_against_state(record, plan).get("status") != "current"
            or record.get("report_status") not in {"open", "complete"}
        ):
            raise ValueError("wcag_evaluation_state_corrupt")
        if record["report_status"] == "complete":
            closure = _read_wcag_json(directory, "report-closure.json")
            results = _read_wcag_json(directory, "results.json")
            runtime_result = _read_wcag_json(directory, "runtime-result.json")
            if not isinstance(closure, dict) or not isinstance(results, dict):
                raise ValueError("wcag_formal_report_state_corrupt")
            summary = _wcag_report_result_summary(record, results.get("results"))
            expected_closure = _verify_wcag_em_report_closure(
                plan, results["results"], closure.get("report_closure_inputs")
            )
            runtime_payload = (
                runtime_result.get("payload")
                if isinstance(runtime_result, dict)
                else None
            )
            report_fingerprint = "sha256:" + content_identity(
                {
                    "evaluation_ref": evaluation_ref,
                    "evaluation_revision": record["evaluation_revision"],
                    "canonical_plan_fingerprint": record["canonical_plan_fingerprint"],
                    "results_fingerprint": summary["fingerprint"],
                    "runtime_result_fingerprint": _wcag_runtime_result_fingerprint(
                        runtime_result
                    ),
                    "closure": expected_closure,
                }
            )
            expected_report_refs = [
                row["sample_result_ref"] for row in summary["results"]
            ]
            expected_criterion_refs = [
                row["criterion_evaluation_ref"] for row in summary["results"]
            ]
            if (
                results.get("schema_version") != "1"
                or results.get("evaluation_ref") != evaluation_ref
                or results.get("evaluation_revision")
                != record.get("evaluation_revision")
                or results.get("results_fingerprint") != summary["fingerprint"]
                or closure.get("schema_version") != "1"
                or closure.get("evaluation_ref") != evaluation_ref
                or closure.get("evaluation_revision")
                != record.get("evaluation_revision")
                or closure.get("canonical_plan_fingerprint")
                != record["canonical_plan_fingerprint"]
                or closure.get("results_fingerprint") != summary["fingerprint"]
                or closure.get("closure") != expected_closure
                or expected_closure.get("status") != "complete"
                or not isinstance(runtime_result, dict)
                or runtime_result.get("skill") != "wcag-conformance-evaluation"
                or runtime_result.get("runtime_unit_key") != "artifact:wcag_runtime:all"
                or runtime_result.get("runtime_status") != "ok"
                or runtime_result.get("result_status") != "ready"
                or not isinstance(runtime_payload, dict)
                or runtime_payload.get("operation") != "close-report"
                or runtime_payload.get("result") != expected_closure
                or closure.get("runtime_result_fingerprint")
                != _wcag_runtime_result_fingerprint(runtime_result)
                or closure.get("report_fingerprint") != report_fingerprint
                or record.get("report_fingerprint") != report_fingerprint
                or record.get("report_result_refs") != expected_report_refs
                or record.get("report_criterion_evaluation_refs")
                != expected_criterion_refs
                or _wcag_json_path(directory, "report.md").read_text(encoding="utf-8")
                != _render_wcag_formal_report(
                    record, summary["results"], closure["report_closure_inputs"]
                )
            ):
                raise ValueError("wcag_formal_report_state_corrupt")
        return {
            "status": "current",
            "evaluation_ref": evaluation_ref,
            "evaluation_revision": record["evaluation_revision"],
            "evaluation": record,
            "canonical_criterion_plan": plan,
            "evaluation_directory": str(directory),
        }
    except (
        OSError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        TypeError,
        ValueError,
        _LocalBaselineError,
    ):
        return {"status": "blocked", "reason": "wcag_evaluation_unavailable_or_corrupt"}


def validate_wcag_plan_against_state(
    evaluation: dict[str, Any], canonical_criterion_plan: dict[str, Any]
) -> dict[str, Any]:
    try:
        normalized = _canonical_wcag_basis(canonical_criterion_plan)
        if (
            normalized["basis"] != evaluation.get("canonical_plan_basis")
            or normalized["criterion_evaluation_refs"]
            != evaluation.get("criterion_evaluation_refs")
            or normalized["criteria"] != evaluation.get("criterion_rows")
            or "sha256:" + content_identity(canonical_criterion_plan)
            != evaluation.get("canonical_plan_fingerprint")
            or canonical_criterion_plan.get("evaluation_ref")
            != evaluation.get("evaluation_ref")
            or canonical_criterion_plan.get("evaluation_revision")
            != evaluation.get("evaluation_revision")
            or canonical_criterion_plan.get("wcag_version")
            != evaluation.get("wcag_version")
            or canonical_criterion_plan.get("level") != evaluation.get("level")
        ):
            return {
                "status": "conflict",
                "reason": "canonical_wcag_plan_does_not_match_saved_current_scope",
            }
    except (AttributeError, TypeError, ValueError):
        return {"status": "blocked", "reason": "canonical_wcag_plan_invalid"}
    return {
        "status": "current",
        "plan_fingerprint": evaluation["canonical_plan_fingerprint"],
    }


def _wcag_report_result_summary(
    evaluation: dict[str, Any], sample_results: Any
) -> dict[str, Any]:
    if not isinstance(sample_results, list):
        raise ValueError("wcag_report_results_invalid")
    expected = {
        row["criterion_evaluation_ref"]: row for row in evaluation["criterion_rows"]
    }
    actual: dict[str, dict[str, Any]] = {}
    for row in sample_results:
        if not isinstance(row, dict):
            raise ValueError("wcag_report_result_invalid")
        ref = row.get("criterion_evaluation_ref")
        if not _safe_stored_ref(ref) or ref in actual:
            raise ValueError("wcag_report_result_duplicate_or_invalid")
        planned = expected.get(ref)
        if planned is None:
            raise ValueError("wcag_report_result_extra")
        identity_fields = (
            "evaluation_ref",
            "evaluation_revision",
            "sample_ref",
            "variation_ref",
            "process_ref",
        )
        if any(row.get(key) != planned.get(key) for key in identity_fields):
            raise ValueError("wcag_report_result_identity_mismatch")
        if (
            row.get("requirement_ref") != planned.get("criterion_ref")
            or row.get("freshness_status") != "current"
            or row.get("result") not in {"satisfied", "not-satisfied"}
            or not _safe_stored_ref(row.get("sample_result_ref"))
        ):
            raise ValueError("wcag_report_result_not_current_complete")
        actual[ref] = {
            "sample_result_ref": row["sample_result_ref"],
            "criterion_evaluation_ref": ref,
            "evaluation_ref": row["evaluation_ref"],
            "evaluation_revision": row["evaluation_revision"],
            "sample_ref": row["sample_ref"],
            "variation_ref": row["variation_ref"],
            "process_ref": row.get("process_ref"),
            "requirement_ref": row["requirement_ref"],
            "result": row["result"],
            "freshness_status": row["freshness_status"],
        }
    if set(actual) != set(expected):
        raise ValueError("wcag_report_result_set_incomplete")
    rows = [actual[key] for key in sorted(actual)]
    return {"results": rows, "fingerprint": "sha256:" + content_identity(rows)}


def _wcag_runtime_result_fingerprint(runtime_result: dict[str, Any]) -> str:
    return "sha256:" + content_identity(runtime_result)


def _verify_wcag_em_report_closure(
    canonical_criterion_plan: dict[str, Any],
    sample_results: list[dict[str, Any]],
    closure_inputs: dict[str, Any],
) -> dict[str, Any]:
    required = {"required_steps", "step_outcomes", "example_coverage"}
    allowed = required | {
        "required_criterion_evaluation_refs",
        "all_occurrence_requirements",
        "accessible_output_closure",
        "formal_conformance_inputs",
    }
    if not required.issubset(closure_inputs) or set(closure_inputs) - allowed:
        return {"status": "blocked", "reason": "wcag_em_report_closure_inputs_invalid"}
    scripts = (
        Path(__file__).resolve().parents[2] / "wcag-conformance-evaluation" / "scripts"
    )
    module_path = scripts / "wcag_em_structure.py"
    if not module_path.is_file():
        return {"status": "blocked", "reason": "wcag_em_closure_helper_unavailable"}
    module_name = "wcag_em_structure"
    existing = sys.modules.get(module_name)
    if (
        getattr(existing, "__file__", None)
        and Path(existing.__file__).resolve() != module_path.resolve()
    ):
        return {
            "status": "blocked",
            "reason": "wcag_em_closure_helper_identity_mismatch",
        }
    added = str(scripts) not in sys.path
    if added:
        sys.path.insert(0, str(scripts))
    try:
        structure = importlib.import_module(module_name)
        closure = structure.close_report(
            **closure_inputs,
            sample_results=sample_results,
            canonical_criterion_plan=canonical_criterion_plan,
        )
    except (AttributeError, ImportError, KeyError, OSError, TypeError, ValueError):
        return {
            "status": "blocked",
            "reason": "wcag_em_report_closure_verification_failed",
        }
    finally:
        if added:
            try:
                sys.path.remove(str(scripts))
            except ValueError:
                pass
    return (
        closure
        if isinstance(closure, dict)
        else {"status": "blocked", "reason": "wcag_em_report_closure_invalid"}
    )


def _render_wcag_formal_report(
    record: dict[str, Any],
    results: list[dict[str, Any]],
    closure_inputs: dict[str, Any],
) -> str:
    lines = [
        "# WCAG適合性評価報告",
        "",
        f"- 評価ref: `{record['evaluation_ref']}`",
        f"- 評価revision: `{record['evaluation_revision']}`",
        f"- 対象範囲ref: `{record['product_scope_ref']}`",
        f"- WCAG: {record['wcag_version']} Level {record['level']}",
        "- 評価工程closure: complete",
        "",
        "## 適合性基準結果",
        "",
        "| 基準ref | サンプル結果ref | 結果 | 現在性 |",
        "| --- | --- | --- | --- |",
    ]
    for row in results:
        lines.append(
            f"| `{row['requirement_ref']}` | `{row['sample_result_ref']}` | {row['result']} | {row['freshness_status']} |"
        )
    lines.extend(
        [
            "",
            "## WCAG-EM工程",
            "",
            f"必須工程: {', '.join(closure_inputs.get('required_steps', []))}",
            "",
            "この報告は評価結果と工程の記録です。適合主張・部分適合声明は別の正式判断です。",
            "",
        ]
    )
    return "\n".join(lines)


def finalize_wcag_report(
    evaluation_directory: str | Path,
    *,
    evaluation_ref: str,
    evaluation_revision: str,
    canonical_criterion_plan: dict[str, Any],
    sample_results: list[dict[str, Any]],
    report_closure_inputs: dict[str, Any],
    wcag_runtime_result: dict[str, Any],
) -> dict[str, Any]:
    """Validate saved WCAG inputs and persist one complete report JSON/Markdown set."""
    saved = read_wcag_evaluation_state(
        evaluation_directory, evaluation_ref, evaluation_revision=evaluation_revision
    )
    if saved.get("status") != "current":
        return {
            "status": "blocked",
            "reason": saved.get("reason", "wcag_evaluation_unavailable"),
        }
    record, saved_plan = saved["evaluation"], saved["canonical_criterion_plan"]
    plan_check = validate_wcag_plan_against_state(record, canonical_criterion_plan)
    if plan_check.get("status") != "current" or canonical_criterion_plan != saved_plan:
        return {
            "status": "conflict",
            "reason": "canonical_wcag_plan_not_current_saved_plan",
        }
    try:
        result_summary = _wcag_report_result_summary(record, sample_results)
    except (KeyError, TypeError, ValueError):
        return {
            "status": "blocked",
            "reason": "wcag_report_result_set_incomplete_or_stale",
        }
    closure = _verify_wcag_em_report_closure(
        saved_plan, sample_results, report_closure_inputs
    )
    runtime_payload = (
        wcag_runtime_result.get("payload")
        if isinstance(wcag_runtime_result, dict)
        else None
    )
    runtime_result = (
        runtime_payload.get("result") if isinstance(runtime_payload, dict) else None
    )
    if (
        not isinstance(wcag_runtime_result, dict)
        or wcag_runtime_result.get("skill") != "wcag-conformance-evaluation"
        or wcag_runtime_result.get("runtime_unit_key") != "artifact:wcag_runtime:all"
        or wcag_runtime_result.get("runtime_status") != "ok"
        or wcag_runtime_result.get("result_status") != "ready"
        or runtime_payload.get("operation") != "close-report"
        or runtime_result != closure
        or closure.get("status") != "complete"
    ):
        return {
            "status": "blocked",
            "reason": "owner_wcag_runtime_result_or_closure_invalid",
        }
    runtime_fingerprint = _wcag_runtime_result_fingerprint(wcag_runtime_result)
    report_fingerprint = "sha256:" + content_identity(
        {
            "evaluation_ref": evaluation_ref,
            "evaluation_revision": evaluation_revision,
            "canonical_plan_fingerprint": record["canonical_plan_fingerprint"],
            "results_fingerprint": result_summary["fingerprint"],
            "runtime_result_fingerprint": runtime_fingerprint,
            "closure": closure,
        }
    )
    if record.get("report_status") == "complete":
        if record.get("report_fingerprint") == report_fingerprint:
            return {
                "status": "complete",
                "evaluation_ref": evaluation_ref,
                "evaluation_revision": evaluation_revision,
                "report_fingerprint": report_fingerprint,
                "idempotent": True,
            }
        return {"status": "conflict", "reason": "completed_wcag_report_is_immutable"}
    if record.get("report_status") != "open":
        return {"status": "blocked", "reason": "wcag_report_state_invalid"}
    directory = Path(saved["evaluation_directory"])
    result_document = {
        "schema_version": "1",
        "evaluation_ref": evaluation_ref,
        "evaluation_revision": evaluation_revision,
        "results": sample_results,
        "results_fingerprint": result_summary["fingerprint"],
    }
    closure_document = {
        "schema_version": "1",
        "evaluation_ref": evaluation_ref,
        "evaluation_revision": evaluation_revision,
        "canonical_plan_fingerprint": record["canonical_plan_fingerprint"],
        "results_fingerprint": result_summary["fingerprint"],
        "runtime_result_fingerprint": runtime_fingerprint,
        "report_fingerprint": report_fingerprint,
        "closure": closure,
        "report_closure_inputs": report_closure_inputs,
    }
    report_markdown = _render_wcag_formal_report(
        record, result_summary["results"], report_closure_inputs
    )
    for name, document in (
        ("results.json", result_document),
        ("runtime-result.json", wcag_runtime_result),
    ):
        saved_file = _write_wcag_json(directory, name, document)
        if saved_file["status"] not in {"created", "existing"}:
            return {
                "status": "blocked",
                "reason": saved_file.get("reason", "wcag_report_save_failed"),
            }
    saved_markdown = _write_wcag_text(directory, "report.md", report_markdown)
    if saved_markdown["status"] not in {"created", "existing"}:
        return {
            "status": "blocked",
            "reason": saved_markdown.get("reason", "wcag_report_save_failed"),
        }
    saved_closure = _write_wcag_json(directory, "report-closure.json", closure_document)
    if saved_closure["status"] not in {"created", "existing"}:
        return {
            "status": "blocked",
            "reason": saved_closure.get("reason", "wcag_report_closure_save_failed"),
        }
    record = dict(record)
    record.update(
        {
            "report_status": "complete",
            "report_fingerprint": report_fingerprint,
            "report_result_refs": [
                row["sample_result_ref"] for row in result_summary["results"]
            ],
            "report_criterion_evaluation_refs": [
                row["criterion_evaluation_ref"] for row in result_summary["results"]
            ],
        }
    )
    record_saved = _write_wcag_json(directory, "evaluation.json", record, replace=True)
    if record_saved.get("status") != "written":
        return {"status": "blocked", "reason": "wcag_report_status_save_failed"}
    verified = read_wcag_evaluation_state(
        directory, evaluation_ref, evaluation_revision=evaluation_revision
    )
    if (
        verified.get("status") != "current"
        or verified["evaluation"].get("report_fingerprint") != report_fingerprint
    ):
        return {"status": "blocked", "reason": "wcag_report_save_verification_failed"}
    return {
        "status": "complete",
        "evaluation_ref": evaluation_ref,
        "evaluation_revision": evaluation_revision,
        "report_fingerprint": report_fingerprint,
        "evaluation_directory": str(directory),
        "idempotent": False,
    }
