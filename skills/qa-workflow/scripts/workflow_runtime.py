"""Aggregate deterministic runtime and Machine Entity state for qa-workflow."""

from __future__ import annotations

import json
import subprocess
import sys
import unicodedata
import uuid
from pathlib import Path
from typing import Any

import artifact_graph
import owner_verifiers
from runtime_contract import (
    FULL_DIGEST_RE,
    RUNTIME_V2_SKILL_ROOTS,
    InvalidInput,
    _default_expected_runtime_units,
    _expected_entities,
    canonical_json_text,
    canonicalize,
    ensure_list,
    ensure_nonempty_string,
    entity_identity,
    evaluate_entity_freshness,
    evaluate_materialize_completion,
    evaluate_runtime_unit_freshness,
    evaluate_target_disposition_closure,
    reject_unknown,
    run_cli,
    validate_current_structure_state,
    validate_entity_collection,
    validate_unsupported_item_closures,
)

SKILL = "qa-workflow"
GENERATOR = "workflow_runtime"
GENERATOR_CONTRACT_VERSION = "workflow-runtime-v2"
# 機械検証対象を照合する要求集合（requested_scopes）の検査契約。v1は要求集合を持たない過去契約。
REQUESTED_SCOPE_REQUIREMENTS = frozenset({"required", "excluded_by_approval"})
EXCLUSION_RESUME_CONDITION = "実際のscope変更または担当ownerが確認した正式判断の参照・理由・影響を記録するか、scopeをrequiredに戻す"
SCRIPT_PATH = Path(__file__).resolve()
# RUNTIME_V2_SKILL_ROOTS は runtime_contract.py を正本とする。

_WCAG_STATE_OPERATIONS = {
    "register-wcag-evaluation-plan",
    "read-wcag-evaluation-state",
    "finalize-wcag-report",
}


def _safe_wcag_component(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InvalidInput("WCAG evaluation identity is missing")
    value = unicodedata.normalize("NFC", value.strip())
    if (
        len(value) <= 100
        and all(char.isalnum() or char in "._-" for char in value)
        and value not in {".", ".."}
    ):
        return value
    import hashlib

    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]


def _wcag_evaluation_directory(args: dict[str, Any]) -> Path:
    supplied = args.get("evaluation_directory")
    if supplied is not None:
        if not isinstance(supplied, str) or not supplied.strip():
            raise InvalidInput("evaluation_directory must be a non-empty path")
        return Path(supplied).expanduser()
    initialization = args.get("evaluation_initialization")
    evaluation_ref = args.get("evaluation_ref")
    if isinstance(initialization, dict):
        evaluation_ref = initialization.get("evaluation_ref")
    scope_ref = args.get("product_scope_ref")
    if not isinstance(evaluation_ref, str) or not isinstance(scope_ref, str):
        raise InvalidInput("WCAG evaluation_directory or product scope is required")
    return (
        Path("qa/usability")
        / _safe_wcag_component(scope_ref)
        / _safe_wcag_component(evaluation_ref)
    )


def _wcag_state_operation(
    input_value: dict[str, Any], metadata: dict[str, Any]
) -> dict[str, Any]:
    reject_unknown(input_value, {"operation", "arguments"})
    operation = input_value.get("operation")
    args = input_value.get("arguments")
    if operation not in _WCAG_STATE_OPERATIONS or not isinstance(args, dict):
        raise InvalidInput("qa-workflow WCAG evaluation operation is invalid")
    directory = _wcag_evaluation_directory(args)
    if operation == "register-wcag-evaluation-plan":
        reject_unknown(
            args,
            {
                "evaluation_directory",
                "evaluation_initialization",
                "evaluation_inputs",
                "product_scope_ref",
                "scope_coverage",
                "source_artifacts",
                "canonical_criterion_plan",
            },
        )
        result = artifact_graph.register_wcag_evaluation_plan(
            directory,
            evaluation_initialization=args["evaluation_initialization"],
            evaluation_inputs=args["evaluation_inputs"],
            product_scope_ref=args["product_scope_ref"],
            scope_coverage=args["scope_coverage"],
            source_artifacts=args["source_artifacts"],
            canonical_criterion_plan=args["canonical_criterion_plan"],
        )
    elif operation == "read-wcag-evaluation-state":
        reject_unknown(
            args,
            {
                "evaluation_directory",
                "product_scope_ref",
                "evaluation_ref",
                "evaluation_revision",
            },
        )
        result = artifact_graph.read_wcag_evaluation_state(
            directory,
            args["evaluation_ref"],
            evaluation_revision=args.get("evaluation_revision"),
        )
    else:
        reject_unknown(
            args,
            {
                "evaluation_directory",
                "product_scope_ref",
                "evaluation_ref",
                "evaluation_revision",
                "canonical_criterion_plan",
                "sample_results",
                "report_closure_inputs",
            },
        )
        saved = artifact_graph.read_wcag_evaluation_state(
            directory,
            args["evaluation_ref"],
            evaluation_revision=args["evaluation_revision"],
        )
        if saved.get("status") != "current":
            result = {
                "status": "blocked",
                "reason": saved.get("reason", "wcag_evaluation_unavailable"),
            }
        else:
            plan = saved["canonical_criterion_plan"]
            closure_inputs = args.get("report_closure_inputs")
            if not isinstance(closure_inputs, dict):
                result = {
                    "status": "blocked",
                    "reason": "wcag_em_report_closure_inputs_invalid",
                }
            else:
                try:
                    summary = artifact_graph._wcag_report_result_summary(
                        saved["evaluation"], args["sample_results"]
                    )
                    plan_check = artifact_graph.validate_wcag_plan_against_state(
                        saved["evaluation"], plan
                    )
                except (KeyError, TypeError, ValueError):
                    summary = None
                    plan_check = {"status": "blocked"}
                if summary is None or plan_check.get("status") != "current":
                    result = {
                        "status": "blocked",
                        "reason": "wcag_report_inputs_not_current",
                    }
                else:
                    source_refs = [
                        row["artifact_ref"]
                        for row in saved["evaluation"]["source_artifacts"]
                    ]
                    wcag_scripts = (
                        SCRIPT_PATH.parents[3]
                        / "skills"
                        / "wcag-conformance-evaluation"
                        / "scripts"
                    )
                    runtime_script = wcag_scripts / "wcag_runtime.py"
                    child = _invoke_local_runtime(
                        runtime_script,
                        {
                            "metadata": _runtime_metadata(
                                "wcag-conformance-evaluation",
                                "wcag-em-runtime-v1",
                                input_mode="artifact",
                                reference_refs=source_refs,
                            ),
                            "input": {
                                "operation": "close-report",
                                "arguments": {
                                    **closure_inputs,
                                    "canonical_criterion_plan": plan,
                                    "sample_results": args["sample_results"],
                                },
                            },
                        },
                    )
                    result_payload = (
                        child.get("payload") if isinstance(child, dict) else None
                    )
                    closure_result = (
                        result_payload.get("result")
                        if isinstance(result_payload, dict)
                        else None
                    )
                    if (
                        child is None
                        or child.get("skill") != "wcag-conformance-evaluation"
                    ):
                        result = {
                            "status": "blocked",
                            "reason": "owner_wcag_runtime_execution_failed",
                        }
                    elif (
                        not isinstance(closure_result, dict)
                        or closure_result.get("status") != "complete"
                    ):
                        result = {
                            "status": "blocked",
                            "reason": "wcag_em_report_closure_not_complete",
                            "closure": closure_result,
                        }
                    else:
                        result = artifact_graph.finalize_wcag_report(
                            directory,
                            evaluation_ref=args["evaluation_ref"],
                            evaluation_revision=args["evaluation_revision"],
                            canonical_criterion_plan=plan,
                            sample_results=args["sample_results"],
                            report_closure_inputs=closure_inputs,
                            wcag_runtime_result=child,
                        )
    status = result.get("status")
    result_status = (
        "ready"
        if status in {"registered", "current", "complete"}
        else "blocked"
        if status in {"blocked", "conflict"}
        else "unresolved"
    )
    return {
        "runtime_status": "ok",
        "support_status": "supported" if result_status == "ready" else "partial",
        "result_status": result_status,
        "runtime_required": True,
        "deterministic_generated": True,
        "payload": {"operation": operation, "result": result},
        "issues": []
        if result_status == "ready"
        else [
            {
                "issue_type": "wcag_evaluation_operation_not_closed",
                "blocking": True,
                "operation": operation,
                "reason": result.get("reason", status),
            }
        ],
    }


def _runtime_metadata(
    skill: str,
    generator_contract_version: str,
    *,
    input_mode: str,
    reference_refs: list[str],
    upstream_runtime_units: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return {
        "envelope_version": "1",
        "skill": skill,
        "runtime_contract_version": "runtime-v2",
        "generator_contract_version": generator_contract_version,
        "runtime_unit_key": "artifact:workflow_runtime:all"
        if skill == "qa-workflow"
        else "artifact:wcag_runtime:all",
        "model_key": None,
        "model_type": None,
        "technique_slug": None,
        "selection_source": None,
        "selection_key": None,
        "scope_key": "all",
        "input_mode": input_mode,
        "upstream_entities": [],
        "upstream_runtime_units": upstream_runtime_units or [],
        "static_data_versions": {},
        "authority_refs": [],
        "reference_refs": reference_refs,
    }


def _invoke_local_runtime(
    script_path: Path, request: dict[str, Any]
) -> dict[str, Any] | None:
    try:
        completed = subprocess.run(
            [sys.executable, str(script_path)],
            input=json.dumps(request, ensure_ascii=False),
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
            timeout=60,
        )
        if completed.returncode not in {0, 1}:
            return None
        result = json.loads(completed.stdout)
    except (
        OSError,
        subprocess.SubprocessError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        TypeError,
        ValueError,
    ):
        return None
    return result if isinstance(result, dict) else None


def _scope_rows(value: Any) -> list[dict[str, Any]]:
    rows = ensure_list(value, "workflow_scopes")
    result = []
    seen: set[tuple[str, str, str]] = set()
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise InvalidInput(f"workflow_scopes[{index}]が不正です")
        reject_unknown(
            row,
            {
                "skill",
                "target",
                "execution_range",
                "input_mode",
                "normalized_input",
                "current_structure_state",
            },
        )
        skill = ensure_nonempty_string(row["skill"], f"workflow_scopes[{index}].skill")
        if skill == "qa-workflow":
            raise InvalidInput("workflow scopeへqa-workflow自身を含められません")
        if row["input_mode"] not in {"artifact", "direct"} or not isinstance(
            row["normalized_input"], dict
        ):
            raise InvalidInput("workflow scope inputが不正です")
        for field in ("target", "execution_range"):
            if row[field] is not None and (
                not isinstance(row[field], str) or not row[field].strip()
            ):
                raise InvalidInput(f"workflow scope {field}が不正です")
        if row["current_structure_state"] is not None and not isinstance(
            row["current_structure_state"], dict
        ):
            raise InvalidInput("workflow scope current_structure_stateが不正です")
        if (
            skill not in RUNTIME_V2_SKILL_ROOTS
            and row["current_structure_state"] is not None
        ):
            # runtime-v2 rootを持たないSkillの状態は持たない。owner verifierの完了scopeは
            # current_structure_state=nullに限り、非nullは偽造・誤投入として完了判定で拒否する。
            raise InvalidInput(
                "runtime-v2 rootを持たないSkillのcurrent_structure_stateはnullでなければなりません"
            )
        identity = (skill, str(row["target"]), str(row["execution_range"]))
        if identity in seen:
            raise InvalidInput("workflow scopeが重複しています")
        seen.add(identity)
        result.append(canonicalize(row))
    return result


def _scope_identity(row: dict[str, Any]) -> tuple[str, str, str]:
    return (row["skill"], str(row["target"]), str(row["execution_range"]))


def _verify_context_synthesis_workflow_state(
    scopes: list[dict[str, Any]],
    workflow_ref: str,
    unverified_scopes: list[dict[str, Any]],
    requested_scopes: list[dict[str, Any]],
    verified_owner_scopes: list[dict[str, Any]],
    context_workflow_state_root: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Gate final completion on the persisted A/B request set and runtime scopes."""
    return _verify_context_workflow_completion(
        scopes,
        workflow_ref,
        unverified_scopes,
        requested_scopes,
        verified_owner_scopes,
        context_workflow_state_root,
    )


def _verify_context_workflow_completion(
    scopes: list[dict[str, Any]],
    workflow_ref: str,
    unverified_scopes: list[dict[str, Any]],
    requested_scopes: list[dict[str, Any]],
    verified_owner_scopes: list[dict[str, Any]],
    context_workflow_state_root: str | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    context_scopes = [
        scope
        for scope in scopes
        if scope.get("skill") in {"context-signal-audit", "context-rule-synthesis"}
    ]
    context_requests = [
        row
        for row in requested_scopes
        if row.get("skill") in {"context-signal-audit", "context-rule-synthesis"}
        and row.get("requirement") == "required"
    ]
    has_persisted_context_state_input = any(
        isinstance(scope.get("normalized_input"), dict)
        and isinstance(scope["normalized_input"].get("context_workflow_state"), dict)
        for scope in context_scopes
    )
    if (
        not context_requests
        and not has_persisted_context_state_input
        and context_workflow_state_root is None
    ):
        # Standalone/auxiliary owner verification does not require a workflow-state
        # adapter. The aggregate state gate applies when the workflow declared
        # context requests or explicitly supplied the existing state reference.
        return [], []
    if (
        not context_requests
        and not has_persisted_context_state_input
        and context_workflow_state_root is not None
    ):
        try:
            import context_workflow_state
        except ModuleNotFoundError as exc:
            if exc.name not in {"context_workflow_state", "context_artifact_store"}:
                raise
            return (
                [
                    {
                        "issue_type": "context_workflow_state_unavailable",
                        "blocking": True,
                        "reason": "context_workflow_state_dependencies_unavailable",
                    }
                ],
                [],
            )
        persisted = context_workflow_state.handle(
            {
                "operation": "read-context-requests",
                "workflow_state_root": context_workflow_state_root,
                "workflow_ref": workflow_ref,
            }
        )
        if persisted.get("status") != "current":
            return (
                [
                    {
                        "issue_type": "context_workflow_state_unavailable",
                        "blocking": True,
                        "reason": persisted.get("reason", "workflow_state_unavailable"),
                    }
                ],
                [],
            )
        persisted_requests = persisted.get("context_requests")
        if not isinstance(persisted_requests, list):
            return (
                [
                    {
                        "issue_type": "context_workflow_state_unavailable",
                        "blocking": True,
                        "reason": "context_start_requests_invalid",
                    }
                ],
                [],
            )
        if persisted_requests:
            return (
                [
                    {
                        "issue_type": "context_required_scopes_missing_from_runtime",
                        "blocking": True,
                        "requested_scopes": persisted_requests,
                    }
                ],
                [],
            )
        return [], []
    if not context_scopes:
        if context_requests:
            return (
                [
                    {
                        "issue_type": "context_required_scopes_missing_from_runtime",
                        "blocking": True,
                        "requested_scopes": context_requests,
                    }
                ],
                [],
            )
        return [], []

    issues: list[dict[str, Any]] = []
    roots: set[tuple[str, str]] = set()
    readbacks: dict[tuple[str, str], dict[str, Any]] = {}
    required_context_scope_ids = {_scope_identity(row) for row in context_requests}
    state_bound_context_scopes: list[dict[str, Any]] = []
    for scope in context_scopes:
        scope_identity = _scope_identity(scope)
        normalized = scope.get("normalized_input")
        state_request = (
            normalized.get("context_workflow_state")
            if isinstance(normalized, dict)
            else None
        )
        if not isinstance(state_request, dict):
            if scope_identity not in required_context_scope_ids:
                continue
            issues.append(
                {
                    "issue_type": "context_workflow_state_request_missing",
                    "blocking": True,
                    "skill": scope.get("skill"),
                    "target": scope.get("target"),
                }
            )
            continue
        state_bound_context_scopes.append(scope)
        artifact_root = state_request.get("artifact_root")
        workflow_state_root = state_request.get("workflow_state_root")
        if not all(
            isinstance(value, str) and value.strip()
            for value in (artifact_root, workflow_state_root)
        ):
            issues.append(
                {
                    "issue_type": "context_workflow_state_request_invalid",
                    "blocking": True,
                    "skill": scope.get("skill"),
                    "target": scope.get("target"),
                }
            )
            continue
        roots.add((artifact_root, workflow_state_root))
        evidence = normalized.get("owner_verification")
        if not isinstance(evidence, dict):
            continue
        keys = (
            ("batch_readbacks",)
            if scope.get("skill") == "context-signal-audit"
            else ("artifact_readbacks",)
        )
        values: list[Any] = []
        for key in keys:
            rows = evidence.get(key)
            if isinstance(rows, list):
                values.extend(rows)
        if isinstance(evidence.get("readback"), dict):
            values.append(evidence["readback"])
        for readback in values:
            if not isinstance(readback, dict):
                issues.append(
                    {
                        "issue_type": "context_workflow_artifact_readback_invalid",
                        "blocking": True,
                        "target": scope.get("target"),
                    }
                )
                continue
            ref = readback.get("artifact_ref")
            revision = readback.get("revision")
            if not isinstance(ref, str) or not isinstance(revision, str):
                issues.append(
                    {
                        "issue_type": "context_workflow_artifact_readback_invalid",
                        "blocking": True,
                        "target": scope.get("target"),
                    }
                )
                continue
            key = (ref, revision)
            previous = readbacks.get(key)
            if previous is not None and previous != readback:
                issues.append(
                    {
                        "issue_type": "context_workflow_artifact_readback_conflict",
                        "blocking": True,
                        "target": ref,
                        "revision": revision,
                    }
                )
                continue
            readbacks[key] = readback

    if context_requests and not state_bound_context_scopes:
        issues.append(
            {
                "issue_type": "context_required_scopes_missing_from_runtime",
                "blocking": True,
                "requested_scopes": context_requests,
            }
        )
    if len(roots) > 1:
        issues.append(
            {
                "issue_type": "context_workflow_root_mismatch",
                "blocking": True,
            }
        )
    if context_workflow_state_root is not None and any(
        state_root != context_workflow_state_root for _, state_root in roots
    ):
        issues.append(
            {
                "issue_type": "context_workflow_state_root_mismatch",
                "blocking": True,
            }
        )
    if issues:
        return issues, []
    artifact_root, workflow_state_root = next(iter(roots))
    try:
        import context_workflow_state
    except ModuleNotFoundError as exc:
        if exc.name not in {
            "context_workflow_state",
            "context_artifact_store",
            "context_artifacts",
        }:
            raise
        return (
            [
                {
                    "issue_type": "context_workflow_state_unavailable",
                    "blocking": True,
                    "reason": "context_workflow_state_dependencies_unavailable",
                    "target": scope.get("target"),
                }
                for scope in state_bound_context_scopes
            ],
            [],
        )
    result = context_workflow_state.handle(
        {
            "operation": "completion-check-workflow",
            "workflow_state_root": workflow_state_root,
            "workflow_ref": workflow_ref,
            "artifact_root": artifact_root,
            "requested_scopes": requested_scopes,
            "context_scopes": state_bound_context_scopes,
            "verified_owner_scopes": verified_owner_scopes,
            "artifact_readbacks": list(readbacks.values()),
        }
    )
    if result.get("complete") is not True or result.get("status") != "complete":
        return (
            [
                {
                    "issue_type": "context_workflow_completion_failed",
                    "blocking": True,
                    "reason": result.get("reason", "context_workflow_incomplete"),
                    "request_scope": result.get("request_scope"),
                    "artifact_ref": result.get("artifact_ref"),
                    "missing_request_scopes": result.get("missing_request_scopes", []),
                    "missing_final_scopes": result.get("missing_final_scopes", []),
                    "unrequested_mapped_scopes": result.get(
                        "unrequested_mapped_scopes", []
                    ),
                }
            ],
            [],
        )
    return [], [
        {
            "workflow_ref": workflow_ref,
            "verified_request_count": len(result["checked_requests"]),
            "verified_scope_count": len(result["mapped_scopes"]),
        }
    ]


# scope change ref / reason / impactのplaceholder判定にも使う。
# 判定はNFKC・空白正規化・casefold後に行う。承認placeholderの語彙は
# test-architecture-design の APPROVAL_PLACEHOLDERS と揃え、承認状態の語は参照ではないとして加える。
_APPROVAL_REF_PLACEHOLDERS = frozenset(
    {
        "unknown",
        "n/a",
        "na",
        "none",
        "null",
        "nil",
        "tbd",
        "tba",
        "todo",
        "dummy",
        "pending",
        "placeholder",
        "未取得",
        "未設定",
        "未確認",
        "未確定",
        "未定",
        "不明",
        "取得不能",
        "未承認",
        "失効",
        "不要",
        "expired",
        "unapproved",
        "not required",
        "not retrieved",
        "承認済み",
        "承認済",
        "approved",
    }
)


def _approval_ref_is_concrete(value: Any) -> bool:
    """参照・説明として具体的な文字列か。真正性は判定しない。"""
    if not isinstance(value, str):
        return False
    normalized = " ".join(unicodedata.normalize("NFKC", value).split()).casefold()
    if not normalized or not any(
        unicodedata.category(char)[0] in "LN" for char in normalized
    ):
        return False
    return normalized not in _APPROVAL_REF_PLACEHOLDERS


def _exclusion_confirmed(row: dict[str, Any]) -> bool:
    """明示された要求変更のscope外を確定する。

    このruntimeは利用者本人性や組織認可を検証しない。qa-workflowは、現在の
    要求変更または担当ownerが確認した必要な正式判断だけをこのrecordへ反映し、
    変更参照・理由・影響を保持する。旧approval_refだけの入力は現行判断とみなさない。
    """
    return all(
        _approval_ref_is_concrete(row.get(field))
        for field in ("scope_change_ref", "scope_change_reason", "impact_summary")
    )


def _requested_scope_rows(value: Any) -> list[dict[str, Any]]:
    rows = ensure_list(value, "requested_scopes")
    result = []
    seen: set[tuple[str, str, str]] = set()
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise InvalidInput(f"requested_scopes[{index}]が不正です")
        reject_unknown(
            row,
            {"skill", "target", "execution_range", "requirement"},
            {
                "approval_ref",
                "scope_change_ref",
                "scope_change_reason",
                "impact_summary",
                "original_requirement",
                "original_target",
                "scope_change_action",
            },
        )
        skill = ensure_nonempty_string(row["skill"], f"requested_scopes[{index}].skill")
        if skill == "qa-workflow":
            raise InvalidInput("requested scopeへqa-workflow自身を含められません")
        for field in ("target", "execution_range"):
            if row[field] is not None and (
                not isinstance(row[field], str) or not row[field].strip()
            ):
                raise InvalidInput(f"requested scope {field}が不正です")
        if row["requirement"] not in REQUESTED_SCOPE_REQUIREMENTS:
            raise InvalidInput("requested scope requirementが不正です")
        approval_ref = row.get("approval_ref")
        if approval_ref is not None and not isinstance(approval_ref, str):
            raise InvalidInput("requested scope approval_refが不正です")
        original_requirement = row.get("original_requirement")
        if original_requirement is not None and original_requirement != "required":
            raise InvalidInput("requested scope original_requirementが不正です")
        original_target = row.get("original_target")
        if original_target is not None and (
            not isinstance(original_target, str) or not original_target.strip()
        ):
            raise InvalidInput("requested scope original_targetが不正です")
        change_fields = ("scope_change_ref", "scope_change_reason", "impact_summary")
        for field in change_fields:
            if field in row and not isinstance(row[field], str):
                raise InvalidInput(f"requested scope {field}が不正です")
        has_change = any(field in row for field in change_fields)
        action = row.get("scope_change_action")
        if row["requirement"] == "required":
            if approval_ref is not None:
                raise InvalidInput("required requested scopeはapproval_refを持てません")
            if (
                has_change
                or action is not None
                or original_requirement is not None
                or original_target is not None
                or "original_target" in row
            ):
                if action == "concretized":
                    if (
                        "original_target" not in row
                        or row["target"] is None
                        or original_target == row["target"]
                        or not all(
                            _approval_ref_is_concrete(row.get(field))
                            for field in change_fields
                        )
                        or original_requirement is not None
                    ):
                        raise InvalidInput("required scope target mapping is invalid")
                if (
                    action not in {"added", "reinstated", "concretized"}
                    or not all(
                        _approval_ref_is_concrete(row.get(field))
                        for field in change_fields
                    )
                    or (action == "added" and original_requirement is not None)
                    or (action == "reinstated" and original_requirement != "required")
                    or (action != "concretized" and "original_target" in row)
                ):
                    raise InvalidInput("required scope change record is invalid")
        elif action is not None:
            raise InvalidInput("excluded scope change action is invalid")
        elif "original_target" in row:
            raise InvalidInput("excluded scope cannot carry original_target")
        identity = (skill, str(row["target"]), str(row["execution_range"]))
        if identity in seen:
            raise InvalidInput("requested scopeが重複しています")
        seen.add(identity)
        result.append(canonicalize(row))
    return result


def _started_requested_scope_rows(value: Any) -> list[dict[str, Any]]:
    rows = _requested_scope_rows(value)
    if not rows:
        raise InvalidInput("started_requested_scopes must not be empty")
    for row in rows:
        if row["requirement"] != "required" or any(
            key in row
            for key in (
                "approval_ref",
                "scope_change_ref",
                "scope_change_reason",
                "impact_summary",
                "original_requirement",
                "original_target",
                "scope_change_action",
            )
        ):
            raise InvalidInput(
                "started_requested_scopes must contain the unmodified start requirements"
            )
    return rows


def _scope_transition_issues(
    started_requested: list[dict[str, Any]],
    requested: list[dict[str, Any]],
    *,
    context_state_available: bool,
) -> list[dict[str, Any]]:
    """Match start requirements to final machine scopes, including explicit ref resolution."""
    context_skills = {"context-signal-audit", "context-rule-synthesis"}

    def identity(row: dict[str, Any]) -> tuple[str, str, str]:
        return _scope_identity(row)

    started_by_identity = {
        identity(row): row
        for row in started_requested
        if not (context_state_available and row["skill"] in context_skills)
    }
    final_by_identity = {identity(row): row for row in requested}
    mapped_started: set[tuple[str, str, str]] = set()
    mapped_final: set[tuple[str, str, str]] = set()
    issues: list[dict[str, Any]] = []

    for final_identity, row in final_by_identity.items():
        if row.get("scope_change_action") != "concretized":
            continue
        if context_state_available and row["skill"] in context_skills:
            issues.append(
                {
                    "issue_type": "scope_target_mapping_invalid",
                    "blocking": True,
                    "skill": row["skill"],
                    "target": row["target"],
                    "execution_range": row["execution_range"],
                    "resume": "Context A/Bは既存context stateの開始要求mappingで対象refを具体化する",
                }
            )
            continue
        original_identity = (
            row["skill"],
            str(row["original_target"]),
            str(row["execution_range"]),
        )
        if (
            original_identity not in started_by_identity
            or original_identity in mapped_started
            or final_identity in started_by_identity
        ):
            issues.append(
                {
                    "issue_type": "scope_target_mapping_invalid",
                    "blocking": True,
                    "skill": row["skill"],
                    "target": row["target"],
                    "execution_range": row["execution_range"],
                    "resume": "元要求targetと実artifact refを一意に結ぶ変更根拠を記録する",
                }
            )
            continue
        mapped_started.add(original_identity)
        mapped_final.add(final_identity)

    for start_identity, row in started_by_identity.items():
        if start_identity in final_by_identity or start_identity in mapped_started:
            continue
        issues.append(
            {
                "issue_type": "started_scope_removed",
                "blocking": True,
                "skill": row["skill"],
                "target": row["target"],
                "execution_range": row["execution_range"],
                "resume": "元要求を維持し、正当な除外記録を追加するかscopeをrequiredへ戻す",
            }
        )

    for final_identity, row in final_by_identity.items():
        if (
            final_identity in started_by_identity
            or final_identity in mapped_final
            or (context_state_available and row["skill"] in context_skills)
            or row["requirement"] != "required"
            or row.get("scope_change_action") in {"added", "reinstated"}
        ):
            continue
        issues.append(
            {
                "issue_type": "scope_change_missing",
                "blocking": True,
                "skill": row["skill"],
                "target": row["target"],
                "execution_range": row["execution_range"],
                "resume": "追加または具体化したscopeの変更参照・理由・影響を記録して再実行する",
            }
        )
    return issues


def _runtime_rows(value: Any, name: str) -> list[dict[str, Any]]:
    rows = ensure_list(value, name)
    result = []
    seen: set[tuple[str, str]] = set()
    required = {
        "skill",
        "runtime_unit_key",
        "model_key",
        "support_status",
        "result_status",
        "runtime_status",
        "runtime_required",
        "deterministic_generated",
        "generation_fingerprint",
        "result_fingerprint",
        "upstream_entity_fingerprints",
        "upstream_runtime_units",
        "unsupported_items",
        "freshness_status",
        "model_completion",
        "target_mappings",
        "target_dispositions",
    }
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise InvalidInput(f"{name}[{index}]が不正です")
        if not required.issubset(row):
            raise InvalidInput(f"{name}[{index}]のruntime rowが不足しています")
        skill = ensure_nonempty_string(row["skill"], f"{name}[{index}].skill")
        unit = ensure_nonempty_string(
            row["runtime_unit_key"], f"{name}[{index}].runtime_unit_key"
        )
        identity = (skill, unit)
        if identity[0] == SKILL or identity in seen:
            raise InvalidInput(f"{name}のruntime identityが重複または不正です")
        seen.add(identity)
        if row["model_key"] is not None and (
            not isinstance(row["model_key"], str) or not unit.startswith("model:")
        ):
            raise InvalidInput(f"{name}[{index}]のmodel identityが不正です")
        if unit.startswith("model:") and row["model_key"] != unit.split(":", 1)[1]:
            raise InvalidInput(f"{name}[{index}]のmodel_keyが不一致です")
        if not unit.startswith("model:") and row["model_key"] is not None:
            raise InvalidInput(
                f"{name}[{index}]のartifact model_keyはnullである必要があります"
            )
        if not FULL_DIGEST_RE.fullmatch(str(row["generation_fingerprint"])):
            raise InvalidInput(f"{name}[{index}]のgeneration_fingerprintが不正です")
        if not FULL_DIGEST_RE.fullmatch(str(row["result_fingerprint"])):
            raise InvalidInput(f"{name}[{index}]のresult_fingerprintが不正です")
        if row["freshness_status"] not in {"current", "stale"}:
            raise InvalidInput("freshness_statusが不正です")
        if (
            row["result_status"] not in {"ready", "unresolved", "blocked"}
            or row["support_status"]
            not in {"supported", "partial", "unsupported", "unknown"}
            or row["runtime_status"]
            not in {
                "ok",
                "invalid_input",
                "unsupported",
                "limit_exceeded",
                "internal_error",
                "not_run",
            }
        ):
            raise InvalidInput("runtime row statusが不正です")
        if not isinstance(row["runtime_required"], bool) or not isinstance(
            row["deterministic_generated"], bool
        ):
            raise InvalidInput("runtime row booleanが不正です")
        for field in (
            "upstream_entity_fingerprints",
            "upstream_runtime_units",
            "unsupported_items",
            "model_completion",
            "target_mappings",
            "target_dispositions",
        ):
            if not isinstance(row[field], list):
                raise InvalidInput(
                    f"{name}[{index}].{field}はarrayである必要があります"
                )
        if not unit.startswith("artifact:materialize_coverage:") and any(
            row[field]
            for field in ("model_completion", "target_mappings", "target_dispositions")
        ):
            raise InvalidInput(
                "materialize以外のruntime unitはcoverage projectionを持てません"
            )
        result.append(canonicalize(row))
    return result


def _current_runtime_rows(value: Any) -> list[dict[str, Any]]:
    rows = ensure_list(value, "current_runtime_units")
    projected: list[dict[str, Any]] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or not {
            "skill",
            "runtime_unit_key",
            "generation_fingerprint",
        }.issubset(row):
            raise InvalidInput(f"current_runtime_units[{index}]のidentityが不正です")
        normalized = dict(row)
        normalized.setdefault(
            "model_key",
            normalized["runtime_unit_key"].split(":", 1)[1]
            if str(normalized["runtime_unit_key"]).startswith("model:")
            else None,
        )
        normalized.setdefault("support_status", "supported")
        normalized.setdefault("result_status", "ready")
        normalized.setdefault("runtime_status", "ok")
        normalized.setdefault("runtime_required", True)
        normalized.setdefault("deterministic_generated", True)
        normalized.setdefault("upstream_entity_fingerprints", [])
        normalized.setdefault("upstream_runtime_units", [])
        normalized.setdefault("unsupported_items", [])
        normalized.setdefault("freshness_status", "current")
        normalized.setdefault("model_completion", [])
        normalized.setdefault("target_mappings", [])
        normalized.setdefault("target_dispositions", [])
        projected.append(normalized)
    return _runtime_rows(projected, "current_runtime_units")


def _entity_rows(value: Any) -> list[dict[str, Any]]:
    rows = ensure_list(value, "current_entities")
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("skill"), str):
            raise InvalidInput("current_entities rowが不正です")
        grouped.setdefault(row["skill"], []).append(row)
    result = []
    for skill, skill_rows in grouped.items():
        result.extend(validate_entity_collection(skill_rows, expected_skill=skill))
    return sorted(
        result,
        key=lambda row: entity_identity(
            row["skill"], row["entity_type"], row["entity_ref"]
        ),
    )


def _build(input_value: dict[str, Any], metadata: dict[str, Any]) -> dict[str, Any]:
    reject_unknown(
        input_value,
        {
            "workflow_ref",
            "workflow_scopes",
            "runtime_units",
            "current_entities",
            "current_runtime_units",
            "unsupported_item_closures",
        },
        {
            "context_workflow_state_root",
            "requested_scopes",
            "started_requested_scopes",
        },
    )
    workflow_ref = ensure_nonempty_string(input_value["workflow_ref"], "workflow_ref")
    context_workflow_state_root = input_value.get("context_workflow_state_root")
    if context_workflow_state_root is not None:
        context_workflow_state_root = ensure_nonempty_string(
            context_workflow_state_root, "context_workflow_state_root"
        )
    try:
        parsed_workflow_ref = uuid.UUID(workflow_ref)
    except (AttributeError, ValueError) as exc:
        raise InvalidInput("workflow_ref must be a canonical UUID") from exc
    if str(parsed_workflow_ref) != workflow_ref:
        raise InvalidInput("workflow_ref must be a canonical UUID")
    all_scopes = _scope_rows(input_value["workflow_scopes"])
    # requested_scopesは、この機械runtimeに検証を要求するscopeの集合である。
    # Skill名だけでは機械検証の要否を決めない。同じSkillでも通常の相談・分析は
    # 担当Skillの完了条件で判断し、機械成果物を要求したscopeだけをここへ渡す。
    raw_requested = input_value.get("requested_scopes")
    all_requested = (
        _requested_scope_rows(raw_requested) if raw_requested is not None else []
    )
    requested = all_requested
    scope_set_declared = raw_requested is not None and bool(requested)
    raw_started = input_value.get("started_requested_scopes")
    started_requested = (
        _started_requested_scope_rows(raw_started) if raw_started is not None else []
    )
    approval_issues: list[dict[str, Any]] = []
    required_rows: list[dict[str, Any]] = []
    excluded_rows: list[dict[str, Any]] = []
    unverified_exclusions: list[dict[str, Any]] = []
    for row in requested:
        if row["requirement"] == "excluded_by_approval":
            # 実際の要求変更・owner判断の参照、理由、影響が記録された場合に限り除外する。
            # legacy approval_refだけでは、現在のscope変更を確認したことにしない。
            if _exclusion_confirmed(row):
                excluded_rows.append(row)
                continue
            if any(
                key in row
                for key in ("scope_change_ref", "scope_change_reason", "impact_summary")
            ):
                reason = "scope_change_incomplete"
            else:
                reason = (
                    "approval_unverifiable"
                    if _approval_ref_is_concrete(row.get("approval_ref"))
                    else "scope_change_missing"
                )
            unverified_exclusions.append(
                {
                    "skill": row["skill"],
                    "target": row["target"],
                    "execution_range": row["execution_range"],
                    "reason": reason,
                }
            )
            approval_issues.append(
                {
                    "issue_type": reason,
                    "blocking": True,
                    "skill": row["skill"],
                    "target": row["target"],
                    "execution_range": row["execution_range"],
                    "resume": EXCLUSION_RESUME_CONDITION,
                }
            )
        required_rows.append(row)
    excluded_identities = {_scope_identity(row) for row in excluded_rows}
    requested_identities = {_scope_identity(row) for row in required_rows}
    # 要求された機械scopeだけを機械検証する。要求外scopeは担当Skillの
    # 意味判断へ返し、generic owner verifierの未登録を理由にworkflowを止めない。
    # 承認済み対象外scopeは機械検証から除く。
    scopes = [
        row
        for row in all_scopes
        if _scope_identity(row) in requested_identities
        and _scope_identity(row) not in excluded_identities
    ]
    # 空の機械runtimeを成功扱いしない。要求scope自体が宣言されていない場合は
    # 呼出し元のrouting誤りとして拒否し、宣言済みscopeが欠けている場合は下で
    # required_scope_missingとして未完了を返す。
    if not required_rows and not started_requested:
        raise InvalidInput(
            "機械検証scopeがないworkflowではworkflow_runtimeをdispatchしません"
        )
    present_identities = {_scope_identity(row) for row in scopes}
    missing_required = [
        {
            "skill": row["skill"],
            "target": row["target"],
            "execution_range": row["execution_range"],
        }
        for row in required_rows
        if _scope_identity(row) not in present_identities
    ]
    context_skills = {"context-signal-audit", "context-rule-synthesis"}
    context_state_available = context_workflow_state_root is not None or any(
        isinstance(scope.get("normalized_input"), dict)
        and isinstance(scope["normalized_input"].get("context_workflow_state"), dict)
        for scope in all_scopes
        if scope.get("skill") in context_skills
    )
    context_state_is_the_only_start_source = bool(required_rows) and all(
        row["skill"] in context_skills for row in required_rows
    )
    start_scope_issues: list[dict[str, Any]] = []
    if not started_requested and not (
        context_state_available and context_state_is_the_only_start_source
    ):
        start_scope_issues.append(
            {
                "issue_type": "start_scope_set_undeclared",
                "blocking": True,
                "resume": "実行前に確定した独立の要求scope集合を既存依頼・計画またはstarted_requested_scopesから復元して再実行する",
            }
        )
    else:
        start_scope_issues = _scope_transition_issues(
            started_requested,
            requested,
            context_state_available=context_state_available,
        )
        for issue in start_scope_issues:
            if issue["issue_type"] != "started_scope_removed":
                continue
            missing = {
                "skill": issue["skill"],
                "target": issue["target"],
                "execution_range": issue["execution_range"],
            }
            if missing not in missing_required:
                missing_required.append(missing)
    missing_required.sort(key=lambda row: canonical_json_text(row))
    unrequested = [
        {
            "skill": row["skill"],
            "target": row["target"],
            "execution_range": row["execution_range"],
        }
        for row in all_scopes
        if _scope_identity(row) not in {_scope_identity(item) for item in all_requested}
    ]
    runtime_rows = _runtime_rows(input_value["runtime_units"], "runtime_units")
    current_runtime_rows = _current_runtime_rows(input_value["current_runtime_units"])
    entities = _entity_rows(input_value["current_entities"])
    closures, closure_issues = validate_unsupported_item_closures(
        input_value["unsupported_item_closures"],
        current_runtime_rows,
        entities,
        normalized=[
            scope["normalized_input"]
            for scope in scopes
            if scope["skill"] in RUNTIME_V2_SKILL_ROOTS
        ],
    )

    expected_units: list[dict[str, Any]] = []
    expected_entities: list[dict[str, str]] = []
    unverified_scopes: list[dict[str, Any]] = []
    verified_owner_scopes: list[dict[str, Any]] = []
    for scope in scopes:
        scope_skill = scope["skill"]
        if scope_skill not in RUNTIME_V2_SKILL_ROOTS:
            # runtime-v2 rootを持たないSkillは、ownerの本番CLIが保存済み成果物を
            # 検証できた場合だけ完了対象にする。登録の有無・失敗は未検証のまま残す。
            outcome = owner_verifiers.verify(scope_skill, scope)
            if outcome["status"] == "verified":
                verified_owner_scopes.append(outcome["record"])
                continue
            unverified_scopes.append(
                {
                    "skill": scope_skill,
                    "target": scope["target"],
                    "execution_range": scope["execution_range"],
                    "reason": outcome["reason"],
                }
            )
            continue
        normalized = scope["normalized_input"]
        validate_current_structure_state(
            scope_skill,
            normalized,
            scope["current_structure_state"],
            current_entities=entities,
            current_runtime_units=current_runtime_rows,
        )
        expected_units.extend(
            _default_expected_runtime_units(
                scope_skill,
                normalized,
                "",
                current_structure_state=scope["current_structure_state"],
                current_runtime_units=current_runtime_rows,
            )
        )
        expected_entities.extend(
            _expected_entities(
                scope_skill,
                normalized,
                current_structure_state=scope["current_structure_state"],
                require_carry_forward_projection=True,
            )
        )
    context_completion_issues, context_workflow_completions = (
        _verify_context_synthesis_workflow_state(
            # Context A/Bの独立開始要求は、最終machine要求から外れたscope行にも
            # workflow-state参照が残る場合がある。開始要求の照合元を失わないよう、
            # 完了検査には最終machine集合ではなく入力scope全体を渡す。
            all_scopes,
            workflow_ref,
            unverified_scopes,
            requested_scopes=requested,
            verified_owner_scopes=verified_owner_scopes,
            context_workflow_state_root=context_workflow_state_root,
        )
    )
    expected_unit_keys = sorted(
        {(row["skill"], row["runtime_unit_key"]) for row in expected_units}
    )
    actual_unit_keys = sorted(
        (row["skill"], row["runtime_unit_key"]) for row in runtime_rows
    )
    missing_units = [
        list(value) for value in sorted(set(expected_unit_keys) - set(actual_unit_keys))
    ]
    extra_units = [
        list(value) for value in sorted(set(actual_unit_keys) - set(expected_unit_keys))
    ]
    fresh_rows, freshness_issues = evaluate_runtime_unit_freshness(
        runtime_rows, current_runtime_rows, entities
    )
    current_generation = {
        (row["skill"], row["runtime_unit_key"]): row.get("generation_fingerprint")
        for row in current_runtime_rows
    }
    for row in fresh_rows:
        key = (row["skill"], row["runtime_unit_key"])
        if current_generation.get(key) != row.get("generation_fingerprint"):
            row["freshness_status"] = "stale"
            freshness_issues.append(
                {
                    "issue_type": "current_runtime_generation_mismatch",
                    "blocking": True,
                    "runtime_unit_key": row["runtime_unit_key"],
                    "skill": row["skill"],
                }
            )
    entity_freshness = evaluate_entity_freshness(
        entities,
        {(row["skill"], row["runtime_unit_key"]): row for row in current_runtime_rows},
    )
    entity_status = {
        (row["skill"], row["entity_type"], row["entity_ref"]): row
        for row in entity_freshness
    }
    for row in fresh_rows:
        for dependency in row["upstream_entity_fingerprints"]:
            entity_key = (
                dependency.get("skill"),
                dependency.get("entity_type"),
                dependency.get("entity_ref"),
            )
            if entity_status.get(entity_key, {}).get("freshness_status") == "stale":
                row["freshness_status"] = "stale"
                freshness_issues.append(
                    {
                        "issue_type": "stale_entity_propagation",
                        "blocking": True,
                        "runtime_unit_key": row["runtime_unit_key"],
                        "skill": row["skill"],
                        "entity": list(entity_key),
                    }
                )
    expected_entity_keys = sorted(
        (row["skill"], row["entity_type"], row["entity_ref"])
        for row in expected_entities
    )
    actual_entity_keys = sorted(
        (row["skill"], row["entity_type"], row["entity_ref"]) for row in entities
    )
    missing_entities = [
        list(value)
        for value in sorted(set(expected_entity_keys) - set(actual_entity_keys))
    ]
    extra_entities = [
        list(value)
        for value in sorted(set(actual_entity_keys) - set(expected_entity_keys))
    ]
    issues = [
        {"issue_type": "owner_verification_failed", "blocking": True, **scope}
        for scope in unverified_scopes
    ]
    issues.extend(context_completion_issues)
    issues.extend(start_scope_issues)
    if missing_units:
        issues.append(
            {
                "issue_type": "missing_runtime_unit",
                "blocking": True,
                "runtime_units": missing_units,
            }
        )
    if extra_units:
        issues.append(
            {
                "issue_type": "extra_runtime_unit",
                "blocking": True,
                "runtime_units": extra_units,
            }
        )
    if missing_entities:
        issues.append(
            {
                "issue_type": "missing_entity",
                "blocking": True,
                "entities": missing_entities,
            }
        )
    if extra_entities:
        issues.append(
            {"issue_type": "extra_entity", "blocking": True, "entities": extra_entities}
        )
    for row in entity_freshness:
        if row["freshness_status"] == "stale":
            issues.append(
                {
                    "issue_type": "stale_entity",
                    "blocking": True,
                    "skill": row["skill"],
                    "entity_type": row["entity_type"],
                    "entity_ref": row["entity_ref"],
                    "stale_reasons": row["stale_reasons"],
                }
            )
    issues.extend(freshness_issues)
    issues.extend(closure_issues)
    issues.extend(evaluate_target_disposition_closure(current_runtime_rows, entities))
    for scope in scopes:
        if scope["skill"] not in RUNTIME_V2_SKILL_ROOTS:
            continue
        issues.extend(
            evaluate_materialize_completion(
                scope["normalized_input"], current_runtime_rows, entities, closures
            )
        )
    if any(row.get("handling") == "ブロック中" for row in closures):
        issues.append({"issue_type": "unsupported_closure_blocked", "blocking": True})
    for row in fresh_rows:
        if (
            row["result_status"] != "ready"
            or row["freshness_status"] != "current"
            or (row["runtime_required"] and not row["deterministic_generated"])
        ):
            issues.append(
                {
                    "issue_type": "runtime_not_complete",
                    "blocking": True,
                    "skill": row["skill"],
                    "runtime_unit_key": row["runtime_unit_key"],
                }
            )
    if not scope_set_declared:
        issues.append(
            {
                "issue_type": "required_scopes_undeclared",
                "blocking": True,
                "resume": "qa-workflowが工程開始時に要求集合requested_scopesを記録し、その集合で再実行する",
            }
        )
    for row in missing_required:
        issues.append({"issue_type": "required_scope_missing", "blocking": True, **row})
    issues.extend(approval_issues)
    issues_by_key = {canonical_json_text(row): row for row in issues}
    issues = [issues_by_key[key] for key in sorted(issues_by_key)]
    can_complete = not issues and bool(scopes) and scope_set_declared
    return {
        "runtime_status": "ok",
        "support_status": "supported",
        "result_status": "ready" if can_complete else "unresolved",
        "runtime_required": True,
        "deterministic_generated": True,
        "payload": {
            "workflow_ref": workflow_ref,
            "scope_set_declared": scope_set_declared,
            "requested_scopes": requested,
            "missing_requested_scopes": missing_required,
            "excluded_scopes": excluded_rows,
            "unverified_exclusions": unverified_exclusions,
            "unrequested_scopes": unrequested,
            "semantic_scopes": [
                {
                    "skill": row["skill"],
                    "target": row["target"],
                    "execution_range": row["execution_range"],
                }
                for row in all_scopes
                if _scope_identity(row) not in requested_identities
                and _scope_identity(row) not in excluded_identities
            ],
            "unverified_scopes": unverified_scopes,
            "verified_owner_scopes": verified_owner_scopes,
            "context_workflow_completions": context_workflow_completions,
            "expected_runtime_units": expected_units,
            "runtime_units": fresh_rows,
            "expected_entities": expected_entities,
            "current_entities": entities,
            "missing_runtime_units": missing_units,
            "extra_runtime_units": extra_units,
            "missing_entities": missing_entities,
            "extra_entities": extra_entities,
            "runtime_freshness": [
                {
                    "skill": row["skill"],
                    "runtime_unit_key": row["runtime_unit_key"],
                    "freshness_status": row["freshness_status"],
                }
                for row in fresh_rows
            ],
            "entity_freshness": entity_freshness,
            "unsupported_item_closures": canonicalize(closures),
            "can_complete": can_complete,
        },
        "issues": issues,
    }


def handler(input_value: dict[str, Any], metadata: dict[str, Any]) -> dict[str, Any]:
    if (
        metadata["model_key"] is not None
        or metadata["runtime_unit_key"] != "artifact:workflow_runtime:all"
        or metadata["scope_key"] != "all"
    ):
        raise InvalidInput("workflow_runtimeのruntime metadataが不正です")
    if (
        isinstance(input_value, dict)
        and input_value.get("operation") in _WCAG_STATE_OPERATIONS
    ):
        return _wcag_state_operation(input_value, metadata)
    return _build(input_value, metadata)


if __name__ == "__main__":
    raise SystemExit(
        run_cli(
            handler,
            skill=SKILL,
            generator=GENERATOR,
            generator_contract_version=GENERATOR_CONTRACT_VERSION,
            generator_path=SCRIPT_PATH,
            aggregate=True,
        )
    )
