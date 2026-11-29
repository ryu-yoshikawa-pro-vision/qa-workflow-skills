from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT_DIR = Path(__file__).resolve().parents[3] / "skills" / "qa-workflow" / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))
import artifact_graph  # noqa: E402

WORKFLOW_REF = "00000000-0000-4000-8000-000000000016"


class QaWorkflowBaselineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        initial = artifact_graph.create_workflow_state(
            self.root,
            WORKFLOW_REF,
            {"last_completed_qa_workflow_artifact": None, "marker": "before"},
        )
        self.assertEqual(initial["status"], "created")

    def commit(self, marker: str = "after", markdown: str = "# QA workflow\n") -> dict:
        return artifact_graph.commit_qa_workflow_baseline_local(
            self.root,
            WORKFLOW_REF,
            {"last_completed_qa_workflow_artifact": None, "marker": marker},
            markdown,
        )

    def test_commit_binds_verified_snapshot_and_supports_exact_read(self) -> None:
        result = self.commit()
        self.assertEqual(result["status"], "committed")
        self.assertEqual(result["artifact_ref"], f"qa-workflow-local:{WORKFLOW_REF}")
        digest = hashlib.sha256(b"# QA workflow\n").hexdigest()
        self.assertEqual(result["artifact_revision"], f"sha256:{digest}")

        state_path = artifact_graph.canonical_state_path(self.root, WORKFLOW_REF)
        document = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertEqual(
            document["state"]["last_completed_qa_workflow_artifact"],
            {
                "artifact_ref": f"qa-workflow-local:{WORKFLOW_REF}",
                "artifact_revision": f"sha256:{digest}",
                "artifact_sha256": digest,
            },
        )
        historical = artifact_graph.read_qa_workflow_artifact_revision_local(
            self.root,
            WORKFLOW_REF,
            result["artifact_ref"],
            result["artifact_revision"],
        )
        self.assertEqual(historical["status"], "current")
        self.assertEqual(historical["artifact_markdown"], "# QA workflow\n")

    def test_retry_is_idempotent(self) -> None:
        first = self.commit()
        replay = self.commit()
        self.assertEqual(first["status"], "committed")
        self.assertEqual(replay["status"], "committed_replay")
        self.assertEqual(first["artifact_revision"], replay["artifact_revision"])

    def test_new_verified_snapshot_replaces_binding_and_keeps_old_snapshot(
        self,
    ) -> None:
        first = self.commit()
        second_markdown = "# Updated QA workflow\n"
        second = self.commit("updated", second_markdown)
        self.assertEqual(second["status"], "committed")
        state = artifact_graph.read_workflow_state(self.root, WORKFLOW_REF)
        self.assertEqual(
            state["state"]["last_completed_qa_workflow_artifact"]["artifact_revision"],
            second["artifact_revision"],
        )
        old = artifact_graph.read_qa_workflow_artifact_revision_local(
            self.root, WORKFLOW_REF, first["artifact_ref"], first["artifact_revision"]
        )
        self.assertEqual(old["artifact_markdown"], "# QA workflow\n")

    def test_snapshot_publish_then_state_replace_failure_keeps_last_good_binding(
        self,
    ) -> None:
        first = self.commit()
        state_path = artifact_graph.canonical_state_path(self.root, WORKFLOW_REF)
        before = json.loads(state_path.read_text(encoding="utf-8"))
        old_binding = before["state"]["last_completed_qa_workflow_artifact"]
        candidate_markdown = "# Candidate after committed baseline\n"
        candidate_digest = hashlib.sha256(
            candidate_markdown.encode("utf-8")
        ).hexdigest()

        with patch(
            "artifact_graph.os.replace", side_effect=OSError("injected failure")
        ):
            failed = artifact_graph.commit_qa_workflow_baseline_local(
                self.root,
                WORKFLOW_REF,
                {"last_completed_qa_workflow_artifact": None, "marker": "candidate"},
                candidate_markdown,
            )

        self.assertEqual(
            failed, {"status": "blocked", "reason": "workflow_state_replace_failed"}
        )
        candidate_snapshot = (
            self.root
            / "artifacts"
            / WORKFLOW_REF
            / "qa-workflow"
            / f"{candidate_digest}.md"
        )
        self.assertEqual(
            candidate_snapshot.read_text(encoding="utf-8"), candidate_markdown
        )
        after = artifact_graph.read_workflow_state(self.root, WORKFLOW_REF)
        self.assertEqual(after["status"], "current")
        self.assertEqual(
            after["state"]["last_completed_qa_workflow_artifact"], old_binding
        )
        old = artifact_graph.read_qa_workflow_artifact_revision_local(
            self.root, WORKFLOW_REF, first["artifact_ref"], first["artifact_revision"]
        )
        self.assertEqual(old["status"], "current")

    def test_commit_rejects_symlink_root_and_state_paths(self) -> None:
        root_link = self.root / "root-link"
        try:
            root_link.symlink_to(self.root, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"directory symlink is unavailable: {exc}")
        result = artifact_graph.commit_qa_workflow_baseline_local(
            root_link,
            WORKFLOW_REF,
            {"last_completed_qa_workflow_artifact": None},
            "# Candidate\n",
        )
        self.assertEqual(result["status"], "blocked")

        state_path = artifact_graph.canonical_state_path(self.root, WORKFLOW_REF)
        target = self.root / "state-target.json"
        target.write_bytes(state_path.read_bytes())
        state_path.unlink()
        try:
            state_path.symlink_to(target)
        except OSError as exc:
            self.skipTest(f"file symlink is unavailable: {exc}")
        result = artifact_graph.commit_qa_workflow_baseline_local(
            self.root,
            WORKFLOW_REF,
            {"last_completed_qa_workflow_artifact": None},
            "# Candidate\n",
        )
        self.assertEqual(result["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
