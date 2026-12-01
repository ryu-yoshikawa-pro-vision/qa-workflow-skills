from __future__ import annotations

import json
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "skills" / "qa-workflow" / "scripts"))

import artifact_graph  # noqa: E402


class WorkflowStateJsonTests(unittest.TestCase):
    def test_create_update_and_resume_use_one_json_envelope(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "qa" / "state"
            workflow_ref = str(uuid.uuid4())
            initial = {
                "requested_scopes": [{"skill": "test-analysis"}],
                "completed_scopes": [],
            }
            created = artifact_graph.create_workflow_state(root, workflow_ref, initial)
            self.assertEqual(created["status"], "created")
            path = artifact_graph.canonical_state_path(root, workflow_ref)
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(set(saved), {"workflow_ref", "schema_version", "state"})
            self.assertEqual(saved["state"], initial)

            updated_state = {**initial, "completed_scopes": ["test-analysis"]}
            updated = artifact_graph.write_workflow_state(
                root, workflow_ref, updated_state
            )
            self.assertEqual(updated["status"], "written")
            resumed = artifact_graph.read_workflow_state(root, workflow_ref)
            self.assertEqual(resumed["status"], "current")
            self.assertEqual(resumed["state"], updated_state)
            self.assertEqual(list(root.iterdir()), [path])

    def test_invalid_state_envelopes_are_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            workflow_ref = str(uuid.uuid4())
            path = artifact_graph.canonical_state_path(root, workflow_ref)
            invalid_documents = (
                [],
                {
                    "workflow_ref": workflow_ref,
                    "schema_version": "2",
                    "state": {},
                },
                {
                    "workflow_ref": workflow_ref,
                    "schema_version": "1",
                    "state": [],
                },
            )
            for document in invalid_documents:
                with self.subTest(document=document):
                    path.write_text(json.dumps(document), encoding="utf-8")
                    result = artifact_graph.read_workflow_state(root, workflow_ref)
                    self.assertEqual(result["status"], "blocked")
                    self.assertEqual(result["reason"], "workflow_state_unreadable")

    def test_non_object_state_is_rejected_before_writing(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            workflow_ref = str(uuid.uuid4())
            created = artifact_graph.create_workflow_state(root, workflow_ref, [])
            updated = artifact_graph.write_workflow_state(root, workflow_ref, [])
            self.assertEqual(created["status"], "blocked")
            self.assertEqual(updated["status"], "blocked")
            self.assertEqual(list(root.iterdir()), [])

    def test_symlinked_state_root_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            target = base / "target"
            target.mkdir()
            root_link = base / "state-link"
            try:
                root_link.symlink_to(target, target_is_directory=True)
            except OSError as exc:
                self.skipTest(f"directory symlink is unavailable: {exc}")
            result = artifact_graph.create_workflow_state(
                root_link, str(uuid.uuid4()), {"requested_scopes": []}
            )
            self.assertEqual(result["status"], "blocked")
            self.assertEqual(list(target.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
