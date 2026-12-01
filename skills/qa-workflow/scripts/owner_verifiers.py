"""Owner verifier registry for machine-verifiable qa-workflow scopes.

Some Skills without runtime-v2 roots have an owner CLI that verifies a stored
canonical artifact; this module registers only those machine-verification
entry points. It never judges process semantics itself. Semantic-only Skills do
not need a generic verifier registration: their completion remains with
qa-workflow and the owning Skill's contract.
The evidence (the stored text and its readback) is supplied by the caller; this
module does not read the storage provider again to confirm it. The trusted call
site must acquire the readback from the selected root/store and protect the
handoff. Ordinary local filesystem saves rely on existing OS permissions and do
not require a dedicated authentication host. Shared or external providers still
use their existing authorization boundary. Each registered
verifier checks that the supplied text's hash matches the readback, runs the
owner's script as a subprocess (JSON on stdin, JSON on stdout) to validate the
readback and the identity the scope claims, and checks source currentness where
the registration defines it. A self-declared "verified" value is not enough: the
owner's validator must pass. Producing the readback from the store is the
caller's responsibility (store side). A missing script, a failing command,
unparsable output or any mismatch leaves the scope unverified.

Registered owners are only those with a deterministic production entry point that
can verify a stored artifact or recompute it from its inputs. Calling this module
directly for an unregistered Skill returns unverified; workflow_runtime does not
turn that registry absence into a blocking issue for semantic-only scopes.

Registered owners (9): test-item-analysis, test-condition-analysis,
e2e-test-selection, test-reporting, test-requirements-analysis,
test-architecture-design, test-management, context-signal-audit and
context-rule-synthesis. The two context owners validate canonical batch/run
content, consistency of supplied artifact readbacks, and their completion
contracts. Fixtures exercise this interface; they do not establish the selected
operational root, its OS permissions, or an external provider connection. For the three stored-artifact
Skills (requirements, architecture, management) the owner script must pass
``validate``, ``validate_readback`` (readback identity = canonical stored text),
``impact`` (``current``) and ``completion_check`` (``complete``). A current
source alone never completes a scope: the owner's ``completion_check`` must also
report complete.

Approval boundary: an owner ``completion_check`` accepts an approval only when
the record is bound to the saved artifact and its actual decision evidence.
Owner validators report ``approval_authenticity: "not_established_by_this_validator"``;
this module records the same value and never establishes the responder's
identity, organizational authority, or an external owner's authorization.
Approval evidence and source revisions are caller-supplied. Readback is also
caller-supplied and checked for consistency; the verifier does not establish
which root was permitted.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

from runtime_contract import OWNER_VERIFIED_SKILLS

SKILLS_ROOT = Path(__file__).resolve().parents[2]
TIMEOUT_SECONDS = 60
MAX_OUTPUT_BYTES = 8 * 1024 * 1024
NOT_REGISTERED = "owner_verifier_not_registered"


class VerificationFailed(Exception):
    """The owner could not verify the scope; ``reason`` is a stable code."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _stored_json(value: Any, name: str) -> tuple[Any, str]:
    """Parse a stored text and return ``(value, sha256 of its exact UTF-8 bytes)``.

    The runtime canonicalizes (and reorders) every structured input before a
    handler sees it, which would change the bytes read from a file. The caller
    therefore supplies the exact stored text alongside its current readback hash.
    """
    if not isinstance(value, str) or not value.strip():
        raise VerificationFailed(f"{name}_must_be_the_stored_text")
    try:
        parsed = json.loads(value)
    except ValueError as exc:
        raise VerificationFailed(f"{name}_is_not_json") from exc
    return parsed, hashlib.sha256(value.encode("utf-8")).hexdigest()


def _exact(value: Any) -> Any:
    normalized = getattr(value, "normalized", None)
    if callable(normalized):
        return normalized()
    raise TypeError(f"not JSON serializable: {type(value).__name__}")


def _run_owner(
    relative_script: str, request: Any, args: tuple[str, ...] = ()
) -> dict[str, Any]:
    script = SKILLS_ROOT / relative_script
    if not script.is_file():
        raise VerificationFailed("owner_verifier_unavailable")
    try:
        completed = subprocess.run(
            [sys.executable, str(script), *args],
            input=json.dumps(request, ensure_ascii=False, default=_exact).encode(
                "utf-8"
            ),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise VerificationFailed("owner_verifier_unavailable") from exc
    if completed.returncode != 0 or len(completed.stdout) > MAX_OUTPUT_BYTES:
        raise VerificationFailed("owner_verifier_failed")
    try:
        result = json.loads(completed.stdout.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise VerificationFailed("owner_verifier_output_invalid") from exc
    if not isinstance(result, dict):
        raise VerificationFailed("owner_verifier_output_invalid")
    return result


def _evidence(scope: dict[str, Any]) -> dict[str, Any]:
    value = scope["normalized_input"].get("owner_verification")
    if not isinstance(value, dict):
        raise VerificationFailed("owner_verification_missing")
    if not isinstance(scope.get("target"), str) or not scope["target"].strip():
        raise VerificationFailed("scope_target_required")
    return value


def _expected_revision(evidence: dict[str, Any]) -> str:
    """Return the selected artifact's file identity used by its readback."""
    revision = evidence.get("expected_revision")
    if (
        not isinstance(revision, str)
        or not revision.strip()
        or revision != revision.strip()
    ):
        raise VerificationFailed("expected_revision_invalid")
    return revision


def _context_request(scope: dict[str, Any]) -> dict[str, Any]:
    normalized = scope.get("normalized_input")
    request = (
        normalized.get("context_request") if isinstance(normalized, dict) else None
    )
    if not isinstance(request, dict):
        raise VerificationFailed("context_request_missing")
    return request


def _context_range(value: Any) -> dict[str, Any]:
    result = _run_owner(
        "../scripts/context_artifacts.py",
        {"operation": "normalize_range", "range": value},
    )
    if result.get("status") != "ok" or not isinstance(result.get("range"), dict):
        raise VerificationFailed("context_range_invalid")
    return result["range"]


def _verify_candidates(script: str) -> Callable[[dict[str, Any]], dict[str, Any]]:
    """test-item-analysis / test-condition-analysis candidate artifacts.

    Evidence: canonical ``stored_content``, a hash-matching current-file readback,
    and ``current_source_refs``. Provider revisions and save approvals are not
    part of the ordinary file contract.
    """

    def verify(scope: dict[str, Any]) -> dict[str, Any]:
        evidence = _evidence(scope)
        if set(evidence) != {
            "stored_content",
            "readback",
            "current_source_refs",
        }:
            raise VerificationFailed("owner_verification_schema_invalid")
        artifact, stored_sha = _canonical_stored_json(
            evidence["stored_content"], "stored_content"
        )
        readback_claim = evidence["readback"]
        if (
            not isinstance(artifact, dict)
            or artifact.get("artifact_ref") != (scope["target"])
        ):
            raise VerificationFailed("artifact_ref_differs_from_scope_target")
        if (
            not isinstance(readback_claim, dict)
            or set(readback_claim) != {"owner", "scope", "artifact_ref", "content_hash"}
            or readback_claim.get("owner") != script.split("/")[0]
            or readback_claim.get("scope") != artifact.get("scope")
            or readback_claim.get("artifact_ref") != artifact.get("artifact_ref")
            or readback_claim.get("content_hash") != stored_sha
        ):
            raise VerificationFailed("stored_artifact_readback_not_verified")
        structure = _run_owner(script, {"operation": "validate", "artifact": artifact})
        if structure.get("valid") is not True:
            raise VerificationFailed("stored_artifact_readback_not_verified")
        impact = _run_owner(
            script,
            {
                "operation": "impact",
                "artifact": artifact,
                "current_source_refs": evidence["current_source_refs"],
            },
        )
        if impact.get("valid") is not True or impact.get("status") != "current":
            raise VerificationFailed("source_not_current")
        return {
            "artifact_ref": artifact["artifact_ref"],
            "artifact_revision": artifact.get("content_fingerprint"),
            "content_hash": stored_sha,
            "candidate_fingerprint": artifact.get("content_fingerprint"),
        }

    return verify


def _verify_selection(scope: dict[str, Any]) -> dict[str, Any]:
    """e2e-test-selection: validate the stored selection and current source refs.

    Evidence: ``stored_content`` (the exact stored text), a current-file readback
    identity (owner and artifact ref) plus its matching content hash, and
    ``current_source_revisions`` (``ref -> revision``, supplied by the caller).
    The saved ``currentness`` self-declaration is never trusted: a saved source
    whose supplied revision differs or is absent (unknown) leaves the scope
    unverified. Only the saved source refs are compared, so a change to an
    unrelated source does not invalidate the selection.

    Limits: the current revisions and file readback are supplied by the caller;
    this verifier does not access the filesystem or establish which root was
    selected. The returned artifact revision is the selection's own logical
    revision, not a provider revision. A fixture success is not a verified
    operational filesystem readback.
    """
    evidence = _evidence(scope)
    if set(evidence) != {"stored_content", "readback", "current_source_revisions"}:
        raise VerificationFailed("owner_verification_schema_invalid")
    selection, digest = _stored_json(evidence["stored_content"], "stored_content")
    readback = evidence["readback"]
    if (
        not isinstance(selection, dict)
        or not isinstance(readback, dict)
        or set(readback) != {"owner", "artifact_ref", "content_hash"}
    ):
        raise VerificationFailed("owner_verification_schema_invalid")
    if selection.get("selection_ref") != scope["target"]:
        raise VerificationFailed("artifact_ref_differs_from_scope_target")
    if (
        readback["owner"] != "e2e-test-selection"
        or readback["artifact_ref"] != selection["selection_ref"]
        or readback["content_hash"] != digest
    ):
        raise VerificationFailed("stored_artifact_readback_not_verified")
    envelope = _run_owner(
        "e2e-test-selection/scripts/selection_contract.py", {"input": selection}
    )
    if envelope.get("runtime_status") != "ok" or envelope.get("result_status") != (
        "ready"
    ):
        raise VerificationFailed("selection_not_ready")
    source = _run_owner(
        "e2e-test-selection/scripts/selection_contract.py",
        {
            "operation": "impact",
            "input": selection,
            "current_source_revisions": evidence["current_source_revisions"],
        },
    )
    if source.get("runtime_status") != "ok":
        raise VerificationFailed("owner_verification_schema_invalid")
    if source.get("result_status") == "unknown":
        raise VerificationFailed("source_revision_unknown")
    if source.get("result_status") != "current":
        raise VerificationFailed("source_not_current")
    return {
        "artifact_ref": selection["selection_ref"],
        "artifact_revision": selection["revision"],
        "content_hash": digest,
    }


def _verify_report(scope: dict[str, Any]) -> dict[str, Any]:
    """test-reporting: recompute the snapshot from its inputs and compare.

    Evidence: ``build_input_content`` and ``stored_snapshot_content`` (exact texts)
    and ``current`` (plan and source revisions now). The stored snapshot must
    equal the recomputed one, be complete and be current.
    """
    evidence = _evidence(scope)
    if set(evidence) != {"build_input_content", "stored_snapshot_content", "current"}:
        raise VerificationFailed("owner_verification_schema_invalid")
    build_input, _ = _stored_json(evidence["build_input_content"], "build_input")
    stored, stored_sha = _stored_json(
        evidence["stored_snapshot_content"], "stored_snapshot"
    )
    if not isinstance(stored, dict) or stored.get("snapshot_ref") != scope["target"]:
        raise VerificationFailed("artifact_ref_differs_from_scope_target")
    script = "test-reporting/scripts/reporting_runtime.py"
    recomputed = _run_owner(script, build_input, ("build-snapshot",))
    if recomputed != stored:
        raise VerificationFailed("stored_snapshot_differs_from_recomputed")
    if (recomputed.get("overall") or {}).get("complete") is not True:
        raise VerificationFailed("snapshot_not_complete")
    currentness = _run_owner(
        script,
        {"snapshot": stored, "current": evidence["current"]},
        ("check-currentness",),
    )
    if currentness.get("status") != "current":
        raise VerificationFailed("snapshot_not_current")
    return {
        "artifact_ref": stored["snapshot_ref"],
        "artifact_revision": stored.get("plan_revision"),
        "content_hash": stored_sha,
    }


APPROVAL_AUTHENTICITY = "not_established_by_this_validator"
APPROVAL_CODE_PREFIXES = ("approval", "status_approval", "upstream_not_approved")
STORED_OWNER_KEYS = frozenset({"stored_content", "readback", "current_source_refs"})
RA_SCRIPT = "test-requirements-analysis/scripts/qa_requirement_runtime.py"
TA_SCRIPT = "test-architecture-design/scripts/architecture_runtime.py"
TM_SCRIPT = "test-management/scripts/management_runtime.py"


def _canonical_stored_json(value: Any, name: str) -> tuple[Any, str]:
    """Like ``_stored_json``, but the stored text must already be canonical JSON.

    The owner validators hash canonical JSON bytes (sorted keys, compact separators,
    UTF-8). A text in any other form can never match that hash, so it is refused
    with its own reason rather than reported as a generic readback mismatch.
    """
    parsed, digest = _stored_json(value, name)
    try:
        canonical = json.dumps(
            parsed,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:
        raise VerificationFailed(f"{name}_not_canonical") from exc
    if canonical != value:
        raise VerificationFailed(f"{name}_not_canonical")
    return parsed, digest


def _issue_codes(result: dict[str, Any]) -> set[str]:
    issues = result.get("issues")
    if not isinstance(issues, list):
        return set()
    return {
        issue["code"]
        for issue in issues
        if isinstance(issue, dict) and isinstance(issue.get("code"), str)
    }


def _stored_owner_artifact(
    evidence: dict[str, Any],
    target: str,
    script: str,
    keys: frozenset[str],
) -> tuple[dict[str, Any], str, str, dict[str, Any]]:
    """Shared gate for a canonical saved artifact and its supplied file readback."""
    if set(evidence) != keys:
        raise VerificationFailed("owner_verification_schema_invalid")
    artifact, digest = _canonical_stored_json(
        evidence["stored_content"], "stored_content"
    )
    readback_claim = evidence["readback"]
    if (
        not isinstance(readback_claim, dict)
        or set(readback_claim) != {"owner", "scope", "artifact_ref", "content_hash"}
        or readback_claim.get("owner") != artifact.get("owner")
        or readback_claim.get("scope") != artifact.get("scope")
        or readback_claim.get("artifact_ref") != artifact.get("artifact_ref")
        or readback_claim.get("content_hash") != digest
    ):
        raise VerificationFailed("stored_artifact_readback_not_verified")
    if not isinstance(artifact, dict) or artifact.get("artifact_ref") != target:
        raise VerificationFailed("artifact_ref_differs_from_scope_target")
    structure = _run_owner(script, {"operation": "validate", "artifact": artifact})
    if structure.get("valid") is not True:
        raise VerificationFailed("owner_verification_schema_invalid")
    owner = script.split("/")[0]
    if readback_claim.get("owner") != owner:
        raise VerificationFailed("stored_artifact_readback_not_verified")
    readback = _run_owner(
        script,
        {
            "operation": "validate_readback",
            "candidate_artifact": artifact,
            "readback": readback_claim,
        },
    )
    if (
        readback.get("valid") is not True
        or readback.get("status") != "readback_matches"
    ):
        raise VerificationFailed("stored_artifact_readback_not_verified")
    semantic_revision = artifact.get("revision")
    if semantic_revision is None:
        semantic_revision = artifact.get("artifact_revision")
    return artifact, digest, semantic_revision, readback


def _current_source_refs(evidence: dict[str, Any]) -> list[Any]:
    refs = evidence["current_source_refs"]
    if not isinstance(refs, list):
        raise VerificationFailed("owner_verification_schema_invalid")
    if not refs:
        # 取得不能（空）: current revisionが1件も与えられていないため unknown。
        raise VerificationFailed("source_revision_unknown")
    return refs


def _require_current(result: dict[str, Any]) -> None:
    """Owner ``impact`` must report ``current``; ``unknown`` is reported separately."""
    unknown = result.get("unknown_source_refs") or result.get("unknown_source_ids")
    if result.get("status") == "unknown" or unknown:
        raise VerificationFailed("source_revision_unknown")
    if result.get("valid") is not True:
        raise VerificationFailed("owner_verification_schema_invalid")
    if result.get("status") != "current":
        raise VerificationFailed("source_not_current")


def _require_complete(result: dict[str, Any]) -> None:
    """Owner ``completion_check`` must report ``complete``, independently of impact."""
    if result.get("complete") is True and result.get("status") == "complete":
        return
    codes = _issue_codes(result)
    # test-management reports its unresolved holds (including approval) under "open".
    open_holds = result.get("open")
    if isinstance(open_holds, dict):
        codes |= {code for code in open_holds if isinstance(code, str)}
    if any(code.startswith(APPROVAL_CODE_PREFIXES) for code in codes):
        raise VerificationFailed("approval_not_satisfied")
    raise VerificationFailed("completion_not_met")


def _stored_identity(
    artifact: dict[str, Any], digest: str, revision: Any | None, **extra: Any
) -> dict[str, Any]:
    identity = {
        "artifact_ref": artifact["artifact_ref"],
        "content_hash": digest,
        "approval_authenticity": APPROVAL_AUTHENTICITY,
        **extra,
    }
    if revision is not None:
        identity["artifact_revision"] = revision
    return identity


def _verify_context_artifact(kind: str) -> Callable[[dict[str, Any]], dict[str, Any]]:
    """Validate context-owner canonical bytes and caller-supplied provider evidence.

    This verifies consistency of supplied readback evidence. The trusted call site
    must obtain it directly from the selected root/store and protect the handoff.
    A dedicated authentication host is not required for ordinary local saves.
    """

    def verify(scope: dict[str, Any]) -> dict[str, Any]:
        evidence = _evidence(scope)
        if kind == "context-signal-batch":
            required = {
                "stored_content",
                "readback",
                "expected_revision",
                "root_binding",
                "requested_source_ref",
                "requested_source_content_hash",
                "requested_range",
                "observation_condition",
                "current_source",
                "batch_readbacks",
            }
        else:
            required = {
                "stored_content",
                "readback",
                "expected_revision",
                "root_binding",
                "artifact_readbacks",
            }
        if set(evidence) != required:
            raise VerificationFailed("owner_verification_schema_invalid")
        expected_revision = _expected_revision(evidence)
        root_binding = evidence["root_binding"]
        if not isinstance(root_binding, str) or not root_binding.strip():
            raise VerificationFailed("root_binding_required")
        artifact, digest = _canonical_stored_json(
            evidence["stored_content"], "stored_content"
        )
        target = scope["target"]
        if not isinstance(artifact, dict) or artifact.get("artifact_ref") != target:
            raise VerificationFailed("artifact_ref_differs_from_scope_target")
        readback = evidence["readback"]
        if (
            not isinstance(readback, dict)
            or readback.get("kind") != kind
            or readback.get("root_binding") != root_binding
            or readback.get("artifact_ref") != target
            or readback.get("revision") != expected_revision
            or readback.get("sha256") != digest
            or readback.get("content") != evidence["stored_content"]
        ):
            raise VerificationFailed("stored_artifact_readback_not_verified")
        parts = target.split("/")
        if len(parts) != 2 or parts[0] != kind or not parts[1].endswith(".json"):
            raise VerificationFailed("artifact_ref_invalid")
        valid = _run_owner(
            "../scripts/context_artifacts.py",
            {
                "operation": "validate",
                "kind": kind,
                "artifact": artifact,
            },
        )
        if valid.get("status") != "valid" or valid.get("artifact_ref") != target:
            raise VerificationFailed("owner_verification_schema_invalid")
        if kind == "context-signal-batch":
            context_request = _context_request(scope)
            if set(context_request) != {
                "workflow_ref",
                "source_artifact_ref",
                "source_revision",
                "source_content_hash",
                "requested_range",
                "assigned_range",
                "observation_condition",
            }:
                raise VerificationFailed("context_request_invalid")
            source = artifact.get("source", {})
            current = evidence["current_source"]
            if (
                not isinstance(current, dict)
                or set(current) != {"artifact_ref", "source_revision", "content_hash"}
                or current.get("artifact_ref") != evidence["requested_source_ref"]
                or not isinstance(current.get("source_revision"), str)
                or not current.get("source_revision")
                or not isinstance(current.get("content_hash"), str)
                or current.get("content_hash")
                != evidence["requested_source_content_hash"]
                or current.get("artifact_ref") != source.get("artifact_ref")
                or current.get("content_hash") != source.get("source_content_hash")
                or not isinstance(context_request.get("workflow_ref"), str)
                or not context_request.get("workflow_ref", "").strip()
                or context_request.get("source_artifact_ref")
                != evidence["requested_source_ref"]
                or context_request.get("source_revision")
                != current.get("source_revision")
                or context_request.get("source_content_hash")
                != evidence["requested_source_content_hash"]
                or _context_range(context_request.get("requested_range"))
                != _context_range(evidence["requested_range"])
                or context_request.get("observation_condition")
                != evidence["observation_condition"]
            ):
                raise VerificationFailed("source_not_current")
            assigned_range = _context_range(context_request.get("assigned_range"))
            if scope.get("execution_range") != json.dumps(
                assigned_range,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ):
                raise VerificationFailed("execution_range_differs_from_request")
            batch_readbacks = evidence["batch_readbacks"]
            if not isinstance(batch_readbacks, list) or not batch_readbacks:
                raise VerificationFailed("batch_readbacks_required")
            batches: list[dict[str, Any]] = []
            batch_readback_by_ref: dict[str, dict[str, Any]] = {}
            batch_by_ref: dict[str, dict[str, Any]] = {}
            selected_range: dict[str, Any] | None = None
            seen_refs: set[str] = set()
            for batch_readback in batch_readbacks:
                if not isinstance(batch_readback, dict):
                    raise VerificationFailed("batch_readback_invalid")
                stored = batch_readback.get("content")
                try:
                    batch, batch_digest = _canonical_stored_json(
                        stored, "batch_readback_content"
                    )
                except VerificationFailed as exc:
                    raise VerificationFailed("batch_readback_invalid") from exc
                batch_ref = (
                    batch.get("artifact_ref") if isinstance(batch, dict) else None
                )
                if (
                    not isinstance(batch_ref, str)
                    or batch_ref in seen_refs
                    or batch_readback.get("kind") != kind
                    or batch_readback.get("root_binding") != root_binding
                    or batch_readback.get("artifact_ref") != batch_ref
                    or not isinstance(batch_readback.get("revision"), str)
                    or not batch_readback.get("revision")
                    or batch_readback.get("sha256") != batch_digest
                ):
                    raise VerificationFailed("batch_readback_invalid")
                seen_refs.add(batch_ref)
                batch_readback_by_ref[batch_ref] = batch_readback
                batch_by_ref[batch_ref] = batch
                batch_valid = _run_owner(
                    "../scripts/context_artifacts.py",
                    {
                        "operation": "validate",
                        "kind": kind,
                        "artifact": batch,
                    },
                )
                if batch_valid.get("status") != "valid":
                    raise VerificationFailed("batch_readback_invalid")
                batch_source = batch.get("source", {})
                if (
                    batch_source.get("artifact_ref") != evidence["requested_source_ref"]
                    or batch_source.get("source_content_hash")
                    != evidence["requested_source_content_hash"]
                    or batch_source.get("observation_condition")
                    != evidence["observation_condition"]
                ):
                    continue
                batches.append(batch)
                if batch_ref == target:
                    if batch_readback != readback or batch_digest != digest:
                        raise VerificationFailed("selected_batch_readback_mismatch")
                    selected_range = batch_source.get("actual_inspected_range")
            for batch in batches:
                correction = batch.get("correction")
                if correction is None:
                    continue
                for corrected in correction["corrected_batch_targets"]:
                    prior_readback = batch_readback_by_ref.get(
                        corrected["artifact_ref"]
                    )
                    prior_batch = batch_by_ref.get(corrected["artifact_ref"])
                    if (
                        not isinstance(prior_readback, dict)
                        or prior_batch is None
                        or prior_readback.get("revision") != corrected["revision"]
                        or prior_readback.get("sha256") != corrected["content_hash"]
                        or prior_batch.get("batch_identity")
                        != corrected["batch_identity"]
                    ):
                        raise VerificationFailed("correction_target_readback_mismatch")
            if selected_range is None:
                raise VerificationFailed("selected_batch_missing_from_readbacks")
            selected_covers_assigned = _run_owner(
                "../scripts/context_artifacts.py",
                {
                    "operation": "batch_covers",
                    "batch": batch_by_ref[target],
                    "source_ref": evidence["requested_source_ref"],
                    "source_content_hash": evidence["requested_source_content_hash"],
                    "requested_range": assigned_range,
                    "observation_condition": evidence["observation_condition"],
                },
            )
            if selected_covers_assigned.get("covers_request") is not True:
                raise VerificationFailed("batch_does_not_cover_assigned_range")
            coverage = _run_owner(
                "../scripts/context_artifacts.py",
                {
                    "operation": "batch_union_covers",
                    "batches": batches,
                    "source_ref": evidence["requested_source_ref"],
                    "source_content_hash": evidence["requested_source_content_hash"],
                    "requested_range": evidence["requested_range"],
                    "observation_condition": evidence["observation_condition"],
                },
            )
            if coverage.get("covers_request") is not True:
                raise VerificationFailed("batch_does_not_cover_requested_range")
        else:
            context_request = _context_request(scope)
            if set(context_request) != {
                "workflow_ref",
                "operation_input",
                "requested_scope",
                "target_batch_refs",
            } or (
                context_request.get("workflow_ref") != artifact.get("workflow_ref")
                or context_request.get("operation_input")
                != artifact.get("operation_input")
                or context_request.get("requested_scope")
                != artifact.get("requested_scope")
                or context_request.get("target_batch_refs")
                != artifact.get("triage_plan", {}).get("target_batch_refs")
            ):
                raise VerificationFailed("run_start_request_mismatch")
            if scope.get("execution_range") != "run:" + artifact.get(
                "run_identity", ""
            ):
                raise VerificationFailed("run_identity_differs_from_scope")
            artifact_readbacks = evidence["artifact_readbacks"]
            if not isinstance(artifact_readbacks, list):
                raise VerificationFailed("owner_verification_schema_invalid")
            readbacks = list(artifact_readbacks)
            if not isinstance(readback, dict):
                raise VerificationFailed("run_artifact_readback_missing")
            matching_run_readbacks = [
                item
                for item in readbacks
                if isinstance(item, dict)
                and item.get("artifact_ref") == target
                and item.get("revision") == expected_revision
            ]
            if matching_run_readbacks and matching_run_readbacks != [readback]:
                raise VerificationFailed("run_artifact_readback_mismatch")
            if not matching_run_readbacks:
                readbacks.append(readback)
            normalized = scope.get("normalized_input")
            context_workflow_state = (
                normalized.get("context_workflow_state")
                if isinstance(normalized, dict)
                else None
            )
            if isinstance(context_workflow_state, dict):
                persisted_completion = _run_owner(
                    "qa-workflow/scripts/context_workflow_state.py",
                    {
                        "operation": "verify-synthesis-run-completion",
                        "workflow_state_root": context_workflow_state.get(
                            "workflow_state_root"
                        ),
                        "workflow_ref": context_request["workflow_ref"],
                        "artifact_root": context_workflow_state.get("artifact_root"),
                        "artifact_ref": target,
                        "revision": expected_revision,
                        "content_hash": digest,
                        "operation_input": context_request["operation_input"],
                        "requested_scope": context_request["requested_scope"],
                        "target_batch_refs": context_request["target_batch_refs"],
                        "execution_range": scope["execution_range"],
                        "context_workflow_state": context_workflow_state,
                    },
                )
                if persisted_completion.get("status") == "verified":
                    if (
                        persisted_completion.get("workflow_ref")
                        != context_request["workflow_ref"]
                        or persisted_completion.get("artifact_root_binding")
                        != root_binding
                        or persisted_completion.get("artifact_ref") != target
                        or persisted_completion.get("revision") != expected_revision
                        or persisted_completion.get("content_hash") != digest
                        or persisted_completion.get("completion_verified") is not True
                    ):
                        raise VerificationFailed(
                            "synthesis_run_completion_record_mismatch"
                        )
                    return _stored_identity(artifact, digest, expected_revision)
            completion = _run_owner(
                "../scripts/context_artifacts.py",
                {
                    "operation": "completion_check",
                    "run": artifact,
                    "root_binding": root_binding,
                    "artifact_readbacks": readbacks,
                    "run_readback_revision": expected_revision,
                },
            )
            if (
                completion.get("complete") is not True
                or completion.get("status") != "complete"
            ):
                raise VerificationFailed(
                    str(completion.get("reason", "run_incomplete"))
                )
        return _stored_identity(artifact, digest, expected_revision)

    return verify


def _verify_requirements(scope: dict[str, Any]) -> dict[str, Any]:
    """test-requirements-analysis: stored QA requirement packet (qa_requirement_runtime.py).

    Evidence: ``stored_content``, ``readback`` and ``current_source_refs``. The sources must be current (``impact``) and the packet
    must be complete (``completion_check``, which also covers open QA requirements,
    open items and the approval state of the packet itself).
    """
    evidence = _evidence(scope)
    artifact, digest, revision, _ = _stored_owner_artifact(
        evidence, scope["target"], RA_SCRIPT, STORED_OWNER_KEYS
    )
    refs = _current_source_refs(evidence)
    _require_current(
        _run_owner(
            RA_SCRIPT,
            {"operation": "impact", "artifact": artifact, "current_source_refs": refs},
        )
    )
    _require_complete(
        _run_owner(
            RA_SCRIPT,
            {
                "operation": "completion_check",
                "artifact": artifact,
                "current_source_refs": refs,
            },
        )
    )
    return _stored_identity(artifact, digest, revision)


def _verify_architecture(scope: dict[str, Any]) -> dict[str, Any]:
    """test-architecture-design: stored assignment packet (architecture_runtime.py).

    Evidence adds ``approval_evidence`` (supplied outside the packet). Current
    approvals bind to the approved assignment meaning and its current sources.
    """
    evidence = _evidence(scope)
    keys = STORED_OWNER_KEYS | {"approval_evidence"}
    artifact, digest, _, _ = _stored_owner_artifact(
        evidence, scope["target"], TA_SCRIPT, keys
    )
    refs = _current_source_refs(evidence)
    _require_current(
        _run_owner(
            TA_SCRIPT,
            {"operation": "impact", "artifact": artifact, "current_source_refs": refs},
        )
    )
    approvals = evidence["approval_evidence"]
    if not isinstance(approvals, list):
        raise VerificationFailed("owner_verification_schema_invalid")
    _require_complete(
        _run_owner(
            TA_SCRIPT,
            {
                "operation": "completion_check",
                "artifact": artifact,
                "approval_evidence": approvals,
                "current_source_refs": refs,
            },
        )
    )
    return _stored_identity(
        artifact,
        digest,
        artifact["content_fingerprint"],
    )


def _verify_management(scope: dict[str, Any]) -> dict[str, Any]:
    """test-management: stored plan packet (management_runtime.py).

    Evidence: ``stored_content``, ``readback`` and ``current_source_refs`` (source identity with revision and hash; source ids are
    not accepted). The stored monitoring snapshot must match a recount, the sources
    must be current, and the plan must be complete (acquisition, execution, criteria,
    risks, approval state).
    """
    evidence = _evidence(scope)
    artifact, digest, revision, _ = _stored_owner_artifact(
        evidence, scope["target"], TM_SCRIPT, STORED_OWNER_KEYS
    )
    refs = _current_source_refs(evidence)
    snapshot = _run_owner(
        TM_SCRIPT, {"operation": "build_snapshot", "artifact": artifact}
    )
    if snapshot.get("matches_stored") is False:
        raise VerificationFailed("monitoring_snapshot_mismatch")
    _require_current(
        _run_owner(
            TM_SCRIPT,
            {"operation": "impact", "artifact": artifact, "current_source_refs": refs},
        )
    )
    _require_complete(
        _run_owner(TM_SCRIPT, {"operation": "completion_check", "artifact": artifact})
    )
    return _stored_identity(artifact, digest, revision)


VERIFIERS: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "test-item-analysis": _verify_candidates(
        "test-item-analysis/scripts/item_candidates.py"
    ),
    "test-condition-analysis": _verify_candidates(
        "test-condition-analysis/scripts/condition_candidates.py"
    ),
    "e2e-test-selection": _verify_selection,
    "test-reporting": _verify_report,
    "test-requirements-analysis": _verify_requirements,
    "test-architecture-design": _verify_architecture,
    "test-management": _verify_management,
    "context-signal-audit": _verify_context_artifact("context-signal-batch"),
    "context-rule-synthesis": _verify_context_artifact("context-synthesis-run"),
}
if set(VERIFIERS) != OWNER_VERIFIED_SKILLS:
    # 登録の追加・削除は runtime_contract.OWNER_VERIFIED_SKILLS と同時に行う（単一の正本）。
    raise RuntimeError(
        "owner_verifiers.VERIFIERS と runtime_contract.OWNER_VERIFIED_SKILLS が一致しません"
    )


def verify(skill: str, scope: dict[str, Any]) -> dict[str, Any]:
    """Return ``{"status": "verified", "record": ...}`` or ``{"status": "unverified",
    "reason": ...}``. Never raises for an owner failure."""
    verifier = VERIFIERS.get(skill)
    if verifier is None:
        return {"status": "unverified", "reason": NOT_REGISTERED}
    try:
        identity = verifier(scope)
    except VerificationFailed as exc:
        return {"status": "unverified", "reason": exc.reason}
    except (KeyError, TypeError, ValueError):
        return {"status": "unverified", "reason": "owner_verification_schema_invalid"}
    return {
        "status": "verified",
        "record": {
            "skill": skill,
            "target": scope["target"],
            "execution_range": scope["execution_range"],
            "verified_artifact": identity,
        },
    }
