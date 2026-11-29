from __future__ import annotations

import sys
import unittest
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[3] / "skills"
sys.path.insert(0, str(SKILL_ROOT / "project-context" / "scripts"))
from project_context import TEMPLATE, handle  # noqa: E402


def context() -> str:
    return TEMPLATE.read_text(encoding="utf-8").replace(
        "- プロジェクト:", "- プロジェクト: Sample"
    )


def decision(action: str, *, reuse_id: str | None = None, draft: str | None = None):
    return {
        "draft_key": draft,
        "identity_action": action,
        "reuse_id": reuse_id,
        "cells": {
            "確定内容": "認証動作",
            "状態": "有効",
            "決定根拠": "spec/auth.md#session-timeout",
            "影響範囲": "認証画面",
            "関係": "独立",
            "関連仕様根拠ID": ["SPEC-001"],
            "置換先ID": [],
            "備考": "",
        },
    }


class ProjectContextOwnerTests(unittest.TestCase):
    def test_existing_context_is_validated_only_for_requested_fields(self) -> None:
        output = handle(
            {"operation": "inspect", "markdown": context(), "required_keys": []}
        )
        self.assertEqual(output["status"], "current", output)
        self.assertIn("qa.workflow_state_root", output["fields"])

        missing = handle(
            {
                "operation": "inspect",
                "markdown": context(),
                "required_keys": ["qa.workflow_state_root"],
            }
        )
        self.assertEqual(missing["status"], "incomplete")
        self.assertEqual(
            missing["required"]["missing_keys"], ["qa.workflow_state_root"]
        )

    def test_blank_template_cannot_be_current(self) -> None:
        result = handle(
            {
                "operation": "inspect",
                "markdown": TEMPLATE.read_text(encoding="utf-8"),
                "required_keys": [],
            }
        )
        self.assertEqual(result["status"], "blocked")

    def test_new_context_needs_no_discovery_or_placement_record(self) -> None:
        result = handle({"operation": "prepare-create", "project_name": "Sample"})
        self.assertEqual(result["status"], "draft", result)
        self.assertIn("- プロジェクト: Sample", result["artifact_markdown"])
        self.assertEqual(set(result), {"status", "artifact_markdown"})

    def test_create_keeps_only_supplied_facts(self) -> None:
        result = handle(
            {
                "operation": "prepare-create",
                "project_name": "Sample",
                "section_updates": {"2": "- 既知の根拠: docs/spec-1"},
            }
        )
        self.assertEqual(result["status"], "draft", result)
        self.assertIn("- 既知の根拠: docs/spec-1", result["artifact_markdown"])
        self.assertIn("qa.feature_source_refs", result["artifact_markdown"])

    def test_section_edit_preserves_stable_fields_and_dec_asm(self) -> None:
        original = context()
        result = handle(
            {
                "operation": "prepare-sections",
                "markdown": original,
                "section_updates": {"2": "確認済みの仕様ref: docs/spec.md"},
            }
        )
        self.assertEqual(result["status"], "draft", result)
        self.assertEqual(result["changed_sections"], ["2"])
        self.assertIn("qa.workflow_state_root", result["artifact_markdown"])
        self.assertEqual(
            original.split("## 12.")[1].split("## 14.")[0],
            result["artifact_markdown"].split("## 12.")[1].split("## 14.")[0],
        )
        self.assertNotIn("expected_revision", result)

    def test_section_edit_rejects_id_tables_and_injected_headings(self) -> None:
        base = {"operation": "prepare-sections", "markdown": context()}
        self.assertEqual(
            handle({**base, "section_updates": {"12": "replacement"}})["status"],
            "blocked",
        )
        self.assertEqual(
            handle({**base, "section_updates": {"2": "replacement\n## 3. injected"}})[
                "status"
            ],
            "blocked",
        )

    def test_registered_fields_update_without_store_metadata(self) -> None:
        updates = {
            "qa.feature_source_refs": "source/repo@sha\nsource/spec@revision",
            "qa.feature_artifact_root": "qa/features",
        }
        result = handle(
            {"operation": "prepare-update", "markdown": context(), "updates": updates}
        )
        self.assertEqual(result["status"], "draft", result)
        self.assertEqual(result["changed_keys"], sorted(updates))
        inspected = handle(
            {
                "operation": "inspect",
                "markdown": result["artifact_markdown"],
                "required_keys": sorted(updates),
            }
        )
        self.assertEqual(inspected["status"], "current", inspected)
        self.assertEqual(
            inspected["fields"]["qa.feature_source_refs"]["value"],
            ["source/repo@sha", "source/spec@revision"],
        )
        self.assertNotIn("expected_revision", result)

    def test_update_rejects_unknown_keys_markers_and_unsafe_paths(self) -> None:
        markdown = context()
        for update in (
            {"qa.not_a_registered_field": "value"},
            {"qa.workflow_state_root": "<!-- fake -->"},
            {"qa.workflow_state_root": "../outside"},
        ):
            result = handle(
                {"operation": "prepare-update", "markdown": markdown, "updates": update}
            )
            self.assertEqual(result["status"], "blocked", update)

    def test_dec_asm_ids_are_allocated_and_history_is_preserved(self) -> None:
        original = context().replace(
            "## 13. 仮定", "決定事項の根拠メモ。\n\n## 13. 仮定"
        )
        result = handle(
            {
                "operation": "prepare-ids",
                "markdown": original,
                "artifact_mode": "create",
                "decisions": [decision("new", draft="auth")],
                "assumptions": [],
            }
        )
        self.assertEqual(result["status"], "draft", result)
        self.assertEqual(
            result["allocated_ids"], [{"draft_key": "auth", "stable_id": "DEC-001"}]
        )
        self.assertIn("決定事項の根拠メモ。", result["artifact_markdown"])

        updated = handle(
            {
                "operation": "prepare-ids",
                "markdown": result["artifact_markdown"],
                "artifact_mode": "update",
                "decisions": [
                    decision("reuse", reuse_id="DEC-001"),
                    decision("new", draft="session-expiry"),
                ],
                "assumptions": [],
            }
        )
        self.assertEqual(updated["status"], "draft", updated)
        self.assertEqual(
            updated["allocated_ids"],
            [{"draft_key": "session-expiry", "stable_id": "DEC-002"}],
        )

    def test_legacy_placement_and_discovery_operations_are_not_supported(self) -> None:
        for operation in ("discover", "placement", "prepare-placement"):
            result = handle({"operation": operation})
            self.assertEqual(result["status"], "blocked")
            self.assertEqual(result["reason"], "operation_invalid")


if __name__ == "__main__":
    unittest.main()
