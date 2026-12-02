from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests" / "skills" / "runtime"))

import context_artifact_store  # noqa: E402
import context_artifacts as contracts  # noqa: E402
import test_context_artifacts as fixtures  # noqa: E402


class ContextArtifactStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "artifacts"
        self.root.mkdir()
        self.store = context_artifact_store.DirectoryArtifactStore(self.root)

    def test_three_artifact_kinds_round_trip_as_ordinary_json(self) -> None:
        artifacts = [
            ("context-signal-batch", fixtures.build_batch()),
            ("context-rule-candidate", fixtures.build_candidate()),
            ("context-synthesis-run", fixtures.build_run()),
        ]
        for kind, artifact in artifacts:
            with self.subTest(kind=kind):
                saved = self.store.write(kind, artifact)
                self.assertEqual(saved["status"], "stored")
                current = self.store.read(artifact["artifact_ref"])
                self.assertEqual(current, saved["readback"])
                self.assertEqual(
                    (self.root / artifact["artifact_ref"]).read_text(encoding="utf-8"),
                    contracts.canonical_bytes(artifact).decode("utf-8"),
                )
                self.assertEqual(
                    self.store.list(kind)["artifacts"],
                    [
                        {
                            "artifact_ref": artifact["artifact_ref"],
                            "revision": current["revision"],
                            "sha256": current["sha256"],
                        }
                    ],
                )
                self.assertFalse((self.root / kind / ".history").exists())
        self.assertFalse(
            any(path.name.endswith(".lock") for path in self.root.rglob("*"))
        )

    def test_immutable_signal_batch_is_idempotent_and_rejects_changed_content(
        self,
    ) -> None:
        batch = fixtures.build_batch()
        first = self.store.write("context-signal-batch", batch)
        replay = self.store.write("context-signal-batch", batch)
        self.assertEqual(first["status"], "stored")
        self.assertEqual(replay["status"], "reused")

        changed = fixtures.build_batch()
        changed["signals"][0]["fact_summary"] += " A changed observation."
        changed["signals"][0]["signal_content_hash"] = contracts.signal_content_hash(
            changed["signals"][0]
        )
        # Keep the identity stable while changing the immutable body.
        changed["artifact_ref"] = batch["artifact_ref"]
        result = self.store.write("context-signal-batch", changed)
        self.assertEqual(
            result, {"status": "conflict", "reason": "immutable_batch_conflict"}
        )
        self.assertEqual(self.store.read(batch["artifact_ref"]), first["readback"])

    def test_candidate_and_run_updates_replace_current_json_without_history(
        self,
    ) -> None:
        candidate = fixtures.build_candidate()
        initial = self.store.write("context-rule-candidate", candidate)["readback"]
        updated = dict(candidate)
        updated["rule_statement"] = "Updated rule statement."
        updated = contracts.validate_artifact(updated, "context-rule-candidate")
        result = self.store.write("context-rule-candidate", updated)
        self.assertEqual(result["status"], "stored")
        self.assertNotEqual(initial["sha256"], result["readback"]["sha256"])
        self.assertNotEqual(initial["revision"], result["readback"]["revision"])
        with self.assertRaises(context_artifact_store.StoreError):
            self.store.read(candidate["artifact_ref"], initial["revision"])
        self.assertEqual(self.store.read(candidate["artifact_ref"]), result["readback"])

        run = fixtures.build_run()
        first_run = self.store.write("context-synthesis-run", run)["readback"]
        completed = dict(run)
        completed["result_summary"] = {
            "status": "blocked_incomplete",
            "zero_change_reason": None,
            "unresolved_and_handoff_refs": ["UNRESOLVED-1"],
        }
        completed = contracts.validate_artifact(completed, "context-synthesis-run")
        updated_run = self.store.write("context-synthesis-run", completed)["readback"]
        self.assertNotEqual(first_run["sha256"], updated_run["sha256"])
        self.assertEqual(self.store.read(run["artifact_ref"]), updated_run)

    def test_atomic_replace_failure_keeps_last_saved_artifact(self) -> None:
        candidate = fixtures.build_candidate()
        first = self.store.write("context-rule-candidate", candidate)["readback"]
        changed = dict(candidate)
        changed["rule_statement"] = "Candidate update."
        changed = contracts.validate_artifact(changed, "context-rule-candidate")
        with patch(
            "context_artifact_store.os.replace", side_effect=OSError("injected")
        ):
            with self.assertRaises(context_artifact_store.StoreError):
                self.store.write("context-rule-candidate", changed)
        self.assertEqual(self.store.read(candidate["artifact_ref"]), first)

    def test_distinct_artifacts_save_independently(self) -> None:
        first = fixtures.build_candidate()
        second = fixtures.build_candidate(role="admin")
        self.assertEqual(
            self.store.write("context-rule-candidate", first)["status"], "stored"
        )
        self.assertEqual(
            self.store.write("context-rule-candidate", second)["status"], "stored"
        )
        self.assertEqual(len(self.store.list("context-rule-candidate")["artifacts"]), 2)

    def test_paths_and_invalid_artifacts_are_rejected(self) -> None:
        with self.assertRaises(context_artifact_store.StoreError):
            self.store.read("context-rule-candidate/../outside.json")
        with self.assertRaises(contracts.ContractError):
            self.store.write("context-rule-candidate", {"artifact_ref": "wrong"})

        candidate = fixtures.build_candidate()
        outside = Path(self.temp.name) / "outside.json"
        outside.write_text("{}", encoding="utf-8")
        destination = self.root / candidate["artifact_ref"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            destination.symlink_to(outside)
        except OSError as exc:
            self.skipTest(f"file symlink is unavailable: {exc}")
        with self.assertRaises(context_artifact_store.StoreError):
            self.store.write("context-rule-candidate", candidate)
        self.assertEqual(outside.read_text(encoding="utf-8"), "{}")

    def test_symlinked_root_is_rejected(self) -> None:
        link = Path(self.temp.name) / "root-link"
        try:
            link.symlink_to(self.root, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"directory symlink is unavailable: {exc}")
        with self.assertRaises(context_artifact_store.StoreError):
            context_artifact_store.DirectoryArtifactStore(link)

    def test_cli_write_and_current_readback(self) -> None:
        artifact = fixtures.build_batch()
        request = {
            "operation": "write",
            "root": str(self.root),
            "kind": "context-signal-batch",
            "artifact": artifact,
        }
        first = context_artifact_store.handle(request)
        self.assertEqual(first["status"], "stored")
        read = context_artifact_store.handle(
            {
                "operation": "read",
                "root": str(self.root),
                "artifact_ref": artifact["artifact_ref"],
                "revision": first["readback"]["revision"],
            }
        )
        self.assertEqual(read["status"], "current")
        self.assertEqual(read["readback"], first["readback"])
        self.assertEqual(
            context_artifact_store.handle(
                {
                    "operation": "history",
                    "root": str(self.root),
                    "artifact_ref": artifact["artifact_ref"],
                }
            )["status"],
            "blocked",
        )

    def test_cli_write_blocks_on_post_write_readback_mismatch(self) -> None:
        artifact = fixtures.build_batch()
        request = {
            "operation": "write",
            "root": str(self.root),
            "kind": "context-signal-batch",
            "artifact": artifact,
        }
        with patch.object(
            context_artifact_store.DirectoryArtifactStore,
            "read",
            return_value={"content": "different"},
        ) as read:
            result = context_artifact_store.handle(request)

        self.assertEqual(
            result,
            {"status": "blocked", "reason": "artifact_readback_mismatch"},
        )
        read.assert_called_once_with(artifact["artifact_ref"])


if __name__ == "__main__":
    unittest.main()
