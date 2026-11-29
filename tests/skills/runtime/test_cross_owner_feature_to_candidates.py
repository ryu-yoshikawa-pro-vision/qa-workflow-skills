"""Feature inventory JSON readback into the item and condition owners."""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for skill in ("feature-analysis", "test-item-analysis", "test-condition-analysis"):
    sys.path.insert(0, str(ROOT / "skills" / skill / "scripts"))
sys.path.insert(0, str(ROOT / "tests" / "skills" / "runtime"))

from condition_candidates import run as run_conditions  # noqa: E402
from feature_registry import candidate_handoff, persist_snapshot  # noqa: E402
from item_candidates import run as run_items  # noqa: E402
from test_feature_registry import fixture  # noqa: E402

ARTIFACT_REF = "qa/features/feature-registry.json"


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


class FeatureToCandidateHandoffTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        git(self.root, "init", "-q")
        git(self.root, "config", "user.email", "qa@example.invalid")
        git(self.root, "config", "user.name", "QA")
        (self.root / "README.md").write_text("baseline\n", encoding="utf-8")
        git(self.root, "add", "README.md")
        git(self.root, "commit", "-qm", "baseline")

        source = self.root / "src"
        source.mkdir()
        (source / "auth.py").write_text("def access(): return True\n", encoding="utf-8")
        git(self.root, "add", "src")
        git(self.root, "commit", "-qm", "source change")
        self.base = git(self.root, "rev-parse", "HEAD^")
        self.head = git(self.root, "rev-parse", "HEAD")

    def _code_registry(self, *, extra_file: bool = False) -> tuple[dict, list[dict]]:
        if extra_file:
            (self.root / "src" / "unmapped.py").write_text(
                "def untracked_coverage(): pass\n", encoding="utf-8"
            )
            git(self.root, "add", "src/unmapped.py")
            git(self.root, "commit", "-qm", "unmapped code change")
            self.head = git(self.root, "rev-parse", "HEAD")
        request = fixture()
        snapshot = request["snapshot"]
        snapshot["project_ref"] = "Sample"
        snapshot["artifact_ref"] = ARTIFACT_REF
        snapshot["source_revision"] = self.head
        snapshot["sources"][0]["revision"] = self.head
        snapshot["changes"][0].update(
            before_revision=self.base,
            after_revision=self.head,
            locator="src/auth.py",
        )
        snapshot["history"][0]["revision"] = self.head
        request["observed_head_revision"] = self.head
        evidence = [
            {
                "source_id": "SRC-001",
                "repository_root": str(self.root),
                "authorized_root": str(self.root),
                "base_sha": self.base,
                "head_sha": self.head,
            }
        ]
        return request, evidence

    def _save_and_read(self, *, extra_file: bool = False) -> tuple[dict, dict]:
        request, evidence = self._code_registry(extra_file=extra_file)
        saved = persist_snapshot(
            request,
            root=self.root,
            artifact_ref=ARTIFACT_REF,
            git_inventory_requests=evidence,
        )
        return saved, request

    def test_snapshot_write_does_not_follow_predictable_temporary_symlink(self) -> None:
        target = self.root / ARTIFACT_REF
        target.parent.mkdir(parents=True)
        outside = self.root.parent / f"{self.root.name}-protected.txt"
        outside.write_text("protected\n", encoding="utf-8")
        self.addCleanup(lambda: outside.unlink(missing_ok=True))
        temporary_link = target.with_name(target.name + ".tmp")
        try:
            temporary_link.symlink_to(outside)
        except OSError as exc:
            self.skipTest(f"symlink creation is unavailable: {exc}")
        self.addCleanup(lambda: temporary_link.unlink(missing_ok=True))

        saved, _ = self._save_and_read()

        self.assertEqual(saved["status"], "stored", saved)
        self.assertEqual(outside.read_text(encoding="utf-8"), "protected\n")
        self.assertTrue(temporary_link.is_symlink())
        self.assertTrue(target.is_file())

    def item_request(self, handoff: dict) -> dict:
        feature_ids = [
            row["id"] for row in handoff["feature_inventory"]["snapshot"]["features"]
        ]
        return {
            "operation": "materialize",
            "scope": "Sample",
            "artifact_ref": "qa/items/candidates.json",
            "feature_inventory": handoff["feature_inventory"],
            "source_refs": [handoff["feature_ref"]],
            "previous_artifact": None,
            "candidates": [
                {
                    "candidate_key": "auth-access",
                    "identity_action": "new",
                    "item_id": None,
                    "related_item_ids": [],
                    "reason": "feature inventory source",
                    "name": "auth access",
                    "description": "access control target",
                    "kind": "api",
                    "status": "implemented",
                    "parent_item_refs": [],
                    "feature_refs": [feature_ids[0]],
                    "evidence_refs": [handoff["feature_ref"]],
                }
            ],
            "retirements": [],
        }

    def test_saved_json_snapshot_is_accepted_by_both_candidate_owners(self) -> None:
        saved, _ = self._save_and_read()
        self.assertEqual(saved["status"], "stored", saved)
        handoff = candidate_handoff(
            root=self.root,
            artifact_ref=ARTIFACT_REF,
            previous_snapshot=None,
            observed_head_revision=self.head,
        )
        self.assertIn(handoff["status"], {"complete", "incomplete"}, handoff)
        self.assertEqual(handoff["feature_ref"]["artifact_ref"], ARTIFACT_REF)
        self.assertEqual(
            handoff["feature_ref"]["content_hash"], saved["snapshot_sha256"]
        )
        self.assertTrue(run_items(self.item_request(handoff))["valid"])

        request = self.item_request(handoff)
        feature_id = request["candidates"][0]["feature_refs"][0]
        conditions = run_conditions(
            {
                **{key: value for key, value in request.items() if key != "candidates"},
                "artifact_ref": "qa/conditions/candidates.json",
                "candidates": [
                    {
                        "candidate_key": "auth-required",
                        "identity_action": "new",
                        "condition_id": None,
                        "related_condition_ids": [],
                        "reason": "feature inventory source",
                        "name": "authentication required",
                        "intent": "verify access requires authentication",
                        "kind": "authorization",
                        "applicable_item_kinds": ["api"],
                        "feature_refs": [feature_id],
                        "item_refs": [],
                        "authority_refs": [],
                        "evidence_refs": [handoff["feature_ref"]],
                        "candidate_state": "unconfirmed",
                        "unknowns": ["authority not yet resolved"],
                    }
                ],
            }
        )
        self.assertTrue(conditions["valid"], conditions)

    def test_handoff_revalidates_source_revision_and_inventory(self) -> None:
        saved, _ = self._save_and_read()
        self.assertEqual(saved["status"], "stored", saved)
        stale = candidate_handoff(
            root=self.root,
            artifact_ref=ARTIFACT_REF,
            previous_snapshot=None,
            observed_head_revision="f" * 40,
        )
        self.assertEqual(stale["status"], "blocked")
        self.assertIn("analysis_stale", stale["reasons"])

        request, evidence = self._code_registry(extra_file=True)
        blocked = persist_snapshot(
            request,
            root=self.root,
            artifact_ref="qa/features/unmapped.json",
            git_inventory_requests=evidence,
        )
        self.assertEqual(blocked["status"], "blocked", blocked)
        self.assertTrue(
            any("git_coverage_not_verified" in reason for reason in blocked["reasons"])
        )
        self.assertFalse((self.root / "qa/features/unmapped.json").exists())

    def test_update_compares_real_previous_file_and_rejects_unsafe_ref(self) -> None:
        saved, request = self._save_and_read()
        self.assertEqual(saved["status"], "stored", saved)
        previous = copy.deepcopy(request["snapshot"])
        update = copy.deepcopy(request)
        update["previous_snapshot"] = previous
        update["snapshot"]["previous_artifact_revision"] = previous["artifact_revision"]
        update["snapshot"]["artifact_revision"] = "art-v2"
        update["snapshot"]["operation_id"] = "op-v2"
        update["snapshot"]["event"] = "analysis_update"
        update["snapshot"]["event_basis"] = {
            "source_revision": self.head,
            "evidence_ref": "review/current-source",
        }
        tampered = copy.deepcopy(previous)
        tampered["features"][0]["name"] = "Tampered"
        target = self.root / ARTIFACT_REF
        target.write_text(
            json.dumps(
                tampered, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ),
            encoding="utf-8",
        )
        result = persist_snapshot(
            update,
            root=self.root,
            artifact_ref=ARTIFACT_REF,
            git_inventory_requests=self._code_registry()[1],
        )
        self.assertEqual(result["status"], "blocked")
        self.assertIn("previous_snapshot_not_current", result["reasons"])

        unsafe = persist_snapshot(
            update,
            root=self.root,
            artifact_ref="../outside.json",
            git_inventory_requests=self._code_registry()[1],
        )
        self.assertEqual(unsafe["status"], "blocked")
        self.assertIn("artifact_ref_unsafe", unsafe["reasons"])


if __name__ == "__main__":
    unittest.main()
