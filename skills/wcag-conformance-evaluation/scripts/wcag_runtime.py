"""WCAG-EM production runtime entry point over this Skill's fixed helpers."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from earl_report import EarlError, serialize_assertions  # noqa: E402
from runtime_contract import (  # noqa: E402
    InvalidInput,
    reject_unknown,
    run_cli,
    static_data_fingerprint,
)
from sampling import (  # noqa: E402
    SamplingError,
    compare_samples,
    evaluate_step_4_2_reuse,
    materialize_processes,
    materialize_sample_lineage,
    random_target_count,
    reconcile_sampling_revision,
    sample_identity_registry,
    validate_random_selection,
)
from wcag_criterion_plan import (  # noqa: E402
    CriterionPlanError,
    close_criterion,
    materialize_plan,
    materialize_sample_results,
    validate_materialized_plan,
)
from wcag_em_structure import (  # noqa: E402
    EvaluationStructureError,
    allocate_observation_handoff_ref,
    close_conforming_alternate_version,
    close_report,
    conformance_claim,
    evaluation_statement,
    extend_accessibility_support_baseline,
    initialize_evaluation,
    materialize_additional_requirements,
    materialize_conformance_requirement_results,
    materialize_scope_coverage,
    materialize_variations,
    render_machine_owned_report,
    statement_of_partial_conformance,
    validate_sampling_skip,
)

SKILL = "wcag-conformance-evaluation"
GENERATOR = "wcag_runtime"
GENERATOR_CONTRACT_VERSION = "wcag-em-runtime-v1"
SCRIPT_PATH = Path(__file__).resolve()
ASSETS = SCRIPT_DIR.parent / "assets"
OPERATIONS = {
    "initialize-evaluation",
    "materialize-additional-requirements",
    "materialize-variations",
    "allocate-observation-handoff-ref",
    "close-conforming-alternate-version",
    "materialize-conformance-requirement-results",
    "extend-accessibility-support-baseline",
    "materialize-scope-coverage",
    "materialize-complete-processes",
    "evaluate-step-4-2-reuse",
    "reconcile-sampling-revision",
    "materialize-sample-identities",
    "materialize-sample-lineage",
    "validate-sampling-skip",
    "random-target-count",
    "validate-random-selection",
    "compare-samples",
    "materialize-criterion-plan",
    "close-criterion",
    "materialize-sample-results",
    "close-report",
    "evaluation-statement",
    "conformance-claim",
    "statement-of-partial-conformance",
    "render-machine-owned-report",
    "serialize-earl",
}


def _static_versions() -> dict[str, str]:
    result = {
        f"wcag_requirements_{version.replace('.', '_')}": static_data_fingerprint(
            ASSETS / f"wcag-{version}-requirements.json"
        )
        for version in ("2.0", "2.1", "2.2")
    }
    result["wcag_evaluation_procedures"] = static_data_fingerprint(
        ASSETS / "wcag-evaluation-procedure-catalog.json"
    )
    result["wcag_semantic_contracts"] = static_data_fingerprint(
        ASSETS / "wcag-semantic-contracts.json"
    )
    return result


def _dispatch(operation: str, args: dict[str, Any]) -> Any:
    if operation == "initialize-evaluation":
        return initialize_evaluation(args)
    if operation == "materialize-additional-requirements":
        return materialize_additional_requirements(args["drafts"])
    if operation == "allocate-observation-handoff-ref":
        return allocate_observation_handoff_ref(args.get("existing_handoffs"))
    if operation == "materialize-variations":
        return materialize_variations(args["samples"], args["drafts"])
    if operation == "close-conforming-alternate-version":
        return close_conforming_alternate_version(**args)
    if operation == "materialize-conformance-requirement-results":
        return materialize_conformance_requirement_results(**args)
    if operation == "extend-accessibility-support-baseline":
        return extend_accessibility_support_baseline(**args)
    if operation == "materialize-scope-coverage":
        return materialize_scope_coverage(args["drafts"])
    if operation == "materialize-complete-processes":
        return materialize_processes(**args)
    if operation == "evaluate-step-4-2-reuse":
        return evaluate_step_4_2_reuse(**args)
    if operation == "reconcile-sampling-revision":
        return reconcile_sampling_revision(**args)
    if operation == "materialize-sample-identities":
        return sample_identity_registry(args["drafts"])
    if operation == "materialize-sample-lineage":
        return materialize_sample_lineage(**args)
    if operation == "validate-sampling-skip":
        return validate_sampling_skip(**args)
    if operation == "random-target-count":
        return {"target_count": random_target_count(args["structured_count"])}
    if operation == "validate-random-selection":
        return validate_random_selection(**args)
    if operation == "compare-samples":
        return compare_samples(**args)
    if operation == "materialize-criterion-plan":
        return materialize_plan(**args)
    if operation == "close-criterion":
        return close_criterion(**args)
    if operation == "materialize-sample-results":
        current_refs = args.get("current_criterion_evaluation_refs")
        if (
            not isinstance(current_refs, list)
            or any(not isinstance(ref, str) or not ref.strip() for ref in current_refs)
            or len(current_refs) != len(set(current_refs))
        ):
            raise InvalidInput(
                "current criterion evaluation refs must be a unique JSON ref array"
            )
        normalized = {**args, "current_criterion_evaluation_refs": set(current_refs)}
        try:
            return materialize_sample_results(**normalized)
        except CriterionPlanError as exc:
            raise InvalidInput(str(exc)) from exc
    if operation == "close-report":
        return close_report(**args)
    if operation == "evaluation-statement":
        return evaluation_statement(**args)
    if operation == "conformance-claim":
        return conformance_claim(**args)
    if operation == "statement-of-partial-conformance":
        return statement_of_partial_conformance(**args)
    if operation == "render-machine-owned-report":
        return render_machine_owned_report(args["data"])
    if operation == "serialize-earl":
        return {"earl_jsonld_utf8": serialize_assertions(**args).decode("utf-8")}
    raise InvalidInput("unsupported WCAG runtime operation")


def _stable_fingerprint(value: Any) -> str:
    encoded = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _read_saved_formal_evaluation(args: dict[str, Any]) -> dict[str, Any] | None:
    """Read the current formal JSON artifacts from their evaluation directory."""
    directory_value = args.get("evaluation_directory")
    if not isinstance(directory_value, str) or not directory_value.strip():
        return None
    directory = Path(directory_value).expanduser()
    if not directory.is_absolute():
        directory = Path.cwd() / directory
    directory = Path(os.path.abspath(directory))
    current = directory
    while True:
        if current.is_symlink():
            return None
        if current.parent == current:
            break
        current = current.parent
    names = {
        "evaluation": "evaluation.json",
        "plan": "canonical-plan.json",
        "results": "results.json",
        "runtime": "runtime-result.json",
        "closure": "report-closure.json",
    }
    documents = {}
    try:
        for key, name in names.items():
            path = directory / name
            if path.is_symlink() or not path.is_file():
                return None
            document = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(document, dict):
                return None
            documents[key] = document
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError):
        return None
    return documents


def _evaluation_statement_with_saved_report(
    args: dict[str, Any], metadata: dict[str, Any]
) -> dict[str, Any]:
    ignored = {"evaluation_directory", "evaluation_ref", "evaluation_revision"}
    statement_args = {key: value for key, value in args.items() if key not in ignored}
    statement = evaluation_statement(**statement_args)
    if statement.get("status") != "generated":
        return statement
    saved = _read_saved_formal_evaluation(args)
    supplied_closure = args.get("report_closure")
    formal = args.get("formal_conformance_results")
    if (
        saved is None
        or not isinstance(supplied_closure, dict)
        or not isinstance(formal, dict)
    ):
        return {"status": "blocked", "reason": "current_saved_wcag_report_required"}
    evaluation, plan, results, runtime, closure_doc = (
        saved["evaluation"],
        saved["plan"],
        saved["results"],
        saved["runtime"],
        saved["closure"],
    )
    if not all(
        isinstance(document, dict)
        for document in (evaluation, plan, results, runtime, closure_doc)
    ):
        return {"status": "blocked", "reason": "current_saved_wcag_report_mismatch"}
    closure = closure_doc.get("closure") if isinstance(closure_doc, dict) else None
    result_rows = results.get("results")
    closure_inputs = closure_doc.get("report_closure_inputs")
    try:
        criterion_refs = validate_materialized_plan(plan)
        if not isinstance(result_rows, list) or not isinstance(closure_inputs, dict):
            raise ValueError("saved_report_results_or_closure_inputs_invalid")
        expected_closure = close_report(
            **closure_inputs,
            canonical_criterion_plan=plan,
            sample_results=result_rows,
        )
        result_fields = (
            "sample_result_ref",
            "criterion_evaluation_ref",
            "evaluation_ref",
            "evaluation_revision",
            "sample_ref",
            "variation_ref",
            "process_ref",
            "requirement_ref",
            "result",
            "freshness_status",
        )
        result_summary_rows = [
            {key: row.get(key) for key in result_fields}
            for row in result_rows
            if isinstance(row, dict)
        ]
        if len(result_summary_rows) != len(result_rows):
            raise ValueError("saved_report_result_invalid")
        result_summary_rows.sort(key=lambda row: row["criterion_evaluation_ref"])
        results_fingerprint = _stable_fingerprint(result_summary_rows)
        runtime_result_fingerprint = _stable_fingerprint(runtime)
        canonical_plan_fingerprint = _stable_fingerprint(plan)
        report_fingerprint = _stable_fingerprint(
            {
                "evaluation_ref": evaluation.get("evaluation_ref"),
                "evaluation_revision": evaluation.get("evaluation_revision"),
                "canonical_plan_fingerprint": canonical_plan_fingerprint,
                "results_fingerprint": results_fingerprint,
                "runtime_result_fingerprint": runtime_result_fingerprint,
                "closure": expected_closure,
            }
        )
    except (
        CriterionPlanError,
        EvaluationStructureError,
        KeyError,
        TypeError,
        ValueError,
    ):
        return {"status": "blocked", "reason": "current_saved_wcag_report_mismatch"}
    expected_result_refs = [row["sample_result_ref"] for row in result_summary_rows]
    expected_criterion_refs = [
        row["criterion_evaluation_ref"] for row in result_summary_rows
    ]
    runtime_payload = runtime.get("payload") if isinstance(runtime, dict) else None
    if (
        not isinstance(evaluation, dict)
        or evaluation.get("report_status") != "complete"
        or evaluation.get("record_status") != "plan-finalized"
        or not isinstance(closure, dict)
        or closure.get("status") != "complete"
        or supplied_closure != closure
        or expected_closure != closure
        or evaluation.get("evaluation_ref") != args.get("evaluation_ref")
        or evaluation.get("evaluation_revision") != args.get("evaluation_revision")
        or plan.get("evaluation_ref") != evaluation.get("evaluation_ref")
        or plan.get("evaluation_revision") != evaluation.get("evaluation_revision")
        or plan.get("wcag_version") != evaluation.get("wcag_version")
        or plan.get("level") != evaluation.get("level")
        or evaluation.get("canonical_plan_fingerprint") != canonical_plan_fingerprint
        or results.get("schema_version") != "1"
        or results.get("results_fingerprint") != results_fingerprint
        or closure_doc.get("schema_version") != "1"
        or closure_doc.get("evaluation_ref") != evaluation.get("evaluation_ref")
        or closure_doc.get("evaluation_revision")
        != evaluation.get("evaluation_revision")
        or closure_doc.get("canonical_plan_fingerprint") != canonical_plan_fingerprint
        or closure_doc.get("results_fingerprint") != results_fingerprint
        or closure_doc.get("runtime_result_fingerprint") != runtime_result_fingerprint
        or closure_doc.get("report_fingerprint") != report_fingerprint
        or evaluation.get("report_fingerprint") != report_fingerprint
        or runtime.get("skill") != SKILL
        or runtime.get("runtime_unit_key") != "artifact:wcag_runtime:all"
        or runtime.get("runtime_status") != "ok"
        or runtime.get("result_status") != "ready"
        or not isinstance(runtime_payload, dict)
        or runtime_payload.get("operation") != "close-report"
        or runtime_payload.get("result") != expected_closure
        or results.get("evaluation_ref") != evaluation.get("evaluation_ref")
        or results.get("evaluation_revision") != evaluation.get("evaluation_revision")
        or evaluation.get("wcag_version") != args.get("version")
        or evaluation.get("level") != args.get("level")
        or closure.get("evaluation_ref") != evaluation.get("evaluation_ref")
        or closure.get("evaluation_revision") != evaluation.get("evaluation_revision")
        or closure.get("wcag_version") != evaluation.get("wcag_version")
        or closure.get("level") != evaluation.get("level")
        or closure.get("criterion_evaluation_refs") != criterion_refs
        or evaluation.get("criterion_evaluation_refs") != criterion_refs
        or formal.get("evaluation_ref") != evaluation.get("evaluation_ref")
        or formal.get("evaluation_revision") != evaluation.get("evaluation_revision")
        or formal.get("target_version") != evaluation.get("wcag_version")
        or formal.get("target_level") != evaluation.get("level")
        or formal.get("criterion_evaluation_refs") != criterion_refs
        or evaluation.get("report_result_refs") != expected_result_refs
        or evaluation.get("report_criterion_evaluation_refs") != expected_criterion_refs
    ):
        return {"status": "blocked", "reason": "current_saved_wcag_report_mismatch"}
    return statement


def handler(input_value: dict[str, Any], metadata: dict[str, Any]) -> dict[str, Any]:
    if (
        metadata["model_key"] is not None
        or metadata["runtime_unit_key"] != "artifact:wcag_runtime:all"
        or metadata["scope_key"] != "all"
    ):
        raise InvalidInput("WCAG runtime metadata is invalid")
    reject_unknown(input_value, {"operation", "arguments"})
    operation = input_value.get("operation")
    arguments = input_value.get("arguments")
    if operation not in OPERATIONS or not isinstance(arguments, dict):
        raise InvalidInput("WCAG runtime operation and arguments are invalid")
    procedure_rows = (
        arguments.get("result", {}).get("procedure_executions", [])
        if operation == "close-criterion"
        else []
    )
    procedure_results = (
        arguments.get("procedure_results", {}) if operation == "close-criterion" else {}
    )
    machine_completed = any(
        row.get("procedure_kind") == "machine"
        and procedure_results.get(row.get("procedure_execution_ref"), {}).get("status")
        == "complete"
        for row in procedure_rows
    )
    inspection_dependencies = [
        row
        for row in metadata["upstream_runtime_units"]
        if row["skill"] == "usability-inspection"
        and row["runtime_unit_key"]
        == "artifact:inspection_runtime:formal-machine-probe"
    ]
    if machine_completed and len(inspection_dependencies) != 1:
        raise InvalidInput(
            "formal machine result requires exactly one current inspection runtime dependency"
        )
    if "wcag_machine_probes" in _static_versions():
        raise InvalidInput(
            "formal static data must not duplicate the inspection machine-probe hash"
        )
    try:
        if operation == "close-report":
            output = _dispatch(operation, arguments)
        elif operation == "evaluation-statement":
            output = _evaluation_statement_with_saved_report(arguments, metadata)
        else:
            output = _dispatch(operation, arguments)
    except (
        CriterionPlanError,
        EarlError,
        EvaluationStructureError,
        SamplingError,
    ) as exc:
        raise InvalidInput(str(exc)) from exc
    if operation == "close-criterion":
        status = output.get("execution_status")
    elif operation == "validate-random-selection":
        status = output.get("selection_status")
    elif operation == "close-report":
        status = output.get("status")
    elif operation in {
        "initialize-evaluation",
        "materialize-criterion-plan",
        "materialize-conformance-requirement-results",
        "extend-accessibility-support-baseline",
        "materialize-scope-coverage",
        "materialize-complete-processes",
        "evaluate-step-4-2-reuse",
        "reconcile-sampling-revision",
    }:
        status = output.get("status")
    elif operation in {
        "evaluation-statement",
        "conformance-claim",
        "statement-of-partial-conformance",
    }:
        status = output.get("status")
    else:
        status = None
    if status in {
        "unsupported",
        "unresolved",
        "blocked",
        "conflict",
        "in-progress",
        "selection-required",
        "selection-incomplete",
        "not-generated",
        "pending-persistence",
    }:
        result_status = (
            "blocked" if status in {"blocked", "unsupported"} else "unresolved"
        )
        support_status = "partial" if result_status == "unresolved" else "unsupported"
    else:
        result_status, support_status = "ready", "supported"
    issues = []
    if result_status != "ready":
        issues.append(
            {
                "issue_type": "wcag_operation_not_closed",
                "blocking": True,
                "operation": operation,
                "status": status or result_status,
            }
        )
    return {
        "runtime_status": "ok",
        "support_status": support_status,
        "result_status": result_status,
        "runtime_required": True,
        "deterministic_generated": True,
        "static_data_versions": _static_versions(),
        "payload": {"operation": operation, "result": output},
        "issues": issues,
    }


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
