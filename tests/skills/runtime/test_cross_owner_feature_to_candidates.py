"""Feature inventory JSON readback into the item and condition owners."""

from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
for skill in ("feature-analysis", "test-item-analysis", "test-condition-analysis"):
    sys.path.insert(0, str(ROOT / "skills" / skill / "scripts"))
sys.path.insert(0, str(ROOT / "tests" / "skills" / "runtime"))

from candidate_support import ContractError  # noqa: E402
from condition_candidates import run as run_conditions  # noqa: E402
from feature_registry import (  # noqa: E402
    _artifact_path,
    candidate_handoff,
    persist_snapshot,
)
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
        if saved["status"] == "stored":
            request["snapshot"] = json.loads(
                (self.root / ARTIFACT_REF).read_text(encoding="utf-8")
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

    def _population_handoff(
        self,
        handoff: dict,
        *,
        event: str,
        changes: list[dict],
        current_ids: list[str],
    ) -> dict:
        result = copy.deepcopy(handoff)
        inventory = result["feature_inventory"]
        snapshot = inventory["snapshot"]
        analysis = inventory["analysis"]
        snapshot["event"] = event
        if event == "analysis_update":
            snapshot["event_basis"] = {
                "source_revision": snapshot["source_revision"],
                "evidence_ref": "review/current-population",
            }
        snapshot["changes"] = changes
        snapshot["event_change_ids"] = current_ids
        current_rows = {row["id"]: row for row in changes}
        numerator = sorted(
            change_id
            for change_id in current_ids
            if change_id in current_rows
            and current_rows[change_id]["classification"]
            in {"impact", "no_impact", "out_of_scope"}
        )
        unclassified = sorted(set(current_ids) - set(numerator))
        reasons = [f"change_unclassified:{change_id}" for change_id in unclassified]
        if not current_ids:
            reasons.append("change_denominator_zero")
        analysis["status"] = "incomplete" if reasons else "complete"
        analysis["reasons"] = sorted(reasons)
        analysis["metrics"]["change_classification"] = {
            "numerator_ids": numerator,
            "denominator_ids": current_ids,
            "rate": len(numerator) / len(current_ids) if current_ids else None,
        }
        analysis["handoff"].update(
            snapshot_sha256=hashlib.sha256(
                json.dumps(
                    snapshot,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest(),
            current_change_ids=current_ids,
            impacted_feature_ids=sorted(
                {
                    feature_id
                    for change_id in current_ids
                    if change_id in current_rows
                    if current_rows[change_id]["classification"] == "impact"
                    for feature_id in current_rows[change_id]["feature_ids"]
                }
            ),
            approval_required_change_ids=sorted(
                change_id
                for change_id in current_ids
                if change_id in current_rows
                if current_rows[change_id]["classification"]
                in {"no_impact", "out_of_scope"}
            ),
            unclassified_change_ids=unclassified,
        )
        result["feature_ref"]["content_hash"] = analysis["handoff"]["snapshot_sha256"]
        self.assertEqual(current_ids, sorted(current_ids))
        return result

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

        relabeled = copy.deepcopy(handoff)
        relabeled["feature_ref"]["content_hash"] = "0" * 64
        with self.assertRaises(ValueError):
            run_items(self.item_request(relabeled))

        mismatched_revision = copy.deepcopy(handoff)
        mismatched_revision["feature_ref"]["revision"] = "art-old"
        with self.assertRaises(ValueError):
            run_conditions(
                {
                    **{
                        key: value
                        for key, value in request.items()
                        if key != "candidates"
                    },
                    "artifact_ref": "qa/conditions/candidates.json",
                    "feature_inventory": mismatched_revision["feature_inventory"],
                    "source_refs": [mismatched_revision["feature_ref"]],
                    "candidates": request["candidates"],
                }
            )

    def test_downstream_owners_reject_incomplete_reconstructible_populations(self):
        saved, _ = self._save_and_read()
        self.assertEqual(saved["status"], "stored", saved)
        handoff = candidate_handoff(
            root=self.root,
            artifact_ref=ARTIFACT_REF,
            previous_snapshot=None,
            observed_head_revision=self.head,
        )
        current = handoff["feature_inventory"]["snapshot"]["changes"][0]
        old_revision_change = copy.deepcopy(current)
        old_revision_change.update(
            id="DIF-002",
            before_revision="head-v0",
            after_revision="head-v0",
            locator="src/auth-old.py",
            evidence_ref="evidence/old-diff",
        )
        superseding_change = copy.deepcopy(current)
        superseding_change.update(
            id="DIF-002",
            evidence_ref="evidence/corrected-diff",
            supersedes_id="DIF-001",
            approval_ref="approval/reclassification",
            approval_revision="approval-r1",
        )
        invalid_cases = (
            ("missing-required", "initial", [current], []),
            ("duplicate", "initial", [current], ["DIF-001", "DIF-001"]),
            ("unknown", "initial", [current], ["DIF-999"]),
            (
                "superseded",
                "initial",
                [current, superseding_change],
                ["DIF-001"],
            ),
            (
                "historical-change-in-current-event",
                "analysis_update",
                [current, old_revision_change],
                ["DIF-001", "DIF-002"],
            ),
        )
        for name, event, changes, ids in invalid_cases:
            with self.subTest(name=name):
                forged = self._population_handoff(
                    handoff, event=event, changes=changes, current_ids=ids
                )
                self.assert_rejected(lambda: run_items(self.item_request(forged)))
                feature_ids = [
                    row["id"]
                    for row in forged["feature_inventory"]["snapshot"]["features"]
                ]
                condition_result = {
                    "operation": "materialize",
                    "scope": "Sample",
                    "artifact_ref": "qa/conditions/candidates.json",
                    "feature_inventory": forged["feature_inventory"],
                    "source_refs": [forged["feature_ref"]],
                    "previous_artifact": None,
                    "candidates": [
                        {
                            "candidate_key": "auth-access",
                            "identity_action": "new",
                            "condition_id": None,
                            "related_condition_ids": [],
                            "reason": "feature inventory source",
                            "name": "authorization access",
                            "intent": "verify current access control",
                            "kind": "api",
                            "applicable_item_kinds": ["api"],
                            "feature_refs": feature_ids,
                            "item_refs": [],
                            "authority_refs": [],
                            "evidence_refs": [forged["feature_ref"]],
                            "candidate_state": "unconfirmed",
                            "unknowns": ["formal Authority is not supplied"],
                        }
                    ],
                    "retirements": [],
                }
                self.assert_rejected(lambda: run_conditions(condition_result))

    def assert_rejected(self, operation):
        try:
            result = operation()
        except ContractError:
            return
        self.assertFalse(result["valid"], result)

    def test_unclassified_and_zero_change_populations_remain_explicit(self):
        saved, _ = self._save_and_read()
        self.assertEqual(saved["status"], "stored", saved)
        handoff = candidate_handoff(
            root=self.root,
            artifact_ref=ARTIFACT_REF,
            previous_snapshot=None,
            observed_head_revision=self.head,
        )
        unclassified = copy.deepcopy(
            handoff["feature_inventory"]["snapshot"]["changes"][0]
        )
        unclassified["classification"] = "unclassified"
        incomplete = self._population_handoff(
            handoff,
            event="initial",
            changes=[unclassified],
            current_ids=["DIF-001"],
        )
        self.assertEqual(
            incomplete["feature_inventory"]["analysis"]["handoff"][
                "current_change_ids"
            ],
            ["DIF-001"],
        )
        self.assertEqual(
            incomplete["feature_inventory"]["analysis"]["handoff"][
                "unclassified_change_ids"
            ],
            ["DIF-001"],
        )
        self.assertTrue(run_items(self.item_request(incomplete))["valid"])

        no_change = self._population_handoff(
            handoff, event="initial", changes=[], current_ids=[]
        )
        self.assertEqual(
            no_change["feature_inventory"]["analysis"]["status"], "incomplete"
        )
        self.assertEqual(
            no_change["feature_inventory"]["analysis"]["handoff"]["current_change_ids"],
            [],
        )
        self.assertTrue(run_items(self.item_request(no_change))["valid"])

    def test_updated_snapshot_reuses_one_current_change_population_downstream(
        self,
    ) -> None:
        first, request = self._save_and_read()
        self.assertEqual(first["status"], "stored", first)
        previous = copy.deepcopy(request["snapshot"])
        previous_head = self.head

        source = self.root / "src" / "auth.py"
        source.write_text(
            source.read_text(encoding="utf-8") + "def refresh(): return True\n",
            encoding="utf-8",
        )
        git(self.root, "add", "src/auth.py")
        git(self.root, "commit", "-qm", "refresh authorization behavior")
        head = git(self.root, "rev-parse", "HEAD")
        self.head = head

        update = copy.deepcopy(request)
        update["previous_snapshot"] = previous
        snapshot = update["snapshot"]
        snapshot.update(
            event="pr_update",
            source_revision=head,
            artifact_revision="art-v2",
            previous_artifact_revision=previous["artifact_revision"],
            operation_id="op-v2",
            event_basis={
                "base_sha": previous_head,
                "head_sha": head,
                "previous_head_sha": previous_head,
            },
        )
        snapshot["sources"][0]["revision"] = head
        latest_change = copy.deepcopy(snapshot["changes"][0])
        latest_change.update(
            id="DIF-002",
            before_revision=previous_head,
            after_revision=head,
            evidence_ref="evidence/diff-current",
        )
        snapshot["changes"].append(latest_change)
        update["observed_head_revision"] = head
        git_evidence = [
            {
                "source_id": "SRC-001",
                "repository_root": str(self.root),
                "authorized_root": str(self.root),
                "base_sha": previous_head,
                "head_sha": head,
                "previous_head_base_sha": previous_head,
            }
        ]
        saved = persist_snapshot(
            update,
            root=self.root,
            artifact_ref=ARTIFACT_REF,
            git_inventory_requests=git_evidence,
        )
        self.assertEqual(saved["status"], "stored", saved)
        stored = json.loads((self.root / ARTIFACT_REF).read_text(encoding="utf-8"))
        self.assertEqual(stored["event_change_ids"], ["DIF-002"])
        self.assertEqual(
            [row["id"] for row in stored["changes"]], ["DIF-001", "DIF-002"]
        )

        handoff = candidate_handoff(
            root=self.root,
            artifact_ref=ARTIFACT_REF,
            previous_snapshot=None,
            observed_head_revision=head,
        )
        self.assertIn(handoff["status"], {"complete", "incomplete"}, handoff)
        analysis = handoff["feature_inventory"]["analysis"]
        self.assertEqual(
            analysis["metrics"]["change_classification"]["denominator_ids"],
            ["DIF-002"],
        )
        self.assertEqual(analysis["handoff"]["current_change_ids"], ["DIF-002"])
        self.assertEqual(analysis["handoff"]["impacted_feature_ids"], ["FEAT-001"])

        item_request = self.item_request(handoff)
        self.assertTrue(run_items(item_request)["valid"])
        feature_id = item_request["candidates"][0]["feature_refs"][0]
        condition_request = {
            **{
                key: value for key, value in item_request.items() if key != "candidates"
            },
            "artifact_ref": "qa/conditions/candidates.json",
            "candidates": [
                {
                    "candidate_key": "auth-refresh",
                    "identity_action": "new",
                    "condition_id": None,
                    "related_condition_ids": [],
                    "reason": "current feature change",
                    "name": "authorization refresh",
                    "intent": "verify the updated authorization behavior",
                    "kind": "authorization",
                    "applicable_item_kinds": ["api"],
                    "feature_refs": [feature_id],
                    "item_refs": [],
                    "authority_refs": [],
                    "evidence_refs": [handoff["feature_ref"]],
                    "candidate_state": "unconfirmed",
                    "unknowns": ["acceptance authority not yet resolved"],
                }
            ],
        }
        self.assertTrue(run_conditions(condition_request)["valid"])

    def test_current_handoff_rejects_a_dangling_supersession_reference(self) -> None:
        saved, request = self._save_and_read()
        self.assertEqual(saved["status"], "stored", saved)
        previous = copy.deepcopy(request["snapshot"])
        update = copy.deepcopy(request)
        update["previous_snapshot"] = previous
        snapshot = update["snapshot"]
        snapshot.update(
            event="analysis_update",
            artifact_revision="art-v2",
            previous_artifact_revision=previous["artifact_revision"],
            operation_id="op-v2",
            event_basis={
                "source_revision": self.head,
                "evidence_ref": "review/current-reclassification",
            },
        )
        correction = copy.deepcopy(snapshot["changes"][0])
        correction.update(
            id="DIF-002",
            supersedes_id="DIF-001",
            classification="no_impact",
            feature_ids=[],
            reason="Reviewed current classification",
            evidence_ref="review/current-classification",
            approval_ref="approval/reclassification",
            approval_revision="approval-v2",
        )
        snapshot["changes"].append(correction)
        saved_update = persist_snapshot(
            update,
            root=self.root,
            artifact_ref=ARTIFACT_REF,
            git_inventory_requests=self._code_registry()[1],
        )
        self.assertEqual(saved_update["status"], "stored", saved_update)

        target = self.root / ARTIFACT_REF
        persisted = json.loads(target.read_text(encoding="utf-8"))
        persisted["changes"] = [
            row for row in persisted["changes"] if row["id"] != "DIF-001"
        ]
        target.write_text(
            json.dumps(
                persisted, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ),
            encoding="utf-8",
        )

        handoff = candidate_handoff(
            root=self.root,
            artifact_ref=ARTIFACT_REF,
            previous_snapshot=None,
            observed_head_revision=self.head,
        )
        self.assertEqual(handoff["status"], "blocked", handoff)
        self.assertIn(
            "change_supersession_target_missing:DIF-002:DIF-001",
            handoff["reasons"],
        )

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
        request["snapshot"]["artifact_ref"] = "qa/features/unmapped.json"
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

    def test_artifact_ref_mismatch_cannot_overwrite_or_relabel_saved_inventory(
        self,
    ) -> None:
        saved, request = self._save_and_read()
        self.assertEqual(saved["status"], "stored", saved)
        target = self.root / ARTIFACT_REF
        original_bytes = target.read_bytes()

        wrong_target = copy.deepcopy(request)
        wrong_target["snapshot"]["artifact_ref"] = "qa/features/other-registry.json"
        blocked = persist_snapshot(
            wrong_target,
            root=self.root,
            artifact_ref=ARTIFACT_REF,
            git_inventory_requests=self._code_registry()[1],
        )
        self.assertEqual(blocked["status"], "blocked", blocked)
        self.assertIn("artifact_identity_mismatch", blocked["reasons"])
        self.assertEqual(target.read_bytes(), original_bytes)

        alternate_path = self.root / "qa/features/copied-registry.json"
        alternate_path.parent.mkdir(parents=True, exist_ok=True)
        alternate_path.write_bytes(original_bytes)
        copied = candidate_handoff(
            root=self.root,
            artifact_ref="qa/features/copied-registry.json",
            previous_snapshot=None,
            observed_head_revision=self.head,
        )
        self.assertEqual(copied["status"], "blocked", copied)
        self.assertIn("artifact_identity_mismatch", copied["reasons"])

    def test_project_identity_change_is_rejected_before_update_and_downstream(
        self,
    ) -> None:
        saved, request = self._save_and_read()
        self.assertEqual(saved["status"], "stored", saved)
        previous = copy.deepcopy(request["snapshot"])
        update = copy.deepcopy(request)
        update["previous_snapshot"] = previous
        update["snapshot"].update(
            project_ref="DifferentProject",
            event="analysis_update",
            artifact_revision="art-v2",
            previous_artifact_revision=previous["artifact_revision"],
            operation_id="op-v2",
            event_basis={
                "source_revision": self.head,
                "evidence_ref": "review/project-mismatch",
            },
        )
        target = self.root / ARTIFACT_REF
        original_bytes = target.read_bytes()
        blocked = persist_snapshot(
            update,
            root=self.root,
            artifact_ref=ARTIFACT_REF,
            git_inventory_requests=self._code_registry()[1],
        )
        self.assertEqual(blocked["status"], "blocked", blocked)
        self.assertIn("project_changed", blocked["reasons"])
        self.assertEqual(target.read_bytes(), original_bytes)

        handoff = candidate_handoff(
            root=self.root,
            artifact_ref=ARTIFACT_REF,
            previous_snapshot=None,
            observed_head_revision=self.head,
        )
        item_request = self.item_request(handoff)
        bad = copy.deepcopy(handoff["feature_inventory"])
        bad["snapshot"]["project_ref"] = "DifferentProject"
        with self.assertRaises(ValueError):
            run_items({**item_request, "feature_inventory": bad})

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

    def test_existing_non_nfc_path_is_read_updated_and_kept_in_place(self) -> None:
        nfc_ref = "qa/features/が-registry.json"
        nfd_ref = unicodedata.normalize("NFD", nfc_ref)
        self.assertNotEqual(nfc_ref, nfd_ref)
        request, evidence = self._code_registry()
        request["snapshot"]["artifact_ref"] = nfd_ref
        target = self.root / nfd_ref

        saved = persist_snapshot(
            request,
            root=self.root,
            artifact_ref=nfc_ref,
            git_inventory_requests=evidence,
        )
        self.assertEqual(saved["status"], "stored", saved)
        nfc_path = self.root / nfc_ref
        nfc_path.rename(target)
        persisted = json.loads(target.read_text(encoding="utf-8"))
        persisted["artifact_ref"] = nfd_ref
        target.write_text(
            json.dumps(
                persisted, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ),
            encoding="utf-8",
        )
        self.assertTrue(target.is_file())
        self.assertEqual(_artifact_path(self.root, nfc_ref), target)
        persisted = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(persisted["artifact_ref"], nfd_ref)
        handoff = candidate_handoff(
            root=self.root,
            artifact_ref=nfc_ref,
            previous_snapshot=None,
            observed_head_revision=self.head,
        )
        self.assertIn(handoff["status"], {"complete", "incomplete"}, handoff)

        previous = copy.deepcopy(persisted)
        update = {
            "snapshot": copy.deepcopy(previous),
            "previous_snapshot": previous,
            "observed_head_revision": self.head,
        }
        update["snapshot"].update(
            event="analysis_update",
            artifact_revision="art-v2",
            previous_artifact_revision=previous["artifact_revision"],
            operation_id="op-v2",
            event_basis={
                "source_revision": self.head,
                "evidence_ref": "review/non-nfc-existing-path",
            },
        )
        update["observed_head_revision"] = self.head
        updated = persist_snapshot(
            update,
            root=self.root,
            artifact_ref=nfc_ref,
            git_inventory_requests=evidence,
        )
        self.assertEqual(updated["status"], "stored", updated)
        self.assertTrue(target.is_file())
        self.assertFalse((self.root / nfc_ref).exists())
        final = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(final["artifact_ref"], nfd_ref)
        self.assertEqual(final["artifact_revision"], "art-v2")

    def test_new_artifact_path_is_written_in_nfc_form(self) -> None:
        nfc_ref = "qa/features/が-registry.json"
        nfd_ref = unicodedata.normalize("NFD", nfc_ref)
        request, evidence = self._code_registry()
        request["snapshot"]["artifact_ref"] = nfd_ref
        saved = persist_snapshot(
            request,
            root=self.root,
            artifact_ref=nfd_ref,
            git_inventory_requests=evidence,
        )
        self.assertEqual(saved["status"], "stored", saved)
        self.assertEqual(saved["artifact_ref"], nfc_ref)
        self.assertTrue((self.root / nfc_ref).is_file())
        self.assertFalse((self.root / nfd_ref).exists())

    def test_nfc_nfd_existing_path_collision_is_not_auto_selected(self) -> None:
        nfc_ref = "qa/features/が-registry.json"
        nfd_ref = unicodedata.normalize("NFD", nfc_ref)
        folder = self.root / "qa" / "features"
        folder.mkdir(parents=True)
        try:
            (self.root / nfc_ref).write_text("{}", encoding="utf-8")
            (self.root / nfd_ref).write_text("{}", encoding="utf-8")
        except OSError as exc:
            self.skipTest(f"filesystem cannot represent both NFC/NFD names: {exc}")
        if len(list(folder.iterdir())) != 2:
            self.skipTest("filesystem normalized NFC/NFD names to one path")
        with self.assertRaisesRegex(ValueError, "artifact_ref_normalization_ambiguous"):
            _artifact_path(self.root, nfc_ref)


if __name__ == "__main__":
    unittest.main()
