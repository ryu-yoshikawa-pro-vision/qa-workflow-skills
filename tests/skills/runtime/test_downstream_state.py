from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "skills" / "qa-workflow" / "scripts" / "downstream_state.py"
WORKFLOW_REF = "11111111-1111-4111-8111-111111111111"
_SPEC = importlib.util.spec_from_file_location("downstream_state_under_test", SCRIPT)
assert _SPEC is not None and _SPEC.loader is not None
sys.path.insert(0, str(SCRIPT.parent))
downstream_state = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(downstream_state)
make_machine_entity = sys.modules["runtime_contract"].make_machine_entity


def _scoped_downstream_input() -> dict[str, Any]:
    scopes = ["SCOPE-001", "SCOPE-002"]
    tcn = {
        "skill": "test-condition-design",
        "entity_type": "tcn",
        "entity_ref": "TCN-001",
        "content": {"tcn_id": "TCN-001", "scope_refs": scopes},
    }
    model = {
        "skill": "test-condition-design",
        "entity_type": "model",
        "entity_ref": "ep-001",
        "content": {
            "model_key": "ep-001",
            "model_type": "ep",
            "technique_slug": "ep",
            "parent_tcn_id": "TCN-001",
            "scope_refs": scopes,
        },
    }
    ci = {
        "skill": "test-condition-design",
        "entity_type": "ci",
        "entity_ref": "TCN-001-CI01",
        "content": {
            "ci_id": "TCN-001-CI01",
            "tcn_id": "TCN-001",
            "model_key": "ep-001",
            "scope_refs": scopes,
        },
    }
    tcn_state = [{"tcn_id": "TCN-001", "status": "active", "scope_refs": scopes}]
    model_state = [
        {
            "model_key": "ep-001",
            "model_type": "ep",
            "technique_slug": "ep",
            "parent_tcn_id": "TCN-001",
            "selection_source": "condition_design",
            "selection_key": None,
            "derived_from_model_key": None,
            "status": "active",
            "scope_refs": scopes,
        }
    ]
    ci_state = [{"ci_id": "TCN-001-CI01", "status": "active", "scope_refs": scopes}]
    materialize_history = {
        "tcn_id": "TCN-001",
        "ci_entities": [ci],
        "ci_id_state": ci_state,
        "target_mapping_state": [],
        "semantic_ci_mapping_state": [],
        "expected_result_root_state": [],
    }
    return {
        "current_entities": [tcn, model, ci],
        "workflow_scopes": [
            {
                "skill": "test-condition-design",
                "current_structure_state": {
                    "runtime_results": [
                        {
                            "identity": "test-condition-design::artifact:condition_structure:all",
                            "result": {
                                "runtime_unit_key": "artifact:condition_structure:all",
                                "payload": {
                                    "tcn_id_state": tcn_state,
                                    "model_key_state": model_state,
                                    "inactive_materialize_history": [
                                        materialize_history
                                    ],
                                },
                            },
                        }
                    ],
                    "carry_forward_entities": [],
                    "previous_ci_id_state": ci_state,
                },
            }
        ],
    }


def _resolution(entity_type: str, entity_ref: str) -> dict[str, object]:
    return {
        "skill": "test-condition-design",
        "entity_type": entity_type,
        "entity_ref": entity_ref,
        "resolution": "reuse",
        "resolved_scope_refs": ["SCOPE-001"],
    }


def _request(**overrides: object) -> dict[str, object]:
    value: dict[str, object] = {
        "workflow_ref": WORKFLOW_REF,
        "workflow_state_record": {
            "workflow_ref": WORKFLOW_REF,
            "schema_version": "1",
            "state": {"last_completed_qa_workflow_artifact": None},
        },
        "current_scope_ids": [],
        "blocked_scope_ids": [],
        "previous_qa_workflow_artifact_markdown": None,
        "scope_removal_resolutions": [],
        "scope_removal_applied_states": [],
    }
    value.update(overrides)
    return value


def _run(payload: str) -> tuple[int, dict[str, object]]:
    completed = subprocess.run(
        [sys.executable, str(SCRIPT)],
        input=payload,
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
        timeout=15,
    )
    return completed.returncode, json.loads(completed.stdout)


def _historical_v2_source_and_envelope() -> tuple[dict[str, Any], dict[str, Any], Any]:
    """実際のworkflow_runtime v2の結果から、保存済み成果物の材料を作る。"""
    workflow_test_path = (
        ROOT / "tests" / "skills" / "runtime" / "test_workflow_runtime.py"
    )
    spec = importlib.util.spec_from_file_location(
        "workflow_runtime_test_fixtures_v2", workflow_test_path
    )
    assert spec is not None and spec.loader is not None
    fixture_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture_module)
    source, _parts = fixture_module.WorkflowRuntimeTests()._partial_scope_request()
    module_runtime = fixture_module.runtime
    for scope in source["input"]["workflow_scopes"]:
        for row in scope["current_structure_state"]["runtime_results"]:
            result = row["result"]
            result["runtime_implementation_fingerprint"] = "sha256:" + "a" * 64
            result["generator_implementation_fingerprint"] = "sha256:" + "b" * 64
            result["generation_fingerprint"] = module_runtime.generation_fingerprint(
                generator=result["generator"],
                input_fp=result["input_fingerprint"],
                model_fp=result["model_fingerprint"],
                runtime_contract_version=result["runtime_contract_version"],
                generator_contract_version=result["generator_contract_version"],
                runtime_impl_fp=result["runtime_implementation_fingerprint"],
                generator_impl_fp=result["generator_implementation_fingerprint"],
                upstream=result["upstream_entity_fingerprints"],
                static_data_versions=result["static_data_versions"],
            )
            result["payload"]["tcn_id_state"] = [
                {"tcn_id": "TCN-001", "status": "active", "scope_refs": []},
                {"tcn_id": "TCN-002", "status": "active", "scope_refs": []},
            ]
            result["payload"]["model_key_state"] = [
                {"model_key": "ep-001", "status": "active", "scope_refs": []},
                {"model_key": "ep-002", "status": "active", "scope_refs": []},
            ]
            refreshed_row = module_runtime.runtime_unit_row(result)
            for field in ("runtime_units", "current_runtime_units"):
                source_rows = source["input"][field]
                for index, unit in enumerate(source_rows):
                    if (
                        unit.get("skill") == refreshed_row["skill"]
                        and unit.get("runtime_unit_key")
                        == refreshed_row["runtime_unit_key"]
                    ):
                        source_rows[index] = refreshed_row
    workflow_cli = ROOT / "skills" / "qa-workflow" / "scripts" / "workflow_runtime.py"
    completed = subprocess.run(
        [sys.executable, str(workflow_cli)],
        input=json.dumps(source, ensure_ascii=False),
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
        timeout=20,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    envelope = json.loads(completed.stdout)
    assert envelope["generator_contract_version"] == "workflow-runtime-v2"
    return source, envelope, module_runtime


def _refresh_identity(
    source: dict[str, Any], envelope: dict[str, Any], version: str
) -> None:
    """版と入力を変えた後、保存済み成果物のフィンガープリントを同じ式で再計算する。"""
    metadata = source["metadata"]
    metadata["generator_contract_version"] = version
    envelope["generator_contract_version"] = version
    input_fp = downstream_state.input_fingerprint(
        "qa-workflow",
        metadata["runtime_unit_key"],
        metadata["input_mode"],
        source["input"],
        metadata["authority_refs"],
        metadata["reference_refs"],
        metadata["selection_source"],
    )
    model_fp = downstream_state.model_fingerprint(metadata, input_fp)
    upstream = downstream_state.upstream_entity_fingerprints(
        downstream_state.validate_upstream_entities(metadata)
    )
    envelope["input_fingerprint"] = input_fp
    envelope["model_fingerprint"] = model_fp
    envelope["upstream_entity_fingerprints"] = upstream
    envelope["generation_fingerprint"] = downstream_state.generation_fingerprint(
        generator="workflow_runtime",
        input_fp=input_fp,
        model_fp=model_fp,
        runtime_contract_version="runtime-v2",
        generator_contract_version=version,
        runtime_impl_fp=envelope["runtime_implementation_fingerprint"],
        generator_impl_fp=envelope["generator_implementation_fingerprint"],
        upstream=upstream,
        static_data_versions=envelope["static_data_versions"],
    )


def _historical_issue(
    source: dict[str, Any], envelope: dict[str, Any], module_runtime: Any
) -> str:
    markdown = (
        module_runtime.render_runtime_input(
            "qa-workflow", source["metadata"], source["input"]
        )
        + module_runtime.render_runtime_result("qa-workflow", envelope)
        + module_runtime.render_machine_entities("qa-workflow", [])
    )
    sha = hashlib.sha256(markdown.encode("utf-8")).hexdigest()
    state_record = {
        "workflow_ref": source["input"]["workflow_ref"],
        "schema_version": "1",
        "state": {
            "last_completed_qa_workflow_artifact": {
                "artifact_ref": "artifact:qa-workflow:test",
                "artifact_revision": "revision-001",
                "artifact_sha256": sha,
            }
        },
    }
    request = _request(
        workflow_ref=source["input"]["workflow_ref"],
        workflow_state_record=state_record,
        current_scope_ids=["SCOPE-001"],
        blocked_scope_ids=[],
        previous_qa_workflow_artifact_markdown=markdown,
    )
    _code, result = _run(json.dumps(request, ensure_ascii=False))
    return str(result["issues"][0]["issue_type"]) if result["issues"] else "accepted"


def _test_historical_contract_versions_match_their_input_key_sets() -> None:
    """v1（6キー・要求集合なし）とv2（7キー・要求集合あり）だけを受理する。"""
    import copy

    base_source, base_envelope, module_runtime = _historical_v2_source_and_envelope()
    # 実結果のv2は受理され、後段（scope所有の確認）で止まる。
    assert (
        _historical_issue(
            copy.deepcopy(base_source), copy.deepcopy(base_envelope), module_runtime
        )
        == "scope_ownership_unavailable"
    )

    def case(mutate) -> str:
        source = copy.deepcopy(base_source)
        envelope = copy.deepcopy(base_envelope)
        mutate(source, envelope)
        return _historical_issue(source, envelope, module_runtime)

    def v2_undeclared(source, envelope):
        envelope["payload"]["scope_set_declared"] = False

    def v2_missing_required(source, envelope):
        envelope["payload"]["missing_requested_scopes"] = [
            {"skill": "test-management", "target": None, "execution_range": None}
        ]

    def v2_without_requested_input(source, envelope):
        del source["input"]["requested_scopes"]
        _refresh_identity(source, envelope, "workflow-runtime-v2")

    def v1_crafted_without_requested(source, envelope):
        del source["input"]["requested_scopes"]
        source["input"].pop("started_requested_scopes", None)
        for key in (
            "scope_set_declared",
            "requested_scopes",
            "missing_requested_scopes",
            "excluded_scopes",
            "unrequested_scopes",
        ):
            envelope["payload"].pop(key, None)
        _refresh_identity(source, envelope, "workflow-runtime-v1")

    def v1_label_with_requested_input(source, envelope):
        source["input"].pop("started_requested_scopes", None)
        for key in (
            "scope_set_declared",
            "requested_scopes",
            "missing_requested_scopes",
            "excluded_scopes",
            "unrequested_scopes",
        ):
            envelope["payload"].pop(key, None)
        _refresh_identity(source, envelope, "workflow-runtime-v1")

    cases = (
        ("v2 with scope set undeclared", v2_undeclared, "historical_runtime_invalid"),
        (
            "v2 with a missing required scope",
            v2_missing_required,
            "historical_runtime_invalid",
        ),
        (
            "v2 label without requested input",
            v2_without_requested_input,
            "historical_runtime_invalid",
        ),
        (
            "v1 crafted without requested input",
            v1_crafted_without_requested,
            "scope_ownership_unavailable",
        ),
        (
            "v1 label with requested input",
            v1_label_with_requested_input,
            "historical_runtime_invalid",
        ),
    )
    for label, mutate, expected in cases:
        with_label = label
        assert case(mutate) == expected, with_label


def _test_unbound_first_run_returns_empty_canonical_state() -> None:
    code, result = _run(json.dumps(_request()))
    assert code == 0
    assert result["valid"] is True
    assert result["payload"]["inactive_tr_ids"] == []
    assert result["payload"]["requires_semantic_resolution"] is False
    assert result["payload"]["requires_materialization"] is False


def _test_binding_null_and_markdown_are_rejected() -> None:
    code, result = _run(json.dumps(_request(previous_qa_workflow_artifact_markdown="")))
    assert code == 0, result
    assert result["valid"] is False
    assert result["payload"] is None
    assert result["issues"][0]["issue_type"] == "historical_artifact_unexpected"


def _test_workflow_ref_and_current_scope_partition_contracts_are_enforced() -> None:
    bad_state = {
        "workflow_ref": "22222222-2222-4222-8222-222222222222",
        "schema_version": "1",
        "state": {"last_completed_qa_workflow_artifact": None},
    }
    code, result = _run(json.dumps(_request(workflow_state_record=bad_state)))
    assert code == 0
    assert result["valid"] is False
    assert result["issues"][0]["issue_type"] == "invalid_input"

    code, result = _run(
        json.dumps(
            _request(current_scope_ids=["SCOPE-001"], blocked_scope_ids=["SCOPE-002"])
        )
    )
    assert code == 0
    assert result["valid"] is False
    assert result["issues"][0]["issue_type"] == "invalid_input"


def _test_duplicate_json_key_is_handled_as_invalid_input() -> None:
    code, result = _run(
        '{"workflow_ref":"x","workflow_ref":"y","workflow_state_record":{},'
        '"current_scope_ids":[],"blocked_scope_ids":[],'
        '"previous_qa_workflow_artifact_markdown":null,'
        '"scope_removal_resolutions":[],"scope_removal_applied_states":[]}'
    )
    assert code == 0
    assert result["valid"] is False
    assert result["issues"][0]["issue_type"] == "invalid_input"


def _test_cli_enforces_size_limits_and_historical_binding_contracts() -> None:
    from runtime_contract import MAX_AGGREGATE_INPUT_BYTES

    code, result = _run(json.dumps({**_request(), "unexpected": True}))
    assert code == 0
    assert result["valid"] is False
    assert result["issues"][0]["issue_type"] == "invalid_input"

    oversized = _run(" " * (MAX_AGGREGATE_INPUT_BYTES + 1))
    assert oversized[0] == 0
    assert oversized[1]["valid"] is False
    assert oversized[1]["payload"] is None
    assert oversized[1]["issues"][0]["issue_type"] == "limit_exceeded"

    too_large_field = _request(workflow_ref="x" * (64 * 1024 + 1))
    code, result = _run(json.dumps(too_large_field))
    assert code == 0
    assert result["valid"] is False
    assert result["issues"][0]["issue_type"] == "limit_exceeded"

    large_markdown_without_binding = _request(
        previous_qa_workflow_artifact_markdown="x" * (64 * 1024 + 1)
    )
    code, result = _run(json.dumps(large_markdown_without_binding))
    assert code == 0
    assert result["valid"] is False
    assert result["issues"][0]["issue_type"] == "historical_artifact_unexpected"

    binding = {
        "artifact_ref": "artifact:qa-workflow:test",
        "artifact_revision": "revision-001",
        "artifact_sha256": "0" * 64,
    }
    state_record = {
        "workflow_ref": WORKFLOW_REF,
        "schema_version": "1",
        "state": {"last_completed_qa_workflow_artifact": binding},
    }
    code, result = _run(json.dumps(_request(workflow_state_record=state_record)))
    assert code == 0
    assert result["valid"] is False
    assert result["issues"][0]["issue_type"] == "historical_artifact_required"

    markdown = "# Not a historical QA workflow artifact\n" + ("x" * (64 * 1024 + 1))
    code, result = _run(
        json.dumps(
            _request(
                workflow_state_record=state_record,
                previous_qa_workflow_artifact_markdown=markdown,
            )
        )
    )
    assert code == 0
    assert result["valid"] is False
    assert result["issues"][0]["issue_type"] == "historical_artifact_hash_mismatch"

    digest = hashlib.sha256(markdown.encode("utf-8")).hexdigest()
    state_record["state"]["last_completed_qa_workflow_artifact"]["artifact_sha256"] = (
        digest
    )
    code, result = _run(
        json.dumps(
            _request(
                workflow_state_record=state_record,
                previous_qa_workflow_artifact_markdown=markdown,
            )
        )
    )
    assert code == 0
    assert result["valid"] is False
    assert result["issues"][0]["issue_type"] == "historical_runtime_invalid"


def _test_cli_maps_scope_history_failures_and_internal_errors() -> None:
    raw_request = json.dumps(_request()).encode("utf-8")
    cases = [
        (
            downstream_state.InvalidInput("scope ownership unavailable"),
            "scope_ownership_unavailable",
            0,
        ),
        (
            downstream_state.InvalidInput("inactive materialize history is missing"),
            "inactive_materialize_history_missing",
            0,
        ),
        (
            downstream_state.InvalidInput("last-active Entity snapshot is missing"),
            "scope_removal_history_missing",
            0,
        ),
        (RuntimeError("unexpected failure"), "internal_error", 1),
    ]
    for error, issue_type, expected_exit_code in cases:
        output = BytesIO()
        with (
            patch.object(
                downstream_state.sys,
                "stdin",
                SimpleNamespace(buffer=BytesIO(raw_request)),
            ),
            patch.object(
                downstream_state.sys,
                "stdout",
                SimpleNamespace(buffer=output),
            ),
            patch.object(downstream_state, "evaluate", side_effect=error),
        ):
            exit_code = downstream_state.main()
        result = json.loads(output.getvalue())
        assert exit_code == expected_exit_code, result
        assert result["valid"] is False, result
        assert result["payload"] is None, result
        assert len(result["issues"]) == 1, result
        assert result["issues"][0]["issue_type"] == issue_type, result
        assert result["issues"][0]["blocking"] is True, result


def _test_historical_v2_pair_is_checked_before_unscoped_active_state_fails_closed() -> (
    None
):
    workflow_test_path = (
        ROOT / "tests" / "skills" / "runtime" / "test_workflow_runtime.py"
    )
    spec = importlib.util.spec_from_file_location(
        "workflow_runtime_test_fixtures", workflow_test_path
    )
    assert spec is not None and spec.loader is not None
    fixture_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixture_module)
    source, _parts = fixture_module.WorkflowRuntimeTests()._partial_scope_request()
    module_runtime = fixture_module.runtime
    for scope in source["input"]["workflow_scopes"]:
        for row in scope["current_structure_state"]["runtime_results"]:
            result = row["result"]
            result["runtime_implementation_fingerprint"] = "sha256:" + "a" * 64
            result["generator_implementation_fingerprint"] = "sha256:" + "b" * 64
            result["generation_fingerprint"] = module_runtime.generation_fingerprint(
                generator=result["generator"],
                input_fp=result["input_fingerprint"],
                model_fp=result["model_fingerprint"],
                runtime_contract_version=result["runtime_contract_version"],
                generator_contract_version=result["generator_contract_version"],
                runtime_impl_fp=result["runtime_implementation_fingerprint"],
                generator_impl_fp=result["generator_implementation_fingerprint"],
                upstream=result["upstream_entity_fingerprints"],
                static_data_versions=result["static_data_versions"],
            )
            result["payload"]["tcn_id_state"] = [
                {"tcn_id": "TCN-001", "status": "active", "scope_refs": []},
                {"tcn_id": "TCN-002", "status": "active", "scope_refs": []},
            ]
            result["payload"]["model_key_state"] = [
                {"model_key": "ep-001", "status": "active", "scope_refs": []},
                {"model_key": "ep-002", "status": "active", "scope_refs": []},
            ]
            refreshed_row = module_runtime.runtime_unit_row(result)
            for field in ("runtime_units", "current_runtime_units"):
                source_rows = source["input"][field]
                for index, unit in enumerate(source_rows):
                    if (
                        unit.get("skill") == refreshed_row["skill"]
                        and unit.get("runtime_unit_key")
                        == refreshed_row["runtime_unit_key"]
                    ):
                        source_rows[index] = refreshed_row
    workflow_cli = ROOT / "skills" / "qa-workflow" / "scripts" / "workflow_runtime.py"
    runtime = subprocess.run(
        [sys.executable, str(workflow_cli)],
        input=json.dumps(source, ensure_ascii=False),
        text=True,
        encoding="utf-8",
        capture_output=True,
        check=False,
        timeout=20,
    )
    assert runtime.returncode == 0, runtime.stdout + runtime.stderr
    envelope = json.loads(runtime.stdout)
    envelope["runtime_implementation_fingerprint"] = "sha256:" + "c" * 64
    envelope["generator_implementation_fingerprint"] = "sha256:" + "d" * 64
    envelope["generation_fingerprint"] = module_runtime.generation_fingerprint(
        generator=envelope["generator"],
        input_fp=envelope["input_fingerprint"],
        model_fp=envelope["model_fingerprint"],
        runtime_contract_version=envelope["runtime_contract_version"],
        generator_contract_version=envelope["generator_contract_version"],
        runtime_impl_fp=envelope["runtime_implementation_fingerprint"],
        generator_impl_fp=envelope["generator_implementation_fingerprint"],
        upstream=envelope["upstream_entity_fingerprints"],
        static_data_versions=envelope["static_data_versions"],
    )
    markdown = (
        module_runtime.render_runtime_input(
            "qa-workflow", source["metadata"], source["input"]
        )
        + module_runtime.render_runtime_result("qa-workflow", envelope)
        + module_runtime.render_machine_entities("qa-workflow", [])
    )
    sha = hashlib.sha256(markdown.encode("utf-8")).hexdigest()
    state_record = {
        "workflow_ref": source["input"]["workflow_ref"],
        "schema_version": "1",
        "state": {
            "last_completed_qa_workflow_artifact": {
                "artifact_ref": "artifact:qa-workflow:test",
                "artifact_revision": "revision-001",
                "artifact_sha256": sha,
            }
        },
    }
    request = _request(
        workflow_ref=source["input"]["workflow_ref"],
        workflow_state_record=state_record,
        current_scope_ids=["SCOPE-001"],
        blocked_scope_ids=[],
        previous_qa_workflow_artifact_markdown=markdown,
    )
    code, result = _run(json.dumps(request, ensure_ascii=False))
    assert code == 0, result
    assert result["valid"] is False
    assert result["issues"][0]["issue_type"] == "scope_ownership_unavailable", result


def _test_historical_v2_excluded_claims_are_not_accepted() -> None:
    """承認の照合手段が無い間、保存済みv2でも対象外の主張は受理しない（古い承認の再利用を防ぐ）。"""
    import copy

    base_source, base_envelope, module_runtime = _historical_v2_source_and_envelope()
    # 対象外を含まない実結果のv2は受理され、後段（scope所有の確認）で止まる。
    assert (
        _historical_issue(
            copy.deepcopy(base_source), copy.deepcopy(base_envelope), module_runtime
        )
        == "scope_ownership_unavailable"
    )

    def excluded_case(approval_ref: str) -> str:
        source = copy.deepcopy(base_source)
        envelope = copy.deepcopy(base_envelope)
        row = {
            "skill": "test-management",
            "target": None,
            "execution_range": None,
            "requirement": "excluded_by_approval",
            "approval_ref": approval_ref,
        }
        source["input"]["requested_scopes"] = [
            *source["input"]["requested_scopes"],
            row,
        ]
        envelope["payload"]["requested_scopes"] = copy.deepcopy(
            source["input"]["requested_scopes"]
        )
        envelope["payload"]["excluded_scopes"] = [copy.deepcopy(row)]
        _refresh_identity(source, envelope, "workflow-runtime-v2")
        return _historical_issue(source, envelope, module_runtime)

    # 具体的な参照・placeholder・別scope向けのどれでも、保存済みの対象外は確定扱いせず拒否する。
    for approval_ref in ("APPROVAL-001", "未設定", "APR-OTHER-SCOPE"):
        assert excluded_case(approval_ref) != "scope_ownership_unavailable", (
            approval_ref
        )


class TestDownstreamState(unittest.TestCase):
    def test_v2_resume_uses_same_concrete_target_mapping_contract(self) -> None:
        started = {
            "skill": "test-condition-design",
            "target": None,
            "execution_range": None,
            "requirement": "required",
        }
        final = {
            **started,
            "target": "artifact:condition-design:orders-r1",
            "original_target": None,
            "scope_change_action": "concretized",
            "scope_change_ref": "request-change://resolve-artifact-ref",
            "scope_change_reason": "仮targetを実際の正本refへ解決した。",
            "impact_summary": "要求対象と実行範囲を維持した。",
        }
        input_value = {
            "requested_scopes": [final],
            "started_requested_scopes": [started],
            "workflow_scopes": [],
        }
        payload = {
            "scope_set_declared": True,
            "requested_scopes": [final],
            "missing_requested_scopes": [],
        }
        self.assertTrue(
            downstream_state._v2_scope_declaration_complete(payload, input_value)
        )

        invalid = json.loads(json.dumps(input_value))
        invalid["requested_scopes"][0]["original_target"] = "artifact:other:r1"
        invalid_payload = {**payload, "requested_scopes": invalid["requested_scopes"]}
        self.assertFalse(
            downstream_state._v2_scope_declaration_complete(invalid_payload, invalid)
        )

    def test_unbound_first_run_returns_empty_canonical_state(self) -> None:
        _test_unbound_first_run_returns_empty_canonical_state()

    def test_binding_null_and_markdown_are_rejected(self) -> None:
        _test_binding_null_and_markdown_are_rejected()

    def test_workflow_ref_and_current_scope_partition_contracts_are_enforced(
        self,
    ) -> None:
        _test_workflow_ref_and_current_scope_partition_contracts_are_enforced()

    def test_duplicate_json_key_is_handled_as_invalid_input(self) -> None:
        _test_duplicate_json_key_is_handled_as_invalid_input()

    def test_cli_enforces_size_limits_and_historical_binding_contracts(self) -> None:
        _test_cli_enforces_size_limits_and_historical_binding_contracts()

    def test_cli_maps_scope_history_failures_and_internal_errors(self) -> None:
        _test_cli_maps_scope_history_failures_and_internal_errors()

    def test_historical_v2_pair_is_checked_before_unscoped_active_state_fails_closed(
        self,
    ) -> None:
        _test_historical_v2_pair_is_checked_before_unscoped_active_state_fails_closed()

    def test_historical_v2_excluded_claims_are_not_accepted(self) -> None:
        _test_historical_v2_excluded_claims_are_not_accepted()

    def test_historical_contract_versions_match_their_input_key_sets(self) -> None:
        _test_historical_contract_versions_match_their_input_key_sets()

    def test_blocked_scope_projects_inactive_identity_and_materialize_history(
        self,
    ) -> None:
        result = downstream_state._scope_impact(
            _scoped_downstream_input(),
            ["SCOPE-001", "SCOPE-002"],
            ["SCOPE-002"],
            [],
            [],
        )
        self.assertEqual(result["inactive_tcn_ids"], ["TCN-001"])
        self.assertEqual(result["inactive_model_keys"], ["ep-001"])
        self.assertEqual(result["inactive_ci_ids"], ["TCN-001-CI01"])
        self.assertEqual(
            result["inactive_materialize_history"],
            _scoped_downstream_input()["workflow_scopes"][0]["current_structure_state"][
                "runtime_results"
            ][0]["result"]["payload"]["inactive_materialize_history"],
        )

    def test_saved_partial_baseline_restores_inactive_ci_from_validated_history(
        self,
    ) -> None:
        source = _scoped_downstream_input()
        scope = source["workflow_scopes"][0]
        condition_payload = scope["current_structure_state"]["runtime_results"][0][
            "result"
        ]["payload"]
        history = json.loads(
            json.dumps(condition_payload["inactive_materialize_history"][0])
        )
        last_active_ci = history["ci_entities"][0]
        ci_content = {**last_active_ci["content"], "status": "active"}
        history["ci_entities"] = [
            make_machine_entity(
                "test-condition-design",
                "ci",
                "TCN-001-CI01",
                ci_content,
                model_key="ep-001",
            )
        ]
        condition_payload["inactive_materialize_history"] = [history]
        scope["normalized_input"] = {
            "inactive_ci_ids": ["TCN-001-CI01"],
            "inactive_materialize_history": [history],
        }
        source["current_entities"] = [
            entity
            for entity in source["current_entities"]
            if entity["entity_type"] != "ci"
        ]

        result = downstream_state._scope_impact(
            source,
            ["SCOPE-001", "SCOPE-002"],
            ["SCOPE-002"],
            [],
            [],
        )

        self.assertEqual(result["inactive_ci_ids"], ["TCN-001-CI01"])
        self.assertEqual(result["inactive_materialize_history"], [history])

    def test_saved_partial_baseline_preserves_inactive_ci_when_scope_is_ready_again(
        self,
    ) -> None:
        source = _scoped_downstream_input()
        scope = source["workflow_scopes"][0]
        condition_payload = scope["current_structure_state"]["runtime_results"][0][
            "result"
        ]["payload"]
        history = json.loads(
            json.dumps(condition_payload["inactive_materialize_history"][0])
        )
        last_active_ci = history["ci_entities"][0]
        history["ci_entities"] = [
            make_machine_entity(
                "test-condition-design",
                "ci",
                "TCN-001-CI01",
                {**last_active_ci["content"], "status": "active"},
                model_key="ep-001",
            )
        ]
        condition_payload["inactive_materialize_history"] = [history]
        scope["normalized_input"] = {
            "inactive_ci_ids": ["TCN-001-CI01"],
            "inactive_materialize_history": [history],
        }
        source["current_entities"] = [
            entity
            for entity in source["current_entities"]
            if entity["entity_type"] != "ci"
        ]

        result = downstream_state._scope_impact(
            source,
            ["SCOPE-001", "SCOPE-002"],
            [],
            [],
            [],
        )

        self.assertEqual(result["inactive_ci_ids"], ["TCN-001-CI01"])
        self.assertEqual(result["inactive_materialize_history"], [history])

    def test_saved_partial_baseline_rejects_unbound_inactive_ci_history(self) -> None:
        source = _scoped_downstream_input()
        scope = source["workflow_scopes"][0]
        history = json.loads(
            json.dumps(
                scope["current_structure_state"]["runtime_results"][0]["result"][
                    "payload"
                ]["inactive_materialize_history"][0]
            )
        )
        last_active_ci = history["ci_entities"][0]
        ci_content = {**last_active_ci["content"], "status": "active"}
        history["ci_entities"] = [
            make_machine_entity(
                "test-condition-design",
                "ci",
                "TCN-001-CI01",
                ci_content,
                model_key="ep-001",
            )
        ]
        scope["normalized_input"] = {
            "inactive_ci_ids": ["TCN-001-CI01"],
            "inactive_materialize_history": [history],
        }
        source["current_entities"] = [
            entity
            for entity in source["current_entities"]
            if entity["entity_type"] != "ci"
        ]

        with self.assertRaisesRegex(
            downstream_state.InvalidInput,
            "inactive materialize history does not match runtime result",
        ):
            downstream_state._scope_impact(
                source,
                ["SCOPE-001", "SCOPE-002"],
                ["SCOPE-002"],
                [],
                [],
            )

    def test_saved_partial_baseline_rejects_inactive_ci_missing_previous_state(
        self,
    ) -> None:
        source = _scoped_downstream_input()
        scope = source["workflow_scopes"][0]
        condition_payload = scope["current_structure_state"]["runtime_results"][0][
            "result"
        ]["payload"]
        history = json.loads(
            json.dumps(condition_payload["inactive_materialize_history"][0])
        )
        last_active_ci = history["ci_entities"][0]
        history["ci_entities"] = [
            make_machine_entity(
                "test-condition-design",
                "ci",
                "TCN-001-CI01",
                {**last_active_ci["content"], "status": "active"},
                model_key="ep-001",
            )
        ]
        condition_payload["inactive_materialize_history"] = [history]
        scope["normalized_input"] = {
            "inactive_ci_ids": ["TCN-001-CI01"],
            "inactive_materialize_history": [history],
        }
        scope["current_structure_state"]["previous_ci_id_state"] = []
        source["current_entities"] = [
            entity
            for entity in source["current_entities"]
            if entity["entity_type"] != "ci"
        ]

        with self.assertRaisesRegex(
            downstream_state.InvalidInput,
            "inactive CI state is missing previous identity",
        ):
            downstream_state._scope_impact(
                source,
                ["SCOPE-001", "SCOPE-002"],
                ["SCOPE-002"],
                [],
                [],
            )

    def test_identical_aggregate_tcd_state_repeats_across_scopes_are_deduplicated(
        self,
    ) -> None:
        source = _scoped_downstream_input()
        source["workflow_scopes"].append(
            json.loads(json.dumps(source["workflow_scopes"][0]))
        )

        result = downstream_state._scope_impact(
            source,
            ["SCOPE-001", "SCOPE-002"],
            ["SCOPE-002"],
            [],
            [],
        )

        self.assertEqual(result["inactive_tcn_ids"], ["TCN-001"])
        self.assertEqual(result["inactive_model_keys"], ["ep-001"])
        self.assertEqual(result["inactive_ci_ids"], ["TCN-001-CI01"])

    def test_inactive_materialize_history_is_found_in_its_tcn_scope(self) -> None:
        source = _scoped_downstream_input()
        first_scope = source["workflow_scopes"][0]
        condition_result = first_scope["current_structure_state"]["runtime_results"][0][
            "result"
        ]
        history = condition_result["payload"]["inactive_materialize_history"][0]
        condition_result["payload"]["inactive_materialize_history"] = []
        materialize_result = {
            "runtime_unit_key": "artifact:materialize_coverage:TCN-001",
            "payload": {
                "entities": history["ci_entities"],
                "ci_id_state": history["ci_id_state"],
                "target_mapping_state": history["target_mapping_state"],
                "semantic_ci_mapping_state": history["semantic_ci_mapping_state"],
                "expected_result_root_state": history["expected_result_root_state"],
            },
        }
        second_scope = json.loads(json.dumps(first_scope))
        second_scope["current_structure_state"]["runtime_results"] = [
            {
                "identity": "test-condition-design::artifact:materialize_coverage:TCN-001",
                "result": materialize_result,
            }
        ]
        source["workflow_scopes"].extend(
            [second_scope, json.loads(json.dumps(second_scope))]
        )

        result = downstream_state._scope_impact(
            source,
            ["SCOPE-001", "SCOPE-002"],
            ["SCOPE-002"],
            [],
            [],
        )

        self.assertEqual(result["inactive_tcn_ids"], ["TCN-001"])
        self.assertEqual(result["inactive_materialize_history"], [history])

    def test_conflicting_materialize_results_across_scopes_fail_closed(self) -> None:
        source = _scoped_downstream_input()
        first_scope = source["workflow_scopes"][0]
        condition_result = first_scope["current_structure_state"]["runtime_results"][0][
            "result"
        ]
        history = condition_result["payload"]["inactive_materialize_history"][0]
        condition_result["payload"]["inactive_materialize_history"] = []
        materialize_result = {
            "runtime_unit_key": "artifact:materialize_coverage:TCN-001",
            "payload": {
                "entities": history["ci_entities"],
                "ci_id_state": history["ci_id_state"],
                "target_mapping_state": history["target_mapping_state"],
                "semantic_ci_mapping_state": history["semantic_ci_mapping_state"],
                "expected_result_root_state": history["expected_result_root_state"],
            },
        }
        matching_scope = json.loads(json.dumps(first_scope))
        matching_scope["current_structure_state"]["runtime_results"] = [
            {
                "identity": "test-condition-design::artifact:materialize_coverage:TCN-001",
                "result": materialize_result,
            }
        ]
        conflicting_scope = json.loads(json.dumps(matching_scope))
        conflicting_scope["current_structure_state"]["runtime_results"][0]["result"][
            "payload"
        ]["target_mapping_state"].append(
            {"target_key": "ep:unexpected:target", "target_ref": "sha256:" + "0" * 64}
        )
        source["workflow_scopes"].extend([matching_scope, conflicting_scope])

        with self.assertRaisesRegex(
            downstream_state.InvalidInput,
            "inactive materialize runtime state has conflicting results",
        ):
            downstream_state._scope_impact(
                source,
                ["SCOPE-001", "SCOPE-002"],
                ["SCOPE-002"],
                [],
                [],
            )

    def test_conflicting_aggregate_tcd_state_repeats_fail_closed(self) -> None:
        source = _scoped_downstream_input()
        duplicate = json.loads(json.dumps(source["workflow_scopes"][0]))
        duplicate["current_structure_state"]["runtime_results"][0]["result"]["payload"][
            "tcn_id_state"
        ][0]["scope_refs"] = ["SCOPE-001"]
        source["workflow_scopes"].append(duplicate)

        with self.assertRaisesRegex(
            downstream_state.InvalidInput,
            "historical downstream identity has conflicting state",
        ):
            downstream_state._scope_impact(
                source,
                ["SCOPE-001", "SCOPE-002"],
                ["SCOPE-002"],
                [],
                [],
            )

    def test_blocked_scope_fails_closed_when_materialize_history_is_missing(
        self,
    ) -> None:
        source = _scoped_downstream_input()
        source["workflow_scopes"][0]["current_structure_state"]["runtime_results"][0][
            "result"
        ]["payload"]["inactive_materialize_history"] = []
        with self.assertRaisesRegex(
            downstream_state.InvalidInput, "inactive materialize history is missing"
        ):
            downstream_state._scope_impact(
                source,
                ["SCOPE-001", "SCOPE-002"],
                ["SCOPE-002"],
                [],
                [],
            )

    def test_scope_removal_rejects_split_as_a_resolution(self) -> None:
        resolution = _resolution("tcn", "TCN-001")
        resolution["resolution"] = "split"
        with self.assertRaisesRegex(
            downstream_state.InvalidInput, "resolution is duplicated or invalid"
        ):
            downstream_state._validate_resolution_rows([resolution], ["SCOPE-001"])

    def test_retired_scope_resolution_waits_for_applied_state_and_zero_scope_deletes(
        self,
    ) -> None:
        source = _scoped_downstream_input()
        resolutions = [
            _resolution("tcn", "TCN-001"),
            _resolution("model", "ep-001"),
        ]
        pending = downstream_state._scope_impact(
            source, ["SCOPE-001"], [], resolutions, []
        )
        self.assertEqual(pending["removed_scope_ids"], ["SCOPE-002"])
        self.assertEqual(
            pending["scope_removal_affected_entities"][0]["last_active_content"][
                "scope_refs"
            ],
            ["SCOPE-001", "SCOPE-002"],
        )
        self.assertEqual(
            pending["scope_removal_state_transitions"],
            [
                {
                    "skill": "test-condition-design",
                    "entity_type": "ci",
                    "entity_ref": "TCN-001-CI01",
                    "resolved_scope_refs": ["SCOPE-001"],
                    "status": "active",
                },
                {
                    "skill": "test-condition-design",
                    "entity_type": "model",
                    "entity_ref": "ep-001",
                    "resolved_scope_refs": ["SCOPE-001"],
                    "status": "active",
                },
                {
                    "skill": "test-condition-design",
                    "entity_type": "tcn",
                    "entity_ref": "TCN-001",
                    "resolved_scope_refs": ["SCOPE-001"],
                    "status": "active",
                },
            ],
        )
        self.assertIs(pending["requires_semantic_resolution"], False)
        self.assertIs(pending["requires_materialization"], True)

        applied = [
            {
                "skill": row["skill"],
                "entity_type": row["entity_type"],
                "entity_ref": row["entity_ref"],
                "status": row["status"],
                "scope_refs": row["resolved_scope_refs"],
            }
            for row in pending["scope_removal_state_transitions"]
        ]
        complete = downstream_state._scope_impact(
            source, ["SCOPE-001"], [], resolutions, applied
        )
        self.assertIs(complete["requires_materialization"], False)

        terminal = downstream_state._scope_impact(source, [], [], [], [])
        self.assertIs(terminal["zero_scope_terminal"], True)
        self.assertEqual(terminal["inactive_tcn_ids"], [])
        self.assertEqual(terminal["inactive_model_keys"], [])
        self.assertEqual(terminal["inactive_ci_ids"], [])
        self.assertEqual(
            {row["status"] for row in terminal["scope_removal_state_transitions"]},
            {"deleted"},
        )

    def test_ci_state_is_processed_once_for_a_scope_with_multiple_runtime_results(
        self,
    ) -> None:
        source = _scoped_downstream_input()
        source["workflow_scopes"][0]["current_structure_state"][
            "runtime_results"
        ].append(
            {
                "identity": "test-condition-design::model:ep-001",
                "result": {
                    "runtime_unit_key": "model:ep-001",
                    "payload": {},
                },
            }
        )
        result = downstream_state._scope_impact(
            source,
            ["SCOPE-001", "SCOPE-002"],
            ["SCOPE-002"],
            [],
            [],
        )
        self.assertEqual(result["inactive_ci_ids"], ["TCN-001-CI01"])
        self.assertEqual(result["inactive_tcn_ids"], ["TCN-001"])
        self.assertEqual(result["inactive_model_keys"], ["ep-001"])
