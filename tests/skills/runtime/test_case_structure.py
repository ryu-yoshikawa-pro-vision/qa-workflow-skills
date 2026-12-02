from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
SCRIPT = REPO_ROOT / "skills" / "test-case-design" / "scripts" / "case_structure.py"
WORKFLOW_SCRIPT = (
    REPO_ROOT / "skills" / "qa-workflow" / "scripts" / "workflow_runtime.py"
)
RUNTIME_PATH = (
    REPO_ROOT / "skills" / "test-case-design" / "scripts" / "runtime_contract.py"
)
SPEC = importlib.util.spec_from_file_location(
    "case_structure_runtime_contract", RUNTIME_PATH
)
assert SPEC is not None and SPEC.loader is not None
runtime = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = runtime
SPEC.loader.exec_module(runtime)


def metadata() -> dict:
    return {
        "envelope_version": "1",
        "skill": "test-case-design",
        "runtime_contract_version": "runtime-v2",
        "generator_contract_version": "case-structure-v2",
        "runtime_unit_key": "artifact:case_structure:all",
        "model_key": None,
        "model_type": None,
        "technique_slug": None,
        "selection_source": None,
        "selection_key": None,
        "scope_key": None,
        "input_mode": "direct",
        "upstream_entities": [
            {
                "skill": "spec-analysis",
                "entity_type": "authority",
                "entity_ref": "SPEC-001",
                "content": {"title": "Checkout contract"},
            }
        ],
        "upstream_runtime_units": [],
        "static_data_versions": {},
        "authority_refs": [],
        "reference_refs": [],
    }


def run(value: dict, *, meta: dict | None = None) -> dict:
    runtime_metadata = meta or metadata()
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        input=json.dumps(
            {"metadata": runtime_metadata, "input": value}, ensure_ascii=False
        ).encode(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=REPO_ROOT,
        check=False,
    )
    if result.stderr:
        raise AssertionError(result.stderr.decode())
    return json.loads(result.stdout)


def run_workflow(value: dict) -> dict:
    result = subprocess.run(
        [sys.executable, str(WORKFLOW_SCRIPT)],
        input=json.dumps(value, ensure_ascii=False).encode(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=REPO_ROOT,
        check=False,
    )
    if result.stderr:
        raise AssertionError(result.stderr.decode())
    return json.loads(result.stdout)


def verify_evidence(value: dict, result: dict, *, meta: dict | None = None) -> dict:
    runtime_metadata = meta or metadata()
    artifact = "".join(
        (
            runtime.render_runtime_input("test-case-design", runtime_metadata, value),
            runtime.render_runtime_result("test-case-design", result),
            runtime.render_machine_entities(
                "test-case-design", result["payload"]["entities"]
            ),
        )
    )
    return runtime.verify_runtime_evidence(
        {
            "operation": "verify_runtime_evidence",
            "skill": "test-case-design",
            "normalized_skill_input": value,
            "artifact_markdown": artifact,
            "previous_artifact_markdown": None,
            "partial_rerun": False,
        }
    )


def render_artifact(
    value: dict,
    result: dict,
    meta: dict,
    source_entities: list[dict],
    test_case_entities: list[dict],
) -> str:
    blocks = [
        runtime.render_runtime_input("test-case-design", meta, value),
        runtime.render_runtime_result("test-case-design", result),
    ]
    grouped: dict[str, list[dict]] = {"test-case-design": test_case_entities}
    for entity in source_entities:
        grouped.setdefault(entity["skill"], []).append(entity)
    for skill, entities in sorted(grouped.items()):
        blocks.append(runtime.render_machine_entities(skill, entities))
    return "".join(blocks)


def valid_input() -> dict:
    return {
        "test_conditions": [
            {
                "tcn_id": "TCN-001",
                "tr_refs": ["TR-001"],
                "priority": "中",
                "scope_refs": [],
            }
        ],
        "coverage_items": [
            {
                "ci_id": "TCN-001-CI01",
                "tcn_id": "TCN-001",
                "model_key": "ep-001",
                "priority": "中",
                "authority_refs": ["SPEC-001"],
                "source_kind": "runtime_target",
                "execution": {"input": {"role": "admin"}},
                "semantic_item_key": None,
                "semantic_item_text": None,
                "semantic_source_targets": [],
                "test_data_requirement_refs": ["data:role"],
                "scope_refs": [],
            }
        ],
        "environment_requirements": [
            {
                "requirement_key": "ENV-001",
                "environment_key": "web",
                "dimension_key": "browser",
                "operator": "eq",
                "value": {"type": "string", "value": "chromium"},
            }
        ],
        "test_data_requirements": [
            {
                "data_ref": "data:role",
                "requirement_key": "role",
                "environment_key": None,
                "dimension_key": "role",
                "operator": "eq",
                "value": {"type": "string", "value": "admin"},
                "source_model_key": "ep-001",
                "source_target_versions": [],
            }
        ],
        "test_cases": [
            {
                "draft_key": "tc-admin",
                "identity_action": "new",
                "reuse_id": None,
                "title_or_purpose": "管理者ロールを確認する",
                "tr_refs": ["TR-001"],
                "tcn_refs": ["TCN-001"],
                "ci_refs": ["TCN-001-CI01"],
                "environment_requirement_refs": ["ENV-001"],
                "test_data_requirement_refs": ["data:role"],
                "priority": "中",
                "priority_override_reason": None,
                "preconditions": ["対象環境を準備する"],
                "test_data": ["role=admin"],
                "steps": [{"number": 1, "text": "管理者として操作する"}],
                "expected_results": [
                    {
                        "number": 1,
                        "text": "管理者向け結果が表示される",
                        "authority_refs": ["SPEC-001"],
                    }
                ],
                "postconditions_or_cleanup": ["作成データを削除する"],
            }
        ],
        "dispositions": [],
        "previous_tc_ids": [],
        "update_scope_tc_ids": [],
        "inactive_tc_ids": [],
        "inactive_tc_history": [],
        "zero_scope_terminal": False,
    }


class CaseStructureRuntimeTests(unittest.TestCase):
    def test_case_expected_result_matches_current_formal_candidate(self) -> None:
        value = valid_input()
        candidates = [
            {
                "candidate_ref": "ER-001",
                "text": "注文状態が確定済みになる",
                "authority_refs": ["SPEC-001"],
                "observation_method": "current order readback",
                "side_effects": "在庫確保イベントを1件発行",
                "revision": "fd1.1",
            },
            {
                "candidate_ref": "ER-002",
                "text": "注文状態が保留になる",
                "authority_refs": ["SPEC-001"],
                "observation_method": "current order readback",
                "side_effects": "在庫確保イベントを発行しない",
                "revision": "fd1.1",
            },
        ]
        value["test_conditions"][0].update(
            {
                "item_ref": "TI-001",
                "condition_ref": "COND-001",
                "formal_design_ref": "FD-001",
                "formal_design_revision": 1,
                "expected_result_candidate_refs": ["ER-001", "ER-002"],
                "expected_result_candidates": candidates,
                "test_level": "integration",
                "test_level_source": "approved_architecture",
                "test_level_source_ref": "ARCH-001",
            }
        )
        value["test_cases"][0]["expected_results"] = [
            {
                "number": 1,
                "text": "注文状態が確定済みになる",
                "authority_refs": ["SPEC-001"],
                "candidate_ref": "ER-001",
                "observation_method": "current order readback",
                "side_effects": "在庫確保イベントを1件発行",
                "candidate_revision": "fd1.1",
            }
        ]
        result = run(value)
        self.assertEqual(result["runtime_status"], "ok", result)
        self.assertEqual(result["result_status"], "ready", result)
        tc = next(
            row for row in result["payload"]["entities"] if row["entity_type"] == "tc"
        )
        self.assertEqual(
            tc["content"]["expected_results"][0]["candidate_ref"], "ER-001"
        )

        value["test_cases"][0]["expected_results"][0]["side_effects"] = "副作用なし"
        mismatched = run(value)
        self.assertEqual(mismatched["runtime_status"], "invalid_input", mismatched)

    def test_formal_candidate_refs_require_candidate_payloads(self) -> None:
        value = valid_input()
        value["test_conditions"][0].update(
            {
                "item_ref": "TI-001",
                "condition_ref": "COND-001",
                "formal_design_ref": "FD-001",
                "formal_design_revision": 1,
                "expected_result_candidate_refs": ["ER-001"],
                "test_level": "system",
                "test_level_source": "default",
                "test_level_source_ref": "default-policy",
            }
        )
        value["test_cases"][0]["expected_results"] = [
            {
                "number": 1,
                "text": "result one",
                "authority_refs": ["SPEC-001"],
                "candidate_ref": "ER-001",
                "observation_method": "readback",
                "side_effects": "none",
                "candidate_revision": "fd1.1",
            }
        ]

        result = run(value)

        self.assertEqual(result["runtime_status"], "invalid_input", result)
        self.assertIn("candidate本文", result["issues"][0]["message"])

    def test_expected_result_requires_current_authority(self) -> None:
        no_authority = valid_input()
        no_authority["test_cases"][0]["expected_results"][0]["authority_refs"] = []
        result = run(no_authority)
        self.assertEqual(result["runtime_status"], "invalid_input")

        unknown_authority = valid_input()
        unknown_authority["test_cases"][0]["expected_results"][0]["authority_refs"] = [
            "SPEC-UNKNOWN"
        ]
        result = run(unknown_authority)
        self.assertEqual(result["runtime_status"], "invalid_input")

    def test_case_scope_is_derived_from_tcn_and_ci_and_inactive_id_reactivates(
        self,
    ) -> None:
        value = valid_input()
        value["test_conditions"][0]["scope_refs"] = ["SCOPE-001"]
        value["coverage_items"][0]["scope_refs"] = ["SCOPE-001"]
        first = run(value)
        self.assertEqual(first["runtime_status"], "ok", first)
        entity = next(
            row for row in first["payload"]["entities"] if row["entity_type"] == "tc"
        )
        self.assertEqual(entity["content"]["scope_refs"], ["SCOPE-001"])
        self.assertEqual(
            first["payload"]["tc_id_state"][0]["scope_refs"], ["SCOPE-001"]
        )

        blocked_value = valid_input()
        blocked_value.update(
            {
                "test_conditions": [],
                "coverage_items": [],
                "environment_requirements": [],
                "test_data_requirements": [],
                "test_cases": [],
                "previous_tc_ids": first["payload"]["tc_id_state"],
                "inactive_tc_ids": ["TC-001"],
                "inactive_tc_history": [entity],
            }
        )
        blocked = run(blocked_value)
        self.assertEqual(blocked["runtime_status"], "ok", blocked)
        self.assertEqual(blocked["payload"]["tc_id_state"][0]["status"], "inactive")
        self.assertEqual(blocked["payload"]["entities"], [])

        active_value = valid_input()
        active_value["test_conditions"][0]["scope_refs"] = ["SCOPE-001"]
        active_value["coverage_items"][0]["scope_refs"] = ["SCOPE-001"]
        active_value["test_cases"][0].update(
            {"identity_action": "reuse", "reuse_id": "TC-001"}
        )
        active_value.update(
            {
                "previous_tc_ids": blocked["payload"]["tc_id_state"],
                "update_scope_tc_ids": ["TC-001"],
                "inactive_tc_history": blocked["payload"]["inactive_tc_history"],
            }
        )
        reactivated = run(active_value)
        self.assertEqual(reactivated["runtime_status"], "ok", reactivated)
        self.assertEqual(reactivated["payload"]["tc_id_map"][0]["tc_id"], "TC-001")
        self.assertEqual(reactivated["payload"]["inactive_tc_history"], [])

    def test_zero_scope_terminal_deletes_previous_inactive_tc(self) -> None:
        value = valid_input()
        entity = runtime.make_machine_entity(
            "test-case-design",
            "tc",
            "TC-001",
            {"tc_id": "TC-001", "scope_refs": ["SCOPE-001"]},
        )
        value.update(
            {
                "test_conditions": [],
                "coverage_items": [],
                "environment_requirements": [],
                "test_data_requirements": [],
                "test_cases": [],
                "previous_tc_ids": [
                    {
                        "tc_id": "TC-001",
                        "status": "inactive",
                        "scope_refs": ["SCOPE-001"],
                    }
                ],
                "update_scope_tc_ids": ["TC-001"],
                "inactive_tc_history": [entity],
                "zero_scope_terminal": True,
            }
        )
        result = run(value)
        self.assertEqual(result["runtime_status"], "ok", result)
        self.assertEqual(result["payload"]["tc_id_state"][0]["status"], "deleted")
        self.assertEqual(result["payload"]["tc_id_state"][0]["scope_refs"], [])
        self.assertEqual(result["payload"]["entities"], [])
        self.assertEqual(result["payload"]["inactive_tc_history"], [])

    def test_ci_machine_content_is_materialized_to_stable_tc(self) -> None:
        value = valid_input()
        result = run(value)
        self.assertEqual(result["runtime_status"], "ok")
        self.assertEqual(result["result_status"], "ready")
        self.assertEqual(
            result["payload"]["tc_id_map"],
            [{"draft_key": "tc-admin", "tc_id": "TC-001", "identity_action": "new"}],
        )
        entity = result["payload"]["entities"][0]
        self.assertEqual(entity["entity_type"], "tc")
        self.assertEqual(entity["content"]["ci_refs"], ["TCN-001-CI01"])
        self.assertTrue(verify_evidence(value, result)["valid"])

    def test_current_ci_without_case_or_disposition_is_unresolved(self) -> None:
        value = valid_input()
        value["test_cases"] = []
        result = run(value)

        self.assertEqual(result["runtime_status"], "ok", result)
        self.assertEqual(result["result_status"], "unresolved", result)
        self.assertTrue(
            any(
                issue["violation_type"] == "coverage_item_not_closed"
                and issue["ci_id"] == "TCN-001-CI01"
                and issue["blocking"] is True
                for issue in result["issues"]
            ),
            result,
        )
        self.assertTrue(verify_evidence(value, result)["valid"])

        false_ready = json.loads(json.dumps(result))
        false_ready["result_status"] = "ready"
        false_ready["issues"] = []
        false_ready["payload"]["violations"] = []
        rejected = verify_evidence(value, false_ready)
        self.assertFalse(rejected["valid"], rejected)
        self.assertTrue(
            any(
                issue["issue_type"] == "ready_coverage_item_not_closed"
                for issue in rejected["issues"]
            ),
            rejected,
        )

        old_ready = json.loads(json.dumps(result))
        old_ready["result_status"] = "ready"
        old_ready["issues"] = []
        old_ready["payload"]["violations"] = []
        old_ready["generator_implementation_fingerprint"] = "sha256:" + "0" * 64
        rejected_old = verify_evidence(value, old_ready)
        self.assertFalse(rejected_old["valid"], rejected_old)
        self.assertTrue(
            any(
                issue["issue_type"] == "stale_generator_implementation"
                for issue in rejected_old["issues"]
            ),
            rejected_old,
        )

    def test_malformed_closure_ci_reference_returns_invalid_evidence(self) -> None:
        value = valid_input()
        value["test_cases"] = []
        result = run(value)
        self.assertEqual(result["result_status"], "unresolved", result)
        result["payload"]["violations"][0]["ci_id"] = []

        checked = verify_evidence(value, result)

        self.assertFalse(checked["valid"], checked)
        self.assertTrue(
            any(
                issue["issue_type"] == "ready_test_case_revalidation_failed"
                and "closure CI reference is invalid" in issue.get("message", "")
                for issue in checked["issues"]
            ),
            checked,
        )

    def test_disposition_can_close_current_ci_without_a_test_case(self) -> None:
        value = valid_input()
        complete_drafts = json.loads(json.dumps(value["test_cases"]))
        tcn = runtime.make_machine_entity(
            "test-condition-design",
            "tcn",
            "TCN-001",
            {
                "tcn_id": "TCN-001",
                "tr_refs": ["TR-001"],
                "priority": 2,
                "scope_refs": [],
            },
        )
        ci = runtime.make_machine_entity(
            "test-condition-design",
            "ci",
            "TCN-001-CI01",
            value["coverage_items"][0] | {"ci_id": "TCN-001-CI01"},
            model_key="ep-001",
        )
        authority = runtime.make_machine_entity(
            "spec-analysis", "authority", "SPEC-001", {"title": "Checkout contract"}
        )
        requirement = runtime.make_machine_entity(
            "test-requirement-design",
            "tr",
            "TR-001",
            {"text": "checkout completes", "scope_refs": []},
        )
        data_requirement = runtime.make_machine_entity(
            "test-condition-design",
            "test_data_requirement",
            "data:role",
            value["test_data_requirements"][0],
        )
        environment = runtime.make_machine_entity(
            "test-analysis",
            "environment_requirement",
            "ENV-001",
            value["environment_requirements"][0]
            | {"source_model_key": None, "source_target_versions": []},
        )
        current_entities = [
            requirement,
            tcn,
            ci,
            authority,
            data_requirement,
            environment,
        ]
        current_metadata = metadata()
        current_metadata["input_mode"] = "artifact"
        current_metadata["upstream_entities"] = [
            {
                "skill": entity["skill"],
                "entity_type": entity["entity_type"],
                "entity_ref": entity["entity_ref"],
                "content": entity["content"],
            }
            for entity in current_entities
        ]
        value["coverage_items"] = [ci]
        value["test_cases"] = []
        value["dispositions"] = [
            {
                "upstream_entity": {
                    key: ci[key]
                    for key in (
                        "skill",
                        "entity_type",
                        "entity_ref",
                        "content_fingerprint",
                    )
                },
                "handling": "対象外",
                "reason": "The current specification excludes this item.",
                "authority_refs": ["SPEC-001"],
                "covered_by_entity": None,
            }
        ]

        result = run(value, meta=current_metadata)

        self.assertEqual(result["runtime_status"], "ok", result)
        self.assertEqual(result["result_status"], "ready", result)
        self.assertEqual(result["payload"]["test_cases"], [])
        self.assertEqual(len(result["payload"]["dispositions"]), 1)
        self.assertFalse(
            any(
                issue["violation_type"] == "coverage_item_not_closed"
                for issue in result["issues"]
            ),
            result,
        )

        double_closed = json.loads(json.dumps(value))
        double_closed["test_cases"] = complete_drafts
        overlapping = run(double_closed, meta=current_metadata)
        self.assertEqual(overlapping["runtime_status"], "ok", overlapping)
        self.assertEqual(overlapping["result_status"], "unresolved", overlapping)
        self.assertTrue(
            any(
                issue["violation_type"] == "coverage_item_closed_twice"
                and issue["ci_id"] == "TCN-001-CI01"
                for issue in overlapping["issues"]
            ),
            overlapping,
        )

    def test_partial_rerun_counts_only_verified_complete_carried_ci_closure(
        self,
    ) -> None:
        base = valid_input()
        ci_one = runtime.make_machine_entity(
            "test-condition-design",
            "ci",
            "TCN-001-CI01",
            base["coverage_items"][0] | {"ci_id": "TCN-001-CI01"},
            model_key="ep-001",
        )
        ci_two = runtime.make_machine_entity(
            "test-condition-design",
            "ci",
            "TCN-001-CI02",
            {
                **base["coverage_items"][0],
                "ci_id": "TCN-001-CI02",
                "execution": {"input": {"role": "user"}},
            },
            model_key="ep-001",
        )
        tcn = runtime.make_machine_entity(
            "test-condition-design",
            "tcn",
            "TCN-001",
            {
                "tcn_id": "TCN-001",
                "tr_refs": ["TR-001"],
                "priority": 2,
                "scope_refs": [],
            },
        )
        tr = runtime.make_machine_entity(
            "test-requirement-design",
            "tr",
            "TR-001",
            {"text": "checkout completes", "scope_refs": []},
        )
        authority = runtime.make_machine_entity(
            "spec-analysis", "authority", "SPEC-001", {"title": "Checkout contract"}
        )
        environment = runtime.make_machine_entity(
            "test-analysis",
            "environment_requirement",
            "ENV-001",
            base["environment_requirements"][0]
            | {"source_model_key": None, "source_target_versions": []},
        )
        data_requirement = runtime.make_machine_entity(
            "test-condition-design",
            "test_data_requirement",
            "data:role",
            base["test_data_requirements"][0],
        )
        source_entities = [
            tcn,
            ci_one,
            ci_two,
            tr,
            authority,
            environment,
            data_requirement,
        ]
        current_metadata = metadata()
        current_metadata["input_mode"] = "artifact"
        current_metadata["upstream_entities"] = [
            {
                "skill": entity["skill"],
                "entity_type": entity["entity_type"],
                "entity_ref": entity["entity_ref"],
                "content": entity["content"],
            }
            for entity in source_entities
        ]

        first_case = json.loads(json.dumps(base["test_cases"][0]))
        second_case = json.loads(json.dumps(first_case))
        second_case.update(
            {
                "draft_key": "tc-user",
                "title_or_purpose": "利用者ロールを確認する",
                "ci_refs": ["TCN-001-CI02"],
                "test_data": ["role=admin"],
                "steps": [{"number": 1, "text": "利用者として操作する"}],
                "expected_results": [
                    {
                        "number": 1,
                        "text": "利用者向け結果が表示される",
                        "authority_refs": ["SPEC-001"],
                    }
                ],
            }
        )
        previous_input = json.loads(json.dumps(base))
        previous_input.update(
            {
                "coverage_items": [ci_one, ci_two],
                "environment_requirements": [environment],
                "test_data_requirements": [data_requirement],
                "test_cases": [first_case, second_case],
            }
        )
        previous_result = run(previous_input, meta=current_metadata)
        self.assertEqual(previous_result["result_status"], "ready", previous_result)
        previous_artifact = render_artifact(
            previous_input,
            previous_result,
            current_metadata,
            source_entities,
            previous_result["payload"]["entities"],
        )

        partial_input = json.loads(json.dumps(previous_input))
        current_case = json.loads(json.dumps(second_case))
        current_case.update({"identity_action": "reuse", "reuse_id": "TC-002"})
        partial_input.update(
            {
                "coverage_items": [ci_two],
                "test_cases": [current_case],
                "previous_tc_ids": previous_result["payload"]["tc_id_state"],
                "update_scope_tc_ids": ["TC-002"],
            }
        )
        partial_result = run(partial_input, meta=current_metadata)
        self.assertEqual(partial_result["result_status"], "unresolved", partial_result)
        self.assertEqual(
            [row["ci_id"] for row in partial_result["payload"]["violations"]],
            ["TCN-001-CI01"],
        )
        carried_case = next(
            row
            for row in previous_result["payload"]["entities"]
            if row["entity_ref"] == "TC-001"
        )
        partial_artifact = render_artifact(
            partial_input,
            partial_result,
            current_metadata,
            source_entities,
            [carried_case, *partial_result["payload"]["entities"]],
        )
        checked = runtime.verify_runtime_evidence(
            {
                "operation": "verify_runtime_evidence",
                "skill": "test-case-design",
                "normalized_skill_input": partial_input,
                "artifact_markdown": partial_artifact,
                "previous_artifact_markdown": previous_artifact,
                "partial_rerun": True,
            }
        )
        self.assertTrue(checked["valid"], checked)
        self.assertIn(
            ("test-case-design", "tc", "TC-001"),
            {
                (row["skill"], row["entity_type"], row["entity_ref"])
                for row in checked["current_structure_state"]["carry_forward_entities"]
            },
        )
        self.assertFalse(
            any(
                issue["issue_type"] == "ready_coverage_item_not_closed"
                for issue in checked["issues"]
            ),
            checked,
        )
        effective_partial_result = checked["current_structure_state"][
            "runtime_results"
        ][0]["result"]
        self.assertEqual(effective_partial_result["result_status"], "ready")

        full_ci_input = json.loads(json.dumps(partial_input))
        full_ci_input["coverage_items"] = [ci_one, ci_two]
        full_ci_result = run(full_ci_input, meta=current_metadata)
        self.assertEqual(full_ci_result["result_status"], "unresolved", full_ci_result)
        self.assertEqual(
            [row["ci_id"] for row in full_ci_result["payload"]["violations"]],
            ["TCN-001-CI01"],
        )
        full_ci_artifact = render_artifact(
            full_ci_input,
            full_ci_result,
            current_metadata,
            source_entities,
            [carried_case, *full_ci_result["payload"]["entities"]],
        )
        full_ci_checked = runtime.verify_runtime_evidence(
            {
                "operation": "verify_runtime_evidence",
                "skill": "test-case-design",
                "normalized_skill_input": full_ci_input,
                "artifact_markdown": full_ci_artifact,
                "previous_artifact_markdown": previous_artifact,
                "partial_rerun": True,
            }
        )
        self.assertTrue(full_ci_checked["valid"], full_ci_checked)
        effective_result = full_ci_checked["current_structure_state"][
            "runtime_results"
        ][0]["result"]
        self.assertEqual(effective_result["result_status"], "ready")
        self.assertEqual(effective_result["payload"]["violations"], [])
        self.assertEqual(effective_result["issues"], [])

        incomplete_current_input = json.loads(json.dumps(full_ci_input))
        incomplete_current_input["test_cases"][0]["expected_results"] = []
        incomplete_current_result = run(incomplete_current_input, meta=current_metadata)
        self.assertEqual(incomplete_current_result["result_status"], "unresolved")
        incomplete_current_artifact = render_artifact(
            incomplete_current_input,
            incomplete_current_result,
            current_metadata,
            source_entities,
            [carried_case, *incomplete_current_result["payload"]["entities"]],
        )
        incomplete_current_checked = runtime.verify_runtime_evidence(
            {
                "operation": "verify_runtime_evidence",
                "skill": "test-case-design",
                "normalized_skill_input": incomplete_current_input,
                "artifact_markdown": incomplete_current_artifact,
                "previous_artifact_markdown": previous_artifact,
                "partial_rerun": True,
            }
        )
        self.assertTrue(incomplete_current_checked["valid"], incomplete_current_checked)
        incomplete_effective_result = incomplete_current_checked[
            "current_structure_state"
        ]["runtime_results"][0]["result"]
        self.assertEqual(incomplete_effective_result["result_status"], "unresolved")
        self.assertEqual(
            {
                row["violation_type"]
                for row in incomplete_effective_result["payload"]["violations"]
            },
            {"test_case_expected_results_missing"},
        )

        finalized_artifact = render_artifact(
            full_ci_input,
            effective_result,
            current_metadata,
            source_entities,
            [carried_case, *full_ci_result["payload"]["entities"]],
        )
        finalized_checked = runtime.verify_runtime_evidence(
            {
                "operation": "verify_runtime_evidence",
                "skill": "test-case-design",
                "normalized_skill_input": full_ci_input,
                "artifact_markdown": finalized_artifact,
                "previous_artifact_markdown": previous_artifact,
                "partial_rerun": True,
            }
        )
        self.assertTrue(finalized_checked["valid"], finalized_checked)
        self.assertEqual(
            finalized_checked["current_structure_state"]["runtime_results"][0][
                "result"
            ]["result_status"],
            "ready",
        )

        workflow_input = json.loads(json.dumps(full_ci_input))
        workflow_input["upstream_entities"] = [
            {
                "skill": entity["skill"],
                "entity_type": entity["entity_type"],
                "entity_ref": entity["entity_ref"],
            }
            for entity in source_entities
        ]
        workflow_runtime_row = runtime._runtime_unit_result_row(effective_result)
        workflow_metadata = {
            "envelope_version": "1",
            "skill": "qa-workflow",
            "runtime_contract_version": "runtime-v2",
            "generator_contract_version": "workflow-runtime-v2",
            "runtime_unit_key": "artifact:workflow_runtime:all",
            "model_key": None,
            "model_type": None,
            "technique_slug": None,
            "selection_source": None,
            "selection_key": None,
            "scope_key": "all",
            "input_mode": "artifact",
            "upstream_entities": [],
            "upstream_runtime_units": [],
            "static_data_versions": {},
            "authority_refs": [],
            "reference_refs": [],
        }
        requested_scope = {
            "skill": "test-case-design",
            "target": None,
            "execution_range": None,
            "requirement": "required",
        }
        workflow_request = {
            "metadata": workflow_metadata,
            "input": {
                "workflow_ref": "00000000-0000-4000-8000-000000000042",
                "requested_scopes": [requested_scope],
                "started_requested_scopes": [requested_scope],
                "workflow_scopes": [
                    {
                        "skill": "test-case-design",
                        "target": None,
                        "execution_range": None,
                        "input_mode": "artifact",
                        "normalized_input": workflow_input,
                        "current_structure_state": finalized_checked[
                            "current_structure_state"
                        ],
                    }
                ],
                "runtime_units": [workflow_runtime_row],
                "current_runtime_units": [workflow_runtime_row],
                "current_entities": [
                    *source_entities,
                    carried_case,
                    *full_ci_result["payload"]["entities"],
                ],
                "unsupported_item_closures": [],
            },
        }
        workflow_result = run_workflow(workflow_request)
        self.assertEqual(workflow_result["result_status"], "ready", workflow_result)
        self.assertTrue(workflow_result["payload"]["can_complete"], workflow_result)

        carried_only_input = json.loads(json.dumps(previous_input))
        carried_only_input.update(
            {
                "coverage_items": [ci_one],
                "test_cases": [],
                "previous_tc_ids": previous_result["payload"]["tc_id_state"],
                "update_scope_tc_ids": [],
            }
        )
        carried_only_result = run(carried_only_input, meta=current_metadata)
        self.assertEqual(
            carried_only_result["result_status"], "unresolved", carried_only_result
        )
        empty_current_coverage_input = json.loads(json.dumps(carried_only_input))
        empty_current_coverage_input["coverage_items"] = []
        empty_current_coverage_result = run(
            empty_current_coverage_input, meta=current_metadata
        )
        self.assertEqual(
            empty_current_coverage_result["result_status"],
            "unresolved",
            empty_current_coverage_result,
        )
        self.assertEqual(
            {
                row["ci_id"]
                for row in empty_current_coverage_result["payload"]["violations"]
            },
            {"TCN-001-CI01", "TCN-001-CI02"},
        )
        carried_only_artifact = render_artifact(
            carried_only_input,
            carried_only_result,
            current_metadata,
            source_entities,
            previous_result["payload"]["entities"],
        )
        carried_only_checked = runtime.verify_runtime_evidence(
            {
                "operation": "verify_runtime_evidence",
                "skill": "test-case-design",
                "normalized_skill_input": carried_only_input,
                "artifact_markdown": carried_only_artifact,
                "previous_artifact_markdown": previous_artifact,
                "partial_rerun": True,
            }
        )
        self.assertTrue(carried_only_checked["valid"], carried_only_checked)
        self.assertEqual(
            carried_only_checked["current_structure_state"]["runtime_results"][0][
                "result"
            ]["result_status"],
            "ready",
        )

        incomplete_case = json.loads(json.dumps(first_case))
        incomplete_case["steps"] = []
        incomplete_input = json.loads(json.dumps(previous_input))
        incomplete_input["test_cases"] = [incomplete_case, second_case]
        incomplete_previous_result = run(incomplete_input, meta=current_metadata)
        incomplete_previous_artifact = render_artifact(
            incomplete_input,
            incomplete_previous_result,
            current_metadata,
            source_entities,
            incomplete_previous_result["payload"]["entities"],
        )
        incomplete_carried_case = next(
            row
            for row in incomplete_previous_result["payload"]["entities"]
            if row["entity_ref"] == "TC-001"
        )
        incomplete_partial_artifact = render_artifact(
            partial_input,
            effective_partial_result,
            current_metadata,
            source_entities,
            [incomplete_carried_case, *partial_result["payload"]["entities"]],
        )
        unresolved_incomplete_partial_artifact = render_artifact(
            partial_input,
            partial_result,
            current_metadata,
            source_entities,
            [incomplete_carried_case, *partial_result["payload"]["entities"]],
        )
        unresolved_incomplete_carry = runtime.verify_runtime_evidence(
            {
                "operation": "verify_runtime_evidence",
                "skill": "test-case-design",
                "normalized_skill_input": partial_input,
                "artifact_markdown": unresolved_incomplete_partial_artifact,
                "previous_artifact_markdown": incomplete_previous_artifact,
                "partial_rerun": True,
            }
        )
        self.assertTrue(
            unresolved_incomplete_carry["valid"], unresolved_incomplete_carry
        )
        incomplete_carry_result = unresolved_incomplete_carry[
            "current_structure_state"
        ]["runtime_results"][0]["result"]
        self.assertEqual(incomplete_carry_result["result_status"], "unresolved")
        self.assertTrue(
            any(
                row["violation_type"] == "test_case_steps_missing"
                and row["entity_ref"] == "TC-001"
                for row in incomplete_carry_result["payload"]["violations"]
            ),
            incomplete_carry_result,
        )
        self.assertFalse(
            any(
                row["violation_type"] == "coverage_item_not_closed"
                for row in incomplete_carry_result["payload"]["violations"]
            ),
            incomplete_carry_result,
        )

        rejected_carry = runtime.verify_runtime_evidence(
            {
                "operation": "verify_runtime_evidence",
                "skill": "test-case-design",
                "normalized_skill_input": partial_input,
                "artifact_markdown": incomplete_partial_artifact,
                "previous_artifact_markdown": incomplete_previous_artifact,
                "partial_rerun": True,
            }
        )
        self.assertFalse(rejected_carry["valid"], rejected_carry)
        self.assertTrue(
            any(
                issue["issue_type"] == "ready_test_case_content_incomplete"
                and issue["entity_ref"] == "TC-001"
                and issue["field"] == "steps"
                for issue in rejected_carry["issues"]
            ),
            rejected_carry,
        )

    def test_empty_steps_or_expected_results_are_unresolved(self) -> None:
        cases = (
            ("steps", "test_case_steps_missing"),
            ("expected_results", "test_case_expected_results_missing"),
        )
        for field, violation_type in cases:
            with self.subTest(field=field):
                value = valid_input()
                value["test_cases"][0][field] = []
                result = run(value)

                self.assertEqual(result["runtime_status"], "ok", result)
                self.assertEqual(result["result_status"], "unresolved", result)
                self.assertTrue(
                    any(
                        issue["violation_type"] == violation_type
                        and issue["blocking"] is True
                        for issue in result["issues"]
                    ),
                    result,
                )
                self.assertEqual(
                    [row["entity_type"] for row in result["payload"]["entities"]],
                    ["tc"],
                )
                self.assertTrue(verify_evidence(value, result)["valid"])

                false_ready = json.loads(json.dumps(result))
                false_ready["result_status"] = "ready"
                false_ready["issues"] = []
                false_ready["payload"]["violations"] = []
                rejected = verify_evidence(value, false_ready)
                self.assertFalse(rejected["valid"], rejected)
                self.assertTrue(
                    any(
                        issue["issue_type"] == "ready_test_case_content_incomplete"
                        and issue["field"] == field
                        for issue in rejected["issues"]
                    ),
                    rejected,
                )

    def test_tc_dependency_freshness_tracks_each_explicit_machine_entity_ref(
        self,
    ) -> None:
        value = valid_input()
        source_entities = [
            runtime.make_machine_entity(
                "test-requirement-design",
                "tr",
                "TR-001",
                {"text": "checkout completes", "scope_refs": []},
            ),
            runtime.make_machine_entity(
                "test-condition-design",
                "tcn",
                "TCN-001",
                {
                    "tcn_id": "TCN-001",
                    "tr_refs": ["TR-001"],
                    "priority": 2,
                    "scope_refs": [],
                },
            ),
            runtime.make_machine_entity(
                "test-analysis",
                "environment_requirement",
                "ENV-001",
                value["environment_requirements"][0]
                | {"source_model_key": None, "source_target_versions": []},
            ),
            runtime.make_machine_entity(
                "test-condition-design",
                "test_data_requirement",
                "data:role",
                value["test_data_requirements"][0],
            ),
            runtime.make_machine_entity(
                "test-condition-design",
                "ci",
                "TCN-001-CI01",
                value["coverage_items"][0] | {"ci_id": "TCN-001-CI01"},
                model_key="ep-001",
            ),
            runtime.make_machine_entity(
                "spec-analysis", "authority", "SPEC-001", {"title": "Checkout contract"}
            ),
        ]
        ci_01 = next(row for row in source_entities if row["entity_type"] == "ci")
        ci_02 = runtime.make_machine_entity(
            "test-condition-design",
            "ci",
            "TCN-001-CI02",
            {
                **ci_01["content"],
                "ci_id": "TCN-001-CI02",
                "execution": {"input": {"role": "user"}},
            },
            model_key="ep-001",
        )
        source_entities.append(ci_02)
        value["coverage_items"] = [
            next(row for row in source_entities if row["entity_type"] == "ci")
        ]
        value["coverage_items"].append(ci_02)
        value["environment_requirements"] = [
            next(
                row
                for row in source_entities
                if row["entity_type"] == "environment_requirement"
            )
        ]
        value["test_data_requirements"] = [
            next(
                row
                for row in source_entities
                if row["entity_type"] == "test_data_requirement"
            )
        ]
        current_meta = metadata()
        current_meta["input_mode"] = "artifact"
        current_meta["upstream_entities"] = [
            {
                "skill": row["skill"],
                "entity_type": row["entity_type"],
                "entity_ref": row["entity_ref"],
                "content": row["content"],
            }
            for row in source_entities
        ]
        value["dispositions"] = [
            {
                "upstream_entity": {
                    key: ci_02[key]
                    for key in (
                        "skill",
                        "entity_type",
                        "entity_ref",
                        "content_fingerprint",
                    )
                },
                "handling": "重複",
                "reason": "covered by the first CI",
                "authority_refs": ["SPEC-001"],
                "covered_by_entity": {
                    key: ci_01[key]
                    for key in (
                        "skill",
                        "entity_type",
                        "entity_ref",
                        "content_fingerprint",
                    )
                },
            }
        ]
        result = run(value, meta=current_meta)
        self.assertEqual(result["result_status"], "ready", result)
        self.assertTrue(verify_evidence(value, result, meta=current_meta)["valid"])
        tc = next(
            row for row in result["payload"]["entities"] if row["entity_type"] == "tc"
        )
        expected = {
            ("test-requirement-design", "tr", "TR-001"),
            ("test-condition-design", "tcn", "TCN-001"),
            ("test-condition-design", "ci", "TCN-001-CI01"),
            ("test-analysis", "environment_requirement", "ENV-001"),
            ("test-condition-design", "test_data_requirement", "data:role"),
            ("spec-analysis", "authority", "SPEC-001"),
        }
        actual = {
            (row["skill"], row["entity_type"], row["entity_ref"])
            for row in tc["upstream_entity_dependencies"]
        }
        self.assertEqual(actual, expected)
        disposition = next(
            row
            for row in result["payload"]["entities"]
            if row["entity_type"] == "disposition"
        )
        self.assertEqual(
            disposition["content"]["covered_by_entity"],
            {
                key: ci_01[key]
                for key in (
                    "skill",
                    "entity_type",
                    "entity_ref",
                    "content_fingerprint",
                )
            },
        )
        self.assertEqual(
            {
                (row["skill"], row["entity_type"], row["entity_ref"])
                for row in disposition["upstream_entity_dependencies"]
            },
            {
                ("test-condition-design", "ci", "TCN-001-CI01"),
                ("test-condition-design", "ci", "TCN-001-CI02"),
                ("spec-analysis", "authority", "SPEC-001"),
            },
        )
        runtime_units = {
            (
                "test-case-design",
                "artifact:case_structure:all",
            ): runtime.runtime_unit_row(result)
        }
        unrelated_authority = runtime.make_machine_entity(
            "spec-analysis", "authority", "SPEC-OTHER", {"title": "unrelated"}
        )
        unrelated_tc = runtime.make_machine_entity(
            "test-case-design",
            "tc",
            "TC-002",
            {"tc_id": "TC-002"},
            upstream_entity_dependencies=[
                runtime.machine_entity_dependency(unrelated_authority)
            ],
            runtime_dependencies=[
                {
                    "skill": "test-case-design",
                    "runtime_unit_key": "artifact:case_structure:all",
                    "generation_fingerprint": result["generation_fingerprint"],
                }
            ],
        )
        fresh = runtime.evaluate_entity_freshness(
            source_entities + [unrelated_authority, tc, unrelated_tc], runtime_units
        )
        status_by_ref = {
            row["entity_ref"]: row["freshness_status"]
            for row in fresh
            if row["entity_type"] == "tc"
        }
        self.assertEqual(status_by_ref, {"TC-001": "current", "TC-002": "current"})

        for identity in sorted(expected):
            with self.subTest(changed_identity=identity):
                changed = []
                for row in source_entities:
                    row_identity = (row["skill"], row["entity_type"], row["entity_ref"])
                    if row_identity == identity:
                        row = runtime.make_machine_entity(
                            row["skill"],
                            row["entity_type"],
                            row["entity_ref"],
                            {**row["content"], "changed": True},
                            model_key=row["model_key"],
                        )
                    changed.append(row)
                status = {
                    row["entity_ref"]: row["freshness_status"]
                    for row in runtime.evaluate_entity_freshness(
                        changed + [unrelated_authority, tc, unrelated_tc], runtime_units
                    )
                    if row["entity_type"] == "tc"
                }
                self.assertEqual(status, {"TC-001": "stale", "TC-002": "current"})

        status = {
            row["entity_ref"]: row["freshness_status"]
            for row in runtime.evaluate_entity_freshness(
                source_entities + [unrelated_authority, tc, unrelated_tc], runtime_units
            )
            if row["entity_type"] == "tc"
        }
        self.assertEqual(status, {"TC-001": "current", "TC-002": "current"})

    def test_artifact_mode_does_not_treat_tcn_summary_as_current_entity(self) -> None:
        value = valid_input()
        current_meta = metadata()
        current_meta["input_mode"] = "artifact"
        # CI and requirements are present, but the current TCN Machine Entity is not.
        current_meta["upstream_entities"] = []
        result = run(value, meta=current_meta)
        self.assertEqual(result["runtime_status"], "invalid_input")

    def test_scope_reuse_and_deleted_state_are_deterministic(self) -> None:
        value = valid_input()
        value["previous_tc_ids"] = [
            {"tc_id": "TC-001", "status": "active", "scope_refs": []},
            {"tc_id": "TC-002", "status": "deleted", "scope_refs": []},
        ]
        value["update_scope_tc_ids"] = ["TC-001"]
        value["test_cases"][0]["identity_action"] = "reuse"
        value["test_cases"][0]["reuse_id"] = "TC-001"
        result = run(value)
        self.assertEqual(result["runtime_status"], "ok")
        self.assertEqual(
            result["payload"]["tc_id_state"],
            [
                {"tc_id": "TC-001", "status": "active", "scope_refs": []},
                {"tc_id": "TC-002", "status": "deleted", "scope_refs": []},
            ],
        )

    def test_conflicting_test_data_is_unresolved(self) -> None:
        value = valid_input()
        value["test_data_requirements"].append(
            {
                "data_ref": "data:role-other",
                "requirement_key": "role-other",
                "environment_key": None,
                "dimension_key": "role",
                "operator": "eq",
                "value": {"type": "string", "value": "user"},
                "source_model_key": "ep-001",
                "source_target_versions": [],
            }
        )
        value["coverage_items"].append(
            {
                "ci_id": "TCN-001-CI02",
                "tcn_id": "TCN-001",
                "model_key": "ep-001",
                "priority": "中",
                "authority_refs": [],
                "source_kind": "runtime_target",
                "execution": {"input": {"role": "user"}},
                "semantic_item_key": None,
                "semantic_item_text": None,
                "semantic_source_targets": [],
                "test_data_requirement_refs": ["data:role-other"],
                "scope_refs": [],
            }
        )
        value["test_cases"][0]["ci_refs"].append("TCN-001-CI02")
        result = run(value)
        self.assertEqual(result["runtime_status"], "ok")
        self.assertEqual(result["result_status"], "unresolved")
        self.assertTrue(
            any(
                issue["violation_type"] == "test_data_conflict"
                for issue in result["issues"]
            )
        )

    def test_tc_rechecks_environment_intersection_by_key(self) -> None:
        value = valid_input()
        value["environment_requirements"] = [
            {
                "requirement_key": "ENV-001",
                "environment_key": "web",
                "dimension_key": "browser",
                "operator": "range",
                "minimum": {"type": "integer", "value": 1},
                "maximum": {"type": "integer", "value": 3},
                "minimum_inclusive": True,
                "maximum_inclusive": True,
            },
            {
                "requirement_key": "ENV-002",
                "environment_key": "web",
                "dimension_key": "browser",
                "operator": "range",
                "minimum": {"type": "integer", "value": 3},
                "maximum": {"type": "integer", "value": 5},
                "minimum_inclusive": False,
                "maximum_inclusive": True,
            },
            {
                "requirement_key": "ENV-003",
                "environment_key": "mobile",
                "dimension_key": "browser",
                "operator": "eq",
                "value": {"type": "string", "value": "webkit"},
            },
        ]
        value["test_cases"][0]["environment_requirement_refs"] = [
            "ENV-001",
            "ENV-002",
            "ENV-003",
        ]
        result = run(value)
        self.assertEqual(result["result_status"], "unresolved")
        self.assertTrue(
            any(
                issue["violation_type"] == "environment_requirement_conflict"
                and issue["environment_key"] == "web"
                for issue in result["issues"]
            )
        )


if __name__ == "__main__":
    unittest.main()
